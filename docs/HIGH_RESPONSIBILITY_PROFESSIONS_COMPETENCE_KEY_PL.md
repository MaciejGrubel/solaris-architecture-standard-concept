# Klucz Kompetencji w Zawodach Wysokiej Odpowiedzialności i Ochrona Miejsc Pracy (`v1.2.3`)

**Główny Architekt i Autor Osobisty:** **Maciej Grubel** (*Itamar Research Group*) • **Licencja tekstu:** `CC-BY-SA-4.0` *(dodatkowe zezwolenie na instancjonowanie etykiet `P1–P9` bez ShareAlike na danych własnych użytkownika — patrz `LICENSE` i `REUSE.toml`)*  
**Przewodnik bezkodowy (`PL / EN`):** [`EXECUTIVE_AND_PRACTITIONER_OVERVIEW_EN_PL.md`](EXECUTIVE_AND_PRACTITIONER_OVERVIEW_EN_PL.md) • **Interfejs systemowy (`Zero 1:1`):** [`../GOVERNANCE.md`](../GOVERNANCE.md)  
**Zakres sektorowy:** Medycyna kliniczna i nadzór nad bezpieczeństwem farmakoterapii, prawo transakcyjne (`M&A`) i procesowe, sądownictwo i obieg dowodowy (`PDF/A + eIDAS`), inżynieria bezpieczeństwa infrastruktury krytycznej, rewizja finansowa oraz poświadczona dokumentacja wielojurysdykcyjna.

> **Nota ustrojowa (`N = 1` / `HITL`):** Imienne wskazanie autora (**Maciej Grubel**) wynika z ontologicznej zasady człowieka w pętli (`HumanOverrideGate`, przeciw bezosobowym agregatom), przy jednoczesnym zawieszeniu domniemanego autorytetu jednostki na rzecz weryfikacji formalnej ([`solaris_axioms_v1_2.smt2`](../proofs/solaris_axioms_v1_2.smt2)) oraz prowadzeniu komunikacji wyłącznie przez system zapytań na GitHubie (brak korespondencji 1:1).

---

## 1. Diagnoza: Dlaczego surowe modele probabilistyczne zawodzą w profesjach zaufania publicznego

Współczesny rynek sztucznej inteligencji próbuje traktować pracę lekarza orzecznika, radcy prawnego, biegłego sądowego, głównego projektanta konstrukcji, biegłego rewidenta czy specjalisty poświadczającego dokumentację urzędową jak zwykłe generowanie ciągów tekstowych. Prowadzi to do dwóch zjawisk destrukcyjnych społecznie i gospodarczo:
1. **Wywłaszczenie kapitału poznawczego:** wieloletnie doświadczenie brzegowe specjalistów jest bezpłatnie zasysane do korpusów treningowych bez zachowania praw majątkowych i atrybucji.
2. **Asymetria odpowiedzialności prawnej:** model statystyczny generuje wynik z pozorną pewnością retoryczną przy zerowej zdolności ponoszenia odpowiedzialności cywilnej, karnej lub dyscyplinarnej.

---

## 2. Mechanizm Rozwiązania: Punkt Bifurkacji (`PreActionSafetyGate`) i Klucz Kompetencji (`SpecialistCompetencyKey`)

Architektura Solaris (zweryfikowana maszynowo w twierdzeniach `T1`, `T3` i `T5A` w [`proofs/solaris_z3_formal_verification.py`](../proofs/solaris_z3_formal_verification.py)) rozdziela strumień pracy na dwie ściśle odgraniczone strefy:

| Warstwa | Kto wykonuje pracę | Zasada działania i próg formalny |
| :--- | :--- | :--- |
| **Strefa Kompresji Tarcia (`P1–P3`)** | Wielomodelowy potok agentowy | Indeksowanie akt, wstępna weryfikacja spójności dat i kwot, kontrola formatów archiwalnych (`PDF/A`), przygotowanie wariantów roboczych w *Środowisku Walidacyjnym (`StagingGraph`)*. |
| **Bramka Ryzyka (`PreActionSafetyGate`)** | Deterministyczny strażnik `P4/P6` | Ilekroć szacowana pewność spada poniżej **`P = 0,98`** lub pojawia się wieloznaczność normatywna, kliniczna bądź techniczna, dalszy przebieg automatyczny jest **blokowany przez politykę bramki w zakodowanym modelu (`unsat` w `T5A`)** i przekierowywany do weryfikacji ludzkiej. |
| **Punkt Bifurkacji i Podpis (`P4 / P9`)** | Człowiek z **Kluczem Kompetencji** | Uprawniony specjalista rozstrzyga kolizję na podstawie własnego podgrafu precedensów, składa **kwalifikowany podpis elektroniczny (`QES`, art. 3 pkt 12 rozporządzenia eIDAS 910/2014)** jako osoba fizyczna (albo instytucja składa **kwalifikowaną pieczęć elektroniczną `QSeal`, art. 3 pkt 27**), parując go z **kwalifikowanym znacznikiem czasu (`QTimestamp`, art. 3 pkt 34)**. |

---

## 3. Sześć Sektorów Zastosowania Referencyjnego

1. **Badania kliniczne i dokumentacja regulacyjna (`EMA / FDA`):** wychwytywanie niejednoznaczności kryteriów włączenia pacjenta i interakcji lekowych przed złożeniem dokumentacji rejestracyjnej.
2. **Transakcje kapitałowe (`M&A`) i wielojurysdykcyjne umowy gospodarcze:** wykrywanie ukrytych zakleszczeń czasowo-zobowiązaniowych między klauzulami odpowiedzialności (`Scenariusz T5C`).
3. **Postępowanie sądowe i dowodowe:** bezwarunkowa wymagalność integralności `PDF/A` oraz kwalifikowanego znacznika czasu `eIDAS` niezależnie od presji operacyjnej (`Scenariusz T5B`).
4. **Inżynieria bezpieczeństwa i infrastruktura krytyczna:** kontrola zgodności norm technicznych i kart zmian projektowych pod kontrasygnatą uprawnionego projektanta.
5. **Audyt finansowy i sprawozdawczość regulacyjna:** lokalny skan *Zero-View* (`LAB-01`) bez wynoszenia tajemnicy przedsiębiorstwa poza stację roboczą audytora.
6. **Poświadczony obrót międzynarodowy i uwierzytelnianie dokumentów:** rozstrzyganie nieprzystawalności pojęć systemów prawnych (*common law* vs *civil law*) z kwalifikowanym podpisem osoby fizycznej (`QES`, art. 3 pkt 12 eIDAS) lub pieczęcią osoby prawnej (`QSeal`, art. 3 pkt 27 eIDAS).

---

## 4. Suwerenność Własnościowa

Zgodnie z [`LICENSE`](../LICENSE) i [`REUSE.toml`](../REUSE.toml), udostępniony tu kod i schematy objęte są licencją `Apache-2.0`, a proza `CC-BY-SA-4.0` z jawnym dodatkowym zezwoleniem na instancjonowanie etykiet `P1–P9` bez ShareAlike na danych użytkownika. Ochrona prawna prywatnych reguł i Klucza Kompetencji zależy od właściwego prawa (tajemnica przedsiębiorstwa, prawa do baz danych, umowy z pracodawcą i klientami).
