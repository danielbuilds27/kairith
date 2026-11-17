"""Împarte evenimentele fiecărui utilizator în sesiuni.
Faza: F1, F3. Curriculum: 1.8, 2.3, 8.1. Roadmap: N09."""

from __future__ import annotations

from kairith.schema import Event


def sessionize(events: list[Event], gap_minutes: int = 30) -> list[Event]:
    """Completează session_id și întoarce evenimentele sortate pe utilizator și timp.

    Versiunea 0: o sesiune pe utilizator pe zi. E greșit (două conversații din aceeași zi
    devin una), dar ține sistemul în funcțiune.
    TODO(F1, modul 1.8): sesiune nouă când pauza față de mesajul anterior al aceluiași
    utilizator depășește gap_minutes. Testul: tests/test_todo.py::test_sessionize_gap
    """
    out = sorted(events, key=lambda e: (e.user_id, e.ts))
    for e in out:
        e.session_id = f"{e.user_id}_{e.ts.date().isoformat()}"
    return out
