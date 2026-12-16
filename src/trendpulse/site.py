"""Writes the static dashboard (site/index.html + site/data.json)."""

from __future__ import annotations

import json
from pathlib import Path

from .config import SITE_DIR

TEMPLATE = Path(__file__).with_name("dashboard.html")


def write(bundle: dict, out: Path = SITE_DIR) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))
    (out / "data.json").write_text(payload, encoding="utf-8")
    html = TEMPLATE.read_text(encoding="utf-8").replace(
        "/*__DATA__*/null", payload.replace("</", "<\\/")
    )
    path = out / "index.html"
    path.write_text(html, encoding="utf-8")
    return path
