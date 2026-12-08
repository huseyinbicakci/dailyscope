"""Search agent: turn shopping discovery signals into focused retailer research tasks.

This stage creates retailer search links only. It does not scrape prices or claim stock/availability.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus
import json, re

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RADAR = DATA / "radar_results.json"
OUT = DATA / "search_results.json"

# Primary retailer scope requested for Daily Scope.
RETAILERS = [
    {"name":"Trendyol","url":"https://www.trendyol.com/sr?q={q}"},
    {"name":"Amazon Türkiye","url":"https://www.amazon.com.tr/s?k={q}"},
    {"name":"Hepsiburada","url":"https://www.hepsiburada.com/ara?q={q}"},
]

# Clear non-shopping/editorial subjects that previously polluted the queue.
NOISE = [
    "öcalan","ezan","spor","maç","futbol","basketbol","transfer","lukaku",
    "courteney cox","rhea durham","nicolas raskin","gökyüzü","hangi gün",
    "seçim","siyaset","bakan","cumhurbaşkanı","deprem","hava durumu",
    "mehmet ali erbil","özgür özel","imamoğlu","prenses diana",
    "öğretmenlerin yazışmaları","bedenimi sattım","intikam elbisesi",
    "hediyesi","kızına","doğum günü hediyesi","sanat tarihinden",
    "uzmanından","uzmandan","uyarı","uyarısı","hikâyesi","hikayesi",
    "mağazasıyla","büyümesini sürdürüyor","sanatsal","kaç milyon",
    "nedir?","tarihi","forbes dünyası","kutlama ruhu","egzama",
    "kırışıklık","ince çizgi","istenmeyen tüy","nasır","reçetesi",
    "ödevlerle ilgili","kamera görüntüleri"
]
PRODUCT_TERMS = [
    "serum","nemlendirici","güneş kremi","maskara","ruj","allık",
    "far paleti","makyaj paleti","parfüm","saç parfümü","şampuan",
    "saç maskesi","saç bakım","advent takvimi","robot süpürge",
    "kahve makinesi","airfryer","blender","kulaklık","akıllı saat",
    "sneaker","spor ayakkabı","çanta","mont","elbise","epilatör",
    "diş fırçası","tıraş makinesi","saç şekillendirici","telefon",
    "usb-c adaptör","ses adaptörü","tablet","laptop","hoparlör"
]
# A news headline must contain a concrete product term and a product-market signal.
COMMERCIAL_SIGNALS = [
    "satışa çıktı","satışa sunuldu","ön sipariş","fiyatı","fiyatıyla",
    "kaç tl","tl'ye","tl’ye","kampanya","indirim","fiyat performans",
    "uygun fiyatlı","ucuz","en iyi","karşılaştırma","satın alma rehberi",
    "ürün rehberi","tavsiye","inceleme","alternatifleri"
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
    return re.sub(r"\s+", " ", text).strip(" -|")

def is_relevant(item):
    title = normalize(item.get("query", ""))
    low = title.casefold()
    if len(title) < 5 or any(term in low for term in NOISE):
        return False
    categories = item.get("categories", [])
    if not categories or categories == ["general_shopping"]:
        return False
    product_match = any(term in low for term in PRODUCT_TERMS)
    if not product_match:
        return False
    # Google Trends terms are already user-entered search phrases.
    # A concrete product term is sufficient there; editorial news still needs a commercial signal.
    if item.get("signal_type") == "trending_search":
        return True
    return any(term in low for term in COMMERCIAL_SIGNALS)

def main():
    radar = json.loads(RADAR.read_text(encoding="utf-8")) if RADAR.exists() else {}
    signals = radar.get("shopping_signals", [])
    candidates, seen = [], set()
    for item in signals:
        if not is_relevant(item):
            continue
        title = normalize(item.get("query", ""))
        # Remove publisher suffixes while preserving the actual product/model name.
        query = re.split(r"\s[-–|]\s", title, maxsplit=1)[0].strip()
        query = re.sub(r"^(yeni|işte|bu)\s+", "", query, flags=re.IGNORECASE)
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
    # Product-first fallback: this is only a discovery seed; Controller must verify
    # exact product URL, SKU, price and stock before Designer can create a post.
    if len(candidates) < 4:
        seed = {
            "query": "Şampuan 400 ml",
            "categories": ["personal_care"],
            "retailer_searches": [{"retailer": "Watsons", "url": "https://www.watsons.com.tr/sac-bakim/sampuanlar/sampuan/c/1062"}]
        }
        if seed["query"].casefold() not in seen:
            candidates.append({
                "query": seed["query"], "search_query": seed["query"],
                "categories": seed["categories"],
                "discovery_source": "First-party retailer category seed",
                "discovery_url": seed["retailer_searches"][0]["url"],
                "signal_type": "product_category_seed", "buying_intent_hint": True,
                "retailer_searches": seed["retailer_searches"],
                "verification_status": "Fiyat ve stok henüz doğrulanmadı",
                "next_step": "Ürün sayfası, SKU, satıcı, fiyat ve stok bilgilerini doğrula."
            })
    payload = {
        "status": "ok" if radar.get("status") == "ok" else "waiting_for_radar",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(candidates),
        "retailer_count": len(RETAILERS),
        "candidates": candidates,
        "limitations": "Trend aramaları ve haberler yalnızca keşif sinyalidir. Mağaza arama bağlantısı fiyat, stok, satıcı veya ürün varyantı kanıtı değildir; doğrulama Controller aşamasında ayrıca yapılır."
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status":payload["status"],"candidates":len(candidates),"retailers":len(RETAILERS)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
