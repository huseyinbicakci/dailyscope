
import streamlit as st
import pandas as pd
import feedparser
import re
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

# ==========================================
# DAILY SCOPE — LIVE NEWSROOM V2
# ==========================================

st.set_page_config(
    page_title="Daily Scope | Newsroom",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------- DESIGN ----------

st.markdown("""
<style>
.stApp { background:#081323; color:#EAF1FA; }
[data-testid="stSidebar"] { background:#101E32; }
.block-container { padding-top:2rem; }
h1,h2,h3 { color:#FFFFFF; }
.ds-muted { color:#91A4BD; font-size:13px; }
.ds-card {
    background:#12243B;
    border:1px solid #243D5C;
    border-radius:12px;
    padding:18px;
    min-height:105px;
}
.ds-value { font-size:28px; font-weight:700; color:white; }
.ds-label { color:#91A4BD; font-size:12px; }
hr { border-color:#243D5C; }
</style>
""", unsafe_allow_html=True)

# ---------- RSS SOURCES ----------

RSS_SOURCES = {
    "BBC World": {
        "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "category": "WORLD"
    },
    "The Guardian": {
        "url": "https://www.theguardian.com/world/rss",
        "category": "WORLD"
    },
    "CNBC": {
        "url": "https://www.cnbc.com/id/100727362/device/rss/rss.html",
        "category": "BUSINESS"
    },
    "TechCrunch": {
        "url": "https://techcrunch.com/feed/",
        "category": "TECH"
    },
    "ScienceDaily": {
        "url": "https://www.sciencedaily.com/rss/all.xml",
        "category": "DISCOVER"
    }
}

# ---------- NEWS COLLECTION ----------

@st.cache_data(ttl=900, show_spinner=False)
def collect_news():
    articles = []
    source_status = {}

    for source_name, config in RSS_SOURCES.items():
        try:
            feed = feedparser.parse(
                config["url"],
                request_headers={"User-Agent": "DailyScopeNewsroom/2.0"}
            )

            if feed.bozo and not feed.entries:
                source_status[source_name] = "Connection error"
                continue

            count = 0

            for entry in feed.entries:
                title = entry.get("title", "").strip()
                link = entry.get("link", "").strip()

                if not title or not link:
                    continue

                published = None

                try:
                    published = parsedate_to_datetime(
                        entry.get("published") or entry.get("updated")
                    )
                    if published.tzinfo is None:
                        published = published.replace(tzinfo=timezone.utc)
                except Exception:
                    try:
                        published = datetime(
                            *entry.published_parsed[:6],
                            tzinfo=timezone.utc
                        )
                    except Exception:
                        published = datetime.now(timezone.utc)

                summary = re.sub(
                    r"<[^>]+>",
                    "",
                    entry.get("summary", "")
                )
                summary = re.sub(r"\s+", " ", summary).strip()

                articles.append({
                    "title": title,
                    "source": source_name,
                    "category": config["category"],
                    "published": published,
                    "summary": summary,
                    "url": link
                })

                count += 1

            source_status[source_name] = (
                f"Connected · {count} articles"
            )

        except Exception as error:
            source_status[source_name] = "Error"

    # Remove duplicate titles
    unique = {}
    for article in articles:
        key = re.sub(
            r"[^a-z0-9]",
            "",
            article["title"].lower()
        )
        if key not in unique:
            unique[key] = article

    results = list(unique.values())

    now = datetime.now(timezone.utc)

    # Transparent editorial priority heuristic.
    # This is NOT an AI verification or reliability score.
    keywords = [
        "breaking", "crisis", "attack", "war", "election",
        "government", "security", "artificial intelligence",
        "ai", "economy", "climate", "technology",
        "cyber", "market", "global"
    ]

    for article in results:
        age_hours = max(
            0,
            (now - article["published"]).total_seconds() / 3600
        )

        recency_score = max(0, 60 - age_hours * 2)

        text = (
            article["title"] + " " + article["summary"]
        ).lower()

        keyword_score = sum(
            3 for word in keywords if word in text
        )

        article["priority_score"] = round(
            min(100, recency_score + keyword_score)
        )

    results.sort(
        key=lambda x: x["published"],
        reverse=True
    )

    return results, source_status


# ---------- SIDEBAR ----------

with st.sidebar:
    st.markdown("# 🌍 DAILY SCOPE")
    st.caption("SEE THE BIGGER PICTURE")
    st.divider()

    page = st.radio(
        "NEWSROOM",
        [
            "Overview",
            "Live News",
            "Trend Radar",
            "Editorial Desk",
            "Publishing Queue",
            "Instagram Live",
            "System Health"
        ]
    )

    st.divider()

    if st.button("↻ Refresh News", use_container_width=True):
        collect_news.clear()
        st.rerun()

    st.caption("NEWSROOM VERSION 2.0")
    st.caption("Live RSS Integration")


# ---------- LOAD DATA ----------

with st.spinner("Collecting global news..."):
    news, source_status = collect_news()

news_df = pd.DataFrame(news)

# ---------- HEADER ----------

st.markdown(
    "<h1>DAILY SCOPE <span style='color:#399BFF'>/</span> NEWSROOM</h1>",
    unsafe_allow_html=True
)

st.markdown(
    '<p class="ds-muted">Global news intelligence & editorial operations</p>',
    unsafe_allow_html=True
)

st.divider()


# ---------- OVERVIEW ----------

if page == "Overview":

    st.subheader("Command Center")
    st.caption("Live RSS data · Refresh interval: 15 minutes")

    connected = sum(
        1 for value in source_status.values()
        if value.startswith("Connected")
    )

    c1, c2, c3, c4 = st.columns(4)

    metrics = [
        (c1, "NEWS COLLECTED", str(len(news))),
        (c2, "RSS SOURCES", f"{connected}/{len(RSS_SOURCES)}"),
        (c3, "CATEGORIES", str(news_df["category"].nunique() if not news_df.empty else 0)),
        (c4, "SYSTEM", "LIVE RSS")
    ]

    for col, label, value in metrics:
        with col:
            st.markdown(f"""
            <div class="ds-card">
                <div class="ds-label">{label}</div>
                <div class="ds-value">{value}</div>
            </div>
            """, unsafe_allow_html=True)

    st.write("")
    left, right = st.columns([1.6, 1])

    with left:
        st.subheader("Latest Global News")

        if news:
            for article in news[:8]:
                st.markdown(
                    f"**[{article['title']}]({article['url']})**"
                )
                st.caption(
                    f"{article['category']} · {article['source']} · "
                    f"{article['published'].strftime('%d %b %Y %H:%M UTC')}"
                )
                st.divider()
        else:
            st.warning("No news retrieved. Check RSS connections.")

    with right:
        st.subheader("RSS Source Monitor")

        for source, status in source_status.items():
            st.markdown(f"**{source}**")
            st.caption(status)

        st.divider()
        st.subheader("Publishing Strategy")
        st.markdown("""
        **FIRST 72 HOURS**
        - Hourly news scanning
        - Quality-based selection
        - Breaking news monitoring

        **AFTER 72 HOURS**
        - Approximately every 3 hours
        - No weak or duplicate stories
        - Priority for verified developments
        """)

    st.caption(
        "Priority scores are preliminary heuristics, "
        "not AI verification or source reliability ratings."
    )


# ---------- LIVE NEWS ----------

elif page == "Live News":

    st.subheader("📡 Live Global News")

    if news:
        categories = ["ALL"] + sorted(
            set(item["category"] for item in news)
        )

        selected = st.selectbox("Category", categories)

        filtered = news if selected == "ALL" else [
            item for item in news
            if item["category"] == selected
        ]

        st.caption(f"{len(filtered)} articles collected")

        for article in filtered:
            with st.container(border=True):
                st.markdown(
                    f"### [{article['title']}]({article['url']})"
                )
                st.caption(
                    f"{article['category']} · {article['source']} · "
                    f"{article['published'].strftime('%d %b %Y %H:%M UTC')}"
                )
                if article["summary"]:
                    st.write(article["summary"][:450])

    else:
        st.warning("No articles available. Check source connections.")


# ---------- TREND RADAR ----------

elif page == "Trend Radar":

    st.subheader("🌐 Trend Radar")

    if news:
        counts = (
            pd.DataFrame(news)
            .groupby("category")
            .size()
            .reset_index(name="Articles")
        )

        st.bar_chart(
            counts.set_index("category")
        )

        st.caption(
            "Category volume based on collected RSS articles. "
            "This is not yet a social trend measurement."
        )
    else:
        st.info("Waiting for news data.")


# ---------- EDITORIAL DESK ----------

elif page == "Editorial Desk":

    st.subheader("📰 Editorial Desk")

    st.caption(
        "Preliminary priority ranking — not verified editorial approval."
    )

    if news:
        ranked = sorted(
            news,
            key=lambda x: x["priority_score"],
            reverse=True
        )

        for article in ranked[:30]:
            with st.container(border=True):
                st.markdown(
                    f"**[{article['title']}]({article['url']})**"
                )
                st.caption(
                    f"{article['category']} · {article['source']} · "
                    f"Priority: {article['priority_score']}/100"
                )
    else:
        st.info("No articles available.")


# ---------- PUBLISHING QUEUE ----------

elif page == "Publishing Queue":

    st.subheader("📅 Publishing Queue")
    st.info(
        "Publishing queue will be connected to the editorial "
        "approval and carousel generation engine."
    )


# ---------- INSTAGRAM ----------

elif page == "Instagram Live":

    st.subheader("📸 Instagram Live")
    st.info(
        "Instagram publishing history and API status "
        "will be connected in the next integration phase."
    )


# ---------- SYSTEM HEALTH ----------

elif page == "System Health":

    st.subheader("⚙️ System Health")

    for source, status in source_status.items():
        st.markdown(f"**{source}**")
        st.caption(status)
        st.divider()

    st.markdown("**Other integrations**")

    integrations = [
        ("RSS Collection", "Active"),
        ("Editorial AI", "Not connected"),
        ("Supabase Database", "Not connected"),
        ("Instagram Graph API", "Not connected"),
        ("Scheduled Automation", "Not configured")
    ]

    for name, status in integrations:
        st.write(f"{name} — {status}")


# ---------- FOOTER ----------

st.divider()

st.markdown(
    '<p class="ds-muted" style="text-align:center;">'
    'DAILY SCOPE · SEE THE BIGGER PICTURE · NEWSROOM V2.0'
    '</p>',
    unsafe_allow_html=True
)
