"""Daily Scope Radar: collect Turkey's public Google Trends RSS signals and classify shopping-related queries.

This is a lightweight signal collector, not a sales-volume or product-ranking API.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "radar_results.json"
FEED_URL = "https://trends.google.com/trending/rss?geo=TR"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; DailyScopeRadar/1.0)"}

SHOPPING_TERMS = {
    "beauty": ["makyaj", "ruj", "parfüm", "cilt bakımı", "serum", "maskara", "şampuan", "saç", "kozmetik", "güzellik"],
    "fashion": ["ayakkabı", "sneaker", "çanta", "mont", "elbise", "kot", "moda", "spor ayakkabı"],
    "home": ["kahve makinesi", "airfryer", "robot süpürge", "blender", "mutfak", "ev tekstili", "dekorasyon"],
    "tech": ["kulaklık", "telefon", "tablet", "akıllı saat", "şarj", "teknoloji", "laptop"],
    "personal_care": ["epilatör", "tıraş", "diş fırçası", "kişisel bakım", "saç şekillendirici"],
}
SHOPPING_HINTS = ["fiyat", "indirim", "kampanya", "en iyi", "karşılaştırma", "satın al", "yorumları"]

def clean(value):
    return re.sub(r"\\s+", " ", value or "").strip()

def main():
    request = urllib.request.Request(FEED_URL, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=25) as response:
        xml_data = response.read()
    root = ET.fromstring(xml_data)
    items = []
    for node in root.findall(".//item"):
        title = clean(node.findtext("title"))
        if not title:
            continue
        low = title.casefold()
        categories = [name for name, words in SHOPPING_TERMS.items() if any(w in low for w in words)]
        hint = any(term in low for term in SHOPPING_HINTS)
        if categories or hint:
            items.append({
                "query": title,
                "categories": categories or ["general_shopping"],
                "traffic": clean(node.findtext("{https://trends.google.com/trends/trendingsearches/daily}approx_traffic")),
                "published": clean(node.findtext("pubDate")),
                "source": FEED_URL,
                "signal_type": "google_trending_search",
                "note": "Trend sinyali; ürün talebi veya satış hacmi kanıtı değildir."
            })
    payload = {
        "status": "ok",
        "source": FEED_URL,
        "country": "TR",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "items_found_in_feed": len(root.findall(".//item")),
        "shopping_signals": items,
        "message": "Eşleşme yoksa bu, ilgili kategorilerde talep yok demek değildir; yalnızca bu RSS akışında eşleşen arama bulunmadı."
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("status", "checked_at_utc", "items_found_in_feed")}, ensure_ascii=False))
    print(f"Shopping signals: {len(items)}")

if __name__ == "__main__":
    main()
