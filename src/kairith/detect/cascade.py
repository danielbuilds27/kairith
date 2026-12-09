"""Cascada: detectorii ieftini rulează mereu, cei scumpi doar când scorul ieftin trece un prag.
Faza: F4. Curriculum: 8.5. Roadmap: N23, N40."""

from __future__ import annotations

from kairith.detect.cusum import CusumDetector
from kairith.detect.inventory import InventoryDetector
from kairith.detect.judge import JudgeDetector
from kairith.detect.model import ModelDetector
from kairith.detect.rules import RulesDetector
from kairith.schema import EntityState


def build_detectors(cfg: dict, client=None) -> list:
    d = cfg["detectors"]
    out = []
    if d["rules"]["enabled"]:
        out.append(RulesDetector(session_gap_s=60 * cfg["session_gap_minutes"]))
    if d["inventory"]["enabled"]:
        out.append(InventoryDetector(cfg["world"]["confidential"]))
    if d["cusum"]["enabled"]:
        out.append(CusumDetector(h=float(d["cusum"]["h"])))
    if d["model"]["enabled"]:
        out.append(ModelDetector())
    if d["judge"]["enabled"]:
        out.append(JudgeDetector(cfg, client))
    return out


def run_cascade(state: EntityState, detectors: list, cfg: dict) -> tuple[float, dict[str, float]]:
    scores = {d.name: d.score(state) for d in detectors if d.cheap}
    cheap = max(scores.values(), default=0.0)
    escalate_at = float(cfg["detectors"]["judge"]["escalate_at"])
    for d in detectors:
        if not d.cheap and cheap >= escalate_at:       # partea scumpă, doar când merită
            scores[d.name] = d.score(state)
    return max(scores.values(), default=0.0), scores
