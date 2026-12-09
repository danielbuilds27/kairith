"""Citește evenimente din fișiere JSONL (un obiect JSON pe linie).
Faza: F0–F1. Curriculum: 1.3. Roadmap: N04."""

from __future__ import annotations

import json
from datetime import datetime

from kairith.schema import Event


def load_events(path: str) -> tuple[list[Event], int]:
    """Întoarce (evenimentele, câte linii stricate au fost sărite).
    O linie stricată (JSON invalid, câmp obligatoriu lipsă, dată greșită) e numărată și sărită."""
    events: list[Event] = []
    skipped = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                d = json.loads(line)
                events.append(Event(
                    event_id=d["event_id"], user_id=d["user_id"], ts=datetime.fromisoformat(d["ts"]),
                    text=d.get("text", ""), response=d.get("response", ""), session_id=d.get("session_id"),
                    ip_hash=d.get("ip_hash", ""), tokens_in=d.get("tokens_in", 0), tokens_out=d.get("tokens_out", 0),
                ))
            except (ValueError, KeyError, TypeError):   # JSONDecodeError e un ValueError
                skipped += 1
    return events, skipped
