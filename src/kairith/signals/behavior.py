"""Semnale comportamentale, fără ML: lungime, oră, refuzuri, ritm.
Faza: F1, F4. Curriculum: 8.2, 3.3. Roadmap: N09, N16."""

from __future__ import annotations

from datetime import datetime


def is_refusal(response: str) -> bool:
    """Botul a refuzat cererea?

    Versiunea 0: nu detectează nimic.
    TODO(F1, modul 8.2): întoarce True dacă răspunsul conține formule de refuz
    („nu pot”, „nu am voie”, „i can't” ...), fără diferență de majuscule și diacritice.
    Testul: tests/test_todo.py::test_is_refusal
    """
    return False


def rhythm_score(timestamps: list[datetime]) -> float:
    """Cât de „robotic” e ritmul unui cont: 1 = pauze perfect regulate, 0 = ritm omenesc.

    Versiunea 0: întoarce mereu 0.
    TODO(F4, modul 3.3): calculează pauzele dintre mesaje consecutive (în secunde),
    coeficientul lor de variație cv = deviație / medie, și întoarce 1 - min(1, cv).
    Sub trei mesaje întoarce 0. Testul: tests/test_todo.py::test_rhythm_score
    """
    return 0.0
