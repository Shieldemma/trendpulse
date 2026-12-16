"""Optional LLM labelling of problem posts.

Runs only when ANTHROPIC_API_KEY is set. It re-labels the most-discussed
problem posts with a theme, confirms whether they really are problems, and
writes a one-line summary of the problem. Labels are cached in
data/llm_labels.jsonl keyed by post and prompt version, so each post is paid
for once. A per-run cap keeps the weekly cost small.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pandas as pd
import requests

from .config import DATA_DIR

log = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
CACHE = DATA_DIR / "llm_labels.jsonl"
API = "https://api.anthropic.com/v1/messages"
BATCH = 20

SYSTEM = """You label online posts for a startup-problem research project.
For each post decide:
- theme: exactly one of the allowed themes, or "Other".
- is_problem: true only if the author describes a pain point they or their team have,
  or asks for a tool/service that does not seem to exist. Launch announcements,
  news, opinion pieces and general questions are false.
- problem: if is_problem, one plain sentence (max 20 words) naming who has the
  problem and what it is. Otherwise "".
Answer with a JSON array only, one object per post: {"id", "theme", "is_problem", "problem"}."""


def load_cache(path: Path = CACHE) -> dict[str, dict]:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                out[rec["key"]] = rec
    return out


def _key(source: str, pid: str) -> str:
    return f"{PROMPT_VERSION}:{source}:{pid}"


def _call(posts: list[dict], themes: list[str], model: str, api_key: str) -> list[dict]:
    body = {
        "model": model,
        "max_tokens": 4000,
        "system": SYSTEM + "\nAllowed themes: " + ", ".join(themes),
        "messages": [{"role": "user", "content": json.dumps(posts, ensure_ascii=False)}],
    }
    resp = requests.post(
        API,
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json=body,
        timeout=120,
    )
    resp.raise_for_status()
    text = "".join(b.get("text", "") for b in resp.json().get("content", []))
    start, end = text.find("["), text.rfind("]")
    return json.loads(text[start : end + 1])


def label(df: pd.DataFrame, themes: list[str], limit: int = 300) -> int:
    """Label up to `limit` uncached problem posts, most-discussed first. Returns count."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        log.info("llm: ANTHROPIC_API_KEY not set, skipping")
        return 0
    model = os.environ.get("TRENDPULSE_MODEL", "claude-haiku-5-5")
    cache = load_cache()
    todo = df[df["is_problem"]].copy()
    todo["_key"] = [_key(s, i) for s, i in zip(todo["source"], todo["id"])]
    todo = todo[~todo["_key"].isin(cache)]
    todo = todo.assign(_eng=todo["points"] + 2 * todo["comments"]).nlargest(limit, "_eng")
    done = 0
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "a", encoding="utf-8") as fh:
        for i in range(0, len(todo), BATCH):
            chunk = todo.iloc[i : i + BATCH]
            posts = [
                {"id": k, "title": t, "text": x[:600], "community": c}
                for k, t, x, c in zip(chunk["_key"], chunk["title"], chunk["text"], chunk["community"])
            ]
            try:
                out = _call(posts, themes, model, api_key)
            except (requests.RequestException, ValueError) as exc:
                log.warning("llm: batch failed (%s); stopping this run", exc)
                break
            for rec in out:
                if rec.get("id") not in set(chunk["_key"]):
                    continue
                theme = rec.get("theme") if rec.get("theme") in themes else "Other"
                fh.write(
                    json.dumps(
                        {
                            "key": rec["id"],
                            "theme": theme,
                            "is_problem": bool(rec.get("is_problem")),
                            "problem": str(rec.get("problem", ""))[:200],
                            "model": model,
                        }
                    )
                    + "\n"
                )
                done += 1
    log.info("llm: labelled %d posts", done)
    return done


def apply(df: pd.DataFrame) -> pd.DataFrame:
    """Attach cached LLM labels as llm_theme / llm_is_problem / llm_problem columns."""
    cache = load_cache()
    keys = [_key(s, i) for s, i in zip(df["source"], df["id"])]
    df = df.copy()
    df["llm_theme"] = [cache.get(k, {}).get("theme") for k in keys]
    df["llm_is_problem"] = [cache.get(k, {}).get("is_problem") for k in keys]
    df["llm_problem"] = [cache.get(k, {}).get("problem", "") for k in keys]
    return df
