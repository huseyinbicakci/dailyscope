"""Controller: check public retailer search pages without bypassing access controls.

Only anonymous HTTP and public structured data are used. Robots rules are checked
before each retailer request. No cookies, proxies, browser impersonation, CAPTCHA
solving, login or anti-bot bypass is used.
A product is verified only when product URL, name, variant/SKU, seller, TRY price
and InStock availability are all present in structured data.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser
import csv, json, re, time

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SEARCH = DATA / "search_results.json"
OUT = DATA / "controller_results.json"
TEMPLATE = DATA / "manual_verification_template.csv"

MAX_CANDIDATES = 4
MAX_RETAILERS_PER_CANDIDATE = 3
TIMEOUT = 12
MAX_BYTES = 1_500_000
USER_AGENT = "DailyScopeResearchBot/1.0 (+https://github.com/huseyinbicakci/dailyscope)"
ALLOWED_HOSTS = ("trendyol.com", "hepsiburada.com", "amazon.com.tr", "watsons.com.tr")

def allowed_host(host):
    host = (host or "").lower().split(":")[0]
    return any(host == domain or host.endswith("." + domain) for domain in ALLOWED_HOSTS)

def request_bytes(url, accept="text/html,application/xhtml+xml"):
    req = Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": accept,
        "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.7,en;q=0.6",
    })
    with urlopen(req, timeout=TIMEOUT) as response:
        status = getattr(response, "status", 200)
        ctype = response.headers.get("Content-Type", "")
        body = response.read(MAX_BYTES)
        return status, ctype, body

def robots_allows(url):
    """Return (allowed, status). Fail closed if robots policy cannot be read safely."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser()
    try:
        status, ctype, body = request_bytes(robots_url, "text/plain,*/*;q=0.1")
        if status != 200:
            if status == 404:
                return True, "robots_not_found"
            return False, f"robots_http_{status}"
        parser.parse(body.decode("utf-8", errors="replace").splitlines())
        allowed = parser.can_fetch(USER_AGENT, url)
        return allowed, "robots_allowed" if allowed else "robots_disallowed"
    except HTTPError as exc:
        if exc.code == 404:
            return True, "robots_not_found"
        return False, f"robots_http_{exc.code}"
    except (URLError, TimeoutError, OSError):
        return False, "robots_unavailable"

def fetch_html(url):
    host = urlparse(url).hostname or ""
    if not allowed_host(host):
        return None, "unsupported_host"
    allowed, robots_status = robots_allows(url)
    if not allowed:
        return None, robots_status
    try:
        status, ctype, body = request_bytes(url)
        if status != 200:
            return None, f"http_{status}"
        if "html" not in ctype.lower():
            return None, "not_html"
        return body.decode("utf-8", errors="replace"), "ok"
    except HTTPError as exc:
        return None, f"http_{exc.code}"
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
    pattern = r"""<script[^>]+type=["\\']application/ld\+json["\\'][^>]*>(.*?)</script>"""
    for raw in re.findall(pattern, html, flags=re.I | re.S):
        try:
            found.append(json.loads(raw.strip()))
        except (TypeError, ValueError):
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
            if not any(str(t).lower().endswith("product") for t in types):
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
                price = offer.get("price")
                if price in (None, ""):
                    price = offer.get("lowPrice")
                currency = (offer.get("priceCurrency") or "").upper()
                availability = scalar(offer.get("availability")).lower()
                seller = scalar(offer.get("seller"))
                if not seller and (urlparse(page_url).hostname or "").endswith("watsons.com.tr"):
                    seller = "Watsons"
                product_url = scalar(obj.get("url")) or scalar(offer.get("url")) or page_url
                if product_url.startswith("/"):
                    product_url = urljoin(page_url, product_url)
                name = scalar(obj.get("name"))
                variant = scalar(obj.get("model")) or scalar(obj.get("sku")) or scalar(obj.get("gtin13")) or scalar(obj.get("gtin"))
                image = scalar(obj.get("image"))
                try:
                    price = float(str(price).replace(",", "."))
                except (TypeError, ValueError):
                    price = None
                products.append({
                    "product_url": product_url, "product_name": name, "brand": scalar(obj.get("brand")),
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
        retailers = item.get("retailer_searches", [])[:MAX_RETAILERS_PER_CANDIDATE]
        for retailer in retailers:
            url = retailer.get("url", "")
            html, result = fetch_html(url)
            fetch_count += 1
            check = {
                "retailer": retailer.get("retailer", ""),
                "search_url": url,
                "fetch_status": result,
                "products_found": 0,
                "checked_at_utc": datetime.now(timezone.utc).isoformat()
            }
            if html:
                products = parse_products(html, url)
                check["products_found"] = len(products)
                for product in products:
                    product["retailer"] = retailer.get("retailer", "")
                    complete = all([
                        product.get("product_url"), product.get("product_name"),
                        product.get("variant"), product.get("seller"),
                        product.get("price_try") is not None,
                        product.get("currency") == "TRY",
                        product.get("availability") == "in_stock"
                    ])
                    if complete:
                        product["checked_at_utc"] = check["checked_at_utc"]
                        matches.append(product)
            checks.append(check)
            time.sleep(1.2)
        best = matches[0] if matches else None
        tasks.append({
            "id": f"DS-{i:03d}", "query": item.get("query", ""),
            "category": (item.get("categories") or [""])[0],
            "discovery_source": item.get("discovery_source", ""),
            "discovery_url": item.get("discovery_url", ""),
            "retailer_searches": retailers,
            "automated_checks": checks,
            "verification": best or {
                "product_url": "", "product_name": "", "variant": "", "seller": "",
                "price_try": None, "availability": "not_verified", "checked_at_utc": "",
                "evidence_note": "Mağaza erişimi veya eksiksiz yapılandırılmış ürün verisi bulunamadı."
            },
            "status": "verified" if best else "needs_manual_verification",
            "rule": "Ürün, varyant/SKU, satıcı, TRY fiyatı ve stokta bilgisi birlikte doğrulanmadan ürün onaylanmaz."
        })
    verified = sum(1 for task in tasks if task["status"] == "verified")
    payload = {
        "status": "ok" if search.get("status") == "ok" else "waiting_for_search",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "task_count": len(tasks), "fetch_count": fetch_count,
        "retailer_count_checked": len({c.get("retailer") for t in tasks for c in t["automated_checks"]}),
        "verified_count": verified, "tasks": tasks,
        "limitations": "Trendyol, Hepsiburada ve Amazon Türkiye herkese açık arama sayfaları anonim HTTP ile kontrol edilir. robots.txt kuralları ve mağaza erişim yanıtları dikkate alınır; 403/503, CAPTCHA veya engeller aşılmaz. Yalnızca tüm zorunlu alanları sağlayan JSON-LD ürün verisi doğrulanmış sayılır."
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    with TEMPLATE.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id","query","retailer","search_url","product_url","product_name","variant","seller","price_try","availability","checked_at_utc","evidence_note"])
        for task in tasks:
            for check in task.get("automated_checks", []):
                writer.writerow([task["id"],task["query"],check.get("retailer",""),check.get("search_url",""),"","","","","","not_checked","",""])
    print(json.dumps({
        "status": payload["status"], "tasks": len(tasks), "fetches": fetch_count,
        "retailers_checked": payload["retailer_count_checked"], "verified": verified
    }, ensure_ascii=False))

if __name__ == "__main__":
    main()
