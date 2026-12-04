import json
import io
import textwrap
import time
from PIL import Image, ImageDraw, ImageFont
import re
import ipaddress
import socket
from urllib.parse import urljoin
from datetime import datetime, timezone
from html import unescape
from urllib.parse import urlparse

import pandas as pd
import requests
import streamlit as st

try:
    from supabase import create_client
except Exception:
    create_client = None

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

@st.cache_resource(show_spinner=False)
def get_supabase():
    if create_client is None:
        return None, "supabase paketi bulunamadı"
    try:
        url = st.secrets.get("SUPABASE_URL", "")
        key = st.secrets.get("SUPABASE_KEY", "")
        if not url or not key:
            return None, "Streamlit Secrets içinde SUPABASE_URL / SUPABASE_KEY tanımlı değil"
        return create_client(url, key), "Bağlandı"
    except Exception as exc:
        return None, f"Supabase bağlantı hatası: {type(exc).__name__}: {exc}"

def db_load_products(client):
    if client is None:
        return []
    try:
        rows = client.table("ds_products").select("*").order("updated_at", desc=True).limit(500).execute().data or []
        return [{
            "name": row.get("name", ""), "brand": row.get("brand") or "",
            "price": str(row.get("latest_price") or ""), "currency": row.get("currency") or "TRY",
            "availability": row.get("availability") or "", "image": row.get("image_url") or "",
            "description": row.get("description") or "", "url": row.get("product_url") or "",
            "source": row.get("seller") or row.get("source_host") or "",
            "checked_at": row.get("checked_at") or "", "status": row.get("status") or "",
            "category": row.get("category") or "Diğer",
            "verified_manually": bool(row.get("verified_manually")),
        } for row in rows]
    except Exception:
        return []


def make_social_slide(product, index, total):
    image = Image.new("RGB", (1080, 1350), (8, 16, 34))
    draw = ImageDraw.Draw(image)
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 66)
        body_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 38)
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 27)
    except Exception:
        title_font, body_font, small_font = ImageFont.load_default(), ImageFont.load_default(), ImageFont.load_default()
    draw.rounded_rectangle((64, 64, 1016, 1286), radius=42, outline=(43, 91, 155), width=3)
    draw.text((100, 110), "DAILY SCOPE", font=small_font, fill=(122, 174, 255))
    draw.text((100, 185), f"ÜRÜN RADARI  ·  {index+1}/{total}", font=small_font, fill=(174, 192, 218))
    y = 330
    name = product.get("name") or "Ürün"
    for line in textwrap.wrap(name, width=22):
        draw.text((100, y), line, font=title_font, fill=(247, 249, 253))
        y += 88
    y += 50
    price = product.get("price") or "Fiyat kontrol edilmeli"
    currency = product.get("currency") or "TRY"
    draw.text((100, y), f"{price} {currency}", font=title_font, fill=(117, 190, 255))
    y += 120
    draw.text((100, y), f"Marka: {product.get('brand') or 'Belirtilmedi'}", font=body_font, fill=(211, 222, 240))
    y += 68
    draw.text((100, y), f"Mağaza: {product.get('source') or 'Belirtilmedi'}", font=body_font, fill=(211, 222, 240))
    y += 110
    draw.text((100, y), "Fiyatlar değişebilir. Satın almadan önce kontrol et.", font=small_font, fill=(174, 192, 218))
    draw.text((100, 1180), "SEE MORE. SPEND SMARTER.", font=small_font, fill=(122, 174, 255))
    draw.text((100, 1230), "dailyscope.world", font=small_font, fill=(174, 192, 218))
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=92, optimize=True)
    return output.getvalue()

def instagram_publish_carousel(client, products, caption):
    token = str(st.secrets.get("INSTAGRAM_ACCESS_TOKEN", "")).strip()
    ig_user_id = str(st.secrets.get("INSTAGRAM_USER_ID", "17841411996389216")).strip()
    graph_version = str(st.secrets.get("META_GRAPH_VERSION", "v24.0")).strip()
    if not token:
        return False, "Instagram bağlantısı hazır değil. Streamlit Secrets içine INSTAGRAM_ACCESS_TOKEN eklenmeli."
    if not ig_user_id:
        return False, "INSTAGRAM_USER_ID tanımlı değil."
    if len(products) < 2 or len(products) > 10:
        return False, "Carousel için 2–10 ürün gerekir."
    bucket = "ds-social-media"
    try:
        try:
            client.storage.create_bucket(bucket, options={"public": True})
        except Exception:
            pass
        public_urls = []
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        for index, product in enumerate(products):
            image_bytes = make_social_slide(product, index, len(products))
            path = f"instagram/{stamp}/slide-{index+1}.jpg"
            client.storage.from_(bucket).upload(
                path, image_bytes,
                file_options={"content-type": "image/jpeg", "upsert": "true"}
            )
            public = client.storage.from_(bucket).get_public_url(path)
            if isinstance(public, dict):
                public = public.get("publicUrl") or public.get("publicURL") or public.get("public_url")
            if not public or not str(public).startswith("https://"):
                raise RuntimeError("Supabase Storage public URL alınamadı.")
            public_urls.append(str(public))
        base = f"https://graph.facebook.com/{graph_version}"
        def wait_until_ready(container_id):
            for _ in range(30):
                check = requests.get(
                    f"{base}/{container_id}",
                    params={"fields": "status_code,status", "access_token": token},
                    timeout=20,
                )
                check.raise_for_status()
                state = check.json().get("status_code")
                if state == "FINISHED":
                    return
                if state == "ERROR":
                    raise RuntimeError(f"Instagram media processing failed: {check.text[:400]}")
                time.sleep(2)
            raise TimeoutError("Instagram media processing timed out.")

        child_ids = []
        for image_url in public_urls:
            response = requests.post(
                f"{base}/{ig_user_id}/media",
                data={"image_url": image_url, "is_carousel_item": "true", "access_token": token},
                timeout=45,
            )
            response.raise_for_status()
            child_id = response.json()["id"]
            wait_until_ready(child_id)
            child_ids.append(child_id)
        parent = requests.post(
            f"{base}/{ig_user_id}/media",
            data={"media_type": "CAROUSEL", "children": ",".join(child_ids),
                  "caption": caption[:2200], "access_token": token},
            timeout=45,
        )
        parent.raise_for_status()
        creation_id = parent.json()["id"]
        wait_until_ready(creation_id)
        published = requests.post(
            f"{base}/{ig_user_id}/media_publish",
            data={"creation_id": creation_id, "access_token": token},
            timeout=60,
        )
        published.raise_for_status()
        media_id = published.json()["id"]
        return True, f"Instagram gönderisi yayınlandı. Media ID: {media_id}"
    except requests.HTTPError as exc:
        detail = ""
        try:
            detail = exc.response.text[:800]
        except Exception:
            pass
        return False, f"Instagram Graph API hatası: {detail or str(exc)}"
    except Exception as exc:
        return False, f"Yayınlama hatası: {type(exc).__name__}: {str(exc)[:500]}"


def db_save_product(client, item):
    if client is None:
        return False, "Supabase bağlı değil"
    try:
        price_value = float(str(item.get("price") or "").replace(",", "."))
    except Exception:
        price_value = None
    host = urlparse(item.get("url", "")).hostname or ""
    row = {
        "product_url": item["url"], "name": item.get("name") or "İsimsiz ürün",
        "brand": item.get("brand") or None, "category": item.get("category") or "Diğer",
        "seller": item.get("source") or None, "source_host": host,
        "image_url": item.get("image") or None, "description": item.get("description") or None,
        "availability": item.get("availability") or None, "latest_price": price_value,
        "currency": item.get("currency") or "TRY", "status": item.get("status") or None,
        "verified_manually": bool(item.get("verified_manually")),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        saved = client.table("ds_products").upsert(row, on_conflict="product_url").execute()
        product_id = saved.data[0]["id"] if saved.data else None
        if product_id:
            client.table("ds_price_observations").insert({
                "product_id": product_id, "price": price_value,
                "currency": item.get("currency") or "TRY",
                "seller": item.get("source") or None, "source": host,
                "verification_method": "manual" if item.get("verified_manually") else "jsonld",
            }).execute()
        return True, "Supabase'e kaydedildi"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"

def db_log_activity(client, agent, task, result):
    if client is None:
        return
    try:
        client.table("ds_agent_activity").insert({
            "agent": agent, "task": task, "result": str(result)[:2000]
        }).execute()
    except Exception:
        pass

def db_load_activity(client, limit=100):
    if client is None:
        return []
    try:
        return client.table("ds_agent_activity").select("*").order("created_at", desc=True).limit(limit).execute().data or []
    except Exception:
        return []

def db_load_candidates(client, category=None, limit=3000):
    if client is None:
        return []
    try:
        query = client.table("ds_product_candidates").select("*").order("category").order("brand").limit(limit)
        if category and category != "Tüm kategoriler":
            query = query.eq("category", category)
        return query.execute().data or []
    except Exception:
        return []

def db_create_task(client, task):
    if client is None:
        return False, "Supabase bağlı değil"
    try:
        client.table("ds_agent_tasks").insert(task).execute()
        return True, "Görev kuyruğa eklendi"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"

def db_get_tasks(client):
    if client is None:
        return []
    try:
        return client.table("ds_agent_tasks").select("*").order("created_at", desc=True).limit(200).execute().data or []
    except Exception:
        return []

def db_update_task(client, task_id, status, result=None):
    if client is None:
        return False, "Supabase bağlı değil"
    payload = {"status": status}
    if status == "Çalışıyor":
        payload["started_at"] = datetime.now(timezone.utc).isoformat()
    if status in ("Tamamlandı", "Hata"):
        payload["completed_at"] = datetime.now(timezone.utc).isoformat()
    if result is not None:
        payload["result"] = result
    try:
        client.table("ds_agent_tasks").update(payload).eq("id", task_id).execute()
        return True, "Görev güncellendi"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"

def run_task(task, client):
    catalog = db_load_products(client)
    category = (task.get("category") or "").casefold()
    brand = (task.get("brand") or "").casefold()
    matches = [p for p in catalog
               if (not category or category in (p.get("category") or "").casefold())
               and (not brand or brand in (p.get("brand") or "").casefold()
                    or brand in (p.get("name") or "").casefold())]
    task_type = task.get("task_type", "")
    if task_type == "Marka / ürün araştırması":
        if not matches:
            return "Tamamlandı", "Katalogda eşleşen ürün yok. Yeni ürün keşfi için izinli veri kaynağı/API bağlantısı gerekiyor."
        refreshed, failed = [], []
        for item in matches[:10]:
            url = (item.get("url") or "").strip()
            if not url:
                failed.append(f"{item.get('name')}: ürün bağlantısı yok")
                continue
            try:
                fresh = inspect_product(url)
                if fresh.get("name") == "Ürün bilgisi bulunamadı" or fresh.get("status") != "Yapılandırılmış ürün verisi bulundu":
                    failed.append(f"{item.get('name')}: yapılandırılmış ürün verisi bulunamadı; manuel kontrol gerekli")
                    continue
                fresh["category"] = item.get("category") or task.get("category") or "Diğer"
                fresh["verified_manually"] = False
                ok, message = db_save_product(client, fresh)
                if ok:
                    refreshed.append(f"{fresh['name']} | {fresh.get('price') or 'Fiyat yok'} {fresh.get('currency') or ''} | {fresh.get('source')}")
                else:
                    failed.append(f"{item.get('name')}: kayıt hatası ({message})")
            except Exception as exc:
                failed.append(f"{item.get('name')}: {type(exc).__name__} — {str(exc)[:180]}")
        lines = [f"Bağlantısı kontrol edilen ürün: {min(len(matches), 10)}", f"Verisi yenilenen: {len(refreshed)}"]
        lines += ["Güncellenenler:"] + [f"- {x}" for x in refreshed]
        if failed:
            lines += ["Kontrol gerekenler:"] + [f"- {x}" for x in failed]
        lines.append("Not: Yalnızca ürün sayfasının sunduğu Product/JSON-LD verisi alındı; fiyat ve stok satın almadan önce mağazada doğrulanmalı.")
        return "Tamamlandı", "\\n".join(lines)
    if task_type == "Fiyat karşılaştırması":
        priced = []
        for p in matches:
            try: priced.append((float(str(p.get("price")).replace(",", ".")), p))
            except Exception: pass
        currencies = {p.get("currency") or "TRY" for _,p in priced}
        if len(priced) < 2:
            return "Tamamlandı", f"En az iki fiyatlı ürün gerekli. Eşleşme: {len(matches)}, fiyatlı: {len(priced)}."
        if len(currencies) != 1:
            return "Tamamlandı", "Farklı para birimleri bulundu; kur dönüşümü olmadan sıralama yapılmadı."
        priced.sort(key=lambda x:x[0])
        lines = [f"{p['name']}: {value:.2f} {p.get('currency') or 'TRY'} — {p.get('source') or 'Satıcı belirtilmemiş'}" for value,p in priced]
        return "Tamamlandı", "\\n".join(lines)
    if task_type == "Instagram içerik taslağı":
        if not matches: return "Tamamlandı", "Taslak için eşleşen kayıt bulunamadı."
        return "Tamamlandı", make_caption(matches[:10], task.get("category") or "Ürünler")
    if task_type == "Editör doğrulaması":
        if not matches: return "Tamamlandı", "Kontrol edilecek eşleşen kayıt bulunamadı."
        issues=[]
        for p in matches:
            if not p.get("name"): issues.append("Ürün adı eksik")
            if not p.get("url","").startswith("https://"): issues.append(f"{p.get('name')}: bağlantı eksik")
            if not p.get("price"): issues.append(f"{p.get('name')}: fiyat yok")
            if not p.get("checked_at"): issues.append(f"{p.get('name')}: kontrol tarihi yok")
        return "Tamamlandı", ("Kontrol notları:\\n- " + "\\n- ".join(issues)) if issues else f"{len(matches)} ürün temel kontrollerden geçti; güncel fiyat ve ürün eşdeğerliği ayrıca doğrulanmalı."
    return "Hata", "Bilinmeyen görev türü."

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

def _validate_public_url(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Yalnızca kullanıcı bilgisi içermeyen HTTPS ürün bağlantıları kabul edilir.")
    host = parsed.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError("Yerel adreslere istek gönderilemiyor.")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except socket.gaierror:
        raise ValueError("Alan adı çözümlenemedi.")
    if not addresses or any(not ipaddress.ip_address(addr).is_global for addr in addresses):
        raise ValueError("Özel veya yerel ağ adreslerine istek gönderilemiyor.")
    return parsed

def inspect_product(url):
    current_url = url
    response = None
    for _ in range(5):
        parsed = _validate_public_url(current_url)
        response = requests.get(
            current_url, timeout=15, allow_redirects=False, stream=True,
            headers={"User-Agent": "DailyScopeResearch/1.0 (product metadata preview)"}
        )
        if response.is_redirect:
            location = response.headers.get("Location")
            response.close()
            if not location:
                raise ValueError("Yönlendirme adresi bulunamadı.")
            current_url = urljoin(current_url, location)
            continue
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
            response.close()
            raise ValueError("Bağlantı bir HTML ürün sayfası değil.")
        chunks, total = [], 0
        for chunk in response.iter_content(16384, decode_unicode=True):
            if not chunk:
                continue
            if isinstance(chunk, bytes):
                chunk = chunk.decode(response.encoding or "utf-8", errors="replace")
            total += len(chunk)
            if total > 3_000_000:
                response.close()
                raise ValueError("Ürün sayfası boyut sınırını aşıyor.")
            chunks.append(chunk)
        html = "".join(chunks)
        response_url = response.url
        response.close()
        break
    else:
        raise ValueError("Çok fazla yönlendirme yapıldı.")
    host = urlparse(response_url).hostname or ""
    scripts = re.findall(r"<script[^>]*type=['\"]application/ld\\+json['\"][^>]*>(.*?)</script>", html, re.I | re.S)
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
                "brand": brand, "price": price, "currency": currency,
                "availability": availability, "image": text_value(image),
                "description": text_value(product.get("description"))[:500],
                "url": response_url, "source": host,
                "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                "status": "Yapılandırılmış ürün verisi bulundu",
            }
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    return {
        "name": unescape(re.sub(r"\\s+", " ", title.group(1))).strip() if title else "Ürün bilgisi bulunamadı",
        "brand": "", "price": "", "currency": "", "availability": "",
        "image": "", "description": "", "url": response_url, "source": host,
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

db, db_status = get_supabase()

if "products" not in st.session_state:
    st.session_state.products = db_load_products(db)
if "activity" not in st.session_state:
    st.session_state.activity = []

with st.sidebar:
    st.markdown('<div class="ds-kicker">DAILY SCOPE</div>', unsafe_allow_html=True)
    st.title("AI Ofis")
    st.caption("SEE MORE. SPEND SMARTER.")
    page = st.radio("ÇALIŞMA ALANI", ["Ofis Panosu", "Görev Merkezi", "Ürün Araştırma", "Aday Havuzu", "Karşılaştırma & İçerik", "Yayın Merkezi", "Marka Havuzu", "Görev Günlüğü"])
    st.divider()
    st.caption("Daily Scope AI Office · Araştırma, içerik ve yayın yönetimi")
    st.success("Instagram yayın altyapısı hazır olduğunda Yayın Merkezi üzerinden paylaşım yapılabilir.")

st.markdown('<div class="ds-kicker">AI RESEARCH & MEDIA OFFICE</div>', unsafe_allow_html=True)
st.title("Daily Scope")
st.caption("Senin için araştırıyoruz. Karşılaştırıyoruz. Daha iyi seçimi buluyoruz.")

products = st.session_state.products

if page == "Ofis Panosu":
    task_rows = db_get_tasks(db)
    waiting = sum(t.get("status") == "Bekliyor" for t in task_rows)
    running = sum(t.get("status") == "Çalışıyor" for t in task_rows)
    completed = sum(t.get("status") == "Tamamlandı" for t in task_rows)
    k1,k2,k3 = st.columns(3)
    k1.metric("Bekleyen görev", waiting)
    k2.metric("Çalışan görev", running)
    k3.metric("Tamamlanan görev", completed)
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
    st.markdown("**1. Araştırma** → **2. Fiyat analizi** → **3. İçerik taslağı** → **4. Yayın kontrolü** → **5. Instagram**")
    st.info("Araştırma ajanı GitHub Actions üzerinden 6 saatte bir ürün kataloğunu yeniler. Manuel web araştırması CSV kayıtları da Supabase kataloğuna aktarılır.")

elif page == "Görev Merkezi":
    st.subheader("Ajan görev merkezi")
    st.caption("Görevler kayıtlı ürün kataloğunda çalışır. Harici mağazalarda yeni ürün keşfi için ayrıca izinli kaynak bağlantısı gerekir.")
    with st.form("new_agent_task", clear_on_submit=True):
        task_agent = st.selectbox("Görevi ata", ["Research Agent", "Price Analyst", "Content Creator", "Editor Agent"])
        task_type = st.selectbox("Görev türü", ["Marka / ürün araştırması", "Fiyat karşılaştırması", "Instagram içerik taslağı", "Editör doğrulaması"])
        task_category = st.selectbox("Kategori", ["Kozmetik", "Moda", "Ayakkabı & spor", "Parfüm", "Ev & yaşam", "Elektronik", "Diğer"])
        brand_options = BRANDS["Kozmetik"] if task_category == "Kozmetik" else BRANDS["Moda"] if task_category == "Moda" else []
        task_brand = st.selectbox("Marka (isteğe bağlı)", ["Seçilmedi"] + brand_options) if brand_options else st.text_input("Marka / mağaza (isteğe bağlı)")
        task_brief = st.text_area("Görev notu", placeholder="Örn. CeraVe nemlendirici ürünlerini ve güncel kampanyalarını araştır.")
        create_task = st.form_submit_button("Görevi kuyruğa ekle", type="primary")
        if create_task:
            task = {"agent": task_agent, "task_type": task_type, "category": task_category,
                    "brand": "" if task_brand == "Seçilmedi" else task_brand,
                    "brief": task_brief, "status": "Bekliyor"}
            ok, message = db_create_task(db, task)
            if ok:
                db_log_activity(db, task_agent, task_type, task_brief or task_category)
                st.success(message)
                st.rerun()
            else:
                st.error(message)
    st.divider()
    st.subheader("Görev kuyruğu")
    task_rows = db_get_tasks(db)
    if not task_rows:
        st.info("Henüz görev yok. Önce yukarıdan bir görev oluştur.")
    for task in task_rows:
        with st.container(border=True):
            left, right = st.columns([4,1])
            with left:
                st.markdown(f"**{task.get('task_type')}** · {task.get('agent')}")
                st.caption(f"{task.get('category')} · {task.get('brand') or 'Marka belirtilmedi'} · {task.get('status')}")
                if task.get("brief"):
                    st.write(task["brief"])
                if task.get("result"):
                    st.caption(f"Sonuç: {task['result']}")
            with right:
                if task.get("status") == "Bekliyor":
                    if st.button("Görevi çalıştır", key=f"run_{task['id']}"):
                        ok,msg=db_update_task(db,task["id"],"Çalışıyor")
                        if ok:
                            status,result=run_task(task,db)
                            done,done_msg=db_update_task(db,task["id"],status,result)
                            db_log_activity(db,task.get("agent","Agent"),task.get("task_type","Görev"),result)
                            if done: st.rerun()
                            else: st.error(done_msg)
                        else: st.error(msg)
                elif task.get("status") == "Çalışıyor":
                    st.info("Görev çalışıyor. Sonucu görmek için sayfayı yenile.")
    if db is None:
        st.warning(f"Görev merkezi için veritabanı bağlantısı gerekli: {db_status}")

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
                    db_ok, db_message = db_save_product(db, item)
                    st.session_state.activity.insert(0, {"time": item["checked_at"], "agent": "Research Agent", "task": "Ürün bağlantısı incelendi", "result": f"{item['status']} · {db_message}"})
                    db_log_activity(db, "Research Agent", "Ürün bağlantısı incelendi", f"{item['name']} · {item['status']} · {db_message}")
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
                db_ok, db_message = db_save_product(db, manual_item)
                st.session_state.activity.insert(0, {"time": now, "agent": "Human Manager", "task": "Manuel ürün kaydı", "result": f"{manual_item['name']} · {db_message}"})
                db_log_activity(db, "Human Manager", "Manuel ürün kaydı", f"{manual_item['name']} · {db_message}")
                if db_ok:
                    st.success("Ürün kaydedildi ve Supabase'e yazıldı.")
                else:
                    st.warning(f"Ürün bu oturumda eklendi; kalıcı kayıt yapılamadı: {db_message}")
    products = st.session_state.products
    if products:
        st.subheader("Araştırma sonuçları")
        st.dataframe(pd.DataFrame(products)[["name","brand","price","currency","availability","source","checked_at","status"]], use_container_width=True, hide_index=True)


elif page == "Aday Havuzu":
    st.subheader("Otomatik araştırma aday havuzu")
    st.caption("Bu kayıtlar ürün veya doğrulanmış fiyat değildir; araştırma için hazırlanmış arama ifadeleridir.")
    if db is None:
        st.error(f"Supabase bağlantısı gerekli: {db_status}")
    else:
        all_candidates = db_load_candidates(db, limit=3000)
        if not all_candidates:
            st.warning("Aday kaydı bulunamadı. GitHub Actions Research Agent çalışıp adayları Supabase'e yüklemeli.")
        else:
            categories = ["Tüm kategoriler"] + sorted({row.get("category", "Diğer") for row in all_candidates})
            selected_category = st.selectbox("Kategori filtresi", categories)
            visible = db_load_candidates(db, selected_category, limit=3000)
            m1, m2, m3 = st.columns(3)
            m1.metric("Toplam aday", len(all_candidates))
            m2.metric("Filtrelenmiş aday", len(visible))
            m3.metric("Ürüne dönüşen aday", sum(bool(row.get("product_url")) for row in all_candidates))
            st.dataframe(pd.DataFrame(visible)[["candidate_id", "category", "brand", "search_phrase", "status", "product_url"]], use_container_width=True, hide_index=True)
            st.divider()
            st.subheader("Adayı araştırma görevine aktar")
            candidate_options = {f"{row['brand']} · {row['search_phrase']}": row for row in visible}
            if candidate_options:
                selected_label = st.selectbox("Araştırılacak aday", list(candidate_options.keys()))
                selected = candidate_options[selected_label]
                st.info("Seçilen arama ifadesi görev kuyruğuna aktarılır. Bağlı yetkili mağaza feed'i bulunmadığından bu işlem tek başına ürün/fiyat keşfi yapmaz.")
                if st.button("Research Agent görevine ekle", type="primary"):
                    task = {
                        "agent": "Research Agent",
                        "task_type": "Marka / ürün araştırması",
                        "category": selected.get("category") or "Diğer",
                        "brand": selected.get("brand") or "",
                        "brief": f"Aday: {selected.get('search_phrase')} | Aday ID: {selected.get('candidate_id')}. Yalnızca izinli kaynak/API varsa araştır; doğrulanmamış fiyat veya ürün kaydı oluşturma.",
                        "status": "Bekliyor",
                    }
                    ok, message = db_create_task(db, task)
                    if ok:
                        db_log_activity(db, "Research Agent", "Aday görev kuyruğuna aktarıldı", selected.get("search_phrase"))
                        st.success("Aday görev kuyruğuna eklendi.")
                    else:
                        st.error(message)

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
            db_log_activity(db, "Content Creator", "Instagram taslağı oluşturuldu", "İnsan editör onayı bekliyor")
            st.success("Taslak görev günlüğüne eklendi. Otomatik paylaşım yapılmadı.")


elif page == "Yayın Merkezi":
    st.subheader("Instagram yayın merkezi")
    st.caption("Daily Scope için özgün tasarlanmış ürün carousel görsellerini Instagram Graph API üzerinden yayınlar.")
    token_ready = bool(str(st.secrets.get("INSTAGRAM_ACCESS_TOKEN", "")).strip())
    ig_id = str(st.secrets.get("INSTAGRAM_USER_ID", "17841411996389216"))
    c1, c2 = st.columns(2)
    c1.metric("Instagram hesabı", "@dailyscope.world")
    c2.metric("API bağlantısı", "Bağlı" if token_ready else "Token gerekli")
    if not token_ready:
        st.warning("Tek eksik bağlantı: Instagram erişim token'ı. Token değerini sohbete veya GitHub'a yazma. Streamlit Cloud → App settings → Secrets alanına şu satırları güvenli biçimde ekle:")
        st.code('INSTAGRAM_ACCESS_TOKEN = "META_LONG_LIVED_ACCESS_TOKEN"\nINSTAGRAM_USER_ID = "17841411996389216"\nMETA_GRAPH_VERSION = "v24.0"', language="toml")
        st.caption("Meta uygulamasında instagram_basic ve instagram_content_publish izinleri bulunan, süresi geçmemiş uzun ömürlü token kullanılmalı.")
    eligible = [p for p in products if p.get("url", "").startswith("https://") and p.get("price") and p.get("currency") == "TRY"]
    if len(eligible) < 2:
        st.info("Carousel için en az iki fiyatlı ve ürün bağlantılı kayıt gerekli.")
    else:
        options = {f"{p.get('brand') or ''} · {p.get('name')} · {p.get('price')} TL": p for p in eligible}
        chosen_labels = st.multiselect("Carousel ürünleri (2–10)", list(options.keys()), default=list(options.keys())[:min(5, len(options))])
        chosen = [options[label] for label in chosen_labels]
        default_caption = "🔎 Daily Scope ürün radarı\n\nSenin için araştırdık, fiyatları kontrol ettik. Fiyatlar değişebilir; satın almadan önce mağaza sayfasını kontrol et.\n\nSee More. Spend Smarter.\n\n#DailyScope #ÜrünKeşfi #FiyatKarşılaştırma"
        caption = st.text_area("Gönderi açıklaması", value=default_caption, height=150)
        if st.button("Instagram'da şimdi yayınla", type="primary", disabled=(not token_ready or len(chosen) < 2 or len(chosen) > 10)):
            ok, message = instagram_publish_carousel(db, chosen, caption)
            if ok:
                st.success(message)
                db_log_activity(db, "Publisher Agent", "Instagram carousel yayınlandı", message)
            else:
                st.error(message)
                db_log_activity(db, "Publisher Agent", "Instagram yayınlama hatası", message)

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
    st.caption("Streamlit ve GitHub Actions ajanlarının Supabase'e yazdığı kalıcı kayıtlar.")
    stored_activity = db_load_activity(db)
    if stored_activity:
        activity_df = pd.DataFrame(stored_activity).rename(columns={
            "created_at": "Zaman", "agent": "Ajan", "task": "Görev", "result": "Sonuç"
        })
        visible_cols = [c for c in ["Zaman", "Ajan", "Görev", "Sonuç"] if c in activity_df.columns]
        st.dataframe(activity_df[visible_cols], use_container_width=True, hide_index=True)
    elif st.session_state.activity:
        st.dataframe(pd.DataFrame(st.session_state.activity), use_container_width=True, hide_index=True)
    else:
        st.info("Henüz kalıcı görev kaydı bulunmuyor.")

st.divider()
if db is None:
    st.caption(f"Kalıcı veritabanı: {db_status}. Supabase SQL şemasını kurduktan sonra Streamlit Secrets ayarlarını ekleyin.")
else:
    st.caption(f"Kalıcı veritabanı: {db_status}")
st.caption("DAILY SCOPE · AI destekli araştırma · Fiyatlar değişebilir · Yayınlanan içeriklerin fiyat ve ürün bağlantıları yeniden kontrol edilmelidir.")

# Validated by the Daily Scope Office Check workflow.
