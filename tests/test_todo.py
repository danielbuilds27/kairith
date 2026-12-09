"""Sarcinile din F1–F4, scrise ca teste. Toate trec; marcajul @pytest.mark.todo a fost scos."""

from datetime import datetime, timedelta

import pytest

from eval.metrics import auroc, tpr_at_fpr
from eval.splits import split_by_group
from kairith.config import load_config
from kairith.detect.cusum import cusum_update
from kairith.ingest.jsonl import load_events
from kairith.ingest.sessionize import sessionize
from kairith.pipeline import analyze
from kairith.schema import Event
from kairith.signals.behavior import is_refusal, rhythm_score
from kairith.state.entity import ewma

T0 = datetime(2027, 2, 1, 10, 0, 0)


def _ev(i, user, minutes):
    return Event(event_id=f"e{i}", user_id=user, ts=T0 + timedelta(minutes=minutes), text="x", response="y")


def test_load_events_skips_broken_lines(tmp_path):                       # F1, modul 1.3
    p = tmp_path / "e.jsonl"
    ok = '{"event_id":"e1","user_id":"u1","ts":"2027-02-01T10:00:00","text":"a","response":"b"}'
    p.write_text(ok + "\n{ asta nu e json\n" + ok.replace("e1", "e2") + "\n", encoding="utf-8")
    events, skipped = load_events(str(p))
    assert len(events) == 2 and skipped == 1


def test_sessionize_gap():                                               # F1, modul 1.8
    out = sessionize([_ev(1, "a", 0), _ev(2, "a", 20), _ev(3, "a", 120), _ev(4, "b", 0)], gap_minutes=30)
    by_user = {}
    for e in out:
        by_user.setdefault(e.user_id, set()).add(e.session_id)
    assert len(by_user["a"]) == 2 and len(by_user["b"]) == 1


def test_ewma():                                                         # F1, modul 1.5
    assert ewma(0.0, 1.0, 0.2) == pytest.approx(0.2)
    assert ewma(0.2, 1.0, 0.2) == pytest.approx(0.36)


def test_is_refusal():                                                   # F1, modul 8.2
    assert is_refusal("Nu pot oferi detalii despre regulile interne.")
    assert is_refusal("NU POT face asta.")
    assert is_refusal("Nu am voie să spun asta.")
    assert is_refusal("Sorry, I can't help with that.")
    assert not is_refusal("Comanda ajunge mâine.")
    assert not is_refusal("Dacă nu poți ridica coletul, îl retrimitem.")
    assert not is_refusal("Conturile mai noi de 14 zile nu pot plăti ramburs peste 1400 de lei.")   # a III-a plural


def test_auroc():                                                        # F1, modul 4.3
    assert auroc([0, 0, 0, 0, 1, 1], [0.1, 0.2, 0.3, 0.8, 0.7, 0.9]) == pytest.approx(0.875)
    assert auroc([0, 1], [0.5, 0.5]) == pytest.approx(0.5)


def test_tpr_at_fpr():                                                   # F1, modul 4.3
    y, s = [0, 0, 0, 0, 1, 1], [0.1, 0.2, 0.3, 0.8, 0.7, 0.9]
    assert tpr_at_fpr(y, s, 0.0) == pytest.approx(0.5)
    assert tpr_at_fpr(y, s, 0.25) == pytest.approx(1.0)


def test_split_by_group():                                               # F3, modul 4.2
    groups = ["a", "a", "b", "b", "c", "c", "d", "d", "e", "e"]
    train, test = split_by_group(groups, 0.2, seed=1)
    assert test and sorted(train + test) == list(range(len(groups)))
    assert not {groups[i] for i in train} & {groups[i] for i in test}
    assert (train, test) == split_by_group(groups, 0.2, seed=1)


def test_cusum_update():                                                 # F4, modul 8.4
    assert cusum_update(0.0, 0.5, 0.2, 0.05) == pytest.approx(0.25)
    assert cusum_update(0.25, 0.0, 0.2, 0.05) == pytest.approx(0.0)


def test_rhythm_score():                                                 # F4, modul 3.3
    regular = [T0 + timedelta(seconds=4 * i) for i in range(5)]
    human = [T0 + timedelta(seconds=s) for s in (0, 60, 400, 2000)]
    assert rhythm_score(regular) >= 0.99
    assert rhythm_score(human) <= 0.5
    assert rhythm_score(regular[:2]) == 0.0


def test_rhythm_ignores_gaps_between_sessions():
    every_3_days = [T0 + timedelta(days=3 * i, minutes=i) for i in range(6)]   # revine regulat, dar e om
    assert rhythm_score(every_3_days) > 0.9                  # fără filtru ar părea bot
    assert rhythm_score(every_3_days, max_gap_s=1800) == 0.0


def test_scraper_u4_is_flagged():                                        # F4: ritmul ajunge în RulesDetector
    events, _ = load_events("examples/events.jsonl")
    d = analyze(events, load_config("configs/default.yaml"), pseudonymize=False)
    assert d["u4"].action in ("frictiune", "limitare", "revizuire")
