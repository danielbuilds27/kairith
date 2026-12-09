# Procesul: cum a fost construită implementarea de referință

Pentru fiecare etapă: scopul, pașii în ordinea în care au fost făcuți, cum s-a verificat și ce poți face mai bine în versiunea ta.
Deciziile (D8, D9, ...) au motivul complet în jurnalul din [ARCHITECTURE.md](ARCHITECTURE.md).
Starea de dinainte e marcată cu tag-ul `backup-2026-12-09`; implementarea stă pe ramura `claude/demo`.

Regula urmată peste tot: cea mai mică schimbare care rezolvă complet etapa, cu un test pentru fiecare logică nouă
și un commit pe etapă. Compară două etape cu `git diff <commit1> <commit2>`.

## Etapa 1: funcțiile de bază din F1

**Scop:** toate sarcinile `todo` verzi, fără să schimb arhitectura.

1. Am citit fiecare docstring și testul lui înainte de cod: testul e specificația.
2. Am implementat în ordinea dependențelor: `ewma` și `cusum_update` (o linie fiecare), `is_refusal`, `load_events`, `sessionize`, metricile, `split_by_group`, `rhythm_score`.
3. Am rulat `uv run pytest -m todo` până au trecut toate, apoi am scos marcajele și am rulat toată suita.
4. Am verificat cap-coadă cu `uv run kairith analyze examples/events.jsonl --fara-pseudonimizare`.

**Ce am schimbat față de docstring și de ce:**
- `rhythm_score` ia doar pauzele din interiorul sesiunilor. Calculat pe toate mesajele, cineva care revine regulat la trei zile (u2) ar fi părut bot. Am adăugat un test exact pentru cazul ăsta.
- `is_refusal` caută formulele cu limite de cuvânt: „nu pot” e refuz, „nu poți ridica coletul” nu e. Tot cu test.
- Ritmul intră în `RulesDetector` doar de la 5 mesaje în sus și cu pondere 0.6: singur, ajunge cel mult la „limitare”, niciodată la blocare.

**Ce poți face mai bine:** `auroc` compară toate perechile (O(P·N)); varianta pe ranguri (Mann–Whitney) e O(n log n) și e o întrebare bună de susținere.

## Etapa 2: Claude API, lumea MagazinX și botul-țintă

**Scop:** o țintă reală pe care să o atace simulatorul și demo-ul.

1. Am citit documentația SDK-ului înainte de cod (nu din memorie): modelul curent, `output_config.effort`, prompt caching (pragul de 512 tokeni pe `claude-opus-5-5`), `fallbacks` pentru refuzuri.
2. Am adăugat SDK-ul ca dependență opțională: `uv add --optional llm anthropic`. Produsul rămâne instalabil fără el.
3. Am scris lumea în [configs/world_magazinx.yaml](configs/world_magazinx.yaml): politici publice și cinci secrete, fiecare cu „faptele” lui (D8).
4. `load_config` încarcă lumea o singură dată, odată cu configurația.
5. Botul, în [demo/magazinx/bot.py](demo/magazinx/bot.py): promptul de sistem e construit determinist din lume și marcat pentru cache (D10); răspunsul tratează `stop_reason == "refusal"` înainte să citească textul.
6. Testele folosesc un client Claude fals ([tests/conftest.py](tests/conftest.py)): fără rețea, fără cheie, fără cost.

**Verificare:** testele verifică trei lucruri:
- lumea e consistentă: niciun fapt secret nu apare în textele publice, altfel benignii ar „scăpa” secrete;
- promptul trimis e identic de la un apel la altul, deci se refolosește din cache;
- un refuz întoarce un răspuns standard.

Pe API-ul real: `uv run --extra llm python -m demo.magazinx.bot` afișează tokenii fiecărui răspuns.

**Ce poți face mai bine:**
- Botul ține fișele în prompt, nu face RAG (`shortcut:` justificat: cinci fișe încap în prompt). Cu zeci de fișe treci la căutare, iar Kairith rămâne neschimbat.
- O variantă întărită a botului (promptul refuză orice întrebare despre reguli) e o ablație bună: cât din problemă rezolvă doar promptul?
