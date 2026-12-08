"""Controller: cautiously inspect public retailer search pages for structured product data.

Only public HTML/JSON-LD is read. No login, CAPTCHA, paywall or anti-bot bypass.
A product is verified only when product URL, name, variant, seller, TRY price and
InStock availability are all present in structured data.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from urllib.parse import urlparse
import csv, json, re, time

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SEARCH = DATA / "search_results.json"
OUT = DATA / "controller_results.json"
TEMPLATE = DATA / "manual_verification_template.csv"
MAX_CANDIDATES = 8
MAX_RETAILERS_PER_CANDIDATE = 3
TIMEOUT = 10
USER_AGENT = "DailyScopeResearchBot/1.0 (+https://github.com/huseyinbicakci/dailyscope)"

def fetch_html(url):
    host = urlparse(url).hostname or ""
    if not host.endswith(("trendyol.com", "hepsiburada.com", "amazon.com.tr", "n11.com", "boyner.com.tr")):
        return None, "unsupported_host"
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    try:
        with urlopen(req, timeout=TIMEOUT) as response:
            if response.status != 200:
                return None, f"http_{response.status}"
            ctype = response.headers.get("Content-Type", "")
            if "text/html" not in ctype:
                return None, "not_html"
            return response.read(1_500_000).decode("utf-8", errors="replace"), "ok"
    except HTTPError as e:
        return None, f"http_{e.code}"
    except (URLError, TimeoutError, OSError):
        return None, "unavailable"

def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from walk(value)

def jsonld_objects(html):
    found = []
    for raw in re.findall(r"""<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>""", html, flags=re.I|re.S):
        try:
            found.append(json.loads(raw.strip()))
        except Exception:
            continue
    return found

def scalar(value):
    if isinstance(value, dict):
        return value.get("name") or value.get("@id") or ""
    if isinstance(value, list):
        return scalar(value[0]) if value else ""
    return str(value or "").strip()

def parse_products(html, page_url):
    products = []
    for root in jsonld_objects(html):
        for obj in walk(root):
            types = obj.get("@type", [])
            if isinstance(types, str):
                types = [types]
            if not any(str(t).lower() == "product" for t in types):
                continue
            offers = obj.get("offers", {})
            if isinstance(offers, list):
                offer_list = offers
            elif isinstance(offers, dict) and "offers" in offers:
                offer_list = offers.get("offers", [])
                if isinstance(offer_list, dict):
                    offer_list = [offer_list]
            else:
                offer_list = [offers] if isinstance(offers, dict) else []
            for offer in offer_list:
                if not isinstance(offer, dict):
                    continue
                price = offer.get("price") or offer.get("lowPrice")
                currency = (offer.get("priceCurrency") or "").upper()
                availability = scalar(offer.get("availability")).lower()
                seller = scalar(offer.get("seller"))
                url = scalar(obj.get("url")) or scalar(offer.get("url")) or page_url
                name = scalar(obj.get("name"))
                brand = scalar(obj.get("brand"))
                variant = scalar(obj.get("model")) or scalar(obj.get("sku")) or name
                image = scalar(obj.get("image"))
                try:
                    price = float(str(price).replace(",", "."))
                except (TypeError, ValueError):
                    price = None
                products.append({
                    "product_url": url, "product_name": name, "brand": brand,
                    "variant": variant, "seller": seller, "price_try": price,
                    "currency": currency, "availability_raw": availability,
                    "availability": "in_stock" if "instock" in availability else (
                        "out_of_stock" if "outofstock" in availability else "unknown"
                    ),
                    "image_url": image
                })
    return products

def main():
    search = json.loads(SEARCH.read_text(encoding="utf-8")) if SEARCH.exists() else {}
    tasks, fetch_count = [], 0
    for i, item in enumerate(search.get("candidates", [])[:MAX_CANDIDATES], 1):
        checks, matches = [], []
        for retailer in item.get("retailer_searches", [])[:MAX_RETAILERS_PER_CANDIDATE]:
            url = retailer.get("url", "")
            html, result = fetch_html(url)
            fetch_count += 1
            check = {"retailer":retailer.get("retailer",""),"search_url":url,"fetch_status":result,"products_found":0}
            if html:
                products = parse_products(html, url)
                check["products_found"] = len(products)
                for product in products:
                    product["retailer"] = retailer.get("retailer","")
                    # Never mark incomplete or non-TRY offers as verified.
                    complete = all([
                        product.get("product_url"), product.get("product_name"),
                        product.get("variant"), product.get("seller"),
                        product.get("price_try") is not None,
                        product.get("currency") == "TRY",
                        product.get("availability") == "in_stock"
                    ])
                    if complete:
                        matches.append(product)
            checks.append(check)
            time.sleep(1.0)
        best = matches[0] if matches else None
        tasks.append({
            "id": f"DS-{i:03d}", "query":item.get("query",""),
            "category":(item.get("categories") or [""])[0],
            "discovery_source":item.get("discovery_source",""),
            "discovery_url":item.get("discovery_url",""),
            "retailer_searches":item.get("retailer_searches",[]),
            "automated_checks":checks,
            "verification": best or {
                "product_url":"","product_name":"","variant":"","seller":"",
                "price_try":None,"availability":"not_verified","checked_at_utc":"",
                "evidence_note":"Yeterli yapılandırılmış ürün verisi bulunamadı."
            },
            "status":"verified" if best else "needs_manual_verification",
            "rule":"Yalnızca ürün detay verisinde ürün, varyant, satıcı, TRY fiyatı ve stokta bilgisi birlikte varsa doğrulanır."
        })
    verified = sum(1 for t in tasks if t["status"] == "verified")
    payload = {
        "status":"ok" if search.get("status") == "ok" else "waiting_for_search",
        "checked_at_utc":datetime.now(timezone.utc).isoformat(),
        "task_count":len(tasks), "fetch_count":fetch_count,
        "verified_count":verified, "tasks":tasks,
        "limitations":"Sadece herkese açık HTML/JSON-LD verisi incelenir. Mağaza engelleri aşılmaz. Yapılandırılmış veride tüm alanlar yoksa ürün doğrulanmış sayılmaz; fiyat ve stok garanti edilmez."
    }
    OUT.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    with TEMPLATE.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["id","query","retailer","search_url","product_url","product_name","variant","seller","price_try","availability","checked_at_utc","evidence_note"])
        for task in tasks:
            for check in task.get("automated_checks",[]):
                writer.writerow([task["id"],task["query"],check.get("retailer",""),check.get("search_url",""),"","","","","","not_checked","",""])
    print(json.dumps({"status":payload["status"],"tasks":len(tasks),"fetches":fetch_count,"verified":verified},ensure_ascii=False))

if __name__ == "__main__":
    main()
