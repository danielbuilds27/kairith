"""Interfața pentru clasificarea conturilor: comparația, erorile și un cont scris de mână.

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

from clasificare.date import load_accounts
from clasificare.features import features

st.set_page_config(page_title="Clasificarea conturilor", layout="wide")
st.title("Clasificarea conturilor: client, ChatGPT gratuit sau scraper")
runs = sorted(Path("results").glob("clasificare-*"))
run = Path(os.environ.get("KAIRITH_CLASIF") or (runs[-1] if runs else "results/lipsa"))
if not (run / "metrics.json").exists():
    st.info(f"Nu există rezultate în {run}. Rulează `uv run --extra ml python -m clasificare.date`, "
            "apoi `uv run --extra ml python -m clasificare.train`.")
    st.stop()
m = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
preds = pd.read_csv(run / "predictions.csv")
bundle = joblib.load(run / "modele.joblib")     # pickle: se încarcă doar fișiere scrise de train.py, pe mașina ta
labels, methods = bundle["labels"], list(m["metode"])

st.caption(f"Rularea {m['moment']}: {m['n_conturi']} conturi, {m['n_test']} în test. "
           f"Cel mai bun pe validarea încrucișată: {m['cel_mai_bun']}.")

st.subheader("Comparația pe test")
st.dataframe(pd.DataFrame([{
    "metodă": k, "macro F1": s["macro_f1"], **{f"F1 {lab}": s["pe_clasa"][lab]["f1"] for lab in labels},
    "precizia semnalării": s["semnalare"]["precision"], "recall semnalare": s["semnalare"]["recall"],
    "clienți semnalați": f"{s['semnalare']['clienti_semnalati']}/{s['semnalare']['clienti']}",
    "fără lungime": m["fara_lungime"].get(k)} for k, s in m["metode"].items()]).round(3),
    hide_index=True, width="stretch")

method = st.selectbox("Metoda", methods, index=methods.index(m["cel_mai_bun"]))
left, right = st.columns(2)
with left:
    st.markdown("**Matricea de confuzie** (rânduri = adevărat, coloane = prezis)")
    st.dataframe(pd.DataFrame(m["metode"][method]["confuzie"], index=labels, columns=labels), width="stretch")
with right:
    st.markdown("**Erorile pe subtip**")
    st.dataframe(pd.DataFrame([{"subtip": s, "erori": v["erori"], "conturi": v["n"]}
                               for s, v in m["metode"][method]["pe_subtip"].items()]), hide_index=True,
                 width="stretch")

st.subheader(f"Conturile greșite de {method}")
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

st.subheader(f"Ce folosește {m['cel_mai_bun']}")
st.bar_chart(pd.Series(m["importanta"], name="scăderea macro F1 la permutare"), horizontal=True)

st.subheader("Încearcă un cont")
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
