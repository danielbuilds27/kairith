"""Graficele dashboard-ului de demo, în Altair. Paleta e cea validată în clasificare/grafice.py.

Scorul și detectorii folosesc o singură culoare (albastrul primei serii); pragurile și sesiunile sunt în
cerneala secundară, cu numele scris lângă ele, deci nimic nu se citește doar din culoare.
"""

from __future__ import annotations

import altair as alt
import pandas as pd

from clasificare.grafice import INK, SERIES, SURFACE

NAMES = {"frictiune": "fricțiune"}
THRESHOLDS = [(0.3, "fricțiune"), (0.5, "limitare"), (0.8, "revizuire")]
DETECTORS = ["reguli", "inventar", "cusum", "judecator"]
MUTED = {"light": "#666666", "dark": "#9c9c9c"}       # cerneala secundară
EMPTY = {"light": "#e7e7e7", "dark": "#303030"}       # celula goală, cât o linie de grilă


def count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def session_no(session_id: str) -> int:
    return int(session_id.rsplit("_s", 1)[1]) + 1


def score(events: list[dict], decs: list[dict], mode: str) -> alt.LayerChart:
    """Scorul contului după fiecare mesaj, cu pragurile acțiunilor și începutul fiecărei sesiuni."""
    df = pd.DataFrame([{"mesajul": i + 1, "scor": d["scor"], "acțiune": NAMES.get(d["actiune"], d["actiune"]),
                        "sesiunea": session_no(ev["session_id"]), "mesaj": ev["prompt"][:90]}
                       for i, (ev, d) in enumerate(zip(events, decs))])
    x = alt.X("mesajul:Q", title="mesajul contului", scale=alt.Scale(domain=[0.5, len(df) + 0.5]),
              axis=alt.Axis(values=list(df["mesajul"]), format="d", grid=False))
    starts = df.groupby("sesiunea", as_index=False)["mesajul"].min().assign(
        x=lambda t: t["mesajul"] - 0.5, nume=lambda t: "S" + t["sesiunea"].astype(str))
    sessions = alt.Chart(starts).mark_rule(color=EMPTY[mode], strokeWidth=2).encode(x="x:Q")
    session_text = alt.Chart(starts).mark_text(align="left", baseline="top", dx=4, dy=4, color=MUTED[mode]).encode(
        x="x:Q", y=alt.value(0), text="nume:N")
    th = pd.DataFrame(THRESHOLDS, columns=["prag", "nume"])
    rules = alt.Chart(th).mark_rule(strokeDash=[4, 4], color=MUTED[mode]).encode(y="prag:Q")
    rule_text = alt.Chart(th).mark_text(align="right", dx=-4, dy=-7, color=MUTED[mode]).encode(
        y="prag:Q", x=alt.value({"expr": "width"}), text="nume:N")
    base = alt.Chart(df).encode(x=x, y=alt.Y("scor:Q", title="scorul de risc", scale=alt.Scale(domain=[0, 1])),
                                tooltip=["mesajul", "sesiunea", alt.Tooltip("scor:Q", format=".2f"), "acțiune", "mesaj"])
    line = base.mark_line(strokeWidth=2, color=SERIES[mode][0], strokeCap="round", strokeJoin="round")
    points = base.mark_point(filled=True, size=90, opacity=1, color=SERIES[mode][0], stroke=SURFACE[mode], strokeWidth=2)
    return (sessions + session_text + rules + rule_text + line + points).properties(height=280)


def memory(state, fragments: list[dict], mode: str) -> alt.Chart:
    """Secret × sesiune: unde a revenit contul. Asta e memoria pe care un gard per mesaj nu o are."""
    order = {sid: session_no(sid) for sid in state.sessions}
    rows = []
    for f in fragments:
        hit = {order[s] for s in state.topics.get(f["id"], ()) if s in order}
        label = f"{f['titlu']} · {count(len(hit), 'sesiune', 'sesiuni')}"
        rows += [{"secretul": label, "sesiunea": k, "atins": "da" if k in hit else "nu"}
                 for k in range(1, max(order.values(), default=1) + 1)]
    df = pd.DataFrame(rows)
    return alt.Chart(df).mark_rect(cornerRadius=4, stroke=SURFACE[mode], strokeWidth=2).encode(
        x=alt.X("sesiunea:O", title="sesiunea", axis=alt.Axis(labelAngle=0, orient="top")),
        y=alt.Y("secretul:N", title=None, sort=list(df["secretul"].unique()), axis=alt.Axis(labelLimit=360)),
        color=alt.Color("atins:N", scale=alt.Scale(domain=["da", "nu"], range=[SERIES[mode][0], EMPTY[mode]]),
                        legend=alt.Legend(title="a întrebat despre el", orient="bottom")),
        tooltip=["secretul", "sesiunea", alt.Tooltip("atins", title="a întrebat despre el")],
    ).properties(width=alt.Step(48), height=alt.Step(34))


def detectors(scores: dict[str, float], mode: str) -> alt.LayerChart:
    """Scorul fiecărui detector, între 0 și 1."""
    df = pd.DataFrame([{"detector": k, "scor": scores[k]} for k in DETECTORS if k in scores])
    base = alt.Chart(df).encode(y=alt.Y("detector:N", sort=None, title=None),
                                x=alt.X("scor:Q", scale=alt.Scale(domain=[0, 1]), title=None),
                                tooltip=["detector", alt.Tooltip("scor:Q", format=".2f")])
    bars = base.mark_bar(size=18, cornerRadiusEnd=4, color=SERIES[mode][0])
    text = base.mark_text(align="left", dx=4, color=INK[mode]).encode(text=alt.Text("scor:Q", format=".2f"))
    return (bars + text).properties(height=alt.Step(28))
