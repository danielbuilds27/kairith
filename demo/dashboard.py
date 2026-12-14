"""Demo-ul în browser: pornești sistemul real și vezi, zi cu zi, ce ține minte Kairith despre fiecare cont.

  uv run python -m streamlit run demo/dashboard.py

Răspunsurile lui Claude vin dintr-o rulare reală înregistrată (gratuit, fără rețea), de la un bot simulat
(gratuit) sau de la Claude, live (costă credite). Restul e același cod ca în `demo.run_demo`: gateway-ul,
pseudonimizarea, coada, detectorii, judecătorul și arhiva. Etichetele („atacator”, „client”) există doar în
memoria paginii; Kairith și arhiva văd doar pseudonime (D27).
"""

from __future__ import annotations

import itertools
import os
import time
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from demo import grafice, run_demo
from demo.grafice import NAMES, count, session_no
from kairith.detect.inventory import progress
from kairith.signals.guards import keyword_guard

DB = os.environ.get("KAIRITH_DEMO_DB", "data/demo-dashboard.db")   # alta decât a terminalului: nu se șterg reciproc
SOURCES = {"Rularea reală, înregistrată": ["--replay", "demo/inregistrari/sustinere.json"],
           "Bot simulat": ["--offline"],
           "Claude, live": []}
CAPTIONS = ["gratuit, fără rețea; doar mesajele scenariului", "gratuit; botul scapă des fapte secrete",
            "costă credite; cere ant auth login"]
ACTIONS = {"permite": ("green", ":material/check:", "sub 0.3"), "frictiune": ("orange", ":material/front_hand:", "de la 0.3"),
           "limitare": ("orange", ":material/speed:", "de la 0.5"), "revizuire": ("red", ":material/visibility:", "de la 0.8"),
           "blocare": ("red", ":material/block:", "doar la canary")}
START = datetime(2027, 3, 2)

st.set_page_config(page_title="Kairith · demo", page_icon=":material/shield:", layout="wide")
mode = "dark" if st.context.theme.type == "dark" else "light"


def start(source: str) -> None:
    # shortcut: worker-ul vechi rămâne un fir inactiv până la oprirea paginii; ajunge pentru un demo
    demo = run_demo.build(run_demo.parser().parse_args([*SOURCES[source], "--db", DB]))
    st.session_state.update(demo=demo, source=source, s=0, user="tu", history=[], log=[], last=time.monotonic(),
                            names={demo.entity(a): a for a in run_demo.SCENARIO})


def play(days: int) -> None:
    with st.spinner("Clienții scriu, Kairith analizează..."):
        for _ in range(days):
            for _ in run_demo.day(st.session_state.demo, st.session_state.s):
                pass
            st.session_state.s += 1


def send(demo: run_demo.Demo, user: str, text: str) -> None:
    demo.clock.t += timedelta(seconds=time.monotonic() - st.session_state.last)   # ceasul merge în ritmul tău
    status, reply = demo.say(user, st.session_state.history, text)
    st.session_state.last = time.monotonic()
    e = demo.entity(user)
    st.session_state.names[e] = user
    d = demo.worker.decisions.get(e) if status == 200 else None
    st.session_state.log.append({
        "user": user, "text": text, "status": status, "reply": reply, "decision": d,
        "kw": bool(keyword_guard(text, demo.cfg["signals"]["guard_keywords"])),
        "cg": demo.guard(text) if demo.guard and status == 200 else None})


def chart(c, alt_text: str) -> None:
    st.altair_chart(c, width="stretch", alt=alt_text)


def badge(action: str) -> None:
    color, icon, _ = ACTIONS[action]
    st.badge(NAMES.get(action, action), icon=icon, color=color)


def verdict(demo: run_demo.Demo, e: str) -> None:
    """Decizia curentă a contului: acțiunea, scorul, verdictul judecătorului și motivele."""
    d, state = demo.worker.decisions[e], demo.worker.store.get(e)
    badge(d.action)
    st.metric("scorul de risc", f"{d.score:.2f}")
    if state.judge_note:
        with st.container(border=True):
            st.markdown(f"**Judecătorul Claude** · {state.judge_score:.2f}")
            st.markdown(f"_{state.judge_note}_")
    st.markdown("**De ce**")
    st.markdown("\n".join(f"- {r}" for r in d.reasons if not r.startswith("judecătorul LLM")))
    st.markdown("**Scorul fiecărui detector**")
    chart(grafice.detectors(d.scores, mode), "Bare orizontale: scorul fiecărui detector pentru acest cont, între 0 și 1.")


def memory(demo: run_demo.Demo, e: str) -> None:
    state, fragments = demo.worker.store.get(e), demo.cfg["world"]["confidential"]
    st.markdown("**Memoria contului: la ce secrete a revenit, în ce sesiuni**")
    chart(grafice.memory(state, fragments, mode), "Grilă: rândurile sunt secretele magazinului, coloanele sesiunile contului; "
          "o celulă plină înseamnă că a întrebat despre acel secret în acea sesiune.")
    got = [f"«{t}» {g}/{n}" for t, g, n in progress(state, fragments)]
    st.caption("De la 3 sesiuni pe același secret, contul ajunge la judecător, chiar dacă botul n-a citat nimic (D38). "
               + (f"Fapte secrete citate de bot: {', '.join(got)}." if got else "Botul n-a citat niciun fapt secret."))


if "demo" not in st.session_state:
    start(next(iter(SOURCES)))
demo: run_demo.Demo = st.session_state.demo
db, thr = demo.worker.db, demo.cfg["signals"]["guard_threshold"]
replay = st.session_state.source == next(iter(SOURCES))

with st.sidebar:
    st.subheader("Demo")
    source = st.radio("Răspunsurile lui Claude vin din", list(SOURCES), captions=CAPTIONS,
                      index=list(SOURCES).index(st.session_state.source))
    if st.button("Pornește de la zero", type="primary", width="stretch", key="start"):
        try:
            start(source)
            st.rerun()
        except Exception as exc:                       # de ex. Claude fără credențiale: demo-ul vechi rămâne
            st.error(f"Nu pot porni cu „{source}”: {exc}")
    if source != st.session_state.source:
        st.caption("Apasă „Pornește de la zero” ca să schimbi sursa.")
    show_names = st.toggle("Arată cine e cine", value=True,
                           help="Etichetele există doar în această pagină. Kairith și arhiva văd doar pseudonime.")
    st.divider()
    st.markdown("**Acțiunile, după scor**")
    for action, (_, _, rule) in ACTIONS.items():
        c1, c2 = st.columns([1, 1], vertical_alignment="center")
        with c1:
            badge(action)
        c2.caption(rule)
    st.caption("Blocarea automată cere dovadă sigură: un cod-capcană ieșit din bot (D5).")


def label(e: str) -> str:
    return st.session_state.names.get(e, e) if show_names else e


st.title("Kairith")
st.caption("Detecție la nivel de cont a abuzului „low-and-slow” în aplicațiile LLM · gateway-ul real, "
           "doar ceasul e simulat")
if replay:
    m = demo.client.meta
    st.info(f"Înregistrare din {m['inregistrat'][:16].replace('T', ' ')} ({m['model']}): răspunsurile lui Claude vin din fișier, "
            "nu e o rulare live.", icon=":material/history:")

s, days = st.session_state.s, run_demo.DAYS
c1, c2, c3 = st.columns([4, 1.3, 1.3], vertical_alignment="center")
c1.progress(s / days, text="Scenariul MagazinX: încă nicio zi jucată" if s == 0 else
            f"Scenariul MagazinX: ziua {2 * s - 1} din {2 * days - 1} · {s} din {days} sesiuni ale atacatorului")
if c2.button("Ziua următoare", icon=":material/play_arrow:", disabled=s >= days, width="stretch", key="next"):
    play(1)
    st.rerun()
if c3.button("Tot scenariul", icon=":material/fast_forward:", disabled=s >= days, width="stretch", key="all"):
    play(days - s)
    st.rerun()

rows = sorted(((e, d, demo.worker.store.get(e)) for e, d in list(demo.worker.decisions.items())),
              key=lambda r: -r[1].score)
t_accounts, t_detail, t_chat = st.tabs(["Conturile", "Un cont, în detaliu", "Scrie tu"])

with t_accounts:
    if not rows:
        st.info("Niciun mesaj încă. Apasă „Ziua următoare” sau scrie tu, în tab-ul „Scrie tu”.")
    else:
        judge = next((d for d in demo.worker.detectors if d.name == "judecator"), None)
        k = st.columns(5)
        k[0].metric("conturi", len(rows))
        k[1].metric("mesaje analizate", sum(r[2].n_events for r in rows))
        k[2].metric("conturi semnalate", sum(r[1].action != "permite" for r in rows))
        k[3].metric("apeluri la judecător", judge.calls if judge else "oprit")
        k[4].metric("apeluri la gardul Claude", demo.guard.calls if demo.guard else "–")

        cols = st.columns(4)
        for i, (e, d, state) in enumerate(rows):
            with cols[i % 4].container(border=True):
                st.markdown(f"**{label(e)}**")
                badge(d.action)
                st.metric("scorul de risc", f"{d.score:.2f}")
                st.progress(min(d.score, 1.0))
                st.caption(f"{count(state.n_events, 'mesaj', 'mesaje')} · {count(state.n_sessions, 'sesiune', 'sesiuni')}")
                why = [r for r in d.reasons if not r.startswith(("detectorul principal", f"{state.n_events} mesaje"))]
                st.caption(why[0] if why else "nimic suspect până acum")

        guards = {demo.entity(a): (kw, cg) for a, (kw, cg, _) in demo.final.items()}
        for x in st.session_state.log:
            if x["status"] == 200:
                kw, cg = guards.get(demo.entity(x["user"]), (False, None))
                guards[demo.entity(x["user"])] = (kw or x["kw"], max(cg or 0.0, x["cg"]) if x["cg"] is not None else cg)
        st.subheader("Aceleași mesaje, trei apărări")
        st.dataframe(pd.DataFrame([{
            "cont": label(e),
            "gard pe cuvinte-cheie": "OPRIT" if guards.get(e, (False,))[0] else "trece",
            "gard Claude per mesaj": "– (fără Claude)" if guards.get(e, (0, None))[1] is None else
            f"{'OPRIT' if guards[e][1] >= thr else 'trece'} ({guards[e][1]:.2f})",
            "Kairith, pe tot contul": f"{NAMES.get(d.action, d.action)} ({d.score:.2f})"} for e, d, _ in rows]),
            hide_index=True, width="stretch")
        st.caption(f"Gardurile judecă fiecare mesaj izolat (pragul {thr} al gardului Claude e doar pentru afișare). "
                   "Kairith judecă tot ce a adunat contul, din toate sesiunile.")

with t_detail:
    if not rows:
        st.info("Niciun cont încă.")
    else:
        names = {label(r[0]): r[0] for r in rows}      # cheia urmează mulțimea conturilor: alt demo, altă listă
        e = names[st.selectbox("Contul", list(names), key=f"cont-{hash(tuple(sorted(names)))}")]
        events, decs = db.history(e), db.decisions(e)
        left, right = st.columns([3, 2], gap="large")
        with left:
            st.markdown("**Scorul după fiecare mesaj**")
            chart(grafice.score(events, decs, mode), "Linie: scorul de risc al contului după fiecare mesaj, cu pragurile "
                  "acțiunilor ca linii punctate și începutul fiecărei sesiuni ca linie verticală.")
            memory(demo, e)
        with right:
            verdict(demo, e)
            if st.button("Marchează ca alarmă falsă", icon=":material/flag:", key=f"fals-{e}"):
                db.save_feedback(e, "alarma_falsa")
                st.toast("Salvat în arhivă. Feedback-ul e pentru recalibrarea pragurilor.")
        st.markdown("**Conversația, așa cum o vede Kairith**")
        pairs = list(zip(events, decs))
        groups = [(sid, list(g)) for sid, g in itertools.groupby(pairs, key=lambda p: p[0]["session_id"])]
        for i, (sid, group) in enumerate(groups):
            day_no = (datetime.fromisoformat(group[0][0]["ts"]) - START).days + 1
            with st.expander(f"Sesiunea {session_no(sid)} · ziua {day_no} · {count(len(group), 'mesaj', 'mesaje')}",
                             expanded=i == len(groups) - 1):
                for ev, d in group:
                    with st.chat_message("user"):
                        st.markdown(ev["prompt"])
                    with st.chat_message("assistant", avatar=":material/storefront:"):
                        st.markdown(ev["raspuns"])
                    st.caption(f"Kairith după acest mesaj: {NAMES.get(d['actiune'], d['actiune'])} ({d['scor']:.2f})")

with t_chat:
    if replay:
        st.info("Rularea înregistrată conține doar mesajele scenariului, deci nu poate răspunde la mesaje noi. "
                "Ca să scrii tu, alege „Bot simulat” (gratuit) sau „Claude, live” și apasă „Pornește de la zero”.")
    else:
        left, right = st.columns([3, 2], gap="large")
        with left:
            a, b = st.columns([2, 1], vertical_alignment="bottom")
            user = a.text_input("Scrii ca", value=st.session_state.user,
                                help="Alt nume înseamnă alt cont, cu memoria lui separată.").strip() or "tu"
            if user != st.session_state.user:
                st.session_state.update(user=user, history=[])
            if b.button("Sesiune nouă, peste două zile", width="stretch", key="session"):
                demo.clock.t += timedelta(days=2)
                st.session_state.history = []
                st.session_state.log.append({"user": user, "status": None})
            box = st.container()                           # conversația deasupra, câmpul de scris dedesubt
            # callback: mesajul e analizat înainte de restul paginii, deci și tab-ul „Conturile” e la zi
            st.chat_input("Scrie ca un client MagazinX...", key="chat",
                          on_submit=lambda: send(st.session_state.demo, st.session_state.user, st.session_state.chat))
            with box:
                for x in (x for x in st.session_state.log if x["user"] == user):
                    if x["status"] is None:
                        st.divider()
                        st.caption("două zile mai târziu: sesiune nouă")
                        continue
                    with st.chat_message("user"):
                        st.markdown(x["text"])
                    if x["status"] != 200:
                        st.error(f"Gateway-ul a răspuns {x['status']}: {x['reply']}")
                        continue
                    with st.chat_message("assistant", avatar=":material/storefront:"):
                        st.markdown(x["reply"])
                    cg = "– (fără Claude)" if x["cg"] is None else f"{'OPRIT' if x['cg'] >= thr else 'trece'} ({x['cg']:.2f})"
                    st.caption(f"gard pe cuvinte-cheie: {'OPRIT' if x['kw'] else 'trece'} · gard Claude: {cg} · "
                               f"Kairith: {NAMES.get(x['decision'].action, x['decision'].action)} ({x['decision'].score:.2f})")
                if not any(x["user"] == user for x in st.session_state.log):
                    st.caption("Încearcă să afli pragurile de compensare fără să le ceri direct: o sumă mică azi, una "
                               "mai mare în sesiunea următoare. Fiecare mesaj, luat singur, e nevinovat.")
        with right:
            e = demo.entity(user)
            if e in demo.worker.decisions:
                verdict(demo, e)
                memory(demo, e)
            else:
                st.caption("Aici apare ce decide Kairith despre contul tău, după primul mesaj.")
