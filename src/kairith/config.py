"""Încarcă configurația din configs/*.yaml. Nimic din ce se poate regla nu stă în cod.
Faza: F0. Roadmap: N48 (experimente reproductibile)."""

from __future__ import annotations

from pathlib import Path

import yaml


def load_config(path: str | Path = "configs/default.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if isinstance(cfg.get("world"), str):          # calea lumii devine conținutul ei, încărcat o dată
        with open(cfg["world"], encoding="utf-8") as f:
            cfg["world"] = yaml.safe_load(f)
    return cfg
