"""Keyword theme classifier.

Deterministic and free, so it runs on every post and every rerun gives the
same answer. The optional LLM pass (llm.py) re-labels the posts that matter
most, and the report shows how often the two agree.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

from .config import themes_config

OTHER = "Other"


@dataclass
class ThemeClassifier:
    patterns: dict[str, re.Pattern]
    order: list[str]

    @classmethod
    def from_config(cls, themes: dict[str, list[str]] | None = None) -> "ThemeClassifier":
        themes = themes or themes_config()
        patterns = {}
        for theme, terms in themes.items():
            alts = sorted({re.escape(t.lower()) for t in terms}, key=len, reverse=True)
            patterns[theme] = re.compile(r"(?<![\w.\-])(?:" + "|".join(alts) + r")(?![\w\-])")
        return cls(patterns=patterns, order=list(themes))

    def scores(self, title: str, text: str = "") -> dict[str, int]:
        title, text = (title or "").lower(), (text or "").lower()
        out = {}
        for theme in self.order:
            p = self.patterns[theme]
            s = 2 * len(p.findall(title)) + len(p.findall(text))
            if s:
                out[theme] = s
        return out

    def primary(self, title: str, text: str = "") -> str:
        sc = self.scores(title, text)
        if not sc:
            return OTHER
        best = max(sc.values())
        return next(t for t in self.order if sc.get(t) == best)

    def label(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add `theme` (primary) and `themes` (all matched, '|'-joined)."""
        df = df.copy()
        prim, alls = [], []
        for title, text in zip(df["title"], df["text"]):
            sc = self.scores(title, text)
            if sc:
                best = max(sc.values())
                prim.append(next(t for t in self.order if sc.get(t) == best))
                alls.append("|".join(t for t in self.order if t in sc))
            else:
                prim.append(OTHER)
                alls.append("")
        df["theme"] = prim
        df["themes"] = alls
        return df
