#!/usr/bin/env python3
"""
security_and_collision_guard.py
Strażnik Bezpieczeństwa i Przeciwkolizyjności dla Autonomicznego Agenta QA UI (LAB-03).

Gwarancje:
  1. Zero-Telemetry: blokuje telemetrię Browser-Use oraz synchronizację chmurową przed importami.
  2. Endpoint Allowlist (Zero-OpenAI / EU-Only / Local-Only): odrzuca wyjątkiem
     SecurityBoundaryViolation każdy adres spoza białej listy (127.0.0.1, localhost,
     konfigurowalny lokalny węzeł GPU, regiony EU Google Vertex AI).
  3. opcjonalny węzeł offlineVramGuard (GPU Collision Avoidance): sprawdza obciążenie GPU przez
     `nvidia-smi` i czeka na bezczynność (< progu w 2 kolejnych pomiarach), aby nie
     kolidować z demonami tła.
  4. SessionAndZoneBoundaryGuard: IsolatedBrowserProfile tworzy i gwarantowanie usuwa
     jednorazowy katalog profilu przeglądarki w /tmp/.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class SecurityBoundaryViolation(RuntimeError):
    """Rzucany przy próbie wyjścia poza dozwoloną strefę sieciową/telemetrii."""


ALLOWED_LOCAL_HOSTS = {
    "127.0.0.1",
    "localhost",
    "::1",
}

ALLOWED_EU_VERTEX_RE = re.compile(
    r"^(?:europe-(?:west[1-9]|central[1-2]|north1)-)?aiplatform\.googleapis\.com$",
    re.IGNORECASE,
)

FORBIDDEN_HOST_SUBSTRINGS = (
    "api.openai.com",
    "openai.azure.com",
    "cloud.browser-use.com",
    "api.browser-use.com",
    "anthropic.com",
    "openrouter.ai",
    "generativelanguage.googleapis.com",
)


def enforce_zero_telemetry_env() -> Dict[str, str]:
    """Wymusza wyłączenie telemetrii i chmury SaaS przed importem bibliotek agentowych."""
    applied = {
        "ANONYMIZED_TELEMETRY": "false",
        "BROWSER_USE_CLOUD_SYNC": "false",
        "DO_NOT_TRACK": "1",
        "POSTHOG_DISABLED": "true",
        "MIDSCENE_NO_UPDATE_CHECK": "1",
    }
    for key, val in applied.items():
        os.environ[key] = val
    return applied


def validate_endpoint_allowlist(
    url: str,
    extra_allowed_hosts: Optional[List[str]] = None,
) -> str:
    """
    Weryfikuje, że docelowy adres LLM/VLM należy wyłącznie do białej listy:
      - localhost / 127.0.0.1 / ::1
      - dodatkowych jawnie przekazanych lokalnych hostów (np. przez env QA_ALLOWED_LAN_HOST)
      - oficjalnych endpointów Google Cloud Vertex AI w regionach UE
    """
    raw = (url or "").strip()
    if not raw:
        raise SecurityBoundaryViolation("SecurityBoundaryViolation: pusty adres endpointu.")

    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        raise SecurityBoundaryViolation(
            f"SecurityBoundaryViolation: niedozwolony schemat URL '{parsed.scheme}' w '{raw}'."
        )

    host = (parsed.hostname or "").lower()
    if not host:
        raise SecurityBoundaryViolation(
            f"SecurityBoundaryViolation: brak nazwy hosta w '{raw}'."
        )

    for forbidden in FORBIDDEN_HOST_SUBSTRINGS:
        if forbidden in host:
            raise SecurityBoundaryViolation(
                f"SecurityBoundaryViolation: zablokowany dostawca zewnętrzny '{host}' (polityka Zero-OpenAI / Zero-SaaS)."
            )

    allowed_hosts = set(ALLOWED_LOCAL_HOSTS)
    env_lan_host = (os.environ.get("QA_ALLOWED_LAN_HOST") or "").strip().lower()
    if env_lan_host:
        allowed_hosts.add(env_lan_host)
    if extra_allowed_hosts:
        for h in extra_allowed_hosts:
            clean = (h or "").strip().lower()
            if clean:
                allowed_hosts.add(clean)

    if host in allowed_hosts:
        return raw

    if ALLOWED_EU_VERTEX_RE.match(host):
        path_lower = (parsed.path or "").lower()
        if host == "aiplatform.googleapis.com":
            if not re.search(r"/locations/europe-[a-z0-9-]+/", path_lower):
                raise SecurityBoundaryViolation(
                    f"SecurityBoundaryViolation: host globalny Vertex AI wymaga jawnej ścieżki /locations/europe-*/ ('{parsed.path}')."
                )
        elif "/locations/" in path_lower and not re.search(r"/locations/europe-[a-z0-9-]+/", path_lower):
            raise SecurityBoundaryViolation(
                f"SecurityBoundaryViolation: Vertex AI poza regionem UE jest zablokowany ('{parsed.path}')."
            )
        return raw

    raise SecurityBoundaryViolation(
        f"SecurityBoundaryViolation: host '{host}' nie znajduje się na białej liście QA (tylko lokalny GPU lub Vertex AI UE)."
    )


def query_gpu_status() -> Dict[str, Any]:
    """Odczytuje stan GPU (`nvidia-smi`) oraz aktywne modele Ollamy (`/api/ps`)."""
    gpu: Dict[str, Any] = {
        "available": False,
        "name": None,
        "memory_used_mib": None,
        "memory_total_mib": None,
        "utilization_pct": None,
        "ollama_loaded_models": [],
    }
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            line = proc.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 4:
                gpu["available"] = True
                gpu["name"] = parts[0]
                gpu["memory_used_mib"] = int(float(parts[1]))
                gpu["memory_total_mib"] = int(float(parts[2]))
                gpu["utilization_pct"] = int(float(parts[3]))
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError):
        pass

    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/ps", method="GET")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = data.get("models") or []
            gpu["ollama_loaded_models"] = [
                {
                    "name": m.get("name"),
                    "size_vram": m.get("size_vram"),
                    "expires_at": m.get("expires_at"),
                }
                for m in models
            ]
    except Exception:
        pass

    return gpu


def wait_for_gpu_idle(
    max_wait_sec: int = 90,
    threshold_pct: int = 15,
    poll_interval_sec: int = 5,
    consecutive_required: int = 2,
) -> Tuple[bool, Dict[str, Any]]:
    """
    Czeka aż lokalne GPU zejdzie poniżej `threshold_pct` obciążenia w `consecutive_required`
    kolejnych pomiarach, aby uniknąć kolizji z aktywnymi zadaniami innych agentów.
    Zwraca (czy_gotowe, raport_pomiarow).
    """
    started = time.monotonic()
    samples: List[Dict[str, Any]] = []
    consecutive_idle = 0

    while True:
        status = query_gpu_status()
        elapsed = round(time.monotonic() - started, 2)
        samples.append(
            {
                "elapsed_sec": elapsed,
                "utilization_pct": status.get("utilization_pct"),
                "memory_used_mib": status.get("memory_used_mib"),
                "ollama_loaded_count": len(status.get("ollama_loaded_models") or []),
            }
        )

        if not status.get("available"):
            return True, {
                "guard": "LocalGpuVramGuard",
                "gpu_detected": False,
                "idle_confirmed": True,
                "waited_sec": elapsed,
                "samples": samples,
            }

        util = status.get("utilization_pct")
        if util is not None and util < threshold_pct:
            consecutive_idle += 1
            if consecutive_idle >= consecutive_required:
                return True, {
                    "guard": "LocalGpuVramGuard",
                    "gpu_detected": True,
                    "gpu_name": status.get("name"),
                    "memory_used_mib": status.get("memory_used_mib"),
                    "memory_total_mib": status.get("memory_total_mib"),
                    "ollama_loaded_models": status.get("ollama_loaded_models"),
                    "idle_confirmed": True,
                    "waited_sec": elapsed,
                    "threshold_pct": threshold_pct,
                    "samples": samples,
                }
        else:
            consecutive_idle = 0

        if elapsed >= max_wait_sec:
            return False, {
                "guard": "LocalGpuVramGuard",
                "gpu_detected": True,
                "gpu_name": status.get("name"),
                "memory_used_mib": status.get("memory_used_mib"),
                "memory_total_mib": status.get("memory_total_mib"),
                "ollama_loaded_models": status.get("ollama_loaded_models"),
                "idle_confirmed": False,
                "waited_sec": elapsed,
                "threshold_pct": threshold_pct,
                "samples": samples,
            }

        time.sleep(poll_interval_sec)


class IsolatedBrowserProfile:
    """
    Context manager tworzący odizolowany profil przeglądarki w /tmp/ i gwarantujący
    jego całkowite usunięcie po zakończeniu testu (SessionAndZoneBoundaryGuard).
    """

    def __init__(self, prefix: str = "solaris_qa_profile_") -> None:
        self.prefix = prefix
        self.path: Optional[Path] = None

    def __enter__(self) -> Path:
        base = Path(tempfile.gettempdir())
        run_tag = uuid.uuid4().hex[:12]
        profile_dir = base / f"{self.prefix}{run_tag}"
        profile_dir.mkdir(parents=True, exist_ok=True)
        self.path = profile_dir
        return profile_dir

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self.path and self.path.exists():
            shutil.rmtree(self.path, ignore_errors=True)


def run_self_check() -> Dict[str, Any]:
    """Prosty test poprawności białej listy endpointów oraz telemetrii."""
    env_set = enforce_zero_telemetry_env()
    blocked_cases = [
        "https://api.openai.com/v1/chat/completions",
        "https://cloud.browser-use.com/api/v1/run",
        "https://us-central1-aiplatform.googleapis.com/v1/projects/x/locations/us-central1/endpoints/openapi",
        "https://aiplatform.googleapis.com/v1beta1/projects/test/locations/global/endpoints/openapi",
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    ]
    blocked_ok = 0
    for url in blocked_cases:
        try:
            validate_endpoint_allowlist(url)
        except SecurityBoundaryViolation:
            blocked_ok += 1

    allowed_cases = [
        "http://127.0.0.1:18896/v1",
        "http://localhost:11434/v1",
        "https://europe-west4-aiplatform.googleapis.com/v1/projects/test/locations/europe-west4/endpoints/openapi",
        "https://aiplatform.googleapis.com/v1beta1/projects/test/locations/europe-west4/endpoints/openapi",
    ]
    allowed_ok = sum(1 for url in allowed_cases if validate_endpoint_allowlist(url))
    return {
        "env_zero_telemetry": env_set,
        "blocked_ok": f"{blocked_ok}/{len(blocked_cases)}",
        "allowed_ok": f"{allowed_ok}/{len(allowed_cases)}",
        "gpu_status": query_gpu_status(),
    }


if __name__ == "__main__":
    print(json.dumps(run_self_check(), indent=2, ensure_ascii=False))
