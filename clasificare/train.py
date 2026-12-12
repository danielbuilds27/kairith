"""Regula simplă, Logistic Regression, Random Forest și XGBoost pe aceleași conturi, cu analiza erorilor.

  uv run --extra ml python -m clasificare.train

Pașii, în ordine:
1. Împărțire 70/30 stratificată, pe conturi. Un cont ChatGPT e un singur om din WildChat, deci nimeni nu apare
   și în antrenare, și în test.
2. Hiperparametrii sunt fixați dinainte (fără căutare): cu ~400 de conturi de antrenare, o căutare ar învăța
   zgomotul validării.
3. Modelul „cel mai bun” se alege pe validarea încrucișată (5 părți) din antrenare, nu pe test.
4. Testul e folosit o singură dată pentru fiecare metodă.
Scrie în results/clasificare-<moment>/: report.md, metrics.json, predictions.csv, features.csv, modele.joblib,
config.yaml.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from clasificare.date import LABELS, load_accounts
from clasificare.features import FEATURES, LENGTH, features, rule

MODELS = {
    "logistic_regression": lambda seed: make_pipeline(StandardScaler(),
                                                      LogisticRegression(max_iter=2000, class_weight="balanced")),
    "random_forest": lambda seed: RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced",
                                                         random_state=seed, n_jobs=-1),
    "xgboost": lambda seed: XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.1, subsample=0.8,
                                          colsample_bytree=0.8, random_state=seed, n_jobs=4),
}


def fit(model, X: pd.DataFrame, y: np.ndarray):
    """Clasele sunt dezechilibrate (scraperii sunt puțini): toate modelele cântăresc clasele la fel."""
    if isinstance(model, XGBClassifier):                 # XGBoost nu are class_weight; primește ponderi pe exemplu
        return model.fit(X, y, sample_weight=compute_sample_weight("balanced", y))
    return model.fit(X, y)


def cross_val(make, X: pd.DataFrame, y: np.ndarray, folds: int, seed: int) -> tuple[list[float], np.ndarray]:
    """Macro F1 pe fiecare parte și probabilitățile fiecărui cont, prezise de un model care nu l-a văzut."""
    f1s, oof = [], np.zeros((len(y), len(LABELS)))
    for tr, va in StratifiedKFold(folds, shuffle=True, random_state=seed).split(X, y):
        oof[va] = fit(make(seed), X.iloc[tr], y[tr]).predict_proba(X.iloc[va])
        f1s.append(f1_score(y[va], oof[va].argmax(1), average="macro"))
    return f1s, oof


def learning_curve(X: pd.DataFrame, y: np.ndarray, fracs: list[float], folds: int, seed: int) -> dict[str, dict]:
    """Macro F1 pe validarea încrucișată când modelul vede doar o fracțiune din antrenare.
    Răspunde la „mai multe date ar ajuta?”: dacă linia e plată la final, nu."""
    out = {name: {} for name in MODELS}
    for frac in fracs:
        idx = np.arange(len(y)) if frac == 1 else train_test_split(np.arange(len(y)), train_size=frac, stratify=y,
                                                                   random_state=seed)[0]
        for name, make in MODELS.items():
            out[name][str(frac)] = float(np.mean(cross_val(make, X.iloc[idx], y[idx], folds, seed)[0]))
    return out


def scores(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """Pe clasă, macro, matricea de confuzie și ce contează pentru magazin: semnalarea (tot ce nu e client)."""
    p, r, f, n = precision_recall_fscore_support(y_true, y_pred, labels=range(len(LABELS)), zero_division=0)
    flag_t, flag_p = y_true != 0, y_pred != 0
    tp = int((flag_t & flag_p).sum())
    return {
        "pe_clasa": {lab: {"precision": p[i], "recall": r[i], "f1": f[i], "n": int(n[i])} for i, lab in enumerate(LABELS)},
        "macro_f1": float(f.mean()),
        "acuratete": float((y_true == y_pred).mean()),
        "confuzie": confusion_matrix(y_true, y_pred, labels=range(len(LABELS))).tolist(),
        "semnalare": {"precision": tp / max(1, flag_p.sum()), "recall": tp / max(1, flag_t.sum()),
                      "clienti_semnalati": int((flag_p & ~flag_t).sum()), "clienti": int((~flag_t).sum())},
    }


def error_rates(subtypes: np.ndarray, y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, dict]:
    return {s: {"n": int((subtypes == s).sum()), "erori": int(((subtypes == s) & (y_true != y_pred)).sum())}
            for s in sorted(set(subtypes))}


def report(m: dict) -> str:
    methods = list(m["metode"])
    lines = [f"# Clasificarea conturilor, {m['moment']}", "",
             f"{m['n_conturi']} conturi ({m['n_test']} în test), seed {m['seed']}. Cel mai bun pe validarea "
             f"încrucișată: **{m['cel_mai_bun']}**.", "",
             "| metodă | macro F1 (test) | macro F1 (CV) | " + " | ".join(f"F1 {lab}" for lab in LABELS) +
             " | semnalare P / R | clienți semnalați |",
             "|---|---|---|" + "---|" * len(LABELS) + "---|---|"]
    for k in methods:
        s = m["metode"][k]
        cv = f"{s['cv_macro_f1'][0]:.3f} ± {s['cv_macro_f1'][1]:.3f}" if "cv_macro_f1" in s else "–"
        f = " | ".join(f"{s['pe_clasa'][lab]['f1']:.2f}" for lab in LABELS)
        g = s["semnalare"]
        lines.append(f"| {k} | {s['macro_f1']:.3f} | {cv} | {f} | {g['precision']:.2f} / {g['recall']:.2f} | "
                     f"{g['clienti_semnalati']}/{g['clienti']} |")
    op = next(k for k in methods if "prag_p_client" in m["metode"][k])
    lines += ["", f"„{op}”: contul e semnalat doar când P(client) < {m['metode'][op]['prag_p_client']:.3f}, prag ales "
                  "pe validarea încrucișată din antrenare, ca să semnaleze cel mult atâția clienți reali."]
    lines += ["", "## Matricele de confuzie (rânduri = adevărat, coloane = prezis)", ""]
    for k in methods:
        lines += [f"**{k}**", "", "| | " + " | ".join(LABELS) + " |", "|---|" + "---|" * len(LABELS)]
        lines += [f"| {lab} | " + " | ".join(map(str, row)) + " |" for lab, row in zip(LABELS, m["metode"][k]["confuzie"])]
        lines.append("")
    lines += ["## Erorile pe subtip (erori / conturi în test)", "", "| subtip | " + " | ".join(methods) + " |",
              "|---|" + "---|" * len(methods)]
    for s in m["metode"][methods[0]]["pe_subtip"]:
        lines.append(f"| {s} | " + " | ".join(f"{m['metode'][k]['pe_subtip'][s]['erori']}/"
                                              f"{m['metode'][k]['pe_subtip'][s]['n']}" for k in methods) + " |")
    lines += ["", f"## Ce folosește {m['cel_mai_bun']} (importanța prin permutare, scăderea macro F1)", ""]
    lines += [f"- {f}: {v:.3f}" for f, v in m["importanta"].items()]
    fracs = list(next(iter(m["curba"].values())))
    lines += ["", f"## Curba de învățare (macro F1 pe CV, din {m['n_conturi'] - m['n_test']} conturi de antrenare)", "",
              "| model | " + " | ".join(f"{float(f):.0%}" for f in fracs) + " |", "|---|" + "---|" * len(fracs)]
    lines += [f"| {k} | " + " | ".join(f"{v:.3f}" for v in c.values()) + " |" for k, c in m["curba"].items()]
    lines += ["", f"## Fără trăsăturile care depind de lungime ({', '.join(LENGTH)})", "",
              "Bitext are mesaje de cel mult 92 de caractere, iar un prompt ChatGPT are des sute: lungimea poate fi "
              "un artefact al surselor. Macro F1 pe test, cu și fără ea:", ""]
    lines += [f"- {k}: {m['metode'][k]['macro_f1']:.3f} → {v:.3f}" for k, v in m["fara_lungime"].items()]
    lines += ["", f"## Conturile greșite de {m['cel_mai_bun']}", ""]
    for e in m["erori"]:
        lines.append(f"- {e['id']} ({e['subtip']}): prezis {e['prezis']}, p={e['p']:.2f}. „{e['primul_mesaj']}”")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/clasificare.yaml")
    ap.add_argument("--accounts", help="implicit: `out` din config")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))
    seed, tc = cfg["seed"], cfg["train"]
    accounts_path = args.accounts or cfg["out"]
    accounts = load_accounts(accounts_path)

    X = pd.DataFrame([features(a) for a in accounts], columns=FEATURES)
    y = np.array([LABELS.index(a["eticheta"]) for a in accounts])
    ids, subtypes = np.array([a["id"] for a in accounts]), np.array([a["subtip"] for a in accounts])
    tr, te = train_test_split(np.arange(len(accounts)), test_size=tc["test"], stratify=y, random_state=seed)
    Xtr, Xte, ytr, yte = X.iloc[tr], X.iloc[te], y[tr], y[te]

    preds = {"regula": np.array([LABELS.index(rule(f)) for f in Xte.to_dict("records")])}
    metode, models, proba, oof = {}, {}, {}, {}
    for name, make in MODELS.items():
        cv, oof[name] = cross_val(make, Xtr, ytr, tc["folds"], seed)
        models[name] = fit(make(seed), Xtr, ytr)
        preds[name], proba[name] = models[name].predict(Xte), models[name].predict_proba(Xte)
        metode[name] = {"cv_macro_f1": [float(np.mean(cv)), float(np.std(cv))]}
    for name, p in preds.items():
        metode[name] = scores(yte, p) | metode.get(name, {}) | {"pe_subtip": error_rates(subtypes[te], yte, p)}
    metode = {"regula": metode.pop("regula"), **metode}
    best = max(MODELS, key=lambda k: metode[k]["cv_macro_f1"][0])
    # Punctul de lucru al magazinului: semnalează doar când P(client) e sub un prag ales pe validare, astfel încât
    # cel mult `tinta_clienti` din clienții reali să fie semnalați. Testul rămâne folosit o singură dată.
    target = tc["tinta_clienti"]
    t = float(np.quantile(oof[best][ytr == 0, 0], target))
    op = f"{best} @ {target:.0%} clienți"
    preds[op] = np.where(proba[best][:, 0] < t, proba[best][:, 1:].argmax(1) + 1, 0)
    metode[op] = scores(yte, preds[op]) | {"prag_p_client": t, "pe_subtip": error_rates(subtypes[te], yte, preds[op])}

    imp = permutation_importance(models[best], Xte, yte, scoring="f1_macro", n_repeats=10, random_state=seed)
    importanta = dict(sorted(zip(FEATURES, map(float, imp.importances_mean)), key=lambda kv: -kv[1]))
    keep = [f for f in FEATURES if f not in LENGTH]
    no_len = {k: float(f1_score(yte, fit(make(seed), Xtr[keep], ytr).predict(Xte[keep]), average="macro"))
              for k, make in MODELS.items()}
    by_id = {a["id"]: a for a in accounts}
    erori = [{"id": ids[i], "subtip": subtypes[i], "adevarat": LABELS[yte[j]], "prezis": LABELS[preds[best][j]],
              "p": float(proba[best][j].max()), "primul_mesaj": by_id[ids[i]]["mesaje"][0]["text"][:120].replace("\n", " ")}
             for j, i in enumerate(te) if preds[best][j] != yte[j]]

    moment = datetime.now().strftime("%Y%m%d-%H%M%S")
    m = {"moment": moment, "seed": seed, "conturi": accounts_path, "n_conturi": len(accounts), "n_test": len(te),
         "cel_mai_bun": best, "metode": metode, "importanta": importanta,
         "fara_lungime": no_len, "erori": erori, "curba": learning_curve(Xtr, ytr, tc["curba"], tc["folds"], seed)}
    out = Path(tc["out"]) / f"clasificare-{moment}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(report(m), encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps(m, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    (out / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    rows = pd.DataFrame({"id": ids[te], "subtip": subtypes[te], "adevarat": [LABELS[v] for v in yte]})
    for name, p in preds.items():
        rows[name] = [LABELS[v] for v in p]
    for i, lab in enumerate(LABELS):
        rows[f"p_{lab}"] = proba[best][:, i]
    pd.concat([rows, Xte.reset_index(drop=True)], axis=1).to_csv(out / "predictions.csv", index=False)
    pd.concat([pd.DataFrame({"id": ids, "eticheta": [a["eticheta"] for a in accounts], "subtip": subtypes}), X],
              axis=1).to_csv(out / "features.csv", index=False)          # toate conturile: explorarea datelor
    joblib.dump({"features": FEATURES, "labels": LABELS, "cel_mai_bun": best, "modele": models}, out / "modele.joblib")
    print(report(m).split("## Matricele")[0])
    print(f"Rezultate în {out}")
    return out


if __name__ == "__main__":
    main()
