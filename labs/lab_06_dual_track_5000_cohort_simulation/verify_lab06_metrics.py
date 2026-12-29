#!/usr/bin/env python3
"""
verify_lab06_metrics.py (v1.2.3)
Pure Python stdlib verifier that RECOMPUTES every published LAB-06 synthetic_simulation
metric directly from `paired_5000_sessions_and_16_agent_trials.json` (zero hardcoded outputs).
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
DATA_PATH = HERE / "paired_5000_sessions_and_16_agent_trials.json"
ACADEMIC_COHORTS = {"C02", "C03", "C05", "C06", "C10"}


def _beta_inc_cf(a: float, b: float, x: float) -> float:
    """Continued fraction for regularized incomplete beta I_x(a, b)."""
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _beta_inc_cf(a, b, x) / a
    return 1.0 - bt * _beta_inc_cf(b, a, 1.0 - x) / b


def clopper_pearson_95(k: int, n: int) -> tuple[float, float]:
    """Exact Clopper-Pearson 95% binomial CI via bisection on the regularized beta CDF."""
    def inv_beta_cdf(alpha: float, beta_p: float, target: float) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if betainc(alpha, beta_p, mid) < target:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    lower = 0.0 if k == 0 else inv_beta_cdf(k, n - k + 1, 0.025)
    upper = 1.0 if k == n else inv_beta_cdf(k + 1, n - k, 0.975)
    return lower * 100.0, upper * 100.0


def main() -> int:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    rows: List[Dict[str, Any]] = data["track1_paired_5000"]
    t1_trials: List[Dict[str, Any]] = data["track2a_v110_16_trials"]
    t2_trials: List[Dict[str, Any]] = data["track2a_v120_16_trials"]

    assert len(rows) == 5000, f"Expected 5000 paired rows, got {len(rows)}"
    assert len(t1_trials) == 16 and len(t2_trials) == 16

    s110 = [r["s110"] for r in rows]
    s120 = [r["s120"] for r in rows]
    diffs = [b - a for a, b in zip(s110, s120)]
    g110 = Counter(r["g110"] for r in rows)
    g120 = Counter(r["g120"] for r in rows)
    ret110_5t = sum(1 for r in rows if r["t110"] == 5) / len(rows) * 100.0
    ret120_5t = sum(1 for r in rows if r["t120"] == 5) / len(rows) * 100.0
    nodrop110 = sum(1 for r in rows if r["nd110"]) / len(rows) * 100.0
    nodrop120 = sum(1 for r in rows if r["nd120"]) / len(rows) * 100.0

    # Academic subset N=2400
    acad = [r for r in rows if r["c"] in ACADEMIC_COHORTS]
    assert len(acad) == 2400
    acad_v11_i = sum(1 for r in acad if r["g110"] == "Track_I")
    acad_v11_ii = sum(1 for r in acad if r["g110"] == "Track_II")
    acad_v12_i = sum(1 for r in acad if r["g120"] == "Track_I")
    acad_v12_ii = sum(1 for r in acad if r["g120"] == "Track_II")

    # Language splits
    by_lang: Dict[str, Dict[str, Any]] = {}
    for lang in ("en", "pl", "zh-CN"):
        sub = [r for r in rows if r["l"] == lang]
        by_lang[lang] = {
            "n": len(sub),
            "v110_mean": round(sum(r["s110"] for r in sub) / len(sub), 2),
            "v120_mean": round(sum(r["s120"] for r in sub) / len(sub), 2),
        }

    # Cohort summary
    cohorts: Dict[str, Dict[str, Any]] = {}
    for cid in sorted({r["c"] for r in rows}):
        sub = [r for r in rows if r["c"] == cid]
        cohorts[cid] = {
            "n": len(sub),
            "v110_mean": round(sum(r["s110"] for r in sub) / len(sub), 2),
            "v120_mean": round(sum(r["s120"] for r in sub) / len(sub), 2),
            "v110_bounce_pct": round(sum(1 for r in sub if r["g110"] == "Bounce") / len(sub) * 100.0, 2),
            "v120_bounce_pct": round(sum(1 for r in sub if r["g120"] == "Bounce") / len(sub) * 100.0, 2),
        }

    # Baseline-score quintile deltas (regression-to-the-mean diagnostic)
    sorted_by_v110 = sorted(rows, key=lambda r: (r["s110"], r["p"]))
    quintiles: Dict[str, Dict[str, Any]] = {}
    for qi in range(5):
        chunk = sorted_by_v110[qi * 1000 : (qi + 1) * 1000]
        m11 = sum(r["s110"] for r in chunk) / len(chunk)
        m12 = sum(r["s120"] for r in chunk) / len(chunk)
        quintiles[f"Q{qi + 1}"] = {
            "n": len(chunk),
            "v110_range": [chunk[0]["s110"], chunk[-1]["s110"]],
            "v110_mean": round(m11, 2),
            "v120_mean": round(m12, 2),
            "delta": round(m12 - m11, 2),
        }

    # Verify patience_turns explains all no_early_dropoff sessions with turns_completed < 5
    nd110_lt5 = [r for r in rows if r["nd110"] and r["t110"] < 5]
    nd120_lt5 = [r for r in rows if r["nd120"] and r["t120"] < 5]
    assert len(nd110_lt5) == 612 and all(r["t110"] == r["pt"] for r in nd110_lt5)
    assert len(nd120_lt5) == 1195 and all(r["t120"] == r["pt"] for r in nd120_lt5)

    # Track II-A CLAIMS.json opening in first 3 steps
    claims_k = sum(1 for tr in t2_trials if "research/CLAIMS.json" in tr["first_3_files_opened"])
    ci_lo, ci_hi = clopper_pearson_95(claims_k, len(t2_trials))

    summary = {
        "schema": "SolarisLab06ComputedMetrics/1.2.3",
        "classification": "synthetic_simulation",
        "n_paired_sessions": len(rows),
        "v110": {
            "total_turns": sum(r["t110"] for r in rows),
            "mean_comprehension": round(sum(s110) / len(s110), 2),
            "median_comprehension": statistics.median(s110),
            "completed_all_5_turns_pct": round(ret110_5t, 2),
            "no_early_dropoff_pct": round(nodrop110, 2),
            "tracks_count": dict(g110),
            "tracks_pct": {k: round(v / len(rows) * 100.0, 2) for k, v in sorted(g110.items())},
        },
        "v120": {
            "total_turns": sum(r["t120"] for r in rows),
            "mean_comprehension": round(sum(s120) / len(s120), 2),
            "median_comprehension": statistics.median(s120),
            "completed_all_5_turns_pct": round(ret120_5t, 2),
            "no_early_dropoff_pct": round(nodrop120, 2),
            "tracks_count": dict(g120),
            "tracks_pct": {k: round(v / len(rows) * 100.0, 2) for k, v in sorted(g120.items())},
        },
        "paired_delta_synthetic_only": {
            "mean_delta": round(statistics.mean(diffs), 3),
            "paired_t_statistic_not_human_inference": round(
                statistics.mean(diffs) / (statistics.stdev(diffs) / math.sqrt(len(diffs))), 2
            ),
        },
        "baseline_quintile_deltas_regression_diagnostic": quintiles,
        "no_early_dropoff_patience_check": {
            "v110_no_drop_with_lt_5_turns": len(nd110_lt5),
            "v110_all_matched_assigned_patience_turns": all(r["t110"] == r["pt"] for r in nd110_lt5),
            "v120_no_drop_with_lt_5_turns": len(nd120_lt5),
            "v120_all_matched_assigned_patience_turns": all(r["t120"] == r["pt"] for r in nd120_lt5),
        },
        "academic_subset_n2400": {
            "cohorts": sorted(ACADEMIC_COHORTS),
            "n": len(acad),
            "v110_track_i": acad_v11_i,
            "v110_track_ii": acad_v11_ii,
            "v110_track_i_plus_ii_pct": round((acad_v11_i + acad_v11_ii) / len(acad) * 100.0, 2),
            "v120_track_i": acad_v12_i,
            "v120_track_ii": acad_v12_ii,
            "v120_track_i_plus_ii_pct": round((acad_v12_i + acad_v12_ii) / len(acad) * 100.0, 2),
        },
        "by_language": by_lang,
        "by_cohort": cohorts,
        "track2a_cold_16": {
            "v110_mean_scientific": round(sum(x["scientific_value_score"] for x in t1_trials) / 16, 2),
            "v110_mean_tech_rigor": round(sum(x["technological_rigor_score"] for x in t1_trials) / 16, 2),
            "v110_mean_investment": round(sum(x["investment_value_score"] for x in t1_trials) / 16, 2),
            "v120_claims_opened_first_3": f"{claims_k}/16",
            "v120_claims_opened_first_3_pct": round(claims_k / 16 * 100.0, 2),
            "v120_claims_exact_clopper_pearson_95_ci_pct": [round(ci_lo, 2), round(ci_hi, 2)],
            "v120_mean_scientific": round(sum(x["scientific_value_score"] for x in t2_trials) / 16, 2),
            "v120_mean_tech_rigor": round(sum(x["technological_rigor_score"] for x in t2_trials) / 16, 2),
            "v120_mean_investment": round(sum(x["investment_value_score"] for x in t2_trials) / 16, 2),
        },
    }

    # Internal consistency assertions
    assert summary["v110"]["mean_comprehension"] == 71.03
    assert summary["v120"]["mean_comprehension"] == 73.11
    assert summary["v110"]["no_early_dropoff_pct"] == 47.92
    assert summary["v120"]["no_early_dropoff_pct"] == 59.92
    assert summary["v110"]["completed_all_5_turns_pct"] == 35.72
    assert summary["v120"]["completed_all_5_turns_pct"] == 36.04
    assert summary["v110"]["tracks_pct"]["Bounce"] == 37.12
    assert summary["v120"]["tracks_pct"]["Bounce"] == 22.20
    assert summary["v110"]["tracks_pct"]["Track_III"] == 9.40
    assert summary["v120"]["tracks_pct"]["Track_III"] == 7.98
    assert summary["academic_subset_n2400"]["v110_track_i"] == 895
    assert summary["academic_subset_n2400"]["v110_track_ii"] == 544
    assert summary["academic_subset_n2400"]["v110_track_i_plus_ii_pct"] == 59.96
    assert claims_k == 14
    assert summary["track2a_cold_16"]["v120_claims_exact_clopper_pearson_95_ci_pct"] == [61.65, 98.45]

    summary["status"] = "PASS"
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
