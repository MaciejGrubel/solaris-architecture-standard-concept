#!/usr/bin/env python3
"""
solaris_mcp_query_server.py (v1.2.3 — Strict JSON-RPC 2.0 & Digest Integrity Verification)
Zero-Dependency Local MCP Query Server (MCP stdio JSON-RPC 2.0 + CLI Mode)
for the Solaris Architecture Standard (P9 -> P1) authored by Maciej Grubel (Itamar Research Group).

Fixes in v1.2.1 (LAB-07 — S5, M2):
  - Full JSON-RPC 2.0 error handling: `-32700` (Parse error), `-32600` (Invalid Request),
    `-32601` (Method not found), `-32602` (Invalid params / unknown tool / unknown topic).
    Never crashes on non-dict JSON payloads (e.g. `[]`) or non-dict `params`.
  - `get_verified_z3_certificate` cryptographically recomputes and checks the canonical SHA-256
    of `proofs/VERIFICATION_REPORT.json` and cross-checks `proofs/solaris_axioms_v1_2.smt2`.
  - Corrects `LAB-06` description: explicitly classified as `synthetic_simulation` and fixes
    `87.5%` label (`14/16` cold-agent trials opened `research/CLAIMS.json` in first 3 steps,
    95% exact Clopper-Pearson CI `[61.65%, 98.45%]`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent

VALID_TOPICS = ("overview", "authorship", "economics", "logician-socket", "governance", "claims", "z3")

KNOWLEDGE_TOPICS: Dict[str, Dict[str, Any]] = {
    "overview": {
        "title": "Solaris Architecture Standard (P9 -> P1) v1.2.3 — Executive Overview",
        "principal_architect": "Maciej Grubel",
        "research_collective": "Itamar Research Group (Exod. 38:21)",
        "authorship_commitment_sha256": "9e0ac692874743c23ccacdc071893a66908d2d202793a66f23eb6ff30fe9a946",
        "zero_data_custody_guarantee": (
            "100% local execution for repository CLI/MCP tools on adopter hardware. Public GitHub Issues/Discussions "
            "are governed by GitHub Terms of Service, and optional LAB-03 cloud runs use the adopter's own GCP project."
        ),
        "core_shift": (
            "Replaces static CRUD/SaaS silos with Zero-View Verified Domain Graphs, ephemeral graph-projected UI, "
            "dual-solver SMT-LIB v2.6 (Z3 + cvc5) checked invariants (T1-T6), and human Specialist Competence Keys."
        ),
        "canonical_files": [
            "README.md",
            "README.pl.md",
            "SECURITY.md",
            "REUSE.toml",
            "research/CLAIMS.json",
            "proofs/solaris_axioms_v1_2.smt2",
            "labs/lab_07_cross_ecosystem_adversarial_audit/README.md",
        ],
    },
    "authorship": {
        "title": "Personal Authorship, Single-Origin Falsifiability Caveat (N = 1) & System-Only Interface",
        "principal_architect": "Maciej Grubel",
        "institutional_vessel": "Itamar Research Group",
        "suspension_of_presumed_authority": (
            "Because the entire conceptual and graph-topological structure derives from a single individual (N = 1 human origin), "
            "presumed authority must be suspended; every proposition is submitted for adversarial falsification."
        ),
        "disclosed_hitl_vs_system_only_interface": (
            "Disclosing Maciej Grubel satisfies accountable Human-in-the-Loop (T1/T3). All external communication occurs "
            "exclusively with the System via GitHub Issues/Discussions, Private Vulnerability Reporting (SECURITY.md), and local MCP."
        ),
    },
    "economics": {
        "title": "Methodological Laboratories (LAB-01..LAB-07) & Institutional Economics",
        "jel_codes": ["D23", "D83", "J24", "K40", "L22", "O33", "Z13"],
        "laboratories_classification": {
            "executable_toolkits": ["LAB-01", "LAB-02", "LAB-03", "LAB-04"],
            "protocol_and_audit_specs": ["LAB-05", "LAB-07"],
            "synthetic_simulation": ["LAB-06"],
        },
        "verified_notes": [
            "1. LAB-01 (Executable Stdlib): Local read-only scan scoped to --scan-dir (including office zip/XML documents, .pem, .key) with explicit skipped-file reporting.",
            "2. LAB-02 (Rebuilt Synthetic App): 100% synthetic Helios Materials & Metrology Consortium dataset with server-side RFC 5737 canary redaction and G0-G5 certification.",
            "3. LAB-03/LAB-04 (Serverless QA & G0-G5 Gate): Fail-closed EU region enforcement, canary-only default bundling, and executable local static gate.",
            "4. LAB-06 (SYNTHETIC SIMULATION — recomputable_only, not live human study): Pre-release LLM-persona microsimulation (N=5,000 paired sessions v1.1.0 vs v1.2.0: 71.03 [anchored judge] -> 73.11 [de-anchored judge / changed judge prompt] mean comprehension; Q1..Q5 +7.75/+3.14/+1.42/-0.53/-1.37; 22.20% bounce in v1.2.0; academic subset N=2,400 = C02+C03+C05+C06+C10; patience_turns verified). In Track II-A, 14/16 (87.50%, exact 95% CI [61.65%, 98.45%]) cold-agent trials opened research/CLAIMS.json in their first 3 steps.",
            "5. LAB-07 (Cross-Ecosystem Adversarial Audit): Full-byte zero-truncation audit tracking 29 acceptance criteria (L1-L8, M1-M6, P1-P5, S1-S10) using SUBMITTED status (T3, never self-certified CLOSED); Round 3 accepted 26/29, 0 failed.",
        ],
        "verification_command": "python3 labs/lab_06_dual_track_5000_cohort_simulation/verify_lab06_metrics.py",
    },
    "logician-socket": {
        "title": "SMT-LIB v2.6 Dual-Solver Suite (Z3 + cvc5, T1-T6) & Mutation Verification",
        "standalone_smt2": "proofs/solaris_axioms_v1_2.smt2",
        "python_suite": "proofs/solaris_z3_formal_verification.py",
        "verifier": "scripts/verify_smt2_verdicts.py --require-cvc5 --mutation-test",
        "obligations_count": 29,
        "axioms_mutation_tested": 17,
        "mutation_mode": "whole_conjunction_deletion_and_negation_in_both_z3_and_cvc5",
        "mutation_granularity_caveat": "17/17 applies to whole conjunctions; per-conjunct mutation leaves 34/77 deletions and 17/77 negations unchanged (open L2 task).",
    },
    "governance": {
        "title": "Three-Track Access Protocol & Security Reporting (GOVERNANCE.md / SECURITY.md)",
        "tracks": {
            "Track_I_Machine_A2A": "0 EUR (24/7) — Local MCP Server, SMT-LIB v2.6 verification, and non-evaluating GitHub Intake Bot.",
            "Track_II_Scientific_Seminars": "0 EUR — Accredited Science & Technology Park research seminars via [SEMINAR-PROPOSAL] GitHub form (30-day review window).",
            "Track_III_Prohibitive_Deterrent": "100,000 EUR / hour — Prohibitive economic deterrent (NOT a commercial service or 1-on-1 consulting offer; 0 hours sold).",
        },
        "security_reporting": "Use GitHub Private Vulnerability Reporting as defined in SECURITY.md.",
    },
}


def get_verified_z3_certificate() -> Dict[str, Any]:
    rpt_path = REPO_ROOT / "proofs" / "VERIFICATION_REPORT.json"
    smt2_path = REPO_ROOT / "proofs" / "solaris_axioms_v1_2.smt2"
    if not rpt_path.is_file() or not smt2_path.is_file():
        return {"verified": False, "error": "Missing VERIFICATION_REPORT.json or solaris_axioms_v1_2.smt2"}

    data = json.loads(rpt_path.read_text(encoding="utf-8"))
    recorded_sha = str(data.get("sha256", ""))
    recorded_smt2_sha = str(data.get("smt2_sha256", ""))
    actual_smt2_sha = hashlib.sha256(smt2_path.read_bytes()).hexdigest()

    canon_dict = {k: v for k, v in data.items() if k not in ("sha256", "solver_runtime_info")}
    recomputed_sha = hashlib.sha256(
        json.dumps(canon_dict, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()

    integrity_ok = (recorded_sha == recomputed_sha) and (recorded_smt2_sha == actual_smt2_sha)
    return {
        "artifact_type": "Cryptographically Verified Deterministic Execution Digest",
        "digest_integrity_valid": integrity_ok,
        "recorded_sha256": recorded_sha,
        "recomputed_sha256": recomputed_sha,
        "smt2_sha256_match": recorded_smt2_sha == actual_smt2_sha,
        "report": data,
    }


def get_claims_registry() -> Dict[str, Any]:
    cp = REPO_ROOT / "research" / "CLAIMS.json"
    if cp.is_file():
        return json.loads(cp.read_text(encoding="utf-8"))
    return {"error": "research/CLAIMS.json not found"}


def answer_query(topic: str) -> Dict[str, Any]:
    q = topic.strip().lower()
    if q in KNOWLEDGE_TOPICS:
        return KNOWLEDGE_TOPICS[q]
    if q == "claims":
        return get_claims_registry()
    if q == "z3":
        return {"topic": KNOWLEDGE_TOPICS["logician-socket"], "verification": get_verified_z3_certificate()}
    raise KeyError(f"Unknown topic '{topic}'. Allowed: {list(VALID_TOPICS)}")


TOOLS_SPEC: List[Dict[str, Any]] = [
    {
        "name": "query_solaris_specification",
        "description": "Query the Solaris Architecture Standard v1.2.3 (overview, authorship, economics, logician-socket, governance, claims, z3).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "enum": list(VALID_TOPICS)},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "get_verified_z3_certificate",
        "description": "Return and cryptographically verify the deterministic Z3/SMT-LIB v2.6 verification report (T1-T6).",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

RESOURCES_SPEC: List[Dict[str, str]] = [
    {"uri": "solaris://overview/readme", "name": "Solaris Architecture Standard v1.2.3 Overview (EN)", "mimeType": "text/markdown", "rel": "README.md"},
    {"uri": "solaris://security/policy", "name": "Security Vulnerability Reporting Policy", "mimeType": "text/markdown", "rel": "SECURITY.md"},
    {"uri": "solaris://proofs/axioms-smt2", "name": "Standalone SMT-LIB v2.6 Axioms (T1-T6)", "mimeType": "text/plain", "rel": "proofs/solaris_axioms_v1_2.smt2"},
    {"uri": "solaris://proofs/verification-report", "name": "Deterministic Verification Digest JSON", "mimeType": "application/json", "rel": "proofs/VERIFICATION_REPORT.json"},
    {"uri": "solaris://research/claims", "name": "Structured Claim & Falsification Registry", "mimeType": "application/json", "rel": "research/CLAIMS.json"},
    {"uri": "solaris://governance/three-track", "name": "Governance & Three-Track Protocol", "mimeType": "text/markdown", "rel": "GOVERNANCE.md"},
    {"uri": "solaris://labs/lab07-adversarial-audit", "name": "LAB-07 Cross-Ecosystem Adversarial Audit", "mimeType": "text/markdown", "rel": "labs/lab_07_cross_ecosystem_adversarial_audit/README.md"},
]


def _err(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_jsonrpc_line(line: str) -> Dict[str, Any] | None:
    try:
        req = json.loads(line)
    except json.JSONDecodeError as exc:
        return _err(None, -32700, f"Parse error: {exc.msg}")

    if not isinstance(req, dict):
        return _err(None, -32600, "Invalid Request: JSON payload must be an object.")

    req_id = req.get("id")
    if req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str):
        return _err(req_id, -32600, "Invalid Request: requires jsonrpc='2.0' and string method.")

    method = req["method"]
    params = req.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        return _err(req_id, -32602, "Invalid params: params must be an object.")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "solaris-mcp-server", "version": "1.2.3"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}
    if method == "resources/list":
        pub_res = [{k: v for k, v in r.items() if k != "rel"} for r in RESOURCES_SPEC]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": pub_res}}
    if method == "resources/read":
        uri = params.get("uri")
        if not isinstance(uri, str) or not uri:
            return _err(req_id, -32602, "Invalid params: uri string is required.")
        matched = next((r for r in RESOURCES_SPEC if r["uri"] == uri), None)
        if matched and (REPO_ROOT / matched["rel"]).is_file():
            txt = (REPO_ROOT / matched["rel"]).read_text(encoding="utf-8")
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": [{"uri": uri, "mimeType": matched["mimeType"], "text": txt}]}}
        return _err(req_id, -32602, f"Unknown resource URI: {uri}")
    if method == "tools/call":
        tname = params.get("name")
        targs = params.get("arguments", {})
        if not isinstance(targs, dict):
            return _err(req_id, -32602, "Invalid params: arguments must be an object.")
        if tname == "get_verified_z3_certificate":
            payload = get_verified_z3_certificate()
        elif tname == "query_solaris_specification":
            topic = targs.get("topic")
            if not isinstance(topic, str):
                return _err(req_id, -32602, "Invalid params: topic string is required.")
            try:
                payload = answer_query(topic)
            except KeyError as exc:
                return _err(req_id, -32602, str(exc))
        else:
            return _err(req_id, -32602, f"Unknown tool: {tname}")
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}]},
        }
    return _err(req_id, -32601, f"Method not found: {method}")


def serve_mcp_stdio() -> int:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        resp = handle_jsonrpc_line(line)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Solaris Local MCP Query Server v1.2.3 (MCP stdio + CLI)")
    ap.add_argument("--cli-query", help=f"Topic: {' | '.join(VALID_TOPICS)}")
    args = ap.parse_args()
    if args.cli_query:
        try:
            print(json.dumps(answer_query(args.cli_query), indent=2, ensure_ascii=False))
            return 0
        except KeyError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
    return serve_mcp_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
