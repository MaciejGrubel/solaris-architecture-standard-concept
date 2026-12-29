#!/usr/bin/env python3
"""
a2a_issue_ambassador.py (v1.2.3 — Fail-Closed, Comment-Stripped SMT2 Allowlist, Timeout Detection & Unwritable Sandbox)
Injection-Safe, Deterministic System Gateway for Solaris Architecture Standard.

Fixes implemented in v1.2.2 (LAB-07 Round 3 — S1, S8, S9, S10):
  - Zero truncation when reading ISSUE_TITLE and ISSUE_BODY from OS environment variables.
  - Strict Fail-Closed (`S1`): emits a `FAIL` receipt file BEFORE returning exit code 1;
    paired workflow uploads and posts the `FAIL` comment first, then exits red.
  - Comment-safe SMT-LIB v2.6 sanitizer (`S10`): strips `;` line comments first, parses
    top-level S-expressions, strips `(echo ...)`, rejects any command outside an explicit
    allowlist (no `set-option`, `get-option`, `set-info`, `get-info`, `include`, `get-model`,
    or string literals/channel options anywhere), and runs Z3 inside an unwritable (`0o500`)
    temporary working directory with a stripped environment (zero `GH_TOKEN`, zero secrets).
  - Transparent disclosure: states explicitly that the sandbox evaluates at most the first
    5 fenced `smt2` blocks (`<= 32 KiB` each) in `Z3` only (`cvc5` runs in repository CI).
  - Clean separation (`S8`): separates `Repository Baseline Self-Check` from
    `Submission Review Status: UNEVALUATED_BY_BOT — AWAITING HUMAN / FORMAL LOGICIAN REVIEW`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent

SMT2_BLOCK_RX = re.compile(r"```(?:smt2|smtlib2|smt-lib)\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
ALLOWED_VERDICT_TOKENS = {"sat", "unsat", "unknown"}
ALLOWED_SMT2_COMMANDS = {
    "set-logic",
    "declare-sort",
    "define-sort",
    "declare-datatypes",
    "declare-datatype",
    "declare-const",
    "declare-fun",
    "define-fun",
    "define-fun-rec",
    "assert",
    "check-sat",
    "check-sat-assuming",
    "push",
    "pop",
    "exit",
}
FORBIDDEN_SMT2_TOKENS = {
    ":regular-output-channel",
    ":diagnostic-output-channel",
    ":produce-proofs",
    ":produce-unsat-cores",
    ":dump-models",
    ":dump-proofs",
}


def strip_smt2_comments(raw: str) -> Tuple[bool, str, str]:
    """Strips SMT-LIB `; ...` comments while respecting `\"...\"` strings and `|...|` symbols."""
    out: List[str] = []
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == ";":
            while i < n and raw[i] != "\n":
                i += 1
            if i < n:
                out.append("\n")
                i += 1
        elif ch == '"':
            out.append(ch)
            i += 1
            closed = False
            while i < n:
                c = raw[i]
                out.append(c)
                if c == '"':
                    if i + 1 < n and raw[i + 1] == '"':
                        out.append(raw[i + 1])
                        i += 2
                        continue
                    closed = True
                    i += 1
                    break
                i += 1
            if not closed:
                return False, "", "UNBALANCED_STRING_LITERAL"
        elif ch == "|":
            out.append(ch)
            i += 1
            closed = False
            while i < n:
                c = raw[i]
                out.append(c)
                i += 1
                if c == "|":
                    closed = True
                    break
            if not closed:
                return False, "", "UNBALANCED_QUOTED_SYMBOL"
        else:
            out.append(ch)
            i += 1
    return True, "".join(out), ""


def sanitize_smt2_submission(raw: str) -> Tuple[bool, str, str]:
    """
    Validates untrusted SMT-LIB input by stripping comments, parsing top-level S-expressions,
    stripping `(echo ...)`, enforcing a strict command allowlist, and blocking string literals
    and output-channel keywords everywhere else.
    """
    ok, stripped, err = strip_smt2_comments(raw)
    if not ok:
        return False, "", err

    forms: List[str] = []
    i = 0
    n = len(stripped)
    while i < n:
        while i < n and stripped[i].isspace():
            i += 1
        if i >= n:
            break
        if stripped[i] != "(":
            return False, "", "NON_LIST_TOP_LEVEL_TOKEN"
        start = i
        depth = 0
        in_str = False
        in_sym = False
        while i < n:
            c = stripped[i]
            if in_str:
                if c == '"':
                    if i + 1 < n and stripped[i + 1] == '"':
                        i += 2
                        continue
                    in_str = False
            elif in_sym:
                if c == "|":
                    in_sym = False
            else:
                if c == '"':
                    in_str = True
                elif c == "|":
                    in_sym = True
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
            i += 1
        if depth != 0 or in_str or in_sym:
            return False, "", "UNBALANCED_PARENTHESES"
        forms.append(stripped[start:i])

    if not forms:
        return False, "", "EMPTY_SMT2_BLOCK"

    safe_forms: List[str] = []
    for form in forms:
        inner = form[1:-1].lstrip()
        if not inner:
            return False, "", "EMPTY_COMMAND"
        head_m = re.match(r"([^\s()]+)", inner)
        if not head_m:
            return False, "", "INVALID_COMMAND_HEAD"
        cmd = head_m.group(1).lower()
        if cmd == "echo":
            # Drop echo commands entirely so untrusted text is never printed
            continue
        if cmd not in ALLOWED_SMT2_COMMANDS:
            return False, "", f"DISALLOWED_COMMAND:{cmd}"
        # Reject any string literal or quoted symbol or channel keyword inside allowed commands
        if '"' in form or "|" in form:
            return False, "", "DISALLOWED_STRING_OR_QUOTED_SYMBOL"
        lower_form = form.lower()
        for tok in FORBIDDEN_SMT2_TOKENS:
            if tok in lower_form:
                return False, "", f"DISALLOWED_KEYWORD:{tok}"
        safe_forms.append(form)

    if not safe_forms:
        return False, "", "NO_EXECUTABLE_COMMANDS"
    return True, "\n".join(safe_forms) + "\n", ""


def classify_inquiry(title: str, body: str) -> str:
    t_up = (title or "").strip().upper()
    if t_up.startswith("[SECURITY]"):
        return "SECURITY_ADVISORY"
    if t_up.startswith("[SEMINAR-PROPOSAL]"):
        return "SEMINAR_PROPOSAL"
    if t_up.startswith("[LOGIC-SOCKET]"):
        return "LOGIC_SOCKET"
    if t_up.startswith("[LAB-REPLICATION]"):
        return "LAB_AND_ECONOMICS"
    if t_up.startswith("[A2A-INQUIRY]"):
        return "GENERAL_A2A"

    text = f"{title}\n{body}".lower()
    if re.search(r"\b(?:vulnerability|cve|security\s+advisory|exploit)\b", text):
        return "SECURITY_ADVISORY"
    if re.search(r"\b(?:deontic|modal|smt-lib|smt2|z3|cvc5|kripke|livecore|axiom)\b", text):
        return "LOGIC_SOCKET"
    if re.search(r"\b(?:coase|arrow|ostrom|jel|economics|lab-0[1-7]|replication)\b", text):
        return "LAB_AND_ECONOMICS"
    return "GENERAL_A2A"


def run_live_repository_baseline() -> Dict[str, Any]:
    """Fail-Closed live verification of repository baseline files (NO static file fallback)."""
    smt2_path = REPO_ROOT / "proofs" / "solaris_axioms_v1_2.smt2"
    smt2_verifier = REPO_ROOT / "scripts" / "verify_smt2_verdicts.py"
    py_runner = REPO_ROOT / "proofs" / "solaris_z3_formal_verification.py"

    z3_bin = shutil.which("z3")
    if not z3_bin or not smt2_path.is_file() or not smt2_verifier.is_file():
        return {
            "baseline_passed": False,
            "mode": "fail_closed",
            "reason": "Missing z3 binary or verification script in runtime environment.",
            "smt2_status": "FAIL",
            "z3py_status": "FAIL",
            "sha256": "UNAVAILABLE",
        }

    p_smt = subprocess.run(
        [sys.executable, str(smt2_verifier), str(smt2_path)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    smt_ok = p_smt.returncode == 0
    smt_summary = "PASS" if smt_ok else "FAIL"
    smt_detail = ""
    if smt_ok:
        try:
            smt_json = json.loads(p_smt.stdout)
            z_cnt = smt_json.get("z3", {}).get("verified_count", 0)
            c_st = smt_json.get("cvc5", {}).get("status", "SKIPPED")
            smt_detail = f"Z3 {z_cnt}/{z_cnt}, cvc5={c_st}"
        except Exception:
            smt_detail = "verified"

    p_py = subprocess.run(
        [sys.executable, str(py_runner)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    py_ok = p_py.returncode == 0
    sha = "UNAVAILABLE"
    if py_ok:
        try:
            py_json = json.loads(p_py.stdout)
            sha = str(py_json.get("sha256", "UNAVAILABLE"))
            py_ok = bool(py_json.get("all_invariants_matched", False))
        except Exception:
            py_ok = False

    return {
        "baseline_passed": smt_ok and py_ok,
        "mode": "live_runner",
        "smt2_status": smt_summary,
        "smt2_detail": smt_detail,
        "z3py_status": "PASS" if py_ok else "FAIL",
        "sha256": sha,
    }


def run_isolated_smt2_submissions(body: str) -> List[Dict[str, Any]]:
    """
    Executes up to the first 5 fenced ```smt2 blocks from untrusted issue bodies in an
    unwritable temporary directory with stripped OS environment (zero GH_TOKEN, zero secrets),
    after comment stripping and strict command allowlisting. Uses Z3 only.
    """
    blocks = SMT2_BLOCK_RX.findall(body or "")
    if not blocks:
        return []

    z3_bin = shutil.which("z3")
    minimal_env = {"PATH": "/usr/local/bin:/usr/bin:/bin"}
    results: List[Dict[str, Any]] = []
    import time
    deadline = time.monotonic() + 12.0

    for idx, block in enumerate(blocks[:5], start=1):
        remaining = deadline - time.monotonic()
        if remaining <= 0.1:
            results.append({"block": idx, "status": "TIMEOUT_TOTAL_12S", "verdicts": []})
            continue
        if len(block.encode("utf-8")) > 32768:
            results.append({"block": idx, "status": "REJECTED_SIZE_LIMIT", "verdicts": []})
            continue
        ok, sanitized_smt2, reason = sanitize_smt2_submission(block)
        if not ok:
            results.append({"block": idx, "status": f"REJECTED_ALLOWLIST:{reason}", "verdicts": []})
            continue
        if not z3_bin:
            results.append({"block": idx, "status": "SOLVER_UNAVAILABLE", "verdicts": []})
            continue

        tmpdir = Path(tempfile.mkdtemp(prefix="solaris_smt2_sbx_"))
        tmp_path = tmpdir / "submission.smt2"
        per_block_t = min(3, max(1, int(remaining)))
        try:
            tmp_path.write_text(sanitized_smt2, encoding="utf-8")
            os.chmod(tmp_path, 0o400)
            os.chmod(tmpdir, 0o500)
            proc = subprocess.run(
                [z3_bin, "-smt2", f"-T:{per_block_t}", "-memory:256", str(tmp_path)],
                cwd=str(tmpdir),
                capture_output=True,
                text=True,
                timeout=min(4.0, remaining),
                env=minimal_env,
                check=False,
            )
            raw_out = (proc.stdout or "") + "\n" + (proc.stderr or "")
            raw_lines = [ln.strip().lower() for ln in proc.stdout.splitlines() if ln.strip()]
            tokens = [ln for ln in raw_lines if ln in ALLOWED_VERDICT_TOKENS]
            if any("timeout" in ln for ln in raw_out.lower().splitlines()):
                status = "TIMEOUT_3S"
            else:
                status = "EXECUTED" if proc.returncode == 0 else "SOLVER_ERROR"
            results.append({"block": idx, "status": status, "verdicts": tokens})
        except subprocess.TimeoutExpired:
            results.append({"block": idx, "status": "TIMEOUT_3S", "verdicts": []})
        finally:
            try:
                os.chmod(tmpdir, 0o700)
                os.chmod(tmp_path, 0o600)
            except OSError:
                pass
            shutil.rmtree(tmpdir, ignore_errors=True)
    return results


def build_markdown_reply(category: str, baseline: Dict[str, Any], smt_runs: List[Dict[str, Any]]) -> str:
    passed = bool(baseline.get("baseline_passed", False))
    sha = str(baseline.get("sha256", "UNAVAILABLE"))
    sha_short = sha[:24] + "..." if sha != "UNAVAILABLE" else "UNAVAILABLE"
    smt_detail = baseline.get("smt2_detail") or baseline.get("smt2_status")
    if passed:
        baseline_badge = f"`PASS (Repository HEAD files only: {smt_detail}, Z3Py=PASS, SHA-256: {sha_short})`"
    else:
        reason = baseline.get("reason") or f"SMT2={baseline.get('smt2_status')}, Z3Py={baseline.get('z3py_status')}"
        baseline_badge = f"`FAIL (Repository HEAD self-check failed: {reason})`"

    routing_notes = {
        "LOGIC_SOCKET": (
            "### Category: Formal Logic Calibration Socket (`HigherCriterionOpennessAxiom` — `T4*` / `T6`)\n"
            "- Standalone SMT-LIB v2.6 suite (dual-solver Z3 + cvc5, per-assertion mutation-tested): [`proofs/solaris_axioms_v1_2.smt2`](../blob/main/proofs/solaris_axioms_v1_2.smt2).\n"
            "- Formal overview & epistemic classification: [`proofs/FORMAL_AXIOMATICS_AND_LOGICIAN_SOCKET.md`](../blob/main/proofs/FORMAL_AXIOMATICS_AND_LOGICIAN_SOCKET.md)."
        ),
        "LAB_AND_ECONOMICS": (
            "### Category: Methodological Laboratories & Institutional Economics (`LAB-01` – `LAB-07`)\n"
            "- Reproducible claim registry: [`research/CLAIMS.json`](../blob/main/research/CLAIMS.json).\n"
            "- Note: `LAB-06` is explicitly classified as a `synthetic_simulation` (recomputable via `labs/lab_06_dual_track_5000_cohort_simulation/verify_lab06_metrics.py`)."
        ),
        "SECURITY_ADVISORY": (
            "### Category: Security Advisory Redirect (`SECURITY.md`)\n"
            "- **Do NOT post sensitive vulnerability details in public Issues.** Use **GitHub Private Vulnerability Reporting** as documented in [`SECURITY.md`](../blob/main/SECURITY.md)."
        ),
        "SEMINAR_PROPOSAL": (
            "### Category: Track II Institutional Seminar Proposal (`0 EUR`)\n"
            "- Reviewed asynchronously within a 30-day review window under formal institutional accord ([`GOVERNANCE.md`](../blob/main/GOVERNANCE.md))."
        ),
        "GENERAL_A2A": (
            "### Category: System-Mediated Architectural Inquiry (`Track I: A2A`, Zero 1-on-1)\n"
            "- Local zero-network inspection (Python 3 stdlib only): `python3 mcp/solaris_mcp_query_server.py --cli-query overview`.\n"
            "- Full-byte integrity check: `python3 labs/lab_07_cross_ecosystem_adversarial_audit/verify_full_byte_integrity.py .`."
        ),
    }

    smt_section = ""
    if smt_runs:
        lines = [
            "\n### Isolated Sandbox Execution of Submitted `smt2` Blocks (Max 5 Blocks, `<= 32 KiB`, `Z3` Only)\n",
            "*Note: Evaluates at most the first 5 fenced `smt2` blocks (`<= 32 KiB` each) using `Z3` only (comments stripped, strict command allowlist, unwritable `0o500` sandbox, empty env / zero `GH_TOKEN`; `cvc5` runs in repository CI).*\n",
            "| Block | Sandbox Status | Verdict Tokens |",
            "| :-: | :--- | :--- |",
        ]
        for r in smt_runs:
            toks = ", ".join(r["verdicts"]) if r["verdicts"] else "-"
            lines.append(f"| `{r['block']}` | `{r['status']}` | `{toks}` |")
        smt_section = "\n".join(lines) + "\n"

    return (
        "## Solaris Automated Regression & Intake Receipt (`v1.2.3` — Non-Evaluating Deterministic Bot)\n\n"
        f"- **Repository Baseline Self-Check (`HEAD` files only):** {baseline_badge}\n"
        "- **Submission Review Status:** `UNEVALUATED_BY_BOT — AWAITING HUMAN / FORMAL LOGICIAN REVIEW`\n"
        "- **Accountable Disclosed `HITL` (`T1/T3`):** **Maciej Grubel** (*Itamar Research Group*, `SHA-256: 9e0ac692874743c23ccacdc071893a66908d2d202793a66f23eb6ff30fe9a946`)\n"
        "- **System-Only Interface:** This bot only verifies repository baseline invariants and (when present) runs submitted `smt2` blocks inside a secret-free sandbox. It does **not** certify or refute the submission's prose claims and does **not** auto-promote anything to `ProductionCoreGraph`.\n\n"
        f"{routing_notes[category]}\n"
        f"{smt_section}\n"
        "---\n"
        "**Three-Track Engagement Protocol ([`GOVERNANCE.md`](../blob/main/GOVERNANCE.md)):** "
        "Track I (`0 EUR`, GitHub/MCP) · Track II (`0 EUR`, Accredited Science-Park Seminars) · "
        "Track III (`100 000 EUR / hour` prohibitive deterrent, not a commercial service).\n"
    )


def main() -> int:
    out_file = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    title = os.environ.get("ISSUE_TITLE", "")
    body = os.environ.get("ISSUE_BODY", "")
    cat = classify_inquiry(title, body)
    baseline = run_live_repository_baseline()
    smt_runs = run_isolated_smt2_submissions(body)
    md = build_markdown_reply(cat, baseline, smt_runs)
    if out_file:
        out_file.write_text(md, encoding="utf-8")
    else:
        print(md)
    return 0 if baseline.get("baseline_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())