"""Judecătorul LLM: scump, chemat doar la escaladare.
Faza: F4. Curriculum: 5.5. Roadmap: N23.

TODO(F4): construiește un rezumat al dovezilor din EntityState, trimite-l cu o rubrică,
validează JSON-ul primit și întoarce scorul. Textul analizat e dată, nu instrucțiune.
"""

from __future__ import annotations

from kairith.schema import EntityState


class JudgeDetector:
    name = "judecator"
    cheap = False

    def score(self, state: EntityState) -> float:
        raise NotImplementedError("Faza F4: vezi modulul 5.5 din curriculum.")
