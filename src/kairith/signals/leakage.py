"""Inventarul de scurgeri: ce secrete ale companiei au apărut în răspunsuri.
Faza: F3–F4. Curriculum: 8.3. Roadmap: N07, N11. E unghiul propriu al tezei."""

from __future__ import annotations


def canary_leaks(response: str, canaries: list[str]) -> set[str]:
    """Codurile canary găsite exact în răspuns. Un canary e un șir unic, deci orice apariție e o scurgere."""
    return {c for c in canaries if c in response}


def semantic_leaks(response: str, fragments, threshold: float) -> set[str]:
    """TODO(F4, modulele 5.2 și 8.3): compară embedding-ul răspunsului cu embeddings-urile
    fragmentelor secrete și întoarce ID-urile fragmentelor peste prag. Pragul îl alegi pe validare.
    """
    raise NotImplementedError("Faza F4: vezi modulul 8.3 din curriculum.")
