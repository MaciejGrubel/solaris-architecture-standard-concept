#!/usr/bin/env python3
"""
layer3_browser_use_persona.py
Warstwa L3: Autonomiczna symulacja użytkownika końcowego w Browser-Use (v1.0+).

Zasady bezpieczeństwa:
  - Wyłączenie telemetrii i chmury SaaS PRZED importem `browser_use`.
 * Domyślnie: Vertex AI UE (`europe-west4`, `google/gemini-4-hydrogen`, `reasoning_effort="low"`).
  - Izolowany katalog profilu tymczasowego w /tmp/, headless=True.
  - Ograniczona liczba kroków (max_steps) i jawny raport z wykonanych akcji.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from security_and_collision_guard import (  # noqa: E402
    IsolatedBrowserProfile,
    enforce_zero_telemetry_env,
    validate_endpoint_allowlist,
)


def _looks_like_raw_tool_call(text: str) -> bool:
    stripped = (text or "").strip()
    if not stripped or not stripped.startswith("["):
        return False
    if '"type": "function"' not in stripped and '"type":"function"' not in stripped:
        return False
    try:
        parsed = json.loads(stripped)
        return isinstance(parsed, list) and any(
            isinstance(item, dict) and item.get("type") == "function" for item in parsed
        )
    except Exception:
        return False


def _find_isolated_chromium() -> Optional[str]:
    """Wyszukuje Chromium w środowisku kontenera (/ms-playwright) lub PLAYWRIGHT_BROWSERS_PATH."""
    search_roots = []
    pw_path = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if pw_path:
        search_roots.append(Path(pw_path))
    search_roots.append(Path("/ms-playwright"))
    for root in search_roots:
        if not root.exists():
            continue
        candidates = sorted(root.glob("chromium-*/chrome-linux*/chrome"))
        if candidates:
            return str(candidates[-1])
        candidates_hs = sorted(root.glob("chromium_headless_shell-*/chrome-*/chrome-headless-shell"))
        if candidates_hs:
            return str(candidates_hs[-1])
    return None


async def _run_agent_async(
    suite: Dict[str, Any],
    base_url: str,
    out_dir: Path,
    model_base_url: str,
    model_name: str,
    api_key: str,
) -> Dict[str, Any]:
    enforce_zero_telemetry_env()
    os.environ["PLAYWRIGHT_CHROMIUM_SANDBOX"] = "0"
    validate_endpoint_allowlist(model_base_url)

    from browser_use import Agent, Browser, ChatOpenAI  # type: ignore

    l3_cfg = suite.get("layer3_browser_use") or {}
    mission = str(l3_cfg.get("persona_mission") or "").replace("{{BASE_URL}}", base_url)
    max_steps = int(l3_cfg.get("max_steps") or 6)
    use_vision = bool(l3_cfg.get("use_vision", True))
    expected_keywords: List[str] = [str(k) for k in (l3_cfg.get("expected_result_keywords") or [])]

    is_local = ("127.0.0.1" in model_base_url) or ("localhost" in model_base_url)
    # Gemini 3 / Gemini 4 na Vertex AI UE odrzucają reasoning_effort="none" -> wymuszamy "low"
    eff_reasoning = "none" if is_local else "low"

    chromium_bin = _find_isolated_chromium()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()

    import urllib.parse
    parsed_base = urllib.parse.urlparse(base_url)
    allowed_browser_domains = ["127.0.0.1", "localhost"]
    if parsed_base.hostname and parsed_base.hostname not in allowed_browser_domains:
        allowed_browser_domains.append(parsed_base.hostname)

    with IsolatedBrowserProfile(prefix="solaris_qa_l3_") as profile_dir:
        browser = Browser(
            kind="chromium",
            headless=True,
            user_data_dir=str(profile_dir),
            executable_path=chromium_bin,
            keep_alive=False,
            use_cloud=False,
            allowed_domains=allowed_browser_domains,
        )
        llm = ChatOpenAI(
            model=model_name,
            base_url=model_base_url,
            api_key=api_key,
            temperature=0.0,
            reasoning_effort=eff_reasoning,
        )
        agent = Agent(
            task=mission,
            llm=llm,
            browser=browser,
            judge=False,
            extend_system_message=(
                "Po wykonaniu zadania zwróć końcowy wynik jako zwykły, czytelny tekst po polsku "
                "(nigdy jako surową tablicę JSON z tool_call)."
            ),
        )
        history = await agent.run(max_steps=max_steps, timeout=300)

        final_result = None
        is_done = False
        is_successful = None
        errors_list: List[str] = []
        action_names: List[str] = []
        steps_count = 0

        if hasattr(history, "final_result"):
            final_result = history.final_result()
        if hasattr(history, "is_done"):
            is_done = bool(history.is_done())
        if hasattr(history, "is_successful"):
            try:
                is_successful = history.is_successful()
            except Exception:
                is_successful = None
        if hasattr(history, "number_of_steps"):
            try:
                steps_count = int(history.number_of_steps())
            except Exception:
                steps_count = 0
        if hasattr(history, "errors"):
            try:
                errors_list = [str(e) for e in (history.errors() or []) if e]
            except Exception:
                pass
        if hasattr(history, "action_names"):
            try:
                action_names = [str(a) for a in (history.action_names() or [])]
            except Exception:
                pass

    duration_sec = round(time.monotonic() - started, 2)
    final_txt = str(final_result or "")
    raw_tool_call_leak = _looks_like_raw_tool_call(final_txt)
    if raw_tool_call_leak:
        errors_list.append("Model zwrócił nieskonsumowany JSON tool_call zamiast tekstowego wyniku misji.")
    matched_keywords = [kw for kw in expected_keywords if kw.lower() in final_txt.lower()]
    keywords_ok = (len(expected_keywords) == 0) or (len(matched_keywords) > 0)

    passed = bool(is_done) and (not raw_tool_call_leak) and (is_successful is not False) and keywords_ok
    is_local = ("127.0.0.1" in model_base_url) or ("localhost" in model_base_url)

    return {
        "layer": "L3_BrowserUse_Persona_Simulation",
        "passed": passed,
        "duration_sec": duration_sec,
        "model_name": model_name,
        "model_base_url": model_base_url,
        "use_vision": use_vision,
        "chromium_executable": chromium_bin,
        "estimated_cost_usd": 0.0 if is_local else None,
        "max_steps": max_steps,
        "steps_executed": steps_count,
        "is_done": is_done,
        "is_successful": is_successful,
        "actions_executed": action_names,
        "errors": errors_list,
        "final_result": final_txt,
        "expected_keywords": expected_keywords,
        "matched_keywords": matched_keywords,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Warstwa L3: symulacja persony w Browser-Use")
    parser.add_argument("--suite", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--result-json", required=True)
    parser.add_argument("--model-base-url", default=os.environ.get("MIDSCENE_MODEL_BASE_URL", ""))
    parser.add_argument("--model-name", default=os.environ.get("QA_VERTEX_MODEL", "google/gemini-4-hydrogen"))
    parser.add_argument("--api-key", default=os.environ.get("MIDSCENE_MODEL_API_KEY", ""))
    args = parser.parse_args()

    if not args.model_base_url:
        raise RuntimeError("Wymagany jawny --model-base-url (Vertex AI UE europe-west4 lub fallback localhost).")
    if not args.api_key:
        if ("127.0.0.1" in args.model_base_url) or ("localhost" in args.model_base_url):
            args.api_key = "local-offline-fallback"
        else:
            raise RuntimeError("Brak tokenu --api-key (ADC Bearer Token dla Vertex AI UE).")

    enforce_zero_telemetry_env()
    suite = json.loads(Path(args.suite).read_text(encoding="utf-8"))
    try:
        result = asyncio.run(
            _run_agent_async(
                suite=suite,
                base_url=args.base_url,
                out_dir=Path(args.out_dir),
                model_base_url=args.model_base_url,
                model_name=args.model_name,
                api_key=args.api_key,
            )
        )
    except Exception as exc:
        result = {
            "layer": "L3_BrowserUse_Persona_Simulation",
            "passed": False,
            "error": repr(exc),
        }

    out_path = Path(args.result_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"layer": "L3", "passed": result.get("passed"), "duration_sec": result.get("duration_sec")}))
    sys.exit(0 if result.get("passed") else 1)


if __name__ == "__main__":
    main()
