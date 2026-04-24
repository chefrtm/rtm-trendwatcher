"""HN collector via Algolia API.

Fetches current front-page stories and recent high-scoring stories.
Dedup by URL hash (falls back to objectID for Ask HN without URL).
"""
import sys
import time
from datetime import datetime, timezone

import requests

from db import connect, insert_item, make_hash

ALGOLIA_URL = "https://hn.algolia.com/api/v1/search"
SOURCE = "hn"
RECENT_WINDOW_HOURS = 72


def fetch_hn(tag: str, hits_per_page: int = 30, min_points: int | None = None, recent_only: bool = False) -> list[dict]:
    """Fetch HN stories by tag. Set recent_only=True to restrict to RECENT_WINDOW_HOURS."""
    filters: list[str] = []
    if min_points is not None:
        filters.append(f"points>{min_points}")
    if recent_only:
        cutoff = int(time.time()) - RECENT_WINDOW_HOURS * 3600
        filters.append(f"created_at_i>{cutoff}")
    params = {
        "tags": tag,
        "hitsPerPage": hits_per_page,
    }
    if filters:
        params["numericFilters"] = ",".join(filters)
    r = requests.get(ALGOLIA_URL, params=params, timeout=15)
    r.raise_for_status()
    return r.json().get("hits", [])


def ingest(hits: list[dict]) -> dict:
    """Insert hits, return counts."""
    stats = {"seen": len(hits), "inserted": 0, "dup": 0}
    with connect() as conn:
        for h in hits:
            url = h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}"
            title = h.get("title") or h.get("story_title")
            author = h.get("author")
            points = h.get("points")
            created = h.get("created_at")
            # posted_at: Algolia returns ISO like "2026-04-22T11:23:14.000Z"
            posted_at = created
            item_hash = make_hash(SOURCE, url)
            ok = insert_item(
                conn,
                source=SOURCE,
                hash=item_hash,
                url=url,
                author=author,
                title=title,
                text=h.get("story_text"),
                score=points,
                posted_at=posted_at,
                raw=h,
            )
            stats["inserted" if ok else "dup"] += 1
        conn.commit()
    return stats


def main():
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"[{now}] HN collector starting")
    hits_front = fetch_hn("front_page", hits_per_page=30)
    hits_story = fetch_hn("story", hits_per_page=30, min_points=100, recent_only=True)
    hits_show = fetch_hn("show_hn", hits_per_page=30, min_points=20, recent_only=True)
    hits_ask = fetch_hn("ask_hn", hits_per_page=30, min_points=50, recent_only=True)
    # merge (Algolia may return duplicates across tag queries — dedup by objectID client-side)
    seen_ids: set = set()
    merged = []
    for h in hits_front + hits_story + hits_show + hits_ask:
        if h["objectID"] not in seen_ids:
            seen_ids.add(h["objectID"])
            merged.append(h)
    print(
        f"[fetch] front_page={len(hits_front)} story(p>100)={len(hits_story)} "
        f"show_hn(p>20)={len(hits_show)} ask_hn(p>50)={len(hits_ask)} merged={len(merged)}"
    )
    stats = ingest(merged)
    print(f"[ingest] seen={stats['seen']} inserted={stats['inserted']} dup={stats['dup']}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[error] {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
