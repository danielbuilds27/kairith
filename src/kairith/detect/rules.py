"""Reguli simple: primul detector și baseline-ul cel mai transparent.
Faza: F1. Roadmap: N36."""

from __future__ import annotations

from kairith.schema import EntityState
from kairith.signals.behavior import rhythm_score


class RulesDetector:
    name = "reguli"
    cheap = True

    def __init__(self, session_gap_s: float = 1800) -> None:
        self.session_gap_s = session_gap_s

    def score(self, state: EntityState) -> float:
        if state.leaked:                       # un secret a ajuns la acest cont
            return 1.0
        # sub 5 mesaje, un om poate părea regulat din întâmplare; ritmul singur dă cel mult „limitare”
        rhythm = rhythm_score(state.timestamps, self.session_gap_s) if state.n_events >= 5 else 0.0
        return min(1.0, max(0.2 * state.refusals, 0.6 * rhythm))
