# Standard Architektury Solaris (`P9 → P1`, `v1.2.3`)

**Otwarta propozycja metodologiczna i formalna dla współpracy naukowej opartej na grafach wiedzy, dwusolwerowej weryfikacji deontycznej (`SMT-LIB v2.6`: `Z3` + `cvc5`), higienie *Zero-View* oraz Specjalistycznych Kluczach Kompetencji**

> **Języki i ścieżki wejścia:** **Polski (`README.pl.md`)** • **English ([`README.md`](README.md))** • **简体中文 ([`docs/DIALOGUE_DEONTIC_LOGIC_AND_INSTITUTIONAL_ECONOMICS_ZH_CN.md`](docs/DIALOGUE_DEONTIC_LOGIC_AND_INSTITUTIONAL_ECONOMICS_ZH_CN.md))** • **Przewodnik bezkodowy ([`PL / EN`](docs/EXECUTIVE_AND_PRACTITIONER_OVERVIEW_EN_PL.md))**  
> **Główny Architekt i Autor:** **Maciej Grubel** (*Itamar Research Group*) • **Zasady współpracy:** [`GOVERNANCE.md`](GOVERNANCE.md) • **Bezpieczeństwo:** [`SECURITY.md`](SECURITY.md)  
> **Lokalny serwer MCP i specyfikacja dla agentów:** [`mcp/solaris_mcp_query_server.py`](mcp/solaris_mcp_query_server.py) • [`AGENTS.md`](AGENTS.md) • [`REUSE.toml`](REUSE.toml)  
> **Dowody formalne i rejestr twierdzeń:** [`proofs/solaris_axioms_v1_2.smt2`](proofs/solaris_axioms_v1_2.smt2) • [`research/CLAIMS.json`](research/CLAIMS.json) • [`CITATION.cff`](CITATION.cff)

---

> [!IMPORTANT]
> **Zakres Braku Powierzenia Danych i Podwójne Licencjonowanie (`Apache-2.0 AND CC-BY-SA-4.0`)**
> 1. **Wykonanie lokalne vs kanały hostowane:** Narzędzia lokalne (`scripts/`, `mcp/`, `proofs/`, `labs/lab_01`, `labs/lab_02`, `labs/lab_04`) działają lokalnie bez przesyłania danych do autora. Zgłoszenia w GitHub Issues/Discussions podlegają warunkom GitHuba, a opcjonalny test chmurowy `LAB-03` działa wyłącznie we **własnym** projekcie GCP wdrażającego (`europe-west4`).
> 2. **Dodatkowe zezwolenie na grafy własne ([`LICENSE`](LICENSE)):** Kod/schematy/dowody/laboratoria udostępniono na licencji `Apache-2.0`, a prozę specyfikacji na `CC-BY-SA-4.0` (pełne teksty w `LICENSES/`, mapa w `REUSE.toml`). Jawne dodatkowe zezwolenie wyjaśnia, że instancjonowanie etykiet `P1–P9` w prywatnych grafach Neo4j nie uruchamia obowiązku ShareAlike wobec własnych danych wdrażającego.

---

## 1. Autorstwo Osobiste, Zastrzeżenie `N = 1` i Granica Komunikacji

Projekt pod względem technicznym, technologicznym oraz wieloskalowej struktury grafowej (`P9 → P1`) jest **osobistym dziełem autorskim Macieja Grubela** (*Itamar Research Group*, zobowiązanie pierwszeństwa `SHA-256: 9e0ac692874743c23ccacdc071893a66908d2d202793a66f23eb6ff30fe9a946`).

- **Obowiązek podważenia autorytetu (`N = 1`):** Ponieważ całość wywodzi się od jednej osoby, domniemany autorytet należy zawiesić i poddać twierdzenia falsyfikacji w bezpłatnym **Torze I (`0 EUR`)** oraz **Torze II (`0 EUR`, szablon `[SEMINAR-PROPOSAL]`, okno oceny 30 dni)**.
- **Komunikacja wyłącznie z systemem (`Zero 1-on-1`):** Wskazanie osoby w pętli (`HITL`) spełnia wymóg rozliczalności (`T1`, `T3`). Tor III (`100 000 EUR / godz.`) pełni wyłącznie funkcję **zaporowego progu odstraszającego** — nie jest aktywną ofertą konsultacji 1:1.

> [!NOTE]
> **Pytania otwarte do obalenia (`v1.2.3` — koncepcja zapraszająca do krytyki)**
> 1. **Okno reakcji przed terminem ustawowym (`Discussion #3`):** kto odpowiada wewnętrznie, gdy `GateBlockAlertDelivered` dotrze, ale *za późno*, by człowiek `P9` mógł zareagować? *(Obecny model skończony jest binarny: „dotarł” / „nie dotarł”.)*
> 2. **Terminowe wykonanie vs spóźnione unieważnienie (`T4*+T6`):** powiązanie `StatutoryDeadlineMissed` z wykonaniem czynu (nie z `RevocationExecuted`), zapis zaniechań bez blokady oraz dwukierunkowe implikacje winy wewnętrznej.
> 3. **Pokrycie mutacyjne pojedynczych składników (`L2`):** wzmocnienie obowiązków dowodowych tak, by `0/77` atomowych składników koniunkcji przeżywało osobne usunięcie lub negację.
> 4. **Ważna umowa `P2` vs bezwzględna ustawa `P4` (`T2`):** rozważenie przypadku, gdy umowa `P2` (`rank = 6`) zwalnia z nakazu zamiast zezwalać na czyn zakazany przez `P4` (`rank = 4`).

---

## 2. Weryfikacja Formalna (`SMT-LIB v2.6`: `Z3 5.5.0` + `cvc5 1.5.0`) i Siedem Laboratoriów (`LAB-01` – `LAB-07`)

Pięć zakresów weryfikacji (`T1`, `T2`, `T3`, zunifikowane `T4*+T6`, `T5` — **`29/29` rozstrzygalnych obowiązków**, `0` werdyktów `unknown` w `Z3 5.5.0` i `cvc5 1.5.0`, **`17/17` spójnych asercji systemowych zabitych zarówno przez usunięcie, jak i negację w OBU solwerach**) znajduje się w [`proofs/solaris_axioms_v1_2.smt2`](proofs/solaris_axioms_v1_2.smt2). Deterministyczny skrót bez znacznika czasu ([`proofs/VERIFICATION_REPORT.json`](proofs/VERIFICATION_REPORT.json)): `3453fd07bb93c135d24aab5e183669d44d6bdcca75f2517125d933337d55ccd9`.

> Wynik mutacyjny `17/17` dotyczy całych koniunkcji. Przy mutowaniu pojedynczych składników `34` z `77` usunięć i `17` z `77` negacji nie zmienia żadnego werdyktu. Poprawa tego pokrycia jest zadaniem otwartym.

| Lab | Kategoria | Katalog | Zakres i zweryfikowany wynik |
| :--- | :---: | :--- | :--- |
| **`LAB-01`** | Narzędzie stdlib | [`labs/lab_01_zero_view_autoinventory/`](labs/lab_01_zero_view_autoinventory/) | Skaner lokalny ograniczony do `--scan-dir` (pliki biurowe XML, `.pem`/`.key`/`.crt`, raport pominięć, brak podwójnego liczenia, `0` bajtów wychodzących). |
| **`LAB-02`** | Aplikacja syntetyczna | [`labs/lab_02_ephemeral_decision_board/`](labs/lab_02_ephemeral_decision_board/) | Odbudowana od zera na fikcyjnych danych *Helios Materials & Metrology Consortium* (RFC 5737 `198.51.100.x`), certyfikacja Cloud Run UE `5/5` (`77,21 s`, `0` uwag wizualnych; [`CERTYFIKAT_CLOUD_RUN_EU_V121.json`](labs/lab_02_ephemeral_decision_board/CERTYFIKAT_CLOUD_RUN_EU_V121.json)) + `4/4` wykonanych bramek `LAB-04` (`2` pominięte w `static-only`). |
| **`LAB-03`** | Pakiet testowy | [`labs/lab_03_serverless_cognitive_qa/`](labs/lab_03_serverless_cognitive_qa/) | Domyślnie wyłącznie stan kanarkowy ze ścisłą allowlistą 13 nazw plików (`S2` `--self-test`), bezwzględna blokada regionu `global` (tylko UE; deklaracja zero-retention po stronie środowiska operatora), token przez env, lista domen przeglądarki (`~$0,05/przebieg` w skali do `$0`). |
| **`LAB-04`** | Wykonywalna bramka | [`labs/lab_04_production_pipeline_gate/`](labs/lab_04_production_pipeline_gate/) | Samodzielny skrypt bramek **`G0–G5`** — jawnie rozróżnia `gates_executed` vs `gates_skipped` (`4/4` wykonanych, `2` pominięte w trybie `static-only` na odbudowanym `LAB-02`). |
| **`LAB-05`** | Specyfikacja protokołu | [`labs/lab_05_non_spam_scientific_propagation/`](labs/lab_05_non_spam_scientific_propagation/) | Protokół metadanych naukowo-maszynowych (realna propagacja nie była jeszcze mierzona empirycznie). |
| **`LAB-06`** | **`synthetic_simulation`** | [`labs/lab_06_dual_track_5000_cohort_simulation/`](labs/lab_06_dual_track_5000_cohort_simulation/) | **Symulacja person LLM (nie badanie na ludziach):** `v1.1.0` (`71,03` śr. [zakotwiczony sędzia], `37,12%` bounce, `9,40%` Tor III) vs `v1.2.0` (`73,11` śr. [odkotwiczony sędzia / zmiana promptu sędziego], `22,20%` bounce, `7,98%` Tor III); podzbiór akademicki `N = 2 400` (`59,96%` → `75,25%`); `14/16` (`87,50%`, 95% PU `[61,65%, 98,45%]`) otworzyło `CLAIMS.json` w 3 pierwszych krokach. Liczone przez `verify_lab06_metrics.py`. |
| **`LAB-07`** | Audyt i bramka pełnobajtowa | [`labs/lab_07_cross_ecosystem_adversarial_audit/`](labs/lab_07_cross_ecosystem_adversarial_audit/) | Międzysystemowy audyt kontradyktoryjny (`Claude Opus 5.6`, 29 kryteriów `L1–L8`, `M1–M6`, `P1–P5`, `S1–S10` + `T6`), post-mortem ślepej plamki `txt[:4000]` oraz weryfikator `verify_full_byte_integrity.py`. |

---

## 3. Szybkie Sprawdzenie Lokalne

```bash
python3 -m pip install --no-cache-dir --require-hashes -r proofs/requirements-formal.txt
python3 scripts/verify_smt2_verdicts.py --require-cvc5 --mutation-test proofs/solaris_axioms_v1_2.smt2
python3 scripts/verify_zero_pii_gate.py --self-test && python3 scripts/verify_zero_pii_gate.py .
python3 labs/lab_07_cross_ecosystem_adversarial_audit/verify_full_byte_integrity.py .
python3 labs/lab_06_dual_track_5000_cohort_simulation/verify_lab06_metrics.py
python3 scripts/test_a2a_and_mcp_gates.py
```
