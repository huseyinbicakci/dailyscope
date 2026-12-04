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


AWIN_FEED_HOSTS = {"productdata.awin.com", "ui.awin.com", "api.awin.com"}

def import_awin_feed(db, feed_url, limit=1000):
    # Feed URLs are publisher-authorized, generated in Awin Create-a-Feed.
    parsed = urlparse(feed_url)
    if parsed.scheme != "https" or parsed.hostname not in AWIN_FEED_HOSTS:
        raise ValueError("Awin feed URL must use an approved Awin HTTPS host")
    response = requests.get(feed_url, timeout=60, stream=True, headers={"User-Agent": USER_AGENT})
    response.raise_for_status()
    chunks, total = [], 0
    for chunk in response.iter_content(65536):
        if not chunk:
            continue
        total += len(chunk)
        if total > 50_000_000:
            response.close()
            raise ValueError("Awin feed exceeds 50 MB limit")
        chunks.append(chunk)
    response.close()
    csv_text = b"".join(chunks).decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        raise ValueError("Awin feed CSV has no header")
    def val(row, *names):
        for name in names:
            value = row.get(name)
            if value and str(value).strip():
                return str(value).strip()
        return ""
    imported = skipped = 0
    errors = []
    for row in reader:
        if imported + skipped >= limit:
            break
        product_url = val(row, "aw_deep_link", "deep_link", "merchant_deep_link", "product_url", "link", "purl")
        name = val(row, "product_name", "name", "title")
        if not product_url or not name:
            skipped += 1
            continue
        parsed_product = urlparse(product_url)
        if parsed_product.scheme not in ("https", "http") or not parsed_product.hostname:
            skipped += 1
            continue
        raw_price = val(row, "search_price", "price", "sale_price", "current_price")
        try:
            price = float(re.sub(r"[^0-9.]", "", raw_price)) if raw_price else None
        except ValueError:
            price = None
        currency = val(row, "currency", "currency_code") or "TRY"
        seller = val(row, "merchant_name", "advertiser_name", "merchant") or parsed_product.hostname
        product = {
            "product_url": product_url,
            "name": name[:500],
            "brand": val(row, "brand_name", "brand") or None,
            "category": val(row, "merchant_product_category_path", "merchant_category", "category") or "Diğer",
            "seller": seller[:200],
            "source_host": parsed_product.hostname,
            "image_url": val(row, "aw_image_url", "merchant_image_url", "image_url", "image") or None,
            "description": val(row, "description", "desc")[:1000] or None,
            "latest_price": price,
            "currency": currency[:8],
            "availability": val(row, "stock_status", "availability") or None,
            "status": "Awin authorized product feed",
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
                    "seller": seller, "source": "awin_product_feed",
                    "verification_method": "awin_authorized_feed",
                }).execute()
            imported += 1
        except Exception as exc:
            skipped += 1
            errors.append(f"{name[:70]}: {type(exc).__name__}: {str(exc)[:100]}")
    return imported, skipped, errors

def main():
    url = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_KEY"]
    db = create_client(url, key)
    feed_url = os.getenv("AWIN_FEED_URL", "").strip()
    feed_imported = feed_skipped = 0
    feed_errors = []
    if feed_url:
        try:
            feed_imported, feed_skipped, feed_errors = import_awin_feed(db, feed_url)
        except Exception as exc:
            feed_errors.append(f"Awin feed: {type(exc).__name__}: {str(exc)[:160]}")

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
        "Only structured Product JSON-LD was used; no unsupported scraping."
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
