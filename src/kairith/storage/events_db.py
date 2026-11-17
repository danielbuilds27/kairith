"""Arhiva evenimentelor și a alertelor. SQLite în F3, PostgreSQL în F5.
Curriculum: 2.1–2.4. Roadmap: N26.

Schema de pornire:
    users(user_id PK, creat_la)
    events(event_id PK, user_id FK, session_id, ts, prompt, raspuns, tokens_in, tokens_out, risc)
    alerts(alert_id PK, user_id FK, ts, scor, actiune, motiv)
    index pe events(user_id, ts)

TODO(F3, modul 2.4): funcțiile save_event(ev), save_decision(d) și history(user_id),
cu interogări parametrizate (niciodată text lipit în SQL).
"""


def save_event(ev):
    raise NotImplementedError("Faza F3: vezi modulul 2.4 din curriculum.")
