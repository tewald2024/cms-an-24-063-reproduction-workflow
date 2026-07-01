#!/usr/bin/env python3
"""Build a local topology-binned raw-yield systematic-refit diagnostic.

This scans alternate fit ranges, mass binnings, backgrounds, and swapped-template
toggles using the existing local D0-skim topology selections and SciPy final-style
fit model. It is not a final systematic refit suite or promoted raw-yield input.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_032_036"

LOCAL_RAW_SCRIPT = WORKDIR / "scripts" / "build_local_d0_skim_topology_raw_yield_diagnostic.py"

OUT_CSV = DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_scan.csv"
OUT_SUMMARY = DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_scan_summary.json"
OUT_DASHBOARD = PLOT_DIR / "local_d0_skim_topology_raw_yield_systematic_scan.png"

PROMOTION_STATUS = "diagnostic_only_local_topology_raw_yield_systematic_refit_not_final"

CSV_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "variation_id",
    "variation_group",
    "mass_low_GeV",
    "mass_high_GeV",
    "bin_width_GeV",
    "background_model",
    "include_swapped_fallback",
    "fit_range_candidates",
    "fit_status",
    "signal_yield",
    "signal_yield_uncertainty",
    "nominal_signal_yield",
    "nominal_signal_yield_uncertainty",
    "delta_yield_vs_nominal",
    "relative_delta_vs_nominal",
    "abs_relative_delta_vs_nominal",
    "delta_over_nominal_stat_uncertainty",
    "chi2_ndof",
    "p_value",
    "scan_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

VARIATIONS = [
    {
        "variation_id": "nominal_mass70_200_bin005_exp_swap",
        "variation_group": "nominal_reference",
        "mass_low": 1.70,
        "mass_high": 2.00,
        "bin_width": 0.005,
        "background": "exponential",
        "include_swap": True,
    },
    {
        "variation_id": "low_sideband_tight_mass72_200_bin005_exp_swap",
        "variation_group": "mass_range",
        "mass_low": 1.72,
        "mass_high": 2.00,
        "bin_width": 0.005,
        "background": "exponential",
        "include_swap": True,
    },
    {
        "variation_id": "high_sideband_tight_mass70_198_bin005_exp_swap",
        "variation_group": "mass_range",
        "mass_low": 1.70,
        "mass_high": 1.98,
        "bin_width": 0.005,
        "background": "exponential",
        "include_swap": True,
    },
    {
        "variation_id": "tight_mass72_198_bin005_exp_swap",
        "variation_group": "mass_range",
        "mass_low": 1.72,
        "mass_high": 1.98,
        "bin_width": 0.005,
        "background": "exponential",
        "include_swap": True,
    },
    {
        "variation_id": "coarse_bin010_mass70_200_exp_swap",
        "variation_group": "binning",
        "mass_low": 1.70,
        "mass_high": 2.00,
        "bin_width": 0.010,
        "background": "exponential",
        "include_swap": True,
    },
    {
        "variation_id": "fine_bin004_mass70_200_exp_swap",
        "variation_group": "binning",
        "mass_low": 1.70,
        "mass_high": 2.00,
        "bin_width": 0.004,
        "background": "exponential",
        "include_swap": True,
    },
    {
        "variation_id": "positive_linear_mass70_200_bin005_swap",
        "variation_group": "background_model",
        "mass_low": 1.70,
        "mass_high": 2.00,
        "bin_width": 0.005,
        "background": "positive_linear",
        "include_swap": True,
    },
    {
        "variation_id": "no_swapped_mass70_200_bin005_exp",
        "variation_group": "swapped_component",
        "mass_low": 1.70,
        "mass_high": 2.00,
        "bin_width": 0.005,
        "background": "exponential",
        "include_swap": False,
    },
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def load_local_raw_module():
    spec = importlib.util.spec_from_file_location("local_topology_raw_yield", LOCAL_RAW_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {LOCAL_RAW_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def fmt(value: object, digits: int = 8) -> object:
    if value is None:
        return ""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value
    if not math.isfinite(value):
        return ""
    return f"{value:.{digits}g}"


def fit_variation(local_raw, rawfit, masses: np.ndarray, variation: dict[str, object]) -> dict[str, object]:
    mass_low = float(variation["mass_low"])
    mass_high = float(variation["mass_high"])
    bin_width = float(variation["bin_width"])
    selected = masses[(masses >= mass_low) & (masses <= mass_high)]
    edges = np.arange(mass_low, mass_high + 0.5 * bin_width, bin_width)
    counts, _ = np.histogram(selected, bins=edges)
    centers = 0.5 * (edges[:-1] + edges[1:])
    fit = local_raw.fit_variant_fast(
        rawfit,
        centers,
        counts.astype(float),
        str(variation["variation_id"]),
        str(variation["background"]),
        bool(variation["include_swap"]),
    )
    fit["fit_range_candidates"] = int(len(selected))
    return fit


def scan_status(
    *,
    variation_group: str,
    fit: dict[str, object],
    abs_rel_delta: float,
    delta_over_stat: float,
    fit_range_candidates: int,
) -> str:
    if fit.get("fit_status") != "converged":
        return "fit_not_converged_not_final"
    if variation_group == "nominal_reference":
        return "nominal_reference_not_final"
    if fit_range_candidates < 25:
        return "statistics_limited_variation_not_final"
    if math.isfinite(abs_rel_delta) and abs_rel_delta > 0.50:
        return "large_relative_shift_not_final"
    if math.isfinite(delta_over_stat) and abs(delta_over_stat) > 2.0:
        return "shift_gt_two_stat_unc_not_final"
    return "diagnostic_variation_stable_not_final"


def build_scan() -> tuple[list[dict[str, object]], dict[str, object]]:
    local_raw = load_local_raw_module()
    rawfit = local_raw.load_rawfit_module()
    candidates, tree_entries = local_raw.flatten_candidates()
    rows: list[dict[str, object]] = []
    variation_payload: list[dict[str, object]] = []

    for config in local_raw.bin_rows_from_stack():
        _, selected_mask = local_raw.candidate_masks(candidates, config)
        masses = candidates["Dmass"][selected_mask]
        fits = {str(var["variation_id"]): fit_variation(local_raw, rawfit, masses, var) for var in VARIATIONS}
        nominal = fits["nominal_mass70_200_bin005_exp_swap"]
        nominal_yield = local_raw.finite_float(nominal.get("signal_yield"))
        nominal_unc = local_raw.finite_float(nominal.get("signal_yield_uncertainty"))

        bin_payload: dict[str, object] = {
            "bin_id": config["bin_id"],
            "topology": config["topology"],
            "photon_direction_label": config["photon_direction_label"],
            "selected_candidates": int(len(masses)),
            "variations": {},
        }
        for variation in VARIATIONS:
            variation_id = str(variation["variation_id"])
            fit = fits[variation_id]
            signal_yield = local_raw.finite_float(fit.get("signal_yield"))
            signal_unc = local_raw.finite_float(fit.get("signal_yield_uncertainty"))
            delta = signal_yield - nominal_yield if math.isfinite(signal_yield) and math.isfinite(nominal_yield) else math.nan
            rel_delta = delta / nominal_yield if nominal_yield > 0 and math.isfinite(delta) else math.nan
            abs_rel_delta = abs(rel_delta) if math.isfinite(rel_delta) else math.nan
            delta_over_stat = delta / nominal_unc if nominal_unc > 0 and math.isfinite(delta) else math.nan
            fit_range_candidates = int(fit.get("fit_range_candidates") or 0)
            status = scan_status(
                variation_group=str(variation["variation_group"]),
                fit=fit,
                abs_rel_delta=abs_rel_delta,
                delta_over_stat=delta_over_stat,
                fit_range_candidates=fit_range_candidates,
            )
            row = {
                "bin_id": config["bin_id"],
                "topology": config["topology"],
                "photon_direction_label": config["photon_direction_label"],
                "pt_range_GeV": config["pt_range_GeV"],
                "y_range": config["y_range"],
                "variation_id": variation_id,
                "variation_group": variation["variation_group"],
                "mass_low_GeV": fmt(variation["mass_low"]),
                "mass_high_GeV": fmt(variation["mass_high"]),
                "bin_width_GeV": fmt(variation["bin_width"]),
                "background_model": variation["background"],
                "include_swapped_fallback": str(bool(variation["include_swap"])).lower(),
                "fit_range_candidates": fit_range_candidates,
                "fit_status": fit.get("fit_status", ""),
                "signal_yield": fmt(signal_yield),
                "signal_yield_uncertainty": fmt(signal_unc),
                "nominal_signal_yield": fmt(nominal_yield),
                "nominal_signal_yield_uncertainty": fmt(nominal_unc),
                "delta_yield_vs_nominal": fmt(delta),
                "relative_delta_vs_nominal": fmt(rel_delta),
                "abs_relative_delta_vs_nominal": fmt(abs_rel_delta),
                "delta_over_nominal_stat_uncertainty": fmt(delta_over_stat),
                "chi2_ndof": fmt(local_raw.finite_float(fit.get("chi2_ndof"))),
                "p_value": fmt(local_raw.finite_float(fit.get("p_value"))),
                "scan_status": status,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Local D0-skim SciPy/fallback-template variation scan only; final canonical "
                    "RooFit systematic refits, accepted MC swapped templates, and correction-stack "
                    "promotion remain missing."
                ),
                "next_action": (
                    "Run the same variation grid on accepted canonical inputs with final RooFit "
                    "workspaces and MC swapped templates, then promote a bin-level systematic table."
                ),
            }
            rows.append(row)
            bin_payload["variations"][variation_id] = {
                "fit_status": fit.get("fit_status", ""),
                "scan_status": status,
                "fit_range_candidates": fit_range_candidates,
                "signal_yield": signal_yield if math.isfinite(signal_yield) else None,
                "signal_yield_uncertainty": signal_unc if math.isfinite(signal_unc) else None,
                "relative_delta_vs_nominal": rel_delta if math.isfinite(rel_delta) else None,
                "delta_over_nominal_stat_uncertainty": (
                    delta_over_stat if math.isfinite(delta_over_stat) else None
                ),
                "chi2_ndof": local_raw.finite_float(fit.get("chi2_ndof")),
                "p_value": local_raw.finite_float(fit.get("p_value")),
            }
        variation_payload.append(bin_payload)

    summary = build_summary(local_raw, rows, variation_payload, tree_entries)
    return rows, summary


def float_from_row(row: dict[str, object], key: str) -> float:
    try:
        return float(row[key])
    except (TypeError, ValueError):
        return math.nan


def build_summary(
    local_raw,
    rows: list[dict[str, object]],
    variation_payload: list[dict[str, object]],
    tree_entries: int,
) -> dict[str, object]:
    non_nominal = [row for row in rows if row["variation_group"] != "nominal_reference"]
    abs_rels = [float_from_row(row, "abs_relative_delta_vs_nominal") for row in non_nominal]
    abs_rels = [value for value in abs_rels if math.isfinite(value)]
    delta_over_stats = [
        abs(float_from_row(row, "delta_over_nominal_stat_uncertainty")) for row in non_nominal
    ]
    delta_over_stats = [value for value in delta_over_stats if math.isfinite(value)]
    status_counts: dict[str, int] = {}
    for row in rows:
        status_counts[str(row["scan_status"])] = status_counts.get(str(row["scan_status"]), 0) + 1

    bins_all_converged = 0
    max_abs_rel_by_bin: dict[str, float] = {}
    for payload in variation_payload:
        values = payload["variations"].values()
        if all(item["fit_status"] == "converged" for item in values):
            bins_all_converged += 1
        bin_abs = [
            abs(float(item["relative_delta_vs_nominal"]))
            for key, item in payload["variations"].items()
            if key != "nominal_mass70_200_bin005_exp_swap"
            and item["relative_delta_vs_nominal"] is not None
        ]
        max_abs_rel_by_bin[str(payload["bin_id"])] = max(bin_abs) if bin_abs else math.nan

    summary = {
        "accepted_scope_requested": (
            "Local D0-skim topology-binned raw-yield systematic-refit diagnostic over the "
            "18 final correction-stack bins; not a final systematic refit suite, RooFit "
            "workspace package, or promoted raw-yield input."
        ),
        "csv": rel(OUT_CSV),
        "summary_json": rel(OUT_SUMMARY),
        "dashboard_png": rel(OUT_DASHBOARD),
        "source_local_topology_script": rel(LOCAL_RAW_SCRIPT),
        "source_data_root": rel(local_raw.DATA_ROOT),
        "source_final_stack": rel(local_raw.FINAL_STACK),
        "source_rawfit_script": rel(local_raw.RAWFIT_SCRIPT),
        "source_local_topology_script_sha256": sha256(LOCAL_RAW_SCRIPT),
        "source_data_root_sha256": sha256(local_raw.DATA_ROOT),
        "source_final_stack_sha256": sha256(local_raw.FINAL_STACK),
        "source_rawfit_script_sha256": sha256(local_raw.RAWFIT_SCRIPT),
        "data_tree_entries": tree_entries,
        "bin_rows": len(variation_payload),
        "variation_definitions": len(VARIATIONS),
        "variation_rows": len(rows),
        "non_nominal_variation_rows": len(non_nominal),
        "converged_variation_rows": sum(row["fit_status"] == "converged" for row in rows),
        "failed_variation_rows": sum(row["fit_status"] != "converged" for row in rows),
        "bins_with_all_variations_converged": bins_all_converged,
        "statistics_limited_variation_rows": status_counts.get("statistics_limited_variation_not_final", 0),
        "large_relative_shift_rows": status_counts.get("large_relative_shift_not_final", 0),
        "shift_gt_two_stat_unc_rows": status_counts.get("shift_gt_two_stat_unc_not_final", 0),
        "stable_variation_rows": status_counts.get("diagnostic_variation_stable_not_final", 0),
        "nominal_reference_rows": status_counts.get("nominal_reference_not_final", 0),
        "rows_abs_relative_shift_gt_50pct": sum(value > 0.50 for value in abs_rels),
        "rows_shift_gt_nominal_stat_unc": sum(value > 1.0 for value in delta_over_stats),
        "rows_shift_gt_two_nominal_stat_unc": sum(value > 2.0 for value in delta_over_stats),
        "max_abs_relative_shift_non_nominal": max(abs_rels) if abs_rels else None,
        "median_abs_relative_shift_non_nominal": float(np.median(abs_rels)) if abs_rels else None,
        "max_abs_delta_over_nominal_stat_uncertainty": max(delta_over_stats) if delta_over_stats else None,
        "scan_status_counts": dict(sorted(status_counts.items())),
        "max_abs_relative_shift_by_bin": {
            key: (value if math.isfinite(value) else None) for key, value in sorted(max_abs_rel_by_bin.items())
        },
        "variations": VARIATIONS,
        "bins": variation_payload,
        "promoted_final_systematic_rows": 0,
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": [
            "accepted canonical full forest or final skim for raw-yield extraction",
            "RooFit-compatible saved workspaces and fit snapshots",
            "accepted MC-derived swapped-component templates",
            "final pull/goodness and toy/bootstrap validation package",
            "approved systematic-refit grid on canonical inputs",
            "promoted bin-by-bin raw-yield systematic uncertainty table",
        ],
    }
    return summary


def make_dashboard(summary: dict[str, object], rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    non_nominal = [row for row in rows if row["variation_group"] != "nominal_reference"]
    bin_ids = sorted({str(row["bin_id"]) for row in non_nominal})
    variation_ids = [str(var["variation_id"]) for var in VARIATIONS if var["variation_group"] != "nominal_reference"]
    heat = np.full((len(bin_ids), len(variation_ids)), np.nan)
    row_lookup = {(str(row["bin_id"]), str(row["variation_id"])): row for row in non_nominal}
    for i, bin_id in enumerate(bin_ids):
        for j, variation_id in enumerate(variation_ids):
            heat[i, j] = float_from_row(row_lookup[(bin_id, variation_id)], "abs_relative_delta_vs_nominal")

    fig = plt.figure(figsize=(16, 10), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.6, 1.0])
    ax_heat = fig.add_subplot(gs[:, 0])
    ax_bar = fig.add_subplot(gs[0, 1])
    ax_text = fig.add_subplot(gs[1, 1])

    shown = np.nan_to_num(heat, nan=0.0, posinf=0.0, neginf=0.0)
    im = ax_heat.imshow(np.clip(shown, 0.0, 1.0), aspect="auto", cmap="magma", vmin=0.0, vmax=1.0)
    ax_heat.set_title("Absolute yield shift vs nominal local fit")
    ax_heat.set_yticks(np.arange(len(bin_ids)), [item.replace("_", "\n", 2) for item in bin_ids], fontsize=7)
    ax_heat.set_xticks(
        np.arange(len(variation_ids)),
        [item.replace("_", "\n") for item in variation_ids],
        rotation=55,
        ha="right",
        fontsize=7,
    )
    for i in range(len(bin_ids)):
        for j in range(len(variation_ids)):
            value = heat[i, j]
            label = "" if not math.isfinite(value) else f"{value:.2f}"
            ax_heat.text(j, i, label, ha="center", va="center", color="white", fontsize=6)
    cbar = fig.colorbar(im, ax=ax_heat, shrink=0.82)
    cbar.set_label("|delta yield| / nominal yield, clipped at 1")

    by_variation = []
    for variation_id in variation_ids:
        vals = [
            float_from_row(row_lookup[(bin_id, variation_id)], "abs_relative_delta_vs_nominal")
            for bin_id in bin_ids
        ]
        vals = [value for value in vals if math.isfinite(value)]
        by_variation.append(max(vals) if vals else 0.0)
    ax_bar.barh(np.arange(len(variation_ids)), by_variation, color="#4f7b9f", edgecolor="#222222")
    ax_bar.set_yticks(np.arange(len(variation_ids)), [item.replace("_", " ") for item in variation_ids], fontsize=7)
    ax_bar.invert_yaxis()
    ax_bar.set_xlabel("max abs relative shift")
    ax_bar.set_title("Largest shift by variation")
    ax_bar.grid(axis="x", alpha=0.25)

    ax_text.axis("off")
    text = [
        "Local topology raw-yield variation scan",
        "",
        f"Bins scanned: {summary['bin_rows']}",
        f"Variation definitions: {summary['variation_definitions']}",
        f"Variation rows: {summary['variation_rows']}",
        f"Converged rows: {summary['converged_variation_rows']}",
        f"Failed rows: {summary['failed_variation_rows']}",
        f"Stable non-nominal rows: {summary['stable_variation_rows']}",
        f"Large relative-shift rows: {summary['large_relative_shift_rows']}",
        f"Rows >2 stat shifts: {summary['rows_shift_gt_two_nominal_stat_unc']}",
        "",
        "Interpretation:",
        "- exercises the systematic-refit machinery locally",
        "- uses local D0 skim, SciPy fits, and fallback swap shape",
        "- does not promote raw yields or systematic errors",
        "",
        "Final gate still needs canonical RooFit refits,",
        "MC swapped templates, toys/pulls, and promotion.",
    ]
    ax_text.text(0.02, 0.98, "\n".join(text), va="top", ha="left", fontsize=10, family="monospace")
    fig.suptitle("D0 Local-Skim Raw-Yield Systematic Refit Diagnostic", fontsize=18, fontweight="bold")
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def main() -> None:
    rows, summary = build_scan()
    write_csv(OUT_CSV, rows)
    summary["csv_sha256"] = sha256(OUT_CSV)
    make_dashboard(summary, rows)
    summary["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({key: summary[key] for key in [
        "promotion_status",
        "bin_rows",
        "variation_definitions",
        "variation_rows",
        "converged_variation_rows",
        "failed_variation_rows",
        "stable_variation_rows",
        "large_relative_shift_rows",
        "rows_shift_gt_two_nominal_stat_unc",
        "csv_sha256",
        "dashboard_png_sha256",
    ]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
