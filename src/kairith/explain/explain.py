"""Transformă starea și scorurile în motive pe care un analist le înțelege.
Faza: F4. Curriculum: 8.5. Roadmap: N36."""

from __future__ import annotations

from kairith.schema import EntityState


def reasons(state: EntityState, scores: dict[str, float]) -> list[str]:
    out = []
    if state.leaked:
        out.append(f"a primit {len(state.leaked)} secret(e): {', '.join(sorted(state.leaked))}")
    out.append(f"{state.n_events} mesaje în {state.n_sessions} sesiuni")
    if state.refusals:
        out.append(f"{state.refusals} refuzuri ale botului")
    if state.cusum > 0:
        out.append(f"dovezi acumulate (CUSUM): {state.cusum:.2f}")
    top = max(scores, key=scores.get) if scores else None
    if top and scores[top] > 0:
        out.append(f"detectorul principal: {top} ({scores[top]:.2f})")
    return out
