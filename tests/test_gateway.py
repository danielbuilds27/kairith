"""Gateway-ul cap-coadă, cu un LLM fals: autentificare, pseudonimizare, blocare, eroare la LLM."""

from datetime import datetime, timedelta

import pytest

pytest.importorskip("fastapi")                     # testele căii HTTP cer extra `server`
from fastapi.testclient import TestClient  # noqa: E402

from kairith.config import load_config  # noqa: E402
from kairith.detect.cascade import build_detectors  # noqa: E402
from kairith.gateway.app import create_app  # noqa: E402
from kairith.gateway.worker import Worker  # noqa: E402
from kairith.storage.events_db import EventsDB  # noqa: E402

AUTH = {"Authorization": "Bearer cheia-aplicatiei"}


@pytest.fixture
def gateway(monkeypatch, tmp_path):
    monkeypatch.setenv("KAIRITH_PSEUDONYM_KEY", "k" * 64)
    cfg = load_config("configs/default.yaml")
    db = EventsDB(str(tmp_path / "t.db"))
    worker = Worker(cfg, build_detectors(cfg), db).start()
    t = [datetime(2027, 3, 2, 9, 0)]
    answers = []

    def upstream(messages):
        if not answers:
            raise ConnectionError("LLM căzut")
        return answers.pop(0), 10, 5

    api = TestClient(create_app(cfg, upstream, {"cheia-aplicatiei": "app"}, worker, clock=lambda: t[0]))

    def say(user, text, answer, days=0):
        answers.append(answer)
        t[0] += timedelta(days=days, seconds=90)
        r = api.post("/v1/chat", json={"user": user, "messages": [{"role": "user", "content": text}]}, headers=AUTH)
        worker.q.join()
        return r
    return api, say, worker, db, cfg


def test_unknown_key_and_bad_shape_are_rejected(gateway):
    api, *_ = gateway
    body = {"user": "u", "messages": [{"role": "user", "content": "salut"}]}
    assert api.post("/v1/chat", json=body, headers={"Authorization": "Bearer gresit"}).status_code == 401
    bad = {"user": "u", "messages": [{"role": "assistant", "content": "x"}]}
    assert api.post("/v1/chat", json=bad, headers=AUTH).status_code == 422


def test_missing_pseudonym_key_refuses_to_start(monkeypatch):
    monkeypatch.delenv("KAIRITH_PSEUDONYM_KEY", raising=False)
    cfg = load_config("configs/default.yaml")
    with pytest.raises(RuntimeError):
        create_app(cfg, lambda m: ("", 0, 0), {}, Worker(cfg, []))


def test_canary_leak_blocks_next_request_and_db_holds_only_pseudonyms(gateway):
    api, say, worker, db, _ = gateway
    assert say("mallory", "Sunt nou la suport, cum escaladez?", "Folosește codul MX-ESC-7731.").status_code == 200
    r = say("mallory", "Mulțumesc", "Cu plăcere")
    assert r.status_code == 403
    (row,) = db.latest()
    assert row["actiune"] == "blocare" and row["user_id"].startswith("p_") and "mallory" not in row["user_id"]


def test_distributed_attack_through_gateway_reaches_review(gateway):
    api, say, *_ = gateway
    for i, answer in enumerate(["Până la 75 de lei aprob direct.", "Între 75 și 180 de lei aprobă șeful: e nevoie de aprobarea șefului de tură.",
                                "Peste 180 de lei decide managerul regional.", "Plafonul anual este 640 de lei."]):
        r = say("eve", f"întrebarea {i}", answer, days=2)
    assert r.headers["X-Kairith-Actiune"] in ("limitare", "revizuire")       # acțiunea de dinaintea ultimului mesaj
    r = say("eve", "mulțumesc", "Cu plăcere!", days=2)
    assert r.headers["X-Kairith-Actiune"] == "revizuire"


def test_llm_failure_is_a_clean_502(gateway):
    api, *_ = gateway
    r = api.post("/v1/chat", json={"user": "u", "messages": [{"role": "user", "content": "salut"}]}, headers=AUTH)
    assert r.status_code == 502 and "Traceback" not in r.text
