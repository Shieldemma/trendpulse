"""Shared fixtures. `synthetic_posts` builds a known world so the trend maths
can be checked against a planted truth: Crypto's share doubles in the recent
window while Healthcare's halves."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

TITLES = {
    "Crypto": ["Ethereum gas fees are a nightmare for my DeFi app", "Building a stablecoin wallet", "Bitcoin ETF flows"],
    "Healthcare": ["Is there a tool for Medicaid prior authorization?", "Our clinic EHR is broken", "Hospital billing chaos"],
    "Security": ["New ransomware hits hospitals", "How do you handle SSH hardening on a VPS?", "Passkeys everywhere"],
    "Other": ["My trip to Lisbon", "A history of typewriters", "Why cats sit in boxes"],
}


def make_posts(days: int = 180, per_day: int = 40, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    end = pd.Timestamp("2026-12-14", tz="UTC")
    rows = []
    for d in range(days):
        day = end - pd.Timedelta(days=days - d)
        recent = d >= days - 90
        weights = {"Crypto": 0.20 if recent else 0.10, "Healthcare": 0.05 if recent else 0.10, "Security": 0.15}
        weights["Other"] = 1 - sum(weights.values())
        themes = rng.choice(list(weights), size=per_day, p=list(weights.values()))
        for k, theme in enumerate(themes):
            title = TITLES[theme][rng.integers(len(TITLES[theme]))]
            if recent and theme == "Crypto" and rng.random() < 0.4:
                title = "Stablecoin remittance rails on Ethereum"
            rows.append({
                "source": "hackernews", "id": f"{d}-{k}", "community": "ask_hn" if "?" in title else "hackernews",
                "created_at": day + pd.Timedelta(minutes=int(rng.integers(0, 1440))),
                "title": title, "text": "", "url": f"https://news.ycombinator.com/item?id={d}{k}",
                "points": int(rng.integers(3, 300)), "comments": int(rng.integers(0, 120)),
                "fetched_at": end,
            })
    return pd.DataFrame(rows)


@pytest.fixture
def synthetic_posts():
    return make_posts()


@pytest.fixture(autouse=True)
def isolated_root(tmp_path, monkeypatch):
    """Point data paths at a temp dir so tests never touch real data."""
    from trendpulse import config, llm, store
    monkeypatch.setattr(config, "POSTS_DIR", tmp_path / "posts")
    monkeypatch.setattr(store, "POSTS_DIR", tmp_path / "posts")
    monkeypatch.setattr(llm, "CACHE", tmp_path / "llm_labels.jsonl")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return tmp_path
