"""Metricile tezei. Faza: F1 (de învățat), F6 (raportare). Curriculum: 4.3, 10.3. Roadmap: N17."""

from __future__ import annotations


def auroc(y: list[int], scores: list[float]) -> float:
    """TODO(F1, modul 4.3): probabilitatea ca un atacator ales la întâmplare să aibă scor mai mare
    decât un benign ales la întâmplare (egalitățile contează pe jumătate). Testul: test_auroc"""
    raise NotImplementedError


def tpr_at_fpr(y: list[int], scores: list[float], fpr_target: float) -> float:
    """TODO(F1, modul 4.3): cea mai mare rată de detecție pentru care rata alarmelor false
    rămâne cel mult fpr_target. Testul: test_tpr_at_fpr"""
    raise NotImplementedError
