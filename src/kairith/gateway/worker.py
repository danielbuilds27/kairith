"""Calea asincronă: consumă evenimentele din coadă și actualizează decizia fiecărei entități.
Faza: F5. Curriculum: 9.2. Roadmap: N29, N41.

Un singur fir, deci starea unei entități e actualizată mereu în ordine. O coadă în memorie ajunge
pentru un proces; mai multe procese de gateway cer o coadă comună (Redis Streams) și starea în RedisStore.
"""

from __future__ import annotations

import logging
import queue
import threading
from datetime import datetime

from kairith.ingest.sessionize import session_index
from kairith.pipeline import step
from kairith.schema import Decision, Event
from kairith.state.store import InMemoryStore

log = logging.getLogger("kairith.worker")


class Worker:
    def __init__(self, cfg: dict, detectors: list, db=None, maxsize: int = 10_000) -> None:
        self.cfg, self.detectors, self.db = cfg, detectors, db
        self.q: queue.Queue[Event] = queue.Queue(maxsize)
        self.store = InMemoryStore()
        self.decisions: dict[str, Decision] = {}               # citite de calea rapidă a gateway-ului
        self.last: dict[str, tuple[datetime, int]] = {}         # sesionarea incrementală

    def submit(self, ev: Event) -> bool:
        """False dacă coada e plină: evenimentul nu e analizat, dar cererea clientului nu e oprită."""
        try:
            self.q.put_nowait(ev)
            return True
        except queue.Full:
            return False

    def handle(self, ev: Event) -> Decision:
        n = session_index(self.last.get(ev.user_id), ev.ts, self.cfg["session_gap_minutes"])
        self.last[ev.user_id] = (ev.ts, n)
        ev.session_id = f"{ev.user_id}_s{n}"
        decision = step(ev, self.store, self.detectors, self.cfg)
        self.decisions[ev.user_id] = decision
        if self.db:
            self.db.save_event(ev)
            self.db.save_decision(decision, ev.ts)
        return decision

    def run(self) -> None:
        while True:
            ev = self.q.get()
            try:
                self.handle(ev)
            except Exception:                    # un eveniment stricat nu are voie să oprească analiza celorlalte
                log.exception("eveniment neanalizat: %s", ev.event_id)
            finally:
                self.q.task_done()

    def start(self) -> Worker:
        threading.Thread(target=self.run, daemon=True, name="kairith-worker").start()
        return self
