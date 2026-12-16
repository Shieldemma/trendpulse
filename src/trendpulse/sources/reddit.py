"""Reddit posts from a list of subreddits.

With REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET set (a free "script" app at
reddit.com/prefs/apps), it uses app-only OAuth, which Reddit expects from
automated clients. Without them it tries the public JSON listings, which
Reddit often refuses from cloud IPs; a refused subreddit is skipped, not fatal.

Usernames are never stored.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

import pandas as pd
import requests

from ..text import clean
from .http import USER_AGENT, FetchError, get_json

log = logging.getLogger(__name__)

MAX_TEXT = 2000


def _token(session: requests.Session) -> str | None:
    cid, secret = os.environ.get("REDDIT_CLIENT_ID"), os.environ.get("REDDIT_CLIENT_SECRET")
    if not (cid and secret):
        return None
    resp = session.post(
        "https://www.reddit.com/api/v1/access_token",
        auth=(cid, secret),
        data={"grant_type": "client_credentials"},
        headers={"User-Agent": USER_AGENT},
        timeout=30,
    )
    if resp.status_code != 200:
        log.warning("reddit: OAuth token request failed (HTTP %s)", resp.status_code)
        return None
    return resp.json().get("access_token")


def parse_listing(children: list[dict], fetched_at: datetime) -> list[dict]:
    rows = []
    for child in children:
        d = child.get("data", {})
        if d.get("stickied") or d.get("over_18") or not d.get("title"):
            continue
        rows.append(
            {
                "source": "reddit",
                "id": str(d["id"]),
                "community": str(d.get("subreddit", "")).lower(),
                "created_at": datetime.fromtimestamp(float(d["created_utc"]), tz=timezone.utc),
                "title": clean(d.get("title")),
                "text": clean(d.get("selftext"))[:MAX_TEXT],
                "url": "https://www.reddit.com" + d.get("permalink", ""),
                "points": d.get("score") or 0,
                "comments": d.get("num_comments") or 0,
                "fetched_at": fetched_at,
            }
        )
    return rows


def collect(subreddits: list[str], since: datetime, max_pages: int = 10) -> pd.DataFrame:
    session = requests.Session()
    token = _token(session)
    if token:
        base, headers, pause = "https://oauth.reddit.com", {"Authorization": f"bearer {token}"}, 0.7
    else:
        base, headers, pause = "https://www.reddit.com", {}, 2.0
        log.info("reddit: no OAuth credentials, trying public listings")
    fetched_at = datetime.now(timezone.utc)
    rows: list[dict] = []
    refused = 0
    for sub in subreddits:
        after = None
        got = 0
        for _ in range(max_pages):
            url = f"{base}/r/{sub}/new" + ("" if token else ".json")
            params = {"limit": 100, "raw_json": 1, **({"after": after} if after else {})}
            try:
                data = get_json(session, url, params=params, headers=headers, pause=pause, retries=2)
            except FetchError as exc:
                log.warning("reddit: skipped r/%s (%s)", sub, exc)
                refused += 1
                break
            listing = data.get("data", {})
            page = parse_listing(listing.get("children", []), fetched_at)
            rows += [r for r in page if r["created_at"] >= since]
            got += len(page)
            after = listing.get("after")
            if not after or not page or min(r["created_at"] for r in page) < since:
                break
        log.info("reddit: r/%s %d posts", sub, got)
        if refused >= 3 and not rows:
            log.warning("reddit: refusing requests; skipping the rest (set REDDIT_CLIENT_ID/SECRET)")
            break
    return pd.DataFrame(rows)
