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


def main():
    url = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_KEY"]
    db = create_client(url, key)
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
        f"updated={updated}, skipped={skipped}. "
        "Only structured Product JSON-LD was used; no unsupported scraping."
    )
    db.table("ds_agent_activity").insert({
        "agent": "Research Agent",
        "task": "Scheduled product metadata and price refresh",
        "result": (summary + ("\n" + "\n".join(errors[:20]) if errors else ""))[:2000],
    }).execute()
    print(summary)
    if errors:
        print("Some products need manual review; details saved to ds_agent_activity.")
    if not rows:
        print("Catalog is empty. Add products or connect an authorized product feed.")


if __name__ == "__main__":
    main()
