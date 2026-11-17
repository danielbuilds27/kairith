"""Încarcă configurația din configs/*.yaml. Nimic din ce se poate regla nu stă în cod.
Faza: F0. Roadmap: N48 (experimente reproductibile)."""

from __future__ import annotations

from pathlib import Path

import yaml


def load_config(path: str | Path = "configs/default.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)
