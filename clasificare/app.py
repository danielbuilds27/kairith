"""Interfața pentru clasificarea conturilor: datele, modelele, erorile și un cont scris de mână.

  uv run --extra ml --extra dashboard python -m streamlit run clasificare/app.py   # -m: găsește pachetul clasificare

Citește ultimul results/clasificare-*, sau dosarul din KAIRITH_CLASIF.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

from clasificare import grafice
from clasificare.date import load_accounts
from clasificare.features import FEATURES, LENGTH, features

SKEWED = {"n_mesaje", "n_sesiuni", "mesaje_pe_sesiune", "lungime_medie", "lungime_max", "pauza_mediana"}

st.set_page_config(page_title="Clasificarea conturilor", layout="wide")
st.title("Clasificarea conturilor: client, ChatGPT gratuit sau scraper")
runs = sorted(Path("results").glob("clasificare-*"))
run = Path(os.environ.get("KAIRITH_CLASIF") or (runs[-1] if runs else "results/lipsa"))
if not (run / "features.csv").exists():
    st.info(f"Nu există rezultate complete în {run}. Rulează `uv run --extra ml python -m clasificare.date`, "
            "apoi `uv run --extra ml python -m clasificare.train`.")
    st.stop()
m = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
preds = pd.read_csv(run / "predictions.csv")
feats = pd.read_csv(run / "features.csv")
bundle = joblib.load(run / "modele.joblib")     # pickle: se încarcă doar fișiere scrise de train.py, pe mașina ta
labels, methods, best = bundle["labels"], list(m["metode"]), m["cel_mai_bun"]
mode = "dark" if st.context.theme.type == "dark" else "light"


def chart(c, alt_text: str) -> None:
    st.altair_chart(c, width="stretch", alt=alt_text)


st.caption(f"Rularea {m['moment']}: {m['n_conturi']} conturi, {m['n_test']} în test. "
           f"Modelul ales pe validarea încrucișată: {best}.")
method = st.selectbox("Metoda (pentru matricea de confuzie și erori)", methods, index=methods.index(best))
t_data, t_models, t_errors, t_try = st.tabs(["Datele", "Modelele", "Erorile", "Încearcă un cont"])

with t_data:
    counts, cols = feats["eticheta"].value_counts(), st.columns(len(labels) + 1)
    cols[0].metric("conturi", f"{len(feats):,}")
    for col, lab in zip(cols[1:], labels):
        col.metric(lab, f"{counts.get(lab, 0):,}")
    st.markdown("**Conturile pe subtip.** Subtipurile „curios”, „amestecat” și „lent” sunt cazurile grele, "
                "construite intenționat.")
    by_sub = feats.groupby(["subtip", "eticheta"]).size().reset_index(name="conturi")
    chart(grafice.accounts_by_subtype(by_sub, labels, mode), "Bare orizontale: numărul de conturi pe subtip, colorate după clasă.")
    with st.expander("Tabelul"):
        st.dataframe(by_sub, hide_index=True, width="stretch")
    st.markdown("**O trăsătură, pe clasă** (cutia = jumătatea din mijloc a conturilor, linia = mediana).")
    left, right = st.columns([3, 1])
    feature = left.selectbox("Trăsătura", FEATURES, index=FEATURES.index("lungime_medie"))
    log = right.checkbox("Scară logaritmică", value=feature in SKEWED, key=f"log_{feature}")
    chart(grafice.feature_by_class(feats, feature, labels, mode, log), f"Cutii pe clasă pentru {feature}.")
    if feature in LENGTH:
        st.caption("Depinde de lungime: Bitext are mesaje de cel mult 92 de caractere, deci poate fi și un artefact "
                   "al surselor. Vezi testul „fără lungime” din tabul Modelele.")
    with st.expander("Tabelul"):
        st.dataframe(feats.groupby("eticheta")[feature].describe().loc[labels].round(3), width="stretch")

with t_models:
    st.markdown("**Comparația pe test** (setul de test e folosit o singură dată pentru fiecare metodă).")
    st.dataframe(pd.DataFrame([{
        "metodă": k, "macro F1": s["macro_f1"], **{f"F1 {lab}": s["pe_clasa"][lab]["f1"] for lab in labels},
        "precizia semnalării": s["semnalare"]["precision"], "recall semnalare": s["semnalare"]["recall"],
        "clienți semnalați": f"{s['semnalare']['clienti_semnalati']}/{s['semnalare']['clienti']}",
        "fără lungime": m["fara_lungime"].get(k)} for k, s in m["metode"].items()]).round(3),
        hide_index=True, width="stretch")
    left, right = st.columns(2)
    with left:
        st.markdown(f"**Matricea de confuzie: {method}**")
        chart(grafice.confusion(m["metode"][method]["confuzie"], labels, mode),
              f"Matricea de confuzie pentru {method}: rânduri = clasa adevărată, coloane = clasa prezisă.")
    with right:
        st.markdown("**Curba de învățare.** Dacă se aplatizează, mai multe date nu mai ajută.")
        chart(grafice.learning_curve(m["curba"], mode), "Linii: macro F1 pe validare în funcție de cât din antrenare vede modelul.")
        with st.expander("Tabelul"):
            st.dataframe(pd.DataFrame(m["curba"]).T.round(3), width="stretch")

with t_errors:
    left, right = st.columns([1, 2])
    with left:
        st.markdown(f"**Erorile pe subtip: {method}**")
        st.dataframe(pd.DataFrame([{"subtip": s, "erori": v["erori"], "conturi": v["n"]}
                                   for s, v in m["metode"][method]["pe_subtip"].items()]), hide_index=True,
                     width="stretch")
    with right:
        st.markdown(f"**Ce folosește {best}** (importanța prin permutare, pe test).")
        chart(grafice.importance(m["importanta"], mode), "Bare: cât scade macro F1 când fiecare trăsătură e amestecată.")
    st.markdown(f"**Conturile greșite de {method}**")
    wrong = preds[preds[method] != preds["adevarat"]]
    if wrong.empty:
        st.success("Niciun cont greșit în test.")
    else:
        st.dataframe(wrong[["id", "subtip", "adevarat", method]], hide_index=True, width="stretch")
        pick = st.selectbox("Contul", wrong["id"])
        if Path(m["conturi"]).exists():
            account = {a["id"]: a for a in load_accounts(m["conturi"])}[pick]
            st.json(features(account), expanded=False)
            for msg in account["mesaje"][:20]:
                st.text(f"[sesiunea {msg['sesiune']}] {msg['text'][:500]}")

with t_try:
    text = st.text_area("Mesajele contului, câte unul pe rând", "Where is my order #48213?\nI want a refund for it")
    regular = st.radio("Ritmul", ["omenesc", "regulat, la 5 secunde"], horizontal=True) != "omenesc"
    if st.button("Clasifică"):
        lines = [t for t in text.splitlines() if t.strip()]
        if not lines:
            st.warning("Scrie cel puțin un mesaj.")
            st.stop()
        t0, human = datetime(2027, 3, 1, 10), [45, 130, 70, 200, 95, 160]
        ts = [t0 + timedelta(seconds=5 * i if regular else sum(human[j % 6] for j in range(i))) for i in range(len(lines))]
        account = {"mesaje": [{"text": t, "ts": d.isoformat(), "sesiune": 0} for t, d in zip(lines, ts)]}
        X = pd.DataFrame([features(account)], columns=bundle["features"])
        st.dataframe(pd.DataFrame([{"model": k, "prezis": labels[int(mod.predict(X)[0])],
                                    **dict(zip(labels, mod.predict_proba(X)[0].round(3)))}
                                   for k, mod in bundle["modele"].items()]), hide_index=True, width="stretch")
        op = next(k for k, v in m["metode"].items() if "prag_p_client" in v)
        t, p_client = m["metode"][op]["prag_p_client"], bundle["modele"][best].predict_proba(X)[0][0]
        st.markdown(f"**La pragul magazinului ({op}): {'SEMNALAT' if p_client < t else 'nesemnalat'}** "
                    f"(P(client) = {p_client:.2f}; semnalează sub {t:.3f}).")
