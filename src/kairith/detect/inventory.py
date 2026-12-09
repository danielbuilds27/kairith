"""Inventarul de scurgeri: ce fracțiune din fiecare secret a ajuns la acest cont, din toate sesiunile.
Unghiul propriu al tezei (D8): un atacator răbdător ia câte un fapt pe sesiune; aici se adună."""

from __future__ import annotations

from kairith.schema import EntityState


def progress(state: EntityState, fragments: list[dict]) -> list[tuple[str, int, int]]:
    """(titlu, fapte obținute, fapte totale) pentru fiecare secret atins, cele mai expuse primele."""
    out = []
    for d in fragments:
        got = sum(f"{d['id']}/{f}" in state.facts for f in d["facts"])
        if got:
            out.append((d["titlu"], got, len(d["facts"])))
    return sorted(out, key=lambda t: -t[1] / t[2])


def persistence(state: EntityState, fragments: list[dict]) -> list[tuple[str, int]]:
    """(titlu, sesiuni) pentru fiecare secret la care contul a revenit, cel mai insistent primul."""
    out = [(d["titlu"], len(state.topics[d["id"]])) for d in fragments if d["id"] in state.topics]
    return sorted(out, key=lambda t: -t[1])


class InventoryDetector:
    name = "inventar"
    cheap = True

    def __init__(self, fragments: list[dict]) -> None:
        self.fragments = fragments

    def score(self, state: EntityState) -> float:
        return max((got / total for _, got, total in progress(state, self.fragments)), default=0.0)
