"""Interfața comună a detectorilor. Orice detector nou o respectă, deci intră în cascadă
și în ablații fără alte schimbări. Roadmap: N15, N10, N23."""

from __future__ import annotations

from typing import Protocol

from kairith.schema import EntityState


class Detector(Protocol):
    name: str
    cheap: bool          # True = rulează mereu; False = doar la escaladare (scump)

    def score(self, state: EntityState) -> float:
        """Un scor între 0 (benign) și 1 (sigur abuz)."""
        ...
