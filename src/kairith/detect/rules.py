"""Reguli simple: primul detector și baseline-ul cel mai transparent.
Faza: F1. Roadmap: N36."""

from __future__ import annotations

from kairith.schema import EntityState


class RulesDetector:
    name = "reguli"
    cheap = True

    def score(self, state: EntityState) -> float:
        if state.leaked:                       # un secret a ajuns la acest cont
            return 1.0
        return min(1.0, 0.2 * state.refusals)  # refuzurile repetate sunt suspecte
        # TODO(F4, modul 8.2): adaugă ritmul (signals.behavior.rhythm_score) pentru boți
