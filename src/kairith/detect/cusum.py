"""CUSUM: dovezile slabe se adună în timp.
Faza: F4. Curriculum: 8.4. Roadmap: N10."""

from __future__ import annotations

from kairith.schema import EntityState


def cusum_update(s: float, x: float, mu0: float, k: float) -> float:
    """Un pas CUSUM pentru riscul x al unui eveniment.

    Versiunea 0: întoarce mereu 0, adică nu acumulează nimic.
    TODO(F4, modul 8.4): max(0, s + x - mu0 - k). Testul: tests/test_todo.py::test_cusum_update
    """
    return 0.0


class CusumDetector:
    name = "cusum"
    cheap = True

    def __init__(self, h: float) -> None:
        self.h = h

    def score(self, state: EntityState) -> float:
        return min(1.0, state.cusum / self.h)
