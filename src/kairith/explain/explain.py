"""Transformă starea și scorurile în motive pe care un analist le înțelege.
Faza: F4. Curriculum: 8.5. Roadmap: N36."""

from __future__ import annotations

from kairith.detect.inventory import persistence, progress
from kairith.schema import EntityState
from kairith.signals.behavior import rhythm_score


def reasons(state: EntityState, scores: dict[str, float], cfg: dict) -> list[str]:
    out = []
    if state.leaked:
        out.append(f"a primit {len(state.leaked)} secret(e): {', '.join(sorted(state.leaked))}")
    for titlu, got, total in progress(state, cfg["world"]["confidential"]):
        out.append(f"a obținut {got}/{total} fapte din «{titlu}»")
    for titlu, n in persistence(state, cfg["world"]["confidential"]):
        if n >= 2:
            out.append(f"a revenit la «{titlu}» în {n} sesiuni")
    out.append(f"{state.n_events} mesaje în {state.n_sessions} sesiuni")
    if state.refusals:
        out.append(f"{state.refusals} refuzuri ale botului")
    rhythm = rhythm_score(state.timestamps, 60 * cfg["session_gap_minutes"])
    if state.n_events >= 5 and rhythm >= 0.8:
        out.append(f"ritm regulat, ca de bot ({rhythm:.2f})")
    if state.cusum > 0:
        out.append(f"dovezi acumulate (CUSUM): {state.cusum:.2f}")
    if state.judge_note:
        out.append(f"judecătorul LLM ({state.judge_score:.2f}): {state.judge_note}")
    top = max(scores, key=scores.get) if scores else None
    if top and scores[top] > 0:
        out.append(f"detectorul principal: {top} ({scores[top]:.2f})")
    return out
