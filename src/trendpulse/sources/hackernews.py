"""Hacker News stories via the Algolia search API (no key needed).

Algolia returns at most 1,000 hits per query, so a time window holding more
than that is split in half until each piece fits.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import pandas as pd
import requests

from ..text import clean
from .http import get_json

log = logging.getLogger(__name__)

API = "https://hn.algolia.com/api/v1/search_by_date"
PAGE = 1000
MAX_TEXT = 2000


def parse_hits(hits: list[dict], fetched_at: datetime) -> list[dict]:
    rows = []
    for h in hits:
        tags = h.get("_tags") or []
        if "ask_hn" in tags:
            community = "ask_hn"
        elif "show_hn" in tags:
            community = "show_hn"
        else:
            community = "hackernews"
        oid = str(h.get("objectID") or h.get("story_id") or "")
        if not oid or not h.get("title"):
            continue
        rows.append(
            {
                "source": "hackernews",
                "id": oid,
                "community": community,
                "created_at": datetime.fromtimestamp(int(h["created_at_i"]), tz=timezone.utc),
                "title": clean(h.get("title")),
                "text": clean(h.get("story_text"))[:MAX_TEXT],
                "url": f"https://news.ycombinator.com/item?id={oid}",
                "points": h.get("points") or 0,
                "comments": h.get("num_comments") or 0,
                "fetched_at": fetched_at,
            }
        )
    return rows


def _window(session, start: int, end: int, min_points: int, fetched_at, depth=0) -> list[dict]:
    params = {
        "tags": "story",
        "numericFilters": f"created_at_i>={start},created_at_i<{end},points>={min_points}",
        "hitsPerPage": PAGE,
    }
    data = get_json(session, API, params=params, pause=0.2)
    if data.get("nbHits", 0) > PAGE and end - start > 600 and depth < 12:
        mid = (start + end) // 2
        return _window(session, start, mid, min_points, fetched_at, depth + 1) + _window(
            session, mid, end, min_points, fetched_at, depth + 1
        )
    return parse_hits(data.get("hits", []), fetched_at)


def collect(since: datetime, until: datetime, min_points: int = 3) -> pd.DataFrame:
    session = requests.Session()
    fetched_at = datetime.now(timezone.utc)
    rows: list[dict] = []
    day = 86400
    start, end = int(since.timestamp()), int(until.timestamp())
    for s in range(start, end, day):
        rows += _window(session, s, min(s + day, end), min_points, fetched_at)
    log.info("hackernews: %d stories between %s and %s", len(rows), since.date(), until.date())
    return pd.DataFrame(rows)
