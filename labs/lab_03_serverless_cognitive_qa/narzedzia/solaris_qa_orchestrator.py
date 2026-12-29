#!/usr/bin/env python3
"""
solaris_qa_orchestrator.py
Autonomiczny Orkiestrator QA UI (L1 Playwright + L2 Midscene.js + L3 Browser-Use).

Domyślny silnik: **Google Cloud Vertex AI UE (`europe-west4`, `google/gemini-4-hydrogen`)**
w bezserwerowym kontenerze **Cloud Run Job** (CPU-only, zero GPU, skala do $0 po zakończeniu).
Lokalna Ollama (`--provider local-offline-fallback`) pozostaje wyłącznie jako nieobowiązkowy
fallback offline (wyłączona domyślnie).

Zasady bezpieczeństwa Solaris:
  - `strefa='ROBOCZA'`, `exec_symbol='AutomatedBenchmarkRun'`, `approved_by_hitl=False`,
    `requires_gate='HumanOverrideGate'`.
  - Zero OpenAI, zero publicznego AI Studio (`generativelanguage.googleapis.com`), zero telemetrii.
  - Bezpieczny spawn opcjonalnej aplikacji testowej (`start_new_session=True` + `os.killpg`).
  - Opcjonalny eksport raportów (.json/.md/.png) do Google Cloud Storage (UE) przez token ADC.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from security_and_collision_guard import (  # noqa: E402
    enforce_zero_telemetry_env,
    validate_endpoint_allowlist,
    wait_for_gpu_idle,
)


def _wait_for_http(url: str, timeout_sec: int = 20) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if 200 <= resp.status < 500:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def _stop_proc_group(proc: Optional[subprocess.Popen[Any]]) -> None:
    if proc is None:
        return
    try:
        pgid = os.getpgid(proc.pid)
        os.killpg(pgid, signal.SIGTERM)
        proc.wait(timeout=5)
    except Exception:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass


def _normalize_vertex_model_name(model_name: str) -> str:
    clean = (model_name or "").strip() or "google/gemini-4-hydrogen"
    if clean.startswith("gemini-") and "/" not in clean:
        return f"google/{clean}"
    return clean


def _get_adc_access_token() -> str:
    import google.auth  # type: ignore
    import google.auth.transport.requests  # type: ignore

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    if not creds.token:
        raise RuntimeError("Brak tokenu ADC z Google Auth / Metadata Server.")
    return str(creds.token)


def _probe_vertex_model_available(endpoint_base: str, token: str, model_name: str, project: str) -> bool:
    """Krótki test dostępności modelu na endpoincie OpenAI-compatible (zwraca False przy HTTP 404)."""
    probe_url = endpoint_base.rstrip("/") + "/chat/completions"
    payload = {
        "model": model_name,
        "reasoning_effort": "low",
        "max_tokens": 32,
        "messages": [{"role": "user", "content": "OK"}],
    }
    req = urllib.request.Request(
        probe_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-goog-user-project": project,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return 200 <= resp.status < 300
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return False
        # Inne błędy (np. limit/transient) nie oznaczają braku modelu w regionie
        return True
    except Exception:
        return True


def _resolve_vertex_eu_endpoint(project: str, location: str, model_name: str = "google/gemini-4-hydrogen") -> Tuple[str, str]:
    token = _get_adc_access_token()
    if not location.startswith("europe-"):
        raise RuntimeError(f"SecurityBoundaryViolation: dozwolony wyłącznie region UE (europe-*); podano: {location}.")

    regional_endpoint = f"https://{location}-aiplatform.googleapis.com/v1beta1/projects/{project}/locations/{location}/endpoints/openapi"
    validate_endpoint_allowlist(regional_endpoint)
    if not _probe_vertex_model_available(regional_endpoint, token, model_name, project):
        raise RuntimeError(
            f"SecurityBoundaryViolation: model '{model_name}' jest niedostępny w regionie UE '{location}' (Fail-Closed: brak cichego przełączenia na global)."
        )
    return regional_endpoint, token


def _download_and_extract_gcs_bundle(gcs_uri: str, dest_dir: Path) -> Path:
    """Pobiera archiwum .tar.gz z Google Cloud Storage przez ADC i bezpiecznie rozpakowuje do dest_dir."""
    if not gcs_uri.startswith("gs://"):
        raise RuntimeError(f"Nieprawidłowy URI GCS dla paczki aplikacji: {gcs_uri}")
    stripped = gcs_uri[5:].strip("/")
    bucket, obj_name = stripped.split("/", 1)
    encoded_obj = urllib.parse.quote(obj_name, safe="")
    dl_url = f"https://storage.googleapis.com/storage/v1/b/{bucket}/o/{encoded_obj}?alt=media"
    token = _get_adc_access_token()
    req = urllib.request.Request(dl_url, headers={"Authorization": f"Bearer {token}"}, method="GET")
    with urllib.request.urlopen(req, timeout=60) as resp:
        tar_bytes = resp.read()

    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_root = dest_dir.resolve()
    import io

    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
        if sys.version_info >= (3, 12):
            tf.extractall(path=dest_dir, filter="data")
        else:
            safe_members = []
            for m in tf.getmembers():
                if m.issym() or m.islnk() or m.isdev():
                    continue
                target_path = (dest_root / m.name).resolve()
                if str(target_path).startswith(str(dest_root) + os.sep) or target_path == dest_root:
                    safe_members.append(m)
            tf.extractall(path=dest_dir, members=safe_members)
    return dest_dir


def _detect_runtime_paths(explicit_root: str) -> Tuple[str, str, Optional[Path], Optional[Path]]:
    """
    Automatycznie wykrywa ścieżki Pythona, Node.js, node_runner oraz przeglądarek Chromium:
      1) środowisko kontenera Cloud Run (`/app/.venv`, `/app/node_runner`, `/ms-playwright`, `node` w PATH),
      2) jawny `--runtime-root` (np. dla fallbacku offline).
    """
    candidates_root = [Path("/app")]
    if explicit_root:
        candidates_root.insert(0, Path(explicit_root))

    py_exec = str(Path(sys.executable))
    node_exec = shutil.which("node") or "node"
    node_runner_dir: Optional[Path] = None
    pw_browsers_dir: Optional[Path] = None

    for root in candidates_root:
        py_cand = root / ".venv" / "bin" / "python3"
        if py_cand.exists():
            py_exec = str(py_cand)
        node_cand = root / ".runtime" / "node" / "bin" / "node"
        if node_cand.exists():
            node_exec = str(node_cand)
        nr_cand = root / "node_runner"
        if nr_cand.exists() and node_runner_dir is None:
            node_runner_dir = nr_cand
        br_cand = root / ".browsers"
        if br_cand.exists() and pw_browsers_dir is None:
            pw_browsers_dir = br_cand

    if pw_browsers_dir is None:
        env_pw = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
        if env_pw and Path(env_pw).exists():
            pw_browsers_dir = Path(env_pw)
        elif Path("/ms-playwright").exists():
            pw_browsers_dir = Path("/ms-playwright")

    return py_exec, node_exec, node_runner_dir, pw_browsers_dir


def _upload_reports_to_gcs(out_dir: Path, gcs_uri: str, run_id: str) -> Dict[str, Any]:
    """Opcjonalny eksport raportów (.json, .md, .png) do Google Cloud Storage UE przez ADC Bearer Token."""
    if not gcs_uri or not gcs_uri.startswith("gs://"):
        return {"enabled": False}
    stripped = gcs_uri[5:].strip("/")
    parts = stripped.split("/", 1)
    bucket = parts[0]
    prefix = parts[1].strip("/") if len(parts) > 1 else "qa-reports"
    token = _get_adc_access_token()

    uploaded: List[str] = []
    errors: List[str] = []
    for fpath in sorted(out_dir.iterdir()):
        if not fpath.is_file() or fpath.suffix.lower() not in (".json", ".md", ".png"):
            continue
        obj_name = f"{prefix}/{run_id}/{fpath.name}"
        encoded_name = urllib.parse.quote(obj_name, safe="")
        upload_url = f"https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o?uploadType=media&name={encoded_name}"
        ctype = mimetypes.guess_type(str(fpath))[0] or "application/octet-stream"
        req = urllib.request.Request(
            upload_url,
            data=fpath.read_bytes(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": ctype},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                if 200 <= resp.status < 300:
                    uploaded.append(f"gs://{bucket}/{obj_name}")
        except Exception as exc:
            errors.append(f"{fpath.name}: {exc}")

    return {"enabled": True, "bucket": bucket, "uploaded_count": len(uploaded), "uploaded": uploaded, "errors": errors}


def _build_markdown_report(report: Dict[str, Any]) -> str:
    meta = report["meta"]
    summary = report["summary"]
    cost_disp = "wg cennika Vertex AI UE (tokeny)" if summary["total_estimated_cost_usd"] is None else f"${summary['total_estimated_cost_usd']}"
    lines = [
        f"# Raport Autonomicznego Agenta QA UI — `{meta['suite_id']}`",
        "",
        f"- **Data (UTC):** `{meta['generated_at']}`",
        f"- **Klasyfikacja Solaris:** `strefa={meta['strefa']}` | `exec_symbol={meta['exec_symbol']}` | `approved_by_hitl={meta['approved_by_hitl']}` | bramka: `{meta['requires_gate']}`",
        f"- **Dostawca VLM/LLM:** `{meta['provider']}` (`{meta['model_name']}`, region: `{meta.get('region')}`)",
        f"- **Koszt tokenów:** `{cost_disp}`",
        f"- **Łączny czas:** `{summary['total_duration_sec']} s`",
        f"- **Wynik ogólny:** **{'PASS' if summary['all_passed'] else 'FAIL (wykryto usterki)'}** (`{summary['layers_passed']}/{summary['layers_executed']}` warstw)",
        f"- **Integralność SHA-256 (JSON):** `{meta['payload_sha256']}`",
        "",
        "## Podsumowanie warstw",
        "",
        "| Warstwa | Status | Czas (s) | Uwagi |",
        "| :--- | :---: | :---: | :--- |",
    ]
    for lr in report["layers"]:
        status = "PASS" if lr.get("passed") else "FAIL"
        dur = lr.get("duration_sec", "-")
        note = ""
        if lr.get("layer", "").startswith("L1"):
            note = (
                f"offline={lr.get('offline_sovereignty_ok')}, "
                f"console_err={len(lr.get('console_errors') or [])}, "
                f"meeting_ok={(lr.get('meeting_redaction') or {}).get('passed')}"
            )
        elif lr.get("layer", "").startswith("L2"):
            ass = lr.get("assertions") or []
            ok_cnt = sum(1 for a in ass if a.get("passed"))
            note = f"asercje wizualne {ok_cnt}/{len(ass)}"
        elif lr.get("layer", "").startswith("L3"):
            steps_n = lr.get("steps_executed", len(lr.get("actions_executed") or []))
            note = f"is_done={lr.get('is_done')}, kroki={steps_n}"
        if lr.get("error"):
            note = f"error: {str(lr['error'])[:120]}"
        lines.append(f"| `{lr.get('layer')}` | **{status}** | `{dur}` | {note} |")

    defects = report.get("defects_for_developer") or []
    lines.extend(["", "## Wykryte usterki / uwagi do poprawy przez agenta-programistę", ""])
    if not defects:
        lines.append("- Brak wykrytych usterek w uruchomionych warstwach.")
    else:
        for d in defects:
            lines.append(f"- **[{d['layer']}]** {d['message']}")

    lines.extend(
        [
            "",
            "> **Nota ustrojowa:** Niniejszy raport jest wynikiem zautomatyzowanego przebiegu testowego (*Przebieg Badawczy (`AutomatedBenchmarkRun`)*, `HITL=false`). Ostateczna akceptacja lub decyzja o wdrożeniu należy wyłącznie do człowieka przez *Bramka Autoryzacji Decyzyjnej (`HumanOverrideGate`)*.",
        ]
    )
    return "\n".join(lines) + "\n"


def _collect_defects(layers: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    defects: List[Dict[str, str]] = []
    for lr in layers:
        lname = str(lr.get("layer") or "unknown")
        if lr.get("error"):
            defects.append({"layer": lname, "message": str(lr["error"])[:300]})
        if lname.startswith("L1"):
            if lr.get("external_requests"):
                defects.append({"layer": lname, "message": f"Wyjścia sieciowe poza dozwolonym hostem: {lr['external_requests'][:5]}"})
            if lr.get("console_errors"):
                defects.append({"layer": lname, "message": f"Błędy konsoli: {lr['console_errors'][:5]}"})
            if lr.get("page_errors"):
                defects.append({"layer": lname, "message": f"Wyjątki JS pageerror: {lr['page_errors'][:5]}"})
            for vp in lr.get("viewports") or []:
                if not vp.get("overflow_ok"):
                    defects.append({"layer": lname, "message": f"Poziome przepełnienie w {vp.get('viewport')}: {vp.get('metrics')}"})
                missing_sels = [s["selector"] for s in (vp.get("selectors") or []) if not s.get("visible")]
                if missing_sels:
                    defects.append({"layer": lname, "message": f"Niewidoczne selektory w {vp.get('viewport')}: {missing_sels}"})
            mr = lr.get("meeting_redaction") or {}
            if mr.get("enabled") and not mr.get("passed"):
                defects.append(
                    {
                        "layer": lname,
                        "message": f"Naruszenie redakcji Spotkanie: api_leaks={mr.get('api_leaks')}, dom_leaks={mr.get('dom_leaks')}, err={mr.get('api_error')}",
                    }
                )
        elif lname.startswith("L2"):
            for a in lr.get("assertions") or []:
                if not a.get("passed"):
                    defects.append(
                        {
                            "layer": lname,
                            "message": f"Asercja wizualna '{a.get('id')}' nie przeszła (expected={a.get('expected')}, actual={a.get('actual')}, err={a.get('error')})",
                        }
                    )
        elif lname.startswith("L3") and not lr.get("passed"):
            defects.append(
                {
                    "layer": lname,
                    "message": f"Misja persony niezaliczona: is_done={lr.get('is_done')}, errors={lr.get('errors')}, result={str(lr.get('final_result') or '')[:180]}",
                }
            )
    return defects


def main() -> None:
    parser = argparse.ArgumentParser(description="Autonomiczny Orkiestrator QA UI (LAB-03, Vertex AI UE / Cloud Run Job)")
    parser.add_argument("--suite", default=os.environ.get("QA_SUITE_PATH", ""), help="Ścieżka do pliku scenariusza JSON")
    parser.add_argument("--base-url", default=os.environ.get("QA_TARGET_URL", ""), help="URL testowanej aplikacji")
    parser.add_argument("--out-dir", default=os.environ.get("QA_OUT_DIR", "/tmp/solaris_qa_out"), help="Katalog wyjściowy")
    parser.add_argument("--layers", default=os.environ.get("QA_LAYERS", "L1,L2,L3"), help="Warstwy oddzielone przecinkami")
    parser.add_argument(
        "--provider",
        choices=["vertex-eu", "local-offline-fallback", "local-gpu"],
        default=os.environ.get("QA_PROVIDER", "vertex-eu"),
        help="Domyślnie vertex-eu (Cloud Run + Vertex AI UE). Lokalna Ollama tylko jako fallback offline.",
    )
    parser.add_argument("--model-name", default=os.environ.get("QA_VERTEX_MODEL", ""), help="Domyślnie google/gemini-4-hydrogen (vertex-eu)")
    parser.add_argument("--midscene-model-family", default=os.environ.get("MIDSCENE_MODEL_FAMILY", ""), help="Domyślnie gemini (vertex-eu)")
    parser.add_argument("--vertex-project", default=os.environ.get("GOOGLE_CLOUD_PROJECT", "<EU_GCP_PROJECT_ID>"))
    parser.add_argument("--vertex-location", default=os.environ.get("GOOGLE_CLOUD_LOCATION", "europe-west4"))
    parser.add_argument("--proxy-port", type=int, default=18896)
    parser.add_argument("--spawn-cmd", default=os.environ.get("QA_SPAWN_CMD", ""), help="Opcjonalny start lokalnej aplikacji w kontenerze")
    parser.add_argument("--spawn-cwd", default=os.environ.get("QA_SPAWN_CWD", ""), help="Katalog roboczy dla --spawn-cmd")
    parser.add_argument("--healthcheck-url", default=os.environ.get("QA_HEALTHCHECK_URL", ""), help="URL sprawdzający gotowość --spawn-cmd")
    parser.add_argument("--gcs-report-uri", default=os.environ.get("QA_GCS_REPORT_URI", ""), help="Opcjonalny gs://bucket/prefix na eksport raportu")
    parser.add_argument("--gcs-run-id", default=os.environ.get("QA_RUN_ID", ""), help="Opcjonalny stały identyfikator przebiegu dla prefiksu GCS")
    parser.add_argument("--target-bundle-gcs", default=os.environ.get("QA_TARGET_BUNDLE_GCS", ""), help="Opcjonalne archiwum gs://...tar.gz aplikacji do przetestowania")
    parser.add_argument("--runtime-root", default=os.environ.get("QA_RUNTIME_ROOT", ""), help="Opcjonalna ścieżka runtime (auto-detect /app)")
    parser.add_argument("--gpu-max-wait-sec", type=int, default=90, help="Wyłącznie dla fallbacku local-offline-fallback")
    args = parser.parse_args()

    enforce_zero_telemetry_env()
    if not args.suite:
        raise SystemExit("Błąd: podaj --suite lub zmienną środowiskową QA_SUITE_PATH.")
    if not args.base_url:
        raise SystemExit("Błąd: podaj --base-url lub zmienną środowiskową QA_TARGET_URL.")

    provider = "local-offline-fallback" if args.provider == "local-gpu" else args.provider
    if provider == "vertex-eu":
        model_name = _normalize_vertex_model_name(args.model_name or "google/gemini-4-hydrogen")
        midscene_family = args.midscene_model_family or "gemini"
        region_label = args.vertex_location
    else:
        model_name = args.model_name or "qwen3.8:27b"
        midscene_family = args.midscene_model_family or "qwen3-vl"
        region_label = "offline-localhost"

    suite_path = Path(args.suite).resolve()
    suite = json.loads(suite_path.read_text(encoding="utf-8"))
    suite_id = str(suite.get("suite_id") or suite_path.stem)
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    selected_layers = {s.strip().upper() for s in args.layers.split(",") if s.strip()}

    python_exec, node_exec, node_runner_dir, pw_browsers_dir = _detect_runtime_paths(args.runtime_root)

    sub_env = os.environ.copy()
    sub_env["ANONYMIZED_TELEMETRY"] = "false"
    sub_env["BROWSER_USE_CLOUD_SYNC"] = "false"
    sub_env["DO_NOT_TRACK"] = "1"
    sub_env["PLAYWRIGHT_CHROMIUM_SANDBOX"] = "0"
    if pw_browsers_dir is not None:
        sub_env["PLAYWRIGHT_BROWSERS_PATH"] = str(pw_browsers_dir)

    target_proc: Optional[subprocess.Popen[Any]] = None
    proxy_proc: Optional[subprocess.Popen[Any]] = None
    layers_results: List[Dict[str, Any]] = []
    gpu_guard_report: Dict[str, Any] = {}
    proxy_stats: Dict[str, Any] = {}
    effective_model_endpoint = ""
    total_started = time.monotonic()

    try:
        # 0. Opcjonalne pobranie testowanej kopii aplikacji z GCS (np. w Cloud Run Job)
        effective_spawn_cwd = args.spawn_cwd
        if args.target_bundle_gcs:
            extracted_dir = _download_and_extract_gcs_bundle(args.target_bundle_gcs, Path("/tmp/qa_target_app"))
            if not effective_spawn_cwd:
                effective_spawn_cwd = str(extracted_dir)

        # 1. Start testowanej aplikacji (opcjonalnie wewnątrz kontenera Cloud Run)
        if args.spawn_cmd:
            target_proc = subprocess.Popen(
                shlex.split(args.spawn_cmd),
                cwd=effective_spawn_cwd or None,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
                env=sub_env,
            )
            hc_url = args.healthcheck_url or args.base_url
            if not _wait_for_http(hc_url, timeout_sec=20):
                raise RuntimeError(f"Testowana aplikacja nie odpowiedziała na {hc_url} w ciągu 20 s.")

        needs_vlm = ("L2" in selected_layers) or ("L3" in selected_layers)
        local_model_base_url = f"http://127.0.0.1:{args.proxy_port}/v1"

        # 2. Fallback offline uruchamia proxy Ollama wyłącznie na jawne żądanie
        if needs_vlm and provider == "local-offline-fallback":
            gpu_idle, gpu_guard_report = wait_for_gpu_idle(
                max_wait_sec=args.gpu_max_wait_sec,
                threshold_pct=15,
            )
            if not gpu_idle:
                raise RuntimeError(
                    f"GPU zajęte powyżej progu przez >{args.gpu_max_wait_sec} s — przerywam fallback offline."
                )
            proxy_script = SCRIPT_DIR / "local_vlm_fast_proxy.py"
            proxy_proc = subprocess.Popen(
                [
                    python_exec,
                    str(proxy_script),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(args.proxy_port),
                    "--default-model",
                    model_name,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
                env=sub_env,
            )
            if not _wait_for_http(f"http://127.0.0.1:{args.proxy_port}/health", timeout_sec=10):
                raise RuntimeError(f"Adapter fallbacku offline nie uruchomił się na porcie {args.proxy_port}.")

        # 3. Warstwa L1: deterministyczny kontrakt Playwright
        if "L1" in selected_layers:
            l1_json = out_dir / "l1_result.json"
            proc = subprocess.run(
                [
                    python_exec,
                    str(SCRIPT_DIR / "layer1_playwright_contract.py"),
                    "--suite",
                    str(suite_path),
                    "--base-url",
                    args.base_url,
                    "--out-dir",
                    str(out_dir),
                    "--result-json",
                    str(l1_json),
                ],
                env=sub_env,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            if l1_json.exists():
                layers_results.append(json.loads(l1_json.read_text(encoding="utf-8")))
            else:
                layers_results.append(
                    {
                        "layer": "L1_Playwright_Deterministic_Contract",
                        "passed": False,
                        "error": f"Brak pliku wyniku L1 (rc={proc.returncode}): {proc.stderr[-400:]}",
                    }
                )

        # 4. Warstwa L2: asercje wizualne Midscene.js (świeży token ADC przed startem dla vertex-eu)
        if "L2" in selected_layers:
            if provider == "vertex-eu":
                l2_base_url, l2_api_key = _resolve_vertex_eu_endpoint(args.vertex_project, args.vertex_location, model_name)
                effective_model_endpoint = l2_base_url
            else:
                l2_base_url, l2_api_key = local_model_base_url, "local-offline-fallback"
                effective_model_endpoint = l2_base_url

            l2_json = out_dir / "l2_result.json"
            l2_env = sub_env.copy()
            l2_env["MIDSCENE_MODEL_BASE_URL"] = l2_base_url
            l2_env["MIDSCENE_MODEL_NAME"] = model_name
            l2_env["MIDSCENE_MODEL_FAMILY"] = midscene_family
            l2_env["MIDSCENE_MODEL_API_KEY"] = l2_api_key
            # Node.js ESM ignoruje NODE_PATH: uruchamiamy skrypt z katalogu posiadającego node_modules
            l2_script_src = SCRIPT_DIR / "layer2_midscene_visual.mjs"
            l2_script_exec = l2_script_src
            l2_cwd = SCRIPT_DIR
            if node_runner_dir is not None and node_runner_dir.exists():
                l2_cwd = node_runner_dir
                l2_script_exec = node_runner_dir / "_run_layer2_midscene_visual.mjs"
                shutil.copy2(l2_script_src, l2_script_exec)

            proc = subprocess.run(
                [
                    node_exec,
                    str(l2_script_exec),
                    "--suite",
                    str(suite_path),
                    "--base-url",
                    args.base_url,
                    "--out-dir",
                    str(out_dir),
                    "--result-json",
                    str(l2_json),
                    "--model-base-url",
                    l2_base_url,
                    "--model-name",
                    model_name,
                    "--model-family",
                    midscene_family,
                ],
                cwd=str(l2_cwd),
                env=l2_env,
                capture_output=True,
                text=True,
                timeout=360,
                check=False,
            )
            if l2_json.exists():
                layers_results.append(json.loads(l2_json.read_text(encoding="utf-8")))
            else:
                layers_results.append(
                    {
                        "layer": "L2_Midscene_Visual_VLM",
                        "passed": False,
                        "error": f"Brak pliku wyniku L2 (rc={proc.returncode}): {proc.stderr[-500:]}",
                    }
                )

        # 5. Warstwa L3: autonomiczna symulacja persony Browser-Use (świeży token ADC przed startem dla vertex-eu)
        if "L3" in selected_layers:
            if provider == "vertex-eu":
                l3_base_url, l3_api_key = _resolve_vertex_eu_endpoint(args.vertex_project, args.vertex_location, model_name)
                effective_model_endpoint = l3_base_url
            else:
                l3_base_url, l3_api_key = local_model_base_url, "local-offline-fallback"
                effective_model_endpoint = l3_base_url

            l3_json = out_dir / "l3_result.json"
            l3_env = sub_env.copy()
            # Przekazuj token wyłącznie przez zmienną środowiskową (nigdy w argv widocznym na liście procesów!)
            l3_env["MIDSCENE_MODEL_API_KEY"] = l3_api_key
            proc = subprocess.run(
                [
                    python_exec,
                    str(SCRIPT_DIR / "layer3_browser_use_persona.py"),
                    "--suite",
                    str(suite_path),
                    "--base-url",
                    args.base_url,
                    "--out-dir",
                    str(out_dir),
                    "--result-json",
                    str(l3_json),
                    "--model-base-url",
                    l3_base_url,
                    "--model-name",
                    model_name,
                ],
                env=l3_env,
                capture_output=True,
                text=True,
                timeout=420,
                check=False,
            )
            if l3_json.exists():
                layers_results.append(json.loads(l3_json.read_text(encoding="utf-8")))
            else:
                layers_results.append(
                    {
                        "layer": "L3_BrowserUse_Persona_Simulation",
                        "passed": False,
                        "error": f"Brak pliku wyniku L3 (rc={proc.returncode}): {proc.stderr[-500:]}",
                    }
                )

        if proxy_proc is not None:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{args.proxy_port}/stats", timeout=3) as resp:
                    proxy_stats = json.loads(resp.read().decode("utf-8"))
            except Exception:
                pass
    finally:
        _stop_proc_group(proxy_proc)
        _stop_proc_group(target_proc)

    total_duration = round(time.monotonic() - total_started, 2)
    defects = _collect_defects(layers_results)
    layers_passed = sum(1 for lr in layers_results if lr.get("passed"))
    all_passed = (len(layers_results) == len(selected_layers)) and (layers_passed == len(layers_results))

    if provider == "vertex-eu":
        total_cost: Optional[float] = None
    else:
        est_costs = [float(lr.get("estimated_cost_usd")) for lr in layers_results if isinstance(lr.get("estimated_cost_usd"), (int, float))]
        total_cost = round(sum(est_costs), 4)

    now_utc = datetime.now(timezone.utc)
    run_id = (args.gcs_run_id or "").strip() or f"{suite_id}_{now_utc.strftime('%Y%m%d_%H%M%S')}"
    body_without_hash: Dict[str, Any] = {
        "meta": {
            "suite_id": suite_id,
            "run_id": run_id,
            "generated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "base_url": args.base_url,
            "provider": provider,
            "region": region_label,
            "effective_model_endpoint": effective_model_endpoint,
            "model_name": model_name,
            "strefa": "ROBOCZA",
            "exec_symbol": "AutomatedBenchmarkRun",
            "approved_by_hitl": False,
            "requires_gate": "HumanOverrideGate",
            "zero_telemetry_enforced": True,
            "vertex_eu_zero_retention": (
                provider == "vertex-eu"
                and os.environ.get("VERTEX_EU_ZERO_RETENTION", "0") == "1"
                and "europe-" in effective_model_endpoint
            ),
            "vertex_eu_zero_retention_source": "operator_env_declaration_not_cloud_attested",
        },
        "gpu_guard": gpu_guard_report,
        "proxy_stats": proxy_stats,
        "summary": {
            "all_passed": all_passed,
            "layers_executed": len(layers_results),
            "layers_passed": layers_passed,
            "total_duration_sec": total_duration,
            "total_estimated_cost_usd": total_cost,
        },
        "layers": layers_results,
        "defects_for_developer": defects,
    }
    canonical_bytes = json.dumps(body_without_hash, ensure_ascii=False, sort_keys=True).encode("utf-8")
    payload_sha256 = hashlib.sha256(canonical_bytes).hexdigest()
    body_without_hash["meta"]["payload_sha256"] = payload_sha256

    json_out = out_dir / f"raport_qa_{suite_id}.json"
    md_out = out_dir / f"raport_qa_{suite_id}.md"
    json_out.write_text(json.dumps(body_without_hash, indent=2, ensure_ascii=False), encoding="utf-8")
    md_out.write_text(_build_markdown_report(body_without_hash), encoding="utf-8")

    gcs_result = _upload_reports_to_gcs(out_dir, args.gcs_report_uri, run_id)
    print(
        json.dumps(
            {
                "suite_id": suite_id,
                "provider": provider,
                "region": region_label,
                "model_name": model_name,
                "all_passed": all_passed,
                "layers_passed": f"{layers_passed}/{len(layers_results)}",
                "duration_sec": total_duration,
                "sha256": payload_sha256,
                "report_json": str(json_out),
                "report_md": str(md_out),
                "gcs_export": gcs_result,
            },
            ensure_ascii=False,
        )
    )
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
