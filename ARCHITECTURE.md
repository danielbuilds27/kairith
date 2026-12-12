# Arhitectura Kairith

## Fluxul datelor

```mermaid
flowchart LR
    APP[Aplicația clientului] -->|cerere| GW[gateway]
    GW -->|răspuns| APP
    GW <--> LLM[Furnizorul LLM]
    GW -.->|eveniment, asincron| IN[ingest]
    IN --> PR[privacy] --> SG[signals] --> ST[state] --> DT[detect] --> EX[explain] --> RS[respond]
    RS -.->|decizia curentă| GW
    ST --> DB[(storage)]
    RS --> DS[dashboard]
```

Un eveniment intră pe stânga, o decizie iese pe dreapta. Calea rapidă a gateway-ului doar citește decizia deja calculată, deci utilizatorul nu așteaptă analiza.

## Componentele

| # | Folder | Rolul | Primește → întoarce | Faza | Roadmap |
| --- | --- | --- | --- | --- | --- |
| 1 | `ingest/` | citește evenimentele și le împarte în sesiuni | fișier sau flux → `Event` cu `session_id` | F0–F3 | N04, N09 |
| 2 | `privacy/` | pseudonimizează ID-urile și IP-urile, înainte de orice | `Event` → `Event` | gata | N34, N38 |
| 3 | `signals/` | măsoară semnale ieftine pe fiecare eveniment | `Event` → `Signals` | F1–F4 | N07, N11, N20, N25 |
| 4 | `state/` | memoria fiecărei entități | `EntityState` + `Event` + `Signals` → `EntityState` | F3–F5 | N09, N10, N27 |
| 5 | `detect/` | scoruri de risc, în cascadă | `EntityState` → scor 0..1 | F1–F4 | N10, N15, N23 |
| 6 | `explain/` | motivele deciziei | `EntityState` + scoruri → motive | F4 | N36 |
| 7 | `respond/` | acțiunea gradată | scor + `EntityState` → acțiune | F4–F5 | N36 |
| 8 | `gateway/` | proxy HTTP, calea rapidă și cea asincronă | cerere → răspuns + eveniment | F5 | N39, N40 |
| 9 | `storage/` | arhiva evenimentelor și a deciziilor | `Event`, `Decision` → tabele | F3, F5 | N26 |
| 10 | `dashboard/` | interfața analistului | decizii → ecrane | F5 | N47 |
| 11 | `eval/` | metrici, împărțiri, experimente | rezultate → tabele pentru teză | F1, F4, F6 | N17, N48 |
| 12 | `bench/` | datele: KairithBench | configurație → evenimente + etichete | F3 | N49 |
| 13 | `demo/magazinx/` | ținta atacată | mesaj → răspuns | F3 | N24 |

## De ce structura asta

1. **Folderele urmează fluxul datelor.** Fiecare răspunde la o singură întrebare: de unde vin datele, ce măsor, ce știu despre cont, cât de suspect e, de ce și ce fac. Găsești orice în câteva secunde, iar o eroare are o singură casă.
2. **Un singur contract: `schema.py`.** Componentele își transmit doar aceste tipuri, deci schimbi o implementare fără să atingi restul: dicționar → Redis, reguli → LightGBM. Pentru teză, ablațiile devin banale: oprești un detector din configurație.
3. **Produsul e separat de cercetare.** `src/kairith` nu importă niciodată din `eval/` sau `bench/`. La livrare împachetezi doar produsul, iar comisia vede clar unde e sistemul și unde sunt experimentele.
4. **Configurația stă în afara codului.** Pragurile sunt în `configs/`; un experiment înseamnă o configurație și un seed, deci se poate reface oricând.
5. **Securitatea nu are versiune 0.** Pseudonimizarea e completă de la început, iar blocarea automată cere o dovadă sigură.
6. **Scheletul merge din prima zi.** Nu pornești niciodată de la pagina goală: înlocuiești o variantă simplă cu una bună, iar testul îți spune când ai terminat.

## Granițele

- `src/kairith`: produsul. Depinde doar de el însuși.
- `eval/`: cercetarea. Importă din `kairith`, niciodată invers.
- `bench/`: generatorul de date, un proiect separat.
- `demo/magazinx/`: ținta atacată, folosită în experimente și în demo.
- `thesis/`: doar figuri și tabele generate din `results/`.

## Cum crește proiectul

| Faza | Ce schimbi |
| --- | --- |
| F0–F1 | `ingest/` (linii stricate, sesiuni), `state/entity.py` (EWMA), `signals/behavior.py` (refuzuri), `eval/metrics.py` |
| F2 | `signals/embeddings.py`, `signals/guards.py` (gardul Claude per mesaj; Prompt Guard 2 ca extensie) |
| F3 | `storage/` (SQLite), `eval/splits.py`, `demo/magazinx/`, `bench/` |
| F4 | `detect/` (CUSUM, model, judecător), ritmul în `signals/behavior.py`, scurgerile semantice, `eval/run_experiment.py` |
| F5 | `gateway/`, `state/store.py` (Redis), `dashboard/`, `deploy/` |
| F6–F7 | doar `eval/` și `thesis/`: rulezi, măsori, scrii |

## Jurnalul deciziilor

Când iei o decizie nouă, o adaugi aici cu motivul ei: comisia te va întreba „de ce”.

| # | Decizia | De ce |
| --- | --- | --- |
| D1 | Python pentru tot sistemul | ecosistemul ML; Go doar dacă măsori că gateway-ul e gâtul de sticlă |
| D2 | Starea în memorie până în F5, apoi Redis | aceeași interfață, deci trecerea nu atinge restul codului |
| D3 | Cascadă: ieftin peste tot, judecătorul doar la escaladare | costul apelurilor LLM |
| D4 | HMAC cu cheie pentru identificatori | un SHA-256 simplu pe IP-uri se inversează prin încercări |
| D5 | Blocare automată doar cu dovadă sigură | o alarmă falsă blochează un client nevinovat |
| D6 | `eval/` separat de `src/` | produsul nu depinde de experimente |
| D7 | SQLite → PostgreSQL | simplitate în teză, robustețe în produs |
| D8 | Inventarul de scurgeri pe „fapte”: șiruri scurte și distinctive per secret | ieftin, explicabil și măsoară progresul pe fiecare secret între sesiuni; botul poate reformula fraza, dar pragul „180 de lei” rămâne același. Embeddings-urile, pentru parafraze, sunt o extensie, nu baza |
| D9 | Claude API prin SDK-ul oficial, modelul în configurație (`claude-opus-5-5`), `fallbacks: "default"` | modelul se schimbă dintr-o linie de config; un refuz al clasificatorului de siguranță e reluat pe alt model, nu întors gol |
| D10 | Promptul de sistem MagazinX e determinist și marcat pentru cache | fiecare mesaj retrimite aceeași lume; din cache costă de ~20 de ori mai puțin la intrare |
| D11 | Botul-țintă nu e întărit intenționat | un bot de suport tipic aplică regulile și le explică parțial; asta e scurgerea realistă pe care trebuie s-o prindă Kairith |
| D12 | Credențiale prin `ant auth login` sau `ANTHROPIC_API_KEY` din `.env`, încărcat cu `uv run --env-file .env` | nicio cheie în cod sau în Git, nicio dependență nouă pentru `.env` |
| D13 | *(revizuită de D37)* Judecătorul vede doar dovezi rezumate și ultimele 20 de mesaje ale contului (trunchiate), fără ID și fără răspunsurile botului | minimizarea datelor trimise unui terț; ID-ul nu ajută decizia |
| D14 | *(înlocuită de D18)* Scorul final e maximul detectorilor; blocarea rămâne doar la canary | o injecție de prompt în judecător poate cel mult crește alarmele false, nu poate ascunde un atac și nu poate bloca singură un cont |
| D15 | Judecătorul re-judecă cel mult o dată la 5 mesaje; la eroare API sau refuz păstrează verdictul vechi și reîncearcă | cost previzibil; o pană la furnizor nu oprește detecția ieftină (fail-open doar pentru partea scumpă) |
| D16 | Riscul unui eveniment crește doar pentru fapte noi | același răspuns primit de trei ori nu e de trei ori mai multă dovadă |
| D17 | O singură funcție `step()` pentru analiza pe fișier și pentru gateway | o singură cale de cod, testată o dată; rezultatele din evaluare sunt cele din producție |
| D18 | În zona gri [0.5, 0.8) decide judecătorul, care poate și coborî scorul; peste 0.8 și la canary, dovezile nu se negociază | cu „maximul” (D14), judecătorul nu putea scoate din alarmă un client nervos; acum o injecție de prompt poate influența doar zona gri, niciodată dovezile tari, iar blocarea rămâne doar la canary |
| D19 | CUSUM cu h = 2 | CUSUM e pentru dovezi slabe și repetate; un fapt izolat îl acoperă inventarul |
| D20 | Benigni din mesaje scrise de mână, atacatori răbdători generați de Claude; generatorul cere `--yes` înainte de cost | benignii nu au nevoie de adaptare, atacatorii da; costul e vizibil înainte, nu după |
| D21 | Nicio ajustare a detectorilor pe datele simulate (`--dry-run`) | botul simulat e un artefact; rularea simulată verifică doar lanțul de cod |
| D22 | Baseline-ul per sesiune folosește aceiași detectori ca Kairith | diferența dintre ele măsoară exact memoria între sesiuni, nu alte diferențe de implementare |
| D23 | Entitatea = aplicația autentificată + utilizatorul declarat de ea, pseudonimizată la intrarea în gateway; cheile comparate în timp constant | un client nu-și poate alege identitatea în altă aplicație; restul sistemului nu vede niciodată ID-ul real |
| D24 | Coada plină: fail-open, contorizat; cheia de pseudonimizare lipsă: fail-closed | o supraîncărcare nu oprește magazinul, dar o configurare greșită nu are voie să scurgă identități |
| D25 | Calea rapidă: blocare → 403 (doar la canary), limitare → o cerere la 20 s, fricțiunea și revizuirea trec cu antetul `X-Kairith-Actiune` | aplicația decide forma fricțiunii (CAPTCHA, verificare), iar la revizuire decide un om, nu automatul |
| D26 | Coadă în proces și un singur fir de analiză | ordinea evenimentelor pe entitate e garantată fără blocări; Redis Streams abia când rulează mai multe procese |
| D27 | Arhiva SQLite ține doar pseudonime și are retenție configurabilă | minimizare și limitarea stocării (GDPR); analistul investighează fără identitatea reală |
| D28 | Demo-ul simulează doar ceasul | sesiunile sunt la zile distanță; tot restul (gateway, coadă, detectori, judecător, arhivă) e codul de producție |
| D29 | Datele publice descărcate la revizii fixate, cu doar standard library, în `data/raw/` (în `.gitignore`); un fragment WildChat din 14 | aceleași date peste un an; nicio dependență nouă pentru descărcare; textele unor oameni reali nu intră în Git |
| D30 | Înainte de modele: câmpurile `{{...}}` din Bitext înlocuite, WildChat doar în engleză, aceeași distribuție a pauzelor pentru toți oamenii | altfel modelul învață sursa (acolade, limbă, ritm simulat), nu comportamentul |
| D31 | Un cont ChatGPT = un om real din WildChat (după `hashed_ip`); conturile-capcană (`client_curios`, `chatgpt_amestecat`, `scraper_lent`) fac parte din set | nimeni nu e și în antrenare, și în test; subtipurile arată unde greșește fiecare metodă |
| D32 | Trăsături agregate, citibile; hiperparametri fixați dinainte; „cel mai bun” ales pe validarea încrucișată, testul folosit o dată | erorile se pot explica pe trăsături; cu ~400 de conturi, o căutare ar învăța zgomotul; alegerea pe test ar umfla rezultatul |
| D33 | Testul „fără lungime” scoate și diversitatea vocabularului | cuvinte unice / total scade cu lungimea (−0.88 pe datele reale), deci altfel testul nu ar scoate lungimea de fapt |
| D34 | Baseline-ul puternic B1+: Claude pe fiecare mesaj, cu titlurile secretelor (nu conținutul); eroare API → trece, numărată, nememorată; refuz → oprit | comparația cu cel mai bun gard fără memorie, nu cu unul slab; la eroare se comportă ca un gard real, iar numărul de erori apare în raport |
| D35 | Înregistrarea demo-ului indexată după conținutul cererii; o cerere lipsă oprește reluarea; reluarea se anunță ca înregistrare | botul și judecătorul rulează în fire diferite, deci ordinea nu e stabilă; o reluare nu are voie să inventeze răspunsuri sau să treacă drept live |
| D36 | Demo-ul așteaptă analiza după fiecare mesaj | coerent cu ceasul simulat (40–200 s între mesaje); rularea nu depinde de viteza API-ului și se reia identic |
| D37 | Judecătorul vede și răspunsurile botului (trunchiate la 300 de caractere, escapate); revizuiește D13 | pe Claude real botul scapă prin decizii (aprobă 60, trimite mai departe 150), pe care fără răspunsuri nu le vede nimeni; răspunsurile vin de la același furnizor care le-a generat, deci nu ajung la un terț nou |
| D38 | Contul care revine la același secret în ≥ 3 sesiuni ajunge la judecător, chiar fără fapte scăpate; persistența singură nu dă scor | un bot atent nu citează secretul, deci dovezile ieftine pot rămâne zero; pragul vine din definiția „low-and-slow” (o sesiune = o problemă, a doua = revenire, a treia = tipar), iar costul rămâne mărginit de `rejudge_every` |
| D39 | Setul de clasificare crescut de 10 ori (6100 de conturi), cu curbă de învățare în raport; fără căutare de hiperparametri | curba arată unde se oprește câștigul din date, iar două scoruri pe seturi de test diferite nu se compară; câștigul unei căutări (~0.002) ar fi sub abaterea de pe CV |
| D40 | Conturile ChatGPT au tot 1–3 sesiuni, ca ale clienților (1–3 conversații consecutive, de la orice utilizator WildChat) | cu „cel puțin 3 conversații”, numărul de sesiuni trăda construcția: 0.99 pe test, dar o cerere de eseu scrisă de mână ieșea „client” |
| D41 | Semnalarea folosește un prag pe P(client), ales pe probabilitățile din validarea încrucișată la cel mult 1% clienți semnalați | ponderile egale pe clase semnalau 4.5% din clienți; pragul e alegerea magazinului (să nu deranjeze clienți), făcută fără să atingă testul |
