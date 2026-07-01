#!/usr/bin/env python3
"""Make a combined UPC-only high-pT D0 mass peak diagnostic plot.

This combines the high-pT final UPC topology bins:

- Xn0n / gammaN, 5 < pT < 12 GeV, |y| < 2
- 0nXn / Ngamma, 5 < pT < 12 GeV, |y| < 2

The output is deliberately diagnostic. It demonstrates that a D0 peak is visible
after the UPC topology selections, but it is not a promoted final raw-yield input.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import os
import sys
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


LOCAL_DIAGNOSTIC_SCRIPT = WORKDIR / "scripts" / "build_local_d0_skim_topology_raw_yield_diagnostic.py"
RAW_YIELD_VALIDATION_SCRIPT = WORKDIR / "scripts" / "build_raw_yield_diagnostic_validation_sidecar.py"
OUT_DIR = WORKDIR / "plots" / "d0_peak_plots"
NOTE_DIR = WORKDIR / "output" / "analysis_note"

OUT_PNG = OUT_DIR / "d0_peak_upc_highpt_combined.png"
OUT_PDF = OUT_DIR / "d0_peak_upc_highpt_combined.pdf"
OUT_CSV = NOTE_DIR / "upc_highpt_d0_mass_peak_diagnostic.csv"
OUT_JSON = NOTE_DIR / "upc_highpt_d0_mass_peak_diagnostic_summary.json"

PROMOTION_STATUS = "diagnostic_only_upc_highpt_d0_peak_not_final_raw_yield"
TOY_TRIALS = int(os.environ.get("RAW_YIELD_UPC_HIGHPT_DIAGNOSTIC_TOYS", "80"))

SUMMARY_COLUMNS = [
    "selection_label",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "hf_side",
    "hf_threshold_GeV",
    "trigger_branch",
    "source_candidates_before_hf_threshold",
    "selected_candidates",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_module(path: Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {rel(path)}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def finite_float(value: Any) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return math.nan
    return out if math.isfinite(out) else math.nan


def round_or_none(value: Any, digits: int = 8) -> float | None:
    out = finite_float(value)
    if not math.isfinite(out):
        return None
    return round(out, digits)


def to_float_or_none(value: Any) -> float | None:
    out = finite_float(value)
    return out if math.isfinite(out) else None


def validation_row_to_summary(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "toy_trials_requested": int(row["toy_trials_requested"]),
        "toy_trials_converged": int(row["toy_trials_converged"]),
        "toy_convergence_fraction": to_float_or_none(row["toy_convergence_fraction"]),
        "model_spread_abs": to_float_or_none(row["model_spread_abs"]),
        "model_spread_rel": to_float_or_none(row["model_spread_rel"]),
        "observed_pull_mean": to_float_or_none(row["observed_pull_mean"]),
        "observed_pull_rms": to_float_or_none(row["observed_pull_rms"]),
        "observed_pull_max_abs": to_float_or_none(row["observed_pull_max_abs"]),
        "observed_pull_outlier_fraction_abs_gt_2": to_float_or_none(
            row["observed_pull_outlier_fraction_abs_gt_2"]
        ),
        "toy_yield_mean": to_float_or_none(row["toy_yield_mean"]),
        "toy_yield_std": to_float_or_none(row["toy_yield_std"]),
        "toy_yield_bias": to_float_or_none(row["toy_yield_bias"]),
        "toy_yield_bias_over_nominal_unc": to_float_or_none(
            row["toy_yield_bias_over_nominal_unc"]
        ),
        "toy_yield_std_over_nominal_unc": to_float_or_none(
            row["toy_yield_std_over_nominal_unc"]
        ),
        "toy_pull_mean": to_float_or_none(row["toy_pull_mean"]),
        "toy_pull_width": to_float_or_none(row["toy_pull_width"]),
        "diagnostic_flags": row["diagnostic_flags"],
        "validation_status": row["validation_status"],
    }


def variant_summary(fit: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for variant in fit["variants"]:
        rows.append(
            {
                "variant": variant["variant"],
                "background": variant["background"],
                "include_swap": bool(variant["include_swap"]),
                "fit_status": variant["fit_status"],
                "signal_yield": round_or_none(variant.get("signal_yield"), 6),
                "signal_yield_stat_unc": round_or_none(
                    variant.get("signal_yield_uncertainty"), 6
                ),
                "signal_mean_GeV": round_or_none(variant.get("mu_GeV"), 8),
                "chi2_ndof": round_or_none(variant.get("chi2_ndof"), 6),
                "p_value": round_or_none(variant.get("p_value"), 8),
            }
        )
    return rows


def target_configs(local_diag) -> list[dict[str, Any]]:
    configs = []
    for config in local_diag.bin_rows_from_stack():
        if (
            float(config["pt_low"]) >= 5.0
            and float(config["pt_high"]) <= 12.0
            and float(config["y_low"]) >= -2.0
            and float(config["y_high"]) <= 2.0
            and str(config["photon_direction_label"]) in {"gammaN", "Ngamma"}
        ):
            configs.append(config)
    configs.sort(
        key=lambda item: (
            str(item["photon_direction_label"]),
            float(item["pt_low"]),
            float(item["y_low"]),
        )
    )
    if len(configs) != 16:
        raise ValueError(f"expected sixteen UPC high-pT configs, found {len(configs)}")
    return configs


def build_combined_masses(local_diag, candidates: dict[str, np.ndarray]):
    rows: list[dict[str, Any]] = []
    mass_arrays: list[np.ndarray] = []
    for config in target_configs(local_diag):
        base, selected = local_diag.candidate_masks(candidates, config)
        masses = candidates["Dmass"][selected]
        mass_arrays.append(masses)
        rows.append(
            {
                "selection_label": f"{config['topology']} / {config['photon_direction_label']}",
                "topology": config["topology"],
                "photon_direction_label": config["photon_direction_label"],
                "pt_range_GeV": config["pt_range_GeV"],
                "y_range": config["y_range"],
                "hf_side": config["hf_side"],
                "hf_threshold_GeV": config["hf_threshold_GeV"],
                "trigger_branch": config["trigger_branch"],
                "source_candidates_before_hf_threshold": int(np.count_nonzero(base)),
                "selected_candidates": int(np.count_nonzero(selected)),
            }
        )
    return np.concatenate(mass_arrays), rows


def make_plot(rawfit, fit: dict[str, Any], component_rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    centers = np.asarray(fit["centers"], dtype=float)
    counts = np.asarray(fit["counts"], dtype=float)
    nominal = fit["nominal"]
    model = np.asarray(nominal["model_counts"], dtype=float)
    signal = np.asarray(nominal["signal_counts"], dtype=float)
    swapped = np.asarray(nominal["swapped_counts"], dtype=float)
    background = np.asarray(nominal["background_counts"], dtype=float)
    bin_width = float(centers[1] - centers[0])

    fig, (ax, pull_ax) = plt.subplots(
        2,
        1,
        figsize=(8.2, 7.0),
        sharex=True,
        gridspec_kw={"height_ratios": [3.3, 1.0], "hspace": 0.05},
    )

    yerr = np.sqrt(np.maximum(counts, 1.0))
    ax.errorbar(
        centers,
        counts,
        yerr=yerr,
        fmt="o",
        ms=4,
        color="#1f2933",
        ecolor="#1f2933",
        elinewidth=1,
        capsize=1.5,
        label="UPC-selected data",
    )
    ax.step(centers, model, where="mid", color="#005ea8", linewidth=2.0, label="fit")
    ax.step(centers, background, where="mid", color="#8c6d1f", linewidth=1.8, linestyle="--", label="background")
    ax.step(centers, signal, where="mid", color="#c43c39", linewidth=1.8, label="D0 signal")
    if np.sum(swapped) > 0:
        ax.step(centers, swapped, where="mid", color="#5b7f2a", linewidth=1.5, linestyle=":", label="swapped fallback")

    peak = summary["fit"]["signal_mean_GeV"]
    if peak is not None:
        ax.axvline(float(peak), color="#c43c39", linewidth=1.0, alpha=0.65)

    ax.set_ylabel(f"Candidates / {bin_width * 1000:.0f} MeV")
    ax.set_title("High-pT D0 Peak in UPC-Selected Events", fontsize=15, fontweight="bold", pad=30)
    ax.text(
        0.02,
        0.96,
        "\n".join(
            [
                "Xn0n + 0nXn, 5 < pT < 12 GeV, |y| < 2",
                f"selected candidates: {summary['combined_selected_candidates']}",
                f"diagnostic yield: {summary['fit']['signal_yield']:.1f} ± {summary['fit']['signal_yield_stat_unc']:.1f}",
                f"mean: {summary['fit']['signal_mean_GeV']:.5f} GeV",
                f"chi2/ndof: {summary['fit']['chi2_ndof']:.3f}",
            ]
        ),
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=9.5,
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "edgecolor": "#d0d7de", "alpha": 0.92},
    )
    gamma_n = sum(
        int(row["selected_candidates"])
        for row in component_rows
        if row["photon_direction_label"] == "gammaN"
    )
    n_gamma = sum(
        int(row["selected_candidates"])
        for row in component_rows
        if row["photon_direction_label"] == "Ngamma"
    )
    pt5_8 = sum(
        int(row["selected_candidates"])
        for row in component_rows
        if row["pt_range_GeV"] == "5-8"
    )
    pt8_12 = sum(
        int(row["selected_candidates"])
        for row in component_rows
        if row["pt_range_GeV"] == "8-12"
    )
    component_text = "\n".join(
        [
            f"Xn0n/gammaN: {gamma_n} candidates",
            f"0nXn/Ngamma: {n_gamma} candidates",
            f"5 < pT < 8: {pt5_8} candidates",
            f"8 < pT < 12: {pt8_12} candidates",
        ]
    )
    ax.text(
        0.98,
        0.96,
        component_text,
        transform=ax.transAxes,
        va="top",
        ha="right",
        fontsize=9,
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "edgecolor": "#d0d7de", "alpha": 0.92},
    )
    ax.legend(
        frameon=False,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.005),
        ncol=4,
        fontsize=8.5,
        borderaxespad=0.0,
    )
    ax.grid(axis="y", alpha=0.22)

    pulls = (counts - model) / yerr
    pull_ax.axhline(0, color="#1f2933", linewidth=1.0)
    pull_ax.axhspan(-2, 2, color="#d8e7f3", alpha=0.45)
    pull_ax.bar(centers, pulls, width=bin_width * 0.9, color="#6b7280", edgecolor="none")
    pull_ax.set_xlabel(r"$m_{K\pi}$ (GeV/$c^2$)")
    pull_ax.set_ylabel("pull")
    pull_ax.set_ylim(-4.2, 4.2)
    pull_ax.grid(axis="y", alpha=0.22)

    fig.text(
        0.01,
        0.01,
        "Diagnostic only: local D0 skim, high-pT UPC topology masks, fallback swapped component. Not a final raw-yield input.",
        fontsize=8,
        color="#4b5563",
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT_PNG, dpi=200)
    fig.savefig(OUT_PDF)
    plt.close(fig)


def main() -> int:
    local_diag = load_module(LOCAL_DIAGNOSTIC_SCRIPT, "local_upc_topology_diag")
    validation = load_module(RAW_YIELD_VALIDATION_SCRIPT, "raw_yield_validation_sidecar")
    rawfit = local_diag.load_rawfit_module()
    candidates, tree_entries = local_diag.flatten_candidates()
    masses, component_rows = build_combined_masses(local_diag, candidates)
    fit = local_diag.fit_bin_fast(rawfit, masses)
    fit_row = {
        "kinematic_bin": "upc_highpt_combined",
        "selected_candidates": int(len(masses)),
        "fit_range_candidates": int(len(masses)),
        "fit": fit,
    }
    status = rawfit.fit_status(fit_row)
    cautions = rawfit.parameter_cautions(fit_row)
    fit_row["smoke_status"] = status
    validation_row = validation.build_row(fit_row, TOY_TRIALS)
    nominal = fit["nominal"]
    signal_yield = finite_float(nominal.get("signal_yield"))
    signal_unc = finite_float(nominal.get("signal_yield_uncertainty"))
    rel_unc = signal_unc / signal_yield if signal_yield > 0 and math.isfinite(signal_unc) else math.nan
    summary = {
        "accepted_scope_requested": (
            "Combined UPC-only high-pT D0 mass peak diagnostic; not a final raw-yield "
            "or corrected cross-section input."
        ),
        "source_data_root": rel(local_diag.DATA_ROOT),
        "source_data_root_sha256": sha256(local_diag.DATA_ROOT),
        "source_topology_diagnostic_script": rel(LOCAL_DIAGNOSTIC_SCRIPT),
        "source_topology_diagnostic_script_sha256": sha256(LOCAL_DIAGNOSTIC_SCRIPT),
        "tree_entries": tree_entries,
        "selection": "Xn0n/gammaN plus 0nXn/Ngamma; 5 < Dpt < 12 GeV; -2 < Dy < 2; DpassCutNominal; high-pT trigger; UPC ZDC/gap/HF topology masks",
        "component_rows": component_rows,
        "combined_selected_candidates": int(len(masses)),
        "mass_range_GeV": [rawfit.MASS_LOW, rawfit.MASS_HIGH],
        "mass_bin_width_GeV": rawfit.BIN_WIDTH,
        "fit_status": status,
        "parameter_cautions": cautions,
        "fit_variants": variant_summary(fit),
        "diagnostic_validation": validation_row_to_summary(validation_row),
        "fit": {
            "signal_yield": round_or_none(signal_yield, 6),
            "signal_yield_stat_unc": round_or_none(signal_unc, 6),
            "relative_signal_uncertainty": round_or_none(rel_unc, 6),
            "signal_mean_GeV": round_or_none(nominal.get("mu_GeV"), 8),
            "sigma1_MeV": round_or_none(1000.0 * finite_float(nominal.get("sigma1_GeV")), 6),
            "sigma2_MeV": round_or_none(1000.0 * finite_float(nominal.get("sigma2_GeV")), 6),
            "signal_fraction": round_or_none(nominal.get("frac1"), 6),
            "swapped_yield": round_or_none(nominal.get("swap_yield"), 6),
            "background_yield": round_or_none(nominal.get("background_yield"), 6),
            "chi2": round_or_none(nominal.get("chi2"), 6),
            "ndof": int(nominal.get("ndof", 0)),
            "chi2_ndof": round_or_none(nominal.get("chi2_ndof"), 6),
            "p_value": round_or_none(nominal.get("p_value"), 8),
        },
        "promotion_status": PROMOTION_STATUS,
        "limitation": (
            "Shows a D0 peak in UPC-selected local-skim candidates. Final promotion "
            "still needs accepted canonical input, final MC swapped templates, "
            "RooFit snapshots, pull/toy/bootstrap validation, and systematic refits."
        ),
        "outputs": {
            "png": rel(OUT_PNG),
            "pdf": rel(OUT_PDF),
            "component_csv": rel(OUT_CSV),
            "summary_json": rel(OUT_JSON),
        },
    }
    write_csv(OUT_CSV, component_rows)
    make_plot(rawfit, fit, component_rows, summary)
    summary["outputs"].update(
        {
            "png_sha256": sha256(OUT_PNG),
            "pdf_sha256": sha256(OUT_PDF),
            "component_csv_sha256": sha256(OUT_CSV),
        }
    )
    write_json(OUT_JSON, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
