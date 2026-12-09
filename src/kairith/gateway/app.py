"""Gateway-ul HTTP: stă între aplicația companiei și LLM.
Faza: F5. Curriculum: 9.1, 9.2. Roadmap: N39, N40. Instalare: uv sync --extra server

  POST /v1/chat   Authorization: Bearer <cheia aplicației>   {"user": "...", "messages": [...]}
    1. autentifică aplicația (comparație în timp constant); entitatea = aplicația + utilizatorul ei,
       pseudonimizată imediat, deci un client nu-și poate alege identitatea altei aplicații (D23);
    2. calea rapidă: citește decizia deja calculată: blocare → 403, limitare → 429 dacă vine prea des,
       frictiune și revizuire trec, cu acțiunea în antetul X-Kairith-Actiune;
    3. trimite conversația la LLM, nemodificată;
    4. pune evenimentul în coada căii asincrone și întoarce răspunsul.
Coadă plină: fail-open, cererea trece și evenimentul e numărat ca neanalizat (D24).
"""

from __future__ import annotations

import hmac
import logging
import os
import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from kairith.gateway.worker import Worker
from kairith.privacy.pseudonym import pseudonym
from kairith.schema import Event

log = logging.getLogger("kairith.gateway")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    user: str = Field(min_length=1, max_length=200)          # utilizatorul final, declarat de aplicația autentificată
    messages: list[Message] = Field(min_length=1, max_length=100)


def create_app(cfg: dict, upstream: Callable[[list[dict]], tuple[str, int, int]], clients: dict[str, str],
               worker: Worker, clock: Callable[[], datetime] = datetime.now) -> FastAPI:
    """upstream(messages) -> (text, tokeni intrare, tokeni ieșire) e LLM-ul companiei; clients: cheie API -> aplicație."""
    env = cfg["privacy"]["key_env"]
    if not os.environ.get(env):                              # în producție, lipsa cheii oprește pornirea (fail-closed)
        raise RuntimeError(f"setează {env}: fără cheia ta, pseudonimele s-ar putea inversa cu cheia de dezvoltare")
    key = os.environ[env].encode()
    gw = cfg["gateway"]
    last_call: dict[str, datetime] = {}                      # shortcut: crește cu numărul de entități; Redis cu TTL la scară
    app = FastAPI(title="Kairith")
    app.state.unanalyzed = 0

    def app_for(authorization: str) -> str:
        token = authorization.removeprefix("Bearer ").strip()
        for secret, name in clients.items():
            if hmac.compare_digest(secret.encode(), token.encode()):
                return name
        raise HTTPException(401, "Cheie API necunoscută.")

    @app.post("/v1/chat")
    def chat(req: ChatRequest, authorization: str = Header(default="")):
        entity = pseudonym(f"{app_for(authorization)}:{req.user}", key)
        if req.messages[-1].role != "user":
            raise HTTPException(422, "Ultimul mesaj trebuie să fie al utilizatorului.")
        decision = worker.decisions.get(entity)
        action = decision.action if decision else "permite"
        now = clock()
        if action == "blocare":
            raise HTTPException(403, "Contul a fost suspendat. Te rugăm să contactezi suportul.")
        if action == "limitare" and entity in last_call \
                and (now - last_call[entity]).total_seconds() < gw["limitare_interval_s"]:
            raise HTTPException(429, "Prea multe cereri. Încearcă din nou puțin mai târziu.")
        last_call[entity] = now
        messages = [m.model_dump() for m in req.messages]
        try:
            text, tokens_in, tokens_out = upstream(messages)
        except Exception:                                    # orice pană a LLM-ului devine un 502 curat, fără detalii interne
            log.exception("LLM-ul nu a răspuns")
            raise HTTPException(502, "Asistentul nu este disponibil acum.") from None
        ev = Event(event_id=uuid.uuid4().hex, user_id=entity, ts=now, text=messages[-1]["content"],
                   response=text, tokens_in=tokens_in, tokens_out=tokens_out)
        if not worker.submit(ev):
            app.state.unanalyzed += 1
            log.warning("coada e plină: un eveniment nu a fost analizat")
        return JSONResponse({"content": text, "kairith": action}, headers={"X-Kairith-Actiune": action})

    @app.get("/health")
    def health():
        return {"ok": True, "coada": worker.q.qsize(), "neanalizate": app.state.unanalyzed}

    return app
