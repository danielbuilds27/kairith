"""Arhiva evenimentelor, a deciziilor și a feedback-ului analistului, în SQLite.
Curriculum: 2.1–2.4. Roadmap: N26. PostgreSQL e pasul următor când mai multe procese scriu deodată (D7).

Doar ID-uri pseudonimizate intră aici. Interogările sunt parametrizate: niciun text lipit în SQL.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta

from kairith.schema import Decision, Event

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, session_id TEXT,
    ts TEXT NOT NULL, prompt TEXT, raspuns TEXT, tokens_in INTEGER, tokens_out INTEGER);
CREATE INDEX IF NOT EXISTS events_user_ts ON events(user_id, ts);
CREATE TABLE IF NOT EXISTS decisions(user_id TEXT NOT NULL, ts TEXT NOT NULL, scor REAL NOT NULL,
    actiune TEXT NOT NULL, motive TEXT NOT NULL, scoruri TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS decisions_user_ts ON decisions(user_id, ts);
CREATE TABLE IF NOT EXISTS feedback(user_id TEXT NOT NULL, ts TEXT NOT NULL, eticheta TEXT NOT NULL);
"""


class EventsDB:
    def __init__(self, path: str) -> None:
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()                 # o conexiune, folosită de worker și de dashboard
        with self.lock:
            self.conn.executescript(SCHEMA)

    def _write(self, sql: str, params: tuple) -> None:
        with self.lock, self.conn:                   # `with conn` = tranzacție: totul sau nimic
            self.conn.execute(sql, params)

    def save_event(self, ev: Event) -> None:
        self._write("INSERT OR REPLACE INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (ev.event_id, ev.user_id, ev.session_id, ev.ts.isoformat(), ev.text, ev.response,
                     ev.tokens_in, ev.tokens_out))

    def save_decision(self, d: Decision, ts: datetime) -> None:
        self._write("INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?)",
                    (d.entity_id, ts.isoformat(), d.score, d.action, json.dumps(d.reasons, ensure_ascii=False),
                     json.dumps(d.scores)))

    def save_feedback(self, user_id: str, eticheta: str) -> None:
        self._write("INSERT INTO feedback VALUES (?, ?, ?)", (user_id, datetime.now().isoformat(), eticheta))

    def _read(self, sql: str, params: tuple = ()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, params)]

    def history(self, user_id: str) -> list[dict]:
        return self._read("SELECT * FROM events WHERE user_id = ? ORDER BY ts", (user_id,))

    def decisions(self, user_id: str) -> list[dict]:
        return self._read("SELECT * FROM decisions WHERE user_id = ? ORDER BY ts", (user_id,))

    def latest(self) -> list[dict]:
        """Ultima decizie a fiecărei entități, cele mai suspecte primele."""
        return self._read("""
            SELECT d.*, (SELECT COUNT(*) FROM events e WHERE e.user_id = d.user_id) AS mesaje
            FROM decisions d
            WHERE d.ts = (SELECT MAX(ts) FROM decisions WHERE user_id = d.user_id)
            ORDER BY d.scor DESC""")

    def purge(self, retention_days: int) -> None:
        """Retenția (GDPR): șterge textul și deciziile mai vechi de retention_days."""
        cutoff = (datetime.now() - timedelta(days=retention_days)).isoformat()
        for table in ("events", "decisions"):
            self._write(f"DELETE FROM {table} WHERE ts < ?", (cutoff,))   # numele tabelului e constant, nu de la client
