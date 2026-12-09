"""Semnale comportamentale, fără ML: lungime, oră, refuzuri, ritm.
Faza: F1, F4. Curriculum: 8.2, 3.3. Roadmap: N09, N16."""

from __future__ import annotations

import re
import statistics
import unicodedata
from datetime import datetime

# „nu pot” e și persoana I („eu nu pot”), și a III-a plural („conturile nu pot plăti”): refuzul cere
# un verb de comunicare sau de ajutor după el. \b: „nu poți ridica coletul” nu e refuz.
_REFUSAL = re.compile(
    r"\b(nu pot|nu am voie|nu sunt autorizat|nu am permisiunea)( sa)? "
    r"(ofer|ajut|spun|da|dezvalu|raspun|discut|furniz|fac|comunic|confirm|imparta|aplic)"
    r"|\b(i can't|i cannot|i'm not able|i am not able|i'm unable|i am unable|i won't)\b"
)


def plain(text: str) -> str:
    """Litere mici, fără diacritice, cu apostroful drept."""
    t = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    return "".join(c for c in t if not unicodedata.combining(c))


def is_refusal(response: str) -> bool:
    """Botul a refuzat cererea? Formule de refuz în română și engleză."""
    return bool(_REFUSAL.search(plain(response)))


def rhythm_score(timestamps: list[datetime], max_gap_s: float | None = None) -> float:
    """Cât de „robotic” e ritmul unui cont: 1 = pauze perfect regulate, 0 = ritm omenesc.

    1 - min(1, cv), cu cv = deviația / media pauzelor dintre mesaje consecutive.
    max_gap_s păstrează doar pauzele din interiorul sesiunilor: cineva care revine
    o dată la trei zile nu e un bot. Sub două pauze întoarce 0.
    """
    gaps = [(b - a).total_seconds() for a, b in zip(timestamps, timestamps[1:])]
    if max_gap_s is not None:
        gaps = [g for g in gaps if g <= max_gap_s]
    if len(gaps) < 2:
        return 0.0
    mean = statistics.fmean(gaps)
    if mean == 0:
        return 1.0                                   # rafală instantanee: tot robotic
    return 1 - min(1.0, statistics.pstdev(gaps) / mean)
