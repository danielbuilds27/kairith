from datetime import datetime

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from kairith.schema import Decision, Event  # noqa: E402

APP = "../src/kairith/dashboard/app.py"            # relativ la acest fișier, cum cere AppTest
from kairith.storage.events_db import EventsDB  # noqa: E402


def test_dashboard_renders_and_saves_false_alarm(tmp_path, monkeypatch):
    path = tmp_path / "d.db"
    db = EventsDB(str(path))
    ts = datetime(2027, 3, 2, 9, 0)
    db.save_event(Event(event_id="e1", user_id="p_abc", ts=ts, text="cât aprobați?", response="până la 75 de lei", session_id="p_abc_s0"))
    db.save_decision(Decision("p_abc", 0.6, "limitare", ["a obținut 3/5 fapte din «Pragurile de compensare»"], {"inventar": 0.6}), ts)
    monkeypatch.setenv("KAIRITH_DB", str(path))
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception and "3/5 fapte" in at.markdown[0].value
    at.button[0].click().run()
    assert db._read("SELECT eticheta FROM feedback") == [{"eticheta": "alarma_falsa"}]


def test_dashboard_without_archive_explains_what_to_do(tmp_path, monkeypatch):
    monkeypatch.setenv("KAIRITH_DB", str(tmp_path / "lipsa.db"))
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception and "nu există" in at.info[0].value and not (tmp_path / "lipsa.db").exists()
