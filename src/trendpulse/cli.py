"""Command line: trendpulse collect | label | build | run."""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timedelta, timezone

from . import llm, report, site, store, trends
from .config import DERIVED_DIR, REPORTS_DIR, sources_config, themes_config
from .sources import hackernews, reddit

log = logging.getLogger("trendpulse")


def _since(source: str, cfg: dict, now: datetime) -> datetime:
    last = store.latest_created(source)
    if last is None:
        return now - timedelta(days=cfg["backfill_days"])
    return last.to_pydatetime() - timedelta(days=cfg["overlap_days"])


def cmd_collect(args) -> None:
    cfg = sources_config()
    now = datetime.now(timezone.utc)
    if cfg["hackernews"]["enabled"] and "hackernews" in args.sources:
        since = _since("hackernews", cfg, now)
        df = hackernews.collect(since, now, cfg["hackernews"]["min_points"])
        log.info("hackernews: saved %d rows across partitions", store.save(df))
    if cfg["reddit"]["enabled"] and "reddit" in args.sources:
        since = _since("reddit", cfg, now)
        df = reddit.collect(cfg["reddit"]["subreddits"], since, cfg["reddit"]["max_pages_per_sub"])
        log.info("reddit: saved %d rows across partitions", store.save(df))


def cmd_label(args) -> None:
    df = trends.prepare(store.load())
    llm.label(df, list(themes_config()) + ["Other"], limit=args.limit)


def cmd_build(args) -> None:
    df = store.load()
    if df.empty:
        raise SystemExit("No posts stored yet. Run `trendpulse collect` first.")
    bundle = report.build(df)
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (DERIVED_DIR / "summary.json").write_text(json.dumps(bundle, indent=1, ensure_ascii=False), encoding="utf-8")
    md = report.markdown(bundle)
    (REPORTS_DIR / "latest.md").write_text(md, encoding="utf-8")
    (REPORTS_DIR / f"{bundle['summary']['as_of']}.md").write_text(md, encoding="utf-8")
    path = site.write(bundle)
    log.info("built %s and reports/latest.md", path)


def cmd_run(args) -> None:
    cmd_collect(args)
    cmd_label(args)
    cmd_build(args)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="trendpulse", description=__doc__)
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in [("collect", cmd_collect), ("label", cmd_label), ("build", cmd_build), ("run", cmd_run)]:
        sp = sub.add_parser(name)
        sp.set_defaults(fn=fn)
        if name in ("collect", "run"):
            sp.add_argument("--sources", nargs="+", default=["hackernews", "reddit"], choices=["hackernews", "reddit"])
        if name in ("label", "run"):
            sp.add_argument("--limit", type=int, default=300, help="max posts the LLM labels per run")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args.fn(args)


if __name__ == "__main__":
    main()
