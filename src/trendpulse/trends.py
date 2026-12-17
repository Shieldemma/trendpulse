"""Trend analysis.

Theme momentum
    A theme's share of all posts in the last 90 days against its share in the
    90 days before that. Shares (not counts) correct for overall volume
    changing. Each change comes with a 95% interval on the ratio of shares
    (Katz log method) and a two-proportion z-test, so a +60% on 12 posts is not
    read like a +60% on 1,200. A source only counts in a comparison if its
    history covers both windows: Reddit listings reach back ~1,000 posts, so a
    busy subreddit joins once weekly runs have built up its history.

Emerging terms
    Words and two-word phrases in titles that are over-represented in the last
    30 days against the 150 days before, scored with the weighted log-odds
    ratio with an informative Dirichlet prior (Monroe, Colaresi & Quinn 2008).
    It down-weights rare words that a plain ratio would rank first.

Problem signals
    Problem posts from the last 7 days ranked by engagement.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import llm, problems
from .text import content_terms
from .themes import OTHER, ThemeClassifier

Z95 = 1.959963984540054


def prepare(df: pd.DataFrame, classifier: ThemeClassifier | None = None) -> pd.DataFrame:
    classifier = classifier or ThemeClassifier.from_config()
    df = classifier.label(df)
    df = problems.label(df)
    df = llm.apply(df)
    # where the LLM labelled a post, its theme wins (it read the whole post)
    df["final_theme"] = df["llm_theme"].where(df["llm_theme"].notna(), df["theme"])
    df["final_is_problem"] = df["llm_is_problem"].where(df["llm_is_problem"].notna(), df["is_problem"])
    df["final_is_problem"] = df["final_is_problem"].astype(bool)
    df["engagement"] = np.log1p(df["points"].clip(lower=0)) + 1.5 * np.log1p(df["comments"].clip(lower=0))
    return df


def as_of_date(df: pd.DataFrame) -> pd.Timestamp:
    """End of the last complete UTC day in the data."""
    return df["created_at"].max().floor("D")


def _pnorm_two_sided(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


def two_proportion(x1: int, n1: int, x2: int, n2: int) -> tuple[float, float]:
    """z statistic and two-sided p-value for p1 != p2."""
    if min(n1, n2) == 0:
        return 0.0, 1.0
    p = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return 0.0, 1.0
    z = (x1 / n1 - x2 / n2) / se
    return z, _pnorm_two_sided(z)


def ratio_ci(x1: int, n1: int, x2: int, n2: int) -> tuple[float, float]:
    """95% interval for (x1/n1)/(x2/n2) by the Katz log method (0.5 added to empty cells)."""
    if x1 == 0 or x2 == 0:
        x1, x2, n1, n2 = x1 + 0.5, x2 + 0.5, n1 + 0.5, n2 + 0.5
    r = (x1 / n1) / (x2 / n2)
    se = math.sqrt(max(1 / x1 - 1 / n1 + 1 / x2 - 1 / n2, 0))
    return r * math.exp(-Z95 * se), r * math.exp(Z95 * se)


@dataclass
class Windows:
    as_of: pd.Timestamp
    cur_start: pd.Timestamp
    prev_start: pd.Timestamp
    days: int
    sources: list[str]
    reduced: bool  # True when history was too short for the full window


def windows(df: pd.DataFrame, as_of: pd.Timestamp, days: int = 90) -> Windows:
    first = df.groupby("source")["created_at"].min()
    need = as_of - pd.Timedelta(days=2 * days) + pd.Timedelta(days=3)
    sources = sorted(first[first <= need].index)
    reduced = False
    if not sources:
        # not enough history anywhere: split what we have in half
        span = (as_of - df["created_at"].min()).days
        days = max(span // 2, 1)
        sources = sorted(first.index)
        reduced = True
    return Windows(as_of, as_of - pd.Timedelta(days=days), as_of - pd.Timedelta(days=2 * days), days, sources, reduced)


def theme_momentum(df: pd.DataFrame, w: Windows, min_posts: int = 20) -> pd.DataFrame:
    d = df[df["source"].isin(w.sources)]
    cur = d[(d["created_at"] >= w.cur_start) & (d["created_at"] < w.as_of)]
    prev = d[(d["created_at"] >= w.prev_start) & (d["created_at"] < w.cur_start)]
    n1, n2 = len(cur), len(prev)
    c1, c2 = cur["final_theme"].value_counts(), prev["final_theme"].value_counts()
    p1 = cur[cur["final_is_problem"]]["final_theme"].value_counts()
    rows = []
    for theme in sorted(set(c1.index) | set(c2.index)):
        if theme == OTHER:
            continue
        x1, x2 = int(c1.get(theme, 0)), int(c2.get(theme, 0))
        z, p = two_proportion(x1, n1, x2, n2)
        lo, hi = ratio_ci(x1, n1, x2, n2)
        share1, share2 = (x1 / n1 if n1 else 0.0), (x2 / n2 if n2 else 0.0)
        rows.append(
            {
                "theme": theme,
                "posts_current": x1,
                "posts_previous": x2,
                "share_current": share1,
                "share_previous": share2,
                "change": (share1 / share2 - 1) if share2 else float("nan"),
                "change_low": lo - 1,
                "change_high": hi - 1,
                "z": z,
                "p_value": p,
                "problem_posts": int(p1.get(theme, 0)),
                "enough_data": x1 >= min_posts and x2 >= min_posts,
            }
        )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["significant"] = out["enough_data"] & (out["p_value"] < 0.05)
    out["direction"] = np.where(
        ~out["significant"], "flat", np.where(out["change"] > 0, "rising", "falling")
    )
    # a theme with no posts before cannot have a ratio; call it new once it has volume
    new = (out["posts_previous"] == 0) & (out["posts_current"] >= min_posts)
    out.loc[new, "direction"] = "new"
    return out.sort_values("change", ascending=False, na_position="last").reset_index(drop=True)


def weekly_share(df: pd.DataFrame, sources: list[str], as_of: pd.Timestamp) -> pd.DataFrame:
    """Share of posts per theme per ISO week (Monday start), complete weeks only."""
    d = df[df["source"].isin(sources) & (df["created_at"] < as_of)].copy()
    d["week"] = (d["created_at"].dt.tz_convert(None).dt.to_period("W-SUN").dt.start_time)
    last_full = (as_of.tz_convert(None) - pd.Timedelta(days=7)).to_period("W-SUN").start_time
    d = d[d["week"] <= last_full]
    first_week = d["week"].min()
    d = d[d["week"] > first_week]  # first week is usually partial
    counts = d.groupby(["week", "final_theme"]).size().unstack(fill_value=0)
    return counts.div(counts.sum(axis=1), axis=0)


def emerging_terms(
    df: pd.DataFrame, as_of: pd.Timestamp, recent_days: int = 30, base_days: int = 150,
    min_count: int = 8, top: int = 25, alpha0: float = 1000.0, min_z: float = 1.96,
) -> pd.DataFrame:
    recent = df[(df["created_at"] >= as_of - pd.Timedelta(days=recent_days)) & (df["created_at"] < as_of)]
    base = df[
        (df["created_at"] >= as_of - pd.Timedelta(days=recent_days + base_days))
        & (df["created_at"] < as_of - pd.Timedelta(days=recent_days))
    ]
    # count each term once per post so one long post cannot dominate
    def count(frame):
        c = Counter()
        for t in frame["title"]:
            c.update(set(content_terms(t)))
        return c

    ci, cj = count(recent), count(base)
    if not ci or not cj:
        return pd.DataFrame(columns=["term", "recent", "base", "z", "example"])
    ni, nj = sum(ci.values()), sum(cj.values())
    total = ci + cj
    nt = ni + nj
    rows = []
    for term, yi in ci.items():
        if yi < min_count:
            continue
        yj = cj.get(term, 0)
        aw = alpha0 * total[term] / nt
        d = math.log((yi + aw) / (ni + alpha0 - yi - aw)) - math.log((yj + aw) / (nj + alpha0 - yj - aw))
        var = 1 / (yi + aw) + 1 / (yj + aw)
        rows.append({"term": term, "recent": yi, "base": yj, "z": d / math.sqrt(var)})
    out = pd.DataFrame(rows)
    if out.empty:
        return pd.DataFrame(columns=["term", "recent", "base", "z", "example"])
    out = out[out["z"] >= min_z].sort_values(["z", "recent"], ascending=False)
    # One phrase shows up as several overlapping terms ("stablecoin remittance",
    # "remittance", "remittance rails"). Keep the first bigram and drop any term
    # that shares a word with a kept term and has nearly the same count.
    counts = dict(zip(out["term"], out["recent"]))
    zs = dict(zip(out["term"], out["z"]))
    # One story shows up as several terms ("jensen", "huang", "jensen huang").
    # Pick phrases first, then keep a single word only if no kept phrase
    # already accounts for at least half of its posts.
    bigrams = [t for t in sorted(zs, key=zs.get, reverse=True) if " " in t]
    unigrams = [t for t in sorted(zs, key=zs.get, reverse=True) if " " not in t]
    kept: list[str] = []
    for term in bigrams:
        words = set(term.split())
        if any(words & set(k.split()) and abs(counts[k] - counts[term]) <= 0.2 * counts[term] for k in kept):
            continue
        kept.append(term)
    for term in unigrams:
        if any(term in k.split() and counts[k] >= 0.5 * counts[term] for k in kept):
            continue
        kept.append(term)
    kept = sorted(kept, key=zs.get, reverse=True)[:top]
    out = out.set_index("term").loc[kept].reset_index()
    examples = []
    for term in out["term"]:
        hit = recent[recent["title"].str.lower().str.contains(term, regex=False)]
        examples.append(hit.nlargest(1, "engagement")["title"].iloc[0] if len(hit) else "")
    out["example"] = examples
    return out.reset_index(drop=True)


def problem_signals(df: pd.DataFrame, as_of: pd.Timestamp, days: int = 7, total: int = 20, per_theme: int = 4) -> pd.DataFrame:
    d = df[
        df["final_is_problem"]
        & (df["created_at"] >= as_of - pd.Timedelta(days=days))
        & (df["created_at"] < as_of)
    ].sort_values("engagement", ascending=False)
    d = d.groupby("final_theme", group_keys=False).head(per_theme).head(total)
    cols = ["final_theme", "title", "llm_problem", "community", "source", "points", "comments", "url", "created_at"]
    return d[cols].reset_index(drop=True)


def llm_agreement(df: pd.DataFrame) -> dict:
    lab = df[df["llm_theme"].notna()]
    if lab.empty:
        return {"labelled": 0}
    return {
        "labelled": int(len(lab)),
        "theme_agreement": float((lab["llm_theme"] == lab["theme"]).mean()),
        "problem_confirmed": float(lab.loc[lab["is_problem"], "llm_is_problem"].astype(bool).mean())
        if lab["is_problem"].any() else None,
    }


def summary(df: pd.DataFrame, as_of: pd.Timestamp) -> dict:
    week = df[(df["created_at"] >= as_of - pd.Timedelta(days=7)) & (df["created_at"] < as_of)]
    return {
        "as_of": as_of.strftime("%Y-%m-%d"),
        "posts_total": int(len(df)),
        "posts_week": int(len(week)),
        "problems_week": int(week["final_is_problem"].sum()),
        "communities_week": int(week["community"].nunique()),
        "first_post": df["created_at"].min().strftime("%Y-%m-%d"),
        "by_source": {k: int(v) for k, v in df["source"].value_counts().items()},
        "classified_share": float((df["final_theme"] != OTHER).mean()),
    }
