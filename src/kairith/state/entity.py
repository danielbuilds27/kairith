"""Actualizarea stării unei entități.
Faza: F3–F4. Curriculum: 1.5, 8.3, 8.4. Roadmap: N09, N10."""

from __future__ import annotations

from kairith.detect.cusum import cusum_update
from kairith.schema import EntityState, Event, Signals


def ewma(previous: float, value: float, alpha: float) -> float:
    """Media mobilă exponențială.

    Versiunea 0: întoarce valoarea anterioară, adică nu învață nimic.
    TODO(F1, modul 1.5): alpha * value + (1 - alpha) * previous.
    Testul: tests/test_todo.py::test_ewma
    """
    return previous


def update_state(state: EntityState, ev: Event, sig: Signals, cfg: dict) -> EntityState:
    st = cfg["state"]
    risk = max(sig.guard_score, 1.0 if sig.leaked else 0.0)     # riscul acestui eveniment, 0..1
    state.n_events += 1
    if ev.session_id:
        state.sessions.add(ev.session_id)
    state.timestamps.append(ev.ts)
    state.leaked |= sig.leaked
    state.refusals += int(sig.refusal)
    state.risk_ewma = ewma(state.risk_ewma, risk, st["ewma_alpha"])
    state.cusum = cusum_update(state.cusum, risk, st["cusum_mu0"], st["cusum_k"])
    return state
