#!/usr/bin/env python3
"""
verify_smt2_verdicts.py (v1.2.2 — Dual-Solver Z3 + cvc5 & Per-Assertion Deletion+Negation Mutation Test)
Deterministic SMT-LIB v2.6 Verifier for Solaris Architecture Standard (P9 -> P1).

Upgrades in v1.2.2 (LAB-07 Round 3 — L2):
  - Runs `z3 -smt2` AND `cvc5` (CLI or Python API; required with `--require-cvc5`).
  - Any `unknown` verdict in either solver is treated as FAIL.
  - Parses top-level S-expressions while tracking `(push ...)` / `(pop ...)` depth to locate
    EVERY single system `(assert <expr>)` outside leaf check blocks.
  - With `--mutation-test`, mutates EVERY single system assertion individually by:
      (a) DELETION (assertion removed) AND
      (b) NEGATION (`(assert (not <expr>))`)
    and requires BOTH `Z3` AND `cvc5` (when enabled) to change >= 1 verdict relative to baseline!
  - Exit code 1 if any assertion deletion or negation survives in either solver.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

EXPECTED_OBLIGATION_COUNT = 29
LABEL_RX = re.compile(r"^([A-Za-z0-9_]+)\s+\(expect\s+(unsat|sat)\):$")


def parse_solver_output(raw_stdout: str) -> Dict[str, Any]:
    lines = [ln.strip().strip('"') for ln in raw_stdout.splitlines() if ln.strip()]
    verdicts: List[Dict[str, Any]] = []
    mismatches: List[Dict[str, Any]] = []
    unknowns: List[str] = []
    idx = 0
    while idx < len(lines):
        m = LABEL_RX.match(lines[idx])
        if m:
            name, expected = m.group(1), m.group(2)
            actual = lines[idx + 1] if (idx + 1) < len(lines) else "MISSING"
            if actual == "unknown":
                unknowns.append(name)
            ok = actual == expected
            rec = {"obligation": name, "expected": expected, "actual": actual, "matched": ok}
            verdicts.append(rec)
            if not ok:
                mismatches.append(rec)
            idx += 2
        else:
            idx += 1
    passed = (len(verdicts) == EXPECTED_OBLIGATION_COUNT) and (len(mismatches) == 0) and (len(unknowns) == 0)
    return {
        "status": "PASS" if passed else "FAIL",
        "expected_count": EXPECTED_OBLIGATION_COUNT,
        "verified_count": len(verdicts),
        "mismatch_count": len(mismatches),
        "unknown_count": len(unknowns),
        "unknowns": unknowns,
        "mismatches": mismatches,
        "verdicts": verdicts,
    }


def _find_top_level_forms(src: str) -> List[Tuple[int, int, str, str]]:
    """Returns list of `(start_idx, end_idx, command_head, full_text)` skipping comments."""
    forms: List[Tuple[int, int, str, str]] = []
    i = 0
    n = len(src)
    while i < n:
        ch = src[i]
        if ch.isspace():
            i += 1
            continue
        if ch == ";":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch == "(":
            start = i
            depth = 0
            in_str = False
            while i < n:
                c = src[i]
                if in_str:
                    if c == '"':
                        if i + 1 < n and src[i + 1] == '"':
                            i += 2
                            continue
                        in_str = False
                else:
                    if c == ";":
                        while i < n and src[i] != "\n":
                            i += 1
                        continue
                    if c == '"':
                        in_str = True
                    elif c == "(":
                        depth += 1
                    elif c == ")":
                        depth -= 1
                        if depth == 0:
                            i += 1
                            break
                i += 1
            txt = src[start:i]
            head_m = re.match(r"^\(\s*([^\s()]+)", txt)
            head = head_m.group(1).lower() if head_m else ""
            forms.append((start, i, head, txt))
        else:
            i += 1
    return forms


def find_system_assertions(src: str) -> List[Dict[str, Any]]:
    """
    Finds every `(assert ...)` that is NOT inside a leaf `(push ... check-sat ... pop)` block.
    """
    forms = _find_top_level_forms(src)
    # Mark push/pop scopes that contain `check-sat` directly without nested `push`
    stack: List[Tuple[int, bool, bool]] = []  # (form_idx, has_child_push, has_check_sat)
    leaf_form_indices = set()
    for idx, (_, _, head, _) in enumerate(forms):
        if head == "push":
            if stack:
                p_idx, _, p_chk = stack[-1]
                stack[-1] = (p_idx, True, p_chk)
            stack.append((idx, False, False))
        elif head == "check-sat":
            if stack:
                p_idx, p_child, _ = stack[-1]
                stack[-1] = (p_idx, p_child, True)
        elif head == "pop" and stack:
            p_idx, has_child, has_chk = stack.pop()
            if has_chk and not has_child:
                for k in range(p_idx, idx + 1):
                    leaf_form_indices.add(k)

    assertions: List[Dict[str, Any]] = []
    for idx, (s, e, head, txt) in enumerate(forms):
        if head == "assert" and idx not in leaf_form_indices:
            body = txt[len(txt) - len(txt.lstrip()):]
            inner = re.sub(r"^\(\s*assert\s+", "", body, count=1)[:-1].strip()
            line_no = src.count("\n", 0, s) + 1
            assertions.append({
                "index": len(assertions) + 1,
                "line": line_no,
                "start": s,
                "end": e,
                "inner": inner,
                "full": txt,
            })
    return assertions


def _run_solver(cmd: List[str], smt_path: Path) -> Tuple[int, str, str]:
    proc = subprocess.run(cmd + [str(smt_path)], capture_output=True, text=True, timeout=30, check=False)
    return proc.returncode, proc.stdout, proc.stderr


def _run_cvc5_python(smt_path: Path) -> Tuple[bool, str, str]:
    try:
        import cvc5  # type: ignore
    except ImportError:
        return False, "", "cvc5 Python package not installed"
    tm = cvc5.TermManager()
    solver = cvc5.Solver(tm)
    parser = cvc5.InputParser(solver)
    parser.setFileInput(cvc5.InputLanguage.SMT_LIB_2_6, str(smt_path))
    sm = parser.getSymbolManager()
    buf = io.StringIO()
    while True:
        cmd = parser.nextCommand()
        if cmd.isNull():
            break
        res = cmd.invoke(solver, sm)
        if res:
            buf.write(res)
    return True, buf.getvalue(), ""


def _verdict_map(res: Dict[str, Any]) -> Dict[str, str]:
    return {v["obligation"]: v["actual"] for v in res["verdicts"]}


def _run_cvc5_any(smt_path: Path, cvc5_bin: str | None) -> Dict[str, Any] | None:
    if cvc5_bin:
        rc, out, err = _run_solver([cvc5_bin, "--lang=smt2"], smt_path)
        if rc != 0:
            return {"status": "FAIL", "error": err[:300], "verdicts": [], "unknown_count": 0, "verified_count": 0}
        res = parse_solver_output(out)
        res["mode"] = "cli"
        return res
    ok, out, _ = _run_cvc5_python(smt_path)
    if not ok:
        return None
    res = parse_solver_output(out)
    res["mode"] = "python_api"
    return res


def run_per_assertion_mutation_test(
    smt_path: Path,
    z3_bin: str,
    cvc5_bin: str | None,
    require_cvc5: bool,
    base_z3_map: Dict[str, str],
    base_cvc5_map: Dict[str, str] | None,
) -> Dict[str, Any]:
    src = smt_path.read_text(encoding="utf-8")
    assertions = find_system_assertions(src)
    if not assertions:
        return {"status": "FAIL", "error": "No system assertions found."}

    survived_del_z3: List[str] = []
    survived_neg_z3: List[str] = []
    survived_del_cvc5: List[str] = []
    survived_neg_cvc5: List[str] = []
    del_killed_z3 = 0
    neg_killed_z3 = 0
    del_killed_cvc5 = 0
    neg_killed_cvc5 = 0

    with tempfile.TemporaryDirectory(prefix="solaris_mut_") as td:
        td_p = Path(td)
        for item in assertions:
            tag = f"A{item['index']:02d}@L{item['line']}"
            # Deletion mutant
            del_src = src[: item["start"]] + "; [DELETED MUTANT]\n" + src[item["end"] :]
            del_file = td_p / f"del_{item['index']}.smt2"
            del_file.write_text(del_src, encoding="utf-8")
            _, z_out, _ = _run_solver([z3_bin, "-smt2"], del_file)
            z_map = _verdict_map(parse_solver_output(z_out))
            if any(z_map.get(k) != v for k, v in base_z3_map.items()):
                del_killed_z3 += 1
            else:
                survived_del_z3.append(tag)
            if base_cvc5_map is not None:
                c_res = _run_cvc5_any(del_file, cvc5_bin)
                c_map = _verdict_map(c_res) if c_res else {}
                if any(c_map.get(k) != v for k, v in base_cvc5_map.items()):
                    del_killed_cvc5 += 1
                else:
                    survived_del_cvc5.append(tag)

            # Negation mutant
            neg_src = src[: item["start"]] + f"(assert (not {item['inner']}))" + src[item["end"] :]
            neg_file = td_p / f"neg_{item['index']}.smt2"
            neg_file.write_text(neg_src, encoding="utf-8")
            _, z_out_n, _ = _run_solver([z3_bin, "-smt2"], neg_file)
            z_map_n = _verdict_map(parse_solver_output(z_out_n))
            if any(z_map_n.get(k) != v for k, v in base_z3_map.items()):
                neg_killed_z3 += 1
            else:
                survived_neg_z3.append(tag)
            if base_cvc5_map is not None:
                c_res_n = _run_cvc5_any(neg_file, cvc5_bin)
                c_map_n = _verdict_map(c_res_n) if c_res_n else {}
                if any(c_map_n.get(k) != v for k, v in base_cvc5_map.items()):
                    neg_killed_cvc5 += 1
                else:
                    survived_neg_cvc5.append(tag)

    cvc5_ok = True
    if base_cvc5_map is not None:
        cvc5_ok = (len(survived_del_cvc5) == 0) and (len(survived_neg_cvc5) == 0)
    elif require_cvc5:
        cvc5_ok = False

    passed = (len(survived_del_z3) == 0) and (len(survived_neg_z3) == 0) and cvc5_ok
    return {
        "status": "PASS" if passed else "FAIL",
        "mode": "per_assertion_deletion_and_negation_dual_solver",
        "total_system_assertions": len(assertions),
        "deletion_killed_z3": f"{del_killed_z3}/{len(assertions)}",
        "negation_killed_z3": f"{neg_killed_z3}/{len(assertions)}",
        "deletion_killed_cvc5": f"{del_killed_cvc5}/{len(assertions)}" if base_cvc5_map is not None else "SKIPPED",
        "negation_killed_cvc5": f"{neg_killed_cvc5}/{len(assertions)}" if base_cvc5_map is not None else "SKIPPED",
        "survived_deletions_z3": survived_del_z3,
        "survived_negations_z3": survived_neg_z3,
        "survived_deletions_cvc5": survived_del_cvc5,
        "survived_negations_cvc5": survived_neg_cvc5,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Dual-solver SMT-LIB v2.6 verifier & per-assertion mutation tester")
    ap.add_argument("smt2_path", nargs="?", default="proofs/solaris_axioms_v1_2.smt2")
    ap.add_argument("--require-cvc5", action="store_true", help="Fail if cvc5 is not installed")
    ap.add_argument("--mutation-test", action="store_true", help="Mutate EVERY system assertion by deletion AND negation in Z3 and cvc5")
    args = ap.parse_args()

    smt_path = Path(args.smt2_path).resolve()
    if not smt_path.is_file():
        print(json.dumps({"status": "FAIL", "error": f"Missing file: {smt_path}"}))
        return 1

    z3_bin = shutil.which("z3")
    if not z3_bin:
        print(json.dumps({"status": "FAIL", "error": "z3 binary not found in PATH"}))
        return 1

    rc, out, err = _run_solver([z3_bin, "-smt2"], smt_path)
    if rc != 0:
        print(json.dumps({"status": "FAIL", "solver": "z3", "stderr": err[:400]}))
        return 1
    z3_res = parse_solver_output(out)
    result: Dict[str, Any] = {"status": z3_res["status"], "z3": z3_res}

    cvc5_bin = shutil.which("cvc5")
    cvc5_res = _run_cvc5_any(smt_path, cvc5_bin)
    if cvc5_res is not None:
        result["cvc5"] = cvc5_res
        if cvc5_res["status"] != "PASS":
            result["status"] = "FAIL"
    else:
        result["cvc5"] = {"status": "SKIPPED", "reason": "cvc5 not installed"}
        if args.require_cvc5:
            result["status"] = "FAIL"

    if args.mutation_test:
        mut = run_per_assertion_mutation_test(
            smt_path,
            z3_bin,
            cvc5_bin,
            args.require_cvc5,
            _verdict_map(z3_res),
            _verdict_map(cvc5_res) if cvc5_res is not None and cvc5_res.get("verdicts") else None,
        )
        result["mutation_test"] = mut
        if mut["status"] != "PASS":
            result["status"] = "FAIL"

    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())