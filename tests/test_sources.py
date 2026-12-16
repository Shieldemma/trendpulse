from datetime import datetime, timezone

import pandas as pd

from trendpulse import store
from trendpulse.sources import hackernews, reddit

NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)


def test_parse_hn_hits():
    hits = [
        {"objectID": "1", "title": "Ask HN: How do you track cloud spend?", "story_text": "<p>We use &amp; hate spreadsheets</p>",
         "points": 40, "num_comments": 12, "created_at_i": 1765800000, "_tags": ["story", "ask_hn"]},
        {"objectID": "2", "title": "Show HN: A thing", "points": 5, "num_comments": 0, "created_at_i": 1765800100, "_tags": ["story", "show_hn"]},
        {"objectID": "3", "title": None, "created_at_i": 1765800200},
    ]
    rows = hackernews.parse_hits(hits, NOW)
    assert [r["community"] for r in rows] == ["ask_hn", "show_hn"]
    assert rows[0]["text"] == "We use & hate spreadsheets"
    assert rows[0]["url"].endswith("id=1")


def test_parse_reddit_listing_skips_stickied_and_nsfw():
    children = [
        {"data": {"id": "a", "subreddit": "SaaS", "created_utc": 1765800000, "title": "Need a tool to track churn",
                  "selftext": "help", "permalink": "/r/SaaS/comments/a/", "score": 10, "num_comments": 4, "author": "someone"}},
        {"data": {"id": "b", "subreddit": "SaaS", "created_utc": 1765800000, "title": "Rules", "stickied": True}},
        {"data": {"id": "c", "subreddit": "SaaS", "created_utc": 1765800000, "title": "x", "over_18": True}},
    ]
    rows = reddit.parse_listing(children, NOW)
    assert len(rows) == 1 and rows[0]["community"] == "saas"
    assert "author" not in rows[0]  # usernames are never stored


def test_store_dedupes_keeping_latest(tmp_path):
    base = {"source": "hackernews", "id": "1", "community": "hackernews", "title": "t", "text": "", "url": "u",
            "created_at": pd.Timestamp("2026-12-01", tz="UTC")}
    store.save(pd.DataFrame([{**base, "points": 5, "comments": 1, "fetched_at": pd.Timestamp("2026-12-02", tz="UTC")}]), tmp_path)
    store.save(pd.DataFrame([{**base, "points": 50, "comments": 9, "fetched_at": pd.Timestamp("2026-12-09", tz="UTC")}]), tmp_path)
    df = store.load(tmp_path)
    assert len(df) == 1 and df["points"].iloc[0] == 50
    assert (tmp_path / "hackernews" / "2026-12.parquet").exists()
