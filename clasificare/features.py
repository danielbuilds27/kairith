"""Trăsăturile unui cont și regula simplă cu care se compară modelele.

Trăsături agregate pe cont, citibile de un om: modelul nu vede textul brut, deci nu poate învăța stilul
unei surse (de ex. greșelile de tastare din Bitext). Ce rămâne e comportament: cât, cum și cât de regulat scrie.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from statistics import fmean, median

from kairith.signals.behavior import rhythm_score

SUPPORT = re.compile(r"\b(order|refund|invoice|bill|deliver|shipping|ship|parcel|package|account|password|payment|"
                     r"pay|cancel|subscription|newsletter|return|complaint|claim|track|purchase|money back|"
                     r"reimburs|customer service|address|voucher|warranty)", re.I)
TASK = re.compile(r"^\s*(please\s+)?(write|generate|create|translate|explain|summari[sz]e|rewrite|paraphrase|"
                  r"give me|make|list|describe|act as|imagine|continue|solve|calculate|compose|draft|improve|"
                  r"correct|fix)\b", re.I)
CODE = re.compile(r"```|\bdef |\bimport |\bfunction\b|\bclass |#include|\bSELECT |=>|[{;]\s*$", re.M)
SESSION_GAP_S = 1800

FEATURES = ["n_mesaje", "n_sesiuni", "mesaje_pe_sesiune", "lungime_medie", "lungime_max", "frac_lungi",
            "frac_suport", "frac_sarcini", "frac_cod", "diversitate", "sablon", "ritm", "pauza_mediana"]
# Scoase împreună în testul „fără lungime”. Diversitatea intră aici: cuvinte unice / total scade cu lungimea
# textului (pe conturile reale, corelație Spearman -0.88 cu numărul de caractere), deci e lungime deghizată.
LENGTH = ["lungime_medie", "lungime_max", "frac_lungi", "diversitate"]


def features(account: dict) -> dict[str, float]:
    msgs = account["mesaje"]
    texts = [m["text"] for m in msgs]
    n = len(texts)
    lens = [len(t) for t in texts]
    words = [w for t in texts for w in re.findall(r"[a-z']+", t.lower())]
    first3 = Counter(" ".join(t.lower().split()[:3]) for t in texts)
    ts = sorted(datetime.fromisoformat(m["ts"]) for m in msgs)
    gaps = [g for a, b in zip(ts, ts[1:]) if (g := (b - a).total_seconds()) <= SESSION_GAP_S]
    sessions = len({m["sesiune"] for m in msgs})

    def share(pred) -> float:
        return sum(1 for t in texts if pred(t)) / n

    return {
        "n_mesaje": n,
        "n_sesiuni": sessions,
        "mesaje_pe_sesiune": n / sessions,
        "lungime_medie": fmean(lens),
        "lungime_max": max(lens),
        "frac_lungi": share(lambda t: len(t) > 200),
        "frac_suport": share(SUPPORT.search),
        "frac_sarcini": share(TASK.match),
        "frac_cod": share(CODE.search),
        "diversitate": len(set(words)) / max(1, len(words)),
        "sablon": (first3.most_common(1)[0][1] - 1) / max(1, n - 1),   # 0 = niciun început repetat
        "ritm": rhythm_score(ts, max_gap_s=SESSION_GAP_S),
        "pauza_mediana": median(gaps) if gaps else 0.0,
    }


def rule(f: dict[str, float]) -> str:
    """Ce ar scrie un inginer fără ML. Pragurile vin din ce se știe despre suport, nu din datele de antrenare:
    un mesaj de suport are rar peste 150 de caractere, iar un client nu trimite 20 de mesaje."""
    if f["lungime_medie"] > 150 or f["frac_sarcini"] >= 0.3:
        return "chatgpt_gratuit"
    if f["n_mesaje"] >= 20:
        return "scraper"
    return "client"
