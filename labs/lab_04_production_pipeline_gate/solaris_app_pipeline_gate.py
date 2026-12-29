#!/usr/bin/env python3
"""
solaris_app_pipeline_gate.py (v1.2.1 — Clean Standalone 6-Gate G0..G5 Verifier)
Executable, zero-dependency Python 3 stdlib verification gate for web applications.

Gates (6/6):
  - G0: Architecture & collision check (AST syntax, local import cycles, no .venv/node_modules bloat).
  - G1: Static security & hygiene check (py_compile, secret patterns, XSS sinks, no external CDN tags).
  - G2: Optional ephemeral local HTTP smoke test & server-side meeting redaction check (synthetic canaries).
  - G3: Optional EU serverless UI QA delegation (`LAB-03`, skipped explicitly in `--mode static-only`).
  - G4: Reproducibility & documentation check (README/KARTA presence, zero hardcoded workstation paths).
  - G5: Deterministic SHA-256 staging certificate emission (`strefa='ROBOCZA'`, `approved_by_hitl=False`).
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import py_compile
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

EXCLUDE_PARTS = {".git", "__pycache__", ".DS_Store", "raporty_weryfikacyjne", ".pytest_cache"}
FORBIDDEN_DIR_NAMES = {".venv", "node_modules"}

SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("google_api_key", re.compile("AIza" + r"[0-9A-Za-z\-_]{25,}")),
    ("openai_key", re.compile(r"\b" + "sk" + r"-[a-zA-Z0-9]{20,}")),
    ("private_key_block", re.compile("BEGIN " + r"(?:RSA|OPENSSH|EC|PRIVATE) KEY")),
]

XSS_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("innerHTML_assign", re.compile(r"\.innerHTML\s*=")),
    ("outerHTML_assign", re.compile(r"\.outerHTML\s*=")),
    ("document_write", re.compile(r"\bdocument\.write\s*\(")),
    ("eval_call", re.compile(r"(?<![.\w])eval\s*\(")),
]

EXTERNAL_TAG_RE = re.compile(r"""(?:src|href)\s*=\s*["'](https?://[^"']+)["']""", re.IGNORECASE)

SYNTHETIC_MEETING_DENYLIST: List[Tuple[str, re.Pattern[str]]] = [
    ("synthetic_nda", re.compile(r"SYNTHETIC-NDA-\d+", re.IGNORECASE)),
    ("rfc5737_ip", re.compile(r"\b198\.51\.100\.\d{1,3}\b")),
    ("canary_host", re.compile(r"canary-vault\.example\.invalid", re.IGNORECASE)),
    ("synthetic_enclave", re.compile(r"ENKLAWA-SYNTETYCZNA-TAJNA", re.IGNORECASE)),
]


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _detect_py_cycles(graph: Dict[str, Set[str]]) -> List[List[str]]:
    visited: Set[str] = set()
    stack: List[str] = []
    in_stack: Set[str] = set()
    cycles: List[List[str]] = []

    def dfs(node: str) -> None:
        visited.add(node)
        stack.append(node)
        in_stack.add(node)
        for nxt in sorted(graph.get(node, ())):
            if nxt not in graph:
                continue
            if nxt not in visited:
                dfs(nxt)
            elif nxt in in_stack:
                idx = stack.index(nxt)
                cycles.append(stack[idx:] + [nxt])
        stack.pop()
        in_stack.remove(node)

    for n in sorted(graph):
        if n not in visited:
            dfs(n)
    return cycles


def _stop_proc_group(proc: Optional[subprocess.Popen[Any]]) -> None:
    if proc is None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=5)
    except Exception:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass


def gate_g0(app_dir: Path) -> Dict[str, Any]:
    t0 = time.monotonic()
    py_files: List[Path] = []
    forbidden_dirs: List[str] = []
    ast_errors: List[str] = []
    for item in sorted(app_dir.rglob("*")):
        rel = item.relative_to(app_dir)
        if any(p in EXCLUDE_PARTS for p in rel.parts):
            continue
        if item.is_dir() and item.name in FORBIDDEN_DIR_NAMES:
            forbidden_dirs.append(str(rel))
            continue
        if item.is_file() and item.suffix == ".py" and not any(p in FORBIDDEN_DIR_NAMES for p in rel.parts):
            py_files.append(item)
    stems = {p.stem for p in py_files}
    graph: Dict[str, Set[str]] = {p.stem: set() for p in py_files}
    for pf in py_files:
        try:
            tree = ast.parse(pf.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as exc:
            ast_errors.append(f"{pf.relative_to(app_dir)}: {exc.msg}")
            continue
        for node in ast.walk(tree):
            mods = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) else (
                [node.module.split(".")[0]] if isinstance(node, ast.ImportFrom) and node.module else []
            )
            for mod in mods:
                if mod in stems and mod != pf.stem:
                    graph[pf.stem].add(mod)
    cycles = _detect_py_cycles(graph)
    passed = not forbidden_dirs and not ast_errors and not cycles
    return {"gate": "G0_Architecture_And_Collision", "passed": passed, "duration_sec": round(time.monotonic() - t0, 3), "python_modules": len(py_files), "ast_errors": ast_errors, "import_cycles": cycles, "forbidden_env_dirs": forbidden_dirs}


def gate_g1(app_dir: Path) -> Dict[str, Any]:
    t0 = time.monotonic()
    node_bin = shutil.which("node")
    py_err: List[str] = []
    js_err: List[str] = []
    sec_hits: List[str] = []
    xss_hits: List[str] = []
    cdn_hits: List[str] = []
    for item in sorted(app_dir.rglob("*")):
        rel = item.relative_to(app_dir)
        if any(p in EXCLUDE_PARTS or p in FORBIDDEN_DIR_NAMES for p in rel.parts) or not item.is_file():
            continue
        if item.suffix == ".py":
            try:
                py_compile.compile(str(item), doraise=True)
            except py_compile.PyCompileError as exc:
                py_err.append(f"{rel}: {exc.msg}")
        elif item.suffix in (".js", ".mjs") and node_bin:
            pr = subprocess.run([node_bin, "--check", str(item)], capture_output=True, text=True, check=False)
            if pr.returncode != 0:
                js_err.append(f"{rel}: {pr.stderr.strip()[:200]}")
        if item.suffix.lower() not in (".py", ".js", ".mjs", ".html", ".css", ".json", ".sh", ".yml", ".yaml"):
            continue
        txt = item.read_text(encoding="utf-8", errors="replace")
        for lbl, rx in SECRET_PATTERNS:
            if rx.search(txt):
                sec_hits.append(f"{rel}: {lbl}")
        if item.suffix.lower() in (".js", ".mjs", ".html"):
            for lbl, rx in XSS_PATTERNS:
                if rx.search(txt):
                    xss_hits.append(f"{rel}: {lbl}")
        if item.suffix.lower() == ".html":
            for m in EXTERNAL_TAG_RE.finditer(txt):
                host = (urllib.parse.urlparse(m.group(1)).hostname or "").lower()
                if host not in ("", "127.0.0.1", "localhost"):
                    cdn_hits.append(f"{rel}: {host}")
    passed = not (py_err or js_err or sec_hits or xss_hits or cdn_hits)
    return {"gate": "G1_Static_Security_And_Syntax", "passed": passed, "duration_sec": round(time.monotonic() - t0, 3), "py_syntax_errors": py_err, "js_syntax_errors": js_err, "secret_hits": sec_hits, "xss_hits": xss_hits, "external_cdn_hits": cdn_hits}


def gate_g2(app_dir: Path, spawn_cmd: str, api_meeting_path: str) -> Dict[str, Any]:
    t0 = time.monotonic()
    if not spawn_cmd:
        return {"gate": "G2_Local_API_And_Redaction_Smoke", "passed": True, "skipped": True, "duration_sec": 0.0}
    tmp_copy = Path(f"/tmp/solaris_lab04_{uuid.uuid4().hex[:8]}")
    port = _pick_free_port()
    proc: Optional[subprocess.Popen[Any]] = None
    try:
        shutil.copytree(app_dir, tmp_copy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", "node_modules"))
        cmd = spawn_cmd.replace("{PORT}", str(port)).replace("{APP_COPY}", str(tmp_copy))
        proc = subprocess.Popen(shlex.split(cmd), cwd=str(tmp_copy), stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        base_url = f"http://127.0.0.1:{port}"
        ok_boot = False
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(base_url, timeout=2) as r:
                    if r.status == 200:
                        ok_boot = True
                        break
            except Exception:
                time.sleep(0.25)
        if not ok_boot:
            return {"gate": "G2_Local_API_And_Redaction_Smoke", "passed": False, "error": "App failed to boot within 12s"}
        leaks: List[str] = []
        if api_meeting_path:
            with urllib.request.urlopen(urllib.parse.urljoin(base_url + "/", api_meeting_path.lstrip("/")), timeout=5) as rm:
                body = rm.read().decode("utf-8", errors="replace")
                json.loads(body)
                leaks = [lbl for lbl, rx in SYNTHETIC_MEETING_DENYLIST if rx.search(body)]
        passed = not leaks
        return {"gate": "G2_Local_API_And_Redaction_Smoke", "passed": passed, "duration_sec": round(time.monotonic() - t0, 3), "leaks": leaks}
    finally:
        _stop_proc_group(proc)
        shutil.rmtree(tmp_copy, ignore_errors=True)


def gate_g3(mode: str) -> Dict[str, Any]:
    if mode == "static-only":
        return {"gate": "G3_Cloud_EU_Cognitive_UI_QA", "passed": True, "skipped": True, "reason": "static-only mode (EU Cloud Run delegated to LAB-03)", "duration_sec": 0.0}
    return {"gate": "G3_Cloud_EU_Cognitive_UI_QA", "passed": False, "reason": "Configure adopter GCP project and run labs/lab_03_serverless_cognitive_qa/cloud_ue/uruchom_test_kopii_w_cloud_run_eu.py"}


def gate_g4(app_dir: Path, require_docs: bool) -> Dict[str, Any]:
    t0 = time.monotonic()
    has_docs = (app_dir / "README.md").is_file() or (app_dir / "KARTA_LABORATORIUM.md").is_file()
    workstation_paths: List[str] = []
    for item in sorted(app_dir.rglob("*")):
        rel = item.relative_to(app_dir)
        if any(p in EXCLUDE_PARTS or p in FORBIDDEN_DIR_NAMES for p in rel.parts) or not item.is_file():
            continue
        if item.suffix.lower() in (".py", ".js", ".mjs", ".sh"):
            if ("/" + "Users" + "/") in item.read_text(encoding="utf-8", errors="replace"):
                workstation_paths.append(str(rel))
    passed = (has_docs if require_docs else True) and not workstation_paths
    return {"gate": "G4_Reproducibility_And_Docs", "passed": passed, "duration_sec": round(time.monotonic() - t0, 3), "has_docs": has_docs, "hardcoded_user_paths": workstation_paths}


def main() -> int:
    ap = argparse.ArgumentParser(description="Solaris LAB-04 Standalone 6-Gate Pipeline (G0-G5)")
    ap.add_argument("--app-dir", required=True)
    ap.add_argument("--spawn-cmd", default="")
    ap.add_argument("--api-meeting-path", default="")
    ap.add_argument("--mode", choices=["static-only", "full-cloud-eu"], default="static-only")
    ap.add_argument("--require-docs", action="store_true")
    args = ap.parse_args()

    app_dir = Path(args.app_dir).resolve()
    g0 = gate_g0(app_dir)
    g1 = gate_g1(app_dir)
    g2 = gate_g2(app_dir, args.spawn_cmd, args.api_meeting_path)
    g3 = gate_g3(args.mode)
    g4 = gate_g4(app_dir, args.require_docs)

    pre_g5 = [g0, g1, g2, g3, g4]
    pre_ok = all(bool(g["passed"]) for g in pre_g5)
    canon_bytes = json.dumps(pre_g5, ensure_ascii=False, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(canon_bytes).hexdigest()
    g5 = {
        "gate": "G5_Staging_Certificate_Emission",
        "passed": pre_ok,
        "strefa": "ROBOCZA",
        "approved_by_hitl": False,
        "requires_gate": "HumanOverrideGate",
        "sha256": digest,
    }
    gates = pre_g5 + [g5]
    executed_gates = [g for g in gates if not g.get("skipped", False)]
    skipped_gates = [g for g in gates if g.get("skipped", False)]
    passed_executed_cnt = sum(1 for g in executed_gates if g["passed"])
    out = {
        "schema": "SolarisLab04PipelineReport/1.2.3",
        "app": app_dir.name,
        "gates_total": len(gates),
        "gates_executed": len(executed_gates),
        "gates_skipped": len(skipped_gates),
        "skipped_gate_names": [g["gate"] for g in skipped_gates],
        "gates_passed_executed": f"{passed_executed_cnt}/{len(executed_gates)}",
        "all_executed_passed": passed_executed_cnt == len(executed_gates),
        "gates": gates,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out["all_executed_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
