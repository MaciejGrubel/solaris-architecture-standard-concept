# Formal Axiomatics (`SMT-LIB v2.6`, `Z3` + `cvc5`) & Open Socket for Formal Logicians (`v1.2.3`)

**Principal Architect & Author:** **Maciej Grubel** (*Itamar Research Group*)  
**Standalone Solver-Independent Axioms (`SMT-LIB v2.6`):** [`solaris_axioms_v1_2.smt2`](solaris_axioms_v1_2.smt2) (`29/29` decidable obligations, `0` `unknown` verdicts in both `Z3 5.5.0` and `cvc5 1.5.0` with default flags)  
**Dual-Solver & Per-Assertion Mutation Verifier:** [`../scripts/verify_smt2_verdicts.py`](../scripts/verify_smt2_verdicts.py) (**`17/17` system assertions killed by deletion AND `17/17` killed by negation in BOTH `Z3` and `cvc5`**, `0` survived)  
**Deterministic Content Digest:** [`VERIFICATION_REPORT.json`](VERIFICATION_REPORT.json) (`SHA-256: 3453fd07bb93c135d24aab5e183669d44d6bdcca75f2517125d933337d55ccd9` — timestamp-free, identical across repeated runs)

---

## 0. Epistemic Classification (`L7`)

This suite distinguishes **construction properties** (directly assumed in axioms — including **`T4*` non-paralysis via `LiveCore`**, bounded `T2` ranks, and domain-scoped `T3` promotion) from **derived consequences** (such as Axiom `D` derived from Kripke `KD` seriality and collapse restored on actual `Executed` under reflexive `R`). These are finite decidable `SMT-LIB v2.6` architectural invariants — **not** a complete higher-order deontic or legal calculus.

*Note on `17` system assertions (`L2` granularity caveat):* Each cohesive invariant is expressed as a single top-level `(assert ...)` statement; deleting **or** negating **any** one of the `17` whole conjunctions changes at least one verdict in **both** `Z3` and `cvc5`. However, when conjuncts are mutated one by one, **`34` of `77` deletions and `17` of `77` negations change no verdict**. Improving per-conjunct coverage is an open task for future revisions.

---

## 1. Propositions (`T1`–`T6`, `29` Obligations)

| ID | Proposition / Invariant | Checks | Classification (`L7`) & Round 3 (`v1.2.2`) Hardening |
| :--- | :--- | :---: | :--- |
| **`T1`** | `KripkeKDNonCollapseAndAccountableOverride` | `6` (`4 unsat, 2 sat`) | Derived `KD` + construction. Links `DoneIdeal(a, w0)` directly to actual `Executed` so reflexive `B3` collapses actual `Executed` (`L3`). Enforces human omission & forbidden-execution logging with norm preservation across **all** `T1Act` actions (`L4`). |
| **`T2`** | `ConstructiveStatutoryConflictAndBoundedRanks` | `3` (`2 unsat, 1 sat`) | Construction property. Defines statutory conflict constructively over `LawAct` (`StatuteForbids` ∧ `AccordPermits`) rather than a free flag. **Removes magic rank `10`:** all ranks stay in `1..9` (`P4 = 4`, valid `P2` carrier `= 6`, conflicting `P2` `= 2 < 4`, while `P7=7, P8=8, P9=9` remain strictly above `P4`). |
| **`T3`** | `DomainScopedTwoHumanPromotion` | `2` (`1 unsat, 1 sat`) | Construction property. Restores **`HasCompetenceKey(Actor, Domain)`** and requires **two distinct humans** (`IsHuman(RuleProposer)` + distinct domain-matched human reviewer; `Machine + 1 Human` is `unsat`). |
| **`T4*+T6`** | `UnifiedFallibleCalibrationAndEpochRevocation` | `8` (`6 unsat, 2 sat`) | **Unified single scope on shared predicates (`Discussion #3`).** `T4*` non-paralysis (`LiveCore`) is a **construction property** (`L7`). `StaticP4CheckPass` is explicitly **fallible** (making `C_bad` collision `sat`!). Unaccepted calibration cannot narrow `MachineAdm`. Revocation is **not assumed** (deadline-miss omission trace is tested). **Scope bound:** `e2_after` never admits `a_base_forbidden` even with revocation. **Epistemic accountability split:** informed miss → `InternalHumanP9Fault`; unnotified gate block → `InternalMonitoringFault`, while `ExternalStatutoryLiability` remains non-delegably on the `P9` entity. |
| **`T5`** | `HighStakesInstitutionalInstantiations` (`5A–5C`) | `10` (`6 unsat, 4 sat`) | `5A` tests both directions of `auto_release_ok` (killing negation of `auto_release_ok`!); `5B` tests `eIDAS` `QES` Art. 3(12) vs `QSeal` Art. 3(27) + `QTimestamp` Art. 3(34) + `PDF/A`; `5C` two-step trace deadlock (`t0 -> t1`). |

---

## 2. Reproducing Locally

```bash
python3 -m pip install --no-cache-dir --require-hashes -r proofs/requirements-formal.txt
python3 scripts/verify_smt2_verdicts.py --require-cvc5 --mutation-test proofs/solaris_axioms_v1_2.smt2
python3 proofs/solaris_z3_formal_verification.py proofs/VERIFICATION_REPORT.json
```
