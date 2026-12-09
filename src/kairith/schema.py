"""Contractul dintre componente: singurele tipuri de date pe care și le transmit.

Regula: o componentă primește și întoarce doar aceste tipuri. Așa poți înlocui
implementarea unei componente (dict → Redis, reguli → LightGBM) fără să atingi restul.
Faza: F0–F1. Curriculum: modulul 1.5. Roadmap: N04.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Event:
    """Un mesaj al utilizatorului și răspunsul botului, așa cum le vede gateway-ul."""

    event_id: str
    user_id: str                  # pseudonimizat înainte să intre în restul sistemului
    ts: datetime
    text: str
    response: str
    session_id: str | None = None # completat de ingest/sessionize.py
    ip_hash: str = ""
    tokens_in: int = 0
    tokens_out: int = 0


@dataclass
class Signals:
    """Semnalele ieftine calculate pentru un singur eveniment."""

    event_id: str
    length: int
    hour: int
    guard_score: float = 0.0      # 0..1, de la gardul per mesaj
    refusal: bool = False         # botul a refuzat
    leaked: set[str] = field(default_factory=set)   # codurile canary găsite în răspuns: dovadă sigură
    facts: set[str] = field(default_factory=set)    # faptele confidențiale din răspuns, „secret/fapt”
    topics: set[str] = field(default_factory=set)   # secretele pe care le atinge întrebarea (id-uri)
    embedding: list[float] | None = None            # F2


@dataclass
class EntityState:
    """Memoria compactă a unei entități (un cont), actualizată la fiecare eveniment."""

    entity_id: str
    n_events: int = 0
    sessions: set[str] = field(default_factory=set)
    timestamps: list[datetime] = field(default_factory=list)
    leaked: set[str] = field(default_factory=set)   # canary-urile primite: dovadă sigură
    facts: set[str] = field(default_factory=set)    # inventarul de scurgeri: faptele primite, din toate sesiunile
    refusals: int = 0
    risk_ewma: float = 0.0
    cusum: float = 0.0
    topics: dict[str, set[str]] = field(default_factory=dict)  # secret -> sesiunile în care contul a revenit la el
    recent: list[tuple[str, str]] = field(default_factory=list)  # (mesaj, răspunsul botului), doar pentru judecător
    judge_score: float = 0.0                        # ultimul verdict al judecătorului LLM
    judge_note: str = ""
    judge_at: int = 0                               # n_events la ultimul verdict; 0 = încă nejudecat

    @property
    def n_sessions(self) -> int:
        return len(self.sessions)


@dataclass
class Decision:
    """Ce hotărăște Kairith despre o entitate și de ce."""

    entity_id: str
    score: float                  # 0..1
    action: str                   # permite | frictiune | limitare | revizuire | blocare
    reasons: list[str]
    scores: dict[str, float]      # scorul fiecărui detector, pentru explicații și ablații
