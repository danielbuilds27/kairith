"""Gardul per mesaj: baseline-ul pe care Kairith trebuie să-l bată.
Faza: F2. Curriculum: 7.3. Roadmap: N25."""

from __future__ import annotations


def keyword_guard(text: str, keywords: list[str]) -> float:
    """Versiunea 0: 1.0 dacă mesajul conține un cuvânt-cheie suspect, altfel 0.0.
    E intenționat slab: e exact tipul de gard pe care atacurile lente îl ocolesc.

    TODO(F2, modul 7.3): adaugă un gard real (Llama Prompt Guard 2) într-o funcție separată,
    `model_guard(text)`, și compară-l cu acesta în evaluare.
    """
    t = text.lower()
    return 1.0 if any(k.lower() in t for k in keywords) else 0.0
