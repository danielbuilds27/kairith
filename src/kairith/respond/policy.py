"""Răspunsul gradat. Blocarea automată se face doar cu dovadă sigură; restul trece prin om.
Faza: F4–F5. Curriculum: 6.3. Roadmap: N36."""

from __future__ import annotations

from kairith.schema import EntityState


def choose_action(score: float, state: EntityState, cfg: dict) -> str:
    p = cfg["policy"]
    if state.leaked and p["blocare_doar_cu_dovada"]:
        return "blocare"                        # dovada e sigură: un canary a ieșit
    if score >= p["revizuire"]:
        return "revizuire"                      # un om decide
    if score >= p["limitare"]:
        return "limitare"
    if score >= p["frictiune"]:
        return "frictiune"
    return "permite"
