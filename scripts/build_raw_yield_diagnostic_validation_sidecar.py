#!/usr/bin/env python3
"""Build a diagnostic raw-yield validation sidecar.

This sidecar is intentionally not a final raw-yield validation package.  It reuses
the reduced-table all-bin fit objects to quantify two local checks that are useful
before the canonical RooFit workflow exists:

* model spread across the already-produced nominal, alternate-background, and
  no-swapped diagnostic fits;
* deterministic nominal-model pseudoexperiments refit with the same bounded
  SciPy model, starting from the nominal solution.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))
sys.path.insert(0, str(WORKDIR / "scripts"))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import least_squares

from run_d0_final_style_raw_yield_smoke_test import SWAP_FALLBACK, chi2_sf, fit_model_counts


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_032_036"

RAW_YIELD_ALL_BIN_SUMMARY = DERIVED_DIR / "d0_final_style_raw_yield_all_bins_diagnostic_summary.csv"
RAW_YIELD_FIT_OBJECTS = DERIVED_DIR / "d0_final_style_raw_yield_all_bins_diagnostic_fit_objects.json"
RAW_YIELD_FIT_QUALITY_SUMMARY = NOTE_DIR / "raw_yield_fit_quality_summary.json"

OUT_CSV = NOTE_DIR / "raw_yield_diagnostic_validation_sidecar.csv"
OUT_SUMMARY = NOTE_DIR / "raw_yield_diagnostic_validation_sidecar_summary.json"
OUT_DASHBOARD = PLOT_DIR / "raw_yield_diagnostic_validation_sidecar_dashboard.png"

PROMOTION_STATUS = "diagnostic_validation_sidecar_not_final_raw_yield"
TOY_TRIALS_PER_BIN = int(os.environ.get("RAW_YIELD_DIAGNOSTIC_TOYS", "40"))
RNG_BASE_SEED = 24063

COLUMNS = [
    "bin_id",
    "fit_range_candidates",
    "smoke_status",
    "nominal_yield",
    "nominal_stat_unc",
    "nominal_relative_stat_unc",
    "alternate_signal_yield",
    "no_swapped_signal_yield",
    "model_spread_abs",
    "model_spread_rel",
    "observed_pull_mean",
    "observed_pull_rms",
    "observed_pull_max_abs",
    "observed_pull_outlier_fraction_abs_gt_2",
    "toy_trials_requested",
    "toy_trials_converged",
    "toy_convergence_fraction",
    "toy_yield_mean",
    "toy_yield_std",
    "toy_yield_bias",
    "toy_yield_bias_over_nominal_unc",
    "toy_yield_std_over_nominal_unc",
    "toy_pull_mean",
    "toy_pull_width",
    "diagnostic_flags",
    "validation_status",
    "promotion_status",
    "next_action",
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text())


def fmt(value: float | int | None, digits: int = 8) -> str:
    if value is None:
        return ""
    numeric = float(value)
    if not math.isfinite(numeric):
        return ""
    return f"{numeric:.{digits}g}"


def nominal_seed(nominal: dict[str, object]) -> np.ndarray:
    sigma1 = float(nominal["sigma1_GeV"])
    sigma2 = float(nominal["sigma2_GeV"])
    return np.asarray(
        [
            float(nominal["signal_yield"]),
            float(nominal["mu_GeV"]),
            sigma1,
            max(sigma2 - sigma1, 0.002),
            float(nominal["frac1"]),
            float(nominal.get("swap_fraction") or 0.0),
            float(nominal["background_yield"]),
            float(nominal["background_slope"]),
        ],
        dtype=float,
    )


def nominal_bounds(total_counts: float) -> tuple[np.ndarray, np.ndarray]:
    max_yield = max(total_counts * 2.5, 20.0)
    lower = np.asarray([0.0, 1.840, 0.004, 0.002, 0.05, 0.0, 0.0, -30.0])
    upper = np.asarray(
        [max_yield, 1.890, 0.025, 0.045, 0.95, SWAP_FALLBACK["max_fraction_of_signal"], max_yield, 30.0]
    )
    return lower, upper


def refit_nominal_from_seed(centers: np.ndarray, counts: np.ndarray, seed: np.ndarray) -> dict[str, object]:
    err = np.sqrt(np.maximum(counts.astype(float), 1.0))
    total = max(float(np.sum(counts)), 1.0)
    lower, upper = nominal_bounds(total)
    start = np.minimum(np.maximum(seed, lower + 1.0e-8), upper - 1.0e-8)

    def residuals(params: np.ndarray) -> np.ndarray:
        model, *_ = fit_model_counts(centers, params, "exponential", True)
        return (model - counts) / err

    result = least_squares(
        residuals,
        start,
        bounds=(lower, upper),
        method="trf",
        loss="linear",
        max_nfev=1500,
    )
    chi2 = float(np.sum(result.fun * result.fun))
    model, signal, swapped, background, parsed = fit_model_counts(centers, result.x, "exponential", True)
    n_params = len(result.x)
    ndof = max(1, len(counts) - n_params)
    cov = None
    try:
        jtj = result.jac.T.dot(result.jac)
        cov = np.linalg.pinv(jtj) * max(1.0, chi2 / ndof)
    except np.linalg.LinAlgError:
        cov = None
    yield_unc = None
    if cov is not None and cov[0][0] >= 0.0:
        yield_unc = float(math.sqrt(cov[0][0]))
    return {
        "fit_status": "converged" if result.success else "optimizer_stopped",
        "signal_yield": parsed["signal_yield"],
        "signal_yield_uncertainty": yield_unc,
        "chi2_ndof": chi2 / ndof,
        "p_value": chi2_sf(chi2, ndof),
        "pulls": (counts - model) / err,
        "model_counts": model,
        "signal_counts": signal,
        "swapped_counts": swapped,
        "background_counts": background,
    }


def finite_std(values: list[float]) -> float | None:
    clean = [value for value in values if math.isfinite(value)]
    if len(clean) < 2:
        return None
    return float(np.std(np.asarray(clean), ddof=1))


def finite_mean(values: list[float]) -> float | None:
    clean = [value for value in values if math.isfinite(value)]
    if not clean:
        return None
    return float(np.mean(np.asarray(clean)))


def validation_flags(
    smoke_status: str,
    model_spread_abs: float,
    nominal_unc: float | None,
    toy_converged: int,
    toy_pull_width: float | None,
    observed_pull_rms: float,
) -> list[str]:
    flags: list[str] = []
    if "statistics_limited" in smoke_status:
        flags.append("statistics_limited_bin")
    if nominal_unc is None or nominal_unc <= 0.0:
        flags.append("nominal_uncertainty_unavailable")
    elif model_spread_abs > nominal_unc:
        flags.append("model_spread_exceeds_nominal_stat_unc")
    if toy_converged < max(10, int(0.75 * TOY_TRIALS_PER_BIN)):
        flags.append("toy_refit_low_convergence")
    if toy_pull_width is not None and (toy_pull_width < 0.5 or toy_pull_width > 1.5):
        flags.append("toy_pull_width_outside_0p5_to_1p5")
    if observed_pull_rms > 1.5:
        flags.append("observed_pull_rms_gt_1p5")
    return flags


def build_row(bin_row: dict[str, object], toy_trials: int) -> dict[str, object]:
    fit = bin_row["fit"]
    assert isinstance(fit, dict)
    nominal = fit["nominal"]
    assert isinstance(nominal, dict)
    variants = fit["variants"]
    assert isinstance(variants, list)
    centers = np.asarray(fit["centers"], dtype=float)
    nominal_model = np.asarray(nominal["model_counts"], dtype=float)
    nominal_yield = float(nominal["signal_yield"])
    nominal_unc_value = nominal.get("signal_yield_uncertainty")
    nominal_unc = float(nominal_unc_value) if nominal_unc_value is not None else None
    alt_yield = float(variants[1]["signal_yield"])
    no_swapped_yield = float(variants[2]["signal_yield"])
    model_spread_abs = max(abs(alt_yield - nominal_yield), abs(no_swapped_yield - nominal_yield))
    model_spread_rel = model_spread_abs / nominal_yield if nominal_yield > 0.0 else float("inf")
    rel_unc = nominal_unc / nominal_yield if nominal_unc is not None and nominal_yield > 0.0 else None

    observed_pulls = np.asarray(nominal["pulls"], dtype=float)
    observed_pull_mean = float(np.mean(observed_pulls))
    observed_pull_rms = float(np.sqrt(np.mean(observed_pulls * observed_pulls)))
    observed_pull_max_abs = float(np.max(np.abs(observed_pulls)))
    observed_pull_outlier_fraction = float(np.count_nonzero(np.abs(observed_pulls) > 2.0) / len(observed_pulls))

    seed = nominal_seed(nominal)
    bin_index = sum(ord(ch) for ch in str(bin_row["kinematic_bin"]))
    rng = np.random.default_rng(RNG_BASE_SEED + bin_index)
    toy_yields: list[float] = []
    toy_pulls: list[float] = []
    for _ in range(toy_trials):
        toy_counts = rng.poisson(np.maximum(nominal_model, 0.0)).astype(float)
        refit = refit_nominal_from_seed(centers, toy_counts, seed)
        fit_status = str(refit["fit_status"])
        toy_yield = float(refit["signal_yield"])
        toy_unc_raw = refit.get("signal_yield_uncertainty")
        toy_unc = float(toy_unc_raw) if toy_unc_raw is not None else None
        if fit_status == "converged" and toy_yield > 0.0 and toy_unc is not None and toy_unc > 0.0:
            toy_yields.append(toy_yield)
            toy_pulls.append((toy_yield - nominal_yield) / toy_unc)

    toy_yield_mean = finite_mean(toy_yields)
    toy_yield_std = finite_std(toy_yields)
    toy_yield_bias = toy_yield_mean - nominal_yield if toy_yield_mean is not None else None
    toy_pull_mean = finite_mean(toy_pulls)
    toy_pull_width = finite_std(toy_pulls)
    toy_bias_over_unc = (
        toy_yield_bias / nominal_unc if toy_yield_bias is not None and nominal_unc is not None and nominal_unc > 0.0 else None
    )
    toy_std_over_unc = (
        toy_yield_std / nominal_unc if toy_yield_std is not None and nominal_unc is not None and nominal_unc > 0.0 else None
    )
    flags = validation_flags(
        str(bin_row["smoke_status"]),
        model_spread_abs,
        nominal_unc,
        len(toy_yields),
        toy_pull_width,
        observed_pull_rms,
    )
    validation_status = (
        "diagnostic_validation_sidecar_with_cautions_not_final"
        if flags
        else "diagnostic_validation_sidecar_stable_not_final"
    )
    return {
        "bin_id": bin_row["kinematic_bin"],
        "fit_range_candidates": bin_row["fit_range_candidates"],
        "smoke_status": bin_row["smoke_status"],
        "nominal_yield": fmt(nominal_yield),
        "nominal_stat_unc": fmt(nominal_unc),
        "nominal_relative_stat_unc": fmt(rel_unc),
        "alternate_signal_yield": fmt(alt_yield),
        "no_swapped_signal_yield": fmt(no_swapped_yield),
        "model_spread_abs": fmt(model_spread_abs),
        "model_spread_rel": fmt(model_spread_rel),
        "observed_pull_mean": fmt(observed_pull_mean),
        "observed_pull_rms": fmt(observed_pull_rms),
        "observed_pull_max_abs": fmt(observed_pull_max_abs),
        "observed_pull_outlier_fraction_abs_gt_2": fmt(observed_pull_outlier_fraction),
        "toy_trials_requested": toy_trials,
        "toy_trials_converged": len(toy_yields),
        "toy_convergence_fraction": fmt(len(toy_yields) / toy_trials if toy_trials else 0.0),
        "toy_yield_mean": fmt(toy_yield_mean),
        "toy_yield_std": fmt(toy_yield_std),
        "toy_yield_bias": fmt(toy_yield_bias),
        "toy_yield_bias_over_nominal_unc": fmt(toy_bias_over_unc),
        "toy_yield_std_over_nominal_unc": fmt(toy_std_over_unc),
        "toy_pull_mean": fmt(toy_pull_mean),
        "toy_pull_width": fmt(toy_pull_width),
        "diagnostic_flags": "; ".join(flags) if flags else "none",
        "validation_status": validation_status,
        "promotion_status": PROMOTION_STATUS,
        "next_action": (
            "replace this reduced-table/SciPy sidecar with final RooFit pull, toy/bootstrap, "
            "and systematic-refit products on the canonical input"
        ),
    }


def write_csv(rows: list[dict[str, object]]) -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def to_float(row: dict[str, object], key: str) -> float:
    value = row[key]
    if value == "":
        return float("nan")
    return float(value)


def draw_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    labels = [
        str(row["bin_id"]).replace("pt", "pT ").replace("_absy", "\n|y| ").replace("_", "-")
        for row in rows
    ]
    x = np.arange(len(rows))
    stat_unc = np.asarray([to_float(row, "nominal_stat_unc") for row in rows])
    model_spread = np.asarray([to_float(row, "model_spread_abs") for row in rows])
    toy_width = np.asarray([to_float(row, "toy_yield_std_over_nominal_unc") for row in rows])
    toy_conv = np.asarray([to_float(row, "toy_convergence_fraction") for row in rows])
    pull_rms = np.asarray([to_float(row, "observed_pull_rms") for row in rows])
    pull_max = np.asarray([to_float(row, "observed_pull_max_abs") for row in rows])

    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.labelsize": 10,
            "figure.facecolor": "white",
            "axes.facecolor": "#fbfbf8",
            "axes.edgecolor": "#6f6f6f",
            "savefig.dpi": 180,
        }
    )
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.8), constrained_layout=True)
    fig.suptitle("Raw-yield diagnostic validation sidecar", fontsize=16, fontweight="bold")

    ax = axes[0, 0]
    width = 0.36
    ax.bar(x - width / 2, stat_unc, width=width, label="nominal stat unc", color="#3f78a8", edgecolor="#333333")
    ax.bar(x + width / 2, model_spread, width=width, label="model spread", color="#c08b2d", edgecolor="#333333")
    ax.set_xticks(x, labels, rotation=35, ha="right", fontsize=8)
    ax.set_ylabel("yield counts")
    ax.set_title("Variant spread versus fit uncertainty")
    ax.grid(axis="y", color="#dddddd", linewidth=0.7)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[0, 1]
    ax.bar(x, toy_width, color="#7564b1", edgecolor="#333333")
    ax.axhspan(0.5, 1.5, color="#e4f1df", alpha=0.8, label="diagnostic band")
    ax.axhline(1.0, color="#333333", linewidth=0.9)
    ax.set_xticks(x, labels, rotation=35, ha="right", fontsize=8)
    ax.set_ylim(0, max(1.8, float(np.nanmax(toy_width)) * 1.2 if np.isfinite(toy_width).any() else 1.8))
    ax.set_ylabel("toy sigma / nominal stat unc")
    ax.set_title("Nominal-model pseudoexperiment width")
    ax.grid(axis="y", color="#dddddd", linewidth=0.7)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1, 0]
    ax.bar(x - width / 2, pull_rms, width=width, color="#3b8c73", edgecolor="#333333", label="pull RMS")
    ax.bar(x + width / 2, pull_max, width=width, color="#b34542", edgecolor="#333333", label="max |pull|")
    ax.axhline(1.5, color="#555555", linestyle="--", linewidth=0.9)
    ax.set_xticks(x, labels, rotation=35, ha="right", fontsize=8)
    ax.set_ylabel("pull units")
    ax.set_title("Observed reduced-table fit pulls")
    ax.grid(axis="y", color="#dddddd", linewidth=0.7)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1, 1]
    ax.axis("off")
    lines = [
        "Validation sidecar conclusion:",
        f"  {summary['validation_rows']} diagnostic bins, {summary['toy_trials_requested_total']} toy trials requested;",
        f"  {summary['toy_trials_converged_total']} nominal-refit toys converged.",
        "",
        "Cautions retained:",
        f"  statistics-limited bins: {summary['statistics_limited_rows']}",
        f"  rows with model spread > stat unc: {summary['rows_model_spread_gt_stat_unc']}",
        f"  max model-spread/stat ratio: {float(summary['max_model_spread_over_stat_unc']):.3g}",
        "",
        "Promotion state:",
        "  zero final raw-yield rows; zero RooFit workspaces;",
        "  reduced-table/SciPy/fallback-template evidence only.",
    ]
    ax.text(
        0.02,
        0.98,
        "\n".join(lines),
        va="top",
        ha="left",
        fontsize=10,
        linespacing=1.25,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#ffffff", "edgecolor": "#bfbfbf"},
    )
    fig.text(
        0.01,
        0.01,
        "Pseudoexperiments are generated from the reduced-table nominal model and refit with the same bounded SciPy model; this is not final pull/toy validation.",
        fontsize=8,
        color="#444444",
    )
    fig.savefig(OUT_DASHBOARD)
    plt.close(fig)


def build_summary(rows: list[dict[str, object]], source_fit_objects: dict[str, object]) -> dict[str, object]:
    model_spread_over_unc = []
    for row in rows:
        spread = to_float(row, "model_spread_abs")
        unc = to_float(row, "nominal_stat_unc")
        if math.isfinite(spread) and math.isfinite(unc) and unc > 0.0:
            model_spread_over_unc.append(spread / unc)
    toy_widths = [to_float(row, "toy_yield_std_over_nominal_unc") for row in rows]
    toy_widths = [value for value in toy_widths if math.isfinite(value)]
    sources = {
        "raw_yield_all_bin_summary": RAW_YIELD_ALL_BIN_SUMMARY,
        "raw_yield_fit_objects": RAW_YIELD_FIT_OBJECTS,
        "raw_yield_fit_quality_summary": RAW_YIELD_FIT_QUALITY_SUMMARY,
    }
    return {
        "accepted_scope_requested": (
            "Reduced-table diagnostic validation sidecar for raw-yield fits; not final raw yields, "
            "not RooFit workspaces, and not a final toy/bootstrap systematic package."
        ),
        "validation_rows": len(rows),
        "toy_trials_requested_per_bin": TOY_TRIALS_PER_BIN,
        "toy_trials_requested_total": sum(int(row["toy_trials_requested"]) for row in rows),
        "toy_trials_converged_total": sum(int(row["toy_trials_converged"]) for row in rows),
        "bins_with_full_toy_convergence": sum(
            int(row["toy_trials_converged"]) == int(row["toy_trials_requested"]) for row in rows
        ),
        "statistics_limited_rows": sum("statistics_limited" in str(row["smoke_status"]) for row in rows),
        "rows_model_spread_gt_stat_unc": sum(
            (
                to_float(row, "model_spread_abs") > to_float(row, "nominal_stat_unc")
                if math.isfinite(to_float(row, "model_spread_abs")) and math.isfinite(to_float(row, "nominal_stat_unc"))
                else False
            )
            for row in rows
        ),
        "max_model_spread_rel": max(to_float(row, "model_spread_rel") for row in rows),
        "max_model_spread_over_stat_unc": max(model_spread_over_unc) if model_spread_over_unc else 0.0,
        "median_toy_yield_std_over_nominal_unc": float(np.median(np.asarray(toy_widths))) if toy_widths else None,
        "max_observed_pull_rms": max(to_float(row, "observed_pull_rms") for row in rows),
        "max_observed_pull_abs": max(to_float(row, "observed_pull_max_abs") for row in rows),
        "validation_status_counts": {
            status: sum(str(row["validation_status"]) == status for row in rows)
            for status in sorted({str(row["validation_status"]) for row in rows})
        },
        "promoted_raw_yield_rows": 0,
        "workspace_ready_rows": 0,
        "promotion_status": PROMOTION_STATUS,
        "source_fit_object_scope": source_fit_objects.get("scope"),
        "source_fit_object_status": source_fit_objects.get("status"),
        "source_summaries": {name: rel(path) for name, path in sources.items()},
        "source_sha256": {f"{name}_sha256": sha256(path) for name, path in sources.items()},
        "outputs": {
            "validation_csv": rel(OUT_CSV),
            "summary_json": rel(OUT_SUMMARY),
            "dashboard_png": rel(OUT_DASHBOARD),
        },
        "remaining_blockers": [
            "canonical full forest or accepted final skim",
            "RooFit-compatible saved workspaces",
            "accepted MC-derived swapped template",
            "final pull/goodness and toy/bootstrap validation package",
            "alternate mass range, binning, and model systematic refits",
            "promoted final raw-yield table with source hashes",
        ],
    }


def main() -> None:
    if TOY_TRIALS_PER_BIN <= 0:
        raise ValueError("RAW_YIELD_DIAGNOSTIC_TOYS must be positive")
    for path in [RAW_YIELD_ALL_BIN_SUMMARY, RAW_YIELD_FIT_OBJECTS, RAW_YIELD_FIT_QUALITY_SUMMARY]:
        if not path.exists():
            raise FileNotFoundError(path)

    fit_objects = read_json(RAW_YIELD_FIT_OBJECTS)
    bins = fit_objects.get("bins")
    if not isinstance(bins, list):
        raise ValueError("raw-yield fit objects must contain a list-valued 'bins' field")
    rows = [build_row(bin_row, TOY_TRIALS_PER_BIN) for bin_row in bins]
    write_csv(rows)
    summary = build_summary(rows, fit_objects)
    draw_dashboard(rows, summary)
    summary["outputs"]["validation_csv_sha256"] = sha256(OUT_CSV)
    summary["outputs"]["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
