
import re, html, hashlib
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import feedparser
import pandas as pd
import streamlit as st

try:
    from supabase import create_client
except Exception:
    create_client = None

st.set_page_config(page_title="Daily Scope World", page_icon="🌐", layout="wide")

APP_VERSION = "V5.0"
SOURCES = [
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "WORLD", 9.5),
    ("The Guardian World", "https://www.theguardian.com/world/rss", "WORLD", 9.0),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "BUSINESS", 8.8),
    ("TechCrunch", "https://techcrunch.com/feed/", "TECH", 8.5),
    ("ScienceDaily", "https://www.sciencedaily.com/rss/all.xml", "DISCOVER", 8.5),
]

st.markdown("""
<style>
.stApp{background:#080D18;color:#F4F7FC}
[data-testid="stSidebar"]{background:#0D1525}
h1,h2,h3{color:#F4F7FC}
.ds-kicker{color:#7EA9FF;font-size:11px;font-weight:800;letter-spacing:2px}
.ds-card{background:#111D31;border:1px solid #20314B;border-radius:14px;padding:16px}
.ds-label{color:#91A0B8;font-size:11px;letter-spacing:1px;font-weight:700}
.ds-value{color:#F7FAFF;font-size:28px;font-weight:800}
</style>
""", unsafe_allow_html=True)

def clean(value):
    value = re.sub(r"<[^>]+>", " ", str(value or ""))
    return re.sub(r"\s+", " ", html.unescape(value)).strip()

def norm(title):
    title = clean(title).lower()
    title = re.sub(r"[^a-z0-9]+", " ", title)
    return re.sub(r"\s+", " ", title).strip()

def published(entry):
    raw = entry.get("published") or entry.get("updated") or ""
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()

def score(title, summary, reliability):
    text = f"{title} {summary}".lower()
    dimensions = {
        "shareability": (["launch", "unveils", "first", "record", "breakthrough", "historic", "major", "new", "exclusive"], 4.0, 0.8),
        "emotion": (["crisis", "warning", "fear", "hope", "surge", "shocking", "urgent", "rescue", "deadly", "dramatic"], 3.0, 0.9),
        "broad_audience": (["world", "global", "people", "country", "million", "billion", "government", "company", "human", "public"], 4.0, 0.6),
        "discussion": (["ban", "policy", "decision", "debate", "controversy", "law", "future", "impact", "election", "court"], 3.0, 0.9),
        "visual_storytelling": (["image", "video", "photo", "space", "storm", "fire", "robot", "animal", "planet", "satellite"], 3.0, 0.9),
        "global_impact": (["global", "worldwide", "international", "united nations", "europe", "china", "united states", "climate", "trade"], 3.5, 0.7),
        "newsworthiness": (["announces", "announced", "report", "study", "decision", "election", "war", "deal", "discovery", "investigation"], 3.5, 0.7),
        "trend_momentum": (["today", "latest", "2026", "breaking", "new", "now", "this week", "live"], 3.0, 0.8),
    }
    values = {}
    for name, (terms, base, increment) in dimensions.items():
        hits = sum(1 for term in terms if term in text)
        values[name] = min(10.0, base + increment * hits)

    social = (
        values["shareability"] * 2
        + values["emotion"]
        + values["broad_audience"]
        + values["discussion"] * 0.5
        + values["visual_storytelling"] * 0.5
    ) / 5

    total = (
        social * 0.50
        + values["global_impact"] * 0.15
        + values["newsworthiness"] * 0.15
        + values["trend_momentum"] * 0.10
        + reliability * 0.10
    )
    return round(social * 10, 1), round(total * 10, 1)

def collect():
    items, statuses = [], {}
    for name, url, category, reliability in SOURCES:
        try:
            feed = feedparser.parse(url)
            if getattr(feed, "bozo", False) and not feed.entries:
                statuses[name] = "RSS akış hatası"
                continue
            count = 0
            for entry in feed.entries[:40]:
                title, link = clean(entry.get("title")), entry.get("link","")
                if not title or not link:
                    continue
                summary = clean(entry.get("summary") or entry.get("description"))
                social, total = score(title, summary, reliability)
                items.append({
                    "id": hashlib.sha1(norm(title).encode()).hexdigest()[:16],
                    "normalized_headline": norm(title),
                    "source_reliability": reliability,
                    "title": title, "url": link, "source": name, "category": category,
                    "summary": summary[:1200], "published_at": published(entry),
                    "social_score": social, "total_score": total, "editorial_status": "REVIEW"
                })
                count += 1
            statuses[name] = f"Bağlandı · {count} haber"
        except Exception as exc:
            statuses[name] = f"Hata · {type(exc).__name__}: {exc}"
    unique = {}
    for item in items:
        key = item["normalized_headline"] or item["url"]
        previous = unique.get(key)
        if previous is None or item["source_reliability"] > previous["source_reliability"]:
            unique[key] = item
    result = sorted(unique.values(), key=lambda x: x["total_score"], reverse=True)
    return result, statuses

@st.cache_resource(show_spinner=False)
def database():
    if create_client is None:
        return None, "Supabase paketi kurulu değil"
    try:
        url = st.secrets.get("SUPABASE_URL", "")
        key = st.secrets.get("SUPABASE_KEY", "")
        if not url or not key:
            return None, "Streamlit Secrets içinde SUPABASE_URL veya SUPABASE_KEY eksik"
        client = create_client(url, key)
        client.table("news_memory").select("id").limit(1).execute()
        return client, "Connected"
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"

def sync_database(items, client):
    if client is None:
        return 0, len(items), "Veritabanı bağlantısı yok"

    saved, failed, errors = 0, 0, []
    now = datetime.now(timezone.utc).isoformat()

    for item in items:
        row = {
            "headline": item["title"][:1000],
            "normalized_headline": item.get("normalized_headline") or norm(item["title"]),
            "source": item["source"],
            "source_url": item["url"],
            "category": item["category"],
            "social_score": float(item["social_score"]),
            "total_score": float(item["total_score"]),
            "last_seen_at": now,
        }
        try:
            found = client.table("news_memory").select("id,editorial_status").eq(
                "source_url", item["url"]
            ).limit(1).execute()
            if not found.data:
                found = client.table("news_memory").select("id,editorial_status").eq(
                    "normalized_headline", row["normalized_headline"]
                ).limit(1).execute()

            if found.data:
                existing = found.data[0]
                if existing.get("editorial_status"):
                    row["editorial_status"] = existing["editorial_status"]
                client.table("news_memory").update(row).eq("id", existing["id"]).execute()
            else:
                row["first_seen_at"] = now
                row["editorial_status"] = "REVIEW"
                client.table("news_memory").insert(row).execute()
            saved += 1
        except Exception as exc:
            failed += 1
            if len(errors) < 3:
                errors.append(f"{type(exc).__name__}: {exc}")
    return saved, failed, " | ".join(errors)

def find_database_news(item, client):
    """Supabase kaydını URL veya normalize başlıkla bulur."""
    if client is None:
        return None
    result = client.table("news_memory").select("id,editorial_status").eq(
        "source_url", item["url"]
    ).limit(1).execute()
    if result.data:
        return result.data[0]
    result = client.table("news_memory").select("id,editorial_status").eq(
        "normalized_headline", item.get("normalized_headline") or norm(item["title"])
    ).limit(1).execute()
    return result.data[0] if result.data else None


def save_editorial_decision(item, decision, reason, client):
    """Kararı hem haber kaydına hem editorial_decisions geçmişine yazar."""
    if client is None:
        raise RuntimeError("Supabase bağlantısı bulunamadı.")

    news = find_database_news(item, client)
    if not news:
        raise RuntimeError("Haber Supabase news_memory tablosunda bulunamadı.")

    now = datetime.now(timezone.utc).isoformat()
    client.table("news_memory").update({
        "editorial_status": decision,
        "last_seen_at": now,
    }).eq("id", news["id"]).execute()

    client.table("editorial_decisions").insert({
        "news_id": news["id"],
        "decision": decision,
        "reason": (reason or "").strip()[:2000],
        "decided_at": now,
    }).execute()


def load_editorial_statuses(items, client):
    """Editoryal kararları Supabase'den yükler; oturum değişse de korunur."""
    statuses = {}
    if client is None:
        return statuses
    for item in items:
        try:
            news = find_database_news(item, client)
            if news and news.get("editorial_status"):
                statuses[item["id"]] = news["editorial_status"]
        except Exception:
            continue
    return statuses


if "news_items" not in st.session_state:
    st.session_state.news_items = []
    st.session_state.statuses = {}
    st.session_state.decisions = {}
    st.session_state.synced = False
    st.session_state.last_refresh = ""

with st.sidebar:
    st.markdown('<div class="ds-kicker">DAILY SCOPE</div>', unsafe_allow_html=True)
    st.title("Haber Merkezi")
    st.caption("BÜYÜK RESMİ GÖRÜN")
    page = st.radio("WORKSPACE", ["Genel Bakış","Canlı Haberler","Trend Radarı","Editör Masası","İçerik Stüdyosu","Sistem Sağlığı"])
    if st.button("↻ Haberleri yenile", use_container_width=True):
        st.session_state.news_items, st.session_state.statuses = collect()
        st.session_state.last_refresh = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        st.session_state.synced = False
        st.rerun()

if not st.session_state.news_items:
    with st.spinner("RSS kaynaklarından güncel haberler alınıyor..."):
        st.session_state.news_items, st.session_state.statuses = collect()
        st.session_state.last_refresh = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

items = st.session_state.news_items or []
items = [
    item for item in items
    if isinstance(item, dict)
    and isinstance(item.get("total_score"), (int, float))
]
db, db_status = database()
if items and not st.session_state.synced:
    saved, failed, error = sync_database(items, db)
    st.session_state.saved, st.session_state.failed, st.session_state.db_error = saved, failed, error
    st.session_state.synced = True

st.markdown('<div class="ds-kicker">BÜYÜK RESMİ GÖRÜN</div>', unsafe_allow_html=True)
st.title("Daily Scope World")
st.caption(f"DAILY SCOPE · {APP_VERSION} · Son güncelleme: {st.session_state.last_refresh}")
st.divider()

if page == "Genel Bakış":
    high = sum(x["total_score"] >= 75 for x in items)
    avg = round(sum(x["total_score"] for x in items)/len(items),1) if items else 0
    cols = st.columns(4)
    for col, label, value in zip(cols, ["TOPLANAN HABER","YÜKSEK ÖNCELİK","ORTALAMA PUAN","AKTİF KAYNAK"],
                                 [len(items),high,avg,sum(v.startswith("Bağlandı") for v in st.session_state.statuses.values())]):
        with col:
            st.markdown(f'<div class="ds-card"><div class="ds-label">{label}</div><div class="ds-value">{value}</div></div>', unsafe_allow_html=True)
    st.subheader("Öne çıkan haberler")
    for item in items[:10]:
        with st.container(border=True):
            st.caption(f"{item['category']} · {item['source']} · PUAN {item['total_score']}")
            st.markdown(f"**{item['title']}**")
            st.write(item["summary"][:300])
            st.markdown(f"[Orijinal haberi aç ↗]({item['url']})")

elif page == "Canlı Haberler":
    st.subheader("Canlı haber akışı")
    c1,c2,c3 = st.columns([1,1,2])
    cats = ["All"] + sorted({x["category"] for x in items})
    category_labels = {"All": "Tümü", "WORLD": "DÜNYA", "TECH": "TEKNOLOJİ", "BUSINESS": "İŞ DÜNYASI", "DISCOVER": "KEŞİF"}
    category = c1.selectbox("Kategori", cats, format_func=lambda value: category_labels.get(value, value))
    minimum = c2.slider("En düşük puan",0,100,0)
    query = c3.text_input("Başlıklarda ara")
    filtered = [x for x in items if (category=="All" or x["category"]==category) and x["total_score"]>=minimum and query.lower() in x["title"].lower()]
    st.caption(f"{len(filtered)} haber listeleniyor")
    for item in filtered:
        with st.container(border=True):
            st.markdown(f"**{item['title']}**")
            st.caption(f"{item['category']} · {item['source']} · Puan {item['total_score']}")
            st.write(item["summary"][:500])
            st.markdown(f"[Haberi aç ↗]({item['url']})")

elif page == "Trend Radarı":
    st.subheader("Trend radarı")
    st.caption("Puanlar başlık ve özetlerdeki sinyallere dayalı editoryal tahminlerdir; gerçek Instagram etkileşim verisi değildir.")
    if items:
        df = pd.DataFrame([{"Kategori":x["category"],"Toplam puan score":x["total_score"],"Sosyal potansiyel potential":x["social_score"],"Headline":x["title"]} for x in items])
        st.bar_chart(df.groupby("Kategori")[["Toplam puan score","Sosyal potansiyel potential"]].mean())
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Henüz trend verisi bulunmuyor.")

elif page == "Editör Masası":
    st.subheader("Editör masası")
    st.caption("Kararlar Supabase'e kaydedilir ve sonraki oturumlarda korunur. Hiçbir içerik otomatik yayınlanmaz.")

    if "editorial_statuses_loaded" not in st.session_state:
        st.session_state.editorial_statuses = load_editorial_statuses(items, db)
        st.session_state.editorial_statuses_loaded = True

    statuses = st.session_state.editorial_statuses
    review_items = [x for x in items if statuses.get(x["id"], x.get("editorial_status", "REVIEW")) == "REVIEW"]
    approved_items = [x for x in items if statuses.get(x["id"], x.get("editorial_status", "REVIEW")) == "APPROVED"]
    rejected_items = [x for x in items if statuses.get(x["id"], x.get("editorial_status", "REVIEW")) == "REJECTED"]

    count_cols = st.columns(3)
    count_cols[0].metric("İnceleme bekleyen", len(review_items))
    count_cols[1].metric("Onaylanan", len(approved_items))
    count_cols[2].metric("Reddedilen", len(rejected_items))

    tab_review, tab_approved, tab_rejected = st.tabs(["İnceleme bekleyenler", "Onaylananlar", "Reddedilenler"])

    with tab_review:
        if not review_items:
            st.success("İnceleme bekleyen haber bulunmuyor.")
        for item in review_items[:50]:
            with st.container(border=True):
                st.markdown(f"**{item['title']}**")
                st.caption(f"{item['category']} · {item['source']} · Toplam puan {item['total_score']} · Sosyal potansiyel {item['social_score']}")
                st.write(item["summary"][:350])
                st.markdown(f"[Orijinal kaynağı aç ↗]({item['url']})")
                reason = st.text_input("Editör notu (isteğe bağlı)", key=f"reason_{item['id']}")
                approve_col, reject_col, _ = st.columns([1, 1, 4])
                if approve_col.button("✓ Onayla", key=f"approve_{item['id']}", use_container_width=True):
                    try:
                        save_editorial_decision(item, "APPROVED", reason, db)
                        statuses[item["id"]] = "APPROVED"
                        st.success("Karar Supabase'e kaydedildi.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Karar kaydedilemedi: {type(exc).__name__}: {exc}")
                if reject_col.button("✕ Reddet", key=f"reject_{item['id']}", use_container_width=True):
                    try:
                        save_editorial_decision(item, "REJECTED", reason, db)
                        statuses[item["id"]] = "REJECTED"
                        st.success("Karar Supabase'e kaydedildi.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Karar kaydedilemedi: {type(exc).__name__}: {exc}")

    with tab_approved:
        if not approved_items:
            st.info("Henüz onaylanmış haber yok.")
        for item in approved_items[:50]:
            with st.container(border=True):
                st.markdown(f"**{item['title']}**")
                st.caption(f"{item['source']} · Puan {item['total_score']}")
                st.markdown(f"[Orijinal kaynağı aç ↗]({item['url']})")

    with tab_rejected:
        if not rejected_items:
            st.info("Henüz reddedilmiş haber yok.")
        for item in rejected_items[:50]:
            with st.container(border=True):
                st.markdown(f"**{item['title']}**")
                st.caption(f"{item['source']} · Puan {item['total_score']}")
                st.markdown(f"[Orijinal kaynağı aç ↗]({item['url']})")

elif page == "İçerik Stüdyosu":
    from content_studio import render_content_studio
    render_content_studio(db, items)

elif page == "Sistem Sağlığı":
    st.subheader("Sistem sağlığı")
    st.markdown("**RSS haber kaynakları**")
    for name,status in st.session_state.statuses.items():
        st.write(("🟢 " if status.startswith("Bağlandı") else "🔴 ") + f"{name}: {status}")
    st.markdown("**Supabase veritabanı**")
    st.write(db_status)
    st.write(f"Kaydedilen / güncellenen kayıt: {st.session_state.get('saved',0)}")
    st.write(f"Başarısız kayıt: {st.session_state.get('failed',0)}")
    if st.session_state.get("db_error"):
        st.warning(st.session_state.db_error)
    st.markdown("**Yayınlama**")
    st.write("Instagram yayınlama henüz etkin değil. Editör onayı tek başına paylaşım başlatmaz; otomatik yayın yapılmıyor.")
    st.markdown("**Haber puanlama modeli**")
    st.write("Sosyal medya potansiyeli = %50 (paylaşılabilirlik %20, duygusal etki %10, geniş kitle %10, tartışma %5, görsel hikâye %5) · Küresel etki = %15 · Haber değeri = %15 · Trend ivmesi = %10 · Kaynak güvenilirliği = %10")

st.divider()
st.caption(f"DAILY SCOPE · {APP_VERSION} · SEE THE BIGGER PICTURE")
