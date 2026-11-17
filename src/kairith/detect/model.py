"""Modelul pe caracteristici agregate (LightGBM).
Faza: F4. Curriculum: 4.4, 4.5. Roadmap: N15.

TODO(F4): transformă EntityState într-un vector de caracteristici (features(state)),
antrenează pe KairithBench în eval/, salvează modelul și încarcă-l aici. Instalare: uv sync --extra ml
"""

from __future__ import annotations

from kairith.schema import EntityState


class ModelDetector:
    name = "model"
    cheap = True

    def score(self, state: EntityState) -> float:
        raise NotImplementedError("Faza F4: vezi modulele 4.4 și 4.5 din curriculum.")
