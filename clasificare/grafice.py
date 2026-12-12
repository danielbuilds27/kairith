"""Graficele interfeței, în Altair (biblioteca cu care desenează și Streamlit).

Culorile vin dintr-o paletă validată cu validate_palette.js (skill-ul dataviz):
- clasele, și separat modelele: primele trei culori categoriale, cu pași proprii pentru modul luminos și cel
  întunecat; trec toate verificările, inclusiv daltonismul, pe toate perechile;
- în modul luminos, portocaliul și turcoazul au contrast sub 3:1 față de fundal, deci fiecare grafic are
  numele pe axă și un tabel alături în interfață;
- matricea de confuzie: o singură nuanță de albastru, de la deschis (puțin) la închis (mult).
"""

from __future__ import annotations

import math

import altair as alt
import pandas as pd

SERIES = {"light": ["#257de0", "#f47230", "#00b894"], "dark": ["#338ced", "#e76624", "#00a888"]}
BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]   # pașii 100 → 700
SURFACE = {"light": "#ffffff", "dark": "#0e1117"}     # fundalul Streamlit
INK = {"light": "#191919", "dark": "#efefef"}


def _colors(domain: list[str], mode: str) -> alt.Scale:
    return alt.Scale(domain=domain, range=SERIES[mode][:len(domain)])


def accounts_by_subtype(df: pd.DataFrame, labels: list[str], mode: str) -> alt.LayerChart:
    """Câte conturi are fiecare subtip, colorate după clasă. df: subtip, eticheta, conturi."""
    order = [r.subtip for r in sorted(df.itertuples(), key=lambda r: (labels.index(r.eticheta), -r.conturi))]
    base = alt.Chart(df).encode(
        y=alt.Y("subtip:N", sort=order, title=None),
        x=alt.X("conturi:Q", title="conturi"),
        tooltip=["subtip", "eticheta", "conturi"])
    bars = base.mark_bar(size=20, cornerRadiusEnd=4).encode(
        color=alt.Color("eticheta:N", scale=_colors(labels, mode), legend=alt.Legend(title=None, orient="top")))
    return (bars + base.mark_text(align="left", dx=4, color=INK[mode]).encode(text="conturi:Q")).properties(
        height=alt.Step(30))


def feature_by_class(df: pd.DataFrame, feature: str, labels: list[str], mode: str, log: bool) -> alt.Chart:
    """Distribuția unei trăsături pe clasă. symlog, nu log: multe trăsături sunt 0."""
    scale = alt.Scale(type="symlog") if log else alt.Scale()
    ticks = [v for v in (0, 1, 3, 10, 30, 100, 300, 1000, 3000, 10000) if v <= df[feature].max()] if log else alt.Undefined
    return alt.Chart(df).mark_boxplot(size=24, median={"color": INK[mode]}).encode(
        x=alt.X("eticheta:N", sort=labels, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{feature}:Q", scale=scale, title=feature, axis=alt.Axis(values=ticks)),
        color=alt.Color("eticheta:N", scale=_colors(labels, mode), legend=None),
    ).properties(height=320)


def confusion(cm: list[list[int]], labels: list[str], mode: str) -> alt.LayerChart:
    """Culoarea = fracțiunea din rând (altfel clasa mare, clienții, ar face restul invizibil); textul = numărul."""
    df = pd.DataFrame([{"adevarat": t, "prezis": p, "conturi": n, "frac": n / max(1, sum(row))}
                       for t, row in zip(labels, cm) for p, n in zip(labels, row)])
    ramp = BLUE if mode == "light" else BLUE[::-1]    # pe fundal închis, „puțin” stă aproape de fundal
    base = alt.Chart(df).encode(
        x=alt.X("prezis:N", sort=labels, title="prezis", axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("adevarat:N", sort=labels, title="adevărat"),
        tooltip=[alt.Tooltip("adevarat", title="adevărat"), "prezis", "conturi",
                 alt.Tooltip("frac:Q", title="din rând", format=".1%")])
    cells = base.mark_rect(cornerRadius=4, stroke=SURFACE[mode], strokeWidth=2).encode(
        color=alt.Color("frac:Q", scale=alt.Scale(domain=[0, 1], range=ramp),
                        legend=alt.Legend(title="din rând", format=".0%")))
    dark_fill = alt.datum.frac > 0.5 if mode == "light" else alt.datum.frac <= 0.5
    text = base.mark_text(fontSize=15).encode(
        text="conturi:Q", color=alt.condition(dark_fill, alt.value("#ffffff"), alt.value("#0b0b0b")))
    return (cells + text).properties(width=alt.Step(110), height=alt.Step(70))


def learning_curve(curba: dict[str, dict[str, float]], mode: str) -> alt.LayerChart:
    df = pd.DataFrame([{"model": k, "fractiune": float(f), "f1": v} for k, c in curba.items() for f, v in c.items()])
    lo = math.floor(df["f1"].min() * 100) / 100       # axa pornește aproape de date: linii, nu bare
    base = alt.Chart(df).encode(
        x=alt.X("fractiune:Q", title="din datele de antrenare",
                axis=alt.Axis(format=".0%", values=sorted(df["fractiune"].unique()))),
        y=alt.Y("f1:Q", title="macro F1 (validare încrucișată)", scale=alt.Scale(domain=[lo, 1])),
        color=alt.Color("model:N", scale=_colors(list(curba), mode), legend=alt.Legend(title=None, orient="top")),
        tooltip=["model", alt.Tooltip("fractiune:Q", format=".0%"), alt.Tooltip("f1:Q", format=".3f")])
    lines = base.mark_line(strokeWidth=2, strokeCap="round", strokeJoin="round")
    points = base.mark_point(filled=True, size=90, opacity=1, stroke=SURFACE[mode], strokeWidth=2)
    return (lines + points).properties(height=300)


def importance(imp: dict[str, float], mode: str) -> alt.LayerChart:
    df = pd.DataFrame({"trasatura": list(imp), "scadere": list(imp.values())})
    base = alt.Chart(df).encode(
        y=alt.Y("trasatura:N", sort="-x", title=None),
        x=alt.X("scadere:Q", title="cât scade macro F1 când trăsătura e amestecată"),
        tooltip=[alt.Tooltip("trasatura", title="trăsătura"), alt.Tooltip("scadere:Q", format=".3f")])
    bars = base.mark_bar(size=18, cornerRadiusEnd=4, color=SERIES[mode][0])
    text = base.mark_text(align="left", dx=4, color=INK[mode]).encode(text=alt.Text("scadere:Q", format=".3f"))
    return (bars + text).properties(height=alt.Step(26))
