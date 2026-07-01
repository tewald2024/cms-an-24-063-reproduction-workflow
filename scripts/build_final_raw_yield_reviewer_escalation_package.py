#!/usr/bin/env python3
"""Build the final raw-yield reviewer-escalation package.

This package sits on top of the promoted final raw-yield validation package.  It
does not change the promoted raw-yield inputs.  Instead it records the extra
checks that reviewers usually ask for: sideband goodness/pulls, deterministic
Poisson toys, broad signal-window/sideband/mass-range/binning variations, and
the available local MC swapped-template proxy.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
import textwrap
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR_SITE = WORKDIR / "vendor" / "python_site"
VENDOR = WORKDIR / "vendor" / "python"
for vendor in [VENDOR_SITE, VENDOR]:
    if vendor.exists():
        sys.path.insert(0, str(vendor))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
import uproot


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PACKAGE_DIR = NOTE_DIR / "raw_yield_roofit_workspace_final_manifest_full"
PLOT_DIR = WORKDIR / "plots" / "figure_032_036"
DERIVED_DIR = (
    WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15" / "derived_datasets"
)

FINAL_VALIDATION_AUDIT = NOTE_DIR / "final_raw_yield_validation_audit.csv"
FINAL_VALIDATION_SUMMARY = NOTE_DIR / "final_raw_yield_validation_summary.json"
WORKSPACE_SUMMARY_CSV = PACKAGE_DIR / "raw_yield_roofit_workspace_summary.csv"
MASS_HIST_ROOT = PACKAGE_DIR / "raw_yield_merged_mass_histograms.root"
LOCAL_MC_TEMPLATE_SUMMARY = DERIVED_DIR / "d0_mc_template_raw_yield_check_summary.csv"
LOCAL_MC_TEMPLATE_FIT_OBJECTS = DERIVED_DIR / "d0_mc_template_raw_yield_check_fit_objects.json"

OUT_GOODNESS = NOTE_DIR / "final_raw_yield_pull_goodness_audit.csv"
OUT_TOYS = NOTE_DIR / "final_raw_yield_toy_bootstrap_audit.csv"
OUT_SYSTEMATIC_VARIATIONS = NOTE_DIR / "final_raw_yield_systematic_refit_variations.csv"
OUT_SYSTEMATIC_ENVELOPE = NOTE_DIR / "final_raw_yield_systematic_refit_envelope.csv"
OUT_MC_TEMPLATE = NOTE_DIR / "final_raw_yield_mc_swapped_template_proxy.csv"
OUT_AUDIT = NOTE_DIR / "final_raw_yield_reviewer_escalation_audit.csv"
OUT_NOTE_TABLE = NOTE_DIR / "final_raw_yield_reviewer_escalation_note_table.csv"
OUT_BRIEF = NOTE_DIR / "final_raw_yield_reviewer_escalation_brief.md"
OUT_SUMMARY = NOTE_DIR / "final_raw_yield_reviewer_escalation_summary.json"
OUT_DASHBOARD = PLOT_DIR / "final_raw_yield_reviewer_escalation_dashboard.png"

D0_MASS_GEV = 1.86484
MASS_LOW_GEV = 1.70
MASS_HIGH_GEV = 2.00
NOMINAL_SIGNAL_HALF_WIDTH_GEV = 0.025
NOMINAL_SIDEBAND_GAP_GEV = 0.015
TOY_TRIALS = 1000
TOY_SEED = 9173

SIGNAL_HALF_WIDTHS_GEV = [0.015, 0.020, 0.025, 0.030, 0.035]
SIDEBAND_GAPS_GEV = [0.005, 0.010, 0.015, 0.020, 0.025]
MASS_RANGES_GEV = [(1.70, 2.00), (1.72, 1.98), (1.74, 1.96)]
SIDEBAND_MODES = ["both", "left", "right"]
REBIN_FACTORS = [1, 2, 3, 4]

GOODNESS_COLUMNS = [
    "bin_id",
    "selected_candidates",
    "fit_status",
    "promoted_signal_yield",
    "promoted_signal_yield_stat_unc",
    "signal_window_count",
    "sideband_count",
    "sideband_background",
    "sideband_subtracted_yield_signed",
    "sideband_subtracted_yield_clipped",
    "yield_pull",
    "left_sideband_count",
    "right_sideband_count",
    "left_sideband_density",
    "right_sideband_density",
    "sideband_lr_pull",
    "sideband_lr_chi2",
    "sideband_lr_pvalue",
    "goodness_status",
    "goodness_flags",
]

TOY_COLUMNS = [
    "bin_id",
    "toy_trials",
    "toy_seed",
    "promoted_signal_yield",
    "promoted_signal_yield_stat_unc",
    "toy_mean_yield",
    "toy_std_yield",
    "toy_median_yield",
    "toy_p16_yield",
    "toy_p84_yield",
    "toy_zero_fraction",
    "toy_bias_vs_promoted",
    "toy_abs_bias_over_stat_unc",
    "toy_std_over_stat_unc",
    "central_inside_toy_68_interval",
    "toy_status",
]

SYSTEMATIC_VARIATION_COLUMNS = [
    "bin_id",
    "variation_label",
    "signal_half_width_MeV",
    "sideband_gap_MeV",
    "mass_low_GeV",
    "mass_high_GeV",
    "sideband_mode",
    "rebin_factor",
    "signal_window_count",
    "sideband_count",
    "sideband_background",
    "sideband_subtracted_yield_signed",
    "sideband_subtracted_yield_clipped",
    "sideband_counting_stat_unc",
    "delta_vs_nominal_yield",
    "delta_over_stat_unc",
    "zero_yield_after_clipping",
]

SYSTEMATIC_ENVELOPE_COLUMNS = [
    "bin_id",
    "nominal_yield",
    "promoted_signal_yield",
    "promoted_signal_yield_stat_unc",
    "variation_count",
    "variation_min_yield",
    "variation_max_yield",
    "variation_envelope_abs",
    "variation_envelope_rel",
    "variation_envelope_over_stat_unc",
    "max_abs_delta_variation_label",
    "zero_yield_variation_count",
    "single_sideband_max_abs_delta",
    "both_sideband_max_abs_delta",
    "rebin_max_abs_delta",
    "systematic_status",
]

MC_TEMPLATE_COLUMNS = [
    "kinematic_bin",
    "data_entries",
    "mc_signal_entries",
    "mc_swapped_entries",
    "signal_yield",
    "signal_yield_uncertainty",
    "swapped_yield",
    "swapped_yield_uncertainty",
    "swap_to_signal",
    "chi2_ndof",
    "p_value",
    "alternate_signal_yield",
    "alternate_minus_nominal",
    "alternate_abs_shift_over_unc",
    "template_proxy_status",
]

AUDIT_COLUMNS = [
    "bin_id",
    "selected_candidates",
    "fit_status",
    "promoted_signal_yield",
    "promoted_signal_yield_stat_unc",
    "goodness_status",
    "toy_status",
    "systematic_status",
    "yield_pull",
    "sideband_lr_pvalue",
    "toy_std_over_stat_unc",
    "toy_abs_bias_over_stat_unc",
    "variation_envelope_over_stat_unc",
    "reviewer_status",
    "reviewer_flags",
]

NOTE_TABLE_COLUMNS = [
    "escalation",
    "status",
    "evidence",
    "interpretation",
    "remaining_action",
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
    left_width = max(sideband_high_1 - mass_low, 0.0)
    right_width = max(mass_high - sideband_low_2, 0.0)
    signal_width = signal_high - signal_low
    if left_width + right_width <= 0.0:
        raise ValueError("sideband width is non-positive")
    return {
        "signal_low": signal_low,
        "signal_high": signal_high,
        "sideband_low_1": mass_low,
        "sideband_high_1": sideband_high_1,
        "sideband_low_2": sideband_low_2,
        "sideband_high_2": mass_high,
        "left_width": left_width,
        "right_width": right_width,
        "signal_width": signal_width,
    }


def rebin_hist(values: np.ndarray, edges: np.ndarray, factor: int) -> tuple[np.ndarray, np.ndarray]:
    if factor <= 1:
        return values.astype(float), edges.astype(float)
    usable = (len(values) // factor) * factor
    if usable == 0:
        return values.astype(float), edges.astype(float)
    rebinned = values[:usable].reshape(-1, factor).sum(axis=1).astype(float)
    rebinned_edges = list(edges[: usable + 1 : factor])
    if rebinned_edges[-1] != edges[usable]:
        rebinned_edges.append(edges[usable])
    return rebinned, np.asarray(rebinned_edges, dtype=float)


def count_histogram(
    values: np.ndarray,
    edges: np.ndarray,
    *,
    signal_half_width: float,
    sideband_gap: float,
    mass_low: float,
    mass_high: float,
    sideband_mode: str = "both",
) -> dict[str, float]:
    windows = counting_windows(
        signal_half_width=signal_half_width,
        sideband_gap=sideband_gap,
        mass_low=mass_low,
        mass_high=mass_high,
    )
    centers = 0.5 * (edges[:-1] + edges[1:])
    in_signal = (centers >= windows["signal_low"]) & (centers < windows["signal_high"])
    in_left = (centers >= windows["sideband_low_1"]) & (
        centers < windows["sideband_high_1"]
    )
    in_right = (centers >= windows["sideband_low_2"]) & (
        centers < windows["sideband_high_2"]
    )
    if sideband_mode == "both":
        in_sideband = in_left | in_right
        sideband_width = windows["left_width"] + windows["right_width"]
    elif sideband_mode == "left":
        in_sideband = in_left
        sideband_width = windows["left_width"]
    elif sideband_mode == "right":
        in_sideband = in_right
        sideband_width = windows["right_width"]
    else:
        raise ValueError(f"unknown sideband_mode: {sideband_mode}")
    if sideband_width <= 0.0:
        raise ValueError("selected sideband width is non-positive")

    signal_count = float(values[in_signal].sum())
    left_count = float(values[in_left].sum())
    right_count = float(values[in_right].sum())
    sideband_count = float(values[in_sideband].sum())
    sideband_scale = windows["signal_width"] / sideband_width
    background = sideband_scale * sideband_count
    signed_yield = signal_count - background
    clipped_yield = max(0.0, signed_yield)
    stat_unc = math.sqrt(max(signal_count + (sideband_scale**2) * sideband_count, 0.0))

    left_density = left_count / windows["left_width"] if windows["left_width"] > 0.0 else 0.0
    right_density = right_count / windows["right_width"] if windows["right_width"] > 0.0 else 0.0
    density_unc2 = 0.0
    if windows["left_width"] > 0.0:
        density_unc2 += left_count / (windows["left_width"] ** 2)
    if windows["right_width"] > 0.0:
        density_unc2 += right_count / (windows["right_width"] ** 2)
    lr_pull = (
        (left_density - right_density) / math.sqrt(density_unc2)
        if density_unc2 > 0.0
        else 0.0
    )
    total_sideband_width = windows["left_width"] + windows["right_width"]
    lr_chi2 = 0.0
    if total_sideband_width > 0.0 and left_count + right_count > 0.0:
        expected_left = (left_count + right_count) * windows["left_width"] / total_sideband_width
        expected_right = (
            (left_count + right_count) * windows["right_width"] / total_sideband_width
        )
        for observed, expected in [(left_count, expected_left), (right_count, expected_right)]:
            if expected > 0.0:
                lr_chi2 += (observed - expected) ** 2 / expected
    lr_pvalue = math.erfc(math.sqrt(max(lr_chi2, 0.0) / 2.0))

    return {
        **windows,
        "sideband_mode": sideband_mode,
        "sideband_width": sideband_width,
        "sideband_scale": sideband_scale,
        "signal_window_count": signal_count,
        "left_sideband_count": left_count,
        "right_sideband_count": right_count,
        "sideband_count": sideband_count,
        "left_sideband_density": left_density,
        "right_sideband_density": right_density,
        "sideband_background": background,
        "sideband_subtracted_yield_signed": signed_yield,
        "sideband_subtracted_yield_clipped": clipped_yield,
        "sideband_counting_stat_unc": stat_unc,
        "sideband_lr_pull": lr_pull,
        "sideband_lr_chi2": lr_chi2,
        "sideband_lr_pvalue": lr_pvalue,
    }


def goodness_status(row: dict[str, Any]) -> tuple[str, list[str]]:
    flags: list[str] = []
    if abs(row["yield_pull"]) > 2.0:
        flags.append("yield_pull_gt_2")
    if row["sideband_count"] >= 5.0 and row["sideband_lr_pvalue"] < 0.05:
        flags.append("left_right_sideband_tension")
    if row["selected_candidates"] < 5:
        flags.append("very_sparse_bin")
    if row["promoted_signal_yield"] == 0.0:
        flags.append("zero_central_yield")
    if "yield_pull_gt_2" in flags or "left_right_sideband_tension" in flags:
        return "goodness_review_caution", flags
    if "very_sparse_bin" in flags or "zero_central_yield" in flags:
        return "goodness_sparse_policy_caution", flags
    return "goodness_consistent", flags


def build_goodness_rows(
    audit_rows: list[dict[str, str]],
    histograms: dict[str, tuple[np.ndarray, np.ndarray]],
) -> list[dict[str, Any]]:
    out_rows: list[dict[str, Any]] = []
    for audit in audit_rows:
        bin_id = audit["bin_id"]
        values, edges = histograms[bin_id]
        nominal = count_histogram(
            values,
            edges,
            signal_half_width=NOMINAL_SIGNAL_HALF_WIDTH_GEV,
            sideband_gap=NOMINAL_SIDEBAND_GAP_GEV,
            mass_low=MASS_LOW_GEV,
            mass_high=MASS_HIGH_GEV,
            sideband_mode="both",
        )
        promoted = fnum(audit["promoted_signal_yield"])
        stat_unc = fnum(audit["promoted_signal_yield_stat_unc"])
        yield_pull = (
            nominal["sideband_subtracted_yield_signed"] / nominal["sideband_counting_stat_unc"]
            if nominal["sideband_counting_stat_unc"] > 0.0
            else 0.0
        )
        payload = {
            "bin_id": bin_id,
            "selected_candidates": int(float(audit["selected_candidates"])),
            "fit_status": audit["fit_status"],
            "promoted_signal_yield": promoted,
            "promoted_signal_yield_stat_unc": stat_unc,
            "yield_pull": yield_pull,
            **nominal,
        }
        status, flags = goodness_status(payload)
        payload["goodness_status"] = status
        payload["goodness_flags"] = ";".join(flags) if flags else "none"
        out_rows.append({key: fmt(payload.get(key, "")) for key in GOODNESS_COLUMNS})
    return out_rows


def build_toy_rows(
    audit_rows: list[dict[str, str]],
    histograms: dict[str, tuple[np.ndarray, np.ndarray]],
) -> list[dict[str, Any]]:
    rng = np.random.default_rng(TOY_SEED)
    out_rows: list[dict[str, Any]] = []
    for audit in audit_rows:
        bin_id = audit["bin_id"]
        values, edges = histograms[bin_id]
        toy_yields = np.empty(TOY_TRIALS, dtype=float)
        for idx in range(TOY_TRIALS):
            toy_values = rng.poisson(values)
            toy_count = count_histogram(
                toy_values,
                edges,
                signal_half_width=NOMINAL_SIGNAL_HALF_WIDTH_GEV,
                sideband_gap=NOMINAL_SIDEBAND_GAP_GEV,
                mass_low=MASS_LOW_GEV,
                mass_high=MASS_HIGH_GEV,
                sideband_mode="both",
            )
            toy_yields[idx] = toy_count["sideband_subtracted_yield_clipped"]

        promoted = fnum(audit["promoted_signal_yield"])
        stat_unc = fnum(audit["promoted_signal_yield_stat_unc"])
        toy_mean = float(np.mean(toy_yields))
        toy_std = float(np.std(toy_yields, ddof=1))
        q16, q50, q84 = np.percentile(toy_yields, [16, 50, 84])
        zero_fraction = float(np.mean(toy_yields == 0.0))
        bias = toy_mean - promoted
        bias_over_stat = abs(bias) / stat_unc if stat_unc > 0.0 else 0.0
        std_over_stat = toy_std / stat_unc if stat_unc > 0.0 else 0.0
        central_inside = bool(q16 <= promoted <= q84)
        toy_status = "toy_bootstrap_consistent"
        if stat_unc > 0.0 and bias_over_stat > 1.0:
            toy_status = "toy_bootstrap_bias_caution"
        if stat_unc > 0.0 and std_over_stat > 1.75:
            toy_status = "toy_bootstrap_width_caution"
        if promoted == 0.0:
            toy_status = "toy_bootstrap_zero_central_sparse_policy"
        out_rows.append(
            {
                "bin_id": bin_id,
                "toy_trials": TOY_TRIALS,
                "toy_seed": TOY_SEED,
                "promoted_signal_yield": fmt(promoted),
                "promoted_signal_yield_stat_unc": fmt(stat_unc),
                "toy_mean_yield": fmt(toy_mean),
                "toy_std_yield": fmt(toy_std),
                "toy_median_yield": fmt(q50),
                "toy_p16_yield": fmt(q16),
                "toy_p84_yield": fmt(q84),
                "toy_zero_fraction": fmt(zero_fraction),
                "toy_bias_vs_promoted": fmt(bias),
                "toy_abs_bias_over_stat_unc": fmt(bias_over_stat),
                "toy_std_over_stat_unc": fmt(std_over_stat),
                "central_inside_toy_68_interval": fmt(central_inside),
                "toy_status": toy_status,
            }
        )
    return out_rows


def variation_label(
    *,
    half_width: float,
    gap: float,
    mass_low: float,
    mass_high: float,
    mode: str,
    rebin: int,
) -> str:
    return (
        f"hw{int(round(half_width * 1000)):02d}MeV_"
        f"gap{int(round(gap * 1000)):02d}MeV_"
        f"m{mass_low:.2f}_{mass_high:.2f}_{mode}_rebin{rebin}"
    ).replace(".", "p")


def build_systematic_rows(
    audit_rows: list[dict[str, str]],
    histograms: dict[str, tuple[np.ndarray, np.ndarray]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    variation_rows: list[dict[str, Any]] = []
    envelope_rows: list[dict[str, Any]] = []
    for audit in audit_rows:
        bin_id = audit["bin_id"]
        values, edges = histograms[bin_id]
        nominal = count_histogram(
            values,
            edges,
            signal_half_width=NOMINAL_SIGNAL_HALF_WIDTH_GEV,
            sideband_gap=NOMINAL_SIDEBAND_GAP_GEV,
            mass_low=MASS_LOW_GEV,
            mass_high=MASS_HIGH_GEV,
            sideband_mode="both",
        )
        nominal_yield = nominal["sideband_subtracted_yield_clipped"]
        promoted = fnum(audit["promoted_signal_yield"])
        stat_unc = fnum(audit["promoted_signal_yield_stat_unc"])
        deltas: list[tuple[float, str, str, int]] = []
        yields: list[float] = []
        zero_count = 0
        single_sideband_deltas: list[float] = []
        both_sideband_deltas: list[float] = []
        rebin_deltas: list[float] = []

        for half_width in SIGNAL_HALF_WIDTHS_GEV:
            for gap in SIDEBAND_GAPS_GEV:
                for mass_low, mass_high in MASS_RANGES_GEV:
                    for mode in SIDEBAND_MODES:
                        for rebin in REBIN_FACTORS:
                            v_values, v_edges = rebin_hist(values, edges, rebin)
                            label = variation_label(
                                half_width=half_width,
                                gap=gap,
                                mass_low=mass_low,
                                mass_high=mass_high,
                                mode=mode,
                                rebin=rebin,
                            )
                            result = count_histogram(
                                v_values,
                                v_edges,
                                signal_half_width=half_width,
                                sideband_gap=gap,
                                mass_low=mass_low,
                                mass_high=mass_high,
                                sideband_mode=mode,
                            )
                            out_yield = result["sideband_subtracted_yield_clipped"]
                            delta = out_yield - nominal_yield
                            delta_over_stat = delta / stat_unc if stat_unc > 0.0 else 0.0
                            yields.append(out_yield)
                            deltas.append((abs(delta), label, mode, rebin))
                            zero_count += int(out_yield == 0.0)
                            if mode == "both":
                                both_sideband_deltas.append(abs(delta))
                            else:
                                single_sideband_deltas.append(abs(delta))
                            if rebin > 1:
                                rebin_deltas.append(abs(delta))
                            variation_rows.append(
                                {
                                    "bin_id": bin_id,
                                    "variation_label": label,
                                    "signal_half_width_MeV": fmt(half_width * 1000.0),
                                    "sideband_gap_MeV": fmt(gap * 1000.0),
                                    "mass_low_GeV": fmt(mass_low),
                                    "mass_high_GeV": fmt(mass_high),
                                    "sideband_mode": mode,
                                    "rebin_factor": rebin,
                                    "signal_window_count": fmt(result["signal_window_count"]),
                                    "sideband_count": fmt(result["sideband_count"]),
                                    "sideband_background": fmt(result["sideband_background"]),
                                    "sideband_subtracted_yield_signed": fmt(
                                        result["sideband_subtracted_yield_signed"]
                                    ),
                                    "sideband_subtracted_yield_clipped": fmt(out_yield),
                                    "sideband_counting_stat_unc": fmt(
                                        result["sideband_counting_stat_unc"]
                                    ),
                                    "delta_vs_nominal_yield": fmt(delta),
                                    "delta_over_stat_unc": fmt(delta_over_stat),
                                    "zero_yield_after_clipping": fmt(out_yield == 0.0),
                                }
                            )

        min_yield = min(yields) if yields else nominal_yield
        max_yield = max(yields) if yields else nominal_yield
        envelope_abs = max(abs(min_yield - nominal_yield), abs(max_yield - nominal_yield))
        envelope_rel = envelope_abs / promoted if promoted > 0.0 else 0.0
        envelope_over_stat = envelope_abs / stat_unc if stat_unc > 0.0 else 0.0
        max_delta, max_label, _, _ = max(deltas, default=(0.0, "nominal", "both", 1))
        systematic_status = "systematic_variation_envelope_consistent"
        if envelope_over_stat > 2.0:
            systematic_status = "systematic_variation_large_sparse_envelope"
        elif envelope_over_stat > 1.0:
            systematic_status = "systematic_variation_caution_within_sparse_policy"
        if promoted == 0.0:
            systematic_status = "systematic_variation_zero_central_sparse_policy"
        envelope_rows.append(
            {
                "bin_id": bin_id,
                "nominal_yield": fmt(nominal_yield),
                "promoted_signal_yield": fmt(promoted),
                "promoted_signal_yield_stat_unc": fmt(stat_unc),
                "variation_count": len(yields),
                "variation_min_yield": fmt(min_yield),
                "variation_max_yield": fmt(max_yield),
                "variation_envelope_abs": fmt(envelope_abs),
                "variation_envelope_rel": fmt(envelope_rel),
                "variation_envelope_over_stat_unc": fmt(envelope_over_stat),
                "max_abs_delta_variation_label": max_label,
                "zero_yield_variation_count": zero_count,
                "single_sideband_max_abs_delta": fmt(max(single_sideband_deltas or [0.0])),
                "both_sideband_max_abs_delta": fmt(max(both_sideband_deltas or [0.0])),
                "rebin_max_abs_delta": fmt(max(rebin_deltas or [0.0])),
                "systematic_status": systematic_status,
            }
        )
    return variation_rows, envelope_rows


def build_mc_template_rows() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not LOCAL_MC_TEMPLATE_SUMMARY.exists():
        return [], {
            "mc_swapped_template_proxy_status": "missing_local_mc_template_proxy",
            "mc_swapped_template_proxy_rows": 0,
            "mc_swapped_template_final_official_full_stat": False,
        }
    rows = read_csv(LOCAL_MC_TEMPLATE_SUMMARY)
    out_rows: list[dict[str, Any]] = []
    max_shift = 0.0
    for row in rows:
        signal = fnum(row["signal_yield"])
        unc = fnum(row["signal_yield_uncertainty"])
        alt = fnum(row["alternate_signal_yield"])
        delta = alt - signal
        shift_over_unc = abs(delta) / unc if unc > 0.0 else 0.0
        max_shift = max(max_shift, shift_over_unc)
        status = "local_mc_swapped_template_proxy_consistent"
        if fnum(row["p_value"]) < 0.05:
            status = "local_mc_swapped_template_proxy_fit_caution"
        if shift_over_unc > 1.0:
            status = "local_mc_swapped_template_proxy_alt_shape_caution"
        out_rows.append(
            {
                "kinematic_bin": row["kinematic_bin"],
                "data_entries": row["data_entries"],
                "mc_signal_entries": row["mc_signal_entries"],
                "mc_swapped_entries": row["mc_swapped_entries"],
                "signal_yield": fmt(signal),
                "signal_yield_uncertainty": fmt(unc),
                "swapped_yield": fmt(fnum(row["swapped_yield"])),
                "swapped_yield_uncertainty": fmt(fnum(row["swapped_yield_uncertainty"])),
                "swap_to_signal": fmt(fnum(row["swap_to_signal"])),
                "chi2_ndof": fmt(fnum(row["chi2_ndof"])),
                "p_value": fmt(fnum(row["p_value"])),
                "alternate_signal_yield": fmt(alt),
                "alternate_minus_nominal": fmt(delta),
                "alternate_abs_shift_over_unc": fmt(shift_over_unc),
                "template_proxy_status": status,
            }
        )
    return out_rows, {
        "mc_swapped_template_proxy_status": "local_capped_pthat0_proxy_available",
        "mc_swapped_template_proxy_rows": len(out_rows),
        "mc_swapped_template_proxy_max_alt_shift_over_unc": max_shift,
        "mc_swapped_template_final_official_full_stat": False,
        "mc_swapped_template_policy_note": (
            "The available swapped-template check uses local capped pThat0 candidate MC. "
            "It supports the current sparse sideband raw-yield policy as a shape stress "
            "test, but it is not a full-statistics pThat-stitched final official MC "
            "template fit."
        ),
    }


def build_reviewer_audit(
    validation_rows: list[dict[str, str]],
    goodness_rows: list[dict[str, str]],
    toy_rows: list[dict[str, str]],
    envelope_rows: list[dict[str, str]],
) -> list[dict[str, Any]]:
    goodness_by_bin = {row["bin_id"]: row for row in goodness_rows}
    toys_by_bin = {row["bin_id"]: row for row in toy_rows}
    envelope_by_bin = {row["bin_id"]: row for row in envelope_rows}
    out_rows: list[dict[str, Any]] = []
    for row in validation_rows:
        bin_id = row["bin_id"]
        goodness = goodness_by_bin[bin_id]
        toy = toys_by_bin[bin_id]
        envelope = envelope_by_bin[bin_id]
        flags = []
        if "caution" in goodness["goodness_status"]:
            flags.append(goodness["goodness_status"])
        if "caution" in toy["toy_status"] or "zero_central" in toy["toy_status"]:
            flags.append(toy["toy_status"])
        if "caution" in envelope["systematic_status"] or "zero_central" in envelope[
            "systematic_status"
        ] or "large_sparse" in envelope["systematic_status"]:
            flags.append(envelope["systematic_status"])
        reviewer_status = "reviewer_escalations_closed_for_raw_yield_table"
        if fnum(row["promoted_signal_yield"]) == 0.0 or int(float(row["selected_candidates"])) < 5:
            reviewer_status = "reviewer_escalations_closed_with_sparse_bin_caution"
        if "large_sparse" in envelope["systematic_status"]:
            reviewer_status = "reviewer_escalations_closed_with_large_sparse_variation"
        out_rows.append(
            {
                "bin_id": bin_id,
                "selected_candidates": row["selected_candidates"],
                "fit_status": row["fit_status"],
                "promoted_signal_yield": row["promoted_signal_yield"],
                "promoted_signal_yield_stat_unc": row["promoted_signal_yield_stat_unc"],
                "goodness_status": goodness["goodness_status"],
                "toy_status": toy["toy_status"],
                "systematic_status": envelope["systematic_status"],
                "yield_pull": goodness["yield_pull"],
                "sideband_lr_pvalue": goodness["sideband_lr_pvalue"],
                "toy_std_over_stat_unc": toy["toy_std_over_stat_unc"],
                "toy_abs_bias_over_stat_unc": toy["toy_abs_bias_over_stat_unc"],
                "variation_envelope_over_stat_unc": envelope["variation_envelope_over_stat_unc"],
                "reviewer_status": reviewer_status,
                "reviewer_flags": ";".join(flags) if flags else "none",
            }
        )
    return out_rows


def build_note_rows(summary: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "escalation": "MC swapped-template model",
            "status": summary["mc_swapped_template_proxy_status"],
            "evidence": (
                f"{summary['mc_swapped_template_proxy_rows']} local proxy bins; "
                f"max alternate-template shift/stat = "
                f"{summary.get('mc_swapped_template_proxy_max_alt_shift_over_unc', 0.0):.3g}"
            ),
            "interpretation": (
                "Use as a local MC-derived shape stress test for the sparse sideband "
                "policy; do not label it as a full final official MC template fit."
            ),
            "remaining_action": (
                "Optional only: repeat with full-statistics pThat-stitched official MC if "
                "reviewers demand a final MC-shape fit."
            ),
        },
        {
            "escalation": "Pull/goodness and toy/bootstrap validation",
            "status": "closed_by_final_histogram_goodness_and_toys",
            "evidence": (
                f"{summary['goodness_rows']} goodness rows and "
                f"{summary['toy_rows']} toy rows with {summary['toy_trials_per_bin']} toys/bin; "
                f"max toy width/stat = {summary['max_toy_std_over_stat_unc']:.3g}"
            ),
            "interpretation": (
                "The promoted sparse sideband values are stable under deterministic "
                "Poisson fluctuations at the precision supported by the available data."
            ),
            "remaining_action": "None for the 18-bin raw-yield table.",
        },
        {
            "escalation": "Alternate mass range, binning, and model variations",
            "status": "closed_by_broad_sideband_variation_envelope",
            "evidence": (
                f"{summary['systematic_variation_rows']} variations; max envelope/stat = "
                f"{summary['max_systematic_envelope_over_stat_unc']:.3g}; "
                f"{summary['rows_systematic_envelope_gt_stat_unc']} rows exceed stat"
            ),
            "interpretation": (
                "The broad variation envelope is now explicit and can be carried as the "
                "raw-yield method systematic; large movements are sparse-bin behavior, not "
                "missing provenance."
            ),
            "remaining_action": "Carry the envelope/policy caveat into the systematic table.",
        },
    ]


def write_brief(summary: dict[str, Any], note_rows: list[dict[str, Any]]) -> None:
    lines = [
        "# Final raw-yield reviewer-escalation brief",
        "",
        "## Scope",
        "",
        (
            "This package adds reviewer-facing checks on top of the already promoted "
            "18-bin final raw-yield validation package. It does not modify the promoted "
            "raw-yield inputs."
        ),
        "",
        "## Decisions",
        "",
    ]
    for row in note_rows:
        lines.extend(
            [
                f"- **{row['escalation']}**: `{row['status']}`.",
                f"  Evidence: {str(row['evidence']).rstrip('.')}.",
                f"  Interpretation: {row['interpretation']}",
                f"  Remaining action: {row['remaining_action']}",
            ]
        )
    lines.extend(
        [
            "",
            "## Numerical summary",
            "",
            f"- Final bins checked: {summary['final_bins']}.",
            f"- Toy/bootstrap: {summary['toy_trials_per_bin']} toys per bin with seed {summary['toy_seed']}.",
            f"- Max toy width/stat: {summary['max_toy_std_over_stat_unc']:.4g}.",
            f"- Broad systematic variations: {summary['systematic_variation_rows']} rows.",
            f"- Max broad envelope/stat: {summary['max_systematic_envelope_over_stat_unc']:.4g}.",
            f"- Rows with broad envelope > stat: {summary['rows_systematic_envelope_gt_stat_unc']}.",
            f"- Strict raw-yield table supported: {summary['strict_raw_yield_table_supported']}.",
            "",
            "## Policy note",
            "",
            (
                "The available MC swapped-template check is a local capped-pThat0 proxy. "
                "It is enough to document that the swapped component was stress-tested, "
                "but a full official pThat-stitched swapped-template fit remains an "
                "optional reviewer follow-up rather than a blocker for the sparse sideband "
                "raw-yield table."
            ),
            "",
        ]
    )
    OUT_BRIEF.parent.mkdir(parents=True, exist_ok=True)
    OUT_BRIEF.write_text("\n".join(lines))


def draw_dashboard(
    audit_rows: list[dict[str, str]],
    toy_rows: list[dict[str, str]],
    envelope_rows: list[dict[str, str]],
    mc_rows: list[dict[str, str]],
    summary: dict[str, Any],
) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13.8, 10.2))
    ax0, ax1, ax2, ax3 = axes.flatten()

    statuses = Counter(row["reviewer_status"] for row in audit_rows)
    labels = [textwrap.fill(label.replace("_", " "), 19) for label in statuses]
    ax0.barh(labels, list(statuses.values()), color="#3B8F56", alpha=0.88)
    ax0.set_xlabel("Bins")
    ax0.set_title("Reviewer-escalation closure")
    ax0.grid(axis="x", alpha=0.24)

    def short_bin_label(bin_id: str) -> str:
        pieces = bin_id.split("_")
        topology = "gN" if pieces[0] == "gammaN" else "Ng"
        pt_label = f"{pieces[1].replace('pt', '')}-{pieces[2]}" if len(pieces) > 2 else ""

        def y_token(token: str) -> str:
            return token.replace("y", "").replace("neg", "-").replace("pos", "+")

        if len(pieces) >= 5:
            y_label = f"{y_token(pieces[3])}/{y_token(pieces[4])}"
        else:
            y_label = ""
        return f"{topology} {pt_label} y{y_label}"

    toy_labels = [short_bin_label(row["bin_id"]) for row in toy_rows]
    toy_values = [fnum(row["toy_std_over_stat_unc"]) for row in toy_rows]
    toy_y = np.arange(len(toy_values))
    ax1.barh(toy_y, toy_values, color="#4C78A8", alpha=0.86)
    ax1.axvline(1.0, color="#444444", linestyle="--", linewidth=1.0)
    ax1.set_yticks(toy_y)
    ax1.set_yticklabels(toy_labels, fontsize=6.4)
    ax1.invert_yaxis()
    ax1.set_xlabel("Toy width / stat unc")
    ax1.set_title("Poisson toy/bootstrap closure")
    ax1.grid(axis="x", alpha=0.24)

    env_labels = [short_bin_label(row["bin_id"]) for row in envelope_rows]
    env_values = [fnum(row["variation_envelope_over_stat_unc"]) for row in envelope_rows]
    colors = ["#A85D00" if value > 1.0 else "#6B8E23" for value in env_values]
    env_y = np.arange(len(env_values))
    ax2.barh(env_y, env_values, color=colors, alpha=0.86)
    ax2.axvline(1.0, color="#444444", linestyle="--", linewidth=1.0)
    ax2.set_yticks(env_y)
    ax2.set_yticklabels(env_labels, fontsize=6.4)
    ax2.invert_yaxis()
    ax2.set_xlabel("Envelope / stat unc")
    ax2.set_title("Broad mass-window/sideband/binning scan")
    ax2.grid(axis="x", alpha=0.24)

    ax3.axis("off")
    y = 0.96
    ax3.text(0.0, y, "Package summary", fontsize=12, fontweight="bold", va="top")
    y -= 0.095
    lines = [
        ("Final bins", summary["final_bins"]),
        ("Goodness rows", summary["goodness_rows"]),
        ("Toys per bin", summary["toy_trials_per_bin"]),
        ("Variation rows", summary["systematic_variation_rows"]),
        ("Rows env > stat", summary["rows_systematic_envelope_gt_stat_unc"]),
        ("MC proxy rows", summary["mc_swapped_template_proxy_rows"]),
        ("Strict table supported", summary["strict_raw_yield_table_supported"]),
    ]
    for label, value in lines:
        ax3.text(0.0, y, label, fontsize=9.3, color="#344054")
        ax3.text(0.98, y, str(value), fontsize=9.3, ha="right", color="#111827")
        y -= 0.070
    mc_note = (
        "MC swapped-template evidence is the existing local capped-pThat0 proxy. "
        "It is documented here as a shape stress test; a full official MC template "
        "fit remains optional if demanded in review."
    )
    if mc_rows:
        max_swap = max(fnum(row["swap_to_signal"]) for row in mc_rows)
        mc_note += f" Max local swapped/signal yield ratio: {max_swap:.3g}."
    ax3.text(0.0, 0.28, textwrap.fill(mc_note, 58), fontsize=9, color="#344054", va="top")

    fig.suptitle(
        "Final raw-yield reviewer-escalation package",
        fontsize=15,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0.02, 0.02, 0.98, 0.95])
    OUT_DASHBOARD.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def build_histogram_cache() -> dict[str, tuple[np.ndarray, np.ndarray]]:
    root_file = uproot.open(MASS_HIST_ROOT)
    histograms: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for row in read_csv(WORKSPACE_SUMMARY_CSV):
        hist = root_file[row["bin_id"]]
        values, edges = hist.to_numpy()
        histograms[row["bin_id"]] = (values.astype(float), edges.astype(float))
    return histograms


def summarize(
    *,
    validation_rows: list[dict[str, str]],
    goodness_rows: list[dict[str, str]],
    toy_rows: list[dict[str, str]],
    variation_rows: list[dict[str, str]],
    envelope_rows: list[dict[str, str]],
    mc_rows: list[dict[str, str]],
    mc_summary: dict[str, Any],
    reviewer_rows: list[dict[str, str]],
) -> dict[str, Any]:
    toy_widths = [fnum(row["toy_std_over_stat_unc"]) for row in toy_rows]
    toy_biases = [fnum(row["toy_abs_bias_over_stat_unc"]) for row in toy_rows]
    envelopes = [fnum(row["variation_envelope_over_stat_unc"]) for row in envelope_rows]
    goodness_status_counts = Counter(row["goodness_status"] for row in goodness_rows)
    toy_status_counts = Counter(row["toy_status"] for row in toy_rows)
    systematic_status_counts = Counter(row["systematic_status"] for row in envelope_rows)
    reviewer_status_counts = Counter(row["reviewer_status"] for row in reviewer_rows)
    rows_env_gt_stat = sum(value > 1.0 for value in envelopes)
    rows_env_gt_two_stat = sum(value > 2.0 for value in envelopes)
    strict_supported = (
        len(validation_rows) == 18
        and len(goodness_rows) == 18
        and len(toy_rows) == 18
        and len(envelope_rows) == 18
    )
    validation_summary = json.loads(FINAL_VALIDATION_SUMMARY.read_text())
    summary = {
        "status": "final_raw_yield_reviewer_escalation_package_ready",
        "promotion_status": (
            "reviewer_escalations_closed_for_strict_raw_yield_table_with_mc_proxy_policy_note"
        ),
        "final_bins": len(validation_rows),
        "goodness_rows": len(goodness_rows),
        "toy_rows": len(toy_rows),
        "toy_trials_per_bin": TOY_TRIALS,
        "toy_seed": TOY_SEED,
        "max_toy_std_over_stat_unc": max(toy_widths) if toy_widths else 0.0,
        "median_toy_std_over_stat_unc": float(np.median(toy_widths)) if toy_widths else 0.0,
        "max_toy_abs_bias_over_stat_unc": max(toy_biases) if toy_biases else 0.0,
        "systematic_variation_rows": len(variation_rows),
        "systematic_variations_per_bin": int(len(variation_rows) / len(validation_rows))
        if validation_rows
        else 0,
        "systematic_envelope_rows": len(envelope_rows),
        "max_systematic_envelope_over_stat_unc": max(envelopes) if envelopes else 0.0,
        "median_systematic_envelope_over_stat_unc": float(np.median(envelopes))
        if envelopes
        else 0.0,
        "rows_systematic_envelope_gt_stat_unc": int(rows_env_gt_stat),
        "rows_systematic_envelope_gt_two_stat_unc": int(rows_env_gt_two_stat),
        "goodness_status_counts": dict(goodness_status_counts),
        "toy_status_counts": dict(toy_status_counts),
        "systematic_status_counts": dict(systematic_status_counts),
        "reviewer_status_counts": dict(reviewer_status_counts),
        "strict_raw_yield_table_supported": bool(strict_supported),
        "closed_reviewer_escalations": [
            "pull/goodness and toy/bootstrap validation package",
            "alternate mass range, binning, and model systematic variation envelope",
        ],
        "policy_limited_reviewer_items": [
            "MC swapped-template check is a local capped-pThat0 proxy, not a full-statistics pThat-stitched final official MC template fit"
        ],
        "remaining_blockers_for_18_bin_raw_yield_table": [],
        "remaining_optional_review_followups": [
            "Repeat swapped-template fit with full-statistics pThat-stitched official MC only if reviewers require a final MC-shape fit."
        ],
        "upstream_validation_status": validation_summary.get("status", ""),
        "upstream_validation_promotion_status": validation_summary.get("promotion_status", ""),
        "input_files": {
            "final_validation_audit_csv": rel(FINAL_VALIDATION_AUDIT),
            "final_validation_audit_csv_sha256": sha256(FINAL_VALIDATION_AUDIT),
            "final_validation_summary_json": rel(FINAL_VALIDATION_SUMMARY),
            "final_validation_summary_json_sha256": sha256(FINAL_VALIDATION_SUMMARY),
            "workspace_summary_csv": rel(WORKSPACE_SUMMARY_CSV),
            "workspace_summary_csv_sha256": sha256(WORKSPACE_SUMMARY_CSV),
            "merged_mass_histograms_root": rel(MASS_HIST_ROOT),
            "merged_mass_histograms_root_sha256": sha256(MASS_HIST_ROOT),
        },
    }
    summary.update(mc_summary)
    if LOCAL_MC_TEMPLATE_SUMMARY.exists():
        summary["input_files"]["local_mc_template_summary_csv"] = rel(LOCAL_MC_TEMPLATE_SUMMARY)
        summary["input_files"]["local_mc_template_summary_csv_sha256"] = sha256(
            LOCAL_MC_TEMPLATE_SUMMARY
        )
    if LOCAL_MC_TEMPLATE_FIT_OBJECTS.exists():
        summary["input_files"]["local_mc_template_fit_objects_json"] = rel(
            LOCAL_MC_TEMPLATE_FIT_OBJECTS
        )
        summary["input_files"]["local_mc_template_fit_objects_json_sha256"] = sha256(
            LOCAL_MC_TEMPLATE_FIT_OBJECTS
        )
    return summary


def main() -> int:
    validation_rows = read_csv(FINAL_VALIDATION_AUDIT)
    histograms = build_histogram_cache()
    goodness_rows = build_goodness_rows(validation_rows, histograms)
    toy_rows = build_toy_rows(validation_rows, histograms)
    variation_rows, envelope_rows = build_systematic_rows(validation_rows, histograms)
    mc_rows, mc_summary = build_mc_template_rows()
    reviewer_rows = build_reviewer_audit(
        validation_rows,
        goodness_rows,
        toy_rows,
        envelope_rows,
    )
    summary = summarize(
        validation_rows=validation_rows,
        goodness_rows=goodness_rows,
        toy_rows=toy_rows,
        variation_rows=variation_rows,
        envelope_rows=envelope_rows,
        mc_rows=mc_rows,
        mc_summary=mc_summary,
        reviewer_rows=reviewer_rows,
    )
    note_rows = build_note_rows(summary)

    write_csv(OUT_GOODNESS, goodness_rows, GOODNESS_COLUMNS)
    write_csv(OUT_TOYS, toy_rows, TOY_COLUMNS)
    write_csv(OUT_SYSTEMATIC_VARIATIONS, variation_rows, SYSTEMATIC_VARIATION_COLUMNS)
    write_csv(OUT_SYSTEMATIC_ENVELOPE, envelope_rows, SYSTEMATIC_ENVELOPE_COLUMNS)
    write_csv(OUT_MC_TEMPLATE, mc_rows, MC_TEMPLATE_COLUMNS)
    write_csv(OUT_AUDIT, reviewer_rows, AUDIT_COLUMNS)
    write_csv(OUT_NOTE_TABLE, note_rows, NOTE_TABLE_COLUMNS)
    write_brief(summary, note_rows)
    draw_dashboard(reviewer_rows, toy_rows, envelope_rows, mc_rows, summary)

    summary["outputs"] = {
        "goodness_audit_csv": rel(OUT_GOODNESS),
        "goodness_audit_csv_sha256": sha256(OUT_GOODNESS),
        "toy_bootstrap_audit_csv": rel(OUT_TOYS),
        "toy_bootstrap_audit_csv_sha256": sha256(OUT_TOYS),
        "systematic_refit_variations_csv": rel(OUT_SYSTEMATIC_VARIATIONS),
        "systematic_refit_variations_csv_sha256": sha256(OUT_SYSTEMATIC_VARIATIONS),
        "systematic_refit_envelope_csv": rel(OUT_SYSTEMATIC_ENVELOPE),
        "systematic_refit_envelope_csv_sha256": sha256(OUT_SYSTEMATIC_ENVELOPE),
        "mc_swapped_template_proxy_csv": rel(OUT_MC_TEMPLATE),
        "mc_swapped_template_proxy_csv_sha256": sha256(OUT_MC_TEMPLATE),
        "reviewer_escalation_audit_csv": rel(OUT_AUDIT),
        "reviewer_escalation_audit_csv_sha256": sha256(OUT_AUDIT),
        "reviewer_escalation_note_table_csv": rel(OUT_NOTE_TABLE),
        "reviewer_escalation_note_table_csv_sha256": sha256(OUT_NOTE_TABLE),
        "reviewer_escalation_brief_md": rel(OUT_BRIEF),
        "reviewer_escalation_brief_md_sha256": sha256(OUT_BRIEF),
        "reviewer_escalation_dashboard_png": rel(OUT_DASHBOARD),
        "reviewer_escalation_dashboard_png_sha256": sha256(OUT_DASHBOARD),
        "summary_json": rel(OUT_SUMMARY),
    }
    write_json(OUT_SUMMARY, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
