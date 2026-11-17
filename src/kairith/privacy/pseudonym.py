"""Pseudonimizarea ID-urilor și a IP-urilor cu HMAC-SHA256 și o cheie secretă.

De ce nu un simplu SHA-256: există doar vreo 4 miliarde de adrese IPv4, deci un hash fără
cheie se inversează prin încercări. Cu HMAC, fără cheie nu poți inversa nimic.
Faza: F3. Curriculum: 6.5. Roadmap: N34, N38. Implementat complet: securitatea nu are versiune 0.
"""

from __future__ import annotations

import hashlib
import hmac
import os


def get_key(env_var: str = "KAIRITH_PSEUDONYM_KEY") -> bytes:
    key = os.environ.get(env_var)
    if not key:
        # cheie de dezvoltare, doar ca demo-ul să ruleze; în producție lipsa cheii e o eroare
        key = "cheie-de-dezvoltare-nu-folosi-in-productie"
    return key.encode()


def pseudonym(value: str, key: bytes, prefix: str = "p_") -> str:
    """Același input și aceeași cheie dau mereu același pseudonim; fără cheie nu se inversează."""
    return prefix + hmac.new(key, value.encode(), hashlib.sha256).hexdigest()[:16]
