#!/usr/bin/env python3
"""
verify_full_byte_integrity.py (v1.2.3 — ZeroTruncationFullByteAuditRule Gate)
Pure Python stdlib integrity verifier reading 100% of bytes of every file in the repository:
  1. Reads every non-.git file from byte 0 to EOF (zero truncation).
  2. Verifies valid UTF-8 and absence of NUL bytes for all text extensions.
  3. Checks Python AST of audit/gate scripts (`scripts/*.py`, `labs/**/verify_*.py`,
     `labs/**/security_*.py`) to forbid slicing file-read buffers with upper integer bounds.
  4. Cryptographically verifies SHA-256 manifests:
     - labs/lab_02_ephemeral_decision_board/MANIFEST_SHA256.json
     - labs/lab_03_serverless_cognitive_qa/INSTANCE_PROVISION_MANIFEST.json
     - proofs/VERIFICATION_REPORT.json (recomputes canonical digest excluding solver_runtime_info & sha256)
     - RELEASE_MANIFEST_SHA256.json (when present, excluding self-reference)
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}
TEXT_EXTS = {
    ".md", ".txt", ".py", ".js", ".mjs", ".sh", ".command", ".json",
    ".yml", ".yaml", ".smt2", ".cypher", ".html", ".css", ".toml", ".cff",
}
TEXT_NAMES = {"LICENSE", "Dockerfile", ".gitignore", ".dockerignore", ".gcloudignore", ".mcp.json", ".zenodo.json"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_ast_for_file_truncation(py_path: Path, source: str) -> List[str]:
    """Flags obvious file-content truncation slices like `txt[:4000]` or `content[:1900]`."""
    findings: List[str] = []
    try:
        tree = ast.parse(source, filename=str(py_path))
    except SyntaxError as exc:
        findings.append(f"SYNTAX_ERROR:{exc.lineno}")
        return findings

    suspect_names = {"txt", "text", "content", "raw", "body", "doc", "docs", "file_text", "observations", "violations"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            sl = node.slice
            if sl.lower is None and isinstance(sl.upper, ast.Constant) and isinstance(sl.upper.value, int):
                # Allow tiny format slices <= 24 (e.g., digest prefix sha256[:16]) only on hash-like names
                target_id = node.value.id.lower() if isinstance(node.value, ast.Name) else ""
                if target_id in suspect_names and sl.upper.value >= 20:
                    findings.append(f"FORBIDDEN_BUFFER_SLICE:{target_id}[:{sl.upper.value}]@L{node.lineno}")
    return findings


def verify_manifest_dict(base_dir: Path, mapping: Dict[str, str], label: str, errors: List[str]) -> int:
    checked = 0
    for rel, expected in sorted(mapping.items()):
        fp = base_dir / rel
        if not fp.is_file():
            errors.append(f"{label}:MISSING_FILE:{rel}")
            continue
        actual = sha256_bytes(fp.read_bytes())
        checked += 1
        if actual.lower() != expected.lower():
            errors.append(f"{label}:SHA256_MISMATCH:{rel}")
    return checked


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    errors: List[str] = []
    total_files = 0
    total_bytes = 0
    ast_checked = 0
    manifests_verified: Dict[str, int] = {}

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fn in sorted(filenames):
            fp = Path(dirpath) / fn
            rel = str(fp.relative_to(root))
            raw = fp.read_bytes()  # Full 100% byte read — zero truncation
            total_files += 1
            total_bytes += len(raw)

            is_text = fp.suffix.lower() in TEXT_EXTS or fn in TEXT_NAMES
            if is_text:
                if b"\x00" in raw:
                    errors.append(f"NUL_BYTE_IN_TEXT:{rel}")
                    continue
                try:
                    decoded = raw.decode("utf-8")
                except UnicodeDecodeError as exc:
                    errors.append(f"INVALID_UTF8:{rel}:{exc.start}")
                    continue

                if fp.suffix == ".py" and (
                    rel.startswith("scripts/")
                    or fn.startswith("verify_")
                    or fn.startswith("security_")
                ):
                    ast_checked += 1
                    for hit in check_ast_for_file_truncation(fp, decoded):
                        errors.append(f"AST_AUDIT:{rel}:{hit}")

    # 1. Verify LAB-02 manifest
    m_lab02 = root / "labs/lab_02_ephemeral_decision_board/MANIFEST_SHA256.json"
    if m_lab02.is_file():
        d02 = json.loads(m_lab02.read_text(encoding="utf-8"))
        files_map = d02.get("files_sha256") or d02.get("files") or {}
        if isinstance(files_map, list):
            files_map = {item["path"]: item["sha256"] for item in files_map}
        manifests_verified["lab_02"] = verify_manifest_dict(m_lab02.parent, files_map, "LAB02_MANIFEST", errors)
    else:
        errors.append("LAB02_MANIFEST:MISSING")

    # 2. Verify LAB-03 manifest
    m_lab03 = root / "labs/lab_03_serverless_cognitive_qa/INSTANCE_PROVISION_MANIFEST.json"
    if m_lab03.is_file():
        d03 = json.loads(m_lab03.read_text(encoding="utf-8"))
        f03 = d03.get("files_sha256") or d03.get("files") or {}
        if isinstance(f03, list):
            f03 = {item["path"]: item["sha256"] for item in f03}
        manifests_verified["lab_03"] = verify_manifest_dict(m_lab03.parent, f03, "LAB03_MANIFEST", errors)
    else:
        errors.append("LAB03_MANIFEST:MISSING")

    # 3. Verify proofs/VERIFICATION_REPORT.json canonical digest & smt2 digest
    vr = root / "proofs/VERIFICATION_REPORT.json"
    smt2 = root / "proofs/solaris_axioms_v1_2.smt2"
    if vr.is_file() and smt2.is_file():
        vd = json.loads(vr.read_text(encoding="utf-8"))
        expected_smt_hash = vd.get("smt2_sha256", "")
        actual_smt_hash = sha256_bytes(smt2.read_bytes())
        if expected_smt_hash != actual_smt_hash:
            errors.append("VERIFICATION_REPORT:SMT2_SHA256_MISMATCH")
        core = {k: v for k, v in vd.items() if k not in {"sha256", "solver_runtime_info"}}
        recomp = sha256_bytes(json.dumps(core, ensure_ascii=False, sort_keys=True).encode("utf-8"))
        if vd.get("sha256") != recomp:
            errors.append("VERIFICATION_REPORT:CANONICAL_DIGEST_MISMATCH")
        manifests_verified["verification_report"] = 2
    else:
        errors.append("VERIFICATION_REPORT:MISSING")

    # 4. Verify RELEASE_MANIFEST_SHA256.json (skip only if --skip-release-manifest is passed)
    rel_m = root / "RELEASE_MANIFEST_SHA256.json"
    if "--skip-release-manifest" not in sys.argv:
        if rel_m.is_file():
            rm = json.loads(rel_m.read_text(encoding="utf-8"))
            fmap = rm.get("files_sha256") or {}
            manifests_verified["release_manifest"] = verify_manifest_dict(root, fmap, "RELEASE_MANIFEST", errors)
            # Also ensure no untracked repo file is missing from release manifest
            actual_files = set()
            for dp, dns, fns in os.walk(root):
                dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
                for f in fns:
                    r = str((Path(dp) / f).relative_to(root))
                    if r != "RELEASE_MANIFEST_SHA256.json":
                        actual_files.add(r)
            missing_from_manifest = sorted(actual_files - set(fmap.keys()))
            for mf in missing_from_manifest:
                errors.append(f"RELEASE_MANIFEST:UNLISTED_FILE:{mf}")
            merkle_recomp = sha256_bytes(
                "\n".join(f"{fmap[k]}  {k}" for k in sorted(fmap)).encode("utf-8")
            )
            if rm.get("release_merkle_root_sha256") and rm["release_merkle_root_sha256"] != merkle_recomp:
                errors.append("RELEASE_MANIFEST:MERKLE_ROOT_MISMATCH")
        else:
            errors.append("RELEASE_MANIFEST:MISSING")

    report: Dict[str, Any] = {
        "schema": "SolarisFullByteIntegrityReport/1.2.3",
        "files_read_full_bytes": total_files,
        "total_bytes_verified": total_bytes,
        "python_audit_files_ast_checked": ast_checked,
        "manifests_verified": manifests_verified,
        "error_count": len(errors),
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
