"""Linia de comandă: `kairith analyze FISIER` și `kairith sarcini`."""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

from kairith.config import load_config
from kairith.ingest.jsonl import load_events
from kairith.pipeline import analyze

ORDER = ["blocare", "revizuire", "limitare", "frictiune", "permite"]


def cmd_analyze(args) -> None:
    cfg = load_config(args.config)
    events, skipped = load_events(args.file)
    decisions = analyze(events, cfg, pseudonymize=not args.fara_pseudonimizare)
    print(f"{len(events)} evenimente, {len(decisions)} entități, {skipped} linii sărite\n")
    for d in sorted(decisions.values(), key=lambda d: (ORDER.index(d.action), -d.score)):
        print(f"{d.entity_id:<20} {d.action:<10} scor {d.score:.2f}")
        for r in d.reasons:
            print(f"    - {r}")
    if not args.fara_pseudonimizare:
        print("\nID-urile sunt pseudonimizate cu HMAC. Pe date de test, --fara-pseudonimizare arată ID-urile originale.")


def cmd_tasks(args) -> None:
    """Listează toate TODO-urile din cod, grupate pe faze: lista ta de sarcini."""
    root = Path(__file__).resolve().parents[2]
    tasks = defaultdict(list)
    for p in sorted(root.rglob("*.py")):
        if ".venv" in p.parts:
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            m = re.search(r"TODO\((F\d)[^)]*\):\s*(.*)", line)
            if m:
                tasks[m.group(1)].append(f"{p.relative_to(root)}:{i}  {m.group(2).strip()}")
    for phase in sorted(tasks, key=lambda f: int(f[1:])):
        print(f"\n{phase}")
        for t in tasks[phase]:
            print(f"  - {t}")
    print("\nTestele care îți spun când o sarcină e gata: uv run pytest -m todo")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="kairith")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="analizează un fișier de evenimente JSONL")
    a.add_argument("file")
    a.add_argument("--config", default="configs/default.yaml")
    a.add_argument("--fara-pseudonimizare", action="store_true")
    a.set_defaults(func=cmd_analyze)
    t = sub.add_parser("sarcini", help="ce ai de implementat, pe faze")
    t.set_defaults(func=cmd_tasks)
    args = ap.parse_args(argv)
    try:
        args.func(args)
    except BrokenPipeError:      # ieșirea a fost tăiată, de exemplu cu `| head`
        sys.stderr.close()


if __name__ == "__main__":
    main()
