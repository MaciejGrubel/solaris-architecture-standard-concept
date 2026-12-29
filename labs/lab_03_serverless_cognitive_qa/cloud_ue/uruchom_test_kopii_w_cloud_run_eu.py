#!/usr/bin/env python3
"""
uruchom_test_kopii_w_cloud_run_eu.py (v1.2.2 — Strict Allowlist Canary Packaging & Self-Test)
Uruchamia odizolowany test `L1 + L2 + L3` na kopii aplikacji LAB-02
wewnątrz bezserwerowego `Cloud Run Job` (`solaris-qa-agent-eu`, region `europe-west4`).

Gwarancje bezpieczeństwa (`S2`):
  - ZERO modyfikacji w oryginale `LAB-02` (wyłącznie odczyt).
  - W domyślnym trybie kanarkowym (`allow_real_state=False`) obowiązuje **ścisła allowlista plików**:
    do archiwum trafiają wyłącznie bezpieczne pliki źródłowe z `app/`, `narzedzia/`,
    `profile_szablony/board_profile.json` oraz root `README.md`/`KARTA_LABORATORIUM.md`.
    Katalog `dane/**`, kopie `.bak/.orig/.tmp/.sqlite/.db/.jsonl/.log`, pliki ukryte oraz bez
    rozszerzenia (`id_rsa`) nigdy nie trafiają do paczki.
  - Blok `<script id="offline-bootstrap-state">` w `app/index.html` jest deterministycznie
    podmieniany w pamięci na syntetyczny stan kanarkowy (błąd jeśli znacznik nie istnieje).
  - `--self-test` sprawdza w izolacji, że znacznik kanarkowy umieszczony w 6 miejscach zapisu
    nie występuje w żadnym bajcie spakowanego archiwum.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

SCRIPT_DIR = Path(__file__).resolve().parent
LAB03_ROOT = SCRIPT_DIR.parent
DEFAULT_LAB02_DIR = LAB03_ROOT.parent / "lab_02_ephemeral_decision_board"
DEFAULT_OUT_DIR = LAB03_ROOT / "raporty_weryfikacyjne" / "przebieg_cloud_run_eu_lab02"

_CANARY_EXACT_ALLOWED_REL_PATHS = frozenset({
    "KARTA_LABORATORIUM.md",
    "README.md",
    "app/board_engine.js",
    "app/index.html",
    "app/styles.css",
    "app/voice_controller.js",
    "narzedzia/most_drawio_lab02.py",
    "narzedzia/provision_isolated_instance.py",
    "narzedzia/security_guard_lab02.py",
    "narzedzia/uruchom_plansze_lab02.py",
    "narzedzia/zbuduj_stan_startowy.py",
    "profile_szablony/board_profile.json",
})
_BOOTSTRAP_SCRIPT_RX = re.compile(
    r'(<script\b[^>]*\bid=["\']offline-bootstrap-state["\'][^>]*>)(.*?)(</script>)',
    re.DOTALL | re.IGNORECASE,
)


def _build_canary_lab02_state() -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "schema": "SolarisBoardState/2.0",
        "revision": 1,
        "updated_at": now_iso,
        "profile": {
            "profile_id": "qa_canary_cloud_run_eu",
            "board_title": "LAB-02 — Adaptacyjna Plansza Operacyjna (Kopia Testowa Cloud Run UE)",
            "board_subtitle": "Test autonomicznego Agenta QA | DualLayerLexicon | MeetingRedactionGuard",
            "extra_redaction_patterns": ["198\\.51\\.100\\.77", "private\\s*axiom\\s*canary"],
        },
        "items": [
            {
                "id": "canary_arch_p8_root",
                "item_type": "ARCH",
                "level": 8,
                "project_col": "solaris",
                "visibility_zone": "MEETING_SAFE",
                "rbac_min_tier": 1,
                "nda_restricted": False,
                "modes": ["BG"],
                "role": "Architektura",
                "category": "Aksjologia",
                "title_pl": "Logos — Korzeń Spójności (P8)",
                "label_pl": "Logos — Korzeń Spójności (P8)",
                "exec_symbol": "AxiomRoot",
                "summary": "Nadrzędny punkt odniesienia hierarchii P8 -> P7 -> P6.",
                "context_extended": "Ten węzeł testowy reprezentuje bezpieczny rdzeń architektury widoczny w trybie Pełnym i Spotkanie.",
                "status": "ACTIVE",
                "human_decision": {"status": "PENDING", "action": None, "note": "", "decided_at": None, "decided_by": None},
                "layout_a0": {"x": 220, "y": 170, "w": 220, "h": 92},
            },
            {
                "id": "canary_priv_p4_redaction",
                "item_type": "TASK",
                "level": 4,
                "project_col": "owner_private",
                "visibility_zone": "FULL_ONLY",
                "rbac_min_tier": 4,
                "nda_restricted": True,
                "modes": ["HITL"],
                "role": "Strefa Prywatna (Kanarek)",
                "category": "Zadanie prywatne",
                "title_pl": "KANAREK NODE-VAULT-B — Private Axiom Canary (198.51.100.77)",
                "label_pl": "KANAREK NODE-VAULT-B — 198.51.100.77",
                "exec_symbol": "AirGappedConfidentialVault",
                "summary": "Sztuczny rekord testowy: musi zniknąć w trybie Spotkanie.",
                "context_extended": "Wyłącznie syntetyczne znaczniki kanarkowe (NODE-VAULT-B, Private Axiom Canary, 198.51.100.77).",
                "status": "ACTIVE",
                "human_decision": {"status": "PENDING", "action": None, "note": "", "decided_at": None, "decided_by": None},
                "layout_a0": {"x": 820, "y": 750, "w": 220, "h": 92},
            },
        ],
        "edges": [],
        "traces": [],
        "annotations": [],
        "contradictions": [],
        "waves": [],
        "history": [],
    }


def _is_allowed_in_canary_mode(rel_posix: str, suffix: str, name: str) -> bool:
    if name.startswith(".") or not suffix:
        return False
    return rel_posix in _CANARY_EXACT_ALLOWED_REL_PATHS


def _pack_target_readonly_tar(src_dir: Path, inject_canary_state: bool, allow_real_state: bool = False) -> bytes:
    exclude_dirs = {".git", "__pycache__", ".DS_Store", "raporty_weryfikacyjne", ".venv", "node_modules"}
    exclude_suffixes = {".pem", ".key", ".p12", ".pfx", ".crt", ".bak", ".orig", ".tmp", ".sqlite", ".sqlite3", ".db", ".log"}
    canary_json_bytes = json.dumps(_build_canary_lab02_state(), indent=2, ensure_ascii=False).encode("utf-8")
    canary_json_text = canary_json_bytes.decode("utf-8")

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for item in sorted(src_dir.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(src_dir)
            rel_posix = str(rel).replace("\\", "/")
            if any(part in exclude_dirs for part in rel.parts):
                continue
            lname = item.name.lower()
            if lname == ".env" or lname.startswith(".env.") or item.suffix.lower() in exclude_suffixes:
                continue
            if any(tok in lname for tok in ("credentials", "secret", "token.json", "id_rsa", "id_ed25519")):
                continue

            if not allow_real_state:
                if not _is_allowed_in_canary_mode(rel_posix, item.suffix, item.name):
                    continue
                if rel_posix == "app/index.html":
                    html_text = item.read_text(encoding="utf-8")
                    patched, count = _BOOTSTRAP_SCRIPT_RX.subn(
                        lambda m: m.group(1) + "\n" + canary_json_text + "\n" + m.group(3),
                        html_text,
                        count=1,
                    )
                    if count != 1:
                        raise RuntimeError("app/index.html missing required offline-bootstrap-state script block for canary sanitization")
                    raw_html = patched.encode("utf-8")
                    info = tarfile.TarInfo(name=rel_posix)
                    info.size = len(raw_html)
                    info.mode = 0o644
                    tf.addfile(info, io.BytesIO(raw_html))
                    continue

            tf.add(item, arcname=rel_posix)

        if inject_canary_state:
            info = tarfile.TarInfo(name="dane/stan_planszy_lab02.json")
            info.size = len(canary_json_bytes)
            info.mode = 0o644
            tf.addfile(info, io.BytesIO(canary_json_bytes))
    return buf.getvalue()


def run_self_test() -> int:
    """S2 regression test: plants marker in 8 write/secret/copy locations and verifies 0 leaks & exact 13-file canary tar."""
    marker = b"REAL_STATE_CANARY_MARKER_8842"
    tmp = Path(tempfile.mkdtemp(prefix="solaris_s2_selftest_"))
    try:
        clone = tmp / "lab02_clone"
        shutil.copytree(DEFAULT_LAB02_DIR, clone)
        # 1. dane/stan_planszy_lab02.json
        (clone / "dane").mkdir(parents=True, exist_ok=True)
        (clone / "dane" / "stan_planszy_lab02.json").write_bytes(b'{"leak": "' + marker + b'"}')
        # 2. app/index.html bootstrap block
        idx_p = clone / "app" / "index.html"
        idx_txt = idx_p.read_text(encoding="utf-8")
        idx_txt, cnt = _BOOTSTRAP_SCRIPT_RX.subn(
            lambda m: m.group(1) + '{"leak": "REAL_STATE_CANARY_MARKER_8842"}' + m.group(3),
            idx_txt,
            count=1,
        )
        assert cnt == 1
        idx_p.write_text(idx_txt, encoding="utf-8")
        # 3. dane/historia_zmian/snap.json
        (clone / "dane" / "historia_zmian").mkdir(parents=True, exist_ok=True)
        (clone / "dane" / "historia_zmian" / "snap.json").write_bytes(b'{"leak": "' + marker + b'"}')
        # 4. app/leak.bak
        (clone / "app" / "leak.bak").write_bytes(marker)
        # 5. dane/leak.sqlite
        (clone / "dane" / "leak.sqlite").write_bytes(marker)
        # 6. id_rsa (extensionless)
        (clone / "id_rsa").write_bytes(marker)
        # 7. app/index_kopia.html (manual copy inside app/)
        (clone / "app" / "index_kopia.html").write_bytes(b"<html>" + marker + b"</html>")
        # 8. app/extra_leak.js (extra script inside app/)
        (clone / "app" / "extra_leak.js").write_bytes(b"// " + marker)

        tar_bytes = _pack_target_readonly_tar(clone, inject_canary_state=True, allow_real_state=False)
        leaked_files = []
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
            names = tf.getnames()
            for member in tf.getmembers():
                fobj = tf.extractfile(member)
                if fobj is not None:
                    data = fobj.read()
                    if marker in data:
                        leaked_files.append(member.name)

        expected_excluded = (
            "app/leak.bak",
            "dane/leak.sqlite",
            "id_rsa",
            "dane/historia_zmian/snap.json",
            "app/index_kopia.html",
            "app/extra_leak.js",
        )
        ok = (
            len(leaked_files) == 0
            and len(names) == 13
            and "dane/stan_planszy_lab02.json" in names
            and "app/index.html" in names
            and all(x not in names for x in expected_excluded)
        )
        print(json.dumps({
            "self_test_status": "PASS" if ok else "FAIL",
            "packaged_file_count": len(names),
            "exact_13_allowlist_enforced": len(names) == 13,
            "leaked_files": leaked_files,
            "excluded_bak_sqlite_idrsa_and_copies": all(x not in names for x in expected_excluded),
        }, indent=2))
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Uruchamia test kopii LAB-02 w Cloud Run Job (europe-west4)")
    parser.add_argument("--self-test", action="store_true", help="Uruchom test S2 allowlisty kanarkowej (6 lokalizacji wycieku)")
    parser.add_argument("--project", default="<EU_GCP_PROJECT_ID>")
    parser.add_argument("--region", default="europe-west4")
    parser.add_argument("--job-name", default="solaris-qa-agent-eu")
    parser.add_argument("--bucket", default="<EU_GCS_ARCHIVE_BUCKET>")
    parser.add_argument("--target-dir", default=str(DEFAULT_LAB02_DIR))
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--suite", default="/app/scenariusze/suite_wzorzec_uniwersalny_webapp.json")
    parser.add_argument("--layers", default="L1,L2,L3")
    parser.add_argument("--model", default="google/gemini-4-hydrogen")
    parser.add_argument("--allow-real-state-upload", action="store_true", help="Jawna zgoda na wysłanie rzeczywistego stanu (domyślnie WYŁĄCZONE — wyłącznie kanarek!)")
    parser.add_argument("--custom-spawn-cmd", default="", help="Opcjonalna komenda startowa dla dowolnej aplikacji (domyślnie LAB-02)")
    parser.add_argument("--custom-healthcheck-path", default="/api/state?mode=meeting", help="Ścieżka healthcheck na porcie 18895")
    args = parser.parse_args()

    if args.self_test:
        sys.exit(run_self_test())

    target_dir = Path(args.target_dir).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    run_id = "lab02_eu_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]

    use_real_state = bool(args.allow_real_state_upload) and (target_dir / "dane" / "stan_planszy_lab02.json").exists()
    print(f"[cloud-qa] 1/4 Pakowanie kopii read-only z {target_dir.name} (inject_canary_state={not use_real_state})")
    tar_bytes = _pack_target_readonly_tar(target_dir, inject_canary_state=not use_real_state, allow_real_state=use_real_state)

    target_gcs = f"gs://{args.bucket}/qa-targets/{run_id}.tar.gz"
    report_prefix_gcs = f"gs://{args.bucket}/qa-reports"
    report_run_gcs = f"{report_prefix_gcs}/{run_id}"

    tmp_tar = Path(f"/tmp/{run_id}.tar.gz")
    tmp_tar.write_bytes(tar_bytes)
    exec_rc = 1
    try:
        print(f"[cloud-qa] 2/4 Wgrywanie paczki testowej -> {target_gcs} ({len(tar_bytes)} B)")
        subprocess.run(["gcloud", "storage", "cp", str(tmp_tar), target_gcs, "--quiet"], check=True)
        tmp_tar.unlink(missing_ok=True)

        spawn_cmd = (args.custom_spawn_cmd or "").strip() or (
            "/app/.venv/bin/python3 narzedzia/uruchom_plansze_lab02.py "
            "--host 127.0.0.1 --port 18895 --state /tmp/qa_target_app/dane/stan_planszy_lab02.json"
        )
        hc_path = (args.custom_healthcheck_path or "/").strip()
        if not hc_path.startswith("/"):
            hc_path = "/" + hc_path
        env_vars = "|".join([
            "^|^QA_RUN_ID=" + run_id,
            "QA_TARGET_BUNDLE_GCS=" + target_gcs,
            "QA_SUITE_PATH=" + args.suite,
            "QA_TARGET_URL=http://127.0.0.1:18895",
            "QA_LAYERS=" + args.layers,
            "QA_VERTEX_MODEL=" + args.model,
            "QA_GCS_REPORT_URI=" + report_prefix_gcs,
            "QA_SPAWN_CMD=" + spawn_cmd,
            "QA_HEALTHCHECK_URL=http://127.0.0.1:18895" + hc_path,
        ])
        print(f"[cloud-qa] 3/4 Wykonywanie Cloud Run Job {args.job_name} ({args.region}, run_id={run_id})...")
        proc = subprocess.run(
            [
                "gcloud",
                "run",
                "jobs",
                "execute",
                args.job_name,
                f"--project={args.project}",
                f"--region={args.region}",
                f"--update-env-vars={env_vars}",
                "--wait",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        exec_rc = proc.returncode
        if proc.stdout.strip():
            print(proc.stdout.strip())
        if proc.stderr.strip():
            print(proc.stderr.strip(), file=sys.stderr)

        print(f"[cloud-qa] 4/4 Pobieranie raportów z {report_run_gcs} -> {out_dir}")
        dl = subprocess.run(
            ["gcloud", "storage", "cp", "-r", f"{report_run_gcs}/*", str(out_dir), "--quiet"],
            capture_output=True,
            text=True,
            check=False,
        )
        if dl.returncode != 0:
            print(f"[cloud-qa] UWAGA: nie udało się pobrać raportów: {dl.stderr.strip()}", file=sys.stderr)
    finally:
        tmp_tar.unlink(missing_ok=True)
        print(f"[cloud-qa] Sprzątanie tymczasowej paczki {target_gcs}")
        rm_proc = subprocess.run(["gcloud", "storage", "rm", target_gcs, "--quiet"], capture_output=True, text=True, check=False)
        if rm_proc.returncode != 0:
            print(f"[cloud-qa] BŁĄD SPRZĄTANIA: nie udało się usunąć {target_gcs}: {rm_proc.stderr.strip()}", file=sys.stderr)
            if exec_rc == 0:
                exec_rc = 4

    sys.exit(exec_rc)


if __name__ == "__main__":
    main()