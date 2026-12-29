#!/usr/bin/env python3
"""
test_a2a_and_mcp_gates.py (v1.2.3)
Automated unit & regression tests for:
  1. `scripts/a2a_issue_ambassador.py` (prefix classifier, no false substring matches,
     no nested backticks, Fail-Closed subprocess + workflow FAIL publication check `S1`,
     comment-stripped SMT2 allowlist blocking bypasses `S10`).
  2. `mcp/solaris_mcp_query_server.py` (strict JSON-RPC 2.0 codes -32700, -32600, -32601, -32602,
     valid tools/call, certificate integrity check).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest.mock as mock
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "mcp"))

import a2a_issue_ambassador as amb  # noqa: E402
import solaris_mcp_query_server as mcp  # noqa: E402


def test_ambassador() -> dict:
    # S9: prefix precedence and word boundaries
    assert amb.classify_inquiry("[A2A-INQUIRY] smtp multimodal reconnect", "body") == "GENERAL_A2A"
    assert amb.classify_inquiry("Question about smtp and multimodal", "trying to reconnect") == "GENERAL_A2A"
    assert amb.classify_inquiry("[SECURITY] vulnerability report", "details") == "SECURITY_ADVISORY"
    assert amb.classify_inquiry("[LOGIC-SOCKET] T4*", "LiveCore") == "LOGIC_SOCKET"
    assert amb.classify_inquiry("[LAB-REPLICATION] LAB-06", "metrics") == "LAB_AND_ECONOMICS"
    assert amb.classify_inquiry("[SEMINAR-PROPOSAL] University accord", "seminar") == "SEMINAR_PROPOSAL"

    # S1: Fail-Closed badge and no nested backticks
    fail_res = {"baseline_passed": False, "mode": "fail_closed", "reason": "simulated solver error", "smt2_status": "FAIL", "z3py_status": "FAIL", "sha256": "UNAVAILABLE"}
    md_fail = amb.build_markdown_reply("GENERAL_A2A", fail_res, [])
    assert "`FAIL (" in md_fail
    assert "`PASS (" not in md_fail
    assert "UNEVALUATED_BY_BOT" in md_fail

    ok_res = {"baseline_passed": True, "mode": "live_runner", "smt2_detail": "Z3=PASS, cvc5=PASS", "smt2_status": "PASS", "z3py_status": "PASS", "sha256": "abc123def456"}
    md_ok = amb.build_markdown_reply("LOGIC_SOCKET", ok_res, [{"block": 1, "status": "EXECUTED", "verdicts": ["unsat", "sat"]}])
    badge_line = next(ln for ln in md_ok.splitlines() if "Repository Baseline Self-Check" in ln)
    after_label = badge_line.split(":**", 1)[1]
    assert after_label.count("`") == 2, f"Nested backtick detected: {badge_line}"
    assert "StagingGraph" not in md_ok
    assert "first 5 fenced `smt2` blocks" in md_ok and "`Z3` only" in md_ok

    # S10: Comment-stripped allowlist blocks set-option / include bypasses
    pwn_target = Path(tempfile.gettempdir()) / "s10_pwn_test_solaris"
    pwn_target.unlink(missing_ok=True)
    bypass_body = (
        '```smt2\n'
        '(set-option ; bypass comment\n'
        f' :regular-output-channel "{pwn_target}")\n'
        '(check-sat)\n'
        '```\n'
    )
    rej_bypass = amb.run_isolated_smt2_submissions(bypass_body)
    assert rej_bypass and rej_bypass[0]["status"].startswith("REJECTED_ALLOWLIST:"), rej_bypass
    assert not pwn_target.exists(), "S10 bypass created a file!"

    rej_inc = amb.run_isolated_smt2_submissions('```smt2\n(include "/etc/passwd")\n```')
    assert rej_inc and rej_inc[0]["status"].startswith("REJECTED_ALLOWLIST:")

    # S10 sanitizer allows clean commented SMT-LIB with (echo ...) stripped
    clean_smt = (
        "; comment line\n"
        "(set-logic ALL)\n"
        "(declare-datatypes ((K 0)) (((A) (B))))\n"
        "(declare-const x K)\n"
        '(echo "A1 witness")\n'
        "(push 1)\n(assert (= x A))\n(check-sat)\n(pop 1)\n"
        "(push 1)\n(assert (and (= x A) (= x B)))\n(check-sat)\n(pop 1)\n"
    )
    ok_s, clean_out, reason = amb.sanitize_smt2_submission(clean_smt)
    assert ok_s and "echo" not in clean_out.lower() and '"' not in clean_out, (ok_s, reason)
    if shutil.which("z3"):
        exec_res = amb.run_isolated_smt2_submissions(f"```smt2\n{clean_smt}```")
        assert exec_res[0]["status"] == "EXECUTED" and exec_res[0]["verdicts"] == ["sat", "unsat"], exec_res

    # Timeout detection when Z3 exits 0 with "timeout" on stdout
    fake_proc = mock.Mock(returncode=0, stdout="timeout\n", stderr="")
    with mock.patch("shutil.which", return_value="/usr/bin/z3"), mock.patch("subprocess.run", return_value=fake_proc):
        to_res = amb.run_isolated_smt2_submissions("```smt2\n(check-sat)\n```")
        assert to_res and to_res[0]["status"] == "TIMEOUT_3S", to_res

    # Ensure fail-closed on mocked solver failure
    with mock.patch("shutil.which", return_value=None):
        bl = amb.run_live_repository_baseline()
        assert bl["baseline_passed"] is False and bl["mode"] == "fail_closed"

    return {"ambassador_tests": "PASS", "s10_comment_bypass_blocked": True, "timeout_exit0_detected": True}


def test_s1_workflow_and_subprocess_fail_closed() -> dict:
    # (a) Real subprocess test on a broken copy of repository baseline
    tmp = Path(tempfile.mkdtemp(prefix="solaris_s1_test_"))
    try:
        (tmp / "scripts").mkdir(parents=True)
        (tmp / "proofs").mkdir(parents=True)
        shutil.copy2(REPO_ROOT / "scripts" / "a2a_issue_ambassador.py", tmp / "scripts" / "a2a_issue_ambassador.py")
        shutil.copy2(REPO_ROOT / "scripts" / "verify_smt2_verdicts.py", tmp / "scripts" / "verify_smt2_verdicts.py")
        shutil.copy2(REPO_ROOT / "proofs" / "solaris_z3_formal_verification.py", tmp / "proofs" / "solaris_z3_formal_verification.py")
        # Deliberately corrupt the SMT-LIB file so live verification fails
        (tmp / "proofs" / "solaris_axioms_v1_2.smt2").write_text("(set-logic ALL)\n(assert false\n", encoding="utf-8")
        out_md = tmp / "reply.md"
        env = dict(os.environ)
        env["ISSUE_TITLE"] = "[LOGIC-SOCKET] S1 fail-closed test"
        env["ISSUE_BODY"] = "Testing broken baseline publication."
        proc = subprocess.run(
            [sys.executable, str(tmp / "scripts" / "a2a_issue_ambassador.py"), str(out_md)],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
            check=False,
        )
        assert proc.returncode == 1, f"Expected exit 1 on broken baseline, got {proc.returncode}"
        assert out_md.is_file() and out_md.stat().st_size > 100
        body = out_md.read_text(encoding="utf-8")
        assert "`FAIL (" in body and "`PASS (" not in body
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # (b) Workflow ordering check: run_bot captures exit_code -> uploads -> posts comment -> enforces red exit
    wf = (REPO_ROOT / ".github" / "workflows" / "a2a-mcp-and-z3-gate.yml").read_text(encoding="utf-8")
    assert "baseline_exit: ${{ steps.run_bot.outputs.exit_code }}" in wf
    assert 'echo "exit_code=$rc" >> "$GITHUB_OUTPUT"' in wf
    assert wf.index("gh issue comment") < wf.index("Enforce Red Status on Baseline Failure")
    assert "needs.evaluate-isolated.outputs.baseline_exit != '0'" in wf
    return {"s1_subprocess_fail_closed": "PASS", "s1_workflow_order_check": "PASS"}


def test_mcp_jsonrpc() -> dict:
    r_parse = mcp.handle_jsonrpc_line("{not valid json")
    assert r_parse and r_parse["error"]["code"] == -32700

    r_arr = mcp.handle_jsonrpc_line("[]")
    assert r_arr and r_arr["error"]["code"] == -32600

    r_meth = mcp.handle_jsonrpc_line(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "does/not/exist"}))
    assert r_meth and r_meth["error"]["code"] == -32601

    r_plist = mcp.handle_jsonrpc_line(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": []}))
    assert r_plist and r_plist["error"]["code"] == -32602

    r_utool = mcp.handle_jsonrpc_line(json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "unknown_tool", "arguments": {}}}))
    assert r_utool and r_utool["error"]["code"] == -32602

    r_utopic = mcp.handle_jsonrpc_line(json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "query_solaris_specification", "arguments": {"topic": "nonexistent"}}}))
    assert r_utopic and r_utopic["error"]["code"] == -32602

    r_cert = mcp.handle_jsonrpc_line(json.dumps({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "get_verified_z3_certificate", "arguments": {}}}))
    assert r_cert and "result" in r_cert
    cert_obj = json.loads(r_cert["result"]["content"][0]["text"])
    assert cert_obj["digest_integrity_valid"] is True

    return {"mcp_jsonrpc_tests": "PASS", "cert_integrity_valid": True}


def main() -> int:
    out = {
        "status": "PASS",
        "ambassador": test_ambassador(),
        "s1": test_s1_workflow_and_subprocess_fail_closed(),
        "mcp": test_mcp_jsonrpc(),
    }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())