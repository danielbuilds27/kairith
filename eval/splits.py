"""Împărțirile corecte: pe actori, niciodată pe mesaje. Faza: F3–F4. Curriculum: 4.2. Roadmap: N17."""

from __future__ import annotations

import random


def split_by_group(groups: list[str], test_fraction: float, seed: int) -> tuple[list[int], list[int]]:
    """Indicii de antrenare și de test, astfel încât niciun grup (actor) să nu apară în ambele.
    Cu același seed, aceeași împărțire."""
    uniq = sorted(set(groups))
    random.Random(seed).shuffle(uniq)
    test_groups = set(uniq[: max(1, round(len(uniq) * test_fraction))])
    train = [i for i, g in enumerate(groups) if g not in test_groups]
    test = [i for i, g in enumerate(groups) if g in test_groups]
    return train, test
