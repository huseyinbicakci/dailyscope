import os
import sys
import time
from datetime import datetime, timezone

import requests
from supabase import create_client

TABLE = "ds_content_queue"
GRAPH_VERSION = os.getenv("META_GRAPH_API_VERSION", "v25.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"

def env(name):
    return os.getenv(name, "").strip()

def graph_post(path, token, data):
    response = requests.post(
        f"{GRAPH_BASE}/{path}",
        data={**data, "access_token": token},
        timeout=60,
    )
    payload = response.json()
    if not response.ok or payload.get("error"):
        raise RuntimeError(f"Meta API {response.status_code}: {payload.get('error', payload)}")
    return payload

def graph_get(path, token, params=None):
    response = requests.get(
        f"{GRAPH_BASE}/{path}",
        params={**(params or {}), "access_token": token},
        timeout=45,
    )
    payload = response.json()
    if not response.ok or payload.get("error"):
        raise RuntimeError(f"Meta API {response.status_code}: {payload.get('error', payload)}")
    return payload

def wait_until_ready(container_id, token):
    for _ in range(12):
        state = graph_get(container_id, token, {"fields": "status_code,status"})
        status = state.get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram media container {status}: {state.get('status', '')}")
        time.sleep(5)
    raise RuntimeError(f"Instagram container {container_id} did not become FINISHED.")

def main():
    required = ["SUPABASE_URL", "SUPABASE_KEY", "INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID"]
    missing = [key for key in required if not env(key)]
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))

    db = create_client(env("SUPABASE_URL"), env("SUPABASE_KEY"))
    token = env("INSTAGRAM_ACCESS_TOKEN")
    ig_user_id = env("INSTAGRAM_USER_ID")

    result = (
        db.table(TABLE)
        .select("*")
        .eq("status", "APPROVED")
        .eq("human_approval", True)
        .order("created_at", desc=False)
        .limit(1)
        .execute()
    )
    rows = result.data or []
    if not rows:
        print("NO_APPROVED_POST: no human-approved content is waiting.")
        return

    row = rows[0]
    item_id = row["id"]
    urls = row.get("image_urls") or []
    if not isinstance(urls, list) or not 1 <= len(urls) <= 10:
        raise RuntimeError(f"Approved item {item_id} must have 1-10 public image URLs.")
    if any(not isinstance(url, str) or not url.startswith("https://") for url in urls):
        raise RuntimeError(f"Approved item {item_id} contains a non-public image URL.")

    # Atomically claim the item so overlapping runs cannot publish it twice.
    claim = (
        db.table(TABLE)
        .update({"status": "PUBLISHING"})
        .eq("id", item_id)
        .eq("status", "APPROVED")
        .eq("human_approval", True)
        .execute()
    )
    if not claim.data:
        print("SKIP_ALREADY_CLAIMED: another run claimed this item.")
        return

    try:
        if len(urls) == 1:
            container = graph_post(f"{ig_user_id}/media", token, {"image_url": urls[0], "caption": row.get("caption") or ""})
            creation_id = container.get("id")
            if not creation_id:
                raise RuntimeError("Meta did not return a single-image container ID.")
            wait_until_ready(creation_id, token)
        else:
            child_ids = []
            for index, url in enumerate(urls, 1):
                child = graph_post(f"{ig_user_id}/media", token, {"image_url": url, "is_carousel_item": "true"})
                child_id = child.get("id")
                if not child_id:
                    raise RuntimeError("Meta did not return carousel child ID for slide " + str(index) + ".")
                wait_until_ready(child_id, token)
                child_ids.append(child_id)
                print(f"CAROUSEL_CHILD_READY slide={index} id={child_id}")
            parent = graph_post(f"{ig_user_id}/media", token, {"media_type": "CAROUSEL", "caption": row.get("caption") or "", "children": ",".join(child_ids)})
            creation_id = parent.get("id")
            if not creation_id:
                raise RuntimeError("Meta did not return a carousel container ID.")
            wait_until_ready(creation_id, token)

        published = graph_post(f"{ig_user_id}/media_publish", token, {"creation_id": creation_id})
        media_id = published.get("id")
        if not media_id:
            raise RuntimeError("Meta publish response did not contain a media ID.")

        db.table(TABLE).update({
            "status": "PUBLISHED",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "instagram_media_id": media_id,
        }).eq("id", item_id).eq("status", "PUBLISHING").execute()

        print(f"INSTAGRAM_PUBLISHED item={item_id} media_id={media_id}")
    except Exception:
        # Keep the item out of the automatic retry path if the API outcome is ambiguous.
        # A human can inspect Instagram before moving it back to APPROVED.
        print(f"PUBLISH_ATTENTION_REQUIRED item={item_id}; status left as PUBLISHING to prevent duplicates.")
        raise

if __name__ == "__main__":
    main()
