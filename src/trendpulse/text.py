"""Text cleaning and tokenising shared by the classifiers and term analysis."""

from __future__ import annotations

import html
import re

_TAG = re.compile(r"<[^>]+>")
_URL = re.compile(r"https?://\S+")
_WS = re.compile(r"\s+")
_TOKEN = re.compile(r"[a-z0-9][a-z0-9+#.\-']*[a-z0-9+#]|[a-z0-9]")

STOPWORDS = frozenset(
    """
    a about above after again against all also am an and any are aren't as at be because been
    before being below between both but by can can't cannot could couldn't did didn't do does
    doesn't doing don't down during each even ever every few for from further get gets getting
    got had hadn't has hasn't have haven't having he her here hers herself him himself his how
    i i'd i'll i'm i've if in into is isn't it it's its itself just let's like make made many
    me might more most much must my myself new no nor not now of off on once one only or other
    ought our ours ourselves out over own really same see she should shouldn't so some still
    such than that that's the their theirs them themselves then there there's these they
    they're this those through to too under until up us use used using very via want was
    wasn't way we we're well were weren't what what's when where which while who whom why will
    with won't would wouldn't you you'd you'll you're you've your yours yourself yourselves
    show ask hn tell anyone someone something anything thing things people year years day days
    week weeks time first last good best better back go going know think need needs looking
    help work works working way ways year's 2024 2025 2026 vs
    """.split()
)


def clean(text: str | None) -> str:
    """Strip HTML, URLs and extra whitespace. Safe on None."""
    if not text:
        return ""
    text = html.unescape(text)
    text = _TAG.sub(" ", text)
    text = _URL.sub(" ", text)
    return _WS.sub(" ", text).strip()


def tokens(text: str) -> list[str]:
    # "huang's" and "huang" are the same word for trend counting
    return [t[:-2] if t.endswith("'s") else t for t in _TOKEN.findall(text.lower())]


def content_terms(text: str, bigrams: bool = True) -> list[str]:
    """Unigrams and bigrams with stopwords and pure numbers removed."""
    toks = [t for t in tokens(text) if t not in STOPWORDS and not t.isdigit() and len(t) > 1]
    out = list(toks)
    if bigrams:
        out += [f"{a} {b}" for a, b in zip(toks, toks[1:])]
    return out
