# LAB-05: Non-Spam Machine & Scientific Graph Propagation Protocol (`v1.2.3`)

**Principal Architect & Accountable HITL (`T1/T3`):** **Maciej Grubel** (*Itamar Research Group*)  
**Artifact Class:** **Protocol Specification** *(real-world propagation effectiveness is an open hypothesis — NOT yet empirically validated; `LAB-06` simulated comprehension/ingestion rather than external citation or adoption)*  
**Communication Boundary:** **System-Only Interface (`Zero 1-on-1`)** — structured GitHub Issues (`01–04`), Discussions, local `MCP` queries, and private security reports via [`SECURITY.md`](../../SECURITY.md).

---

## Four Deterministic Discovery Vectors

1. **GitHub Event Stream (`GH Archive`) & Metadata Coherence:**
   - Verified CI runs (`.github/workflows/verify-formal-z3-and-zero-pii.yml`), [`CITATION.cff`](../../CITATION.cff), [`codemeta.json`](../../codemeta.json), [`research/CLAIMS.json`](../../research/CLAIMS.json), [`REUSE.toml`](../../REUSE.toml), and [`agent-discovery.json`](../../agent-discovery.json) expose consistent SPDX licenses (`Apache-2.0 AND CC-BY-SA-4.0`) and reproducible checks.
   - Optional static hosting of `/llms.txt` and `/llms-full.txt` can be enabled by the owner after public release review.
2. **Academic & Archival Graph Bridge (`Zenodo DOI` + `Software Heritage SWHID`):**
   - Linking a public release tag to **Zenodo** reads [`.zenodo.json`](../../.zenodo.json) to mint a permanent **DataCite DOI**; optional **Software Heritage** archiving anchors a cryptographic **`SWHID`**.
3. **Formal Verification Curated Indexes:**
   - Dual-solver `SMT-LIB v2.6` suite [`proofs/solaris_axioms_v1_2.smt2`](../../proofs/solaris_axioms_v1_2.smt2) (`5` scopes with unified `T4*+T6`, `29/29` obligations in `Z3 5.5.0` and `cvc5 1.5.0`, `17/17` cohesive system assertions killed by deletion and negation in both solvers) prepared for submission to open formal-methods registries.
4. **Living Repository Self-Interlocution (`AGENTS.md` + `MCP` + Fail-Closed `A2A` Intake Bot):**
   - Visiting agents inspect claims locally via [`mcp/solaris_mcp_query_server.py`](../../mcp/solaris_mcp_query_server.py) or open structured GitHub Issues processed by the secret-free, fail-closed intake bot ([`scripts/a2a_issue_ambassador.py`](../../scripts/a2a_issue_ambassador.py)), which explicitly separates baseline repository checks from unreviewed submission status (`UNEVALUATED_BY_BOT`).
