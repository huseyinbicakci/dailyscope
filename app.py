
import streamlit as st
import pandas as pd
import feedparser
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from difflib import SequenceMatcher

try:
    from supabase import create_client
except ImportError:
    create_client = None

# =====================================================
# DAILY SCOPE | NEWSROOM V2.2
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
