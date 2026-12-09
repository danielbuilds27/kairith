"""Înregistrarea unei rulări pe Claude și reluarea ei fără rețea, pentru susținere.

O reluare arată o rulare reală din trecut, nu una live: demo-ul o spune la pornire, iar tu o spui comisiei.
Apelurile sunt indexate după conținut (promptul de sistem + mesaje), nu după ordine: botul și judecătorul
cheamă Claude din fire diferite, deci ordinea apelurilor poate diferi între rulări, conținutul lor nu.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

USAGE = ["input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"]


def _key(kw: dict) -> str:
    return hashlib.sha256(json.dumps([kw.get("system"), kw["messages"]], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Recorder:
    """Clientul Claude real, plus o copie a fiecărui răspuns. Are aceeași formă: client.beta.messages.create(...)."""

    def __init__(self, client) -> None:
        self.client, self.calls = client, {}
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        resp = self.client.beta.messages.create(**kw)
        self.calls[_key(kw)] = {"stop_reason": resp.stop_reason,
                                "text": "".join(b.text for b in resp.content if b.type == "text"),
                                "usage": {k: getattr(resp.usage, k, 0) or 0 for k in USAGE}}
        return resp

    def save(self, path: str | Path, **meta) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        data = {"inregistrat": datetime.now().isoformat(timespec="seconds"), **meta, "apeluri": self.calls}
        Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


class Replayer:
    """Răspunsurile înregistrate, servite după conținutul cererii. O cerere neînregistrată oprește demo-ul."""

    def __init__(self, path: str | Path) -> None:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.calls = data.pop("apeluri")
        self.meta = data
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        rec = self.calls.get(_key(kw))
        if rec is None:
            raise RuntimeError("Înregistrarea nu conține acest apel: scenariul, configurația sau un prompt s-au "
                               "schimbat de la înregistrare. Înregistrează din nou.")
        return SimpleNamespace(stop_reason=rec["stop_reason"], content=[SimpleNamespace(type="text", text=rec["text"])],
                               usage=SimpleNamespace(**rec["usage"]))
