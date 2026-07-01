#!/usr/bin/env python3
"""Build an 18-bin local D0-skim topology raw-yield diagnostic.

This sidecar uses the local merged D0 candidate ROOT skim to exercise the final
topology/photon-direction binning for raw-yield extraction. It deliberately reuses the
existing reduced-table final-style SciPy fit model and is not a final RooFit workspace,
not a promoted raw-yield table, and not a corrected cross-section input.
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

import awkward as ak
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import uproot
from scipy.optimize import least_squares


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_032_036"
DATA_ROOT = (
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-16"
    / "produced_skims"
    / "data_merged_d0_candidate_events.root"
)
FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
RAWFIT_SCRIPT = WORKDIR / "scripts" / "run_d0_final_style_raw_yield_smoke_test.py"

OUT_CSV = DERIVED_DIR / "local_d0_skim_topology_raw_yield_diagnostic.csv"
OUT_FIT_OBJECTS = DERIVED_DIR / "local_d0_skim_topology_raw_yield_diagnostic_fit_objects.json"
OUT_SUMMARY = DERIVED_DIR / "local_d0_skim_topology_raw_yield_diagnostic_summary.json"
OUT_DASHBOARD = PLOT_DIR / "local_d0_skim_topology_raw_yield_diagnostic.png"

PROMOTION_STATUS = "diagnostic_only_local_d0_skim_topology_raw_yield_not_final"
MASS_LOW = 1.70
MASS_HIGH = 2.00
HF_PLUS_NOMINAL_GEV = 9.2
HF_MINUS_NOMINAL_GEV = 8.6

REQUIRED_BRANCHES = [
    "selectedVtxFilter",
    "cscTightHalo2015Filter",
    "ClusterCompatibilityFilter",
    "nVtx",
    "ZDCgammaN",
    "ZDCNgamma",
    "gapgammaN",
    "gapNgamma",
    "HFEMaxPlus",
    "HFEMaxMinus",
    "isL1ZDCOr",
    "isL1ZDCXORJet8",
    "DpassCutNominal",
    "Dmass",
    "Dpt",
    "Dy",
]

CSV_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "trigger_branch",
    "hf_side",
    "hf_threshold_GeV",
    "source_candidates_before_hf_threshold",
    "selected_candidates",
    "fit_range_candidates",
    "signal_yield",
    "signal_yield_uncertainty",
    "relative_signal_uncertainty",
    "mu_GeV",
    "sigma1_MeV",
    "sigma2_MeV",
    "frac1",
    "swap_yield",
    "chi2_ndof",
    "p_value",
    "smoke_status",
    "statistics_limited",
    "parameter_cautions",
    "workspace_status",
    "swapped_template_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]


def load_rawfit_module():
    spec = importlib.util.spec_from_file_location("rawfit_smoke", RAWFIT_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {RAWFIT_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def finite_float(value: object) -> float:
    if value is None:
        return math.nan
    try:
        return float(value)
    except (TypeError, ValueError):
        return math.nan


def fmt(value: object, digits: int = 8) -> object:
    if value is None:
        return ""
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return ""
    if isinstance(value, float):
        return f"{value:.{digits}g}"
    return value


def json_safe(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [json_safe(item) for item in value]
    if isinstance(value, np.ndarray):
        return json_safe(value.tolist())
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def flatten_candidates() -> tuple[dict[str, np.ndarray], int]:
    tree = uproot.open(DATA_ROOT)["Tree"]
    missing = [branch for branch in REQUIRED_BRANCHES if branch not in tree.keys()]
    if missing:
        raise ValueError(f"{rel(DATA_ROOT)} missing required branches: {missing}")
    arrays = tree.arrays(REQUIRED_BRANCHES, library="ak")
    out: dict[str, np.ndarray] = {}
    candidate_like = arrays["Dmass"]

    event_base = (
        arrays["selectedVtxFilter"]
        & arrays["cscTightHalo2015Filter"]
        & arrays["ClusterCompatibilityFilter"]
        & (arrays["nVtx"] <= 3)
    )
    broadcast_base, _ = ak.broadcast_arrays(event_base, candidate_like)
    out["event_base"] = ak.to_numpy(ak.flatten(broadcast_base, axis=None)).astype(bool)

    for name in [
        "ZDCgammaN",
        "ZDCNgamma",
        "gapgammaN",
        "gapNgamma",
        "HFEMaxPlus",
        "HFEMaxMinus",
        "isL1ZDCOr",
        "isL1ZDCXORJet8",
    ]:
        broadcasted, _ = ak.broadcast_arrays(arrays[name], candidate_like)
        values = ak.to_numpy(ak.flatten(broadcasted, axis=None))
        out[name] = values

    for name in ["DpassCutNominal", "Dmass", "Dpt", "Dy"]:
        out[name] = ak.to_numpy(ak.flatten(arrays[name], axis=None))
    return out, int(tree.num_entries)


def bin_rows_from_stack() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for row in read_csv(FINAL_STACK):
        topology = row["topology"]
        photon = row["photon_direction_label"]
        if topology == "Xn0n" and photon == "gammaN":
            hf_side = "plus"
            hf_threshold = HF_PLUS_NOMINAL_GEV
            zdc_branch = "ZDCgammaN"
            gap_branch = "gapgammaN"
        elif topology == "0nXn" and photon == "Ngamma":
            hf_side = "minus"
            hf_threshold = HF_MINUS_NOMINAL_GEV
            zdc_branch = "ZDCNgamma"
            gap_branch = "gapNgamma"
        else:
            raise ValueError(f"Unexpected topology/photon row: {topology}/{photon}")
        pt_low = float(row["pt_min_GeV"])
        pt_high = float(row["pt_max_GeV"])
        y_low = float(row["y_min"])
        y_high = float(row["y_max"])
        trigger_branch = "isL1ZDCOr" if pt_low < 5.0 else "isL1ZDCXORJet8"
        rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": topology,
                "photon_direction_label": photon,
                "pt_range_GeV": f"{pt_low:g}-{pt_high:g}",
                "y_range": f"[{y_low:g},{y_high:g}]",
                "trigger_branch": trigger_branch,
                "pt_low": pt_low,
                "pt_high": pt_high,
                "y_low": y_low,
                "y_high": y_high,
                "hf_side": hf_side,
                "hf_threshold_GeV": hf_threshold,
                "hf_branch": "HFEMaxPlus" if hf_side == "plus" else "HFEMaxMinus",
                "zdc_branch": zdc_branch,
                "gap_branch": gap_branch,
            }
        )
    return rows


def trigger_family(pt_low: float) -> str:
    return "low_pT_2_5" if pt_low < 5.0 else "high_pT_5_12"


def candidate_masks(candidates: dict[str, np.ndarray], config: dict[str, object]) -> tuple[np.ndarray, np.ndarray]:
    base = (
        candidates["event_base"]
        & candidates[str(config["zdc_branch"])].astype(bool)
        & candidates[str(config["gap_branch"])].astype(bool)
        & candidates[str(config["trigger_branch"])].astype(bool)
        & candidates["DpassCutNominal"].astype(bool)
        & (candidates["Dmass"] >= MASS_LOW)
        & (candidates["Dmass"] <= MASS_HIGH)
        & (candidates["Dpt"] >= float(config["pt_low"]))
        & (candidates["Dpt"] < float(config["pt_high"]))
        & (candidates["Dy"] >= float(config["y_low"]))
        & (candidates["Dy"] < float(config["y_high"]))
    )
    selected = base & (candidates[str(config["hf_branch"])] < float(config["hf_threshold_GeV"]))
    return base, selected


def fit_variant_fast(
    rawfit,
    centers: np.ndarray,
    counts: np.ndarray,
    name: str,
    background: str,
    include_swap: bool,
) -> dict[str, object]:
    err = np.sqrt(np.maximum(counts.astype(float), 1.0))
    total = max(float(np.sum(counts)), 1.0)
    max_yield = max(total * 2.5, 20.0)
    if include_swap:
        lower = np.asarray([0.0, 1.840, 0.004, 0.002, 0.05, 0.0, 0.0, -30.0])
        upper = np.asarray(
            [
                max_yield,
                1.890,
                0.025,
                0.045,
                0.95,
                rawfit.SWAP_FALLBACK["max_fraction_of_signal"],
                max_yield,
                30.0,
            ]
        )
    else:
        lower = np.asarray([0.0, 1.840, 0.004, 0.002, 0.05, 0.0, -30.0])
        upper = np.asarray([max_yield, 1.890, 0.025, 0.045, 0.95, max_yield, 30.0])

    def residuals(params: np.ndarray) -> np.ndarray:
        model, *_ = rawfit.fit_model_counts(centers, params, background, include_swap)
        return (model - counts) / err

    signal_guess = max(total * 0.28, 3.0)
    background_guess = max(total - signal_guess, total * 0.30, 1.0)
    guesses: list[np.ndarray] = []
    for mu_guess in [rawfit.D0_MASS, 1.862, 1.867]:
        for slope_guess in [-5.0, 0.0, 5.0]:
            if include_swap:
                guess = np.asarray(
                    [signal_guess, mu_guess, 0.010, 0.018, 0.70, 0.03, background_guess, slope_guess]
                )
            else:
                guess = np.asarray([signal_guess, mu_guess, 0.010, 0.018, 0.70, background_guess, slope_guess])
            guesses.append(np.minimum(np.maximum(guess, lower + 1.0e-8), upper - 1.0e-8))

    best = None
    for guess in guesses:
        result = least_squares(
            residuals,
            guess,
            bounds=(lower, upper),
            method="trf",
            loss="linear",
            max_nfev=900,
        )
        chi2 = float(np.sum(result.fun * result.fun))
        if best is None or chi2 < best[0]:
            best = (chi2, result)

    if best is None:
        return {
            "variant": name,
            "background": background,
            "include_swap": include_swap,
            "fit_status": "failed",
            "failure_reason": "least_squares did not return a candidate",
        }

    chi2, result = best
    model, signal, swapped, background_counts, parsed = rawfit.fit_model_counts(
        centers, result.x, background, include_swap
    )
    pulls = (counts - model) / err
    n_params = len(result.x)
    ndof = max(1, len(counts) - n_params)
    try:
        jtj = result.jac.T.dot(result.jac)
        cov = np.linalg.pinv(jtj) * max(1.0, chi2 / ndof)
    except np.linalg.LinAlgError:
        cov = None
    yield_unc = None
    if cov is not None and cov[0][0] >= 0.0:
        yield_unc = float(math.sqrt(cov[0][0]))
    return {
        "variant": name,
        "background": background,
        "include_swap": include_swap,
        "fit_status": "converged" if result.success else "optimizer_stopped",
        "optimizer": "scipy.optimize.least_squares_limited_seed",
        "optimizer_status": int(result.status),
        "optimizer_message": str(result.message),
        "n_function_evaluations": int(result.nfev),
        "parameters": parsed,
        "mu_GeV": parsed["mu_GeV"],
        "sigma1_GeV": parsed["sigma1_GeV"],
        "sigma2_GeV": parsed["sigma2_GeV"],
        "frac1": parsed["frac1"],
        "background_slope": parsed["background_slope"],
        "signal_shape": [float(value) for value in signal / parsed["signal_yield"]]
        if parsed["signal_yield"] > 0
        else [0.0 for _ in signal],
        "swap_shape": [float(value) for value in swapped / parsed["swap_yield"]]
        if include_swap and parsed["swap_yield"] > 0
        else ([0.0 for _ in signal] if include_swap else None),
        "model_counts": [float(value) for value in model],
        "signal_counts": [float(value) for value in signal],
        "swapped_counts": [float(value) for value in swapped],
        "background_counts": [float(value) for value in background_counts],
        "pulls": [float(value) for value in pulls],
        "chi2": chi2,
        "ndof": ndof,
        "chi2_ndof": chi2 / ndof,
        "p_value": rawfit.chi2_sf(chi2, ndof),
        "covariance": cov.tolist() if cov is not None else None,
        "signal_yield": parsed["signal_yield"],
        "signal_yield_uncertainty": yield_unc,
        "swap_fraction": parsed["swap_fraction"],
        "swap_yield": parsed["swap_yield"],
        "background_yield": parsed["background_yield"],
    }


def fit_bin_fast(rawfit, masses: np.ndarray) -> dict[str, object]:
    edges = np.arange(rawfit.MASS_LOW, rawfit.MASS_HIGH + 0.5 * rawfit.BIN_WIDTH, rawfit.BIN_WIDTH)
    counts, _ = np.histogram(masses, bins=edges)
    centers = 0.5 * (edges[:-1] + edges[1:])
    counts = counts.astype(float)
    variants = [
        fit_variant_fast(
            rawfit, centers, counts, "nominal_exponential_with_swapped_fallback", "exponential", True
        ),
        fit_variant_fast(
            rawfit,
            centers,
            counts,
            "alternate_positive_linear_with_swapped_fallback",
            "positive_linear",
            True,
        ),
        fit_variant_fast(rawfit, centers, counts, "no_swapped_exponential_crosscheck", "exponential", False),
    ]
    return {
        "edges": [float(value) for value in edges],
        "centers": [float(value) for value in centers],
        "counts": [float(value) for value in counts],
        "nominal": variants[0],
        "variants": variants,
    }


def build_rows(rawfit) -> tuple[list[dict[str, object]], list[dict[str, object]], int]:
    candidates, tree_entries = flatten_candidates()
    csv_rows: list[dict[str, object]] = []
    fit_rows: list[dict[str, object]] = []
    for config in bin_rows_from_stack():
        base, selected = candidate_masks(candidates, config)
        masses = candidates["Dmass"][selected]
        fit = fit_bin_fast(rawfit, masses)
        fit_row = {
            "kinematic_bin": config["bin_id"],
            "source_candidates_before_hf_threshold": int(np.count_nonzero(base)),
            "selected_candidates": int(np.count_nonzero(selected)),
            "fit_range_candidates": int(len(masses)),
            "fit": fit,
        }
        fit_row["smoke_status"] = rawfit.fit_status(fit_row)
        if fit_row["smoke_status"] == "converged_positive_yield" and fit_row["fit_range_candidates"] < 100:
            fit_row["smoke_status"] = "converged_positive_yield_statistics_limited"
        fit_row["parameter_cautions"] = rawfit.parameter_cautions(fit_row)
        fit_rows.append(fit_row)

        nominal = fit["nominal"]
        signal_yield = finite_float(nominal.get("signal_yield"))
        signal_unc = finite_float(nominal.get("signal_yield_uncertainty"))
        rel_unc = signal_unc / signal_yield if signal_yield > 0 and math.isfinite(signal_unc) else math.nan
        csv_rows.append(
            {
                "bin_id": config["bin_id"],
                "topology": config["topology"],
                "photon_direction_label": config["photon_direction_label"],
                "pt_range_GeV": config["pt_range_GeV"],
                "y_range": config["y_range"],
                "trigger_family": trigger_family(float(config["pt_low"])),
                "trigger_branch": config["trigger_branch"],
                "hf_side": config["hf_side"],
                "hf_threshold_GeV": config["hf_threshold_GeV"],
                "source_candidates_before_hf_threshold": fit_row["source_candidates_before_hf_threshold"],
                "selected_candidates": fit_row["selected_candidates"],
                "fit_range_candidates": fit_row["fit_range_candidates"],
                "signal_yield": fmt(signal_yield),
                "signal_yield_uncertainty": fmt(signal_unc),
                "relative_signal_uncertainty": fmt(rel_unc),
                "mu_GeV": fmt(finite_float(nominal.get("mu_GeV"))),
                "sigma1_MeV": fmt(1000.0 * finite_float(nominal.get("sigma1_GeV"))),
                "sigma2_MeV": fmt(1000.0 * finite_float(nominal.get("sigma2_GeV"))),
                "frac1": fmt(finite_float(nominal.get("frac1"))),
                "swap_yield": fmt(finite_float(nominal.get("swap_yield"))),
                "chi2_ndof": fmt(finite_float(nominal.get("chi2_ndof"))),
                "p_value": fmt(finite_float(nominal.get("p_value"))),
                "smoke_status": fit_row["smoke_status"],
                "statistics_limited": str(fit_row["fit_range_candidates"] < 100).lower(),
                "parameter_cautions": "; ".join(fit_row["parameter_cautions"]),
                "workspace_status": "blocked_no_roofit_workspace",
                "swapped_template_status": "fallback_not_final_mc_template",
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Local D0-skim SciPy/fallback-template diagnostic only; final raw-yield "
                    "workspaces, MC swapped template, toys/bootstrap, systematic refits, and "
                    "correction-stack promotion remain missing."
                ),
                "next_action": (
                    "Run final RooFit-compatible topology-binned fits on the accepted canonical input "
                    "with MC swapped templates and systematic refits."
                ),
            }
        )
    return csv_rows, fit_rows, tree_entries


def make_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    x = np.arange(len(rows))
    labels = [str(row["bin_id"]).replace("_", "\n", 2) for row in rows]
    yields = np.array([finite_float(row["signal_yield"]) for row in rows])
    uncs = np.array([finite_float(row["signal_yield_uncertainty"]) for row in rows])
    fit_counts = np.array([int(row["fit_range_candidates"]) for row in rows])
    rel_unc = np.array([finite_float(row["relative_signal_uncertainty"]) for row in rows])
    colors_by_topology = {"Xn0n": "#3B7A75", "0nXn": "#B86B4B"}
    colors = [colors_by_topology[str(row["topology"])] for row in rows]

    fig = plt.figure(figsize=(16, 10), constrained_layout=True)
    gs = fig.add_gridspec(2, 2)
    ax_yield = fig.add_subplot(gs[0, 0])
    ax_counts = fig.add_subplot(gs[0, 1])
    ax_quality = fig.add_subplot(gs[1, 0])
    ax_text = fig.add_subplot(gs[1, 1])

    ax_yield.bar(x, yields, yerr=uncs, color=colors, edgecolor="#222222", linewidth=0.5, capsize=2)
    ax_yield.set_title("Local D0-skim topology-binned diagnostic yields")
    ax_yield.set_ylabel("diagnostic signal yield")
    ax_yield.set_xticks(x, labels, rotation=75, ha="right", fontsize=7)
    ax_yield.grid(axis="y", alpha=0.25)

    ax_counts.bar(x, fit_counts, color=colors, edgecolor="#222222", linewidth=0.5)
    ax_counts.axhline(100, color="#333333", linestyle="--", linewidth=1, label="100 candidate guardrail")
    ax_counts.set_title("Fit-range candidates")
    ax_counts.set_ylabel("candidates")
    ax_counts.set_yscale("log")
    ax_counts.set_xticks(x, labels, rotation=75, ha="right", fontsize=7)
    ax_counts.legend(frameon=False, fontsize=8)
    ax_counts.grid(axis="y", alpha=0.25)

    finite_rel = np.where(np.isfinite(rel_unc), rel_unc, 0.0)
    ax_quality.bar(x, finite_rel, color=colors, edgecolor="#222222", linewidth=0.5)
    ax_quality.axhline(1.0, color="#333333", linestyle="--", linewidth=1)
    ax_quality.set_title("Relative diagnostic yield uncertainty")
    ax_quality.set_ylabel("uncertainty / yield")
    ax_quality.set_xticks(x, labels, rotation=75, ha="right", fontsize=7)
    ax_quality.grid(axis="y", alpha=0.25)

    ax_text.axis("off")
    lines = [
        "Local D0-skim topology raw-yield diagnostic",
        "",
        f"Final-stack bins covered: {summary['bin_rows']}/18",
        f"Converged diagnostic rows: {summary['converged_rows']}",
        f"Statistics-limited rows: {summary['statistics_limited_rows']}",
        f"Rows with <25 fit candidates: {summary['too_sparse_fit_rows']}",
        f"Xn0n/gammaN rows: {summary['gammaN_rows']}",
        f"0nXn/Ngamma rows: {summary['Ngamma_rows']}",
        f"Promoted final rows: {summary['promoted_final_raw_yield_rows']}",
        "",
        "Interpretation:",
        "- 18-bin local source/readout and fit plumbing exists.",
        "- Uses local D0 skim and SciPy fallback fit objects.",
        "- Not a RooFit workspace or final raw-yield table.",
        "",
        "Still needed:",
        "- accepted canonical input production",
        "- MC swapped templates",
        "- pull/toy/bootstrap validation",
        "- systematic refits and correction-stack promotion",
    ]
    ax_text.text(0.02, 0.98, "\n".join(lines), va="top", ha="left", fontsize=10, family="monospace")

    fig.suptitle("D0 Local-Skim Topology Raw-Yield Diagnostic", fontsize=18, fontweight="bold")
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def build_summary(rows: list[dict[str, object]], fit_rows: list[dict[str, object]], tree_entries: int) -> dict[str, object]:
    rel_uncs = [finite_float(row["relative_signal_uncertainty"]) for row in rows]
    rel_uncs = [value for value in rel_uncs if math.isfinite(value)]
    summary = {
        "accepted_scope_requested": (
            "Local D0-skim topology-binned raw-yield diagnostic over the 18 final correction-stack "
            "bins; not final raw yields, RooFit workspaces, or corrected cross-section inputs."
        ),
        "csv": rel(OUT_CSV),
        "fit_objects_json": rel(OUT_FIT_OBJECTS),
        "summary_json": rel(OUT_SUMMARY),
        "dashboard_png": rel(OUT_DASHBOARD),
        "source_data_root": rel(DATA_ROOT),
        "source_final_stack": rel(FINAL_STACK),
        "source_rawfit_script": rel(RAWFIT_SCRIPT),
        "data_root_sha256": sha256(DATA_ROOT),
        "final_stack_sha256": sha256(FINAL_STACK),
        "rawfit_script_sha256": sha256(RAWFIT_SCRIPT),
        "data_tree_entries": tree_entries,
        "bin_rows": len(rows),
        "gammaN_rows": sum(row["photon_direction_label"] == "gammaN" for row in rows),
        "Ngamma_rows": sum(row["photon_direction_label"] == "Ngamma" for row in rows),
        "low_pt_rows": sum(row["trigger_family"] == "low_pT_2_5" for row in rows),
        "high_pt_rows": sum(row["trigger_family"] == "high_pT_5_12" for row in rows),
        "converged_rows": sum(str(row["smoke_status"]).startswith("converged_positive_yield") for row in rows),
        "statistics_limited_rows": sum(row["statistics_limited"] == "true" for row in rows),
        "too_sparse_fit_rows": sum(int(row["fit_range_candidates"]) < 25 for row in rows),
        "min_fit_range_candidates": min(int(row["fit_range_candidates"]) for row in rows),
        "max_fit_range_candidates": max(int(row["fit_range_candidates"]) for row in rows),
        "max_relative_signal_uncertainty": max(rel_uncs) if rel_uncs else None,
        "promoted_final_raw_yield_rows": 0,
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": [
            "accepted canonical full forest or final skim for raw-yield extraction",
            "RooFit-compatible saved workspaces and fit snapshots",
            "MC-derived swapped-component templates",
            "pull/goodness, toy/bootstrap validation, and systematic refits",
            "promoted bin-by-bin raw-yield table with value, uncertainty, source, and hash fields",
        ],
    }
    fit_payload = {
        "promotion_status": PROMOTION_STATUS,
        "source_data_root": rel(DATA_ROOT),
        "limitations": [
            "local merged D0 candidate skim only",
            "bounded SciPy final-style fit, not RooFit",
            "fallback swapped component, not accepted MC template",
            "no systematic refit propagation or correction-stack promotion",
        ],
        "bins": fit_rows,
    }
    OUT_FIT_OBJECTS.write_text(json.dumps(json_safe(fit_payload), indent=2, allow_nan=False) + "\n")
    summary["csv_sha256"] = sha256(OUT_CSV)
    summary["fit_objects_json_sha256"] = sha256(OUT_FIT_OBJECTS)
    return summary


def main() -> None:
    rawfit = load_rawfit_module()
    rows, fit_rows, tree_entries = build_rows(rawfit)
    if len(rows) != 18:
        raise ValueError(f"Expected 18 final-stack rows, found {len(rows)}")
    write_csv(OUT_CSV, CSV_COLUMNS, rows)
    summary = build_summary(rows, fit_rows, tree_entries)
    make_dashboard(rows, summary)
    summary["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    OUT_SUMMARY.write_text(json.dumps(json_safe(summary), indent=2, allow_nan=False) + "\n")
    print(json.dumps(json_safe(summary), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
