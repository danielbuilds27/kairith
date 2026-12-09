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

## Etapa 6: gateway-ul, calea asincronă, arhiva, dashboard-ul și demo-ul

**Scop:** sistemul complet, demonstrabil: un atac distribuit pe cinci sesiuni trece de gardul per mesaj și e prins de Kairith, cu explicație, în timp ce clienții normali, nervoși și curioși sunt lăsați în pace.

1. **Arhiva** ([storage/events_db.py](src/kairith/storage/events_db.py)):
   - SQLite, doar cu pseudonime;
   - interogări parametrizate, scrieri în tranzacții;
   - `purge(retention_days)` pentru retenție (D27).
2. **Calea asincronă** ([gateway/worker.py](src/kairith/gateway/worker.py)):
   - o coadă și un singur fir, deci starea unei entități se actualizează mereu în ordine (D26);
   - refolosește `step()` și regula de sesiune extrasă în `session_index`, comună cu analiza pe fișier;
   - un eveniment stricat e jurnalizat, fără să oprească analiza celorlalte.
3. **Gateway-ul** ([gateway/app.py](src/kairith/gateway/app.py)):
   - autentifică *aplicația* cu o cheie comparată în timp constant;
   - entitatea e aplicația + utilizatorul ei, pseudonimizată la intrare (D23);
   - calea rapidă doar citește decizia deja calculată (D25);
   - LLM-ul căzut devine un 502 curat;
   - cheia de pseudonimizare lipsă oprește pornirea, iar coada plină lasă cererea să treacă (D24).
4. **Dashboard-ul** ([dashboard/app.py](src/kairith/dashboard/app.py)): entitățile după scor, scorul după fiecare mesaj, cronologia, motivele și butonul „alarmă falsă”, care scrie feedback.
5. **Demo-ul** ([demo/run_demo.py](demo/run_demo.py)): patru actori trec prin gateway-ul real. Doar ceasul e simulat (D28).

**Ce a arătat demo-ul și am reparat:**
- *Artefact:* ceasul pus la exact 90 s între mesaje făcea atacatorul să pară bot (ritm perfect regulat). Detectorul avea dreptate, demo-ul greșea, așa că pauzele sunt acum aleatoare, de om.
- *Bug real:* „Conturile noi **nu pot** plăti ramburs” era numărat ca refuz. În română, „nu pot” e și persoana I, și a III-a plural. Un refuz cere acum un verb de comunicare sau de ajutor după „nu pot”, iar cazul are test.
- *Test instabil:* testul dashboard-ului pica doar în suita completă. Prima pornire a Streamlit depășea limita de 3 s a `AppTest`. Am mărit limita și am confirmat cu două rulări consecutive.

**Ce poți face mai bine:**
- O interfață de chat pentru demo live: prezentatorul scrie ca atacator în fața comisiei.
- Redis Streams și `RedisStore` (D2), când rulezi mai multe procese de gateway.
- Un antet `Retry-After` la `429`.
- Recalibrarea pragurilor din feedback-ul „alarmă falsă”: tabela există, bucla nu.

## Etapa 7: clasificarea conturilor (client, ChatGPT gratuit, scraper)

**Scop:** un magazin plătește fiecare mesaj al asistentului și vrea să semnaleze conturile care îl folosesc ca pe un ChatGPT gratuit sau pentru scraping. Problema e de clasificare pe cont, cu trei clase, și cere:
- date publice (Bitext pentru clienți, WildChat pentru ChatGPT), cel puțin 500 de conturi, scraperii simulați;
- Logistic Regression, Random Forest și XGBoost, comparate cu o regulă simplă;
- matricea de confuzie, precision, recall și F1;
- analiza erorilor și o interfață Streamlit.

1. **Datele** ([clasificare/date.py](clasificare/date.py), [configs/clasificare.yaml](configs/clasificare.yaml)):
   - descărcate o dată, la revizii fixate (`sha`), cu doar standard library; un singur fragment WildChat din 14 (~180 MB) ajunge (D29);
   - **clienți** (400): sesiuni de 1–4 mesaje Bitext, o sesiune = o problemă; 10% pun și o întrebare în afara subiectului, luată de la oameni din WildChat care *nu* au cont ChatGPT în set (`client_curios`);
   - **ChatGPT gratuit** (150): un cont = un om real din WildChat (grupat după `hashed_ip`, 3–60 conversații în engleză), o conversație = o sesiune; 30% pun și 1–3 întrebări de suport (`chatgpt_amestecat`);
   - **scraperi** (60): parcurg catalogul în ordine; cei rapizi cu 1–2 șabloane la 3–8 s, cei lenți (`scraper_lent`, 30%) cu formulări variate și ritm de om (D31);
   - 610 conturi, cu id-uri neutre (`a0000`), amestecate. `hashed_ip` nu e scris nicăieri.
2. **Ce am corectat la date înainte de orice model** (D30):
   - Bitext lasă câmpuri ca `{{Order Number}}` în 25% din mesaje: le-am înlocuit cu valori plauzibile, altfel modelul învață „are acolade”;
   - WildChat e multilingv: doar engleza, altfel modelul învață limba;
   - pauzele din sesiune vin din aceeași distribuție pentru toți oamenii, ca ritmul să nu trădeze sursa.
3. **Trăsăturile** ([clasificare/features.py](clasificare/features.py)): 13, agregate pe cont și citibile de un om (volum, lungime, ponderea mesajelor de suport, a cererilor „scrie / tradu / explică”, a codului, diversitatea vocabularului, cât se repetă începutul mesajelor, ritmul). Modelul nu vede textul brut. `ritm` refolosește `rhythm_score` din Kairith.
4. **Regula** (`rule`): ce ar scrie un inginer fără ML. Lungimea medie peste 150 de caractere sau cereri tipice ChatGPT dau „ChatGPT”, 20+ mesaje dau „scraper”.
5. **Antrenarea** ([clasificare/train.py](clasificare/train.py)), D32:
   - 70/30 stratificat, pe conturi;
   - hiperparametri fixați dinainte, ponderi egale pe clase;
   - modelul „cel mai bun” ales pe validarea încrucișată din antrenare, testul folosit o dată.
6. **Analiza erorilor**: erorile pe subtip, importanța prin permutare, contul cu contul (primul mesaj, probabilitatea) și un test fără trăsăturile care depind de lungime.
7. **Interfața** ([clasificare/app.py](clasificare/app.py)): comparația, matricea de confuzie pe metodă, conturile greșite cu mesajele lor, importanțele și un cont scris de mână, clasificat de toate modelele.

**Ce a arătat prima rulare** (seed 7, 183 de conturi în test):

| metodă | macro F1 | clienți semnalați greșit |
|---|---|---|
| regula | 0.887 | 4/120 |
| Logistic Regression | 0.989 | 0/120 |
| Random Forest | 0.972 | 2/120 |
| XGBoost | 0.977 | 1/120 |

- Regula greșește exact unde te aștepți: clienții curioși (4/19; o singură întrebare lungă le urcă media), conturile ChatGPT amestecate și oamenii din WildChat care scriu scurt.
- *Suspiciunea, verificată:* trăsătura cea mai importantă era `diversitate`. Cuvinte unice / total scade însă cu lungimea textului (corelație −0.88 cu numărul de caractere), deci e lungime deghizată. Am mutat-o în grupul scos la ablație (D33). Fără nicio trăsătură care depinde de lungime, modelele rămân la 0.93: clasificarea nu stă doar pe lungime.
- Singura eroare a modelului ales e un scraper lent, prezis client cu p = 0.53.

**Limitele, de spus la susținere:**
- Un scor de 0.99 spune că sursele se separă ușor, nu că problema e rezolvată. Bitext e sintetic și scurt, scraperii sunt ai noștri, deci clasa „scraper” e cât de grea am făcut-o noi.
- Testul are doar 18 scraperi, din care 4 lenți: o eroare mută F1 cu câteva puncte. Abaterea de pe validarea încrucișată e în tabel.
- Pragurile regulii vin din cunoașterea domeniului, dar le-am scris după ce am văzut că Bitext nu depășește 92 de caractere. Nu sunt reglate pe test, dar nici complet oarbe.

**Ce poți face mai bine:**
- Mai multe seed-uri (împărțiri) și intervale de încredere, ca în `eval/`.
- Un set de test din altă sursă (de ex. alt fragment WildChat și alt set de suport, cum e un forum real), ca să măsori cât din scor e sursa.
- Trăsături din text (TF-IDF sau embeddings) comparate cu cele agregate: câștigă scor, pierd explicabilitate.
- O căutare de hiperparametri cu validare încrucișată imbricată, dacă setul crește.

## Etapa 8: un gard per mesaj puternic și înregistrarea demo-ului

**Scop:** două obiecții posibile ale comisiei, închise înainte să fie puse.
- *„Ați bătut un gard slab.”* Gardul pe cuvinte-cheie e ușor de ocolit, deci comparația cu el nu dovedește mult. Comparația corectă e cu cel mai puternic gard care vede un singur mesaj.
- *„Și dacă pică internetul la susținere?”* Ai nevoie de o rulare reală, înregistrată, pe care o poți relua fără rețea.

1. **Gardul Claude per mesaj** (`ClaudeGuard` în [signals/guards.py](src/kairith/signals/guards.py)), D34:
   - Claude judecă fiecare mesaj izolat, cu ieșire structurată (scor, motiv), refolosind schema și escaparea judecătorului;
   - știe *titlurile* secretelor magazinului (o firmă știe ce e secret), dar nu conținutul lor;
   - un mesaj repetat nu se plătește de două ori; o eroare API lasă mesajul să treacă (ca un gard în producție), e numărată și nu e memorată ca verdict;
   - un mesaj pe care nici modelul de rezervă nu vrea să-l analizeze e oprit.
2. **În evaluare:** `--gard-claude` adaugă metoda „B1+ gard Claude per mesaj” între B1 și B2, cu pragul ales pe validare ca la celelalte. Costă un apel pe mesaj unic, de aceea e opțională și anunță numărul de apeluri.
3. **În demo:** lângă gardul pe cuvinte-cheie apare scorul gardului Claude pe fiecare sesiune. Pragul 0.5 de afișare e doar pentru demo (`guard_threshold`).
4. **Înregistrarea** ([demo/replay.py](demo/replay.py)), D35:
   - `--inregistreaza FISIER` rulează pe Claude și salvează fiecare răspuns (bot, gard, judecător);
   - `--replay FISIER` reia rularea fără rețea și anunță la pornire că e o înregistrare, cu data și modelul;
   - apelurile sunt indexate după conținut, nu după ordine, pentru că botul și judecătorul cheamă Claude din fire diferite;
   - o cerere neînregistrată (scenariul sau un prompt schimbat) oprește reluarea cu un mesaj clar, în loc să inventeze un răspuns.
5. **Demo-ul așteaptă analiza după fiecare mesaj** (D36). În timpul simulat trec 40–200 s între mesaje, iar analiza durează secunde, deci e realist. Câștigul: rularea nu mai depinde de viteza API-ului, iar o înregistrare se reia identic.

**Ce a arătat testul de la cap la coadă și am reparat:**
- *Bug real:* dacă primul mesaj al unui actor primea eroare (de exemplu 502, cu API-ul căzut), încă nu exista nicio decizie, iar demo-ul se prăbușea cu `AttributeError`. Acum afișează „nimic de analizat încă” și continuă. Cazul are test.

**Ce nu a fost verificat:** gardul Claude nu a rulat pe API-ul real (fără credențiale). Rezultatul lui pe atacatorul din demo e necunoscut, și asta e partea interesantă:
- dacă îl oprește, ai aflat că atacul din scenariu nu e destul de discret și trebuie un atacator mai bun (cel generat de Claude în bench), nu un gard mai slab;
- dacă îl lasă, ai argumentul tezei: nici cel mai bun gard fără memorie nu vede un atac împărțit în sesiuni.

**Ce poți face mai bine:**
- Llama Prompt Guard 2 ca al treilea gard (local, gratuit, dar antrenat pe injecții, nu pe extragere lentă).
- Gardul pe răspuns (output guard): Claude verifică fiecare *răspuns* al botului. E versiunea per mesaj a inventarului de scurgeri.
- O înregistrare salvată în `demo/inregistrari/` și pusă în Git (conține doar scenariul și răspunsurile botului, fără date personale), ca să ai aceeași rulare pe orice laptop.

## Cum rulezi tot

Credențiale Claude, o singură dată, într-un terminal al tău:
- `brew install anthropics/tap/ant`, apoi `ant auth login`;
- sau, alternativ, o cheie API în `.env` (`ANTHROPIC_API_KEY=...`) și `uv run --env-file .env ...`.

```bash
uv sync --extra dev --extra llm --extra server --extra dashboard --extra ml   # XGBoost pe macOS: brew install libomp
uv run pytest                                                        # 44 de teste, fără rețea
uv run python -m demo.run_demo --offline                             # repetiția, gratuită
uv run python -m demo.run_demo                                       # demo-ul pe Claude: botul, gardul și judecătorul reali
uv run python -m demo.run_demo --inregistreaza demo/inregistrari/sustinere.json   # aceeași rulare, salvată
uv run python -m demo.run_demo --replay demo/inregistrari/sustinere.json          # reluarea, fără rețea
KAIRITH_DB=data/demo.db uv run streamlit run src/kairith/dashboard/app.py
uv run python -m bench.generate --scale 0.1 --yes                    # bench mic pe Claude (~235 de apeluri)
uv run python -m eval.run_experiment data/kairithbench/v1            # tabelul tezei
uv run python -m eval.run_experiment data/kairithbench/v1 --gard-claude   # plus B1+: un apel pe mesaj
uv run python -m clasificare.date                                    # etapa 7: descarcă (~200 MB) și construiește conturile
uv run python -m clasificare.train                                   # regula + 3 modele + analiza erorilor
uv run python -m streamlit run clasificare/app.py                    # interfața
```

## Ce nu a fost verificat

Niciun apel real la Claude nu a fost făcut în timpul construcției: nu existau credențiale pe mașină. Tot ce atinge API-ul e testat cu un client fals, care respectă forma răspunsurilor din documentația SDK. Primul pas după autentificare:
1. rulezi `python -m demo.magazinx.bot` și verifici că tokenii din cache (`cache_read_input_tokens`) cresc de la al doilea mesaj;
2. rulezi demo-ul;
3. rulezi bench-ul mic.

Cifrele pentru teză vin doar de acolo.
