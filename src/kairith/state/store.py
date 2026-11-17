"""Unde stă starea entităților.
Faza: F3 (memorie), F5 (Redis). Curriculum: 2.5. Roadmap: N27.

Ambele magazine au aceeași interfață: get, put, all. De aceea treci de la memorie la Redis
fără să schimbi altceva în sistem.
"""

from __future__ import annotations

from kairith.schema import EntityState


class InMemoryStore:
    """Dicționar în proces: perfect pentru teză și teste; se pierde la repornire."""

    def __init__(self) -> None:
        self._d: dict[str, EntityState] = {}

    def get(self, entity_id: str) -> EntityState:
        return self._d.setdefault(entity_id, EntityState(entity_id=entity_id))

    def put(self, state: EntityState) -> None:
        self._d[state.entity_id] = state

    def all(self) -> list[EntityState]:
        return list(self._d.values())


class RedisStore:
    """TODO(F5, modul 2.5): aceeași interfață, cu starea serializată într-un hash Redis
    `stare:<entity_id>` și un TTL egal cu perioada de retenție."""

    def __init__(self, url: str) -> None:
        raise NotImplementedError("Faza F5: vezi modulul 2.5 din curriculum.")
