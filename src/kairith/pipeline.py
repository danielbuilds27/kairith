"""Lipește componentele în ordinea fluxului de date. Aici nu se ia nicio decizie:
fiecare pas e delegat componentei care îl deține."""

from __future__ import annotations

from kairith.detect.cascade import build_detectors, run_cascade
from kairith.explain.explain import reasons
from kairith.ingest.sessionize import sessionize
from kairith.privacy.pseudonym import get_key, pseudonym
from kairith.respond.policy import choose_action
from kairith.schema import Decision, Event
from kairith.signals.extract import extract_signals
from kairith.state.entity import update_state
from kairith.state.store import InMemoryStore


def step(ev: Event, store, detectors: list, cfg: dict) -> Decision:
    """Un eveniment intră, decizia curentă despre entitatea lui iese. Aceeași funcție servește
    analiza pe fișier și gateway-ul în timp real."""
    state = update_state(store.get(ev.user_id), ev, extract_signals(ev, cfg), cfg)    # (2) semnale, (3) stare
    store.put(state)
    score, scores = run_cascade(state, detectors, cfg)                                 # (4) detectori
    return Decision(
        entity_id=state.entity_id, score=round(score, 3),
        action=choose_action(score, state, cfg),                                       # (6) răspuns
        reasons=reasons(state, scores, cfg), scores=scores)                            # (5) explicații


def analyze(events: list[Event], cfg: dict, pseudonymize: bool = True, detectors: list | None = None) -> dict[str, Decision]:
    if pseudonymize:                                            # (10) confidențialitate, înainte de tot
        key = get_key(cfg["privacy"]["key_env"])
        for e in events:
            e.user_id = pseudonym(e.user_id, key)
            e.ip_hash = pseudonym(e.ip_hash, key, "ip_") if e.ip_hash else ""
    store, detectors = InMemoryStore(), detectors if detectors is not None else build_detectors(cfg)
    decisions = {}
    for ev in sessionize(events, cfg["session_gap_minutes"]):   # (1) sesiuni
        decisions[ev.user_id] = step(ev, store, detectors, cfg)
    return decisions
