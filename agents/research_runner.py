import csv
import io
import ipaddress
import json
import os
import re
import socket
from datetime import datetime, timezone
from html import unescape
from urllib.parse import urljoin, urlparse

import requests
from supabase import create_client

MAX_PRODUCTS = int(os.getenv("MAX_PRODUCTS", "50"))
USER_AGENT = "DailyScopeResearch/1.0 (+https://github.com/huseyinbicakci/dailyscope)"


def public_https_url(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Only public HTTPS product URLs are allowed")
    host = parsed.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith((".localhost", ".local")):
        raise ValueError("Local host blocked")
    addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    if not addresses or any(not ipaddress.ip_address(addr).is_global for addr in addresses):
        raise ValueError("Private or non-global address blocked")


def product_node(value):
    if isinstance(value, list):
        for item in value:
            found = product_node(item)
            if found:
                return found
    elif isinstance(value, dict):
        kinds = value.get("@type", [])
        if isinstance(kinds, str):
            kinds = [kinds]
        if any("Product" in str(kind) for kind in kinds):
            return value
        return product_node(value.get("@graph", []))
    return None


def scalar(value):
    if isinstance(value, list):
        return scalar(value[0]) if value else ""
    if isinstance(value, dict):
        return str(value.get("name") or value.get("@id") or "")
    return str(value or "").strip()


def extract_product(url):
    current = url
    response_url = None
    html = None
    for _ in range(5):
        public_https_url(current)
        response = requests.get(
            current, timeout=20, allow_redirects=False, stream=True,
            headers={"User-Agent": USER_AGENT},
        )
        if response.is_redirect:
            target = response.headers.get("Location")
            response.close()
            if not target:
                raise ValueError("Redirect without Location")
            current = urljoin(current, target)
            continue
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
            response.close()
            raise ValueError("Not an HTML page")
        chunks, total = [], 0
        for chunk in response.iter_content(16384):
            if not chunk:
                continue
            total += len(chunk)
            if total > 3_000_000:
                response.close()
                raise ValueError("Page exceeds 3 MB limit")
            chunks.append(chunk)
        html = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
        response_url = response.url
        response.close()
        break
    else:
        raise ValueError("Too many redirects")

    scripts = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html, re.I | re.S,
    )
    for raw in scripts:
        try:
            node = product_node(json.loads(unescape(raw.strip())))
        except (ValueError, TypeError):
            continue
        if not node:
            continue
        offers = node.get("offers") or {}
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        if not isinstance(offers, dict):
            offers = {}
        price = offers.get("price") or offers.get("lowPrice")
        currency = offers.get("priceCurrency") or "TRY"
        availability = scalar(offers.get("availability")).rsplit("/", 1)[-1]
        name = scalar(node.get("name"))
        if not name:
            continue
        return {
            "product_url": response_url,
            "name": name,
            "brand": scalar(node.get("brand")) or None,
            "image_url": scalar(node.get("image")) or None,
            "description": scalar(node.get("description"))[:1000] or None,
            "latest_price": float(price) if price not in (None, "") else None,
            "currency": str(currency),
            "availability": availability or None,
            "source_host": urlparse(response_url).hostname,
            "status": "JSON-LD product data refreshed",
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    raise ValueError("No Product JSON-LD found; product left unchanged")



def download_authorized_feed(feed_url):
    """Fetch a publisher-authorized HTTPS CSV feed configured by the account owner."""
    current = feed_url.strip()
    for _ in range(5):
        public_https_url(current)
        response = requests.get(
            current, timeout=60, allow_redirects=False, stream=True,
            headers={"User-Agent": USER_AGENT, "Accept": "text/csv,application/csv,application/octet-stream,*/*"},
        )
        if response.is_redirect:
            target = response.headers.get("Location")
            response.close()
            if not target:
                raise ValueError("Feed redirect missing Location")
            current = urljoin(current, target)
            continue
        response.raise_for_status()
        chunks, total = [], 0
        for chunk in response.iter_content(65536):
            if not chunk:
                continue
            total += len(chunk)
            if total > 50_000_000:
                response.close()
                raise ValueError("Feed exceeds 50 MB safety limit")
            chunks.append(chunk)
        response.close()
        return b"".join(chunks).decode("utf-8-sig", errors="replace")
    raise ValueError("Too many feed redirects")


def import_product_feed(db, provider, feed_url, limit=2000):
    csv_text = download_authorized_feed(feed_url)
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        raise ValueError("CSV feed has no header row")

    def val(row, *keys):
        normalized = {str(k).strip().lower().replace(" ", "_"): v for k, v in row.items() if k}
        for key in keys:
            value = normalized.get(key)
            if value is not None and str(value).strip():
                return str(value).strip()
        return ""

    imported = skipped = 0
    errors = []
    for row in reader:
        if imported + skipped >= limit:
            break
        product_url = val(row, "aw_deep_link", "deep_link", "merchant_deep_link", "product_url", "product_link", "link", "url", "purl")
        name = val(row, "product_name", "productname", "name", "title", "item_name")
        if not product_url or not name:
            skipped += 1
            continue
        parsed = urlparse(product_url)
        if parsed.scheme not in ("https", "http") or not parsed.hostname:
            skipped += 1
            continue
        raw_price = val(row, "search_price", "price", "sale_price", "current_price", "price_amount")
        try:
            price = float(re.sub(r"[^0-9.,]", "", raw_price).replace(",", ".")) if raw_price else None
        except ValueError:
            price = None
        currency = val(row, "currency", "currency_code", "currencycode") or "TRY"
        seller = val(row, "merchant_name", "advertiser_name", "merchant", "seller", "store") or provider
        product = {
            "product_url": product_url,
            "name": name[:500],
            "brand": val(row, "brand_name", "brand", "manufacturer") or None,
            "category": val(row, "merchant_product_category_path", "merchant_category", "category", "category_name", "product_type") or "Diğer",
            "seller": seller[:200],
            "source_host": parsed.hostname,
            "image_url": val(row, "aw_image_url", "merchant_image_url", "image_url", "image", "image_link") or None,
            "description": val(row, "description", "desc", "product_description")[:1000] or None,
            "latest_price": price,
            "currency": currency[:8],
            "availability": val(row, "stock_status", "availability", "in_stock") or None,
            "status": f"{provider} authorized product feed",
            "verified_manually": False,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            saved = db.table("ds_products").upsert(product, on_conflict="product_url").execute()
            product_id = saved.data[0]["id"] if saved.data else None
            if product_id and price is not None:
                db.table("ds_price_observations").insert({
                    "product_id": product_id, "price": price, "currency": currency,
                    "seller": seller, "source": f"{provider}_authorized_feed",
                    "verification_method": "authorized_csv_feed",
                }).execute()
            imported += 1
        except Exception as exc:
            skipped += 1
            errors.append(f"{name[:70]}: {type(exc).__name__}: {str(exc)[:100]}")
    return imported, skipped, errors


def configured_feeds():
    """Each line is PROVIDER|HTTPS_FEED_URL; URLs must be feeds the publisher may use."""
    feeds = []
    for line in os.getenv("PRODUCT_FEED_URLS", "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        provider, feed_url = line.split("|", 1)
        if provider.strip() and feed_url.strip():
            feeds.append((provider.strip().lower()[:40], feed_url.strip()))
    legacy_awin = os.getenv("AWIN_FEED_URL", "").strip()
    if legacy_awin:
        feeds.append(("awin", legacy_awin))
    return feeds

def import_candidate_seed(db, path="data/product_candidates_3000.csv"):
    """Load curated search candidates, not verified products or prices."""
    if not os.path.exists(path):
        print("Candidate seed file not found; skipping.")
        return 0
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        batch = []
        total = 0
        for row in reader:
            batch.append({
                "candidate_id": row["candidate_id"],
                "category": row["category"],
                "brand": row["brand"],
                "search_phrase": row["search_phrase"],
                "status": row["status"],
                "source": row["source"],
                "product_url": row.get("product_url") or None,
                "price_try": None,
                "price_checked_at": None,
                "note": row.get("note") or None,
            })
            if len(batch) >= 500:
                db.table("ds_product_candidates").upsert(batch, on_conflict="candidate_id").execute()
                total += len(batch)
                batch = []
        if batch:
            db.table("ds_product_candidates").upsert(batch, on_conflict="candidate_id").execute()
            total += len(batch)
    return total


def import_manual_research(db, path="data/manual_research_products.csv"):
    """Import products researched on the public web; upsert catalog and append dated price observations."""
    if not os.path.exists(path):
        print("Manual research file not found; skipping.")
        return 0, 0
    imported = skipped = 0
    errors = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            product_url = (row.get("product_url") or "").strip()
            name = (row.get("name") or "").strip()
            if not product_url or not name or urlparse(product_url).scheme != "https":
                skipped += 1
                continue
            try:
                raw_price = (row.get("latest_price") or "").strip()
                price = float(raw_price.replace(",", ".")) if raw_price else None
                checked_at = (row.get("checked_at") or "").strip() or datetime.now(timezone.utc).isoformat()
                host = (row.get("source_host") or urlparse(product_url).hostname or "").strip()
                product = {
                    "product_url": product_url,
                    "name": name[:500],
                    "brand": (row.get("brand") or "").strip() or None,
                    "category": (row.get("category") or "Diğer").strip(),
                    "seller": (row.get("seller") or "").strip() or None,
                    "source_host": host,
                    "latest_price": price,
                    "currency": (row.get("currency") or "TRY").strip()[:8],
                    "availability": (row.get("availability") or "").strip() or None,
                    "image_url": (row.get("image_url") or "").strip() or None,
                    "description": (row.get("description") or "").strip()[:1000] or None,
                    "verified_manually": str(row.get("verified_manually", "")).strip().lower() in ("1", "true", "yes", "evet"),
                    "status": (row.get("status") or "Manual web research; price requires recheck").strip(),
                    "checked_at": checked_at,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                saved = db.table("ds_products").upsert(product, on_conflict="product_url").execute()
                product_id = saved.data[0]["id"] if saved.data else None
                if product_id and price is not None:
                    db.table("ds_price_observations").insert({
                        "product_id": product_id,
                        "price": price,
                        "currency": product["currency"],
                        "seller": product["seller"],
                        "source": "manual_web_research",
                        "verification_method": "manual_web_listing",
                    }).execute()
                imported += 1
            except Exception as exc:
                skipped += 1
                errors.append(f"{name[:70]}: {type(exc).__name__}: {str(exc)[:120]}")
    print(f"Manual web research: imported={imported}, skipped={skipped}")
    for error in errors[:10]:
        print(f"Manual research import warning: {error}")
    return imported, skipped


def main():
    url = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_KEY"]
    db = create_client(url, key)
    candidates_loaded = import_candidate_seed(db)
    print(f"Research candidates loaded: {candidates_loaded}")
    manual_imported, manual_skipped = import_manual_research(db)
    feed_imported = feed_skipped = 0
    feed_errors = []
    for provider, feed_url in configured_feeds():
        try:
            imported, skipped_feed, errors_feed = import_product_feed(db, provider, feed_url)
            feed_imported += imported
            feed_skipped += skipped_feed
            feed_errors.extend(errors_feed)
            print(f"Feed {provider}: imported={imported}, skipped={skipped_feed}")
        except Exception as exc:
            feed_errors.append(f"{provider} feed: {type(exc).__name__}: {str(exc)[:160]}")

    rows = (
        db.table("ds_products")
        .select("id,product_url,name,brand,category,seller,latest_price,currency")
        .order("updated_at", desc=True)
        .limit(MAX_PRODUCTS)
        .execute()
        .data or []
    )
    updated = 0
    skipped = 0
    errors = []
    for row in rows:
        try:
            data = extract_product(row["product_url"])
            observed_price = data["latest_price"]
            # Missing fields in retailer JSON-LD must not erase known catalog data.
            if data["latest_price"] is None:
                data["latest_price"] = row.get("latest_price")
            if not data.get("brand"):
                data["brand"] = row.get("brand")
            data["category"] = row.get("category") or "Diğer"
            data["seller"] = row.get("seller") or data["source_host"]
            db.table("ds_products").update(data).eq("id", row["id"]).execute()
            if observed_price is not None:
                db.table("ds_price_observations").insert({
                    "product_id": row["id"],
                    "price": observed_price,
                    "currency": data["currency"],
                    "seller": data["seller"],
                    "source": data["source_host"],
                    "verification_method": "github_actions_jsonld",
                }).execute()
            updated += 1
        except Exception as exc:
            skipped += 1
            errors.append(f"{row.get('name', 'Unknown')}: {type(exc).__name__}: {str(exc)[:180]}")

    summary = (
        f"GitHub Actions Research Agent: scanned={len(rows)}, "
        f"updated={updated}, skipped={skipped}, awin_imported={feed_imported}, awin_skipped={feed_skipped}. "
        "Manual web research CSV and structured Product JSON-LD were used; no unsupported scraping."
    )
    db.table("ds_agent_activity").insert({
        "agent": "Research Agent",
        "task": "Scheduled product metadata and price refresh",
        "result": (summary + ("\n" + "\n".join(errors[:20]) if errors else ""))[:2000],
    }).execute()
    print(summary)
    errors.extend(feed_errors)
    if errors:
        print("Some products need manual review; details saved to ds_agent_activity.")
    if not rows:
        print("Catalog is empty. Add products or connect an authorized product feed.")


if __name__ == "__main__":
    main()
