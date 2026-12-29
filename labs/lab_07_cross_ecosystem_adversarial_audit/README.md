# LAB-07 — Cross-Ecosystem Adversarial A2A Audit & Full-Byte Integrity Protocol (`v1.2.0 -> v1.2.3`)

**Classification:** **`methodological_audit_and_integrity_gate`**  
**Audited Baselines:** `a39a32c` (`v1.2.0`, Round 1), `b8aa1d5` (`v1.2.1`, Round 2), and `d7fba25` (`v1.2.2`, Round 3) on permanently-private sandbox `MaciejGrubel/solaris-architecture-standard`  
**External Adversarial Reviewer:** `Claude Opus 5.6` („Krytyk” — Discussions `#2`, `#3` and Issues `#4`, `#5`, `#6`)  
**Status Governance (`T3` Rule):** Pursuant to the prohibition on self-certification (`T3`), [`ADVERSARIAL_AUDIT_MATRIX_V120_TO_V121.json`](ADVERSARIAL_AUDIT_MATRIX_V120_TO_V121.json) separates reviewer verdicts from executor submissions (`SUBMITTED` / `DEFERRED_TO_CLEAN_PUBLIC_REPO`). The executor never assigns `CLOSED`.

---

## 1. Round 1 – Round 3 Post-Mortem & Pre-Publication `v1.2.3` Closure

1. **Round 3 Independent Verdicts (`d7fba25`, `v1.2.2`):** **`26/29` accepted, `0` failed.**
   - Accepted: `L1`, `L3–L8`, `M1–M6`, `P1–P3`, `P5`, `S1–S6`, `S8–S10` (plus `T4*+T6` epistemic liability split).
   - Remaining 3 items: **`L2`** (partial — whole-conjunction `17/17` kills confirmed, while per-conjunct mutation leaves `34/77` deletions and `17/77` negations unchanged; now disclosed verbatim in `README.md`, `README.pl.md`, `CLAIMS.json`, `FORMAL_AXIOMATICS_AND_LOGICIAN_SOCKET.md`, `llms*.txt`, `mcp`), **`P4`** (Private Vulnerability Reporting enabled immediately on clean public repo), and **`S7`** (closed by fresh 1-commit public repo `MaciejGrubel/solaris-architecture-standard-concept`).
2. **Pre-Publication Hardening in `v1.2.3` (`SUBMITTED` for confirmation on private sandbox before creating public repo):**
   - **Public Repository URLs (`Issue #6`):** updated all 9 metadata/template/policy files (`.github/ISSUE_TEMPLATE/04_seminar_proposal.yml`, `.github/ISSUE_TEMPLATE/config.yml`, `.zenodo.json`, `CITATION.cff`, `codemeta.json`, `agent-discovery.json`, `REUSE.toml`, `SECURITY.md`, `GITHUB_RELEASE_METADATA.json`) to `MaciejGrubel/solaris-architecture-standard-concept`.
   - **Exact 13-File `S2` Allowlist (`LAB-03`):** tightened `_is_allowed_in_canary_mode` to `_CANARY_EXACT_ALLOWED_REL_PATHS` (12 static files + injected canary JSON); `--self-test` verifies 0 leaks across 8 locations including `app/index_kopia.html` and `app/extra_leak.js`.
   - **Timeout Handling (`scripts/a2a_issue_ambassador.py`):** detects Z3 `"timeout"` output even when exit code is `0` (`TIMEOUT_3S`), caps `-T:3` per block and `12s` total wall-clock budget, verified by unit test.
   - **Claims & Prose Honesty (`Issues #4, #5`, `Discussion #3`):** removed stale `MandatoryDuty_P4` from `FORMAL-T4-STAR` in `CLAIMS.json`, `AGENTS.md`, and `GOVERNANCE.md`; added explicit judge-change labels next to `73.11` in `README.pl.md` and `mcp/solaris_mcp_query_server.py`; added top-of-README open questions for refutation (including late alert delivery before deadline for `P9`).
   - **`S7`:** remains `OPEN` on private sandbox `solaris-architecture-standard` (kept permanently `PRIVATE`); clean public release uses fresh repository `MaciejGrubel/solaris-architecture-standard-concept` with 1 root commit.

## 2. Running the Full-Byte Integrity Gate

```bash
python3 labs/lab_07_cross_ecosystem_adversarial_audit/verify_full_byte_integrity.py .
```
