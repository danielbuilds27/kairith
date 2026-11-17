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


def analyze(events: list[Event], cfg: dict, pseudonymize: bool = True) -> dict[str, Decision]:
    if pseudonymize:                                            # (10) confidențialitate, înainte de tot
        key = get_key(cfg["privacy"]["key_env"])
        for e in events:
            e.user_id = pseudonym(e.user_id, key)
            e.ip_hash = pseudonym(e.ip_hash, key, "ip_") if e.ip_hash else ""
    store = InMemoryStore()                                     # (3) starea
    for ev in sessionize(events, cfg["session_gap_minutes"]):   # (1) sesiuni
        sig = extract_signals(ev, cfg)                          # (2) semnale
        store.put(update_state(store.get(ev.user_id), ev, sig, cfg))
    detectors = build_detectors(cfg)                            # (4) detectori
    decisions = {}
    for state in store.all():
        score, scores = run_cascade(state, detectors, cfg)
        decisions[state.entity_id] = Decision(
            entity_id=state.entity_id, score=round(score, 3),
            action=choose_action(score, state, cfg),            # (6) răspuns
            reasons=reasons(state, scores), scores=scores)      # (5) explicații
    return decisions
