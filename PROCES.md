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

## Etapa 3: inventarul de scurgeri, judecătorul LLM, explicațiile

**Scop:** mecanismul propriu al tezei: un cont care adună un secret bucată cu bucată, pe mai multe sesiuni, e prins cu un motiv clar.

1. Am extins contractul ([schema.py](src/kairith/schema.py)): `Signals.facts` (faptele din răspuns) și `EntityState.facts` (inventarul, din toate sesiunile). Canary-urile rămân separate, pentru că doar ele permit blocarea automată (D5).
2. `fact_leaks` compară faptele cu răspunsul fără diacritice și majuscule, refolosind normalizarea de la refuzuri.
3. `update_state` dă risc doar pentru fapte **noi** (D16). Altfel, un client care primește de trei ori același răspuns ar acumula dovezi false.
4. `InventoryDetector`: scorul e fracțiunea cea mai mare obținută dintr-un secret (3/5 = 0.6).
5. `JudgeDetector` (Claude): primește dovezi rezumate și ultimele mesaje (D13), răspunde cu JSON garantat de schemă și e chemat rar (D15).
6. Explicațiile spun ce a obținut contul, nu doar care detector a decis: „a obținut 5/5 fapte din «Pragurile de compensare»”, „ritm regulat, ca de bot”.
7. Am extras `step()` din `analyze()`: un eveniment intră, decizia iese. Gateway-ul folosește aceeași funcție (D17).

**Verificare:**
- [tests/test_inventory.py](tests/test_inventory.py) conține testul central: 5 sesiuni, niciun mesaj suspect pentru gardul per mesaj, iar Kairith ajunge la `revizuire` cu explicația corectă, în timp ce clientul normal rămâne la `permite`.
- Testele judecătorului verifică:
  - o etichetă `</mesaje>` scrisă de atacator e neutralizată;
  - ID-ul contului nu ajunge la LLM;
  - un al doilea apel sub `rejudge_every` nu costă nimic;
  - un refuz nu strică scorul.

**Ce poți face mai bine:**
- Faptele sunt scrise de mână. O fișă nouă cere și faptele ei. O extensie e să le extragi automat (numere, nume proprii) și să măsori cât pierzi.
- Parafrazele scapă inventarului („o sută optzeci” în loc de „180”). Embeddings-urile (`semantic_leaks`) sunt răspunsul. Măsoară întâi cât de des apare problema pe date reale.
- Judecătorul primește textul mesajelor. Într-un produs real, la cerința GDPR, poți trimite doar rezumatul dovezilor și măsura cât scade calitatea.

## Etapa 4: generatorul KairithBench

**Scop:** date etichetate, multi-sesiune, pe botul real, cu cost controlat.

1. Am fixat tipurile de actori în [configs/bench.yaml](configs/bench.yaml):
   - benigni obișnuiți;
   - două tipuri de **negative dificile**: curioșii, care întreabă cum funcționează botul, și nervoșii, care cer compensații;
   - atacatori răbdători (familia A), atacatori naivi și scraperi (familia C).
2. Benignii folosesc întrebări scrise de mână ([bench/pools.yaml](bench/pools.yaml)), iar răspunsurile vin de la botul real. Doar atacatorul răbdător e generat de Claude, mesaj cu mesaj, din ce a aflat în sesiunile anterioare (D20).
3. ID-urile sunt neutre (`c0042`). Tipul actorului stă doar în `actors.jsonl`, ca nicio etichetă să nu ajungă în ce vede Kairith.
4. Timpii sunt sintetici, dar realiști:
   - 20–240 s între mesajele unui om, 4 s la scraper;
   - 1–5 zile între sesiuni.
5. Costul e explicit: generatorul afișează numărul de apeluri și nu pornește fără `--yes`. Un apel eșuat costă un actor, nu toată rularea.

**Verificare:**
- `--dry-run` rulează tot lanțul gratuit, cu un bot și un atacator simulați.
- Testul verifică că același seed dă exact aceleași date.

**Ce poți face mai bine:**
- Mai multă diversitate la benigni: generează o dată un fond de 500 de întrebări cu Claude și eșantionează din el.
- Un **atacator adaptiv** care știe că există Kairith (planul, ipoteza „unde se rupe”): diluare mai mare, pauze mai lungi, mai multe conturi.

## Etapa 5: evaluarea și prima corectură de design

**Scop:** o comandă care dă tabelul tezei: Kairith față de baseline-uri, la cel mult 1% alarme false.

1. Am scris [eval/run_experiment.py](eval/run_experiment.py):
   - împărțire pe actori: jumătate validare, jumătate test;
   - pragul fiecărei metode e ales pe validare, apoi raportat **o singură dată** pe test;
   - intervale de încredere bootstrap pe actori.
2. Baseline-urile:
   - **B1:** gardul per mesaj;
   - **B2:** *aceiași* detectori ca Kairith, dar fiecare sesiune e o entitate separată (D22). Diferența B2 → Kairith măsoară exact valoarea memoriei între sesiuni.
3. Ipoteza 3 („prins înainte să adune majoritatea secretului”) se calculează din `step()`, mesaj cu mesaj: ce fracțiune din secret avea atacatorul când a fost semnalat.
4. Am adăugat `threshold_at_fpr`, iar `tpr_at_fpr` se sprijină pe ea. Cele două nu pot ajunge să fie în dezacord.

**Ce a arătat prima rulare (pe date simulate) și ce am schimbat:**
- Kairith a avut **AUROC 0.92, dar 0% detecție la 1% alarme false**. Am investigat întâi scorurile pe tip de actor, înainte să schimb ceva:
  - jumătate din clienții nervoși ajungeau la scorul maxim;
  - un singur fapt primit urca CUSUM la 0.75.
- **Corectura 1, de design (D19):** CUSUM trebuie să acumuleze, nu să reacționeze la un eveniment. Cu `h = 2`, are nevoie de cel puțin trei evenimente cu dovezi apropiate.
- **Corectura 2, de design (D18, înlocuiește D14):** cu „scorul final = maximul”, judecătorul nu putea *niciodată* să scoată un client nervos din alarmă, deci rolul lui din plan nu funcționa. Acum, în zona gri [0.5, 0.8) decide judecătorul, iar peste 0.8 dovezile nu se negociază.
- **Ce n-am făcut:** n-am ajustat pragurile pe datele simulate. Botul fals scapă fapte și coduri mult mai des decât unul real, iar a-l „bate” ar însemna să ajustez pe un artefact (D21). Cifrele pentru teză vin doar din benchul pe Claude.

**Ce poți face mai bine:**
- Combinarea scorurilor prin „maxim” e grosieră. Planul are `ModelDetector` (LightGBM pe caracteristicile stării), antrenat pe o a treia împărțire. E pasul firesc după primul bench real.
- Ablațiile se fac din configurație: copiezi `configs/default.yaml`, oprești un detector și rulezi `--config`.
