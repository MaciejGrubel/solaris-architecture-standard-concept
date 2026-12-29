# LAB-04: Six-Gate Production Pipeline (`G0–G5`) & Prohibition of Machine Self-Grading (`v1.2.3`)

**Artifact Class:** Executable Local Gate (`solaris_app_pipeline_gate.py`, Python 3 stdlib, `--mode static-only`) + EU Cloud Run Reference (`G3` delegated to `LAB-03`)  
**Constitutional Separation (`Proposition T3`):** Automated gates (`G0–G5`) emit a staging certificate (`strefa=ROBOCZA`, `approved_by_hitl=false`). Promotion into `ProductionCoreGraph` always requires accountable human review (`HumanOverrideGate`).

## Six Explicit Verification Gates (`6/6`)

| Gate | Automated Verification Scope | Execution Mode |
| :--- | :--- | :--- |
| **`G0`** | Python AST syntax, local import-cycle check, forbidden `.venv`/`node_modules` bloat check. | Local (`static-only`) |
| **`G1`** | `py_compile`, `node --check` (when Node available), secret patterns, XSS sink ban (`.innerHTML`, `eval`, `document.write`), external CDN tag ban. | Local (`static-only`) |
| **`G2`** | Ephemeral copy HTTP boot (`200 OK`) + live Server-Side Meeting Redaction check against synthetic RFC 5737 canaries. | Local (with `--spawn-cmd`) |
| **`G3`** | Three-layer cognitive & visual UI QA (`LAB-03`: `Playwright` + `Midscene.js` VLM + `Browser-Use`) in adopter's own EU Cloud Run project. | Cloud EU (`LAB-03`) |
| **`G4`** | Reproducibility & docs check (`README.md`/`KARTA_LABORATORIUM.md`, zero hardcoded workstation home paths). | Local (`static-only`) |
| **`G5`** | Deterministic `SHA-256` staging certificate emission (`strefa=ROBOCZA`, `approved_by_hitl=false`, `requires_gate=HumanOverrideGate`). | Local (`static-only`) |

## Reference Measurement (Rebuilt Synthetic `LAB-02`)
- **Local `static-only` (explicitly reports `gates_executed` vs `gates_skipped`):** `4/4` executed gates `PASS`, `2` skipped (`G2`, `G3`) — `python3 solaris_app_pipeline_gate.py --app-dir ../lab_02_ephemeral_decision_board --mode static-only --require-docs`.
- **Local `static-only` + `G2`:** `5/5` executed gates `PASS`, `1` skipped (`G3`) (`--spawn-cmd "python3 narzedzia/uruchom_plansze_lab02.py --host 127.0.0.1 --port {PORT} --state {APP_COPY}/dane/stan_planszy_lab02.json" --api-meeting-path "/api/state?mode=meeting" --require-docs`).
- **Internal EU Serverless `G3` Run (`europe-west4`, `google/gemini-4-hydrogen`):** `77.21 s`, `visual_advisories = 0` — anonymized certificate committed at [`../lab_02_ephemeral_decision_board/CERTYFIKAT_CLOUD_RUN_EU_V121.json`](../lab_02_ephemeral_decision_board/CERTYFIKAT_CLOUD_RUN_EU_V121.json) (`SHA-256: 111cd3943bb019412e103c5b678e3828d8717b5caae0482157bab2957189e62b`). Note: exact cloud billing depends on adopter GCP project pricing and UI complexity.
