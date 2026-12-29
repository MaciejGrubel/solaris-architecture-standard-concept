#!/usr/bin/env python3
"""
layer1_playwright_contract.py
Warstwa L1: Deterministyczny audyt kontraktowy UI w headless Chromium (Playwright).

Sprawdza:
  1. Suwerenność offline (0 wyjść do zewnętrznych domen CDN/API podczas ładowania strony).
  2. Higienę runtime (0 błędów `console.error`, 0 nieobsłużonych `pageerror`).
  3. Geometrię na wszystkich zadeklarowanych rozdzielczościach (np. 1440x900 i 2560x1440):
     brak poziomego przepełnienia oraz widoczność wymaganych selektorów.
  4. Kontrakt redakcji RBAC (`mode=meeting` vs `mode=full`): sprawdza API oraz DOM,
     że zakazane ciągi z listy `forbidden_in_meeting` zostały fizycznie wycięte.
  5. Zapisuje zrzuty ekranu oraz czysty raport JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from security_and_collision_guard import IsolatedBrowserProfile, enforce_zero_telemetry_env  # noqa: E402


def _is_allowed_app_url(url: str, base_url: str) -> bool:
    if not url or url.startswith(("data:", "blob:", "about:")):
        return True
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if host in ("127.0.0.1", "localhost", "::1"):
        return True
    target_host = (urllib.parse.urlparse(base_url).hostname or "").lower()
    return bool(target_host) and host == target_host


def run_layer1(suite: Dict[str, Any], base_url: str, out_dir: Path) -> Dict[str, Any]:
    enforce_zero_telemetry_env()
    from playwright.sync_api import sync_playwright

    out_dir.mkdir(parents=True, exist_ok=True)
    l1_cfg = suite.get("layer1_contract") or {}
    viewports: List[Dict[str, Any]] = l1_cfg.get("viewports") or [
        {"width": 1440, "height": 900, "required_selectors": []},
        {"width": 2560, "height": 1440, "required_selectors": []},
    ]
    meeting_cfg = l1_cfg.get("meeting_redaction_check") or {}

    started = time.monotonic()
    console_errors: List[str] = []
    page_errors: List[str] = []
    external_requests: List[str] = []
    viewport_results: List[Dict[str, Any]] = []
    screenshots: List[str] = []

    with IsolatedBrowserProfile(prefix="solaris_qa_l1_") as profile_dir:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                headless=True,
                viewport={"width": 1440, "height": 900},
                ignore_https_errors=False,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                ],
            )
            page = context.pages[0] if context.pages else context.new_page()

            page.on(
                "console",
                lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
            )
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on(
                "request",
                lambda req: external_requests.append(req.url) if not _is_allowed_app_url(req.url, base_url) else None,
            )

            page.goto(base_url, wait_until="networkidle", timeout=25000)
            page.wait_for_timeout(800)

            for vp in viewports:
                w = int(vp["width"])
                h = int(vp["height"])
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(600)

                overflow_info = page.evaluate(
                    """() => ({
                        scrollWidth: document.documentElement.scrollWidth,
                        innerWidth: window.innerWidth,
                        scrollHeight: document.documentElement.scrollHeight,
                        innerHeight: window.innerHeight,
                        dataLayout: document.body.getAttribute('data-layout'),
                        dataVisibility: document.body.getAttribute('data-visibility')
                    })"""
                )
                overflow_ok = int(overflow_info["scrollWidth"]) <= int(overflow_info["innerWidth"]) + 4

                sel_checks: List[Dict[str, Any]] = []
                for sel in vp.get("required_selectors") or []:
                    loc = page.locator(sel)
                    count = loc.count()
                    visible = False
                    if count > 0:
                        try:
                            visible = loc.first.is_visible()
                        except Exception:
                            visible = False
                    sel_checks.append({"selector": sel, "count": count, "visible": visible})

                shot_name = f"l1_viewport_{w}x{h}.png"
                shot_path = out_dir / shot_name
                page.screenshot(path=str(shot_path), full_page=False)
                screenshots.append(str(shot_path))

                viewport_results.append(
                    {
                        "viewport": f"{w}x{h}",
                        "overflow_ok": overflow_ok,
                        "metrics": overflow_info,
                        "selectors": sel_checks,
                        "selectors_ok": all(s["visible"] for s in sel_checks),
                        "screenshot": shot_name,
                    }
                )

            # Kontrakt redakcji RBAC (mode=meeting vs mode=full)
            redaction_result: Dict[str, Any] = {"enabled": False, "passed": True}
            if meeting_cfg.get("enabled"):
                forbidden: List[str] = [str(x) for x in (meeting_cfg.get("forbidden_in_meeting") or [])]
                api_path = str(meeting_cfg.get("api_meeting_path") or "/api/state?mode=meeting")
                api_full_url = urllib.parse.urljoin(base_url.rstrip("/") + "/", api_path.lstrip("/"))
                api_leaks: List[str] = []
                api_status = None
                api_error = None
                try:
                    with urllib.request.urlopen(api_full_url, timeout=8) as resp:
                        api_status = resp.status
                        body_txt = resp.read().decode("utf-8", errors="replace").lower()
                        for pat in forbidden:
                            if pat.lower() in body_txt:
                                api_leaks.append(pat)
                except Exception as exc:
                    api_error = str(exc)

                page.set_viewport_size({"width": 1440, "height": 900})
                btn_sel = str(meeting_cfg.get("toggle_button_selector") or "#btnModeMeeting")
                dom_leaks: List[str] = []
                toggled = False
                if page.locator(btn_sel).count() > 0:
                    page.locator(btn_sel).first.click()
                    page.wait_for_timeout(900)
                    toggled = True
                    dom_txt = page.evaluate("() => document.body.innerText").lower()
                    for pat in forbidden:
                        if pat.lower() in dom_txt:
                            dom_leaks.append(pat)
                    shot_meeting = out_dir / "l1_mode_meeting_1440x900.png"
                    page.screenshot(path=str(shot_meeting), full_page=False)
                    screenshots.append(str(shot_meeting))

                redaction_passed = (
                    api_error is None
                    and api_status == 200
                    and len(api_leaks) == 0
                    and toggled
                    and len(dom_leaks) == 0
                )
                redaction_result = {
                    "enabled": True,
                    "api_url": api_full_url,
                    "api_status": api_status,
                    "api_error": api_error,
                    "api_leaks": api_leaks,
                    "toggle_clicked": toggled,
                    "dom_leaks": dom_leaks,
                    "forbidden_checked_count": len(forbidden),
                    "passed": redaction_passed,
                }

            context.close()

    duration_sec = round(time.monotonic() - started, 2)
    passed = (
        len(external_requests) == 0
        and len(console_errors) == 0
        and len(page_errors) == 0
        and all(v["overflow_ok"] and v["selectors_ok"] for v in viewport_results)
        and bool(redaction_result.get("passed", True))
    )

    return {
        "layer": "L1_Playwright_Deterministic_Contract",
        "passed": passed,
        "duration_sec": duration_sec,
        "estimated_cost_usd": 0.0,
        "offline_sovereignty_ok": len(external_requests) == 0,
        "external_requests": external_requests,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "viewports": viewport_results,
        "meeting_redaction": redaction_result,
        "screenshots": screenshots,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Warstwa L1: deterministyczny audyt Playwright")
    parser.add_argument("--suite", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--result-json", required=True)
    args = parser.parse_args()

    suite = json.loads(Path(args.suite).read_text(encoding="utf-8"))
    result = run_layer1(suite, args.base_url, Path(args.out_dir))
    Path(args.result_json).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"layer": "L1", "passed": result["passed"], "duration_sec": result["duration_sec"]}))
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
