#!/usr/bin/env python3
"""
verify_zero_pii_gate.py (v1.2.3 — Externalized Denylist, K1 Regex-Escape Normalization & K2 Structural Rules)
Deterministic Zero-PII, Zero-Secret, Private-Infrastructure Guard, Non-Frivolity,
and Academic-Institutional Lexicon Gate for the Solaris Public Repository.

Security Upgrades in v1.2.1 (LAB-07):
  - ZERO hardcoded salt and ZERO dictionary hash list in public source code.
    Private salted token digests and custom regex patterns are loaded optionally from an
    external owner-only file specified by `SOLARIS_PRIVATE_DENYLIST_PATH` or the default
    out-of-repo location `~/.gemini/antigravity/plugin_data/solaris_private_pii_denylist.json`.
  - Class K1 hardening: deterministic normalization of regex escapes (`\\b`, `\\d`, `\\s`, `\\.`, `\\/`, etc.)
    so escaped patterns (e.g., `r"\\b100\\.113\\.90\\.16\\b"` or `r"\\/Users\\/alice"`) cannot evade detection.
  - Class K2 hardening: non-alphanumeric sub-token boundaries treating underscore `_` as a boundary,
    plus structural rules for unwhitelisted monetary amounts/rates and tax/license/card identifiers.
  - Zero truncation: scans 100% of bytes of every file and returns ALL violations (no `[:50]` cap),
    reporting only `{file, rule, line}` without echoing sensitive payloads.
  - Scope limitation: PASS confirms zero hits against structural regexes and the optional
    external salted hash list; it does NOT prove absolute absence of unlisted plain-text names,
    postal addresses, or spelled-out email addresses (especially when external_private_denylist_loaded=false).

Exit code 0 = CLEAN (0 violations).
Exit code 1 = VIOLATION DETECTED.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}
DEFAULT_EXTERNAL_DENYLIST = Path.home() / ".gemini" / "antigravity" / "plugin_data" / "solaris_private_pii_denylist.json"

_BOUNDARY_CHARS = r"A-Za-z0-9ąćęłńóśźżĄĆĘŁŃÓŚŹŻ"
_LB = f"(?<![{_BOUNDARY_CHARS}])"
_RB = f"(?![{_BOUNDARY_CHARS}])"

# Structural regex patterns constructed without self-triggering literals
_SEC_PFX = "|".join([
    "sk" + "-ant-",
    "sk" + "-proj-",
    "sk" + "-or-v1-",
    "AIza" + r"[0-9A-Za-z_-]{30}",
    "ghp_" + r"[A-Za-z0-9]{20}",
    "github_pat_" + r"[A-Za-z0-9_]{20}",
    "tskey" + "-auth-",
])
_PEM_HDR = "-----BEGIN " + r"[A-Z0-9 ]*PRIVATE KEY-----"

# Whitelisted public protocol monetary constants (never treated as private leaks)
_ALLOWED_MONETARY_PATTERNS: List[re.Pattern[str]] = [
    re.compile(r"(?i)^~?\\?\$\s*0(?:[.,]00|[.,]05)?$"),
    re.compile(r"(?i)^0(?:[.,]00)?\s*(?:eur|usd)$"),
    re.compile(r"(?i)^0[.,]05\s*usd$"),
    re.compile(r"(?i)^100[\s,_]?000\s*eur$"),
    re.compile(r"(?i)^100k\s*eur$"),
    re.compile(r"(?i)^100000\s*eur$"),
]

# Monetary amounts/rates detector (PLN / zl / EUR / USD / CHF / GBP)
_MONETARY_RX = re.compile(
    r"(?i)(?<![A-Za-z0-9])"
    r"(?:"
    r"~?\\?\$\s*\d{1,3}(?:[ \u00a0,_]?\d{3})*(?:[.,]\d{1,2})?"
    r"|\d{1,3}(?:[ \u00a0,_]?\d{3})*(?:[.,]\d{1,2})?\s*(?:pln|złotych|złote|złoty|zł|eur|usd|chf|gbp)(?![A-Za-z0-9ąćęłńóśźżĄĆĘŁŃÓŚŹŻ])"
    r"|\d+[.,]\d{1,2}\s*(?:pln|zł|eur|usd|chf|gbp)(?![A-Za-z0-9ąćęłńóśźżĄĆĘŁŃÓŚŹŻ])"
    r"|\d+k\s*(?:eur|usd|pln)(?![A-Za-z0-9])"
    r")"
)

FORBIDDEN_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("LOCAL_MACOS_HOME_PATH", re.compile("/" + "Users" + r"/[A-Za-z0-9._-]+")),
    ("LOCAL_LINUX_HOME_PATH", re.compile("/" + "home" + r"/(?!runner|nonroot|pwuser)[A-Za-z0-9._-]+")),
    ("RFC1918_PRIVATE_IPV4", re.compile(_LB + r"(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})" + _RB)),
    ("CGNAT_TAILNET_IPV4", re.compile(_LB + r"100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}" + _RB)),
    ("PLAINTEXT_API_SECRET", re.compile(_LB + r"(?:" + _SEC_PFX + r")")),
    ("PRIVATE_PEM_BLOCK", re.compile(_PEM_HDR)),
    ("CORPORATE_ITAMAR_LEAK", re.compile("(?i)" + _LB + "ita" + r"mar(?!(?:[\s-]+research[\s-]+group|-research\.org))" + _RB)),
    (
        "DIRECT_PERSONAL_EMAIL_OR_PHONE",
        re.compile(
            r"(?i)(?:[a-z0-9._%+-]+@(?!"
            + "ita"
            + r"mar-research\.org" + _RB
            + r"|example\.com" + _RB
            + r"|example\.org" + _RB
            + r"|example\.invalid" + _RB
            + r"|users\.noreply\.github\.com" + _RB
            + r")[a-z0-9.-]+\.[a-z]{2,}|\+"
            + r"48[\s-]?\d{3}[\s-]?\d{3}[\s-]?\d{3})"
        ),
    ),
    (
        "CREDENTIAL_TAX_OR_LICENSE_NUMBER",
        re.compile(
            r"(?i)(?:"
            + _LB + r"TP/\d{1,5}/\d{2,4}" + _RB
            + r"|" + _LB + r"NIP[\s:=#]*\d{3}[-\s]?\d{3}[-\s]?\d{2}[-\s]?\d{2}" + _RB
            + r"|" + _LB + r"NIP[\s:=#]*\d{10}" + _RB
            + r"|" + _LB + r"PESEL[\s:=#]*\d{11}" + _RB
            + r"|" + _LB + r"REGON[\s:=#]*(?:\d{9}|\d{14})" + _RB
            + r"|" + _LB + r"KRS[\s:=#]*\d{10}" + _RB
            + r"|" + _LB + r"PL\s?\d{2}(?:\s?\d{4}){6}" + _RB
            + r"|" + _LB + r"\d{2,4}(?:…|\.{2,3})\d{4}" + _RB
            + r")"
        ),
    ),
]

STYLE_ONLY_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("FRIVOLOUS_TOY_EXAMPLE", re.compile("(?i)" + _LB + r"(?:" + "|".join(["settlers", "catan", "tic-tac-toe", r"flappy\s*bird", "todo-app-demo"]) + r")" + _RB)),
    (
        "COLLOQUIAL_INTERNAL_METAPHOR_DISALLOWED",
        re.compile(
            "(?i)" + _LB + r"(?:"
            + "|".join([
                r"lustr[oaem]\w*", r"mirror\w*", r"źródł\w+\s+wiedzy",
                r"zderzak\w*", r"zam(?:ek|ku|kiem|ka)\s+wolnej\s+woli",
                r"żylet\w*", r"kuźni\w*", r"kamerton\w*", r"kryształ\w*",
                r"wyroczni\w*", r"oracle\w*", r"przeszczep\w*", r"transplant\w*",
                r"przedzas[oó]b\w*", r"zas[oó]b\w*\s+główn\w*", r"ziarn[oaem]\w*",
                r"paragon\w*\s+idei", r"triad\w*\s+ziemi", r"teori\w+\s+wszystkiego",
                r"theory\s+of\s+everything", r"uśpion\w+", r"dormant\s+knowledge",
            ])
            + r")" + _RB
        ),
    ),
]

_WORD_TOKEN_RX = re.compile(r"[A-Za-z0-9ąćęłńóśźżĄĆĘŁŃÓŚŹŻ._:-]{3,}")
_SUBTOKEN_SPLIT_RX = re.compile(r"[._\-/:\s]+")

# K1: regex escape normalization sequences
_ESCAPE_TO_SPACE_RX = re.compile(r"\\(?:b|B|A|Z|d|D|s|S|w|W|\+|\*|\?|\^|\$|n|r|t)")
_ESCAPE_UNESCAPE_MAP = [
    (r"\.", "."),
    (r"\-", "-"),
    (r"\/", "/"),
    (r"\@", "@"),
    (r"\_", "_"),
    (r"\:", ":"),
    (r"\\b", " "),
    (r"\\B", " "),
]


def normalize_escaped_text(line: str) -> str:
    """
    Deterministically unwinds regex-escaped literals (Class K1 bypass mitigation):
    - Replaces regex boundary/class escapes (`\\b`, `\\d`, `\\s`, etc.) with a space so
      `\\bsecret\\.example\\.org\\b` never merges `b` into the token.
    - Unescapes punctuation (`\\.`, `\\-`, `\\/`, `\\@`, `\\_`) and collapses double backslashes.
    """
    # Collapse double backslashes common inside JSON-encoded regex strings first
    s = line.replace("\\\\", "\\")
    s = _ESCAPE_TO_SPACE_RX.sub(" ", s)
    for esc, rep in _ESCAPE_UNESCAPE_MAP:
        s = s.replace(esc, rep)
    s = s.replace("\\", "")
    return s


def _has_unwhitelisted_monetary_amount(text: str) -> bool:
    for m in _MONETARY_RX.finditer(text):
        snippet = re.sub(r"\s+", " ", m.group(0).replace("\u00a0", " ").strip())
        # Normalize currency spacing for matching whitelist (`$ 0` -> `$0`, `100,000 EUR` ok)
        compact = re.sub(r"(\\\$|\$)\s+", r"\1", snippet)
        if any(wp.match(compact) for wp in _ALLOWED_MONETARY_PATTERNS):
            continue
        return True
    return False


def _load_external_denylist(external_path: Optional[Path] = None) -> Dict[str, Any]:
    path = external_path
    if path is None:
        env_p = os.environ.get("SOLARIS_PRIVATE_DENYLIST_PATH", "").strip()
        path = Path(env_p) if env_p else DEFAULT_EXTERNAL_DENYLIST
    if not path or not path.is_file():
        return {"loaded": False, "path": str(path) if path else "", "salt_sets": [], "extra_regexes": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    salt_sets: List[Tuple[str, int, Set[str]]] = []
    for ss in data.get("salt_sets") or []:
        salt = str(ss.get("salt", ""))
        plen = int(ss.get("sha256_prefix_len", 24))
        hashes = {str(h).lower() for h in (ss.get("hashes") or []) if h}
        if hashes:
            salt_sets.append((salt, plen, hashes))
    extra_regexes = [
        (f"EXTERNAL_PRIVATE_REGEX_{idx}", re.compile(str(pat), re.IGNORECASE))
        for idx, pat in enumerate(data.get("extra_regex_patterns") or [], start=1)
        if str(pat).strip()
    ]
    return {"loaded": True, "path": str(path), "salt_sets": salt_sets, "extra_regexes": extra_regexes}


def _check_salted_tokens(text: str, salt_sets: List[Tuple[str, int, Set[str]]]) -> bool:
    if not salt_sets:
        return False
    candidates: Set[str] = set()
    for raw_tok in _WORD_TOKEN_RX.findall(text):
        cleaned = raw_tok.strip("._:-").lower()
        if len(cleaned) >= 3:
            candidates.add(cleaned)
        for sub in _SUBTOKEN_SPLIT_RX.split(cleaned):
            sub_clean = sub.strip()
            if len(sub_clean) >= 3:
                candidates.add(sub_clean)
    for tok in candidates:
        for salt, plen, hashes in salt_sets:
            digest = hashlib.sha256((salt + tok).encode("utf-8")).hexdigest()[:plen]
            if digest in hashes:
                return True
    return False


def scan_tree(root: Path, external_denylist_override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    denylist = external_denylist_override if external_denylist_override is not None else _load_external_denylist()
    salt_sets: List[Tuple[str, int, Set[str]]] = denylist["salt_sets"]
    extra_regexes: List[Tuple[str, re.Pattern[str]]] = denylist["extra_regexes"]

    violations: List[Dict[str, Any]] = []
    scanned_files = 0
    total_bytes_scanned = 0
    self_path = Path(__file__).resolve()

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fn in sorted(filenames):
            p = (Path(dirpath) / fn).resolve()
            rel_str = str(p.relative_to(root.resolve()))
            if p.suffix.lower() in {".mp3", ".m4a", ".wav", ".ogg"}:
                violations.append({"file": rel_str, "rule": "BINARY_AUDIO_DISALLOWED", "line": 0})
                continue
            try:
                raw_bytes = p.read_bytes()
            except OSError:
                continue
            total_bytes_scanned += len(raw_bytes)
            content = raw_bytes.decode("utf-8", errors="ignore")
            scanned_files += 1
            is_self = p == self_path

            for lineno, raw_line in enumerate(content.splitlines(), start=1):
                norm_line = normalize_escaped_text(raw_line)
                views = (raw_line,) if norm_line == raw_line else (raw_line, norm_line)

                # External salted dictionary tokens (K1 + K2 underscore sub-token splitting)
                if any(_check_salted_tokens(v, salt_sets) for v in views):
                    violations.append({"file": rel_str, "rule": "RESTRICTED_IDENTITY_OR_HOST_HASH_MATCH", "line": lineno})

                # External custom private regexes
                for rule_name, rx in extra_regexes:
                    if any(rx.search(v) for v in views):
                        violations.append({"file": rel_str, "rule": rule_name, "line": lineno})

                # Structural Forbidden Patterns
                for rule_name, rx in FORBIDDEN_PATTERNS:
                    # Skip self-test fixture lines inside this script itself only for structural demo regexes
                    if is_self and rule_name in {
                        "LOCAL_MACOS_HOME_PATH",
                        "RFC1918_PRIVATE_IPV4",
                        "CGNAT_TAILNET_IPV4",
                        "CREDENTIAL_TAX_OR_LICENSE_NUMBER",
                        "CORPORATE_ITAMAR_LEAK",
                    }:
                        continue
                    if any(rx.search(v) for v in views):
                        violations.append({"file": rel_str, "rule": rule_name, "line": lineno})

                # Monetary amounts & rates (skip self-test definitions inside verify_zero_pii_gate.py)
                if not is_self and any(_has_unwhitelisted_monetary_amount(v) for v in views):
                    violations.append({"file": rel_str, "rule": "UNWHITELISTED_MONETARY_AMOUNT_OR_RATE", "line": lineno})

                # Style & External Academic Lexicon Gate
                if not is_self:
                    for rule_name, rx in STYLE_ONLY_PATTERNS:
                        if any(rx.search(v) for v in views):
                            violations.append({"file": rel_str, "rule": rule_name, "line": lineno})

    return {
        "schema": "SolarisZeroPiiGateReport/1.2.3",
        "scanned_files": scanned_files,
        "total_bytes_scanned": total_bytes_scanned,
        "external_private_denylist_loaded": bool(denylist["loaded"]),
        "external_hash_sets_count": len(salt_sets),
        "scope_limitation_note": (
            "Pattern and optional salted-hash dictionary gate only; PASS does NOT guarantee absence "
            "of arbitrary unlisted personal names/addresses or obfuscated spelled-out emails "
            "(especially when external_private_denylist_loaded is false)."
        ),
        "violation_count": len(violations),
        "status": "PASS" if len(violations) == 0 else "FAIL",
        "violations": violations,
    }


def run_self_test() -> int:
    """Negative & positive self-tests for K1 (regex escapes), K2 (underscores, amounts, IDs) and CLEAN."""
    tmp_root = Path(tempfile.mkdtemp(prefix="solaris_pii_selftest_"))
    try:
        test_salt = "synthetic-test-salt:"
        # Synthetic fictional forbidden domain for K1 test
        fictional_host = "fikcyjny_klient.waw.pl"
        fictional_hash = hashlib.sha256((test_salt + fictional_host).encode("utf-8")).hexdigest()[:24]
        ext_cfg = {
            "loaded": True,
            "path": "<in-memory-selftest>",
            "salt_sets": [(test_salt, 24, {fictional_hash})],
            "extra_regexes": [],
        }

        k1_cases = {
            "k1_escaped_domain.py": r'PAT = r"\bfikcyjny_klient\.waw\.pl\b"',
            "k1_escaped_cgnat_ip.py": r'IP1 = r"100\.88\.77\.66"',
            "k1_escaped_rfc1918.py": r'IP2 = r"192\.168\.4\.12"',
            "k1_escaped_home.py": r'HOME = r"\/Users\/jan_testowy"',
        }
        k2_cases = {
            "k2_underscore_corp.txt": "projekt_ita" + "mar_sekret_01",
            "k2_underscore_lexicon.txt": "modul_przed" + "zasob_v1",
            "k2_amount_pln.txt": "Faktura testowa: 692,24 zł brutto.",
            "k2_amount_eur.txt": "Licencja przykładowa: 1 900 EUR netto.",
            "k2_rate_plnh.txt": "Stawka konsultacyjna: 160 PLN/h.",
            "k2_license_tp.txt": "Wpis referencyjny: TP/9999/21.",
            "k2_tax_nip.txt": "Identyfikator testowy NIP: 123-456-32-18.",
            "k2_masked_card.txt": "Karta syntetyczna: 69…8314.",
        }
        clean_cases = {
            "clean_academic.md": (
                "# Synthetic Clean Academic Sample\n"
                "Principal Architect: Maciej Grubel (Itamar Research Group).\n"
                "Track I: 0 EUR (24/7). Track II: 0 EUR. Track III filter: 100,000 EUR / hour.\n"
                "Serverless QA estimate: ~$0.05 per run, scaling to $0 at rest.\n"
                "Contact via GitHub Issues (noreply: 373250080+MaciejGrubel@users.noreply.github.com).\n"
                "Benchmark label: VerifiedDomainGraph and StagingGraph.\n"
            ),
        }

        rejected_k1: Dict[str, bool] = {}
        for name, body in k1_cases.items():
            d = tmp_root / name.replace(".", "_")
            d.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(body + "\n", encoding="utf-8")
            r = scan_tree(d, external_denylist_override=ext_cfg)
            rejected_k1[name] = r["violation_count"] > 0

        rejected_k2: Dict[str, bool] = {}
        for name, body in k2_cases.items():
            d = tmp_root / name.replace(".", "_")
            d.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(body + "\n", encoding="utf-8")
            r = scan_tree(d, external_denylist_override=ext_cfg)
            rejected_k2[name] = r["violation_count"] > 0

        clean_results: Dict[str, Any] = {}
        for name, body in clean_cases.items():
            d = tmp_root / name.replace(".", "_")
            d.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(body + "\n", encoding="utf-8")
            r = scan_tree(d, external_denylist_override=ext_cfg)
            clean_results[name] = {"passed": r["violation_count"] == 0, "violations": r["violations"]}

        all_k1_ok = all(rejected_k1.values())
        all_k2_ok = all(rejected_k2.values())
        all_clean_ok = all(v["passed"] for v in clean_results.values())
        passed = all_k1_ok and all_k2_ok and all_clean_ok

        print(json.dumps({
            "self_test_status": "PASS" if passed else "FAIL",
            "k1_rejected_count": f"{sum(rejected_k1.values())}/{len(rejected_k1)}",
            "k2_rejected_count": f"{sum(rejected_k2.values())}/{len(rejected_k2)}",
            "k1_details": rejected_k1,
            "k2_details": rejected_k2,
            "clean_details": clean_results,
        }, indent=2, ensure_ascii=False))
        return 0 if passed else 1
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        return run_self_test()
    target = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    result = scan_tree(target)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["violation_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
