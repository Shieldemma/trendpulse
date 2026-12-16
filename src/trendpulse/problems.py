"""Problem detection: does a post describe a pain point or ask for a tool?

A transparent weighted-phrase score. Strong signals (an explicit request for
a tool, "I wish there was", "how do you handle") score 2; weaker ones
(frustration words, a question in an Ask HN title) score 1. A post with a
score of 2 or more is a problem post. Launch posts (Show HN) need a strong
signal in the title: a launch post's body describing the founder's own
problem is backstory, not a request. "Launch HN" counts as a launch post.
"""

from __future__ import annotations

import re

import pandas as pd

STRONG = [
    r"is there (?:a|an|any) (?:tool|app|service|way|software|saas|platform|product)",
    r"(?:looking|searching) for (?:a|an) (?:tool|app|service|software|solution|platform)",
    r"i wish (?:there (?:was|were)|i could|someone would)",
    r"how do (?:you|y'?all|people|others|teams) (?:handle|manage|deal with|track|keep track|organi[sz]e)",
    r"what do (?:you|people) use (?:for|to)",
    r"any (?:good )?(?:tool|tools|app|apps|software|service)s? (?:for|that)",
    r"anyone (?:else )?(?:struggling|dealing|fighting) with",
    r"(?:tired|sick) of",
    r"pain point",
    r"would (?:you |anyone )?pay for",
    r"need (?:a|an) (?:better |simple |easier )?(?:way|tool|app) to",
    r"(?:recommend|recommendation)s? (?:for )?(?:a |an )?(?:tool|app|software|service)",
    r"(?:any|good|best|looking for|need|recommend)\w* (?:an? )?(?:open[- ]source )?alternatives? (?:to|for)",
    r"^ask hn:.*alternatives? (?:to|for)",
    r"drives? me (?:crazy|nuts|insane)",
    r"spend(?:ing|s)? (?:hours|days|so much time)",
    r"waste (?:of )?(?:time|hours)",
    r"(?:is|was) a nightmare",
    r"why is (?:it|there) no",
    r"doesn'?t exist",
]

WEAK = [
    r"frustrat",
    r"struggl",
    r"annoying",
    r"hard to",
    r"can'?t find",
    r"workaround",
    r"manual(?:ly)?\b",
    r"\bhate\b",
    r"\bbroken\b",
    r"\bhelp\b",
    r"time[- ]consuming",
    r"tedious",
    r"\bexpensive\b",
]

HN_COMMUNITIES = ("hackernews", "ask_hn", "show_hn")

_STRONG = [re.compile(p) for p in STRONG]
_WEAK = [re.compile(p) for p in WEAK]


def _community(title: str, community: str) -> str:
    # "Launch HN" posts are YC launch announcements: treat them like Show HN
    if (title or "").lower().startswith("launch hn"):
        return "show_hn"
    return community


def score(title: str, text: str = "", community: str = "") -> tuple[int, bool]:
    """Return (score, has_strong_signal)."""
    community = _community(title, community)
    blob = f"{title or ''} {text or ''}".lower()
    strong = sum(1 for p in _STRONG if p.search(blob))
    weak = sum(1 for p in _WEAK if p.search(blob))
    s = 2 * strong + weak
    if community == "ask_hn" or community not in HN_COMMUNITIES:
        # Reddit posts and Ask HN are conversations; a question title is a mild signal
        if "?" in (title or ""):
            s += 1
    return s, strong > 0


def is_problem(title: str, text: str = "", community: str = "") -> bool:
    if _community(title, community) == "show_hn":
        # a launch post's body tells the founder's backstory ("I got tired of...");
        # only a request in the title counts
        return score(title, "", community)[1]
    return score(title, text, community)[0] >= 2


def label(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    res = [score(a, b, c) for a, b, c in zip(df["title"], df["text"], df["community"])]
    df["problem_score"] = [r[0] for r in res]
    df["is_problem"] = [
        is_problem(a, b, c) for a, b, c in zip(df["title"], df["text"], df["community"])
    ]
    return df
