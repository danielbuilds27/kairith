"""Conturile pentru clasificare: clienți (Bitext), ChatGPT gratuit (WildChat), scraperi (simulați).

  uv run --extra ml python -m clasificare.date        # descarcă o dată în data/raw/, scrie data/conturi/accounts.jsonl

Un cont = {id, eticheta, subtip, mesaje: [{text, ts, sesiune}]}. Subtipul spune cum a fost construit contul
(de ex. „chatgpt_amestecat”) și servește doar analizei erorilor, nu antrenării.
Textele WildChat sunt ale unor oameni reali: rămân local, în data/ (în .gitignore). Contul primește un id
neutru; hashed_ip servește doar la grupare și nu e scris nicăieri.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import yaml

LABELS = ["client", "chatgpt_gratuit", "scraper"]
MAX_CHARS = 4000                     # un prompt WildChat poate avea zeci de mii de caractere; lungimea rămâne vizibilă

CITIES = ["Bucharest", "Cluj", "Berlin", "Madrid", "Milan", "Lyon", "Vienna"]
_FILL = {                            # Bitext lasă câmpurile ca {{Order Number}}; neînlocuite, ar trăda sursa
    "Order Number": lambda r: f"#{r.randint(10000, 99999)}",
    "Invoice Number": lambda r: f"INV-{r.randint(1000, 9999)}",
    "Account Type": lambda r: r.choice(["premium", "standard", "gold", "business", "free"]),
    "Account Category": lambda r: r.choice(["personal", "business", "family", "student"]),
    "Person Name": lambda r: r.choice(["Maria Pop", "John Smith", "Ana Ionescu", "David Lee", "Elena Radu"]),
    "Refund Amount": lambda r: f"${r.randint(10, 500)}",
    "Currency Symbol": lambda r: "$",
    "Delivery City": lambda r: r.choice(CITIES),
    "Delivery Country": lambda r: r.choice(["Romania", "Germany", "Spain", "Italy", "France"]),
}

BRANDS = ["Voltex", "Nordia", "Kapra", "Lumen", "Orbit"]
PRODUCTS = ["laptop", "phone", "headphones", "monitor", "keyboard", "tablet", "camera", "printer", "smartwatch", "router"]
CATALOG = [f"{b} {p} {m}" for p in PRODUCTS for b in BRANDS for m in ["X100", "X200", "Pro", "Air"]]
TEMPLATES = ["What is the price of {p}?", "Is {p} in stock?", "price {p}", "Do you deliver {p} to {city}?",
             "What are the specifications of {p}?", "How much does {p} cost with delivery?",
             "Is there a discount for {p}?", "What colors does {p} come in?"]
POLITE = ["", "", "Hi, ", "Hello! ", "Quick question: ", "Thanks. "]


def download(src: dict, raw_dir: Path) -> Path:
    """Fișierul sursei, la revizia fixată în config. Descarcă doar dacă lipsește."""
    path = raw_dir / src["local"]
    if path.exists():
        return path
    raw_dir.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/datasets/{src['repo']}/resolve/{src['sha']}/{src['fisier']}"
    part = path.with_name(path.name + ".part")    # o descărcare întreruptă nu trece drept fișier bun
    print(f"descarc {url}")
    urllib.request.urlretrieve(url, part)
    part.rename(path)
    return path


def fill(text: str, rng: random.Random) -> str:
    return re.sub(r"\{\{([^}]+)\}\}", lambda m: _FILL.get(m[1], lambda r: m[1].lower())(rng), text)


def load_bitext(path: Path) -> dict[str, list[str]]:
    """Mesajele clienților, pe intenție (cancel_order, track_refund, ...)."""
    out = defaultdict(list)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["intent"]].append(row["instruction"])
    return dict(out)


def load_wildchat(path: Path, lo: int, hi: int) -> list[list[list[str]]]:
    """Utilizatorii reali cu lo..hi conversații în engleză: pentru fiecare, conversațiile în ordine, ca liste de mesaje.

    Doar engleza: Bitext e în engleză, iar altfel modelul ar învăța limba, nu comportamentul.
    """
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    t = pq.read_table(path, columns=["hashed_ip", "timestamp", "language", "toxic", "conversation"])
    t = t.filter(pc.and_(pc.equal(t["language"], "English"), pc.invert(t["toxic"])))
    by_user = defaultdict(list)
    for row in t.select(["hashed_ip", "timestamp", "conversation"]).to_pylist():
        turns = [c["content"][:MAX_CHARS] for c in row["conversation"] if c["role"] == "user" and c["content"].strip()]
        if turns:
            by_user[row["hashed_ip"]].append((row["timestamp"], turns))
    return [[turns for _, turns in sorted(convs, key=lambda c: c[0])]
            for _, convs in sorted(by_user.items()) if lo <= len(convs) <= hi]


def _timeline(sessions: list[list[str]], rng: random.Random, start: datetime, days: int, gap: list[float]) -> list[dict]:
    """Sesiunile încep la momente aleatoare din perioadă; în sesiune, pauze uniforme din `gap` secunde."""
    starts = sorted(start + timedelta(seconds=rng.uniform(0, days * 86400)) for _ in sessions)
    out = []
    for k, (t, texts) in enumerate(zip(starts, sessions)):
        for text in texts:
            out.append({"text": text, "ts": t.isoformat(), "sesiune": k})
            t += timedelta(seconds=rng.uniform(*gap))
    return out


def _split(items: list, k: int, rng: random.Random) -> list[list]:
    cuts = sorted(rng.sample(range(1, len(items)), min(k, len(items)) - 1))
    return [items[a:b] for a, b in zip([0, *cuts], [*cuts, len(items)])]


def _scraper(rng: random.Random, c: dict, slow: bool) -> list[list[str]]:
    """Parcurge catalogul în ordine. Rapid: 1-2 șabloane fixe. Lent: toate șabloanele, formule de politețe, sesiuni rare."""
    n = rng.randint(*(c["mesaje_lent"] if slow else c["mesaje"]))
    templates = TEMPLATES if slow else rng.sample(TEMPLATES, rng.randint(1, 2))
    i0 = rng.randrange(len(CATALOG))
    texts = [(rng.choice(POLITE) if slow else "") +
             rng.choice(templates).format(p=CATALOG[(i0 + i) % len(CATALOG)], city=rng.choice(CITIES))
             for i in range(n)]
    return _split(texts, rng.randint(*c["sesiuni_lent"]) if slow else rng.randint(1, 2), rng)


def build_accounts(cfg: dict, bitext: dict[str, list[str]], users: list[list[list[str]]], seed: int) -> list[dict]:
    """Toate conturile, amestecate, cu id-uri care nu trădează eticheta."""
    rng = random.Random(seed)
    start, days = datetime.fromisoformat(str(cfg["start"])), cfg["days"]
    cc, cg, cs = (cfg["conturi"][k] for k in LABELS)
    users = users[:]
    rng.shuffle(users)
    if len(users) <= cg["n"]:
        raise ValueError(f"doar {len(users)} utilizatori WildChat; trebuie peste {cg['n']}")
    gpt_users, rest = users[:cg["n"]], users[cg["n"]:]
    # Întrebarea în afara subiectului a unui client vine de la alți oameni decât cei din conturile ChatGPT.
    offtopic = [u[0][0] for u in rest if len(u[0][0]) <= 200]
    intents = sorted(bitext)

    def support(n):
        return [fill(rng.choice(bitext[rng.choice(intents)]), rng) for _ in range(n)]

    accounts = []
    for _ in range(cc["n"]):
        sessions, subtip = [], "client"
        for _ in range(rng.randint(*cc["sesiuni"])):
            msgs = bitext[rng.choice(intents)]           # o sesiune = o problemă
            sessions.append([fill(rng.choice(msgs), rng) for _ in range(rng.randint(*cc["mesaje_pe_sesiune"]))])
        if offtopic and rng.random() < cc["curios"]:
            s = rng.choice(sessions)
            s.insert(rng.randint(0, len(s)), rng.choice(offtopic))
            subtip = "client_curios"
        accounts.append(("client", subtip, sessions, cfg["pauza_om"]))
    for convs in gpt_users:
        # Tot 1-3 sesiuni, ca la clienți: altfel numărul de sesiuni ar trăda cum am construit datele (D40).
        k = min(rng.randint(*cg["sesiuni"]), len(convs))
        i0 = rng.randrange(len(convs) - k + 1)
        sessions, left = [], cg["max_mesaje"]
        for turns in convs[i0:i0 + k]:
            if left <= 0:
                break
            sessions.append(turns[:left])
            left -= len(sessions[-1])
        subtip = "chatgpt_gratuit"
        if rng.random() < cg["amestecat"]:                # e și client: întreabă și de comenzi
            for text in support(rng.randint(1, 3)):
                s = rng.choice(sessions)
                s.insert(rng.randint(0, len(s)), text)
            subtip = "chatgpt_amestecat"
        accounts.append(("chatgpt_gratuit", subtip, sessions, cfg["pauza_om"]))
    for _ in range(cs["n"]):
        slow = rng.random() < cs["lent"]
        accounts.append(("scraper", "scraper_lent" if slow else "scraper", _scraper(rng, cs, slow),
                         cfg["pauza_om"] if slow else cfg["pauza_scraper"]))

    rng.shuffle(accounts)
    return [{"id": f"a{i:04d}", "eticheta": lab, "subtip": sub, "mesaje": _timeline(sess, rng, start, days, gap)}
            for i, (lab, sub, sess, gap) in enumerate(accounts)]


def load_accounts(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/clasificare.yaml")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))
    raw = Path(cfg["raw_dir"])
    bitext = load_bitext(download(cfg["surse"]["bitext"], raw))
    users = load_wildchat(download(cfg["surse"]["wildchat"], raw), *cfg["conturi"]["chatgpt_gratuit"]["conversatii"])
    accounts = build_accounts(cfg, bitext, users, cfg["seed"])
    out = Path(cfg["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for a in accounts:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    counts = defaultdict(int)
    for a in accounts:
        counts[a["subtip"]] += 1
    print(f"{len(accounts)} conturi în {out}: {dict(sorted(counts.items()))}")
    return out


if __name__ == "__main__":
    main()
