#!/usr/bin/env python3
"""
uruchom_plansze_lab02.py (v1.2.1 — Zero-Dependency Stdlib HTTP Server for LAB-02)
Zapewnia obsługę trybów `full` i `meeting` z serwerową redakcją `security_guard_lab02.py`,
optymistyczną kontrolą współbieżności `base_revision`, eksportem SVG/Draw.io oraz zapisem
potwierdzeń decyzji z podpisem SHA-256.
"""
from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import mimetypes
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
LAB02_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from most_drawio_lab02 import export_drawio_from_state, generate_print_svg  # noqa: E402
from security_guard_lab02 import SecurityLeakBlocked, sanitize_state_for_meeting  # noqa: E402
from zbuduj_stan_startowy import atomic_write_json, inject_offline_bootstrap  # noqa: E402

DEFAULT_STATE_PATH = LAB02_ROOT / "dane" / "stan_planszy_lab02.json"
DEFAULT_PROFILE_PATH = LAB02_ROOT / "profile_szablony" / "board_profile.json"
APP_DIR = LAB02_ROOT / "app"
EXPORT_DIR = LAB02_ROOT / "eksport_drawio"
HISTORY_DIR = LAB02_ROOT / "dane" / "historia_zmian"
RECEIPTS_DIR = LAB02_ROOT / "dane" / "potwierdzenia_decyzji"

ALLOWED_MUTATION_KEYS = ("items", "edges", "traces", "annotations", "contradictions", "waves", "scale_levels", "metadata")


def load_json_file(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def compute_state_counts(state: Dict[str, Any]) -> Dict[str, int]:
    items = state.get("items") or []
    return {
        "items": len(items),
        "arch": sum(1 for x in items if x.get("item_type") == "ARCH"),
        "tasks": sum(1 for x in items if x.get("item_type") == "TASK"),
        "edges": len(state.get("edges") or []),
        "contradictions": len(state.get("contradictions") or []),
        "waves": len(state.get("waves") or []),
        "approved": sum(1 for x in items if (x.get("human_decision") or {}).get("status") == "APPROVED"),
        "overridden": sum(1 for x in items if (x.get("human_decision") or {}).get("status") == "OVERRIDDEN"),
        "pending": sum(1 for x in items if (x.get("human_decision") or {}).get("status") == "PENDING"),
    }


def build_print_html_page(state: Dict[str, Any], fmt: str) -> str:
    svg = generate_print_svg(state, fmt=fmt)
    page_size = "A3 landscape" if fmt.upper() == "A3" else "A0 landscape"
    return (
        "<!doctype html><html lang='pl'><head><meta charset='utf-8'>"
        f"<title>Wydruk {fmt.upper()} — Solaris LAB-02</title>"
        f"<style>@page{{size:{page_size};margin:8mm}}body{{margin:0;background:#0f172a;color:#f8fafc}}</style>"
        f"</head><body>{svg}</body></html>"
    )


class Lab02Server(http.server.ThreadingHTTPServer):
    def __init__(
        self,
        server_address: Tuple[str, int],
        handler_cls: type[http.server.BaseHTTPRequestHandler],
        state_path: Path,
        profile_path: Path,
        no_bootstrap_update: bool = False,
    ) -> None:
        super().__init__(server_address, handler_cls)
        self.state_path = state_path.resolve()
        self.profile_path = profile_path.resolve()
        self.no_bootstrap_update = no_bootstrap_update


class Lab02RequestHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_bytes(self, code: int, content_type: str, data: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(code, "application/json; charset=utf-8", raw)

    def _load_state_and_profile(self, mode: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        srv: Lab02Server = self.server  # type: ignore[assignment]
        state = load_json_file(srv.state_path)
        profile = load_json_file(srv.profile_path) if srv.profile_path.is_file() else (state.get("profile") or {})
        state["profile"] = profile
        if mode.lower() == "meeting":
            sanitized = sanitize_state_for_meeting(state, profile=profile)
            return sanitized, sanitized.get("profile") or {}
        state["mode"] = "full"
        return state, profile

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        obj = json.loads(raw.decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("JSON body must be an object.")
        return obj

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        mode = (qs.get("mode") or ["full"])[0].strip().lower()
        fmt = (qs.get("format") or ["A3"])[0].strip().upper()

        if path == "/api/state":
            try:
                state, _ = self._load_state_and_profile(mode)
            except SecurityLeakBlocked as exc:
                self._send_json(500, {"ok": False, "error": "SecurityLeakBlocked", "detail": str(exc)})
                return
            out = dict(state)
            out["ok"] = True
            out["counts"] = compute_state_counts(state)
            self._send_json(200, out)
            return

        if path == "/api/export-print.svg":
            try:
                state, _ = self._load_state_and_profile(mode)
            except SecurityLeakBlocked as exc:
                self._send_json(500, {"ok": False, "error": "SecurityLeakBlocked", "detail": str(exc)})
                return
            svg = generate_print_svg(state, fmt=fmt)
            self._send_bytes(200, "image/svg+xml; charset=utf-8", svg.encode("utf-8"))
            return

        if path == "/print":
            try:
                state, _ = self._load_state_and_profile(mode)
            except SecurityLeakBlocked as exc:
                self._send_json(500, {"ok": False, "error": "SecurityLeakBlocked", "detail": str(exc)})
                return
            page_html = build_print_html_page(state, fmt=fmt)
            self._send_bytes(200, "text/html; charset=utf-8", page_html.encode("utf-8"))
            return

        if path in ("/", "/index.html"):
            rel = "index.html"
        elif path.startswith("/app/"):
            rel = path[len("/app/"):]
        else:
            rel = path.lstrip("/")

        target = (APP_DIR / rel).resolve()
        try:
            target.relative_to(APP_DIR.resolve())
        except ValueError:
            self._send_json(404, {"ok": False, "error": "Not found"})
            return
        if not target.is_file():
            self._send_json(404, {"ok": False, "error": "Not found"})
            return

        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith(("text/", "application/javascript", "application/json")):
            ctype = f"{ctype}; charset=utf-8"
        self._send_bytes(200, ctype, target.read_bytes())

    def do_POST(self) -> None:  # noqa: N802
        srv: Lab02Server = self.server  # type: ignore[assignment]
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/save-state":
            try:
                body = self._read_json_body()
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
                return
            current = load_json_file(srv.state_path)
            cur_rev = int(current.get("revision") or 1)
            base_rev = body.get("base_revision")
            if base_rev is None or int(base_rev) != cur_rev:
                self._send_json(409, {"ok": False, "error": "REVISION_CONFLICT", "current_revision": cur_rev})
                return
            for key in ALLOWED_MUTATION_KEYS:
                if key in body:
                    current[key] = body[key]
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            current["revision"] = cur_rev + 1
            current["updated_at"] = now_iso
            sha = atomic_write_json(srv.state_path, current)
            HISTORY_DIR.mkdir(parents=True, exist_ok=True)
            snap_name = f"rev_{current['revision']:04d}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
            snap_path = HISTORY_DIR / snap_name
            atomic_write_json(snap_path, current)
            boot_updated = False
            if (not srv.no_bootstrap_update) and srv.state_path == DEFAULT_STATE_PATH.resolve():
                boot_updated = inject_offline_bootstrap(APP_DIR / "index.html", current)
            self._send_json(200, {
                "ok": True,
                "revision": current["revision"],
                "updated_at": now_iso,
                "sha256": sha,
                "snapshot_path": str(snap_path),
                "offline_bootstrap_updated": boot_updated,
                "counts": compute_state_counts(current),
            })
            return

        if path == "/api/commit-decisions":
            state, _ = self._load_state_and_profile("full")
            counts = compute_state_counts(state)
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            receipt = {
                "schema": "SolarisOwnerDecisionsReceipt/2.0",
                "timestamp_utc": now_iso,
                "revision": int(state.get("revision") or 1),
                "approved_count": counts["approved"],
                "overridden_count": counts["overridden"],
                "pending_count": counts["pending"],
                "decisions": [
                    {
                        "id": it.get("id"),
                        "status": (it.get("human_decision") or {}).get("status", "PENDING"),
                        "action": (it.get("human_decision") or {}).get("action"),
                    }
                    for it in (state.get("items") or [])
                ],
            }
            RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)
            out_file = RECEIPTS_DIR / f"potwierdzenie_decyzji_rev_{receipt['revision']:04d}.json"
            sha = atomic_write_json(out_file, receipt)
            self._send_json(200, {
                "ok": True,
                "file_path": str(out_file),
                "sha256": sha,
                "approved_count": counts["approved"],
                "overridden_count": counts["overridden"],
                "pending_count": counts["pending"],
                "timestamp_utc": now_iso,
            })
            return

        if path == "/api/export-drawio":
            try:
                full_state, _ = self._load_state_and_profile("full")
                meet_state, _ = self._load_state_and_profile("meeting")
                full_res = export_drawio_from_state(full_state, EXPORT_DIR / "plansza_lab02_pelna.drawio")
                meet_res = export_drawio_from_state(meet_state, EXPORT_DIR / "plansza_lab02_spotkanie.drawio")
                self._send_json(200, {"ok": True, "revision": int(full_state.get("revision") or 1), "full": full_res, "meeting": meet_res})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/refresh-neo4j":
            state, profile = self._load_state_and_profile("full")
            uri = str(profile.get("neo4j_shared_uri") or "http://127.0.0.1:7474/")
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            reachable = False
            http_status = None
            detail = "Brak skonfigurowanego połączenia Neo4j (tryb offline snapshot)."
            if profile.get("neo4j_shared_uri"):
                try:
                    with urllib.request.urlopen(uri, timeout=2.0) as resp:
                        http_status = resp.status
                        reachable = 200 <= resp.status < 400
                        detail = "Połączenie aktywne." if reachable else f"HTTP {resp.status}"
                except Exception as exc:
                    detail = str(exc)
            self._send_json(200, {
                "ok": True,
                "neo4j_status": "LIVE_REACHABLE" if reachable else "OFFLINE_SNAPSHOT",
                "neo4j_reachable": reachable,
                "http_status": http_status,
                "detail": detail,
                "revision": int(state.get("revision") or 1),
                "counts": compute_state_counts(state),
                "checked_at": now_iso,
            })
            return

        self._send_json(404, {"ok": False, "error": "Unknown POST endpoint"})


def main() -> int:
    ap = argparse.ArgumentParser(description="Serwer HTTP Adaptacyjnej Planszy Operacyjnej LAB-02")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8796)
    ap.add_argument("--state", default=str(DEFAULT_STATE_PATH))
    ap.add_argument("--profile", default=str(DEFAULT_PROFILE_PATH))
    ap.add_argument("--no-bootstrap-update", action="store_true")
    args = ap.parse_args()

    srv = Lab02Server(
        (args.host, args.port),
        Lab02RequestHandler,
        state_path=Path(args.state),
        profile_path=Path(args.profile),
        no_bootstrap_update=args.no_bootstrap_update,
    )
    print(f"[LAB-02] Aktywny na http://{args.host}:{args.port} (state={Path(args.state).name})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
