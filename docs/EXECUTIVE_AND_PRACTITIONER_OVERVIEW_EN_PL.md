# Non-Programmer Guide for Regulated Practitioners, Institutional Leaders & Boards / Przewodnik Bezkodowy dla Zawodów Regulowanych i Zarządów (`EN / PL`)

**Principal Architect & Author:** **Maciej Grubel** (*Itamar Research Group*) • **Version:** `v1.2.3`

---

## Część Polska (`PL`) — Dla Tłumaczy Przysięgłych, Sędziów, Radców Prawnych, Lekarzy, Audytorów i Właścicieli Firm

Ten przewodnik odpowiada wprost na trzy najczęstsze obawy specjalistów z 20–35-letnim doświadczeniem zawodowym, którzy nie są programistami i nie korzystają na co dzień z GitHuba ani wiersza poleceń:

### 1. Czy moje akta sądowe, medyczne lub firmowe są gdziekolwiek wysyłane?
**Nie — ani jeden bajt nie trafia do autora projektu ani do zewnętrznej grupy badawczej.**  
*Solaris* nie jest usługą internetową, do której wgrywa się dokumenty. Jest to jawny standard architektoniczny (jak projekt instalacji bezpieczeństwa budynku), który instytucja, kancelaria, sąd, szpital lub zespół IT uruchamia **wyłącznie na własnym komputerze lub we własnej, zamkniętej infrastrukturze**. Właśnie dlatego w pliku [`GOVERNANCE.md`](../GOVERNANCE.md) widnieje klauzula braku zobowiązań korespondencyjnych (*Null-Obligation Clause*): autor udostępnia bezpłatnie wzorzec techniczny, ale nigdy nie widzi, nie przechowuje i nie przetwarza Państwa dokumentów.

### 2. Czy specjalista zawodu zaufania publicznego musi znać programowanie?
**Nie.** Architektura rozdziela rolę inżynierii pod maską od roli **Specjalistycznego Klucza Kompetencji (`SpecialistCompetencyKey`, twierdzenie `T5A`)**:
- Automat wykonuje żmudną pracę przygotowawczą (porządkowanie spójności terminologicznej, wyszukiwanie precedensów, kontrola formatu `PDF/A` i kompletności załączników) wyłącznie w **odizolowanej strefie roboczej (`StagingGraph`)**, bez prawa samodzielnego wydania dokumentu.
- Ilekroć pojawia się niejednoznaczność merytoryczna lub prawna ($P < 0{,}98$), system ma matematyczny obowiązek **zatrzymać się** i przekazać decyzję na czytelnej tablicy decyzyjnej (`LAB-02`) uprawnionemu człowiekowi posiadającemu pieczęć i odpowiedzialność ustawową (tłumaczowi przysięgłemu, radcy prawnemu, lekarzowi specjaliście, biegłemu rewidentowi).
- Zamiast degradować eksperta do nisko opłacanego „korektora po sztucznej inteligencji”, architektura czyni jego **kwalifikowany podpis elektroniczny osoby fizycznej (`QES`, art. 3 pkt 12 eIDAS 910/2014)** — albo **kwalifikowaną pieczęć osoby prawnej (`QSeal`, art. 3 pkt 27)** — wraz z **kwalifikowanym znacznikiem czasu (`QTimestamp`, art. 3 pkt 34)** wyraźnym ogniwem odpowiedzialności w bramce wewnętrznej (`T5B`).

### 3. Kto jest właścicielem wypracowanej bazy wiedzy i czy licencja open-source jej nie „zaraża”?
**100% praw własności pozostaje w Państwa firmie lub kancelarii.** Licencja otwarta obejmuje wyłącznie udostępniony tu wzorzec oprogramowania i opis naukowy ([`LICENSE`](../LICENSE)). Graf wiedzy zbudowany na Państwa wieloletnim archiwum pozostaje w 100% Państwa tajemnicą przedsiębiorstwa i wyłączną własnością prywatną.

---

## English Section (`EN`) — For Regulated Professionals, Judicial/Clinical Officers, Institutional Deans & Mid-Cap Boards

### 1. Zero Data Custody: Nothing Leaves Your Infrastructure
**Solaris is not a cloud SaaS product and accepts zero user uploads.** Neither **Maciej Grubel** nor **Itamar Research Group** operates external servers for adopter data. Every component runs locally within your own institution's environment:
- **`LAB-01` (`Zero-View` Auto-Inventory):** Scans legacy archives locally using only the Python standard library (`0` outbound network packets), producing structural hygiene diagnostics without exposing raw files or credentials to external AI training corpora.
- **Why the *Null-Obligation Clause* Exists (`GOVERNANCE.md`):** Because we never touch, host, or custody your files, operational liability and deployment governance reside strictly with your own organization and its appointed IT/compliance officers.

### 2. How a Non-Programmer Uses the Specialist Competence Key (`T1`, `T3`, `T5A`)
A 60-year-old sworn translator, appellate counsel, clinical investigator, or statutory auditor never needs to write code or use a terminal:
1. Automated agents prepare drafts, cross-check terminology, and flag conflicts inside a quarantined staging layer (`StagingGraph`, `approved_by_hitl = false`).
2. Whenever normative, clinical, or legal certainty falls below $P = 0.98$ (`T5A`), autonomous issuance is blocked by the configured threshold rule (`unsat` in `SMT/Z3`).
3. The human specialist reviews the structured case on a clean projected decision board (`LAB-02`) and applies their accountable professional sign-off (**qualified electronic signature `QES` for a natural person under eIDAS Art. 3(12)**, or **qualified electronic seal `QSeal` for a legal entity under Art. 3(27)**, paired with a **qualified time stamp `QTimestamp`, Art. 3(34)**). *Note: `T5B` models an internal repository admissibility gate, not statutory court admissibility law.*

### 3. Clean Dual-License Separation (`Apache-2.0 AND CC-BY-SA-4.0`)
Under [`LICENSE`](../LICENSE) and [`REUSE.toml`](../REUSE.toml), `CC-BY-SA-4.0` applies strictly to narrative prose, and an explicit Additional Permission clarifies that instantiating `P1–P9` structural labels in private domain graphs does not trigger ShareAlike on your organization's own data. Actual legal title depends on applicable law and contracts.

### 4. Institutional Engagement Without Cold Emails
- **Technical evaluation (`0 EUR`, 24/7):** Hand this repository to your technical lead or institutional AI auditor (**Track I**).
- **University, Hospital, Chamber, or Research-Park Collaboration (`0 EUR`):** Open Issue Template **[`04_seminar_proposal.yml`](../.github/ISSUE_TEMPLATE/04_seminar_proposal.yml)** (`[SEMINAR-PROPOSAL]`, 30-day review target) per [`GOVERNANCE.md`](../GOVERNANCE.md).
