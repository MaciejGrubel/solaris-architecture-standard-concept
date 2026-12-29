#!/usr/bin/env python3
"""
security_guard_lab02.py (v1.2.1 — Synthetic Canary Guard + External Private Denylist Loader)
Deterministyczna bramka redakcji trybu Spotkanie dla adaptacyjnej planszy operacyjnej LAB-02.

Gwarancje bezpieczeństwa (LAB-07):
  - W kodzie publicznym występują WYŁĄCZNIE fikcyjne wzorce kanarkowe zgodne z RFC 5737.
  - Prywatne wzorce produkcyjne są wczytywane wyłącznie z zewnętrznego pliku poza repozytorium
    wskazanego zmienną środowiskową `SOLARIS_LAB02_EXTERNAL_DENYLIST` (JSON: {"patterns": [...]}).
  - Redakcja trybu `meeting` jest wykonywana po stronie serwera metodą allowlist i
    weryfikowana wtórnym skanem `assert_no_denylist_leaks`.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class SecurityLeakBlocked(Exception):
    """Wyjątek rzucany przy wykryciu zabronionego znacznika w ładunku trybu Spotkanie."""


# Wyłącznie fikcyjne wzorce syntetyczne (RFC 5737 TEST-NET-2 + kanarek NDA)
SYNTHETIC_CANARY_SPECS: List[Tuple[str, str]] = [
    ("synthetic_nda_marker", r"SYNTHETIC-NDA-\d+"),
    ("synthetic_rfc5737_ip", r"\b198\.51\.100\.\d{1,3}\b"),
    ("synthetic_canary_host", r"canary-vault\.example\.invalid"),
    ("synthetic_enclave_label", r"ENKLAWA-SYNTETYCZNA-TAJNA"),
    ("synthetic_private_axiom_canary", r"private\s+axiom\s+canary"),
]

COMPILED_BASE_DENYLIST: List[Tuple[str, re.Pattern[str]]] = [
    (name, re.compile(pattern, re.IGNORECASE))
    for name, pattern in SYNTHETIC_CANARY_SPECS
]

ALLOWED_CARBON_REC_FIELDS = (
    "action_verdict",
    "target_project",
    "target_level",
    "rationale_short",
    "confidence",
    "rule_anchor",
    "ontological_check",
)

ALLOWED_ONTOLOGICAL_CHECK_FIELDS = (
    "aligned_p8_p7_p6",
    "scale_verified",
    "figure_id",
    "safety_gate_note",
)


def _load_external_patterns() -> List[Tuple[str, re.Pattern[str]]]:
    ext_path_raw = os.environ.get("SOLARIS_LAB02_EXTERNAL_DENYLIST", "").strip()
    if not ext_path_raw:
        return []
    ext_path = Path(ext_path_raw)
    if not ext_path.is_file():
        return []
    data = json.loads(ext_path.read_text(encoding="utf-8"))
    compiled: List[Tuple[str, re.Pattern[str]]] = []
    for idx, pat in enumerate(data.get("patterns") or [], start=1):
        pat_str = str(pat or "").strip()
        if pat_str:
            compiled.append((f"external_denylist_{idx}", re.compile(pat_str, re.IGNORECASE)))
    return compiled


def _compile_denylist(profile: Optional[Dict[str, Any]] = None) -> List[Tuple[str, re.Pattern[str]]]:
    patterns = list(COMPILED_BASE_DENYLIST)
    patterns.extend(_load_external_patterns())
    if isinstance(profile, dict):
        for idx, pat_str in enumerate(profile.get("extra_redaction_patterns") or [], start=1):
            clean = str(pat_str or "").strip()
            if clean:
                patterns.append((f"profile_extra_{idx}", re.compile(clean, re.IGNORECASE)))
    return patterns


def _first_sentence(text: str, max_len: int = 180) -> str:
    clean = " ".join(str(text or "").strip().split())
    if not clean:
        return ""
    for sep in (". ", "! ", "? "):
        idx = clean.find(sep)
        if 0 < idx < max_len:
            return clean[: idx + 1]
    return clean[:max_len]


def _sanitize_carbon_rec(rec: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(rec, dict):
        return None
    out: Dict[str, Any] = {}
    for key in ALLOWED_CARBON_REC_FIELDS:
        if key == "ontological_check":
            oc = rec.get("ontological_check")
            if isinstance(oc, dict):
                out[key] = {k: oc.get(k) for k in ALLOWED_ONTOLOGICAL_CHECK_FIELDS if k in oc}
        elif key in rec:
            val = rec.get(key)
            if isinstance(val, str):
                out[key] = _first_sentence(val, max_len=240)
            else:
                out[key] = val
    return out


def _sanitize_human_decision(hd: Any) -> Dict[str, Any]:
    if not isinstance(hd, dict):
        return {"status": "PENDING", "action": None, "note": "", "decided_at": None, "decided_by": None}
    return {
        "status": str(hd.get("status") or "PENDING"),
        "action": hd.get("action"),
        "note": "",
        "decided_at": hd.get("decided_at"),
        "decided_by": None,
    }


def _is_item_meeting_safe(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    if str(item.get("visibility_zone") or "").upper() != "MEETING_SAFE":
        return False
    if str(item.get("project_col") or "").lower() == "owner_private":
        return False
    if bool(item.get("nda_restricted", False)):
        return False
    try:
        rbac_tier = int(item.get("rbac_min_tier", 1))
    except (TypeError, ValueError):
        return False
    return rbac_tier <= 2


def _project_safe_item(item: Dict[str, Any]) -> Dict[str, Any]:
    title_safe = str(item.get("meeting_title_pl") or item.get("title_pl") or item.get("label_pl") or "")
    ctx_safe = str(item.get("meeting_context_extended") or item.get("context_extended") or item.get("summary") or "")
    return {
        "id": item.get("id"),
        "item_type": item.get("item_type"),
        "level": item.get("level"),
        "project_col": item.get("project_col"),
        "visibility_zone": "MEETING_SAFE",
        "rbac_min_tier": min(int(item.get("rbac_min_tier", 1)), 2),
        "nda_restricted": False,
        "modes": list(item.get("modes") or []),
        "role": item.get("role") or "",
        "category": item.get("category") or "",
        "title_pl": title_safe,
        "label_pl": str(item.get("label_pl") or title_safe),
        "exec_symbol": item.get("exec_symbol") or "",
        "input_data": item.get("input_data") or "",
        "measurable_goal": item.get("measurable_goal") or "",
        "summary": str(item.get("summary") or _first_sentence(ctx_safe)),
        "context_extended": ctx_safe,
        "status": item.get("status") or "ACTIVE",
        "layout_a0": copy.deepcopy(item.get("layout_a0") or {"x": 0, "y": 0, "w": 220, "h": 92}),
        "carbon_recommendation": _sanitize_carbon_rec(item.get("carbon_recommendation")),
        "human_decision": _sanitize_human_decision(item.get("human_decision")),
    }


def _sanitize_profile_for_meeting(profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(profile, dict):
        return {}
    cols = [
        copy.deepcopy(c)
        for c in (profile.get("columns") or [])
        if isinstance(c, dict) and bool(c.get("meeting_visible", False)) and c.get("key") != "owner_private"
    ]
    return {
        "schema": profile.get("schema") or "SolarisBoardProfile/2.0",
        "profile_id": profile.get("profile_id") or "default_meeting",
        "owner_display_name": profile.get("owner_display_name") or "Reference Steward",
        "board_title": profile.get("board_title") or "Solaris LAB-02",
        "board_subtitle": profile.get("board_subtitle") or "",
        "columns": cols,
        "neo4j_shared_uri": None,
        "neo4j_owner_uri": None,
        "extra_redaction_patterns": [],
    }


def scan_payload_for_leaks(
    payload: Any,
    profile: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    serialized = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    findings: List[Dict[str, str]] = []
    for rule_name, rx in _compile_denylist(profile):
        m = rx.search(serialized)
        if m:
            findings.append({"rule": rule_name, "match_len": str(len(m.group(0)))})
    return findings


def assert_no_denylist_leaks(
    payload: Any,
    profile: Optional[Dict[str, Any]] = None,
) -> None:
    findings = scan_payload_for_leaks(payload, profile=profile)
    if findings:
        rules = ", ".join(sorted({f["rule"] for f in findings}))
        raise SecurityLeakBlocked(f"SecurityLeakBlocked: wykryto naruszenie reguł redakcji ({rules}).")


def sanitize_state_for_meeting(
    state: Dict[str, Any],
    profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    eff_profile = profile if isinstance(profile, dict) else state.get("profile")
    safe_items = [_project_safe_item(it) for it in (state.get("items") or []) if _is_item_meeting_safe(it)]
    safe_ids = {str(it.get("id")) for it in safe_items if it.get("id")}

    safe_edges = [
        copy.deepcopy(e)
        for e in (state.get("edges") or [])
        if isinstance(e, dict)
        and str(e.get("visibility_zone") or "").upper() == "MEETING_SAFE"
        and str(e.get("source")) in safe_ids
        and str(e.get("target")) in safe_ids
    ]
    safe_traces = []
    for tr in state.get("traces") or []:
        if isinstance(tr, dict) and str(tr.get("visibility_zone") or "").upper() == "MEETING_SAFE":
            node_ids = [str(nid) for nid in (tr.get("node_ids") or []) if str(nid) in safe_ids]
            if node_ids:
                t_copy = copy.deepcopy(tr)
                t_copy["node_ids"] = node_ids
                safe_traces.append(t_copy)
    safe_annotations = [
        copy.deepcopy(a)
        for a in (state.get("annotations") or [])
        if isinstance(a, dict) and str(a.get("visibility_zone") or "").upper() == "MEETING_SAFE"
    ]
    safe_contradictions = [
        copy.deepcopy(c)
        for c in (state.get("contradictions") or [])
        if isinstance(c, dict) and str(c.get("visibility_zone") or "").upper() == "MEETING_SAFE"
    ]
    safe_waves = []
    for w in state.get("waves") or []:
        if isinstance(w, dict) and str(w.get("visibility_zone") or "").upper() == "MEETING_SAFE":
            t_ids = [str(tid) for tid in (w.get("task_ids") or []) if str(tid) in safe_ids]
            w_copy = copy.deepcopy(w)
            w_copy["task_ids"] = t_ids
            safe_waves.append(w_copy)

    out_state = {
        "schema": state.get("schema") or "SolarisBoardState/2.0",
        "revision": int(state.get("revision") or 1),
        "updated_at": state.get("updated_at") or "",
        "mode": "meeting",
        "profile_id": state.get("profile_id") or "default_meeting",
        "profile": _sanitize_profile_for_meeting(eff_profile),
        "metadata": copy.deepcopy(state.get("metadata") or {}),
        "scale_levels": copy.deepcopy(state.get("scale_levels") or []),
        "items": safe_items,
        "edges": safe_edges,
        "traces": safe_traces,
        "annotations": safe_annotations,
        "contradictions": safe_contradictions,
        "waves": safe_waves,
    }
    assert_no_denylist_leaks(out_state, profile=eff_profile)
    return out_state


def run_self_test() -> int:
    sample_state = {
        "schema": "SolarisBoardState/2.0",
        "revision": 1,
        "profile": {"columns": [{"key": "solaris", "meeting_visible": True}, {"key": "owner_private", "meeting_visible": False}]},
        "items": [
            {
                "id": "pub_1",
                "item_type": "ARCH",
                "level": 8,
                "project_col": "solaris",
                "visibility_zone": "MEETING_SAFE",
                "rbac_min_tier": 1,
                "nda_restricted": False,
                "title_pl": "Korzeń Spójności (P8)",
                "human_decision": {"status": "PENDING", "note": "prywatna notatka"},
            },
            {
                "id": "priv_1",
                "item_type": "TASK",
                "level": 4,
                "project_col": "owner_private",
                "visibility_zone": "FULL_ONLY",
                "rbac_min_tier": 4,
                "nda_restricted": True,
                "title_pl": "SYNTHETIC-NDA-99 / 198.51.100.77",
            },
        ],
        "edges": [{"id": "e1", "source": "pub_1", "target": "priv_1", "visibility_zone": "MEETING_SAFE"}],
        "traces": [],
        "annotations": [],
        "contradictions": [],
        "waves": [],
    }
    sanitized = sanitize_state_for_meeting(sample_state)
    assert len(sanitized["items"]) == 1 and sanitized["items"][0]["id"] == "pub_1"
    assert sanitized["items"][0]["human_decision"]["note"] == ""
    assert len(sanitized["edges"]) == 0

    leak_blocked = False
    try:
        bad = copy.deepcopy(sample_state)
        bad["items"][0]["title_pl"] = "canary-vault.example.invalid"
        sanitize_state_for_meeting(bad)
    except SecurityLeakBlocked:
        leak_blocked = True
    assert leak_blocked

    print(json.dumps({"self_test": "PASS", "synthetic_canary_blocked": leak_blocked, "safe_items": len(sanitized["items"])}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="LAB-02 Synthetic Redaction Guard")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return run_self_test()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
