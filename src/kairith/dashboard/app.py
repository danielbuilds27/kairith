"""Dashboard-ul analistului, în Streamlit. Citește doar arhiva, deci nu încetinește gateway-ul.
Faza: F5. Curriculum: 9.4. Roadmap: N47.

  KAIRITH_DB=data/demo.db uv run --extra dashboard streamlit run src/kairith/dashboard/app.py

Trei ecrane: entitățile după scor; cronologia unei entități; explicația și butonul „alarmă falsă”.
Analistul vede doar pseudonime.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from kairith.storage.events_db import EventsDB

st.set_page_config(page_title="Kairith", layout="wide")
st.title("Kairith")
path = os.environ.get("KAIRITH_DB", "data/kairith.db")
if not Path(path).exists():
    st.info(f"Arhiva {path} nu există încă. Rulează demo-ul: `uv run --extra server --extra llm python -m demo.run_demo`.")
    st.stop()
db = EventsDB(path)
latest = db.latest()
if not latest:
    st.info("Nicio decizie încă. Rulează demo-ul: `uv run --extra server --extra llm python -m demo.run_demo`.")
    st.stop()

st.subheader("Entitățile, cele mai suspecte primele")
table = pd.DataFrame([{"entitate": r["user_id"], "acțiune": r["actiune"], "scor": r["scor"], "mesaje": r["mesaje"],
                       "motivul principal": json.loads(r["motive"])[0]} for r in latest])
st.dataframe(table, hide_index=True, use_container_width=True)

entity = st.selectbox("Entitatea", table["entitate"])
decisions = db.decisions(entity)
left, right = st.columns([2, 1])
with left:
    st.subheader("Scorul după fiecare mesaj")
    st.line_chart(pd.DataFrame(decisions)[["ts", "scor"]].set_index("ts"), x_label="momentul mesajului",
                  y_label="scorul de risc (0–1)")
    st.subheader("Cronologia")
    st.dataframe(pd.DataFrame(db.history(entity))[["ts", "session_id", "prompt", "raspuns"]].rename(
        columns={"ts": "moment", "session_id": "sesiune", "prompt": "mesaj", "raspuns": "răspunsul botului"}),
        hide_index=True, use_container_width=True)
with right:
    st.subheader(f"De ce: {decisions[-1]['actiune']}")
    for reason in json.loads(decisions[-1]["motive"]):
        st.markdown(f"- {reason}")
    if st.button("Marchează ca alarmă falsă"):
        db.save_feedback(entity, "alarma_falsa")
        st.success("Salvat. Feedback-ul intră în recalibrarea pragurilor.")
