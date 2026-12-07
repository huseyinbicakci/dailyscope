"""Search agent: turn shopping discovery signals into retailer-specific research tasks.

This stage creates search links only. It does not scrape prices or claim stock/availability.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus
import json, re

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RADAR = DATA / "radar_results.json"
OUT = DATA / "search_results.json"

RETAILERS = [
    {"name":"Trendyol","url":"https://www.trendyol.com/sr?q={q}"},
    {"name":"Hepsiburada","url":"https://www.hepsiburada.com/ara?q={q}"},
    {"name":"Amazon Türkiye","url":"https://www.amazon.com.tr/s?k={q}"},
    {"name":"n11","url":"https://www.n11.com/arama?q={q}"},
    {"name":"Boyner","url":"https://www.boyner.com.tr/search?q={q}"},
]
NOISE = [
    "öcalan","ezan","spor","maç","futbol","basketbol","transfer","lukaku",
    "courteney cox","rhea durham","nicolas raskin","gökyüzü","hangi gün",
    "seçim","siyaset","bakan","cumhurbaşkanı","deprem","hava durumu"
]
PRODUCT_TERMS = [
    "serum", "nemlendirici", "güneş kremi", "maskara", "ruj", "allık",
    "far paleti", "makyaj paleti", "parfüm", "saç parfümü", "şampuan",
    "saç maskesi", "saç bakım", "advent takvimi", "robot süpürge",
    "kahve makinesi", "airfryer", "blender", "kulaklık", "akıllı saat",
    "sneaker", "spor ayakkabı", "çanta", "mont", "elbise", "epilatör",
    "diş fırçası", "tıraş makinesi", "saç şekillendirici"
]
NEWS_NOISE = [
    "uzmanından", "uzmandan", "uyarı", "uyarısı", "hikâyesi", "hikayesi",
    "mağazasıyla", "büyümesini sürdürüyor", "sanatsal", "sanat tarihi",
    "kaç milyon", "nedir?", "tarihi", "forbes dünyası", "kutlama ruhu",
    "egzama", "kırışıklık", "ince çizgi", "istenmeyen tüy", "nasır"
]
CATEGORY_TERMS = {
    "beauty":"cilt bakımı kozmetik",
    "fashion":"moda aksesuar",
    "home":"ev yaşam mutfak",
    "tech":"teknoloji aksesuar",
    "personal_care":"kişisel bakım",
}

def normalize(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip(" -|")
    return text

def is_relevant(item):
    title = normalize(item.get("query", ""))
    low = title.casefold()
    if len(title) < 5 or any(term in low for term in NOISE):
        return False
    categories = item.get("categories", [])
    if not categories or categories == ["general_shopping"]:
        return False
    if item.get("signal_type") == "trending_search":
        return any(cat in CATEGORY_TERMS for cat in categories) and (
            item.get("buying_intent_hint", False) or any(term in low for term in PRODUCT_TERMS)
        )
    # News headlines are useful only when they name a concrete, searchable product type.
    # Broad beauty/fashion coverage is not automatically a product opportunity.
    return any(term in low for term in PRODUCT_TERMS) and not any(
        term in low for term in NEWS_NOISE
    )

def main():
    radar = json.loads(RADAR.read_text(encoding="utf-8")) if RADAR.exists() else {}
    signals = radar.get("shopping_signals", [])
    candidates, seen = [], set()
    for item in signals:
        if not is_relevant(item):
            continue
        title = normalize(item.get("query", ""))
        # Remove common publisher suffix while retaining the subject of the headline.
        query = re.split(r"\s[-–|]\s", title, maxsplit=1)[0].strip()
        if len(query) > 90:
            query = query[:90].rsplit(" ", 1)[0]
        key = query.casefold()
        if key in seen:
            continue
        seen.add(key)
        categories = [c for c in item.get("categories", []) if c in CATEGORY_TERMS]
        category_hint = CATEGORY_TERMS.get(categories[0], "") if categories else ""
        search_query = (query + " " + category_hint).strip()
        links = [{"retailer": r["name"], "url": r["url"].format(q=quote_plus(search_query))} for r in RETAILERS]
        candidates.append({
            "query": query,
            "search_query": search_query,
            "categories": categories or item.get("categories", []),
            "discovery_source": item.get("source_name", ""),
            "discovery_url": item.get("url", ""),
            "signal_type": item.get("signal_type", ""),
            "buying_intent_hint": bool(item.get("buying_intent_hint")),
            "retailer_searches": links,
            "verification_status": "Fiyat ve stok henüz doğrulanmadı",
            "next_step": "Ürün sayfası, satıcı, varyant, fiyat ve stok bilgisini ayrı ayrı doğrula."
        })
        if len(candidates) >= 20:
            break
    payload = {
        "status": "ok" if radar.get("status") == "ok" else "waiting_for_radar",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(candidates),
        "retailer_count": len(RETAILERS),
        "candidates": candidates,
        "limitations": "Bu ajan mağaza arama sayfalarına bağlantı üretir; fiyat, stok, satıcı veya ürün varyantını otomatik doğrulamaz."
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status":payload["status"],"candidates":len(candidates),"retailers":len(RETAILERS)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
