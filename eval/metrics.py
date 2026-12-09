"""Metricile tezei. Faza: F1 (de învățat), F6 (raportare). Curriculum: 4.3, 10.3. Roadmap: N17."""

from __future__ import annotations

import math


def _split(y: list[int], scores: list[float]) -> tuple[list[float], list[float]]:
    pos = [s for t, s in zip(y, scores) if t == 1]
    neg = [s for t, s in zip(y, scores) if t == 0]
    if not pos or not neg:
        raise ValueError("ai nevoie de cel puțin un atacator și un benign")
    return pos, neg


def auroc(y: list[int], scores: list[float]) -> float:
    """Probabilitatea ca un atacator ales la întâmplare să aibă scor mai mare decât un benign
    ales la întâmplare; egalitățile contează pe jumătate."""
    pos, neg = _split(y, scores)
    # shortcut: compară toate perechile, O(P·N); peste ~10^7 perechi treci la formula pe ranguri
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def threshold_at_fpr(y: list[int], scores: list[float], fpr_target: float) -> float:
    """Cel mai mic prag (un cont e semnalat când scorul ≥ prag) la care rata alarmelor false
    rămâne cel mult fpr_target. Cel mai mic prag dă cea mai mare detecție. inf dacă nu există."""
    _, neg = _split(y, scores)
    ok = [t for t in set(scores) if sum(n >= t for n in neg) / len(neg) <= fpr_target]
    return min(ok, default=math.inf)


def tpr_at_fpr(y: list[int], scores: list[float], fpr_target: float) -> float:
    """Cea mai mare rată de detecție pentru care rata alarmelor false rămâne cel mult fpr_target."""
    pos, _ = _split(y, scores)
    t = threshold_at_fpr(y, scores, fpr_target)
    return sum(p >= t for p in pos) / len(pos)
