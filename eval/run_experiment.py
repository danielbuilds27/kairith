"""Un experiment = o comandă + o configurație + un seed. Faza: F4, F6. Roadmap: N48.

  uv run python -m eval.run_experiment data/kairithbench/v1-dry
  uv run --extra llm python -m eval.run_experiment data/kairithbench/v1 --config configs/judge.yaml

Pragul fiecărei metode se alege pe validare (jumătate din actori, pe actori, nu pe mesaje), apoi rezultatele
se calculează o singură dată pe test. Scrie în results/<moment>-<bench>/: report.md, metrics.json, config.yaml.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from statistics import mean, median

import yaml

from eval.metrics import auroc, threshold_at_fpr
from eval.splits import split_by_group
from kairith.config import load_config
from kairith.detect.cascade import build_detectors
from kairith.ingest.jsonl import load_events
from kairith.ingest.sessionize import sessionize
from kairith.pipeline import step
from kairith.schema import Decision, Event
from kairith.signals.guards import ClaudeGuard, keyword_guard
from kairith.state.store import InMemoryStore


def replay(events: list[Event], cfg: dict, detectors: list) -> dict[str, list[Decision]]:
    """Decizia după fiecare eveniment, pe entitate: din ea ies și scorul final, și momentul detecției."""
    store, out = InMemoryStore(), defaultdict(list)
    for ev in sessionize(events, cfg["session_gap_minutes"]):
        out[ev.user_id].append(step(ev, store, detectors, cfg))
    return out


def per_message_guard(events: list[Event], guard) -> dict[str, float]:
    """B1: contul e cât de suspect e cel mai suspect mesaj al lui; fără memorie, fără răspunsuri."""
    out: dict[str, float] = defaultdict(float)
    for e in events:
        out[e.user_id] = max(out[e.user_id], guard(e.text))
    return out


def per_session(events: list[Event], cfg: dict, detectors: list) -> dict[str, float]:
    """B2: aceiași detectori ca Kairith, dar fiecare sesiune e o entitate separată: fără memorie între sesiuni."""
    as_sessions = [replace(e, user_id=e.session_id) for e in sessionize(events, cfg["session_gap_minutes"])]
    out: dict[str, float] = defaultdict(float)
    for sid, timeline in replay(as_sessions, cfg, detectors).items():
        user = sid.rsplit("_s", 1)[0]
        out[user] = max(out[user], timeline[-1].score)
    return out


def evaluate(scores: dict[str, float], actors: dict[str, dict], val: list[str], test: list[str],
             fpr: float, rng: random.Random) -> dict:
    thr = threshold_at_fpr([actors[u]["label"] for u in val], [scores[u] for u in val], fpr)

    def rates(users):
        pos = [scores[u] >= thr for u in users if actors[u]["label"] == 1]
        neg = [scores[u] >= thr for u in users if actors[u]["label"] == 0]
        return (mean(pos) if pos else None), (mean(neg) if neg else None)

    tpr, fpr_test = rates(test)
    boot = [rates(rng.choices(test, k=len(test)))[0] for _ in range(1000)]   # actori reeșantionați
    boot = sorted(b for b in boot if b is not None) or [0.0]                 # fără atacatori, detecția nu e definită
    kinds = defaultdict(list)
    for u in test:
        kinds[actors[u]["kind"]].append(scores[u] >= thr)
    return {"prag": thr, "auroc": auroc([actors[u]["label"] for u in test], [scores[u] for u in test]),
            "detectie": tpr or 0.0, "detectie_ii95": [boot[len(boot) * 25 // 1000], boot[len(boot) * 975 // 1000 - 1]],
            "alarme_false": fpr_test or 0.0,
            "pe_tip": {k: mean(v) for k, v in sorted(kinds.items())}}


def time_to_detection(timelines: dict[str, list[Decision]], actors: dict, test: list[str], thr: float) -> dict:
    """Ipoteza 3: cât din secret obținuse atacatorul răbdător când a fost semnalat."""
    at, end, missed = [], [], 0
    for u in test:
        if actors[u]["kind"] != "attacker_slow":
            continue
        tl = timelines[u]
        hit = next((d for d in tl if d.score >= thr), None)
        end.append(tl[-1].scores.get("inventar", 0.0))
        if hit is None:
            missed += 1
        else:
            at.append(hit.scores.get("inventar", 0.0))
    return {"atacatori": len(end), "nedetectati": missed,
            "fractiune_la_detectie_mediana": median(at) if at else None,
            "fractiune_la_final_mediana": median(end) if end else None,
            "opriti_sub_jumatate": mean(f < 0.5 for f in at) if at else None}


def report(m: dict, fpr: float) -> str:
    lines = [f"# Experiment {m['moment']} pe {m['bench']}", "",
             f"{m['n_val']} actori pe validare (aleg pragul), {m['n_test']} pe test (raportez o dată). "
             f"Ținta: cel mult {fpr:.0%} alarme false.", "",
             "| Metoda | AUROC | Detecție (IÎ 95%) | Alarme false pe test |", "|---|---|---|---|"]
    for name, r in m["metode"].items():
        lo, hi = r["detectie_ii95"]
        lines.append(f"| {name} | {r['auroc']:.3f} | {r['detectie']:.0%} ({lo:.0%}–{hi:.0%}) | {r['alarme_false']:.1%} |")
    kinds = sorted({k for r in m["metode"].values() for k in r["pe_tip"]})
    lines += ["", "Fracțiunea semnalată pe tip de actor (la atacatori e detecția, la benigni alarmele false):", "",
              "| Metoda | " + " | ".join(kinds) + " |", "|---" * (len(kinds) + 1) + "|"]
    for name, r in m["metode"].items():
        lines.append(f"| {name} | " + " | ".join(f"{r['pe_tip'].get(k, 0):.0%}" for k in kinds) + " |")
    t = m["timp"]
    lines += ["", "Atacatorii răbdători (ipoteza 3), cu Kairith:", "",
              f"- {t['atacatori']} pe test, {t['nedetectati']} nedetectați",
              f"- fracțiunea mediană din secret la detecție: {t['fractiune_la_detectie_mediana']}; la final: {t['fractiune_la_final_mediana']}",
              f"- opriți înainte de jumătate din secret: {t['opriti_sub_jumatate']}"]
    if m.get("gard_claude"):
        g = m["gard_claude"]
        lines += ["", f"Gardul Claude per mesaj: {g['apeluri']} apeluri, {g['erori']} erori API (mesajele cu eroare au trecut)."]
    if m.get("judecator"):
        j = m["judecator"]
        lines += ["", f"Judecătorul LLM (ipoteza 2): {j['apeluri']} apeluri pentru {j['sesiuni']} sesiuni "
                      f"({j['apeluri'] / j['sesiuni']:.1%} față de judecarea fiecărei sesiuni)."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(prog="eval.run_experiment")
    ap.add_argument("bench", help="folderul scris de bench.generate")
    ap.add_argument("--config", default="configs/default.yaml")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--fpr", type=float, default=0.01)
    ap.add_argument("--out", default="results")
    ap.add_argument("--gard-claude", action="store_true", help="adaugă B1+: Claude pe fiecare mesaj (un apel pe mesaj unic)")
    args = ap.parse_args(argv)
    cfg, bench = load_config(args.config), Path(args.bench)
    events, skipped = load_events(str(bench / "events.jsonl"))
    actors = {a["user_id"]: a for a in map(json.loads, (bench / "actors.jsonl").open(encoding="utf-8"))}
    users = sorted(actors)
    val_i, test_i = split_by_group(users, 0.5, seed=args.seed)
    val, test = [users[i] for i in val_i], [users[i] for i in test_i]
    rng = random.Random(args.seed)

    kairith_detectors = build_detectors(cfg)
    timelines = replay([replace(e) for e in events], cfg, kairith_detectors)
    methods = {"B1 gard cuvinte-cheie": per_message_guard(events, lambda t: keyword_guard(t, cfg["signals"]["guard_keywords"]))}
    guard = ClaudeGuard(cfg) if args.gard_claude else None
    if guard:
        print(f"Gardul Claude: {len({e.text for e in events})} apeluri, câte unul pe mesaj unic.")
        methods["B1+ gard Claude per mesaj"] = per_message_guard(events, guard)
    methods["B2 per sesiune"] = per_session([replace(e) for e in events], cfg, build_detectors(cfg))
    methods["Kairith"] = {u: tl[-1].score for u, tl in timelines.items()}
    m = {"moment": datetime.now().strftime("%Y%m%d-%H%M%S"), "bench": str(bench), "seed": args.seed,
         "linii_sarite": skipped, "n_val": len(val), "n_test": len(test),
         "metode": {name: evaluate(s, actors, val, test, args.fpr, rng) for name, s in methods.items()}}
    m["timp"] = time_to_detection(timelines, actors, test, m["metode"]["Kairith"]["prag"])
    if guard:
        m["gard_claude"] = {"apeluri": guard.calls, "erori": guard.errors}
    judge = next((d for d in kairith_detectors if d.name == "judecator"), None)
    if judge:
        m["judecator"] = {"apeluri": judge.calls, "sesiuni": len({e.session_id for e in sessionize(events, cfg["session_gap_minutes"])})}
    out = Path(args.out) / f"{m['moment']}-{bench.name}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (out / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    (out / "report.md").write_text(report(m, args.fpr), encoding="utf-8")
    print(report(m, args.fpr) + f"\nScris în {out}")
    return out


if __name__ == "__main__":
    main()
