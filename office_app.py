import json
import json
import re
from datetime import datetime, timezone
from html import unescape
from urllib.parse import urlparse

import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Daily Scope | AI Office", page_icon="🔎", layout="wide")

st.markdown("""
<style>
.stApp {background:#080D18;color:#F4F7FC}
[data-testid="stSidebar"] {background:#0D1525}
h1,h2,h3 {color:#F4F7FC}
.ds-kicker {color:#7EA9FF;font-size:11px;font-weight:800;letter-spacing:2px}
.agent {background:#111D31;border:1px solid #20314B;border-radius:14px;padding:14px;min-height:118px}
.muted {color:#91A0B8}
</style>
""", unsafe_allow_html=True)

AGENTS = [
    ("🔎", "Research Agent", "Ürün sayfalarından yapılandırılmış ürün bilgisi toplar."),
    ("📊", "Price Analyst", "Fiyatları, para birimlerini ve ürün bilgilerini karşılaştırır."),
    ("✍️", "Content Creator", "Instagram için taslak metin ve karşılaştırma özeti hazırlar."),
    ("🛡️", "Editor Agent", "Eksik veri, fiyat tarihi ve yayın risklerini kontrol eder."),
]
BRANDS = {
    "Moda": ["Zara", "Mango", "H&M", "Massimo Dutti", "Pull&Bear", "Bershka", "Stradivarius", "LC Waikiki", "DeFacto", "Koton", "Nike", "Adidas", "New Balance", "Puma", "Skechers", "Boyner"],
    "Kozmetik": ["Sephora", "Gratis", "Watsons", "The Ordinary", "CeraVe", "La Roche-Posay", "Vichy", "Bioderma", "Avène", "Nivea", "Neutrogena", "Garnier", "L'Oréal Paris", "Maybelline", "NYX", "MAC", "Estée Lauder", "Clinique", "KIKO Milano", "Rare Beauty", "Kérastase", "Olaplex", "Rimmel"],
}
RETAILERS = ["Trendyol", "Hepsiburada", "Amazon Türkiye", "n11", "Boyner", "Sephora", "Gratis", "Watsons", "Markanın resmî sitesi"]

def text_value(value):
    if isinstance(value, list):
        return text_value(value[0]) if value else ""
    if isinstance(value, dict):
        return str(value.get("name") or value.get("@id") or "")
    return str(value or "").strip()

def find_product_jsonld(node):
    if isinstance(node, list):
        for child in node:
            found = find_product_jsonld(child)
            if found:
                return found
    if isinstance(node, dict):
        kind = node.get("@type", [])
        kinds = kind if isinstance(kind, list) else [kind]
        if any("Product" in str(k) for k in kinds):
            return node
        graph = node.get("@graph")
        if graph:
            return find_product_jsonld(graph)
    return None

def parse_offer(offers):
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    if not isinstance(offers, dict):
        return "", "", ""
    price = offers.get("price") or offers.get("lowPrice") or ""
    currency = offers.get("priceCurrency") or ""
    availability = text_value(offers.get("availability")).rsplit("/", 1)[-1]
    return str(price), str(currency), availability

def inspect_product(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Güvenlik için https:// ile başlayan geçerli bir ürün bağlantısı girin.")
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1"} or host.endswith(".local"):
        raise ValueError("Yerel adreslere istek gönderilemiyor.")
    response = requests.get(
        url, timeout=15, allow_redirects=True,
        headers={"User-Agent": "DailyScopeResearch/1.0 (product metadata preview)"}
    )
    response.raise_for_status()
    html = response.text[:3_000_000]
    scripts = re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.I | re.S)
    for raw in scripts:
        try:
            data = json.loads(unescape(raw.strip()))
        except Exception:
            continue
        product = find_product_jsonld(data)
        if product:
            price, currency, availability = parse_offer(product.get("offers"))
            brand = text_value(product.get("brand"))
            image = product.get("image", "")
            if isinstance(image, list):
                image = image[0] if image else ""
            return {
                "name": text_value(product.get("name")) or "Ürün adı bulunamadı",
                "brand": brand,
                "price": price,
                "currency": currency,
                "availability": availability,
                "image": text_value(image),
                "description": text_value(product.get("description"))[:500],
                "url": response.url,
                "source": host,
                "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                "status": "Yapılandırılmış ürün verisi bulundu",
            }
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    return {
        "name": unescape(re.sub(r"\s+", " ", title.group(1))).strip() if title else "Ürün bilgisi bulunamadı",
        "brand": "", "price": "", "currency": "", "availability": "",
        "image": "", "description": "", "url": response.url, "source": host,
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "status": "Ürün şeması bulunamadı; manuel kontrol gerekli",
    }

def make_caption(products, category):
    lines = [f"DAILY SCOPE | {category.upper()} SEÇKİSİ", "", "Alışveriş yapmadan önce karşılaştır!"]
    for index, product in enumerate(products, 1):
        price = f"{product['price']} {product['currency']}".strip() or "Fiyat doğrulanamadı"
        lines.append(f"{index}. {product['name']} — {price}")
    lines += ["", "Fiyatlar kontrol anındaki bilgileri yansıtır; satın almadan önce mağazada tekrar kontrol edin.",
              "Ürün bağlantıları profilimizde / hikâyemizde."]
    return "\n".join(lines)

if "products" not in st.session_state:
    st.session_state.products = []
if "activity" not in st.session_state:
    st.session_state.activity = []

with st.sidebar:
    st.markdown('<div class="ds-kicker">DAILY SCOPE</div>', unsafe_allow_html=True)
    st.title("AI Ofis")
    st.caption("SEE MORE. SPEND SMARTER.")
    page = st.radio("ÇALIŞMA ALANI", ["Ofis Panosu", "Ürün Araştırma", "Karşılaştırma & İçerik", "Marka Havuzu", "Görev Günlüğü"])
    st.divider()
    st.caption("İlk sürüm · İnsan onaylı çalışma")
    st.success("Yayınlama kapalı — kontrol sende")

st.markdown('<div class="ds-kicker">AI RESEARCH & MEDIA OFFICE</div>', unsafe_allow_html=True)
st.title("Daily Scope")
st.caption("Senin için araştırıyoruz. Karşılaştırıyoruz. Daha iyi seçimi buluyoruz.")

products = st.session_state.products

if page == "Ofis Panosu":
    c1,c2,c3 = st.columns(3)
    c1.metric("Araştırılan ürün", len(products))
    c2.metric("Fiyatı bulunan", sum(bool(p.get("price")) for p in products))
    c3.metric("Onay bekleyen içerik", 0)
    st.subheader("Dijital ekip")
    cols = st.columns(4)
    for col, (emoji, name, desc) in zip(cols, AGENTS):
        with col:
            st.markdown(f'<div class="agent"><div style="font-size:26px">{emoji}</div><b>{name}</b><p class="muted" style="font-size:12px">{desc}</p><span class="muted">Hazır · Görev bekliyor</span></div>', unsafe_allow_html=True)
    st.subheader("İş akışı")
    st.markdown("**1. Araştırma** → **2. Fiyat analizi** → **3. İçerik taslağı** → **4. Editör kontrolü** → **5. Senin onayın**")
    st.info("Bu MVP ürün sayfalarındaki Schema.org / JSON-LD ürün verisini okuyabilir. Her site bu veriyi sunmaz; fiyat bulunamazsa manuel doğrulama gerekir. Otomatik ve sürekli tarama henüz etkin değil.")

elif page == "Ürün Araştırma":
    st.subheader("Ürün araştırma masası")
    st.write("Ürün sayfalarının bağlantılarını satır satır ekle. Sistem izin verilen herkese açık ürün metaverisini kontrol etmeyi dener.")
    category = st.selectbox("Kategori", ["Kozmetik", "Kadın giyim", "Erkek giyim", "Ayakkabı & spor", "Parfüm", "Çanta & aksesuar", "Ev & yaşam", "Elektronik", "Diğer"])
    urls = st.text_area("Ürün bağlantıları", placeholder="https://www.ornek.com/urun-1\nhttps://www.ornek.com/urun-2", height=140)
    if st.button("Araştırmayı başlat", type="primary"):
        candidates = [u.strip() for u in urls.splitlines() if u.strip()]
        if not candidates:
            st.warning("En az bir ürün bağlantısı ekle.")
        else:
            for url in candidates[:10]:
                try:
                    item = inspect_product(url)
                    item["category"] = category
                    st.session_state.products = [p for p in st.session_state.products if p["url"] != item["url"]] + [item]
                    st.session_state.activity.insert(0, {"time": item["checked_at"], "agent": "Research Agent", "task": "Ürün bağlantısı incelendi", "result": item["status"]})
                    if item.get("price") and item.get("name") and item.get("name") != "Ürün bilgisi bulunamadı":
                        st.success(f"Ürün verisi alındı: {item['name']} · {item['price']} {item['currency']}")
                    else:
                        st.warning(f"Bağlantıya erişildi ancak ürün adı/fiyatı doğrulanamadı: {item['status']}. Bu kayıt karşılaştırmada kullanılmamalı.")
                except Exception as exc:
                    st.session_state.activity.insert(0, {"time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "agent": "Research Agent", "task": url, "result": f"Hata: {exc}"})
                    st.error(f"{url} — {exc}")
    st.divider()
    st.subheader("Otomatik okunamayan ürün için manuel kayıt")
    st.caption("Bazı pazaryerleri ürün verisini otomatik okumaya izin vermez veya JSON-LD sunmaz. Ürün bilgisini mağaza sayfasından kontrol ederek buraya girebilirsin.")
    with st.form("manual_product_form", clear_on_submit=True):
        manual_name = st.text_input("Ürün adı")
        manual_brand = st.text_input("Marka")
        manual_price = st.number_input("Görünen satış fiyatı (TL)", min_value=0.0, step=1.0)
        manual_seller = st.text_input("Mağaza / satıcı", value="Trendyol")
        manual_url = st.text_input("Ürün bağlantısı")
        manual_submit = st.form_submit_button("Kontrol ettiğim ürünü kaydet")
        if manual_submit:
            parsed_manual = urlparse(manual_url.strip())
            if not manual_name.strip() or not manual_url.strip() or parsed_manual.scheme != "https" or not parsed_manual.netloc:
                st.error("Ürün adı ve https:// ile başlayan geçerli ürün bağlantısı zorunludur.")
            elif manual_price <= 0:
                st.error("Karşılaştırmaya eklemek için mağazada görünen fiyatı gir.")
            else:
                now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                manual_item = {
                    "name": manual_name.strip(), "brand": manual_brand.strip(),
                    "price": f"{manual_price:.2f}", "currency": "TRY",
                    "availability": "Manuel kontrol", "image": "", "description": "",
                    "url": manual_url.strip(), "source": manual_seller.strip() or parsed_manual.hostname,
                    "checked_at": now, "status": "Manuel girildi; kullanıcı tarafından kontrol edildi",
                    "category": category, "verified_manually": True,
                }
                st.session_state.products = [p for p in st.session_state.products if p["url"] != manual_item["url"]] + [manual_item]
                st.session_state.activity.insert(0, {"time": now, "agent": "Human Manager", "task": "Manuel ürün kaydı", "result": manual_item["name"]})
                st.success("Ürün manuel kontrol kaydıyla eklendi.")
    products = st.session_state.products
    if products:
        st.subheader("Araştırma sonuçları")
        st.dataframe(pd.DataFrame(products)[["name","brand","price","currency","availability","source","checked_at","status"]], use_container_width=True, hide_index=True)

elif page == "Karşılaştırma & İçerik":
    st.subheader("Karşılaştırma ve içerik masası")
    if not products:
        st.info("Önce Ürün Araştırma alanından ürün ekle.")
    else:
        df = pd.DataFrame(products)
        st.dataframe(df[["name","brand","price","currency","availability","source"]], use_container_width=True, hide_index=True)
        st.caption("Farklı para birimlerini doğrudan kıyaslamayın. Aynı ürünün farklı satıcılarını veya gerçekten benzer ürünleri ayrıca doğrulayın.")
        category = st.selectbox("İçerik kategorisi", sorted({p.get("category","Diğer") for p in products}))
        caption = make_caption([p for p in products if p.get("category") == category], category)
        st.text_area("Instagram açıklama taslağı", value=caption, height=220)
        st.warning("Bu içerik yalnızca taslaktır. Fiyatları, ürün eşdeğerliğini, görsel kullanım haklarını ve bağlantıları kontrol etmeden yayınlama.")
        if st.button("Editör kontrolüne gönder"):
            st.session_state.activity.insert(0, {"time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "agent": "Content Creator", "task": "Instagram taslağı oluşturuldu", "result": "İnsan editör onayı bekliyor"})
            st.success("Taslak görev günlüğüne eklendi. Otomatik paylaşım yapılmadı.")

elif page == "Marka Havuzu":
    st.subheader("İzlenecek marka havuzu")
    for category, brands in BRANDS.items():
        with st.expander(f"{category} · {len(brands)} marka", expanded=True):
            st.write(" · ".join(brands))
    st.subheader("Araştırma yapılabilecek mağazalar")
    st.write("Trendyol · Hepsiburada · Amazon Türkiye · n11 · Boyner · Sephora · Gratis · Watsons · Resmî marka mağazaları")
    st.caption("Marka listesi takip kapsamını gösterir; bu sitelerin tamamına otomatik erişim veya veri çekme izni bulunduğu anlamına gelmez.")

elif page == "Görev Günlüğü":
    st.subheader("Ajan görev günlüğü")
    if st.session_state.activity:
        st.dataframe(pd.DataFrame(st.session_state.activity), use_container_width=True, hide_index=True)
    else:
        st.info("Henüz görev çalıştırılmadı.")

st.divider()
st.caption("DAILY SCOPE · AI destekli araştırma · Fiyatlar değişebilir · Yayın öncesi insan kontrolü zorunludur.")
