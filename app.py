
import streamlit as st
import pandas as pd
import feedparser
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from difflib import SequenceMatcher

# =====================================================
# DAILY SCOPE | NEWSROOM V2.1
# SEE THE BIGGER PICTURE
# =====================================================

st.set_page_config(
    page_title="Daily Scope | Newsroom",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =====================================================
# DESIGN
# =====================================================

st.markdown("""
<style>
.stApp {
    background-color: #081323;
    color: #EAF1FA;
}
[data-testid="stSidebar"] {
    background-color: #101E32;
}
.block-container {
    padding-top: 2rem;
}
h1, h2, h3 {
    color: #FFFFFF;
}
.ds-muted {
    color: #91A4BD;
    font-size: 13px;
}
.ds-card {
    background: #12243B;
    border: 1px solid #243D5C;
    border-radius: 12px;
    padding: 18px;
}
.ds-value {
    font-size: 28px;
    font-weight: 700;
    color: #FFFFFF;
}
.ds-label {
    color: #91A4BD;
    font-size: 12px;
}
hr {
    border-color: #243D5C;
}
</style>
""", unsafe_allow_html=True)

# =====================================================
# RSS SOURCES
# =====================================================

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

# =====================================================
# SOURCE RELIABILITY
# Editorial starting estimates, not live fact-checking
# =====================================================

SOURCE_RELIABILITY = {
    "BBC World": 95,
    "The Guardian": 92,
    "CNBC": 88,
    "TechCrunch": 85,
    "ScienceDaily": 88
}

# =====================================================
# SOCIAL MEDIA SIGNALS
# =====================================================

SOCIAL_SIGNALS = {
    "shareability": [
        "breakthrough", "reveals", "first time",
        "historic", "unprecedented", "new discovery",
        "record", "warning", "major change",
        "billion", "million", "launches"
    ],
    "emotion": [
        "shocking", "surprising", "amazing",
        "dramatic", "crisis", "fear", "hope",
        "mystery", "unexpected", "extraordinary"
    ],
    "broad_audience": [
        "people", "world", "global", "health",
        "money", "jobs", "future", "technology",
        "children", "climate", "energy", "economy"
    ],
    "discussion": [
        "controversy", "debate", "ban", "policy",
        "government", "rights", "privacy",
        "controversial", "regulation", "impact"
    ],
    "visual": [
        "image", "video", "space", "planet",
        "robot", "discovery", "wildlife", "launch",
        "satellite", "fossil", "scientists"
    ]
}

# =====================================================
# SCORING FUNCTIONS
# =====================================================

def keyword_score(text, keywords, maximum):
    matches = sum(
        1 for word in keywords if word in text
    )
    return min(maximum, matches * maximum / 3)


def score_article(article):

    text = (
        article["title"] + " " + article["summary"]
    ).lower()

    # SOCIAL MEDIA POTENTIAL: 50 POINTS

    shareability = keyword_score(
        text, SOCIAL_SIGNALS["shareability"], 20
    )

    emotion = keyword_score(
        text, SOCIAL_SIGNALS["emotion"], 10
    )

    broad_audience = keyword_score(
        text, SOCIAL_SIGNALS["broad_audience"], 10
    )

    discussion = keyword_score(
        text, SOCIAL_SIGNALS["discussion"], 5
    )

    visual = keyword_score(
        text, SOCIAL_SIGNALS["visual"], 5
    )

    social_score = (
        shareability
        + emotion
        + broad_audience
        + discussion
        + visual
    )

    # GLOBAL IMPACT: 15 POINTS

    impact_keywords = [
        "global", "worldwide", "international",
        "government", "war", "climate",
        "economy", "millions", "billion",
        "national", "crisis"
    ]

    global_impact = keyword_score(
        text, impact_keywords, 15
    )

    # NEWSWORTHINESS: 15 POINTS

    news_keywords = [
        "announces", "launches", "discovers",
        "reports", "breaking", "new",
        "first", "investigation", "decision",
        "agreement", "develops"
    ]

    newsworthiness = keyword_score(
        text, news_keywords, 15
    )

    # TREND MOMENTUM: 10 POINTS
    # Recency proxy, not measured trend volume

    now = datetime.now(timezone.utc)

    age_hours = max(
        0,
        (now - article["published"]).total_seconds() / 3600
    )

    trend_momentum = max(
        0,
        10 - min(age_hours, 48) * (10 / 48)
    )

    # SOURCE RELIABILITY: 10 POINTS

    reliability = (
        SOURCE_RELIABILITY.get(
            article["source"], 70
        ) / 10
    )

    # TOTAL SCORE

    total_score = (
        social_score
        + global_impact
        + newsworthiness
        + trend_momentum
        + reliability
    )

    article["scores"] = {
        "social": round(social_score, 1),
        "shareability": round(shareability, 1),
        "emotion": round(emotion, 1),
        "broad_audience": round(broad_audience, 1),
        "discussion": round(discussion, 1),
        "visual": round(visual, 1),
        "global_impact": round(global_impact, 1),
        "newsworthiness": round(newsworthiness, 1),
        "trend_momentum": round(trend_momentum, 1),
        "source_reliability": round(reliability, 1)
    }

    article["priority_score"] = round(total_score)

    article["editorial_status"] = (
        "REVIEW" if reliability >= 7 else "HOLD"
    )

    return article


# =====================================================
# DUPLICATE DETECTION
# =====================================================

def remove_duplicates(articles):

    unique = []

    for article in sorted(
        articles,
        key=lambda x: x["published"],
        reverse=True
    ):

        normalized = re.sub(
            r"[^a-z0-9]",
            "",
            article["title"].lower()
        )

        duplicate = None

        for existing in unique:

            existing_normalized = re.sub(
                r"[^a-z0-9]",
                "",
                existing["title"].lower()
            )

            similarity = SequenceMatcher(
                None,
                normalized,
                existing_normalized
            ).ratio()

            if similarity >= 0.88:
                duplicate = existing
                break

        if duplicate:
            duplicate["duplicate_sources"] += 1
        else:
            article["duplicate_sources"] = 1
            unique.append(article)

    return unique


# =====================================================
# NEWS COLLECTION
# =====================================================

@st.cache_data(ttl=900, show_spinner=False)
def collect_news():

    articles = []
    source_status = {}

    for source_name, config in RSS_SOURCES.items():

        try:

            feed = feedparser.parse(
                config["url"],
                request_headers={
                    "User-Agent": "DailyScopeNewsroom/2.1"
                }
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

                try:

                    date_value = (
                        entry.get("published")
                        or entry.get("updated")
                    )

                    published = parsedate_to_datetime(
                        date_value
                    )

                    if published.tzinfo is None:
                        published = published.replace(
                            tzinfo=timezone.utc
                        )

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

                summary = re.sub(
                    r"\s+",
                    " ",
                    summary
                ).strip()

                article = {
                    "title": title,
                    "source": source_name,
                    "category": config["category"],
                    "published": published,
                    "summary": summary,
                    "url": link
                }

                articles.append(
                    score_article(article)
                )

                count += 1

            source_status[source_name] = (
                f"Connected · {count} articles"
            )

        except Exception:
            source_status[source_name] = "Connection error"

    unique_articles = remove_duplicates(articles)

    unique_articles.sort(
        key=lambda x: x["priority_score"],
        reverse=True
    )

    return unique_articles, source_status


# =====================================================
# SIDEBAR
# =====================================================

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

    if st.button(
        "↻ Refresh News",
        use_container_width=True
    ):
        collect_news.clear()
        st.rerun()

    st.caption("NEWSROOM VERSION 2.1")
    st.caption("Social-first Editorial Intelligence")


# =====================================================
# LOAD NEWS
# =====================================================

with st.spinner("Collecting and ranking global news..."):

    news, source_status = collect_news()


# =====================================================
# HEADER
# =====================================================

st.markdown(
    "<h1>DAILY SCOPE "
    "<span style='color:#399BFF'>/</span> "
    "NEWSROOM</h1>",
    unsafe_allow_html=True
)

st.markdown(
    '<p class="ds-muted">'
    'Global news intelligence & editorial operations'
    '</p>',
    unsafe_allow_html=True
)

st.divider()


# =====================================================
# OVERVIEW
# =====================================================

if page == "Overview":

    st.subheader("Command Center")

    connected = sum(
        1 for value in source_status.values()
        if value.startswith("Connected")
    )

    c1, c2, c3, c4 = st.columns(4)

    metrics = [
        (c1, "NEWS COLLECTED", str(len(news))),
        (c2, "RSS SOURCES", f"{connected}/5"),
        (c3, "CATEGORIES", str(len(set(
            item["category"] for item in news
        )))),
        (c4, "SYSTEM STATUS", "LIVE")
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

        for article in news[:8]:

            st.markdown(
                f"**[{article['title']}]"
                f"({article['url']})**"
            )

            st.caption(
                f"{article['category']} · "
                f"{article['source']} · "
                f"{article['published'].strftime('%d %b %Y %H:%M UTC')}"
            )

            st.divider()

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
        - Social-first selection
        - Breaking news monitoring

        **AFTER 72 HOURS**

        - Approximately every 3 hours
        - No weak or duplicate stories
        - Priority for verified developments
        """)


# =====================================================
# LIVE NEWS
# =====================================================

elif page == "Live News":

    st.subheader("📡 Live Global News")

    categories = ["ALL"] + sorted(
        set(item["category"] for item in news)
    )

    selected_category = st.selectbox(
        "Category",
        categories
    )

    filtered = (
        news if selected_category == "ALL"
        else [
            item for item in news
            if item["category"] == selected_category
        ]
    )

    st.caption(
        f"{len(filtered)} unique article records"
    )

    for article in filtered:

        with st.container(border=True):

            st.markdown(
                f"### [{article['title']}]"
                f"({article['url']})"
            )

            st.caption(
                f"{article['category']} · "
                f"{article['source']} · "
                f"{article['published'].strftime('%d %b %Y %H:%M UTC')}"
            )

            st.write(article["summary"][:450])

            st.caption(
                f"Preliminary score: "
                f"{article['priority_score']}/100"
            )


# =====================================================
# TREND RADAR
# =====================================================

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
            "RSS category volume, not measured social trend volume."
        )

    else:

        st.info("Waiting for news data.")


# =====================================================
# EDITORIAL DESK
# =====================================================

elif page == "Editorial Desk":

    st.subheader("🎯 Editorial Intelligence")

    st.caption(
        "Social-first ranking · Preliminary heuristic scores"
    )

    st.markdown("### TOP 10 STORIES")

    for i, article in enumerate(news[:10], 1):

        with st.container(border=True):

            left, right = st.columns([4, 1])

            with left:

                st.markdown(
                    f"**{i}. [{article['title']}]"
                    f"({article['url']})**"
                )

                st.caption(
                    f"{article['category']} · "
                    f"{article['source']} · "
                    f"{article['published'].strftime('%d %b %H:%M UTC')}"
                )

                st.write(
                    f"Social Potential: "
                    f"{article['scores']['social']}/50"
                )

                st.progress(
                    article["scores"]["social"] / 50
                )

                st.caption(
                    f"Similar source records: "
                    f"{article['duplicate_sources']}"
                )

            with right:

                st.metric(
                    "TOTAL SCORE",
                    f"{article['priority_score']}/100"
                )

                st.caption(
                    article["editorial_status"]
                )

            with st.expander("Scoring Breakdown"):

                s = article["scores"]

                st.write(
                    f"Shareability: {s['shareability']}/20"
                )

                st.write(
                    f"Emotional impact: {s['emotion']}/10"
                )

                st.write(
                    f"Broad audience: {s['broad_audience']}/10"
                )

                st.write(
                    f"Discussion: {s['discussion']}/5"
                )

                st.write(
                    f"Visual storytelling: {s['visual']}/5"
                )

                st.write(
                    f"Global impact: {s['global_impact']}/15"
                )

                st.write(
                    f"Newsworthiness: {s['newsworthiness']}/15"
                )

                st.write(
                    f"Trend momentum: {s['trend_momentum']}/10"
                )

                st.write(
                    f"Source reliability: "
                    f"{s['source_reliability']}/10"
                )

    st.caption(
        "Scores are estimates based on article text. "
        "They do not represent actual engagement, "
        "follower conversion or independent fact-checking."
    )


# =====================================================
# PUBLISHING QUEUE
# =====================================================

elif page == "Publishing Queue":

    st.subheader("📅 Publishing Queue")

    st.info(
        "Editorial approval and scheduled publishing "
        "will be connected in the next phase."
    )


# =====================================================
# INSTAGRAM LIVE
# =====================================================

elif page == "Instagram Live":

    st.subheader("📸 Instagram Live")

    st.info(
        "Instagram Insights and publishing history "
        "are not connected yet."
    )


# =====================================================
# SYSTEM HEALTH
# =====================================================

elif page == "System Health":

    st.subheader("⚙️ System Health")

    for source, status in source_status.items():

        st.markdown(f"**{source}**")
        st.caption(status)
        st.divider()

    integrations = [
        ("RSS Collection", "Active"),
        ("Editorial Intelligence", "Active · Heuristic"),
        ("AI Verification", "Not connected"),
        ("Supabase Database", "Not connected"),
        ("Instagram Graph API", "Not connected"),
        ("Scheduled Automation", "Not configured")
    ]

    st.markdown("### Integrations")

    for name, status in integrations:

        st.write(f"**{name}** — {status}")


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.markdown(
    '<p class="ds-muted" style="text-align:center;">'
    'DAILY SCOPE · SEE THE BIGGER PICTURE · NEWSROOM V2.1'
    '</p>',
    unsafe_allow_html=True
)
