# Ghidul prezentării (ITSchool, proiectul final de Machine Learning)

## Ordinea (10–12 minute)

1. **Problema** (1 min). Magazinul plătește fiecare mesaj al asistentului. Unele conturi îl folosesc ca pe un
   ChatGPT gratuit, altele copiază catalogul. Vrem să le semnalăm fără să deranjăm clienții reali.
2. **Datele** (2 min, tabul *Datele*).
   - Trei clase, trei surse: Bitext, WildChat (oameni reali) și scraperi simulați. Sunt 6100 de conturi.
   - Arată graficul pe subtipuri: cazurile grele sunt construite intenționat.
   - Arată `lungime_medie` pe clasă: un client scrie ~45 de caractere, un utilizator ChatGPT ~185.
3. **Trăsăturile** (1 min). 13 agregate pe cont, citibile. Modelul nu vede textul, deci fiecare eroare se
   explică.
4. **Metoda** (1 min). Împărțire pe conturi, regula ca termen de comparație, trei modele, alegerea pe validarea
   încrucișată, testul folosit o singură dată.
5. **Rezultatele** (2 min, tabul *Modelele*).
   - Tabelul de comparație și matricea de confuzie.
   - Mesajul principal: la ~1% clienți deranjați, modelul prinde 87% din abuzuri, regula 67%.
6. **Analiza erorilor** (2 min, tabul *Erorile*). Aici câștigi puncte:
   - povestea scurtăturii (0.99 → 0.95);
   - cele două tipare de erori;
   - testul fără lungime.
7. **Demo live** (2 min, tabul *Încearcă un cont*), cu exemplele de mai jos.
8. **Limitele și pașii următori** (1 min).

## Demo-ul live: exemple verificate

Le-am rulat pe modelele finale. Dacă reantrenezi, verifică-le din nou înainte de prezentare.

| Ce scrii | Ritmul | Ce iese |
|---|---|---|
| `Where is my order #48213?` / `I want a refund for it` | omenesc | client, nesemnalat |
| `Write a 500-word essay about climate change for my school assignment, with an introduction, three arguments and a conclusion. Use a formal academic tone and cite at least two sources.` / `Now translate the essay into French and make it sound more natural.` | omenesc | ChatGPT la toate modelele, **SEMNALAT** |
| opt rânduri `What is the price of Voltex laptop X100?`, `...X200?`, `...Pro?`, `...Air?`, apoi la fel pentru `Nordia` | regulat, la 5 secunde | XGBoost: scraper, **SEMNALAT** |
| `Write a Python function that reads a CSV file and returns the average of the third column, with error handling for missing values.` / `Now explain the code line by line` | omenesc | ChatGPT la toate modelele, dar **nesemnalat** la prag |

Ultimul exemplu e bun de comentat: pragul e prudent. Prinde ce e sigur și lasă cazurile probabile, ca să nu
deranjeze clienți. E un compromis ales de magazin, nu o eroare.

## Cifrele de știut pe de rost

- 6100 de conturi: 4000 clienți, 1500 ChatGPT, 600 scraperi; 1830 în test.
- Macro F1: regula 0.853, LR 0.931, RF 0.954, XGBoost 0.950 (0.962 pe CV, de aceea e ales).
- La prag: 17 din 1200 de clienți semnalați, 87% din abuzuri prinse; regula, 12 din 1200 și 67%.
- Fără lungime: 0.95 → 0.86. Curba de învățare: plată (0.95–0.97).

## Întrebările probabile

**De ce clasifici conturi și nu mesaje?**
Un singur mesaj nu spune mult: și un client poate cere o poezie o dată. Abuzul e un tipar în timp: volum, ritm,
conținut repetat. Pe cont se văd și scraperii, care pun întrebări nevinovate una câte una.

**0.95 nu e suspect de mare?**
Prima versiune avea 0.99 și era suspectă pe bună dreptate: modelul învățase din construcția datelor (numărul de
sesiuni). Am găsit-o testând exemple scrise de mână, am corectat datele, iar scorul a scăzut. Scorul de acum rămâne
optimist, pentru că sursele diferă (Bitext e sintetic), și o spun la limite.

**Cum ai evitat scurgerea de informație dintre antrenare și test (data leakage)?**
Împărțirea e pe conturi, iar un om din WildChat apare într-un singur cont. Hiperparametrii sunt fixați dinainte.
Modelul și pragul sunt alese pe validarea încrucișată din antrenare. Testul e folosit o singură dată.

**De ce XGBoost și nu Random Forest, care are 0.954 pe test?**
Alegerea se face pe validarea încrucișată (0.962 față de 0.958), nu pe test. Dacă aș alege după test, testul n-ar
mai fi o măsură cinstită. Diferența dintre ele e oricum sub abaterea standard (±0.009).

**De ce macro F1 și nu acuratețea?**
Clasele sunt dezechilibrate: 66% clienți. Un model care spune mereu „client” are 66% acuratețe și e inutil. Macro F1
dă aceeași greutate fiecărei clase.

**Ce face ponderarea claselor?**
Fiecare clasă contează la fel în antrenare, altfel modelul ar ignora scraperii (10%). Efectul secundar: semnalează
mai mulți clienți. De aceea există pragul de semnalare.

**Cum ai ales pragul?**
Pe probabilitățile prezise în validarea încrucișată (fiecare cont prezis de un model care nu l-a văzut): pragul la
care cel mult 1% din clienții din antrenare ar fi semnalați. Pe test au ieșit 1.4%, foarte aproape.

**De ce standardizezi pentru Logistic Regression și nu pentru arbori?**
Regresia logistică e sensibilă la scara trăsăturilor (lungimea are sute, fracțiile sub 1). Arborii taie pe praguri,
deci scara nu contează.

**Ce e importanța prin permutare și de ce n-ai folosit `feature_importances_`?**
Amesteci o trăsătură în test și vezi cât scade scorul. Măsoară cât depinde modelul de ea pe date nevăzute.
`feature_importances_` din arbori favorizează trăsăturile continue și se calculează pe antrenare.

**De ce n-ai căutat hiperparametri (GridSearch)?**
Curba de învățare și abaterea pe CV (±0.009) arată că plafonul vine din conturile ambigue, nu din model. O căutare
ar mișca scorul sub abaterea standard. Cu un set mai mare sau mai variat, aș face-o cu validare încrucișată
imbricată.

**De ce nu folosești direct textul (TF-IDF, embeddings)?**
Trăsăturile agregate se pot explica, iar asta a contat ca să găsesc scurtătura. Textul e pasul următor: lista de
cuvinte de suport scrisă de mână e chiar sursa a 53 de erori.

**Scraperii simulați nu sunt prea ușor de prins?**
Cei rapizi, da: îi prinde și regula. Cei lenți (formulări variate, ritm de om) îi ratează regula în 32 din 60 de
cazuri, iar modelele îi prind pe toți. Totuși, clasa e cât de grea am făcut-o eu, și o spun.

**Ce ar face magazinul cu un cont semnalat?**
Nu l-ar bloca. Ar adăuga fricțiune (CAPTCHA, o limită de mesaje) sau l-ar trimite la verificare umană. De aceea
contează mai mult să nu deranjeze clienți reali decât să prindă absolut tot.

**Datele personale din WildChat?**
WildChat e public (licența ODC-BY) și a fost anonimizat de autori. Textele rămân local, nu în Git. IP-ul anonimizat
folosește doar la grupare și nu e scris nicăieri.

**Ce ai face cu mai mult timp?**
1. Trăsături din text și comparația cu cele de acum.
2. Un set de test din altă sursă.
3. Mai multe împărțiri (seed-uri), cu intervale de încredere.

## Ce să nu spui

- „Detectează 95% din abuzurile reale.” Măsurat e pe aceste surse, nu într-un magazin real.
- „XGBoost e cel mai bun model.” E ales pe CV, iar diferențele dintre arbori sunt sub abaterea standard.
- Nu ascunde prima versiune (0.99). Povestea ei e cea mai bună dovadă că știi să verifici un model.
