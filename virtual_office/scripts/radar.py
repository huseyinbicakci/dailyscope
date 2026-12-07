"""Multi-source Daily Scope trend radar.
Public Google Trends TR and Google News RSS signals. These are discovery leads, not verified sales, price or stock data.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus
import json, re, urllib.request, xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "radar_results.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; DailyScopeRadar/1.1)"}
TRENDS_URL = "https://trends.google.com/trending/rss?geo=TR"
NEWS_QUERIES = [
    ("beauty", "güzellik OR kozmetik OR cilt bakımı OR makyaj OR parfüm"),
    ("fashion", "moda OR sneaker OR çanta OR ayakkabı OR giyim"),
    ("home", "ev yaşam OR mutfak ürünü OR kahve makinesi OR robot süpürge"),
    ("tech", "teknoloji ürünü OR kulaklık OR akıllı saat OR telefon"),
    ("personal_care", "kişisel bakım OR saç bakım OR ağız bakım"),
    ("shopping", "çok satan ürünler OR alışveriş trendleri OR ürün tavsiyesi"),
]
TERMS = {
    "beauty": ["makyaj","ruj","parfüm","cilt bakımı","serum","maskara","şampuan","kozmetik","güzellik","nemlendirici","güneş kremi"],
    "fashion": ["ayakkabı","sneaker","çanta","mont","elbise","kot","moda","spor ayakkabı","giyim"],
    "home": ["kahve makinesi","airfryer","robot süpürge","blender","mutfak","ev tekstili","dekorasyon","ev yaşam"],
    "tech": ["kulaklık","telefon","tablet","akıllı saat","şarj","teknoloji","laptop","oyun konsolu"],
    "personal_care": ["epilatör","tıraş","diş fırçası","kişisel bakım","saç şekillendirici","saç bakım"],
}
BUYING_WORDS = ["fiyat","indirim","kampanya","en iyi","karşılaştırma","satın al","yorum","çok satan","tavsiye","ürün"]

def clean(value):
    return re.sub(r"\s+", " ", value or "").strip()

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.read()

def categorize(text, fallback=None):
    low = text.casefold()
    found = [cat for cat, words in TERMS.items() if any(word in low for word in words)]
    if fallback and fallback not in found:
        found.append(fallback)
    return found or ["general_shopping"]

def parse_feed(xml_data, source_name, source_url, fallback_category=None, signal_type="discovery"):
    root = ET.fromstring(xml_data)
    records = []
    for node in root.findall(".//item"):
        title = clean(node.findtext("title"))
        if not title:
            continue
        link = clean(node.findtext("link"))
        published = clean(node.findtext("pubDate"))
        description = clean(node.findtext("description"))
        text = title + " " + description
        records.append({
            "query": title, "categories": categorize(text, fallback_category),
            "published": published, "source_name": source_name, "source": source_url,
            "url": link, "signal_type": signal_type,
            "buying_intent_hint": any(term in text.casefold() for term in BUYING_WORDS),
            "traffic": "", "note": "Keşif sinyali; satış hacmi, stok veya fiyat doğrulaması değildir."
        })
    return records, len(root.findall(".//item"))

def main():
    all_records, source_status, total_feed_items = [], [], 0
    try:
        records, count = parse_feed(fetch(TRENDS_URL), "Google Trends Türkiye", TRENDS_URL, signal_type="trending_search")
        # Ignore unrelated trending searches: popularity alone is not shopping demand.
        records = [r for r in records if r["categories"] != ["general_shopping"] or r["buying_intent_hint"]]
        # Ignore unrelated trending searches: popularity alone is not shopping demand.
        records = [r for r in records if r["categories"] != ["general_shopping"] or r["buying_intent_hint"]]
        all_records.extend(records); total_feed_items += count
        source_status.append({"source":"Google Trends Türkiye","status":"ok","items":count})
    except Exception as exc:
        source_status.append({"source":"Google Trends Türkiye","status":"error","error":str(exc)[:240]})
    for category, query in NEWS_QUERIES:
        url = "https://news.google.com/rss/search?q=" + quote_plus(query + " when:7d") + "&hl=tr&gl=TR&ceid=TR:tr"
        try:
            records, count = parse_feed(fetch(url), "Google News RSS", url, category, "news_discovery")
            all_records.extend(records); total_feed_items += count
            source_status.append({"source":"Google News · " + category,"status":"ok","items":count})
        except Exception as exc:
            source_status.append({"source":"Google News · " + category,"status":"error","error":str(exc)[:240]})
    deduped, seen = [], set()
    for item in all_records:
        key = re.sub(r"[^a-z0-9ğüşöçıİ]+", "", item["query"].casefold())
        if key and key not in seen:
            seen.add(key); deduped.append(item)
    for item in deduped:
        item["opportunity_score"] = min(100, 35 + (20 if item["buying_intent_hint"] else 0) + (10 if item["signal_type"] == "trending_search" else 0) + 10)
        item["score_note"] = "Başlık öncelik skoru; satış veya performans tahmini değildir."
    ok_sources = sum(1 for s in source_status if s["status"] == "ok")
    payload = {
        "status": "ok" if ok_sources else "error", "country": "TR",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_count_ok": ok_sources, "source_status": source_status,
        "items_found_in_feeds": total_feed_items, "shopping_signals": deduped,
        "methodology": "Google Trends Türkiye RSS + son 7 gündeki Google News RSS kategori aramaları.",
        "limitations": "Trend ve haber başlıkları ürün satış adedi, e-ticaret sıralaması, fiyat veya stok kanıtı değildir. Kaynak kapsamı ve erişimi değişebilir."
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status":payload["status"],"sources_ok":ok_sources,"feed_items":total_feed_items,"signals":len(deduped)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
