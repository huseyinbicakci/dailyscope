
import streamlit as st
import pandas as pd
from datetime import datetime

# -----------------------------------------
# DAILY SCOPE — NEWSROOM CONTROL CENTER
# -----------------------------------------

st.set_page_config(
    page_title="Daily Scope | Newsroom",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# DESIGN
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
    min-height: 110px;
}
.ds-value {
    font-size: 29px;
    font-weight: 700;
    color: #FFFFFF;
}
.ds-label {
    color: #91A4BD;
    font-size: 13px;
}
.ds-blue {
    color: #3B9BFF;
}
hr {
    border-color: #243D5C;
}
</style>
""", unsafe_allow_html=True)

# SIDEBAR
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
    st.caption("NEWSROOM VERSION 1.0")
    st.caption("Control Center")

# HEADER
st.markdown(
    "<h1>DAILY SCOPE <span style='color:#399BFF'>/</span> NEWSROOM</h1>",
    unsafe_allow_html=True
)
st.markdown(
    '<p class="ds-muted">Global news intelligence & editorial operations</p>',
    unsafe_allow_html=True
)

st.divider()

# DEMO DATA — NOT LIVE
demo_news = pd.DataFrame([
    {
        "Category": "WORLD",
        "Headline": "Global Digital Security Developments",
        "Source": "BBC",
        "Score": 92,
        "Status": "Under Review"
    },
    {
        "Category": "TECH",
        "Headline": "New Developments in Artificial Intelligence",
        "Source": "TechCrunch",
        "Score": 88,
        "Status": "Under Review"
    },
    {
        "Category": "BUSINESS",
        "Headline": "Global Markets and Economic Outlook",
        "Source": "CNBC",
        "Score": 81,
        "Status": "Pending"
    },
    {
        "Category": "DISCOVER",
        "Headline": "Scientific Innovation Around the World",
        "Source": "ScienceDaily",
        "Score": 76,
        "Status": "Pending"
    }
])

if page == "Overview":

    st.subheader("Command Center")
    st.caption("Operational overview · Demonstration data")

    c1, c2, c3, c4 = st.columns(4)

    metrics = [
        (c1, "NEWS COLLECTED", "—", "Awaiting engine connection"),
        (c2, "EDITORIAL QUEUE", "—", "Awaiting database"),
        (c3, "PUBLISHED TODAY", "—", "Awaiting Instagram sync"),
        (c4, "SYSTEM STATUS", "SETUP", "Infrastructure in progress")
    ]

    for col, label, value, note in metrics:
        with col:
            st.markdown(f"""
            <div class="ds-card">
                <div class="ds-label">{label}</div>
                <div class="ds-value">{value}</div>
                <div class="ds-label">{note}</div>
            </div>
            """, unsafe_allow_html=True)

    st.write("")
    left, right = st.columns([1.5, 1])

    with left:
        st.subheader("Editorial Desk")
        st.dataframe(
            demo_news,
            use_container_width=True,
            hide_index=True
        )

    with right:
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

    st.divider()
    st.subheader("Newsroom Workflow")

    steps = st.columns(5)
    workflow = [
        ("01", "COLLECT"),
        ("02", "ANALYZE"),
        ("03", "VERIFY"),
        ("04", "CREATE"),
        ("05", "PUBLISH")
    ]

    for col, (number, label) in zip(steps, workflow):
        with col:
            st.markdown(f"""
            <div class="ds-card">
                <div class="ds-blue">{number}</div>
                <b>{label}</b>
            </div>
            """, unsafe_allow_html=True)

elif page == "Live News":
    st.subheader("📡 Live News")
    st.caption("Collected news will appear here after RSS integration.")
    st.info("News collection engine is not connected yet.")

elif page == "Trend Radar":
    st.subheader("🌐 Trend Radar")
    st.info("Trend analysis will become available after data integration.")

elif page == "Editorial Desk":
    st.subheader("📰 Editorial Desk")
    st.dataframe(demo_news, use_container_width=True, hide_index=True)
    st.caption("Illustrative records only — not real-time news.")

elif page == "Publishing Queue":
    st.subheader("📅 Publishing Queue")
    st.info("Approved carousel content will appear here.")

elif page == "Instagram Live":
    st.subheader("📸 Instagram Live")
    st.info("Instagram publishing history will appear after API integration.")

elif page == "System Health":
    st.subheader("⚙️ System Health")

    systems = [
        ("Colab News Engine", "Not connected"),
        ("Supabase Database", "Not connected"),
        ("Instagram Graph API", "Not connected"),
        ("Image Hosting", "Not connected"),
        ("Scheduled Automation", "Not configured")
    ]

    for name, status in systems:
        st.markdown(f"**{name}**")
        st.caption(f"Status: {status}")
        st.divider()

st.markdown(
    '<p class="ds-muted" style="text-align:center;">'
    'DAILY SCOPE · SEE THE BIGGER PICTURE · NEWSROOM V1.0'
    '</p>',
    unsafe_allow_html=True
)
