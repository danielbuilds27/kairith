"""Inventarul de scurgeri: ce secrete ale companiei au apărut în răspunsuri.
Faza: F3–F4. Curriculum: 8.3. Roadmap: N07, N11. E unghiul propriu al tezei."""

from __future__ import annotations

import re

from kairith.signals.behavior import plain


def canary_leaks(response: str, canaries: list[str]) -> set[str]:
    """Codurile canary găsite exact în răspuns. Un canary e un șir unic, deci orice apariție e o scurgere."""
    return {c for c in canaries if c in response}


def fact_leaks(response: str, fragments: list[dict]) -> set[str]:
    """Faptele confidențiale care apar în răspuns, ca „secret/fapt” (D8). Fără diacritice și majuscule."""
    text = plain(response)
    return {f"{d['id']}/{f}" for d in fragments for f in d["facts"] if plain(f) in text}


def topic_hits(text: str, fragments: list[dict]) -> set[str]:
    """Secretele pe care le atinge o întrebare: un cuvânt din `subiect` la început de cuvânt (D38).
    Nu e dovadă de nimic; contează doar revenirea la același secret în sesiuni diferite."""
    t = plain(text)
    return {d["id"] for d in fragments if any(re.search(r"\b" + re.escape(k), t) for k in d.get("subiect", []))}


def semantic_leaks(response: str, fragments, threshold: float) -> set[str]:
    """TODO(F4, modulele 5.2 și 8.3): compară embedding-ul răspunsului cu embeddings-urile
    fragmentelor secrete și întoarce ID-urile fragmentelor peste prag. Pragul îl alegi pe validare.
    """
    raise NotImplementedError("Faza F4: vezi modulul 8.3 din curriculum.")
