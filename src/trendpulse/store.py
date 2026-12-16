"""Post storage: one Parquet file per source and month.

Monthly partitions keep each weekly commit small: a run only rewrites the
months it touched. Rows are de-duplicated on (source, id), keeping the most
recently fetched copy so scores and comment counts stay current.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import POSTS_DIR

COLUMNS = [
    "source",       # "hackernews" or "reddit"
    "id",           # source-native id, string
    "community",    # subreddit name, or "hackernews" / "ask_hn" / "show_hn"
    "created_at",   # UTC timestamp
    "title",
    "text",         # body, cleaned and truncated
    "url",          # link to the discussion
    "points",
    "comments",
    "fetched_at",   # UTC timestamp of the fetch
]


def empty_frame() -> pd.DataFrame:
    df = pd.DataFrame({c: pd.Series(dtype="object") for c in COLUMNS})
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
    df["fetched_at"] = pd.to_datetime(df["fetched_at"], utc=True)
    df["points"] = df["points"].astype("int64")
    df["comments"] = df["comments"].astype("int64")
    return df


def normalise(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return empty_frame()
    df = df.copy()
    for c in COLUMNS:
        if c not in df:
            df[c] = None
    df = df[COLUMNS]
    df["id"] = df["id"].astype(str)
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
    df["fetched_at"] = pd.to_datetime(df["fetched_at"], utc=True)
    df["points"] = pd.to_numeric(df["points"], errors="coerce").fillna(0).astype("int64")
    df["comments"] = pd.to_numeric(df["comments"], errors="coerce").fillna(0).astype("int64")
    df["title"] = df["title"].fillna("").astype(str)
    df["text"] = df["text"].fillna("").astype(str)
    return df


def _dedupe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values("fetched_at")
    return df.drop_duplicates(["source", "id"], keep="last").sort_values("created_at")


def save(new: pd.DataFrame, root: Path = POSTS_DIR) -> int:
    """Merge new rows into the monthly partitions. Returns rows written."""
    new = normalise(new)
    if new.empty:
        return 0
    written = 0
    month = new["created_at"].dt.strftime("%Y-%m")
    for (source, ym), part in new.groupby([new["source"], month]):
        path = root / source / f"{ym}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            part = pd.concat([normalise(pd.read_parquet(path)), part], ignore_index=True)
        part = _dedupe(part)
        part.to_parquet(path, index=False)
        written += len(part)
    return written


def load(root: Path = POSTS_DIR) -> pd.DataFrame:
    files = sorted(root.glob("*/*.parquet"))
    if not files:
        return empty_frame()
    return _dedupe(pd.concat([normalise(pd.read_parquet(f)) for f in files], ignore_index=True))


def latest_created(source: str, root: Path = POSTS_DIR) -> pd.Timestamp | None:
    files = sorted((root / source).glob("*.parquet"))
    if not files:
        return None
    df = pd.read_parquet(files[-1], columns=["created_at"])
    if df.empty:
        return None
    return pd.to_datetime(df["created_at"], utc=True).max()
