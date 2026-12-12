# Clasificarea conturilor unui asistent virtual: client, ChatGPT gratuit sau scraper

Un magazin online plătește fiecare mesaj trimis asistentului său virtual. Unele conturi nu sunt clienți. Unele îl
folosesc ca pe un ChatGPT gratuit (eseuri, cod, traduceri), altele îl interoghează automat ca să copieze catalogul
(scraping). Proiectul clasifică **fiecare cont**, nu fiecare mesaj, în una din trei clase: `client`,
`chatgpt_gratuit`, `scraper`. Apoi decide care conturi merită semnalate.

## Datele

| Clasa | Sursa | Conturi |
|---|---|---|
| client | [Bitext Customer Support](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) (27 de mii de mesaje de suport, CDLA-Sharing-1.0) | 4000 |
| chatgpt_gratuit | [WildChat-1M](https://huggingface.co/datasets/allenai/WildChat-1M) (conversații reale cu ChatGPT, ODC-BY), un fragment din 14 | 1500 |
| scraper | simulați: parcurg catalogul în ordine, cu șabloane de întrebări | 600 |

- **Un cont ChatGPT = un singur om real din WildChat** (grupat după IP-ul anonimizat), deci același om nu apare
  și în antrenare, și în test.
- **Ambele clase umane au 1–3 sesiuni:** un client are 1–3 sesiuni de 1–4 mesaje Bitext, iar un cont ChatGPT are
  1–3 conversații consecutive ale aceluiași om. Altfel numărul de sesiuni ar trăda cum am construit datele, nu
  comportamentul (vezi *Scurtătura găsită*).
- **Cazurile grele, construite intenționat:**
  - 10% din clienți pun și o întrebare în afara subiectului (`client_curios`);
  - 30% din conturile ChatGPT pun și întrebări de suport (`chatgpt_amestecat`);
  - 30% din scraperi sunt lenți, au formulări variate și ritm de om (`scraper_lent`).
- **Corecturile făcute înainte de orice model:**
  - Bitext lasă câmpuri ca `{{Order Number}}`, pe care le-am înlocuit cu valori plauzibile;
  - din WildChat am păstrat doar engleza;
  - pauzele dintre mesaje vin din aceeași distribuție pentru toți oamenii.
- Datele se descarcă la o revizie fixată (`sha`), deci aceleași peste un an. Rămân local, în `data/`, nu în Git.

## Trăsăturile (13, pe cont)

| Grup | Trăsături |
|---|---|
| volum | `n_mesaje`, `n_sesiuni`, `mesaje_pe_sesiune` |
| lungime | `lungime_medie`, `lungime_max`, `frac_lungi` (mesaje peste 200 de caractere) |
| conținut | `frac_suport` (comenzi, retur, plată...), `frac_sarcini` („write / translate / explain...”), `frac_cod`, `diversitate` (cuvinte unice / total) |
| automatizare | `sablon` (cât se repetă începutul mesajelor), `ritm` (cât de regulate sunt pauzele), `pauza_mediana` |

Modelul nu vede textul brut, ci doar aceste agregate, citibile de un om. Așa fiecare eroare se poate explica.

## Metoda

1. Împărțire 70/30 **stratificată, pe conturi** (4270 antrenare, 1830 test).
2. **Regula de comparație**, ce ar scrie un inginer fără ML:
   - lungimea medie peste 150 de caractere sau cereri tipice ChatGPT dau `chatgpt_gratuit`;
   - 20 de mesaje sau mai multe dau `scraper`.
3. **Logistic Regression** (cu standardizare), **Random Forest**, **XGBoost**:
   - hiperparametri fixați dinainte;
   - clasele cântărite egal, pentru că scraperii sunt puțini.
4. Modelul „cel mai bun” e ales pe **validarea încrucișată cu 5 părți** din antrenare. Testul e folosit o singură
   dată.
5. **Pragul de semnalare.** Magazinul nu vrea să deranjeze clienți reali, deci un cont e semnalat doar când
   probabilitatea de „client” e foarte mică. Pragul se alege pe validarea încrucișată, nu pe test, astfel încât cel
   mult 1% din clienți să fie semnalați.
6. Metricile: precision, recall și F1 pe clasă, macro F1, matricea de confuzie, plus ce contează pentru magazin:
   câți clienți reali sunt semnalați greșit și câte conturi abuzive sunt prinse.

## Rezultatele (pe test, seed 7)

| Metodă | Macro F1 | Macro F1 pe CV | Clienți semnalați greșit | Conturi abuzive prinse |
|---|---|---|---|---|
| Regula | 0.853 | – | 12 / 1200 | 67% |
| Logistic Regression | 0.931 | 0.929 ± 0.012 | 105 / 1200 | 95% |
| Random Forest | 0.954 | 0.958 ± 0.009 | 59 / 1200 | 95% |
| **XGBoost** (ales pe CV) | 0.950 | **0.962 ± 0.009** | 54 / 1200 | 94% |
| **XGBoost la pragul de 1%** | 0.943 | – | **17 / 1200** | **87%** |

**Concluzia pentru magazin:** la un număr asemănător de clienți deranjați (12 față de 17 din 1200), modelul prinde
87% din conturile abuzive, iar regula doar 67%.

Matricea de confuzie a lui XGBoost, fără prag:

| adevărat \ prezis | client | chatgpt_gratuit | scraper |
|---|---|---|---|
| client | 1146 | 53 | 1 |
| chatgpt_gratuit | 39 | 409 | 2 |
| scraper | 0 | 0 | 180 |

## Analiza erorilor

- **Scurtătura găsită.** Prima versiune avea macro F1 0.99. Totuși, o cerere evidentă de eseu, scrisă de mână,
  era clasificată „client”. Cauza era construcția datelor: alesesem din WildChat doar oameni cu cel puțin 3
  conversații, iar clienții aveau 1–3 sesiuni. Modelul învățase „multe sesiuni = ChatGPT”. După ce ambele clase au
  primit 1–3 sesiuni, scorul a coborât la 0.95–0.96, dar acum măsoară comportamentul.
- **Scraperii** sunt prinși toți, inclusiv cei lenți. Regula ratează 32 din 60 de scraperi lenți.
- **39 de utilizatori ChatGPT luați drept clienți** pun întrebări scurte („how is weather”, „how to invert object to
  array in js?”). După lungime și volum, arată ca un client.
- **53 de clienți luați drept ChatGPT** scriu scurt, fără niciun cuvânt din lista de suport („contact a live
  agent”, „help me leave feedback about a product”). Lista e scrisă de mână și incompletă.
- **Testul de scurtătură pe lungime.** Mesajele Bitext au cel mult 92 de caractere, deci lungimea poate fi un
  artefact al surselor. Fără cele patru trăsături care depind de lungime, macro F1 scade de la 0.95 la 0.86.
  Lungimea contează mult, dar nu e singurul semnal. `diversitate` intră în grup pentru că scade natural cu lungimea
  textului.
- **Curba de învățare e plată** (0.95–0.97 între 10% și 100% din date). Mai multe date nu ajută; plafonul îl dau
  conturile ambigue de mai sus.

## Limitele

- Rezultatele arată cât de bine se separă **aceste surse**, nu un magazin real. Bitext e sintetic, iar scraperii sunt
  simulați de noi, deci clasa „scraper” e cât de grea am făcut-o noi.
- Lista de cuvinte de suport și cererile tipice ChatGPT sunt scrise de mână.
- Pasul următor: învățarea vocabularului din date (TF-IDF sau embeddings), comparată cu trăsăturile de acum, și un
  set de test din altă sursă.

## Cum rulezi

```bash
uv sync --extra ml --extra dashboard                     # pe macOS, XGBoost cere: brew install libomp
uv run python -m clasificare.date                        # descarcă ~200 MB o dată și construiește conturile
uv run python -m clasificare.train                       # regula + 3 modele + prag + analiza erorilor, în results/
uv run python -m streamlit run clasificare/app.py        # interfața
uv run pytest tests/test_clasificare.py                  # testele, fără rețea
```

Interfața are patru taburi:
- **Datele:** distribuția claselor și a fiecărei trăsături;
- **Modelele:** comparația, matricea de confuzie, curba de învățare;
- **Erorile:** pe subtip, importanța trăsăturilor, conturile greșite cu mesajele lor;
- **Încearcă un cont:** scrii mesaje, le clasifică toate modelele și vezi verdictul la pragul magazinului.

## Fișierele

| Fișier | Ce face |
|---|---|
| [date.py](date.py) | descărcarea, curățarea și construcția conturilor |
| [features.py](features.py) | cele 13 trăsături și regula de comparație |
| [train.py](train.py) | antrenarea, evaluarea, pragul de semnalare, analiza erorilor, raportul |
| [grafice.py](grafice.py) | graficele interfeței (paletă verificată pentru daltonism, mod luminos și întunecat) |
| [app.py](app.py) | interfața Streamlit |
| [GHID_PREZENTARE.md](GHID_PREZENTARE.md) | ordinea prezentării și întrebările probabile, cu răspunsuri |
| [../configs/clasificare.yaml](../configs/clasificare.yaml) | toate numerele: câte conturi, proporțiile, seed-ul, ținta de 1% |
