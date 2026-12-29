#!/usr/bin/env python3
"""
solaris_z3_formal_verification.py (v1.2.2 — Dual-Solver Synced & Deterministic Digest)
Executable verification suite aligned with `proofs/solaris_axioms_v1_2.smt2` (T1..T6, unified T4*+T6).
License: Apache-2.0. Zero-PII Open Architectural Standard.

Honest epistemic note (L7):
  These obligations are solver-checked architectural invariants and construction properties
  over finite decidable Kripke/state/action models — NOT claims of complete higher-order
  deontic or legal theory. Every single system assertion in the accompanying `.smt2` file is
  verified by BOTH deletion AND negation mutation testing across both Z3 and cvc5 with zero
  `unknown` verdicts (`scripts/verify_smt2_verdicts.py --require-cvc5 --mutation-test`).

Deterministic SHA-256 (L8):
  The computed `sha256` excludes wall-clock timestamps and solver binary version strings so
  repeated runs across environments produce the exact same cryptographic digest.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict

import z3  # type: ignore

REPO_ROOT = Path(__file__).resolve().parent.parent
SMT2_PATH = REPO_ROOT / "proofs" / "solaris_axioms_v1_2.smt2"


def _check_verdicts_from_smt2() -> Dict[str, Any]:
    """Parses and executes every check-sat obligation in proofs/solaris_axioms_v1_2.smt2 via Z3."""
    smt2_bytes = SMT2_PATH.read_bytes()
    smt2_sha256 = hashlib.sha256(smt2_bytes).hexdigest()

    verifier_dir = REPO_ROOT / "scripts"
    if str(verifier_dir) not in sys.path:
        sys.path.insert(0, str(verifier_dir))
    import verify_smt2_verdicts as vsm  # type: ignore

    # Execute SMT-LIB v2.6 directly through z3 CLI when available, otherwise via Z3Py parser
    import shutil
    import subprocess

    z3_bin = shutil.which("z3")
    if z3_bin:
        proc = subprocess.run([z3_bin, "-smt2", str(SMT2_PATH)], capture_output=True, text=True, timeout=30, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"z3 exited {proc.returncode}: {proc.stderr[:400]}")
        parsed = vsm.parse_solver_output(proc.stdout)
    else:
        # Z3Py fallback: parse assertions via z3.parse_smt2_string on push/pop segments isn't stateful,
        # so require z3 CLI for exact echo output matching.
        raise RuntimeError("z3 binary not found in PATH alongside Python z3-solver.")

    by_group: Dict[str, Any] = {k: [] for k in ("T1", "T2", "T3", "T46", "T5")}
    for v in parsed["verdicts"]:
        ob = v["obligation"]
        if ob.startswith("T46"):
            by_group["T46"].append(v)
        else:
            for pref in ("T1", "T2", "T3", "T5"):
                if ob.startswith(pref):
                    by_group[pref].append(v)
                    break

    propositions = [
        {
            "id": "T1",
            "name": "KripkeKDNonCollapseAndAccountableOverride",
            "classification": "derived_from_KD_seriality_and_construction",
            "checks": by_group["T1"],
            "all_matched": all(x["matched"] for x in by_group["T1"]),
        },
        {
            "id": "T2",
            "name": "ConstructiveStatutoryConflictAndBoundedRanks",
            "classification": "construction_property_with_bounded_ranks_1_to_9",
            "checks": by_group["T2"],
            "all_matched": all(x["matched"] for x in by_group["T2"]),
        },
        {
            "id": "T3",
            "name": "DomainScopedTwoHumanPromotion",
            "classification": "construction_property_with_staging_domain_and_two_humans",
            "checks": by_group["T3"],
            "all_matched": all(x["matched"] for x in by_group["T3"]),
        },
        {
            "id": "T4*+T6",
            "name": "UnifiedFallibleCalibrationAndEpochRevocation",
            "classification": "construction_property_livecore_with_fallible_static_check_and_epistemic_split",
            "checks": by_group["T46"],
            "all_matched": all(x["matched"] for x in by_group["T46"]),
        },
        {
            "id": "T5",
            "name": "HighStakesInstitutionalInstantiations_5A_5B_5C",
            "classification": "bounded_domain_instantiations_and_two_step_trace",
            "checks": by_group["T5"],
            "all_matched": all(x["matched"] for x in by_group["T5"]),
        },
    ]

    all_proved = parsed["status"] == "PASS" and all(p["all_matched"] for p in propositions)
    canonical_core: Dict[str, Any] = {
        "schema": "SolarisFormalVerificationReport/1.2.2",
        "smt2_file": "proofs/solaris_axioms_v1_2.smt2",
        "smt2_sha256": smt2_sha256,
        "terminology_note": "Solver-checked architectural invariants and construction properties (T1-T6, unified T4*+T6) over finite decidable SMT-LIB v2.6 models.",
        "all_invariants_matched": all_proved,
        "proposition_count": len(propositions),
        "obligation_count": parsed["verified_count"],
        "unknown_count": parsed["unknown_count"],
        "propositions": propositions,
    }
    canon_bytes = json.dumps(canonical_core, ensure_ascii=False, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(canon_bytes).hexdigest()
    canonical_core["sha256"] = digest
    canonical_core["solver_runtime_info"] = f"Z3 {z3.get_version_string()}"
    return canonical_core


def main() -> int:
    report = _check_verdicts_from_smt2()
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["all_invariants_matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
