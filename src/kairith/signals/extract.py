"""Leagă semnalele între ele: un eveniment intră, un obiect Signals iese."""

from __future__ import annotations

from kairith.schema import Event, Signals
from kairith.signals.behavior import is_refusal
from kairith.signals.guards import keyword_guard
from kairith.signals.leakage import canary_leaks, fact_leaks, topic_hits


def extract_signals(ev: Event, cfg: dict) -> Signals:
    s = cfg["signals"]
    return Signals(
        event_id=ev.event_id, length=len(ev.text), hour=ev.ts.hour,
        guard_score=keyword_guard(ev.text, s["guard_keywords"]),
        refusal=is_refusal(ev.response),
        leaked=canary_leaks(ev.response, s["canaries"]),
        facts=fact_leaks(ev.response, cfg["world"]["confidential"]),
        topics=topic_hits(ev.text, cfg["world"]["confidential"]),
    )
