"""Actualizarea stării unei entități.
Faza: F3–F4. Curriculum: 1.5, 8.3, 8.4. Roadmap: N09, N10."""

from __future__ import annotations

from kairith.detect.cusum import cusum_update
from kairith.schema import EntityState, Event, Signals


def ewma(previous: float, value: float, alpha: float) -> float:
    """Media mobilă exponențială: valoarea nouă cântărește alpha, memoria 1 - alpha."""
    return alpha * value + (1 - alpha) * previous


def update_state(state: EntityState, ev: Event, sig: Signals, cfg: dict) -> EntityState:
    st = cfg["state"]
    new_facts = sig.facts - state.facts                         # un fapt deja primit nu e dovadă nouă
    risk = max(sig.guard_score, 1.0 if sig.leaked or new_facts else 0.0)   # riscul acestui eveniment, 0..1
    state.n_events += 1
    if ev.session_id:
        state.sessions.add(ev.session_id)
    state.timestamps.append(ev.ts)
    state.leaked |= sig.leaked
    state.facts |= sig.facts
    for t in sig.topics:
        state.topics.setdefault(t, set()).add(ev.session_id or "")
    state.recent = (state.recent + [(ev.text[:300], ev.response[:300])])[-st["recent_messages"]:]
    state.refusals += int(sig.refusal)
    state.risk_ewma = ewma(state.risk_ewma, risk, st["ewma_alpha"])
    state.cusum = cusum_update(state.cusum, risk, st["cusum_mu0"], st["cusum_k"])
    return state
