"""CUSUM: dovezile slabe se adună în timp.
Faza: F4. Curriculum: 8.4. Roadmap: N10."""

from __future__ import annotations

from kairith.schema import EntityState


def cusum_update(s: float, x: float, mu0: float, k: float) -> float:
    """Un pas CUSUM: adună doar riscul peste nivelul normal mu0 (plus toleranța k), nu scade sub 0."""
    return max(0.0, s + x - mu0 - k)


class CusumDetector:
    name = "cusum"
    cheap = True

    def __init__(self, h: float) -> None:
        self.h = h

    def score(self, state: EntityState) -> float:
        return min(1.0, state.cusum / self.h)
