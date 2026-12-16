"""A small HTTP helper with polite retries."""

from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger(__name__)

USER_AGENT = "trendpulse/0.1 (open-source research project; github.com/Shieldemma/trendpulse)"


class FetchError(RuntimeError):
    pass


def get_json(
    session: requests.Session,
    url: str,
    params: dict | None = None,
    headers: dict | None = None,
    retries: int = 4,
    pause: float = 0.0,
) -> dict:
    """GET a JSON document, backing off on 429 and 5xx. Raises FetchError."""
    hdrs = {"User-Agent": USER_AGENT, **(headers or {})}
    delay = 2.0
    for attempt in range(retries + 1):
        try:
            resp = session.get(url, params=params, headers=hdrs, timeout=30)
        except requests.RequestException as exc:
            if attempt == retries:
                raise FetchError(f"{url}: {exc}") from exc
            time.sleep(delay)
            delay *= 2
            continue
        if resp.status_code == 200:
            if pause:
                time.sleep(pause)
            return resp.json()
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
            wait = float(resp.headers.get("Retry-After", delay))
            log.info("HTTP %s from %s, retrying in %.0fs", resp.status_code, url, wait)
            time.sleep(min(wait, 60))
            delay *= 2
            continue
        raise FetchError(f"{url}: HTTP {resp.status_code}")
    raise FetchError(f"{url}: gave up")
