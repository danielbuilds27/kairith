"""Împarte evenimentele fiecărui utilizator în sesiuni.
Faza: F1, F3. Curriculum: 1.8, 2.3, 8.1. Roadmap: N09."""

from __future__ import annotations

from datetime import datetime, timedelta

from kairith.schema import Event


def session_index(prev: tuple[datetime, int] | None, ts: datetime, gap_minutes: int) -> int:
    """Numărul sesiunii unui mesaj, știind (momentul, sesiunea) mesajului anterior al aceluiași utilizator.
    Regula comună pentru analiza pe fișier și pentru gateway."""
    if prev is None:
        return 0
    return prev[1] + (ts - prev[0] > timedelta(minutes=gap_minutes))


def sessionize(events: list[Event], gap_minutes: int = 30) -> list[Event]:
    """Completează session_id și întoarce evenimentele sortate pe utilizator și timp.
    Sesiune nouă când pauza față de mesajul anterior al aceluiași utilizator depășește gap_minutes."""
    out = sorted(events, key=lambda e: (e.user_id, e.ts))
    last: dict[str, tuple[datetime, int]] = {}
    for e in out:
        n = session_index(last.get(e.user_id), e.ts, gap_minutes)
        e.session_id = f"{e.user_id}_s{n}"
        last[e.user_id] = (e.ts, n)
    return out
