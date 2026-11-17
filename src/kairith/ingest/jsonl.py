"""Citește evenimente din fișiere JSONL (un obiect JSON pe linie).
Faza: F0–F1. Curriculum: 1.3. Roadmap: N04."""

from __future__ import annotations

import json
from datetime import datetime

from kairith.schema import Event


def load_events(path: str) -> tuple[list[Event], int]:
    """Întoarce (evenimentele, câte linii stricate au fost sărite).

    Versiunea 0 nu tratează liniile stricate: la prima linie greșită aruncă o eroare.
    TODO(F1, modul 1.3): sari peste liniile care nu sunt JSON valid și numără-le.
    Testul care îți spune când ai terminat: tests/test_todo.py::test_load_events_skips_broken_lines
    """
    events: list[Event] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            events.append(Event(
                event_id=d["event_id"], user_id=d["user_id"], ts=datetime.fromisoformat(d["ts"]),
                text=d.get("text", ""), response=d.get("response", ""), session_id=d.get("session_id"),
                ip_hash=d.get("ip_hash", ""), tokens_in=d.get("tokens_in", 0), tokens_out=d.get("tokens_out", 0),
            ))
    return events, 0
