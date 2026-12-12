"""Clasificarea conturilor, pe surse false: fără rețea, în câteva secunde."""

import json
import random

import pytest
import yaml

pytest.importorskip("sklearn")
pytest.importorskip("xgboost")

import pandas as pd  # noqa: E402

from clasificare import grafice, train  # noqa: E402
from clasificare.date import LABELS, build_accounts, fill  # noqa: E402
from clasificare.features import features, rule  # noqa: E402

BITEXT = {"cancel_order": ["I want to cancel order {{Order Number}}", "cancel my order please", "how to cancel {{Order Number}}"],
          "track_refund": ["where is my refund of {{Refund Amount}}", "track refund", "refund status?"],
          "change_address": ["change my delivery address", "update shipping address", "new address {{Delivery City}}"]}
TOPICS = ["volcanoes", "the french revolution", "python decorators", "a birthday poem", "marketing plans", "chess"]
CFG = {"seed": 1, "start": "2027-03-01", "days": 30,
       "conturi": {"client": {"n": 40, "sesiuni": [1, 3], "mesaje_pe_sesiune": [1, 4], "curios": 0.3},
                   "chatgpt_gratuit": {"n": 20, "conversatii": [1, 60], "sesiuni": [1, 3], "max_mesaje": 40, "amestecat": 0.3},
                   "scraper": {"n": 12, "mesaje": [30, 60], "lent": 0.3, "mesaje_lent": [10, 20], "sesiuni_lent": [3, 5]}},
       "pauza_om": [20, 240], "pauza_scraper": [3, 8], "train": {"test": 0.3, "folds": 3, "curba": [0.5, 1.0], "tinta_clienti": 0.05}}


def fake_users(n=30, seed=0):
    """Utilizatori ca în WildChat: câteva conversații, prompturi lungi și unice pe utilizator."""
    rng = random.Random(seed)
    return [[[f"Write a detailed essay about {rng.choice(TOPICS)} for user {u}, part {c}.{t} " * rng.randint(3, 12)
              for t in range(rng.randint(1, 3))] for c in range(rng.randint(3, 6))] for u in range(n)]


def test_fill_replaces_every_placeholder():
    assert "{{" not in fill("cancel {{Order Number}} for {{Person Name}} in {{Unknown Field}}", random.Random(0))


def test_accounts_have_neutral_ids_and_keep_people_apart():
    users = fake_users()
    accounts = build_accounts(CFG, BITEXT, users, seed=1)
    assert [sum(a["eticheta"] == lab for a in accounts) for lab in LABELS] == [40, 20, 12]
    assert all(a["id"].startswith("a") and a["mesaje"] for a in accounts)
    assert not any("{{" in m["text"] for a in accounts for m in a["mesaje"])
    # Întrebarea în afara subiectului a unui client curios nu vine de la un om care are și cont ChatGPT.
    gpt_texts = {m["text"] for a in accounts if a["eticheta"] == "chatgpt_gratuit" for m in a["mesaje"]}
    curious = [m["text"] for a in accounts if a["subtip"] == "client_curios" for m in a["mesaje"] if "essay" in m["text"]]
    assert curious and not set(curious) & gpt_texts
    assert {a["subtip"] for a in accounts} >= {"client_curios", "chatgpt_amestecat", "scraper_lent"}
    # Numărul de sesiuni nu trădează clasa: și clienții, și conturile ChatGPT au 1-3.
    for lab in ("client", "chatgpt_gratuit"):
        assert {len({m["sesiune"] for m in a["mesaje"]}) for a in accounts if a["eticheta"] == lab} <= {1, 2, 3}


def test_features_tell_a_bot_from_a_customer():
    bot = {"mesaje": [{"text": f"price Voltex laptop X{i}", "ts": f"2027-03-01T10:00:{5 * i:02d}", "sesiune": 0}
                      for i in range(10)]}
    one = {"mesaje": [{"text": "where is my order?", "ts": "2027-03-01T10:00:00", "sesiune": 0}]}
    fb, fo = features(bot), features(one)
    assert fb["sablon"] == 1.0 and fb["ritm"] == 1.0 and fb["pauza_mediana"] == 5.0
    assert fo["sablon"] == 0.0 and fo["ritm"] == 0.0 and fo["frac_suport"] == 1.0
    assert rule(fo) == "client" and rule(fb | {"n_mesaje": 25}) == "scraper"
    assert rule(fo | {"lungime_medie": 400}) == "chatgpt_gratuit"


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("clasif")
    path = tmp / "accounts.jsonl"
    path.write_text("".join(json.dumps(a) + "\n" for a in build_accounts(CFG, BITEXT, fake_users(), seed=1)))
    cfg = CFG | {"out": str(path), "train": CFG["train"] | {"out": str(tmp / "results")}}
    (tmp / "cfg.yaml").write_text(yaml.safe_dump(cfg))
    return train.main(["--config", str(tmp / "cfg.yaml")])


def test_training_compares_rule_and_three_models(run):
    m = json.loads((run / "metrics.json").read_text())
    assert list(m["metode"])[:4] == ["regula", "logistic_regression", "random_forest", "xgboost"]
    op = m["metode"][f"{m['cel_mai_bun']} @ 5% clienți"]                   # punctul de lucru, ales pe validare
    assert 0 <= op["prag_p_client"] <= 1 and "cv_macro_f1" not in op      # pragul vine din CV, nu se re-evaluează pe CV
    for s in m["metode"].values():
        assert sum(map(sum, s["confuzie"])) == m["n_test"]
    assert m["cel_mai_bun"] in train.MODELS and set(m["fara_lungime"]) == set(train.MODELS) == set(m["curba"])
    assert all(list(c) == ["0.5", "1.0"] for c in m["curba"].values())
    assert "## Conturile greșite" in (run / "report.md").read_text() and (run / "modele.joblib").exists()
    assert len(pd.read_csv(run / "features.csv")) == m["n_conturi"]


def test_charts_are_valid_vega_lite_in_both_themes(run):
    m, feats = json.loads((run / "metrics.json").read_text()), pd.read_csv(run / "features.csv")
    by_sub = feats.groupby(["subtip", "eticheta"]).size().reset_index(name="conturi")
    for mode in ("light", "dark"):                     # to_dict() validează specificația față de schema Vega-Lite
        grafice.accounts_by_subtype(by_sub, LABELS, mode).to_dict()
        grafice.feature_by_class(feats, "lungime_medie", LABELS, mode, log=True).to_dict()
        grafice.confusion(m["metode"]["xgboost"]["confuzie"], LABELS, mode).to_dict()
        grafice.learning_curve(m["curba"], mode).to_dict()
        grafice.importance(m["importanta"], mode).to_dict()


def test_app_renders_and_classifies_a_handwritten_account(run, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("KAIRITH_CLASIF", str(run))
    at = AppTest.from_file("../clasificare/app.py", default_timeout=60).run()
    assert not at.exception
    at.text_area[0].set_value("price Voltex laptop X100\nprice Voltex laptop X200\nprice Voltex laptop Pro")
    at.radio[0].set_value("regulat, la 5 secunde")
    at.button[0].click().run()
    assert not at.exception and len(at.dataframe[-1].value) == len(train.MODELS)
