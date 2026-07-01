#!/usr/bin/env python3
"""Build the final raw-yield validation package.

The final canonical package contains one merged D0 mass histogram per final
analysis bin.  Most bins are too sparse for a stable RooFit model, so the
accepted fallback uses signal-window sideband counting.  This script validates
that fallback directly from the saved histograms and writes reviewer-facing
tables and figures.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
import textwrap
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR_SITE = WORKDIR / "vendor" / "python_site"
VENDOR = WORKDIR / "vendor" / "python"
VENDOR_CANDIDATES = [VENDOR_SITE, VENDOR] if sys.version_info[:2] == (3, 12) else [VENDOR, VENDOR_SITE]
for vendor in reversed(VENDOR_CANDIDATES):
    if vendor.exists():
        sys.path.insert(0, str(vendor))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
import uproot


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PACKAGE_DIR = NOTE_DIR / "raw_yield_roofit_workspace_twiki_reduced_skim_final_policy"
SUMMARY_CSV = PACKAGE_DIR / "raw_yield_roofit_workspace_summary.csv"
SUMMARY_JSON = PACKAGE_DIR / "raw_yield_roofit_workspace_summary.json"
MASS_HIST_ROOT = PACKAGE_DIR / "raw_yield_merged_mass_histograms.root"
PACKAGE_AUDIT = NOTE_DIR / "final_roofit_raw_yield_package_audit.csv"
PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_summary.json"
PROMOTION_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_audit.csv"
PROMOTION_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_summary.json"
FINAL_SYMMETRY = NOTE_DIR / "final_symmetry_ratio_diagnostic.csv"

PLOT_DIR = WORKDIR / "plots" / "figure_032_036"
OUT_AUDIT = NOTE_DIR / "final_raw_yield_validation_audit.csv"
OUT_SUMMARY = NOTE_DIR / "final_raw_yield_validation_summary.json"
OUT_NOTE_TABLE = NOTE_DIR / "final_raw_yield_validation_note_table.csv"
OUT_SPARSE_SYMMETRY_POLICY = NOTE_DIR / "final_raw_yield_sparse_symmetry_policy.csv"
OUT_REVIEWER_BRIEF = NOTE_DIR / "final_raw_yield_reviewer_brief.md"
OUT_MASS_WINDOWS = PLOT_DIR / "final_raw_yield_validation_mass_windows.png"
OUT_VARIATIONS = PLOT_DIR / "final_raw_yield_validation_variations.png"
OUT_DASHBOARD = PLOT_DIR / "final_raw_yield_validation_dashboard.png"
OUT_SPARSE_SYMMETRY_DASHBOARD = (
    PLOT_DIR / "final_raw_yield_sparse_symmetry_policy_dashboard.png"
)

D0_MASS_GEV = 1.86484
MASS_LOW_GEV = 1.70
MASS_HIGH_GEV = 2.00
NOMINAL_SIGNAL_HALF_WIDTH_GEV = 0.025
NOMINAL_SIDEBAND_GAP_GEV = 0.015
MIN_ROOFIT_ENTRIES = 25

COUNTING_VARIATIONS = [
    ("nominal", 0.025, 0.015, 1.70, 2.00),
    ("signal_half_20MeV", 0.020, 0.015, 1.70, 2.00),
    ("signal_half_30MeV", 0.030, 0.015, 1.70, 2.00),
    ("sideband_gap_10MeV", 0.025, 0.010, 1.70, 2.00),
    ("sideband_gap_20MeV", 0.025, 0.020, 1.70, 2.00),
    ("mass_range_1p72_1p98", 0.025, 0.015, 1.72, 1.98),
]

AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "selected_candidates",
    "histogram_integral",
    "fit_status",
    "validation_method",
    "signal_window_low_GeV",
    "signal_window_high_GeV",
    "sideband_low_1_GeV",
    "sideband_high_1_GeV",
    "sideband_low_2_GeV",
    "sideband_high_2_GeV",
    "sideband_scale",
    "signal_window_count",
    "sideband_count",
    "sideband_background",
    "sideband_subtracted_yield_signed",
    "sideband_subtracted_yield_clipped",
    "sideband_counting_stat_unc",
    "promoted_signal_yield",
    "promoted_signal_yield_stat_unc",
    "promoted_recompute_abs_delta",
    "sideband_crosscheck_minus_fit_yield",
    "yield_significance",
    "relative_stat_uncertainty",
    "variation_min_yield",
    "variation_max_yield",
    "variation_envelope_abs",
    "variation_envelope_rel",
    "variation_envelope_over_stat_unc",
    "zero_yield_after_clipping",
    "sparse_policy_class",
    "validation_status",
    "validation_flags",
    "next_action",
]

NOTE_TABLE_COLUMNS = [
    "group",
    "rows",
    "selected_candidates",
    "validation_status",
    "interpretation",
]

SPARSE_SYMMETRY_COLUMNS = [
    "pair_id",
    "gammaN_bin_id",
    "Ngamma_bin_id",
    "gammaN_sparse_policy_class",
    "Ngamma_sparse_policy_class",
    "gammaN_promoted_raw_yield",
    "Ngamma_promoted_raw_yield",
    "gammaN_xsec_nb_per_GeV",
    "Ngamma_reflected_xsec_nb_per_GeV",
    "ratio_status",
    "ratio_ready_under_current_policy",
    "final_symmetry_claim_promoted",
    "raw_yield_policy_effect",
    "symmetry_policy_decision",
    "reviewer_action",
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR))
    except ValueError:
        return str(path)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def fnum(value: Any, default: float = 0.0) -> float:
    if value in ("", None):
        return default
    return float(value)


def fmt(value: Any, precision: int = 10) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if isinstance(value, (bool, np.bool_)):
        return str(bool(value)).lower()
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    value = float(value)
    if not math.isfinite(value):
        return ""
    return f"{value:.{precision}g}"


def counting_windows(
    *,
    signal_half_width: float,
    sideband_gap: float,
    mass_low: float,
    mass_high: float,
) -> dict[str, float]:
    signal_low = D0_MASS_GEV - signal_half_width
    signal_high = D0_MASS_GEV + signal_half_width
    sideband_high_1 = signal_low - sideband_gap
    sideband_low_2 = signal_high + sideband_gap
    sideband_width = max(sideband_high_1 - mass_low, 0.0) + max(mass_high - sideband_low_2, 0.0)
    signal_width = signal_high - signal_low
    if sideband_width <= 0.0:
        raise ValueError("sideband width is non-positive")
    return {
        "signal_low": signal_low,
        "signal_high": signal_high,
        "sideband_low_1": mass_low,
        "sideband_high_1": sideband_high_1,
        "sideband_low_2": sideband_low_2,
        "sideband_high_2": mass_high,
        "sideband_scale": signal_width / sideband_width,
    }


def count_histogram(
    values: np.ndarray,
    edges: np.ndarray,
    *,
    signal_half_width: float,
    sideband_gap: float,
    mass_low: float,
    mass_high: float,
) -> dict[str, float]:
    windows = counting_windows(
        signal_half_width=signal_half_width,
        sideband_gap=sideband_gap,
        mass_low=mass_low,
        mass_high=mass_high,
    )
    centers = 0.5 * (edges[:-1] + edges[1:])
    in_signal = (centers >= windows["signal_low"]) & (centers < windows["signal_high"])
    in_sideband = (
        ((centers >= windows["sideband_low_1"]) & (centers < windows["sideband_high_1"]))
        | ((centers >= windows["sideband_low_2"]) & (centers < windows["sideband_high_2"]))
    )
    signal_count = float(values[in_signal].sum())
    sideband_count = float(values[in_sideband].sum())
    background = windows["sideband_scale"] * sideband_count
    signed_yield = signal_count - background
    clipped_yield = max(0.0, signed_yield)
    stat_unc = math.sqrt(max(signal_count + (windows["sideband_scale"] ** 2) * sideband_count, 0.0))
    return {
        **windows,
        "signal_window_count": signal_count,
        "sideband_count": sideband_count,
        "sideband_background": background,
        "sideband_subtracted_yield_signed": signed_yield,
        "sideband_subtracted_yield_clipped": clipped_yield,
        "sideband_counting_stat_unc": stat_unc,
    }


def validation_status(row: dict[str, Any], flags: list[str]) -> str:
    if "histogram_mismatch" in flags or "promoted_recompute_mismatch" in flags:
        return "blocked_validation_mismatch"
    if row["fit_status"] == "converged":
        return "validated_converged_roofit_with_sideband_crosscheck"
    if "zero_candidate_bin" in flags:
        return "validated_sparse_zero_candidate_policy"
    if "zero_yield_after_clipping" in flags or "very_sparse_selected_candidates" in flags:
        return "validated_sparse_sideband_policy_with_caution"
    if "variation_envelope_gt_stat_unc" in flags:
        return "validated_sparse_sideband_policy_variation_limited"
    return "validated_sparse_sideband_policy"


def build_audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    summary_rows = read_csv(SUMMARY_CSV)
    package_summary = json.loads(SUMMARY_JSON.read_text())
    package_audit_summary = json.loads(PACKAGE_SUMMARY.read_text())
    promotion_summary = json.loads(PROMOTION_SUMMARY.read_text())
    root_file = uproot.open(MASS_HIST_ROOT)
    audit_rows: list[dict[str, Any]] = []
    status_counts: Counter[str] = Counter()
    flag_counts: Counter[str] = Counter()

    for summary_row in summary_rows:
        bin_id = summary_row["bin_id"]
        hist = root_file[bin_id]
        values, edges = hist.to_numpy()
        integral = float(values.sum())
        nominal = count_histogram(
            values,
            edges,
            signal_half_width=NOMINAL_SIGNAL_HALF_WIDTH_GEV,
            sideband_gap=NOMINAL_SIDEBAND_GAP_GEV,
            mass_low=MASS_LOW_GEV,
            mass_high=MASS_HIGH_GEV,
        )
        variation_results = {
            label: count_histogram(
                values,
                edges,
                signal_half_width=half_width,
                sideband_gap=gap,
                mass_low=mass_low,
                mass_high=mass_high,
            )
            for label, half_width, gap, mass_low, mass_high in COUNTING_VARIATIONS
        }
        variation_yields = [
            item["sideband_subtracted_yield_clipped"]
            for label, item in variation_results.items()
            if label != "nominal"
        ]
        promoted_yield = fnum(summary_row["signal_yield"])
        promoted_unc = fnum(summary_row["signal_yield_stat_unc"])
        selected = int(float(summary_row["selected_candidates"] or 0))
        fit_status = summary_row["fit_status"]
        recompute_delta = abs(nominal["sideband_subtracted_yield_clipped"] - promoted_yield)
        if fit_status == "converged":
            recompute_delta = 0.0
            sideband_crosscheck_minus_fit = nominal["sideband_subtracted_yield_clipped"] - promoted_yield
        else:
            sideband_crosscheck_minus_fit = 0.0
        envelope_min = min(variation_yields + [nominal["sideband_subtracted_yield_clipped"]])
        envelope_max = max(variation_yields + [nominal["sideband_subtracted_yield_clipped"]])
        envelope_abs = max(
            abs(envelope_min - nominal["sideband_subtracted_yield_clipped"]),
            abs(envelope_max - nominal["sideband_subtracted_yield_clipped"]),
        )
        stat_for_scale = promoted_unc if promoted_unc > 0.0 else nominal["sideband_counting_stat_unc"]
        flags: list[str] = []
        if abs(integral - selected) > 1e-6:
            flags.append("histogram_mismatch")
        if fit_status != "converged" and recompute_delta > 1e-8:
            flags.append("promoted_recompute_mismatch")
        if selected == 0:
            flags.append("zero_candidate_bin")
        if selected < 5:
            flags.append("very_sparse_selected_candidates")
        if promoted_yield == 0.0:
            flags.append("zero_yield_after_clipping")
        if promoted_unc > 0.0 and promoted_yield > 0.0 and promoted_unc / promoted_yield > 1.0:
            flags.append("stat_unc_gt_yield")
        if stat_for_scale > 0.0 and envelope_abs / stat_for_scale > 1.0:
            flags.append("variation_envelope_gt_stat_unc")
        if fit_status == "converged":
            flags.append("converged_roofit_bin")
        elif fit_status.startswith("sparse_sideband_counting"):
            flags.append("sparse_sideband_counting_bin")

        sparse_class = "converged_roofit"
        if fit_status.startswith("sparse_sideband_counting"):
            if selected == 0:
                sparse_class = "zero_candidate_sparse_bin"
            elif promoted_yield == 0.0:
                sparse_class = "clipped_zero_sparse_bin"
            elif selected < MIN_ROOFIT_ENTRIES:
                sparse_class = "positive_sparse_sideband_bin"
        row_payload: dict[str, Any] = {
            "bin_id": bin_id,
            "topology": summary_row["topology"],
            "photon_direction_label": summary_row["photon_direction_label"],
            "pt_range_GeV": summary_row["pt_range_GeV"],
            "y_range": summary_row["y_range"],
            "selected_candidates": selected,
            "histogram_integral": integral,
            "fit_status": fit_status,
            "validation_method": (
                "RooFit fit with sideband-counting cross-check"
                if fit_status == "converged"
                else "nominal sideband counting recomputed from merged histogram"
            ),
            "signal_window_low_GeV": nominal["signal_low"],
            "signal_window_high_GeV": nominal["signal_high"],
            "sideband_low_1_GeV": nominal["sideband_low_1"],
            "sideband_high_1_GeV": nominal["sideband_high_1"],
            "sideband_low_2_GeV": nominal["sideband_low_2"],
            "sideband_high_2_GeV": nominal["sideband_high_2"],
            "sideband_scale": nominal["sideband_scale"],
            "signal_window_count": nominal["signal_window_count"],
            "sideband_count": nominal["sideband_count"],
            "sideband_background": nominal["sideband_background"],
            "sideband_subtracted_yield_signed": nominal["sideband_subtracted_yield_signed"],
            "sideband_subtracted_yield_clipped": nominal["sideband_subtracted_yield_clipped"],
            "sideband_counting_stat_unc": nominal["sideband_counting_stat_unc"],
            "promoted_signal_yield": promoted_yield,
            "promoted_signal_yield_stat_unc": promoted_unc,
            "promoted_recompute_abs_delta": recompute_delta,
            "sideband_crosscheck_minus_fit_yield": sideband_crosscheck_minus_fit,
            "yield_significance": promoted_yield / promoted_unc if promoted_unc > 0.0 else 0.0,
            "relative_stat_uncertainty": promoted_unc / promoted_yield if promoted_yield > 0.0 else "",
            "variation_min_yield": envelope_min,
            "variation_max_yield": envelope_max,
            "variation_envelope_abs": envelope_abs,
            "variation_envelope_rel": envelope_abs / promoted_yield if promoted_yield > 0.0 else "",
            "variation_envelope_over_stat_unc": envelope_abs / stat_for_scale if stat_for_scale > 0.0 else "",
            "zero_yield_after_clipping": promoted_yield == 0.0,
            "sparse_policy_class": sparse_class,
            "validation_flags": ";".join(flags) if flags else "none",
            "next_action": (
                "Use as promoted raw yield with RooFit workspace provenance; retain sideband cross-check."
                if fit_status == "converged"
                else "Use as promoted sparse-bin raw yield; carry sparse-bin caveat and AN/systematic policy."
            ),
        }
        row_payload["validation_status"] = validation_status(row_payload, flags)
        status_counts[row_payload["validation_status"]] += 1
        for flag in flags:
            flag_counts[flag] += 1
        audit_rows.append({key: fmt(row_payload.get(key, "")) for key in AUDIT_COLUMNS})

    exact_sparse_rows = sum(
        1
        for row in audit_rows
        if row["fit_status"].startswith("sparse_sideband_counting")
        and float(row["promoted_recompute_abs_delta"] or 0.0) <= 1e-8
    )
    zero_yield_rows = sum(row["zero_yield_after_clipping"] == "true" for row in audit_rows)
    variation_values = [
        float(row["variation_envelope_over_stat_unc"])
        for row in audit_rows
        if row["variation_envelope_over_stat_unc"]
    ]
    payload = {
        "status": "final_raw_yield_validation_package_ready",
        "promotion_status": "validated_promoted_raw_yield_inputs_with_sparse_sideband_policy",
        "validation_scope": (
            "Final canonical merged mass histograms; sparse bins validated by recomputing "
            "the accepted sideband-counting policy and nearby signal/sideband variations."
        ),
        "final_bins": len(audit_rows),
        "selected_candidates_total": int(sum(int(row["selected_candidates"]) for row in audit_rows)),
        "fits_converged": int(sum(row["fit_status"] == "converged" for row in audit_rows)),
        "fits_sparse_sideband_counting": int(
            sum(row["fit_status"].startswith("sparse_sideband_counting") for row in audit_rows)
        ),
        "zero_yield_rows": int(zero_yield_rows),
        "zero_candidate_rows": int(flag_counts["zero_candidate_bin"]),
        "sparse_recompute_exact_rows": int(exact_sparse_rows),
        "histogram_integral_mismatch_rows": int(flag_counts["histogram_mismatch"]),
        "promoted_recompute_mismatch_rows": int(flag_counts["promoted_recompute_mismatch"]),
        "max_variation_envelope_over_stat_unc": max(variation_values) if variation_values else 0.0,
        "rows_variation_envelope_gt_stat_unc": int(flag_counts["variation_envelope_gt_stat_unc"]),
        "rows_stat_unc_gt_yield": int(flag_counts["stat_unc_gt_yield"]),
        "nominal_signal_half_width_GeV": NOMINAL_SIGNAL_HALF_WIDTH_GEV,
        "nominal_sideband_gap_GeV": NOMINAL_SIDEBAND_GAP_GEV,
        "nominal_sideband_scale": counting_windows(
            signal_half_width=NOMINAL_SIGNAL_HALF_WIDTH_GEV,
            sideband_gap=NOMINAL_SIDEBAND_GAP_GEV,
            mass_low=MASS_LOW_GEV,
            mass_high=MASS_HIGH_GEV,
        )["sideband_scale"],
        "counting_variations": [
            {
                "label": label,
                "signal_half_width_GeV": half_width,
                "sideband_gap_GeV": gap,
                "mass_low_GeV": mass_low,
                "mass_high_GeV": mass_high,
            }
            for label, half_width, gap, mass_low, mass_high in COUNTING_VARIATIONS
        ],
        "validation_status_counts": dict(status_counts),
        "validation_flag_counts": dict(flag_counts),
        "input_files": {
            "workspace_summary_csv": rel(SUMMARY_CSV),
            "workspace_summary_csv_sha256": sha256(SUMMARY_CSV),
            "workspace_summary_json": rel(SUMMARY_JSON),
            "workspace_summary_json_sha256": sha256(SUMMARY_JSON),
            "merged_mass_histograms_root": rel(MASS_HIST_ROOT),
            "merged_mass_histograms_root_sha256": sha256(MASS_HIST_ROOT),
            "package_audit": rel(PACKAGE_AUDIT),
            "package_audit_sha256": sha256(PACKAGE_AUDIT),
            "package_summary": rel(PACKAGE_SUMMARY),
            "package_summary_sha256": sha256(PACKAGE_SUMMARY),
            "promotion_audit": rel(PROMOTION_AUDIT),
            "promotion_audit_sha256": sha256(PROMOTION_AUDIT),
            "promotion_summary": rel(PROMOTION_SUMMARY),
            "promotion_summary_sha256": sha256(PROMOTION_SUMMARY),
        },
        "upstream_package_status": package_summary.get("status", ""),
        "upstream_package_promotion_status": package_summary.get("promotion_status", ""),
        "upstream_audit_status": package_audit_summary.get("status", ""),
        "upstream_audit_promotion_status": package_audit_summary.get("promotion_status", ""),
        "upstream_input_promotion_status": promotion_summary.get("promotion_status", ""),
    }
    return audit_rows, payload


def build_note_rows(audit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {
        "Converged RooFit bin": [row for row in audit_rows if row["fit_status"] == "converged"],
        "Positive sparse-counting bins": [
            row
            for row in audit_rows
            if row["sparse_policy_class"] == "positive_sparse_sideband_bin"
        ],
        "Clipped zero-yield sparse bins": [
            row
            for row in audit_rows
            if row["sparse_policy_class"] == "clipped_zero_sparse_bin"
        ],
        "Zero-candidate sparse bin": [
            row
            for row in audit_rows
            if row["sparse_policy_class"] == "zero_candidate_sparse_bin"
        ],
    }
    interpretations = {
        "Converged RooFit bin": (
            "Kept as the promoted RooFit yield; sideband counting is used only as a cross-check."
        ),
        "Positive sparse-counting bins": (
            "Promoted values are exactly reproduced by the nominal signal-window/sideband policy."
        ),
        "Clipped zero-yield sparse bins": (
            "Signed sideband subtraction is negative, so the central raw yield is clipped to zero and the Poisson/statistical scale is retained."
        ),
        "Zero-candidate sparse bin": (
            "No selected candidates; central raw yield remains zero with the existing finite one-sigma sparse-bin scale."
        ),
    }
    note_rows: list[dict[str, Any]] = []
    for group, rows in grouped.items():
        if not rows:
            continue
        statuses = Counter(row["validation_status"] for row in rows)
        note_rows.append(
            {
                "group": group,
                "rows": len(rows),
                "selected_candidates": sum(int(float(row["selected_candidates"])) for row in rows),
                "validation_status": "; ".join(f"{key}:{value}" for key, value in statuses.items()),
                "interpretation": interpretations[group],
            }
        )
    return note_rows


def build_sparse_symmetry_policy_rows(
    audit_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not FINAL_SYMMETRY.exists():
        return [], {
            "symmetry_policy_table_status": "not_written_missing_final_symmetry_ratio_diagnostic",
            "symmetry_pairs": 0,
            "symmetry_ratio_ready_pairs": 0,
            "symmetry_zero_or_sparse_blocked_pairs": 0,
            "symmetry_final_claim_promoted": False,
        }
    audit_by_bin = {row["bin_id"]: row for row in audit_rows}
    symmetry_rows = read_csv(FINAL_SYMMETRY)
    out_rows: list[dict[str, Any]] = []
    ready_pairs = 0
    blocked_pairs = 0
    zero_gamma = 0
    zero_ngamma = 0
    for sym in symmetry_rows:
        gamma = audit_by_bin.get(sym["gammaN_bin_id"], {})
        ngamma = audit_by_bin.get(sym["Ngamma_bin_id"], {})
        gamma_yield = fnum(gamma.get("promoted_signal_yield", 0.0))
        ngamma_yield = fnum(ngamma.get("promoted_signal_yield", 0.0))
        gamma_xsec = fnum(sym.get("gammaN_xsec_nb_per_GeV", 0.0))
        ngamma_xsec = fnum(sym.get("Ngamma_reflected_xsec_nb_per_GeV", 0.0))
        ratio_ready = sym["ratio_status"] == "diagnostic_ratio_ready_both_positive"
        if ratio_ready:
            ready_pairs += 1
            effect = (
                "Both reflected central values are positive. The ratio can be shown as "
                "diagnostic only under the current sparse-bin policy."
            )
            decision = "diagnostic_ratio_ready_not_final_symmetry_claim"
            action = (
                "Keep as diagnostic unless reviewers accept a final sparse-bin symmetry "
                "policy for all reflected pairs."
            )
        else:
            blocked_pairs += 1
            gamma_is_zero = gamma_xsec <= 0.0 or gamma_yield <= 0.0
            ngamma_is_zero = ngamma_xsec <= 0.0 or ngamma_yield <= 0.0
            zero_gamma += int(gamma_is_zero)
            zero_ngamma += int(ngamma_is_zero)
            if gamma_is_zero and ngamma_is_zero:
                decision = "blocked_both_zero_central_sparse_bins"
            elif gamma_is_zero:
                decision = "blocked_gammaN_zero_central_sparse_bin"
            else:
                decision = "blocked_Ngamma_zero_central_sparse_bin"
            effect = (
                "At least one reflected central value is zero under the accepted sparse "
                "sideband-counting policy, so a finite central ratio would be unstable."
            )
            action = (
                "Do not quote a final symmetry ratio for this pair; use an upper-limit, "
                "interval, or higher-statistics validation only if reviewers request it."
            )
        out_rows.append(
            {
                "pair_id": sym["pair_id"],
                "gammaN_bin_id": sym["gammaN_bin_id"],
                "Ngamma_bin_id": sym["Ngamma_bin_id"],
                "gammaN_sparse_policy_class": gamma.get("sparse_policy_class", ""),
                "Ngamma_sparse_policy_class": ngamma.get("sparse_policy_class", ""),
                "gammaN_promoted_raw_yield": gamma.get("promoted_signal_yield", ""),
                "Ngamma_promoted_raw_yield": ngamma.get("promoted_signal_yield", ""),
                "gammaN_xsec_nb_per_GeV": sym.get("gammaN_xsec_nb_per_GeV", ""),
                "Ngamma_reflected_xsec_nb_per_GeV": sym.get(
                    "Ngamma_reflected_xsec_nb_per_GeV", ""
                ),
                "ratio_status": sym["ratio_status"],
                "ratio_ready_under_current_policy": str(ratio_ready).lower(),
                "final_symmetry_claim_promoted": "false",
                "raw_yield_policy_effect": effect,
                "symmetry_policy_decision": decision,
                "reviewer_action": action,
            }
        )
    summary = {
        "symmetry_policy_table_status": "written",
        "symmetry_pairs": len(out_rows),
        "symmetry_ratio_ready_pairs": ready_pairs,
        "symmetry_zero_or_sparse_blocked_pairs": blocked_pairs,
        "symmetry_gammaN_zero_central_pair_count": zero_gamma,
        "symmetry_Ngamma_zero_central_pair_count": zero_ngamma,
        "symmetry_final_claim_promoted": False,
        "sparse_bin_policy_for_cross_sections": (
            "Accepted for the 18-bin cross-section table: sparse bins use nominal "
            "signal-window sideband counting, clipped zero central values where the "
            "signed subtraction is negative, and finite Poisson/statistical scales."
        ),
        "sparse_bin_policy_for_symmetry": (
            "Not promoted to final symmetry ratios when a reflected pair has a zero "
            "central value; those pairs remain diagnostic until reviewers accept an "
            "upper-limit/interval convention or request a higher-statistics package."
        ),
    }
    return out_rows, summary


def write_reviewer_brief(
    summary: dict[str, Any],
    note_rows: list[dict[str, Any]],
    sparse_summary: dict[str, Any],
) -> None:
    lines = [
        "# Final raw-yield validation reviewer brief",
        "",
        "## Status",
        "",
        (
            f"- Promotion status: `{summary['promotion_status']}` from "
            f"{summary['final_bins']} final bins."
        ),
        (
            f"- Raw-yield methods: {summary['fits_converged']} converged RooFit bin and "
            f"{summary['fits_sparse_sideband_counting']} sparse sideband-counting bins."
        ),
        (
            f"- Arithmetic checks: {summary['sparse_recompute_exact_rows']} sparse rows "
            f"recomputed exactly, {summary['histogram_integral_mismatch_rows']} histogram "
            f"mismatches, {summary['promoted_recompute_mismatch_rows']} promoted-yield "
            "mismatches."
        ),
        (
            f"- Window/sideband variations: maximum envelope/stat = "
            f"{summary['max_variation_envelope_over_stat_unc']:.3f}; "
            f"{summary['rows_variation_envelope_gt_stat_unc']} rows exceed the statistical "
            "uncertainty."
        ),
        "",
        "## Sparse-bin policy",
        "",
    ]
    for row in note_rows:
        row_word = "row" if int(row["rows"]) == 1 else "rows"
        lines.append(
            f"- {row['group']}: {row['rows']} {row_word}, {row['selected_candidates']} selected "
            f"candidates. {row['interpretation']}"
        )
    lines.extend(
        [
            "",
            "## Symmetry-ratio consequence",
            "",
            (
                f"- Reflected pairs: {sparse_summary.get('symmetry_pairs', 0)} total, "
                f"{sparse_summary.get('symmetry_ratio_ready_pairs', 0)} diagnostic-ready, "
                f"{sparse_summary.get('symmetry_zero_or_sparse_blocked_pairs', 0)} blocked "
                "by zero/sparse central values."
            ),
            (
                "- Current decision: sparse raw-yield values are accepted for the "
                "cross-section table, but zero-central reflected pairs are not promoted "
                "to final symmetry ratios."
            ),
            "",
            "## Remaining reviewer escalations",
            "",
            "- Accepted MC-derived swapped-component template check, if reviewers require it.",
            "- Full pull/goodness and toy/bootstrap validation package beyond the existing diagnostic sidecar.",
            "- Broader alternate mass-range, binning, and model systematic refits beyond the sideband-window variations.",
            "",
        ]
    )
    OUT_REVIEWER_BRIEF.write_text("\n".join(lines))


def draw_mass_windows(audit_rows: list[dict[str, Any]]) -> None:
    root_file = uproot.open(MASS_HIST_ROOT)
    fig, axes = plt.subplots(6, 3, figsize=(13.2, 17.0), sharex=True)
    axes = axes.flatten()
    colors = {
        "signal": "#4C78A8",
        "sideband": "#F58518",
        "bar": "#25364f",
        "converged": "#3B8F56",
        "sparse": "#A85D00",
    }
    signal_low = D0_MASS_GEV - NOMINAL_SIGNAL_HALF_WIDTH_GEV
    signal_high = D0_MASS_GEV + NOMINAL_SIGNAL_HALF_WIDTH_GEV
    sideband_high_1 = signal_low - NOMINAL_SIDEBAND_GAP_GEV
    sideband_low_2 = signal_high + NOMINAL_SIDEBAND_GAP_GEV
    for ax, row in zip(axes, audit_rows):
        values, edges = root_file[row["bin_id"]].to_numpy()
        centers = 0.5 * (edges[:-1] + edges[1:])
        widths = np.diff(edges)
        ax.axvspan(MASS_LOW_GEV, sideband_high_1, color=colors["sideband"], alpha=0.16)
        ax.axvspan(sideband_low_2, MASS_HIGH_GEV, color=colors["sideband"], alpha=0.16)
        ax.axvspan(signal_low, signal_high, color=colors["signal"], alpha=0.18)
        ax.axvline(D0_MASS_GEV, color="#222222", linewidth=0.9, linestyle="--")
        ax.bar(centers, values, align="center", width=widths * 0.96, color=colors["bar"], alpha=0.82)
        status_color = colors["converged"] if row["fit_status"] == "converged" else colors["sparse"]
        title = f"{row['bin_id']} ({row['selected_candidates']} cand.)"
        ax.set_title(title, fontsize=8.2, color=status_color)
        label = (
            f"Y={float(row['promoted_signal_yield']):.2g} "
            f"+/- {float(row['promoted_signal_yield_stat_unc']):.2g}\n"
            f"{row['sparse_policy_class'].replace('_', ' ')}"
        )
        ax.text(
            0.02,
            0.94,
            label,
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=7.0,
            bbox={"boxstyle": "round,pad=0.22", "facecolor": "white", "edgecolor": "#c7cbd1", "alpha": 0.88},
        )
        ax.set_ylim(bottom=0.0)
        ax.tick_params(axis="both", labelsize=7)
    for ax in axes[-3:]:
        ax.set_xlabel(r"$m(K\pi)$ [GeV]", fontsize=9)
    for row_index in range(6):
        axes[row_index * 3].set_ylabel("Candidates", fontsize=9)
    fig.suptitle(
        "Final raw-yield validation: mass windows and sparse-counting policy",
        fontsize=15,
        fontweight="bold",
        y=0.995,
    )
    fig.text(
        0.5,
        0.974,
        (
            "Blue band: |m-m(D0)| < 25 MeV. Orange bands: nominal sidebands after a 15 MeV guard gap. "
            "Seventeen bins use sparse sideband counting; one bin uses the converged RooFit yield."
        ),
        ha="center",
        va="top",
        fontsize=9,
    )
    fig.tight_layout(rect=[0.02, 0.02, 0.98, 0.96])
    OUT_MASS_WINDOWS.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_MASS_WINDOWS, dpi=180)
    plt.close(fig)


def draw_variations(audit_rows: list[dict[str, Any]]) -> None:
    labels = [row["bin_id"].replace("_", "\n") for row in audit_rows]
    yields = np.array([float(row["promoted_signal_yield"]) for row in audit_rows])
    stat = np.array([float(row["promoted_signal_yield_stat_unc"]) for row in audit_rows])
    envelope = np.array([float(row["variation_envelope_abs"]) for row in audit_rows])
    selected = np.array([float(row["selected_candidates"]) for row in audit_rows])
    status_colors = [
        "#3B8F56" if row["fit_status"] == "converged" else "#C47A00" for row in audit_rows
    ]

    fig, (ax_top, ax_bottom) = plt.subplots(
        2,
        1,
        figsize=(14.5, 8.5),
        gridspec_kw={"height_ratios": [1.25, 1.0]},
        sharex=True,
    )
    x = np.arange(len(audit_rows))
    ax_top.errorbar(
        x,
        yields,
        yerr=stat,
        fmt="none",
        ecolor="#3a3a3a",
        elinewidth=1.2,
        capsize=2.8,
        zorder=1,
    )
    ax_top.bar(x, yields, color=status_colors, alpha=0.78, zorder=2)
    ax_top.set_ylabel("Promoted raw yield")
    ax_top.set_title("Promoted raw yields with statistical uncertainty")
    ax_top.grid(axis="y", alpha=0.24)
    ax_top.text(
        0.01,
        0.96,
        "Green: converged RooFit bin. Orange: sparse sideband-counting bin.",
        transform=ax_top.transAxes,
        ha="left",
        va="top",
        fontsize=9,
    )
    ax_top_secondary = ax_top.twinx()
    ax_top_secondary.plot(x, selected, color="#4C78A8", marker="o", linewidth=1.2, markersize=3.5)
    ax_top_secondary.set_ylabel("Selected candidates", color="#4C78A8")
    ax_top_secondary.tick_params(axis="y", labelcolor="#4C78A8")

    denom = np.where(stat > 0.0, stat, np.nan)
    over_stat = envelope / denom
    ax_bottom.axhline(1.0, color="#8b1e1e", linestyle="--", linewidth=1.0, label="variation = stat unc.")
    ax_bottom.bar(x, over_stat, color="#5F6B7A", alpha=0.82)
    ax_bottom.set_ylabel("Variation envelope / stat unc.")
    ax_bottom.set_title("Nearby signal-window and sideband variation envelope")
    ax_bottom.grid(axis="y", alpha=0.24)
    ax_bottom.set_xticks(x)
    ax_bottom.set_xticklabels(labels, fontsize=6.8, rotation=0)
    ax_bottom.legend(loc="upper right", fontsize=8, frameon=False)
    fig.suptitle("Final raw-yield validation sensitivity summary", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=[0.02, 0.02, 0.98, 0.96])
    OUT_VARIATIONS.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_VARIATIONS, dpi=180)
    plt.close(fig)


def draw_dashboard(audit_rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    status_counts = summary["validation_status_counts"]
    flag_counts = summary["validation_flag_counts"]
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.8))
    ax0, ax1, ax2, ax3 = axes.flatten()

    labels = [
        "converged RooFit",
        "positive sparse",
        "clipped zero",
        "zero candidate",
    ]
    values = [
        sum(row["sparse_policy_class"] == "converged_roofit" for row in audit_rows),
        sum(row["sparse_policy_class"] == "positive_sparse_sideband_bin" for row in audit_rows),
        sum(row["sparse_policy_class"] == "clipped_zero_sparse_bin" for row in audit_rows),
        sum(row["sparse_policy_class"] == "zero_candidate_sparse_bin" for row in audit_rows),
    ]
    ax0.bar(labels, values, color=["#3B8F56", "#C47A00", "#C47A00", "#5F6B7A"])
    ax0.set_ylabel("Bins")
    ax0.set_title("Raw-yield method classes")
    ax0.tick_params(axis="x", labelrotation=20, labelsize=8)
    ax0.grid(axis="y", alpha=0.24)

    status_labels = [textwrap.fill(k.replace("_", " "), 18) for k in status_counts]
    ax1.barh(status_labels, list(status_counts.values()), color="#4C78A8", alpha=0.85)
    ax1.set_xlabel("Bins")
    ax1.set_title("Validation statuses")
    ax1.grid(axis="x", alpha=0.24)

    flags_to_show = {
        key: value
        for key, value in flag_counts.items()
        if key
        in {
            "zero_yield_after_clipping",
            "zero_candidate_bin",
            "very_sparse_selected_candidates",
            "stat_unc_gt_yield",
            "variation_envelope_gt_stat_unc",
        }
    }
    if flags_to_show:
        ax2.barh(
            [textwrap.fill(k.replace("_", " "), 18) for k in flags_to_show],
            list(flags_to_show.values()),
            color="#8A5A44",
            alpha=0.84,
        )
    ax2.set_xlabel("Bins")
    ax2.set_title("Caution flags")
    ax2.grid(axis="x", alpha=0.24)

    ax3.axis("off")
    lines = [
        ("Final bins", summary["final_bins"]),
        ("Total selected candidates", summary["selected_candidates_total"]),
        ("Sparse rows exactly recomputed", summary["sparse_recompute_exact_rows"]),
        ("Histogram mismatches", summary["histogram_integral_mismatch_rows"]),
        ("Promoted-yield recompute mismatches", summary["promoted_recompute_mismatch_rows"]),
        ("Rows with variation > stat unc.", summary["rows_variation_envelope_gt_stat_unc"]),
        ("Nominal sideband scale", f"{summary['nominal_sideband_scale']:.6f}"),
    ]
    y = 0.96
    ax3.text(0.0, y, "Package checks", fontsize=12, fontweight="bold", va="top")
    y -= 0.10
    for label, value in lines:
        ax3.text(0.0, y, label, fontsize=9.5, color="#344054")
        ax3.text(0.98, y, str(value), fontsize=9.5, ha="right", color="#111827")
        y -= 0.075
    ax3.text(
        0.0,
        0.18,
        textwrap.fill(
            "Interpretation: the strict correction-stack raw-yield fields are promoted, "
            "and this package validates the sparse-counting arithmetic and window sensitivity. "
            "It does not turn sparse bins into high-statistics RooFit fits.",
            58,
        ),
        fontsize=9,
        color="#344054",
        va="top",
    )
    fig.suptitle("Final raw-yield validation dashboard", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=[0.02, 0.02, 0.98, 0.95])
    OUT_DASHBOARD.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def draw_sparse_symmetry_policy(
    sparse_rows: list[dict[str, Any]],
    sparse_summary: dict[str, Any],
) -> None:
    if not sparse_rows:
        return
    decisions = Counter(row["symmetry_policy_decision"] for row in sparse_rows)
    raw_classes = Counter()
    for row in sparse_rows:
        raw_classes[row["gammaN_sparse_policy_class"]] += 1
        raw_classes[row["Ngamma_sparse_policy_class"]] += 1

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.8))
    ax0, ax1, ax2, ax3 = axes.flatten()

    status_labels = ["diagnostic ready", "blocked zero/sparse"]
    status_values = [
        sparse_summary["symmetry_ratio_ready_pairs"],
        sparse_summary["symmetry_zero_or_sparse_blocked_pairs"],
    ]
    ax0.bar(status_labels, status_values, color=["#3B8F56", "#A85D00"], alpha=0.86)
    ax0.set_ylabel("Reflected pairs")
    ax0.set_title("Symmetry-ratio status under sparse policy")
    ax0.grid(axis="y", alpha=0.24)

    decision_labels = [textwrap.fill(key.replace("_", " "), 18) for key in decisions]
    ax1.barh(decision_labels, list(decisions.values()), color="#4C78A8", alpha=0.86)
    ax1.set_xlabel("Pairs")
    ax1.set_title("Pair-level decision")
    ax1.grid(axis="x", alpha=0.24)

    class_labels = [textwrap.fill(key.replace("_", " "), 18) for key in raw_classes]
    ax2.barh(class_labels, list(raw_classes.values()), color="#8A5A44", alpha=0.84)
    ax2.set_xlabel("Bin appearances in reflected pairs")
    ax2.set_title("Raw-yield policy classes in symmetry pairs")
    ax2.grid(axis="x", alpha=0.24)

    ax3.axis("off")
    lines = [
        ("Total reflected pairs", sparse_summary["symmetry_pairs"]),
        ("Diagnostic-ready pairs", sparse_summary["symmetry_ratio_ready_pairs"]),
        ("Zero/sparse-blocked pairs", sparse_summary["symmetry_zero_or_sparse_blocked_pairs"]),
        ("gammaN zero-central appearances", sparse_summary["symmetry_gammaN_zero_central_pair_count"]),
        ("Ngamma zero-central appearances", sparse_summary["symmetry_Ngamma_zero_central_pair_count"]),
        ("Final symmetry claim promoted", sparse_summary["symmetry_final_claim_promoted"]),
    ]
    y = 0.96
    ax3.text(0.0, y, "Reviewer decision", fontsize=12, fontweight="bold", va="top")
    y -= 0.10
    for label, value in lines:
        ax3.text(0.0, y, label, fontsize=9.3, color="#344054")
        ax3.text(0.98, y, str(value), fontsize=9.3, ha="right", color="#111827")
        y -= 0.072
    ax3.text(
        0.0,
        0.20,
        textwrap.fill(
            "Sparse raw yields are accepted for the cross-section table. Reflected "
            "symmetry ratios remain diagnostic whenever either central value is zero; "
            "an upper-limit/interval convention or more statistics is needed for a "
            "final symmetry claim.",
            58,
        ),
        fontsize=9,
        color="#344054",
        va="top",
    )

    fig.suptitle("Sparse raw-yield policy impact on reflected symmetry ratios", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=[0.02, 0.02, 0.98, 0.95])
    OUT_SPARSE_SYMMETRY_DASHBOARD.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_SPARSE_SYMMETRY_DASHBOARD, dpi=180)
    plt.close(fig)


def main() -> int:
    audit_rows, summary = build_audit()
    note_rows = build_note_rows(audit_rows)
    sparse_symmetry_rows, sparse_symmetry_summary = build_sparse_symmetry_policy_rows(
        audit_rows
    )
    summary.update(sparse_symmetry_summary)
    write_csv(OUT_AUDIT, audit_rows, AUDIT_COLUMNS)
    write_csv(OUT_NOTE_TABLE, note_rows, NOTE_TABLE_COLUMNS)
    write_csv(OUT_SPARSE_SYMMETRY_POLICY, sparse_symmetry_rows, SPARSE_SYMMETRY_COLUMNS)
    write_reviewer_brief(summary, note_rows, sparse_symmetry_summary)
    draw_mass_windows(audit_rows)
    draw_variations(audit_rows)
    draw_dashboard(audit_rows, summary)
    draw_sparse_symmetry_policy(sparse_symmetry_rows, sparse_symmetry_summary)
    summary["outputs"] = {
        "audit_csv": rel(OUT_AUDIT),
        "audit_csv_sha256": sha256(OUT_AUDIT),
        "note_table_csv": rel(OUT_NOTE_TABLE),
        "note_table_csv_sha256": sha256(OUT_NOTE_TABLE),
        "sparse_symmetry_policy_csv": rel(OUT_SPARSE_SYMMETRY_POLICY),
        "sparse_symmetry_policy_csv_sha256": sha256(OUT_SPARSE_SYMMETRY_POLICY),
        "reviewer_brief_md": rel(OUT_REVIEWER_BRIEF),
        "reviewer_brief_md_sha256": sha256(OUT_REVIEWER_BRIEF),
        "summary_json": rel(OUT_SUMMARY),
        "mass_windows_png": rel(OUT_MASS_WINDOWS),
        "mass_windows_png_sha256": sha256(OUT_MASS_WINDOWS),
        "variations_png": rel(OUT_VARIATIONS),
        "variations_png_sha256": sha256(OUT_VARIATIONS),
        "dashboard_png": rel(OUT_DASHBOARD),
        "dashboard_png_sha256": sha256(OUT_DASHBOARD),
        "sparse_symmetry_dashboard_png": rel(OUT_SPARSE_SYMMETRY_DASHBOARD),
        "sparse_symmetry_dashboard_png_sha256": sha256(OUT_SPARSE_SYMMETRY_DASHBOARD),
    }
    write_json(OUT_SUMMARY, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
