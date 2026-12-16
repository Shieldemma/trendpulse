"""Paths and config loading."""

from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("TRENDPULSE_ROOT", Path(__file__).resolve().parents[2]))
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
POSTS_DIR = DATA_DIR / "posts"
DERIVED_DIR = DATA_DIR / "derived"
REPORTS_DIR = ROOT / "reports"
SITE_DIR = ROOT / "site"


def load_yaml(name: str) -> dict:
    with open(CONFIG_DIR / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def sources_config() -> dict:
    return load_yaml("sources.yaml")


def themes_config() -> dict[str, list[str]]:
    return load_yaml("themes.yaml")
