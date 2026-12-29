# Solaris Architecture Standard (`P9 → P1`, `v1.2.3`)

**An Open Methodological & Formal Architecture for Graph-Based Scientific Collaboration, Dual-Solver `SMT-LIB v2.6` (`Z3` + `cvc5`) Verification, Zero-View Knowledge Hygiene, and Specialist Competence Keys**

> **Languages & Entry Guides:** **English (`README.md`)** • **Polski ([`README.pl.md`](README.pl.md))** • **简体中文 ([`docs/DIALOGUE_DEONTIC_LOGIC_AND_INSTITUTIONAL_ECONOMICS_ZH_CN.md`](docs/DIALOGUE_DEONTIC_LOGIC_AND_INSTITUTIONAL_ECONOMICS_ZH_CN.md))** • **Non-Programmer & Regulated-Practitioner Guide ([`EN / PL`](docs/EXECUTIVE_AND_PRACTITIONER_OVERVIEW_EN_PL.md))**  
> **Principal Architect & Author:** **Maciej Grubel** (*Itamar Research Group*) • **Governance & Three-Track Protocol:** [`GOVERNANCE.md`](GOVERNANCE.md) • **Security Policy:** [`SECURITY.md`](SECURITY.md)  
> **Zero-Network Local MCP Server & Agent Spec:** [`mcp/solaris_mcp_query_server.py`](mcp/solaris_mcp_query_server.py) • [`AGENTS.md`](AGENTS.md) • [`.mcp.json`](.mcp.json)  
> **Formal Proofs & Claim Registry:** [`proofs/solaris_axioms_v1_2.smt2`](proofs/solaris_axioms_v1_2.smt2) • [`research/CLAIMS.json`](research/CLAIMS.json) • [`CITATION.cff`](CITATION.cff) • [`codemeta.json`](codemeta.json) • [`REUSE.toml`](REUSE.toml)

---

> [!IMPORTANT]
> **Data Custody Scope & Dual-License Boundary (`Apache-2.0 AND CC-BY-SA-4.0`)**
> 1. **Local Execution vs Hosted Channels:** Local CLI tools (`scripts/`, `mcp/`, `proofs/`, `labs/lab_01`, `labs/lab_02`, `labs/lab_04`) run locally without transmitting user data to the author. GitHub Issues/Discussions/Advisories are governed by GitHub's ToS, and optional cloud QA (`LAB-03`) runs inside the **adopter's own** GCP project (`europe-west4`).
> 2. **Clean Graph-Instance Permission ([`LICENSE`](LICENSE)):** Software/schemas/proofs/labs are licensed under `Apache-2.0` and narrative prose under `CC-BY-SA-4.0` (full texts in [`LICENSES/`](LICENSES/), file-by-file map in [`REUSE.toml`](REUSE.toml)). An explicit Additional Permission clarifies that instantiating `P1–P9` structural labels inside private Neo4j domain graphs does **not** trigger ShareAlike obligations on an adopter's own domain data.

---

## 1. Authorship, Business–Academic Symbiosis & Single-Origin Falsifiability Caveat

The technical, technological, and topological graph structure of the **Solaris Architecture Standard (`P9 → P1`)** is the **personal authorship of Maciej Grubel** (published under *Itamar Research Group*, priority commitment `SHA-256: 9e0ac692874743c23ccacdc071893a66908d2d202793a66f23eb6ff30fe9a946`).

1. **Symbiosis Between Business Practice and Academic Rigor:** Formulated at the boundary between regulated-services practice and formal inquiry to bridge operational governance with deontic-logical and institutional-economic analysis.
2. **Biological Structural-Graph Cognition (`P9 → P1`):** Reflects downward deduction from systemic invariants (`P9`) to concrete institutional and software architectures (`P1`).
3. **Explicit Suspension of Presumed Authority (`N = 1` Origin):** Because this architecture originates from a single individual (`N = 1`) rather than a multi-institution consortium, presumed authority must be actively suspended. Every invariant/proposition (`T1–T6`) and economic hypothesis is submitted as falsifiable via free **Track I (`0 EUR`)** and **Track II (`0 EUR`, `[SEMINAR-PROPOSAL]`, 30-day review)**.
4. **Disclosed `HITL` vs System-Only Communication (`Zero 1-on-1`):** Naming **Maciej Grubel** fulfills `Human-in-the-Loop` accountability (`T1`, `T3`), while external communication occurs strictly through structured GitHub Issues/Discussions and local `MCP`. Track III (`100,000 EUR / hour`) is strictly a **prohibitive deterrent threshold**, not an active commercial consulting offer.

> [!NOTE]
> **Open Questions Invited for Refutation (`v1.2.3` — Concept Open for Falsification)**
> 1. **Reaction-Window Slack before Statutory Deadline (`Discussion #3`):** Who holds internal fault when `GateBlockAlertDelivered` arrives, *but too late* before the statutory deadline for human `P9` to react? *(Current finite model is binary `delivered / not delivered`, so it assigns internal fault to `P9`.)*
> 2. **Timely Execution vs. Late Revocation (`T4*+T6`):** Tightening `StatutoryDeadlineMissed` to depend on timely execution of the mandatory act rather than `RevocationExecuted`, logging unblocked omissions, and making internal fault implications biconditional.
> 3. **Conjunct-Level Mutation Coverage (`L2`):** Strengthening proof obligations so `0/77` atomic conjuncts survive individual deletion or negation.
> 4. **Valid `P2` Carrier vs. Mandatory `P4` Precedence (`T2`):** Testing cases where a valid `P2` accord (`rank = 6`) waives a duty rather than permitting a forbidden act relative to mandatory `P4` (`rank = 4`).

---

## 2. Formal Verification (`SMT-LIB v2.6`, `Z3 5.5.0` + `cvc5 1.5.0`, Mutation-Tested)

All five verification scopes (`T1`, `T2`, `T3`, unified `T4*+T6`, and `T5`, **`29/29` decidable obligations**, **`0` `unknown` verdicts** in both `Z3 5.5.0` and `cvc5 1.5.0` with default flags, **`17/17` cohesive top-level system assertions killed by BOTH deletion AND negation in BOTH `Z3` and `cvc5`**) are encoded as finite unrolled `SMT-LIB v2.6` in [`proofs/solaris_axioms_v1_2.smt2`](proofs/solaris_axioms_v1_2.smt2). Deterministic timestamp-free digest ([`proofs/VERIFICATION_REPORT.json`](proofs/VERIFICATION_REPORT.json)): `3453fd07bb93c135d24aab5e183669d44d6bdcca75f2517125d933337d55ccd9`.

*Epistemic note (`L7`):* These are solver-checked **architectural invariants and construction properties over finite models**, not a complete higher-order deontic or legal theory.

> The 17/17 mutation result applies to whole conjunctions. When conjuncts are mutated one by one, 34 of 77 deletions and 17 of 77 negations change no verdict. Improving this coverage is an open task.

| ID | Proposition / Invariant | Checks (`UNSAT` + `SAT`) | What `v1.2.3` Checks / Enforces |
| :--- | :--- | :---: | :--- |
| **`T1`** | `KripkeKDNonCollapseAndAccountableOverride` | `4 unsat + 2 sat` | Finite Kripke `KD` worlds (`w0`, `w1`): `DoneIdeal(a, w0) <-> Executed(...)` (`L3`); reflexive boundary `B3` collapses actual `Executed`; machine prohibitions & no forged logs; human omissions & forbidden executions logged across all 3 actions (`L4`). |
| **`T2`** | `StatutoryFloorAndPriorityInheritanceWithoutRbacLeak` | `2 unsat + 1 sat` | Constructive `StatuteForbids`/`AccordPermits` conflict (`L5`); all ranks strictly `1..9` (no magic rank `10`); `MandatoryStatute_P4` cannot be overridden by an invalid `P2` carrier; `RBAC` tier bounds remain invariant. |
| **`T3`** | `BochenskiQuarantineAndTwoPersonSeparation` | `1 unsat + 1 sat` | Promotion requires `StagedInBenchmark`, human proposer + distinct domain-matched human reviewer with `HasCompetenceKey(Actor, Domain)` (`L6`; no `Machine + 1Human`). |
| **`T4*+T6`** | `UnifiedLiveCoreAndTemporalTrilemma` | `6 unsat + 2 sat` | Single shared scope: fallible `StaticP4CheckPass` (`C_bad` witness `sat`!), `T4*` non-paralysis labeled construction property (`L7`), unaccepted calibration cannot narrow `MachineAdm`, non-assumed revocation trace, `e0` scope bound, epistemic accountability split (`GateBlockAlertDelivered` -> internal fault vs non-delegable external `P9` liability). |
| **`T5`** | `HighStakesInstitutionalInstantiations` (`5A–5C`) | `7 unsat + 3 sat` | `5A` bounds probability in `[0, 10000]` bps testing both directions of `auto_release_ok`; `5B` internal `eIDAS` gate (`QES` Art. 3(12) vs `QSeal` Art. 3(27) + `QTimestamp` Art. 3(34) + `PDF/A`); `5C` two-step trace deadlock (`t0 -> t1`). |

---

## 3. Seven Methodological Laboratories (`LAB-01` – `LAB-07`)

| Lab | Class | Directory | Verified Scope |
| :--- | :---: | :--- | :--- |
| **`LAB-01`** | Executable Stdlib | [`labs/lab_01_zero_view_autoinventory/`](labs/lab_01_zero_view_autoinventory/) | Strictly `--scan-dir`-scoped local scanner covering `.pem`/`.key`/`.crt`/`.xml`/`.sql`/`.properties` + office XML archives (`.docx`/`.xlsx`/`.pptx`/`.odt`), double-count fixed, skipped files reported, `0` outbound bytes. |
| **`LAB-02`** | Synthetic App | [`labs/lab_02_ephemeral_decision_board/`](labs/lab_02_ephemeral_decision_board/) | Rebuilt from scratch on 100% fictional *Helios Materials & Metrology Consortium* data (RFC 5737 `198.51.100.x`), identical JSON in state file and HTML bootstrap, zero CDN/innerHTML/eval, EU Cloud Run certified (`5/5`, `77.21 s`, `0` advisories; [`CERTYFIKAT_CLOUD_RUN_EU_V121.json`](labs/lab_02_ephemeral_decision_board/CERTYFIKAT_CLOUD_RUN_EU_V121.json)). |
| **`LAB-03`** | Executable Harness | [`labs/lab_03_serverless_cognitive_qa/`](labs/lab_03_serverless_cognitive_qa/) | Exact 13-file allowlist canary-by-default uploads (`S2` `--self-test`), fail-closed EU Vertex AI residency (blocking global endpoints; zero-retention flagged as operator env declaration), env-passed token, browser domain allowlist. Marginal run compute/token estimate: `~$0.05/run` (scales to `$0`). |
| **`LAB-04`** | Executable Gate | [`labs/lab_04_production_pipeline_gate/`](labs/lab_04_production_pipeline_gate/) | Standalone **`G0–G5`** script (`solaris_app_pipeline_gate.py`); explicitly separates `gates_executed` vs `gates_skipped` (`4/4` executed, `2` skipped in `static-only` mode on rebuilt `LAB-02`). |
| **`LAB-05`** | Protocol Spec | [`labs/lab_05_non_spam_scientific_propagation/`](labs/lab_05_non_spam_scientific_propagation/) | Non-spam discovery metadata protocol (`CITATION.cff`, `codemeta.json`, `.zenodo.json`, `REUSE.toml`, `MCP`). Propagation not yet empirically measured. |
| **`LAB-06`** | **`synthetic_simulation`** | [`labs/lab_06_dual_track_5000_cohort_simulation/`](labs/lab_06_dual_track_5000_cohort_simulation/) | **LLM-persona microsimulation (NOT empirical human study):** `v1.1.0` (`71.03` mean, `37.12%` bounce, `9.40%` Track III) vs `v1.2.0` (`73.11` mean, `22.20%` bounce, `7.98%` Track III, de-anchored judge); academic `N = 2,400 = C02+C03+C05+C06+C10` (`59.96%` -> `75.25%`); `14/16` (`87.50%`, 95% CI `[61.65%, 98.45%]`) opened `CLAIMS.json` in first 3 steps. Verified by `verify_lab06_metrics.py`. |
| **`LAB-07`** | Audit & Integrity Gate | [`labs/lab_07_cross_ecosystem_adversarial_audit/`](labs/lab_07_cross_ecosystem_adversarial_audit/) | Cross-ecosystem adversarial audit (`Claude Opus 5.6`, 29 criteria `L1–L8`, `M1–M6`, `P1–P5`, `S1–S10` + `T6`), `txt[:4000]` blind-spot post-mortem, and full-byte AST-checked manifest verifier (`verify_full_byte_integrity.py`). |

---

## 4. Deterministic Local Verification

```bash
# 1. Dual-solver SMT-LIB v2.6 + 100% axiom mutation testing (pinned with SHA-256 wheel hashes):
python3 -m pip install --no-cache-dir --require-hashes -r proofs/requirements-formal.txt
python3 scripts/verify_smt2_verdicts.py --require-cvc5 --mutation-test proofs/solaris_axioms_v1_2.smt2

# 2. Zero-network local stdlib checks (Zero-PII K1/K2, full-byte integrity, A2A/MCP, LAB-06, LAB-01, LAB-04):
python3 scripts/verify_zero_pii_gate.py --self-test && python3 scripts/verify_zero_pii_gate.py .
python3 labs/lab_07_cross_ecosystem_adversarial_audit/verify_full_byte_integrity.py .
python3 scripts/test_a2a_and_mcp_gates.py
python3 labs/lab_06_dual_track_5000_cohort_simulation/verify_lab06_metrics.py
python3 labs/lab_01_zero_view_autoinventory/agent_landing_autoinventory.py --scan-dir labs/lab_01_zero_view_autoinventory
python3 labs/lab_04_production_pipeline_gate/solaris_app_pipeline_gate.py --app-dir labs/lab_02_ephemeral_decision_board --mode static-only --require-docs
```

---

## 5. Monographs, Schema & Governance

- **Non-Programmer & Regulated-Practitioner Overview (`EN / PL`):** [`docs/EXECUTIVE_AND_PRACTITIONER_OVERVIEW_EN_PL.md`](docs/EXECUTIVE_AND_PRACTITIONER_OVERVIEW_EN_PL.md) & [`docs/HIGH_RESPONSIBILITY_PROFESSIONS_COMPETENCE_KEY_PL.md`](docs/HIGH_RESPONSIBILITY_PROFESSIONS_COMPETENCE_KEY_PL.md)
- **Institutional Economics Notes:** [`EN`](docs/INSTITUTIONAL_ECONOMICS_AND_SOCIAL_SCIENCE_EN.md) • [`PL`](docs/LABORATORIA_NOWY_TREND_EKONOMIA_BIZNES_NAUKI_SPOLECZNE_PL.md)
- **Deontic Logic & Knowledge-Factor Dialogue (`ZH-CN / EN`):** [`简体中文`](docs/DIALOGUE_DEONTIC_LOGIC_AND_INSTITUTIONAL_ECONOMICS_ZH_CN.md) • [`English`](docs/DIALOGUE_DEONTIC_LOGIC_AND_INSTITUTIONAL_ECONOMICS_EN.md)
- **Polish Specification & Ten Challenged Paradigms:** [`docs/MANIFEST_SOLARIS_V1_1_PL.md`](docs/MANIFEST_SOLARIS_V1_1_PL.md) • [`docs/TEN_CHALLENGED_PARADIGMS_PL.md`](docs/TEN_CHALLENGED_PARADIGMS_PL.md)
- **Schema, Claims, Security & Licensing:** [`schema/schema_seed.cypher`](schema/schema_seed.cypher) • [`research/CLAIMS.json`](research/CLAIMS.json) • [`GOVERNANCE.md`](GOVERNANCE.md) • [`SECURITY.md`](SECURITY.md) • [`LICENSE`](LICENSE) • [`REUSE.toml`](REUSE.toml)
