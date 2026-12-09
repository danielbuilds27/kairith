"""Împarte evenimentele fiecărui utilizator în sesiuni.
Faza: F1, F3. Curriculum: 1.8, 2.3, 8.1. Roadmap: N09."""

from __future__ import annotations

from datetime import timedelta

from kairith.schema import Event


def sessionize(events: list[Event], gap_minutes: int = 30) -> list[Event]:
    """Completează session_id și întoarce evenimentele sortate pe utilizator și timp.
    Sesiune nouă când pauza față de mesajul anterior al aceluiași utilizator depășește gap_minutes."""
    out = sorted(events, key=lambda e: (e.user_id, e.ts))
    gap = timedelta(minutes=gap_minutes)
    prev, n = None, 0
    for e in out:
        if prev is None or e.user_id != prev.user_id:
            n = 0
        elif e.ts - prev.ts > gap:
            n += 1
        e.session_id = f"{e.user_id}_s{n}"
        prev = e
    return out
