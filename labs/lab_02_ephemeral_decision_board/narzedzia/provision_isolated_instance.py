#!/usr/bin/env python3
"""
provision_isolated_instance.py (v1.2.1 — Clean Sterile Instance Provisioner)
Tworzy odizolowaną, wolną od danych prywatnych instancję roboczą LAB-02 dla nowego podmiotu.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

SCRIPT_DIR = Path(__file__).resolve().parent
LAB02_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from security_guard_lab02 import assert_no_denylist_leaks, sanitize_state_for_meeting  # noqa: E402
from zbuduj_stan_startowy import atomic_write_json, inject_offline_bootstrap  # noqa: E402


def _slugify(value: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "_", (value or "instance").lower()).strip("_")
    return clean or "instance"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_isolated_instance(
    owner_name: str,
    private_label: str,
    output_dir: Path,
    source_state_path: Path,
    source_profile_path: Path,
) -> Dict[str, Any]:
    src_state = json.loads(source_state_path.read_text(encoding="utf-8"))
    src_profile = json.loads(source_profile_path.read_text(encoding="utf-8"))
    safe_state = sanitize_state_for_meeting(src_state, profile=src_profile)
    slug = _slugify(owner_name)
    safe_state["profile_id"] = f"isolated_{slug}"
    safe_state["profile"]["profile_id"] = f"isolated_{slug}"
    safe_state["profile"]["owner_display_name"] = owner_name
    safe_state["profile"]["board_title"] = f"Solaris LAB-02 — {owner_name}"
    safe_state["metadata"]["title"] = f"Solaris LAB-02 — {owner_name}"
    safe_state["metadata"]["provisioned_from"] = "helios_synthetic_reference_v1_2_1"
    safe_state["metadata"]["private_zone_label"] = private_label
    assert_no_denylist_leaks(safe_state, profile=src_profile)

    if output_dir.exists():
        shutil.rmtree(output_dir)
    for sub in ("app", "dane", "narzedzia", "profile_szablony", "eksport_drawio"):
        (output_dir / sub).mkdir(parents=True, exist_ok=True)

    for rel in (
        "app/index.html",
        "app/styles.css",
        "app/board_engine.js",
        "app/voice_controller.js",
        "narzedzia/security_guard_lab02.py",
        "narzedzia/most_drawio_lab02.py",
        "narzedzia/uruchom_plansze_lab02.py",
        "narzedzia/zbuduj_stan_startowy.py",
        "narzedzia/provision_isolated_instance.py",
        "Otworz_Plansze_LAB02.command",
    ):
        shutil.copy2(LAB02_ROOT / rel, output_dir / rel)

    out_profile = output_dir / "profile_szablony" / "board_profile.json"
    out_state = output_dir / "dane" / "stan_planszy_lab02.json"
    atomic_write_json(out_profile, safe_state["profile"])
    atomic_write_json(out_state, safe_state)
    inject_offline_bootstrap(output_dir / "app" / "index.html", safe_state)

    files_sha: Dict[str, str] = {}
    for item in sorted(output_dir.rglob("*")):
        if item.is_file():
            files_sha[str(item.relative_to(output_dir))] = _sha256_file(item)

    manifest = {
        "schema": "SolarisIsolatedInstanceManifest/2.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "owner_name": owner_name,
        "private_label": private_label,
        "profile_id": safe_state["profile_id"],
        "zero_leak_verified": True,
        "shared_items_count": len(safe_state["items"]),
        "files_sha256": files_sha,
    }
    atomic_write_json(output_dir / "MANIFEST_SHA256.json", manifest)
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description="Generator izolowanej instancji LAB-02")
    ap.add_argument("--owner", required=True)
    ap.add_argument("--private-label", default="Isolated Private Zone")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--source-state", default=str(LAB02_ROOT / "dane" / "stan_planszy_lab02.json"))
    ap.add_argument("--source-profile", default=str(LAB02_ROOT / "profile_szablony" / "board_profile.json"))
    args = ap.parse_args()
    manifest = build_isolated_instance(
        owner_name=args.owner,
        private_label=args.private_label,
        output_dir=Path(args.out_dir).resolve(),
        source_state_path=Path(args.source_state).resolve(),
        source_profile_path=Path(args.source_profile).resolve(),
    )
    print(json.dumps({"ok": True, "out_dir": str(Path(args.out_dir).resolve()), "shared_items_count": manifest["shared_items_count"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
