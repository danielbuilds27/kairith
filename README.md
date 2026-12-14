# Kairith

Detecție la nivel de entitate a abuzului „low-and-slow” în aplicațiile LLM ale companiilor. Lucrare de licență, 2027.

Acesta e scheletul complet al proiectului: fiecare componentă există deja, în varianta cea mai simplă, iar sistemul rulează cap-coadă din prima zi. Tu înlocuiești, pe rând, variantele simple cu cele bune, iar un test îți spune când ai terminat fiecare piesă.

## Pornire rapidă

```bash
uv sync --extra dev
uv run pytest                                                     # 4 teste care trec deja
uv run kairith analyze examples/events.jsonl --fara-pseudonimizare
uv run kairith sarcini                                            # ce ai de implementat, pe faze
uv run pytest -m todo                                             # sarcinile, ca teste care pică până le rezolvi
```

## Implementarea de referință (ramura `claude/demo`)

Pe ramura `claude/demo` există o implementare completă, de la Claude API până la demo, construită pas cu pas.
Pașii, verificările și ce poți face mai bine sunt în [PROCES.md](PROCES.md); motivele deciziilor, în jurnalul din [ARCHITECTURE.md](ARCHITECTURE.md).
Starea ta de dinainte e la tag-ul `backup-2026-12-09`.

```bash
uv sync --extra dev --extra llm --extra server --extra dashboard
uv run python -m demo.run_demo --offline          # demo-ul, gratuit; fără --offline rulează pe Claude
uv run python -m demo.run_demo --replay demo/inregistrari/sustinere.json   # o rulare reală, înregistrată
uv run python -m streamlit run demo/dashboard.py   # demo-ul în browser, pornește pe rularea reală
```

Clasificarea conturilor (client / ChatGPT gratuit / scraper) pe Bitext și WildChat, cu trei modele, regula de comparație și interfața Streamlit: [PROCES.md](PROCES.md), etapa 7.

## Cum lucrezi cu scheletul

1. `uv run kairith sarcini` îți arată sarcinile, grupate pe faze. Alegi una din faza în care ești.
2. Deschizi funcția și citești docstring-ul: ce rol are, în ce fază intră și ce modul din curriculum te învață.
3. Rulezi testul ei, de exemplu `uv run pytest -m todo -k sessionize`. Pică.
4. Implementezi până trece. Scoți marcajul `@pytest.mark.todo` de pe test, iar `uv run pytest` trebuie să rămână verde.
5. Faci commit și scrii următorul pas în `NEXT.md`, în vault.

## Ce face acum și ce va face

Versiunea 0 prinde un singur lucru: contul care a primit codul secret MX-ESC-7731 (u2 în datele de exemplu) și îl blochează. Când rezolvi sarcinile din F1 și F4, Kairith prinde și scraperul cu ritm de bot (u4), fără să-l pedepsească pe clientul doar curios (u3). Testele `test_scraper_u4_is_flagged` și `test_curious_user_is_not_punished` urmăresc exact asta.

## Legătura cu v0.py

`ingest/jsonl.py` face, mai curat, ce scrii acum în `v0.py`. Termină întâi `v0.py` singur, apoi compară: așa vezi de ce codul se împarte în componente.

## Unde e fiecare lucru

```
src/kairith/      produsul: ingest → privacy → signals → state → detect → explain → respond
  schema.py       contractul de date dintre componente
  pipeline.py     lipește componentele, fără să ia decizii
  gateway/        F5: proxy-ul HTTP și calea asincronă
  storage/        F3–F5: arhiva evenimentelor
  dashboard/      F5: interfața analistului
eval/             cercetarea: metrici, împărțiri, experimente
configs/          toate pragurile și setările
tests/            testele care trec + sarcinile tale (test_todo.py)
examples/         cele 14 evenimente de exemplu
demo/magazinx/    F3: botul-țintă
bench/            KairithBench, generatorul de date
deploy/           F5: docker compose
thesis/           figurile și tabelele pentru teză
```

Rolul fiecărei componente și motivele acestei structuri sunt în [ARCHITECTURE.md](ARCHITECTURE.md).
