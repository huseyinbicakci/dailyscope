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
ALLOWED_HOSTS = ("trendyol.com", "hepsiburada.com", "amazon.com.tr", "watsons.com.tr", "migros.com.tr", "gratis.com", "rossmann.com.tr")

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

def retailer_name(url):
    host = (urlparse(url).hostname or "").lower()
    if "trendyol.com" in host: return "Trendyol"
    if "hepsiburada.com" in host: return "Hepsiburada"
    if "amazon.com.tr" in host: return "Amazon Türkiye"
    if "watsons.com.tr" in host: return "Watsons"
    if "migros.com.tr" in host: return "Migros"
    if "gratis.com" in host: return "Gratis"
    if "rossmann.com.tr" in host: return "Rossmann"
    return ""

def main():
    search = json.loads(SEARCH.read_text(encoding="utf-8")) if SEARCH.exists() else {}
    editorial = json.loads((DATA / "editorial_products.json").read_text(encoding="utf-8")) if (DATA / "editorial_products.json").exists() else {}
    tasks, fetch_count = [], 0
    work = []
    # Search candidates are discovery leads only; they never establish a price.
    for item in search.get("candidates", [])[:MAX_CANDIDATES]:
        work.append({"query": item.get("query", ""), "category": (item.get("categories") or [""])[0],
                     "discovery_source": item.get("discovery_source", ""), "discovery_url": item.get("discovery_url", ""),
                     "retailer_searches": item.get("retailer_searches", [])[:MAX_RETAILERS_PER_CANDIDATE],
                     "expected_title": "", "expected_variant": "", "editorial_id": ""})
    # Exact product pages from the editorial research record are now checked directly,
    # rather than repeatedly requesting a broad retailer category/search page.
    for product in editorial.get("products", []):
        urls = []
        for source in product.get("identity_sources", []):
            url = source.get("url", "")
            retailer = retailer_name(url)
            if retailer and url and url not in [x["url"] for x in urls]:
                urls.append({"retailer": retailer, "url": url})
        canonical = product.get("product_url", "")
        canonical_retailer = retailer_name(canonical)
        if canonical_retailer and canonical and canonical not in [x["url"] for x in urls]:
            urls.insert(0, {"retailer": canonical_retailer, "url": canonical})
        if urls:
            work.insert(0, {"query": product.get("title", ""), "category": product.get("category", ""),
                            "discovery_source": "Editorial product exact-page verification",
                            "discovery_url": canonical, "retailer_searches": urls[:7],
                            "expected_title": product.get("title", ""), "expected_variant": product.get("variant", ""),
                            "editorial_id": product.get("id", "")})
    for i, item in enumerate(work[:MAX_CANDIDATES + 4], 1):
        checks, matches = [], []
        retailers = item.get("retailer_searches", [])
        for retailer in retailers:
            url = retailer.get("url", "")
            html, result = fetch_html(url)
            fetch_count += 1
            check = {"retailer": retailer.get("retailer", ""), "search_url": url,
                     "fetch_status": result, "products_found": 0,
                     "checked_at_utc": datetime.now(timezone.utc).isoformat()}
            if html:
                products = parse_products(html, url)
                check["products_found"] = len(products)
                for product in products:
                    product["retailer"] = retailer.get("retailer", "")
                    name = product.get("product_name", "").casefold()
                    expected = item.get("expected_title", "").casefold()
                    expected_variant = item.get("expected_variant", "").casefold()
                    identity_match = (not expected) or (
                        all(token in name for token in re.findall(r"[a-z0-9ğüşöçıİ]+", expected)[:3])
                    )
                    variant_match = (not expected_variant) or expected_variant in name or expected_variant in product.get("variant", "").casefold()
                    complete = all([product.get("product_url"), product.get("product_name"),
                                    product.get("variant"), product.get("seller"),
                                    product.get("price_try") is not None, product.get("currency") == "TRY",
                                    product.get("availability") == "in_stock"])
                    if complete and identity_match and variant_match:
                        product["sku_or_model"] = product.get("variant", "")
                        product["variant"] = item.get("expected_variant") or product.get("variant", "")
                        product["checked_at_utc"] = check["checked_at_utc"]
                        product["editorial_id"] = item.get("editorial_id", "")
                        matches.append(product)
            checks.append(check)
            time.sleep(1.0)
        # Do not claim a lowest price from one store. This stage records all matching,
        # independently verified retailer offers; editorial code decides what can be claimed.
        unique = {}
        for match in matches:
            key = (match["retailer"], match["product_url"], match["variant"])
            unique[key] = match
        verified_offers = list(unique.values())
        first = verified_offers[0] if verified_offers else None
        tasks.append({"id": f"DS-{i:03d}", "query": item.get("query", ""),
                      "category": item.get("category", ""), "discovery_source": item.get("discovery_source", ""),
                      "discovery_url": item.get("discovery_url", ""), "retailer_searches": retailers,
                      "automated_checks": checks, "verified_offers": verified_offers,
                      "verification": first or {"product_url": "", "product_name": "", "variant": "",
                          "seller": "", "price_try": None, "currency": "", "availability": "not_verified",
                          "checked_at_utc": "", "evidence_note": "Doğrudan mağaza sayfasında eksiksiz yapılandırılmış ürün/fiyat/stok kanıtı bulunamadı."},
                      "status": "verified" if first else "needs_manual_verification",
                      "rule": "Aynı ürün ve varyant; ürün URL'si, ürün adı, SKU/model, satıcı, TRY fiyatı ve InStock birlikte doğrulanmalıdır."})
    verified = sum(1 for task in tasks if task["status"] == "verified")
    payload = {"status": "ok" if search.get("status") == "ok" else "waiting_for_search",
               "checked_at_utc": datetime.now(timezone.utc).isoformat(), "task_count": len(tasks),
               "fetch_count": fetch_count, "retailer_count_checked": len({c.get("retailer") for t in tasks for c in t["automated_checks"]}),
               "verified_count": verified, "tasks": tasks,
               "limitations": "Yalnızca izin verilen herkese açık mağaza sayfaları kontrol edilir. robots.txt, 403/503, CAPTCHA veya erişim engelleri aşılmaz. Fiyat/stok doğrulaması için eksiksiz JSON-LD Product/Offer kanıtı gerekir. Bir mağazanın tek teklifi en düşük fiyat iddiası oluşturmaz."}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    with TEMPLATE.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id","query","retailer","search_url","product_url","product_name","variant","seller","price_try","availability","checked_at_utc","evidence_note"])
        for task in tasks:
            for check in task.get("automated_checks", []):
                writer.writerow([task["id"],task["query"],check.get("retailer",""),check.get("search_url",""),"","","","","","not_checked","",""])
    print(json.dumps({"status": payload["status"], "tasks": len(tasks), "fetches": fetch_count,
                      "retailers_checked": payload["retailer_count_checked"], "verified": verified}, ensure_ascii=False))

if __name__ == "__main__":
    main()
