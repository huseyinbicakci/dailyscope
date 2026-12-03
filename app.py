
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

st.set_page_config(page_title="Daily Scope | Haber Merkezi", page_icon="🌐", layout="wide")

APP_VERSION = "V3.0"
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
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()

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
    groups = {
        "share": (["first","new","launch","record","breakthrough","major","global","historic"], 4.5, 1.0),
        "emotion": (["crisis","warning","fear","hope","surge","shocking","urgent","rescue"], 3.5, 1.5),
        "broad": (["world","global","people","country","million","billion","government","company"], 4.5, 1.0),
        "discussion": (["ban","policy","decision","debate","controversy","law","future","impact"], 4.0, 1.2),
        "visual": (["image","video","photo","space","storm","fire","robot","animal","planet"], 3.5, 1.3),
        "global": (["global","world","international","united nations","europe","china","climate"], 4.0, 1.1),
        "news": (["announce","report","study","decision","election","war","deal","discovery"], 4.5, 1.0),
        "trend": (["today","latest","2026","breaking","new","now","this week"], 4.0, 1.0),
    }
    values = {}
    for key, (terms, base, inc) in groups.items():
        values[key] = min(10, base + inc * sum(term in text for term in terms))
    social = (values["share"]*2 + values["emotion"] + values["broad"] + values["discussion"]*.5 + values["visual"]*.5) / 5
    total = social*.50 + values["global"]*.15 + values["news"]*.15 + values["trend"]*.10 + reliability*.10
    return round(social*10,1), round(total*10,1)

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
                    "id": hashlib.sha1(link.encode()).hexdigest()[:16],
                    "title": title, "url": link, "source": name, "category": category,
                    "summary": summary[:1200], "published_at": published(entry),
                    "social_score": social, "total_score": total, "editorial_status": "REVIEW"
                })
                count += 1
            statuses[name] = f"Bağlandı · {count} haber"
        except Exception as exc:
            statuses[name] = f"Error · {type(exc).__name__}: {exc}"
    unique = {x["url"]: x for x in items}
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
    for item in items:
        row = {
            "headline": item["title"][:1000],
            "normalized_headline": norm(item["title"]),
            "source": item["source"],
            "source_url": item["url"],
            "category": item["category"],
            "social_score": float(item["social_score"]),
            "total_score": float(item["total_score"]),
            "editorial_status": item["editorial_status"],
            "last_seen_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            found = client.table("news_memory").select("id").eq("source_url", item["url"]).limit(1).execute()
            if found.data:
                client.table("news_memory").update(row).eq("id", found.data[0]["id"]).execute()
            else:
                row["first_seen_at"] = datetime.now(timezone.utc).isoformat()
                client.table("news_memory").insert(row).execute()
            saved += 1
        except Exception as exc:
            failed += 1
            if len(errors) < 3:
                errors.append(f"{type(exc).__name__}: {exc}")
    return saved, failed, " | ".join(errors)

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
    page = st.radio("WORKSPACE", ["Genel Bakış","Canlı Haberler","Trend Radarı","Editör Masası","Sistem Sağlığı"])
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
st.title("Küresel Haber İstihbaratı")
st.caption(f"DAILY SCOPE · {APP_VERSION} · Son güncelleme: {st.session_state.last_refresh}")
st.divider()

if page == "Genel Bakış":
    high = sum(x["total_score"] >= 75 for x in items)
    avg = round(sum(x["total_score"] for x in items)/len(items),1) if items else 0
    cols = st.columns(4)
    for col, label, value in zip(cols, ["TOPLANAN HABER","YÜKSEK ÖNCELİK","ORTALAMA PUAN","AKTİF KAYNAK"],
                                 [len(items),high,avg,sum(v.startswith("Connected") for v in st.session_state.statuses.values())]):
        with col:
            st.markdown(f'<div class="ds-card"><div class="ds-label">{label}</div><div class="ds-value">{value}</div></div>', unsafe_allow_html=True)
    st.subheader("Öne çıkan haberler")
    for item in items[:10]:
        with st.container(border=True):
            st.caption(f"{item['category']} · {item['source']} · SCORE {item['total_score']}")
            st.markdown(f"**{item['title']}**")
            st.write(item["summary"][:300])
            st.markdown(f"[Read original article ↗]({item['url']})")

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
    st.caption("Puanlar anahtar kelime tabanlı editoryal tahminlerdir; gerçek Instagram etkileşim verisi değildir.")
    if items:
        df = pd.DataFrame([{"Kategori":x["category"],"Toplam puan score":x["total_score"],"Sosyal potansiyel potential":x["social_score"],"Headline":x["title"]} for x in items])
        st.bar_chart(df.groupby("Kategori")[["Toplam puan score","Sosyal potansiyel potential"]].mean())
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Henüz trend verisi bulunmuyor.")

elif page == "Editör Masası":
    st.subheader("Editör masası")
    st.caption("Haberler editoryal inceleme gerektirir. Hiçbir içerik otomatik yayınlanmaz.")
    for item in items[:40]:
        status = st.session_state.decisions.get(item["id"],"REVIEW")
        if status != "REVIEW":
            continue
        with st.container(border=True):
            st.markdown(f"**{item['title']}**")
            st.caption(f"{item['category']} · {item['source']} · Toplam puan {item['total_score']} · Sosyal potansiyel {item['social_score']}")
            st.write(item["summary"][:300])
            st.markdown(f"[Orijinal kaynağı aç ↗]({item['url']})")
            a,b,_ = st.columns([1,1,4])
            if a.button("Onayla",key=f"a_{item['id']}"):
                st.session_state.decisions[item["id"]] = "APPROVED"
                st.rerun()
            if b.button("Reddet",key=f"r_{item['id']}"):
                st.session_state.decisions[item["id"]] = "REJECTED"
                st.rerun()

elif page == "Sistem Sağlığı":
    st.subheader("Sistem sağlığı")
    st.markdown("**RSS haber kaynakları**")
    for name,status in st.session_state.statuses.items():
        st.write(("🟢 " if status.startswith("Connected") else "🔴 ") + f"{name}: {status}")
    st.markdown("**Supabase veritabanı**")
    st.write(db_status)
    st.write(f"Kaydedilen / güncellenen kayıt: {st.session_state.get('saved',0)}")
    st.write(f"Başarısız kayıt: {st.session_state.get('failed',0)}")
    if st.session_state.get("db_error"):
        st.warning(st.session_state.db_error)
    st.markdown("**Yayınlama**")
    st.write("Instagram yayınlama henüz etkin değil. Otomatik paylaşım yapılmıyor.")
    st.markdown("**Haber puanlama modeli**")
    st.write("Sosyal medya potansiyeli = %50 · Küresel etki = %15 · Haber değeri = %15 · Trend ivmesi = %10 · Kaynak güvenilirliği = %10")

st.divider()
st.caption(f"DAILY SCOPE · {APP_VERSION} · SEE THE BIGGER PICTURE")
