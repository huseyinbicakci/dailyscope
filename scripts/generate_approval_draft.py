import os
import re
import hashlib
import sys
from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import feedparser
from supabase import create_client

# Make the repository root importable when this file is run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from content_studio import ai_draft, save_draft

SOURCES = [
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "WORLD", 9.5),
    ("The Guardian World", "https://www.theguardian.com/world/rss", "WORLD", 9.0),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "BUSINESS", 8.8),
    ("TechCrunch", "https://techcrunch.com/feed/", "TECH", 8.5),
    ("ScienceDaily", "https://www.sciencedaily.com/rss/all.xml", "DISCOVER", 8.5),
]
TABLE = "ds_content_queue"


def clean(value):
    value = re.sub(r"<[^>]+>", " ", str(value or ""))
    return re.sub(r"\s+", " ", value).strip()


def published_at(entry):
    raw = entry.get("published") or entry.get("updated")
    try:
        value = parsedate_to_datetime(raw)
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def rank(item):
    text = (item["title"] + " " + item["summary"]).lower()
    signals = [
        "announces", "launch", "first", "record", "breakthrough",
        "global", "warning", "study", "discovery", "decision",
        "billion", "million", "climate", "technology", "market",
        "government", "research", "ai", "energy", "space",
    ]
    relevance = sum(1 for term in signals if term in text)
    age_hours = max(0.0, (datetime.now(timezone.utc) - item["published_at"]).total_seconds() / 3600)
    freshness = max(0.0, 24.0 - age_hours) / 24.0
    return round(item["reliability"] * 4 + min(relevance, 10) * 2 + freshness * 10, 2)


def collect_news():
    found = {}
    for source, url, category, reliability in SOURCES:
        feed = feedparser.parse(url, request_headers={"User-Agent": "DailyScopeNewsroom/1.0"})
        for entry in feed.entries[:35]:
            title = clean(entry.get("title"))
            link = str(entry.get("link") or "").strip()
            if not title or not link.startswith("http"):
                continue
            summary = clean(entry.get("summary") or entry.get("description"))[:1800]
            item = {
                "title": title,
                "url": link,
                "source": source,
                "category": category,
                "summary": summary,
                "published_at": published_at(entry),
                "reliability": reliability,
            }
            key = hashlib.sha1(re.sub(r"[^a-z0-9]+", " ", title.lower()).encode()).hexdigest()
            if key not in found or reliability > found[key]["reliability"]:
                found[key] = item
    items = list(found.values())
    for item in items:
        item["score"] = rank(item)
    return sorted(items, key=lambda x: (x["score"], x["published_at"]), reverse=True)


def main():
    required = ["SUPABASE_URL", "SUPABASE_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"]
    missing = [key for key in required if not os.getenv(key, "").strip()]
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))

    db = create_client(os.environ["SUPABASE_URL"].strip(), os.environ["SUPABASE_KEY"].strip())
    candidates = collect_news()
    created = 0
    for article in candidates:
        # Do not regenerate a story already present in the approval queue.
        existing = db.table(TABLE).select("id,status").eq("source_url", article["url"]).limit(1).execute()
        if existing.data:
            continue
        article["published_at"] = article["published_at"].isoformat()
        draft = ai_draft(article)
        draft["editor_note"] = (draft.get("editor_note", "") + " | RSS score: " + str(article["score"])).strip(" |")
        item_id = save_draft(db, article, draft)
        print(f"QUEUED_FOR_HUMAN_APPROVAL id={item_id} category={article['category']} source={article['source']} title={article['title']}")
        created += 1
        # One carefully selected draft per scheduled run; human approval remains mandatory.
        break

    if not created:
        print("NO_NEW_DRAFT: no unseen candidate was available.")
    print("DONE: no Instagram publishing was attempted.")


if __name__ == "__main__":
    main()

# Pipeline validation marker: scheduled/manual approval-only generation.
# JSON repair dependency validation trigger.
