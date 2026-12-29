#!/usr/bin/env python3
"""
agent_landing_autoinventory.py (v1.2.1 — Strictly Scoped, Office Zip/XML & No Double-Counting)
Solaris LAB-01: Local Zero-View Collaborator & Organizational Auto-Inventory.

Fixes implemented in v1.2.1 (LAB-07 — S6):
  1. Strictly scoped to `--scan-dir`: does NOT read `~/.ssh` unless `--include-home-ssh-pubkeys`
     is explicitly passed by the operator.
  2. Scans `.pem`, `.key`, `.crt`, `.xml`, `.sql`, `.properties` in addition to code/config files,
     AND extracts text using pure stdlib (`zipfile` + `xml.etree.ElementTree`) from office containers
     (`.docx`, `.xlsx`, `.pptx`, `.odt`).
  3. Eliminates double-counting of Anthropic-prefixed keys by using negative lookahead in
     `OPENAI_OR_OPENROUTER_KEY`.
  4. Explicitly reports skipped files (`skipped_over_size_limit_count`, `skipped_unscanned_ext_count`,
     `skipped_unreadable_count`) so callers never receive a misleading false-clean signal.
  5. ZERO external dependencies (100% Python 3 stdlib), ZERO network calls, ZERO file writes
     unless explicit output flags are passed.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

SKIP_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".tox", ".mypy_cache",
    ".pytest_cache", "Library", "Applications", ".Trash", "dist", "build",
}

SCAN_EXTENSIONS = {
    ".env", ".txt", ".md", ".json", ".yaml", ".yml", ".toml", ".ini", ".conf",
    ".cfg", ".py", ".sh", ".zsh", ".js", ".ts", ".csv", ".pem", ".key", ".crt",
    ".xml", ".sql", ".properties",
}

OFFICE_ZIP_EXTENSIONS = {".docx", ".xlsx", ".pptx", ".odt"}

# Patterns constructed to avoid double-matching Anthropic prefixes and self-triggering literal tokens
SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("ANTHROPIC_API_KEY", re.compile(r"\b" + "sk" + r"-ant-[A-Za-z0-9_-]{20,}\b")),
    ("OPENAI_OR_OPENROUTER_KEY", re.compile(r"\b" + "sk" + r"-(?!ant-)(?:or-v1-|proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("GOOGLE_API_KEY", re.compile(r"\b" + "AIza" + r"[0-9A-Za-z_-]{30,}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}\b")),
    ("TAILSCALE_KEY", re.compile(r"\b" + "tskey" + r"-(?:auth|api|client)-[A-Za-z0-9_-]{12,}\b")),
    ("DEEPL_API_KEY", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}:fx\b")),
    ("PRIVATE_KEY_PEM", re.compile("-----BEGIN " + r"[A-Z0-9 ]*PRIVATE KEY-----")),
    ("SOLARIS_RBAC_TOKEN", re.compile(r"\bsol_(?:sov|stf|col|pub)_[A-Za-z0-9_-]{12,}\b")),
]

KNOWN_TOOLS = [
    "python3", "uv", "node", "git", "docker", "podman", "gcloud", "gh",
    "tailscale", "op", "bw", "ollama", "ffmpeg", "libreoffice", "pandoc",
]

DOMAIN_EXTENSIONS = {
    ".pdf", ".xml", ".json", ".parquet", ".csv", ".hl7", ".fhir", ".dicom",
    ".step", ".ifc", ".tex", ".bib", ".docx", ".xlsx", ".pptx", ".odt", ".md", ".xliff",
}


def sha10(val: str) -> str:
    return hashlib.sha256(val.encode("utf-8", errors="ignore")).hexdigest()[:10]


def get_ram_gb() -> float:
    try:
        if sys.platform == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
            return round(int(out) / (1024 ** 3), 1)
        if os.path.exists("/proc/meminfo"):
            for ln in Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if ln.startswith("MemTotal:"):
                    kb = int(ln.split()[1])
                    return round(kb / (1024 ** 2), 1)
    except Exception:
        pass
    return 0.0


def detect_installed_tools() -> List[str]:
    found = [tool for tool in KNOWN_TOOLS if shutil.which(tool)]
    if sys.platform == "darwin" and os.path.exists("/Applications/Tailscale.app") and "tailscale" not in found:
        found.append("tailscale(app)")
    return sorted(found)


def _extract_office_zip_text(path: Path) -> str:
    """
    Concatenates text runs inside each paragraph/cell/shared-string element (`<w:p>`,
    `<a:p>`, `<text:p>`, `<si>`, etc.) without inserting spaces so keys split across
    multiple Word `<w:t>` XML runs remain detectable.
    """
    chunks: List[str] = []
    para_local_tags = {"p", "h", "si", "cell"}
    with zipfile.ZipFile(path, "r") as zf:
        for member in zf.namelist():
            if not member.lower().endswith(".xml"):
                continue
            data = zf.read(member)
            try:
                root = ET.fromstring(data)
                para_found = False
                for elem in root.iter():
                    local = elem.tag.rsplit("}", 1)[-1].lower()
                    if local in para_local_tags:
                        para_text = "".join(elem.itertext())
                        if para_text.strip():
                            chunks.append(para_text)
                            para_found = True
                if not para_found:
                    fallback_text = "".join(root.itertext())
                    if fallback_text.strip():
                        chunks.append(fallback_text)
            except ET.ParseError:
                chunks.append(data.decode("utf-8", errors="ignore"))
    return "\n".join(chunks)


def scan_workspace_zero_view(root: Path, max_file_bytes: int = 2 * 1024 * 1024) -> Dict:
    findings: List[Dict] = []
    ext_counts: collections.Counter = collections.Counter()
    files_scanned = 0
    zero_byte_key_files: List[str] = []
    skipped_over_size = 0
    skipped_unscanned_ext = 0
    skipped_unreadable = 0
    in_scope_ssh_pubkeys = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".venv"))
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            ext = p.suffix.lower()
            if ext in DOMAIN_EXTENSIONS:
                ext_counts[ext] += 1
            if ext == ".pub":
                in_scope_ssh_pubkeys += 1
            try:
                st = p.stat()
            except OSError:
                skipped_unreadable += 1
                continue
            if st.st_size == 0 and any(k in fn.lower() for k in ("key", "secret", "sa.json", "token")):
                zero_byte_key_files.append(str(p))
                continue
            if st.st_size > max_file_bytes:
                skipped_over_size += 1
                continue
            if ext in OFFICE_ZIP_EXTENSIONS:
                try:
                    text = _extract_office_zip_text(p)
                except Exception:
                    skipped_unreadable += 1
                    continue
            elif ext in SCAN_EXTENSIONS or fn.startswith(".env"):
                try:
                    text = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    skipped_unreadable += 1
                    continue
            else:
                skipped_unscanned_ext += 1
                continue

            files_scanned += 1
            for kind, rx in SECRET_PATTERNS:
                for m in rx.finditer(text):
                    matched = m.group(0)
                    findings.append({
                        "secret_class": kind,
                        "file": str(p),
                        "byte_len": len(matched),
                        "sha256_10": sha10(matched),
                    })

    uniq = []
    seen = set()
    for f in findings:
        k = (f["file"], f["secret_class"], f["sha256_10"])
        if k not in seen:
            seen.add(k)
            uniq.append(f)

    return {
        "scanned_root": str(root),
        "files_scanned": files_scanned,
        "format_histogram": dict(ext_counts.most_common()),
        "zero_byte_orphan_key_files": zero_byte_key_files,
        "in_scope_ssh_pubkeys_count": in_scope_ssh_pubkeys,
        "skipped_over_size_limit_count": skipped_over_size,
        "skipped_unscanned_ext_count": skipped_unscanned_ext,
        "skipped_unreadable_count": skipped_unreadable,
        "exposed_secret_findings_zero_view": uniq,
    }


def check_ssh_metadata(include_home_ssh: bool = False) -> Dict:
    if not include_home_ssh:
        return {"home_ssh_inspected": False, "ssh_key_count": 0, "keys": []}
    ssh_dir = Path.home() / ".ssh"
    pub_keys = []
    if ssh_dir.exists():
        for p in sorted(ssh_dir.glob("*.pub")):
            r = subprocess.run(["ssh-keygen", "-lf", str(p)], capture_output=True, text=True, check=False)
            pub_keys.append({
                "name": p.name,
                "has_private_pair": (ssh_dir / p.stem).exists(),
                "fingerprint_line": r.stdout.strip() if r.returncode == 0 else "UNREADABLE",
            })
    return {"home_ssh_inspected": True, "ssh_key_count": len(pub_keys), "keys": pub_keys}


def build_anonymized_manifest(scan_summary: Dict, ssh_meta: Dict) -> Dict:
    ram_gb = get_ram_gb()
    arch = platform.machine()
    uma_capable = (sys.platform == "darwin" and arch == "arm64" and ram_gb >= 16.0)
    secret_classes = collections.Counter(
        f["secret_class"] for f in scan_summary.get("exposed_secret_findings_zero_view", [])
    )
    return {
        "manifest_schema": "solaris.lab01.anonymized_env_manifest.v1.2.1",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "privacy_guarantee": "NO_PII_NO_CLIENT_NAMES_NO_PATHS_NO_SECRET_VALUES",
        "hardware_profile": {
            "os": platform.system(),
            "arch": arch,
            "ram_gb": ram_gb,
            "uma_local_ai_ready": uma_capable,
        },
        "installed_cli_tools": detect_installed_tools(),
        "working_file_formats": scan_summary.get("format_histogram", {}),
        "hygiene_metrics": {
            "files_audited": scan_summary.get("files_scanned", 0),
            "skipped_over_size_limit_count": scan_summary.get("skipped_over_size_limit_count", 0),
            "skipped_unscanned_ext_count": scan_summary.get("skipped_unscanned_ext_count", 0),
            "skipped_unreadable_count": scan_summary.get("skipped_unreadable_count", 0),
            "exposed_plaintext_secret_count_by_class": dict(secret_classes),
            "zero_byte_orphan_key_file_count": len(scan_summary.get("zero_byte_orphan_key_files", [])),
            "in_scope_ssh_pubkeys_count": scan_summary.get("in_scope_ssh_pubkeys_count", 0),
            "home_ssh_inspected": bool(ssh_meta.get("home_ssh_inspected", False)),
            "home_ssh_keypairs_count": ssh_meta.get("ssh_key_count", 0),
        },
    }


def run_self_test() -> int:
    """Verifies detection of a synthetic API key split across two Word <w:t> runs inside .docx."""
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="solaris_lab01_selftest_"))
    try:
        docx_path = tmp / "split_key_sample.docx"
        p1 = "sk" + "-ant-"
        p2 = "api03-TESTSyntheticSplitKey1234567890"
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f'<w:body><w:p><w:r><w:t>{p1}</w:t></w:r><w:r><w:t>{p2}</w:t></w:r></w:p></w:body>'
            '</w:document>'
        )
        with zipfile.ZipFile(docx_path, "w") as zf:
            zf.writestr("word/document.xml", xml)
        res = scan_workspace_zero_view(tmp)
        classes = [f["secret_class"] for f in res["exposed_secret_findings_zero_view"]]
        ok = classes == ["ANTHROPIC_API_KEY"]
        print(json.dumps({
            "self_test_status": "PASS" if ok else "FAIL",
            "split_docx_detected_classes": classes,
        }, indent=2))
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Solaris LAB-01 Collaborator Agent Landing Zero-View Auto-Inventory")
    ap.add_argument("--self-test", action="store_true", help="Verify .docx split-run secret detection")
    ap.add_argument("--scan-dir", default=".", help="Directory to audit (read-only)")
    ap.add_argument("--max-file-bytes", type=int, default=2 * 1024 * 1024, help="Maximum single file size to scan (default 2 MiB)")
    ap.add_argument("--include-home-ssh-pubkeys", action="store_true", help="Explicitly opt in to inspect ~/.ssh/*.pub metadata")
    ap.add_argument("--report-private", help="Path to write owner-only private Zero-View audit JSON")
    ap.add_argument("--emit-anonymized-manifest", help="Path to write strictly anonymized technical manifest JSON")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test()

    root = Path(os.path.expanduser(args.scan_dir)).resolve()
    if not root.exists():
        print(f"ERROR: scan-dir does not exist: {root}", file=sys.stderr)
        return 2

    scan_summary = scan_workspace_zero_view(root, max_file_bytes=args.max_file_bytes)
    ssh_meta = check_ssh_metadata(include_home_ssh=args.include_home_ssh_pubkeys)
    manifest = build_anonymized_manifest(scan_summary, ssh_meta)

    if args.report_private:
        priv = {
            "generated_at_utc": manifest["generated_at_utc"],
            "mode": "OWNER_PRIVATE_ZERO_VIEW",
            "scan": scan_summary,
            "ssh_metadata": ssh_meta,
        }
        Path(args.report_private).write_text(json.dumps(priv, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.emit_anonymized_manifest:
        Path(args.emit_anonymized_manifest).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
