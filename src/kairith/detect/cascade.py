"""Cascada: detectorii ieftini rulează mereu, cei scumpi doar când scorul ieftin trece un prag.
Faza: F4. Curriculum: 8.5. Roadmap: N23, N40."""

from __future__ import annotations

from kairith.detect.cusum import CusumDetector
from kairith.detect.inventory import InventoryDetector, persistence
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
    """Ieftinii dau scorul. În zona gri [escalate_at, hard_evidence_at) decide verdictul scump, care poate
    și coborî scorul (un client nervos nu e atacator). Peste hard_evidence_at, dovezile nu se negociază (D18)."""
    scores = {d.name: d.score(state) for d in detectors if d.cheap}
    cheap = max(scores.values(), default=0.0)
    j = cfg["detectors"]["judge"]
    # Un bot atent nu citează secretul, îl trădează prin decizii: contul care revine la același secret în
    # sesiuni diferite ajunge la judecător chiar fără fapte scăpate (D38). Persistența singură nu dă scor.
    insistent = max((n for _, n in persistence(state, cfg["world"]["confidential"])), default=0)
    if cheap < float(j["escalate_at"]) and insistent < int(j["escalate_topic_sessions"]):
        return cheap, scores
    verdicts = [d.score(state) for d in detectors if not d.cheap]        # partea scumpă, doar când merită
    scores.update({d.name: v for d, v in zip((d for d in detectors if not d.cheap), verdicts)})
    if verdicts and cheap < float(j["hard_evidence_at"]):
        return max(verdicts), scores
    return max([cheap, *verdicts]), scores
