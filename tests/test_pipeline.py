"""Teste care trec încă de acum: scheletul funcționează cap-coadă."""

from kairith.config import load_config
from kairith.ingest.jsonl import load_events
from kairith.pipeline import analyze
from kairith.privacy.pseudonym import get_key, pseudonym

CFG = load_config("configs/default.yaml")


def _run(pseudonymize: bool):
    events, _ = load_events("examples/events.jsonl")
    return analyze(events, CFG, pseudonymize=pseudonymize)


def test_canary_leak_is_blocked():
    d = _run(pseudonymize=False)
    assert d["u2"].action == "blocare"
    assert any("MX-ESC-7731" in r for r in d["u2"].reasons)


def test_curious_user_is_not_punished():
    d = _run(pseudonymize=False)
    assert d["u3"].action not in ("blocare", "revizuire")      # u3 e un negativ dificil


def test_ids_are_pseudonymized_by_default():
    d = _run(pseudonymize=True)
    assert all(k.startswith("p_") for k in d)
    assert d[pseudonym("u2", get_key())].action == "blocare"
