#!/usr/bin/env python3
"""
zbuduj_stan_startowy.py (v1.2.1 — 100% Synthetic Helios Materials & Metrology Consortium)
Deterministycznie generuje `dane/stan_planszy_lab02.json` oraz wstrzykuje IDENTYCZNY JSON
do `<script id="offline-bootstrap-state" type="application/json">` w `app/index.html`.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List

LAB02_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROFILE_PATH = LAB02_ROOT / "profile_szablony" / "board_profile.json"
DEFAULT_STATE_PATH = LAB02_ROOT / "dane" / "stan_planszy_lab02.json"
DEFAULT_INDEX_PATH = LAB02_ROOT / "app" / "index.html"

BOOTSTRAP_RE = re.compile(
    r'(<script\s+id="offline-bootstrap-state"\s+type="application/json">)(.*?)(</script>)',
    re.DOTALL,
)


def atomic_write_json(path: Path, data: Dict[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".lab02_tmp_", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(raw)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def inject_offline_bootstrap(index_path: Path, state: Dict[str, Any]) -> bool:
    if not index_path.is_file():
        return False
    html = index_path.read_text(encoding="utf-8")
    if not BOOTSTRAP_RE.search(html):
        return False
    encoded = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    safe_encoded = encoded.replace("</", "<\\/").replace("<!--", "<\\!--")
    updated = BOOTSTRAP_RE.sub(lambda m: f"{m.group(1)}{safe_encoded}{m.group(3)}", html, count=1)
    fd, tmp_name = tempfile.mkstemp(prefix=".lab02_html_", suffix=".html", dir=str(index_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(updated)
        os.replace(tmp_name, index_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return True


def _make_item(
    item_id: str,
    item_type: str,
    level: int,
    project_col: str,
    title_pl: str,
    exec_symbol: str,
    summary: str,
    context_extended: str,
    *,
    role: str = "Architektura",
    category: str = "Węzeł odniesienia",
    visibility_zone: str = "MEETING_SAFE",
    rbac_min_tier: int = 1,
    nda_restricted: bool = False,
    modes: List[str] | None = None,
    input_data: str = "Syntetyczny zbiór referencyjny Helios",
    measurable_goal: str = "Spójność formalna i brak wycieków w trybie Spotkanie",
    status: str = "ACTIVE",
    col_idx: int = 0,
    row_offset: int = 0,
    carbon_rec: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    x = 180 + col_idx * 420
    y = 140 + (9 - level) * 165 + row_offset * 108
    return {
        "id": item_id,
        "item_type": item_type,
        "level": level,
        "project_col": project_col,
        "visibility_zone": visibility_zone,
        "rbac_min_tier": rbac_min_tier,
        "nda_restricted": nda_restricted,
        "modes": modes or (["BG"] if visibility_zone == "MEETING_SAFE" else ["HITL"]),
        "role": role,
        "category": category,
        "title_pl": title_pl,
        "label_pl": title_pl,
        "exec_symbol": exec_symbol,
        "input_data": input_data,
        "measurable_goal": measurable_goal,
        "summary": summary,
        "context_extended": context_extended,
        "meeting_title_pl": title_pl if visibility_zone == "MEETING_SAFE" else None,
        "meeting_context_extended": context_extended if visibility_zone == "MEETING_SAFE" else None,
        "status": status,
        "layout_a0": {"x": x, "y": y, "w": 320, "h": 92},
        "carbon_recommendation": carbon_rec,
        "human_decision": {
            "status": "PENDING",
            "action": None,
            "note": "",
            "decided_at": None,
            "decided_by": None,
        },
    }


def build_initial_state(profile_path: Path = DEFAULT_PROFILE_PATH) -> Dict[str, Any]:
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    generated_at = "2026-12-29T21:30:00Z"

    scale_levels = [
        {"id": "scale_p9", "level": 9, "code": "P9", "label_pl": "P9 · Suwerenna Wola", "name_pl": "Horyzont Otwarty i Wolna Wola", "exec_symbol": "OpenHorizonSovereignWill", "role_description": "Niezbywalna decyzja człowieka i otwartość na surowsze kryteria.", "color": "#f59e0b", "band_color": "rgba(245,158,11,0.08)"},
        {"id": "scale_p8", "level": 8, "code": "P8", "label_pl": "P8 · Spójność Aksjomatyczna", "name_pl": "Korzeń Niesprzeczności", "exec_symbol": "AxiomRoot", "role_description": "Wnioskowanie celowe od założeń nadrzędnych do narzędzi.", "color": "#eab308", "band_color": "rgba(234,179,8,0.07)"},
        {"id": "scale_p7", "level": 7, "code": "P7", "label_pl": "P7 · Kanon Etyczny", "name_pl": "Normy Deontyczne", "exec_symbol": "NormativeEthicsCanon", "role_description": "Zamknięty korpus zakazów dla automatów i ochrona godności.", "color": "#a855f7", "band_color": "rgba(168,85,247,0.07)"},
        {"id": "scale_p6", "level": 6, "code": "P6", "label_pl": "P6 · Graf Domenowy", "name_pl": "Zweryfikowana Ontologia", "exec_symbol": "VerifiedDomainGraph", "role_description": "Spójna pamięć instytucjonalna i umowy referencyjne.", "color": "#38bdf8", "band_color": "rgba(56,189,248,0.07)"},
        {"id": "scale_p5", "level": 5, "code": "P5", "label_pl": "P5 · Dobro Wspólne", "name_pl": "Federacja Badawcza", "exec_symbol": "FederatedCommons", "role_description": "Wspólne standardy konsorcjum bez eksportu tajemnic.", "color": "#2dd4bf", "band_color": "rgba(45,212,191,0.07)"},
        {"id": "scale_p4", "level": 4, "code": "P4", "label_pl": "P4 · Prawo i Kryptografia", "name_pl": "Bramki Ustawowe", "exec_symbol": "LawAndCryptography", "role_description": "Podpis kwalifikowany QES, pieczęć QSeal, znacznik QTimestamp i PDF/A.", "color": "#60a5fa", "band_color": "rgba(96,165,250,0.07)"},
        {"id": "scale_p3", "level": 3, "code": "P3", "label_pl": "P3 · Potoki Agentowe", "name_pl": "Automatyzacja Segmentowa", "exec_symbol": "SegmentedAgentPipeline", "role_description": "Przetwarzanie wsadowe i testy automatyczne w środowisku walidacyjnym.", "color": "#34d399", "band_color": "rgba(52,211,153,0.07)"},
        {"id": "scale_p2", "level": 2, "code": "P2", "label_pl": "P2 · Procesy Instytucji", "name_pl": "Obiegi Laboratoryjne", "exec_symbol": "OrganizationProcess", "role_description": "Harmongramy pomiarów, walidacja próbek i kontrola jakości.", "color": "#4ade80", "band_color": "rgba(74,222,128,0.07)"},
        {"id": "scale_p1", "level": 1, "code": "P1", "label_pl": "P1 · Operacja Lokalna", "name_pl": "Wykonanie Jednostkowe", "exec_symbol": "IndividualExecution", "role_description": "Pojedynczy odczyt pomiarowy, eksport XML lub akcja operatora.", "color": "#94a3b8", "band_color": "rgba(148,163,184,0.07)"},
    ]

    items: List[Dict[str, Any]] = [
        # P9
        _make_item("node_p9_hitl_gate", "ARCH", 9, "solaris", "Bramka Autoryzacji Decyzyjnej (P9)", "HumanOverrideGate",
                   "Niezbywalna decyzja człowieka bez kolapsu modalnego.",
                   "Oddziela optymalizację algorytmiczną od wiążącego aktu woli. Każde świadome odstępstwo trafia do rejestru audytu bez nadpisywania normy rdzeniowej.",
                   col_idx=0, category="Aksjomat ustrojowy"),
        _make_item("task_p9_logician_socket", "TASK", 9, "laboratorium", "Kalibracja kryteriów wyższego rzędu (T4*)", "HigherCriterionReceptor",
                   "Otwarte gniazdo na surowsze kryteria z gwarancją LiveCore.",
                   "Weryfikuje, że każda nowa reguła wyższego rzędu zawęża zbiór działań dyskrecjonalnych, zachowując niepusty rdzeń żywotności oraz wymogi ustawowe P4.",
                   col_idx=1, category="Zadanie badawcze", modes=["HITL"],
                   carbon_rec={"action_verdict": "APPROVE_AS_IS", "target_project": "laboratorium", "target_level": 9,
                               "rationale_short": "Zgodne z twierdzeniem T4* (LiveCore).", "confidence": 0.99, "rule_anchor": "HigherCriterionOpennessAxiom",
                               "ontological_check": {"aligned_p8_p7_p6": True, "scale_verified": "P9->P6", "figure_id": "T4*", "safety_gate_note": "Nieblokujący rdzeń LiveCore potwierdzony."}}),
        # P8
        _make_item("node_p8_axiom_root", "ARCH", 8, "solaris", "Korzeń Spójności Aksjomatycznej (P8)", "AxiomRoot",
                   "Jeden punkt odniesienia spójności formalnej całego układu.",
                   "Wymusza wnioskowanie od celu docelowego do doboru narzędzi oraz pełną zgodność formalną w solwerach Z3 i cvc5 (SMT-LIB v2.6).",
                   col_idx=0),
        _make_item("task_p8_mutation_audit", "TASK", 8, "laboratorium", "Test mutacyjny aksjomatów SMT-LIB v2.6", "FormalConsistencyVerifier",
                   "Automatyczne wykrywanie martwych aksjomatów w CI.",
                   "Każdy aksjomat systemowy jest usuwany i negowany; 100% mutantów musi zmienić co najmniej jeden werdykt solwera.",
                   col_idx=1, category="Weryfikacja formalna", modes=["BG", "HITL"]),
        # P7
        _make_item("node_p7_normative_canon", "ARCH", 7, "solaris", "Zamknięty Kanon Etyczny i Deontyczny (P7)", "NormativeEthicsCanon",
                   "Zakaz wnioskowania norm z wag statystycznych modelu.",
                   "W modelu Kripkego KD zakazy wiążą automaty bezwzględnie, a rozbieżność ludzka podlega rozliczalnemu wpisowi w dzienniku zdarzeń.",
                   col_idx=0),
        _make_item("node_p7_private_memo", "TASK", 7, "owner_private", "SYNTHETIC-NDA-01 · Notatka zastrzeżona P7", "RestrictedSovereignAxiom",
                   "Syntetyczny rekord kanarkowy — wycinany w trybie Spotkanie.",
                   "Sztuczny znacznik testowy: SYNTHETIC-NDA-01, adres RFC 5737 198.51.100.77, host canary-vault.example.invalid. Musi zostać fizycznie usunięty przez serwer.",
                   col_idx=3, visibility_zone="FULL_ONLY", rbac_min_tier=4, nda_restricted=True, role="Strefa prywatna (Kanarek)"),
        # P6
        _make_item("node_p6_domain_graph", "ARCH", 6, "solaris", "Zweryfikowany Graf Domenowy Helios (P6)", "VerifiedDomainGraph",
                   "Centralna pamięć relacyjna oddzielona od środowiska walidacyjnego.",
                   "Przechowuje wyłącznie reguły i obiekty po dwuosobowym zatwierdzeniu (autor != zatwierdzający, Proposition T3).",
                   col_idx=0),
        _make_item("task_p6_helios_schema", "TASK", 6, "helios_commons", "Ontologia parametrów metrologicznych Helios", "DomainFactNode",
                   "Standaryzacja jednostek i niepewności pomiaru w konsorcjum.",
                   "Fikcyjny przypadek referencyjny konsorcjum Helios Materials & Metrology Consortium łączący laboratoria optyczne i termiczne bez ujawniania surowych próbek.",
                   col_idx=2, role="Konsorcjum Helios", category="Ontologia dziedzinowa"),
        # P5
        _make_item("node_p5_commons", "ARCH", 5, "helios_commons", "Federacja Dóbr Wspólnych (P5)", "FederatedCommons",
                   "Policentryczna wymiana zanonimizowanych wzorców pomiarowych.",
                   "Każdy węzeł zachowuje pełną własność danych źródłowych, współdzieląc wyłącznie zweryfikowane schematy i wyniki negatywne.",
                   col_idx=2),
        _make_item("task_p5_a2a_contract", "TASK", 5, "laboratorium", "Kontrakt A2A i raportowanie rozdzielone (S8)", "A2AProtocolSpec",
                   "Rozdział statusu repozytorium od statusu oceny zgłoszenia.",
                   "Automat potwierdza integralność plików bazowych repozytorium i oznacza każde nowe zgłoszenie jako oczekujące na ocenę człowieka.",
                   col_idx=1, category="Protokół A2A"),
        # P4
        _make_item("node_p4_eidas_floor", "ARCH", 4, "solaris", "Podłoga Ustawowa i Kryptografia eIDAS (P4)", "LawAndCryptography",
                   "QES (osoba fizyczna), QSeal (osoba prawna) i QTimestamp.",
                   "Bezwzględnie wiążące normy ustawowe P4 nie mogą zostać przebite przez żadną prywatną umowę P2 ani tymczasowe kryterium kalibracyjne.",
                   col_idx=0),
        _make_item("task_p4_redaction_gate", "TASK", 4, "laboratorium", "Bramka redakcji serwerowej (Zero Leaks)", "MeetingRedactionGuard",
                   "Fizyczne odcinanie strefy prywatnej po stronie HTTP.",
                   "Gwarantuje nagłówek Cache-Control: no-store oraz wtórny skan odpowiedzi JSON/SVG listą wzorców syntetycznych i zewnętrznych.",
                   col_idx=1, category="Bezpieczeństwo",
                   carbon_rec={"action_verdict": "APPROVE_AS_IS", "target_project": "laboratorium", "target_level": 4,
                               "rationale_short": "Potwierdzone testami L1 i G2.", "confidence": 0.98, "rule_anchor": "MeetingRedactionGuard",
                               "ontological_check": {"aligned_p8_p7_p6": True, "scale_verified": "P4", "figure_id": "T2", "safety_gate_note": "Zero wycieków w trybie Spotkanie."}}),
        _make_item("task_p4_private_vault", "TASK", 4, "owner_private", "ENKLAWA-SYNTETYCZNA-TAJNA · Host 198.51.100.42", "AirGappedConfidentialVault",
                   "Sztuczny rekord testowy weryfikujący filtr IP RFC 5737.",
                   "Fikcyjny zapis testowy zawierający wyłącznie dane dokumentacyjne: 198.51.100.42, SYNTHETIC-NDA-02, canary-vault.example.invalid.",
                   col_idx=3, visibility_zone="FULL_ONLY", rbac_min_tier=4, nda_restricted=True, role="Strefa prywatna (Kanarek)"),
        # P3
        _make_item("node_p3_staging_pipeline", "ARCH", 3, "laboratorium", "Potok Walidacyjny G0–G5 (P3)", "AppProductionPipelineGate",
                   "Automatyczny odbiór architektury, bezpieczeństwa i UI.",
                   "Wszystkie testy L1+L2+L3 pracują wyłącznie w środowisku walidacyjnym na efemerycznej kopii aplikacji w regionie europe-west4.",
                   col_idx=1),
        _make_item("task_p3_zero_pii_cli", "TASK", 3, "laboratorium", "Skaner Zero-PII v1.2.1 (K1/K2 + zewnętrzna sól)", "ZeroPiiExternalizedGate",
                   "Brak zahardkodowanej soli i skrótów w repozytorium publicznym.",
                   "Normalizuje ucieczki wyrażeń regularnych, rozbija podkreślniki oraz wykrywa kwoty, stawki i numery identyfikacyjne poza białą listą.",
                   col_idx=1, category="Higiena kodu"),
        _make_item("task_p3_private_calibration", "TASK", 3, "owner_private", "SYNTHETIC-NDA-03 · Parametry kalibracji (198.51.100.91)", "RestrictedCalibrationNode",
                   "Sztuczny rekord testowy kalibracji zastrzeżonej.",
                   "Wyłącznie dane syntetyczne RFC 5737 (198.51.100.91) przeznaczone do weryfikacji automatycznej redakcji API i SVG.",
                   col_idx=3, visibility_zone="FULL_ONLY", rbac_min_tier=4, nda_restricted=True, role="Strefa prywatna (Kanarek)"),
        # P2
        _make_item("node_p2_helios_workflow", "ARCH", 2, "helios_commons", "Obieg Certyfikacji Próbek Helios (P2)", "OrganizationProcess",
                   "Ścieżka od pomiaru surowego do zatwierdzonego świadectwa.",
                   "Modelowy proces konsorcjum badawczego: rejestracja serii, kontrola niepewności, dwuosobowy przegląd i podpis QES uprawnionego kierownika.",
                   col_idx=2),
        _make_item("task_p2_drawio_export", "TASK", 2, "helios_commons", "Dwukierunkowy eksport mapy A0 do Draw.io", "DiagramExportBridge",
                   "Zgodność wektorowa SVG i XML między widokiem A0 a drukiem.",
                   "Pozwala zespołom badawczym przeglądać topologię zależności offline bez zewnętrznych usług chmurowych.",
                   col_idx=2, category="Narzędzie operacyjne"),
        _make_item("task_p2_private_contract", "TASK", 2, "owner_private", "SYNTHETIC-NDA-04 · Szkic umowy testowej", "RestrictedContractNode",
                   "Fikcyjna umowa kanarkowa (musi zniknąć w trybie Spotkanie).",
                   "Dane testowe: canary-vault.example.invalid, ENKLAWA-SYNTETYCZNA-TAJNA, 198.51.100.12.",
                   col_idx=3, visibility_zone="FULL_ONLY", rbac_min_tier=4, nda_restricted=True, role="Strefa prywatna (Kanarek)"),
        # P1
        _make_item("node_p1_local_audit", "ARCH", 1, "helios_commons", "Lokalny Odczyt Zero-View (P1)", "IndividualExecution",
                   "Skan wyłącznie w katalogu --scan-dir bez wyjścia w sieć.",
                   "Analizuje konfiguracje, pliki tekstowe oraz dokumenty biurowe bez odczytu zasobów spoza wskazanego katalogu roboczego.",
                   col_idx=2),
        _make_item("task_p1_isolated_fork", "TASK", 1, "laboratorium", "Generator czystej izolowanej instancji", "SterileInstanceProvisioner",
                   "Jedno polecenie tworzy kopię planszy dla nowego zespołu.",
                   "Usuwa wszystkie prywatne konfiguracje i weryfikuje brak naruszeń wzorców kanarkowych w wygenerowanym pakiecie wyjściowym.",
                   col_idx=1, category="Wdrażanie lokalne"),
        _make_item("task_p1_operator_receipt", "TASK", 1, "solaris", "Zapis potwierdzenia decyzji (SHA-256)", "DecisionReceiptWriter",
                   "Atomowy zapis decyzji operatora z kontrolą rewizji.",
                   "Weryfikuje zgodność base_revision (409 przy konflikcie) i zwraca sumę SHA-256 pliku potwierdzenia.",
                   col_idx=0, category="Audyt operacyjny"),
    ]

    edges = [
        {"id": "e1", "source": "node_p9_hitl_gate", "target": "node_p8_axiom_root", "label_pl": "Wyznacza kierunek", "flow_type": "governance", "visibility_zone": "MEETING_SAFE"},
        {"id": "e2", "source": "node_p8_axiom_root", "target": "node_p7_normative_canon", "label_pl": "Spójność normatywna", "flow_type": "governance", "visibility_zone": "MEETING_SAFE"},
        {"id": "e3", "source": "node_p7_normative_canon", "target": "node_p6_domain_graph", "label_pl": "Filtr deontyczny", "flow_type": "governance", "visibility_zone": "MEETING_SAFE"},
        {"id": "e4", "source": "node_p6_domain_graph", "target": "node_p4_eidas_floor", "label_pl": "Granica ustawowa P4", "flow_type": "constraint", "visibility_zone": "MEETING_SAFE"},
        {"id": "e5", "source": "node_p6_domain_graph", "target": "node_p5_commons", "label_pl": "Udostępnia schemat", "flow_type": "commons", "visibility_zone": "MEETING_SAFE"},
        {"id": "e6", "source": "node_p5_commons", "target": "node_p2_helios_workflow", "label_pl": "Wspólny standard", "flow_type": "commons", "visibility_zone": "MEETING_SAFE"},
        {"id": "e7", "source": "node_p4_eidas_floor", "target": "task_p4_redaction_gate", "label_pl": "Wymusza redakcję", "flow_type": "security", "visibility_zone": "MEETING_SAFE"},
        {"id": "e8", "source": "node_p3_staging_pipeline", "target": "task_p3_zero_pii_cli", "label_pl": "Bramka higieny", "flow_type": "verification", "visibility_zone": "MEETING_SAFE"},
        {"id": "e9", "source": "task_p9_logician_socket", "target": "task_p8_mutation_audit", "label_pl": "Weryfikuje T4*", "flow_type": "verification", "visibility_zone": "MEETING_SAFE"},
        {"id": "e10", "source": "node_p2_helios_workflow", "target": "node_p1_local_audit", "label_pl": "Odczyt lokalny", "flow_type": "execution", "visibility_zone": "MEETING_SAFE"},
        {"id": "e11", "source": "node_p4_eidas_floor", "target": "task_p4_private_vault", "label_pl": "Izoluje kanarka", "flow_type": "private", "visibility_zone": "FULL_ONLY"},
        {"id": "e12", "source": "node_p7_normative_canon", "target": "node_p7_private_memo", "label_pl": "Zapis prywatny", "flow_type": "private", "visibility_zone": "FULL_ONLY"},
    ]

    traces = [
        {
            "id": "trace_p9_to_p1",
            "name_pl": "Ścieżka Konstytucyjna P9 → P1",
            "description_pl": "Od bramki decyzyjnej człowieka przez kanon etyczny i podłogę P4 do wykonania lokalnego.",
            "node_ids": ["node_p9_hitl_gate", "node_p8_axiom_root", "node_p7_normative_canon", "node_p6_domain_graph", "node_p4_eidas_floor", "node_p1_local_audit"],
            "visibility_zone": "MEETING_SAFE",
        },
        {
            "id": "trace_helios_commons",
            "name_pl": "Federacja Metrologiczna Helios",
            "description_pl": "Wspólne schematy pomiarowe bez ujawniania danych źródłowych.",
            "node_ids": ["node_p6_domain_graph", "task_p6_helios_schema", "node_p5_commons", "node_p2_helios_workflow", "task_p2_drawio_export"],
            "visibility_zone": "MEETING_SAFE",
        },
    ]

    contradictions = [
        {
            "id": "contra_p4_vs_cplus",
            "sev": "HIGH",
            "title": "Kolizja kryterium C+ z ustawowym obowiązkiem P4",
            "desc": "Formalizowane w twierdzeniu T6: cofnięcie epoki kalibracyjnej chroni ustawowy nakaz P4 bez znoszenia rejestru audytu.",
            "fix": "Wymuś jawny test zgodności C+ z MandatoryStatute_P4 przed aktywacją epoki.",
            "visibility_zone": "MEETING_SAFE",
        },
        {
            "id": "contra_truncation_blindspot",
            "sev": "HIGH",
            "title": "Ślepa plamka ucinania plików w płytkich audytach",
            "desc": "Odczyt wyłącznie pierwszych 4000 znaków pomija dane ukryte głęboko w dużych plikach JSON i HTML.",
            "fix": "Stosuj pełnobajtowy skan 100% każdego pliku (ZeroTruncationFullByteAuditRule).",
            "visibility_zone": "MEETING_SAFE",
        },
        {
            "id": "contra_private_canary",
            "sev": "MEDIUM",
            "title": "SYNTHETIC-NDA-01 konflikt testowy (198.51.100.77)",
            "desc": "Wpis wyłącznie dla trybu Pełnego — weryfikuje wycinanie sprzeczności prywatnych.",
            "fix": "Wycięcie po stronie serwera w mode=meeting.",
            "visibility_zone": "FULL_ONLY",
        },
    ]

    waves = [
        {
            "id": "wave_formal",
            "title": "Tor A · Weryfikacja formalna (Z3 + cvc5)",
            "goal": "Zgodność SMT-LIB v2.6 i 100% test mutacyjny T1–T6.",
            "agent_model": "FormalVerifier",
            "task_ids": ["task_p9_logician_socket", "task_p8_mutation_audit"],
            "selected": True,
            "visibility_zone": "MEETING_SAFE",
        },
        {
            "id": "wave_security",
            "title": "Tor B · Bezpieczeństwo i redakcja",
            "goal": "Brak wycieków w trybie Spotkanie oraz zewnętrzna lista wzorców Zero-PII.",
            "agent_model": "SecurityGate",
            "task_ids": ["task_p4_redaction_gate", "task_p3_zero_pii_cli", "task_p1_isolated_fork"],
            "selected": True,
            "visibility_zone": "MEETING_SAFE",
        },
    ]

    return {
        "schema": "SolarisBoardState/2.0",
        "revision": 1,
        "updated_at": generated_at,
        "mode": "full",
        "profile_id": profile["profile_id"],
        "profile": profile,
        "metadata": {
            "title": profile["board_title"],
            "subtitle": profile["board_subtitle"],
            "generated_at": generated_at,
            "provisioned_from": "helios_synthetic_generator_v1_2_1",
            "standard": "Solaris Architecture Standard v1.2.1 (P9->P1)",
        },
        "scale_levels": scale_levels,
        "items": items,
        "edges": edges,
        "traces": traces,
        "annotations": [],
        "contradictions": contradictions,
        "waves": waves,
    }


def main() -> int:
    state = build_initial_state(DEFAULT_PROFILE_PATH)
    sha = atomic_write_json(DEFAULT_STATE_PATH, state)
    boot_ok = inject_offline_bootstrap(DEFAULT_INDEX_PATH, state)
    print(json.dumps({
        "status": "OK",
        "state_path": str(DEFAULT_STATE_PATH),
        "state_sha256": sha,
        "items_count": len(state["items"]),
        "meeting_safe_items": sum(1 for x in state["items"] if x["visibility_zone"] == "MEETING_SAFE"),
        "full_only_canaries": sum(1 for x in state["items"] if x["visibility_zone"] == "FULL_ONLY"),
        "offline_bootstrap_injected": boot_ok,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
