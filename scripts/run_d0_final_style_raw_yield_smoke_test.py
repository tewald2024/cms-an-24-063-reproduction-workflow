#!/usr/bin/env python3
"""Run a reduced-table final-style D0 raw-yield smoke test.

This is deliberately not the final physics yield extraction. It uses the reduced local
candidate table and a documented swapped-component fallback because no MC swapped
template or RooFit workspace is available locally.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
import argparse
from dataclasses import dataclass
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import numpy as np
from scipy.optimize import least_squares
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED = RUN_DIR / "derived_datasets"
REVIEWER = RUN_DIR / "reviewer"
OUT_DIR = WORKDIR / "output" / "pdf"

CANDIDATE_CSV = DERIVED / "independent_d0_cut_candidate_table.csv"
RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
READINESS_JSON = DERIVED / "d0_final_yield_extraction_readiness.json"

OUT_SUMMARY = DERIVED / "d0_final_style_raw_yield_smoke_test_summary.csv"
OUT_FIT_OBJECTS = DERIVED / "d0_final_style_raw_yield_smoke_test_fit_objects.json"
OUT_REPORT = REVIEWER / "d0_final_style_raw_yield_smoke_test_reviewer_report.md"
OUT_PDF = OUT_DIR / "d0_final_style_raw_yield_smoke_test.pdf"
OUT_PDF_SHA = OUT_DIR / "d0_final_style_raw_yield_smoke_test.sha256.txt"

ALL_BIN_OUT_SUMMARY = DERIVED / "d0_final_style_raw_yield_all_bins_diagnostic_summary.csv"
ALL_BIN_OUT_FIT_OBJECTS = DERIVED / "d0_final_style_raw_yield_all_bins_diagnostic_fit_objects.json"
ALL_BIN_OUT_REPORT = REVIEWER / "d0_final_style_raw_yield_all_bins_diagnostic_reviewer_report.md"
ALL_BIN_OUT_PDF = OUT_DIR / "d0_final_style_raw_yield_all_bins_diagnostic.pdf"
ALL_BIN_OUT_PDF_SHA = OUT_DIR / "d0_final_style_raw_yield_all_bins_diagnostic.sha256.txt"

D0_MASS = 1.86484
MASS_LOW = 1.70
MASS_HIGH = 2.00
BIN_WIDTH = 0.005
SWAP_FALLBACK = {
    "mean_GeV": 1.82,
    "sigma_GeV": 0.035,
    "max_fraction_of_signal": 0.20,
    "source": "fallback because no local MC swapped template is available",
}


@dataclass(frozen=True)
class KinBin:
    name: str
    pt_low: float
    pt_high: float
    abs_y_low: float
    abs_y_high: float


KIN_BINS = {
    "pt2_5_absy0_1": KinBin("pt2_5_absy0_1", 2.0, 5.0, 0.0, 1.0),
    "pt5_8_absy0_1": KinBin("pt5_8_absy0_1", 5.0, 8.0, 0.0, 1.0),
    "pt8_12_absy0_1": KinBin("pt8_12_absy0_1", 8.0, 12.0, 0.0, 1.0),
    "pt2_5_absy1_2": KinBin("pt2_5_absy1_2", 2.0, 5.0, 1.0, 2.0),
    "pt5_8_absy1_2": KinBin("pt5_8_absy1_2", 5.0, 8.0, 1.0, 2.0),
    "pt8_12_absy1_2": KinBin("pt8_12_absy1_2", 8.0, 12.0, 1.0, 2.0),
}


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict:
    with path.open() as handle:
        return json.load(handle)


def load_candidates() -> dict[str, np.ndarray]:
    rows = read_csv(CANDIDATE_CSV)
    float_cols = [
        "hfemax_plus",
        "mass",
        "pt",
        "abs_y",
        "alpha",
        "dtheta",
        "vprob",
        "dls3d",
        "min_trk_pt",
    ]
    int_cols = [
        "nvtx",
        "selected_vtx_filter",
        "csc_halo_filter",
        "cluster_compatibility_filter",
        "zdc_gamma_n",
        "is_l1_zdc_or",
        "is_l1_zdc_xor_jet8",
    ]
    data: dict[str, np.ndarray] = {}
    for col in float_cols:
        data[col] = np.asarray([float(row[col]) for row in rows], dtype=float)
    for col in int_cols:
        data[col] = np.asarray([int(row[col]) for row in rows], dtype=np.int64)
    return data


def parse_cut_text(text: str) -> dict[str, float]:
    cuts = {
        "alpha_max": math.inf,
        "dls3d_min": -math.inf,
        "vprob_min": -math.inf,
        "dtheta_max": math.inf,
        "min_trk_pt_min": -math.inf,
    }
    for piece in text.split(";"):
        item = piece.strip()
        if item.startswith("alpha<"):
            cuts["alpha_max"] = float(item.split("<", 1)[1])
        elif item.startswith("dls3d>"):
            cuts["dls3d_min"] = float(item.split(">", 1)[1])
        elif item.startswith("vprob>"):
            cuts["vprob_min"] = float(item.split(">", 1)[1])
        elif item.startswith("dtheta<"):
            cuts["dtheta_max"] = float(item.split("<", 1)[1])
        elif item.startswith("min_trk_pt>"):
            cuts["min_trk_pt_min"] = float(item.split(">", 1)[1])
    return cuts


def load_recommended_cuts() -> dict[str, dict[str, float]]:
    cuts: dict[str, dict[str, float]] = {}
    for row in read_csv(RECOMMENDATIONS_CSV):
        if row.get("component") != "d0_topology":
            continue
        cuts[row["scope"]] = parse_cut_text(row["recommended_value"])
    return cuts


def bin_mask(data: dict[str, np.ndarray], kin: KinBin) -> np.ndarray:
    return (
        (data["pt"] >= kin.pt_low)
        & (data["pt"] < kin.pt_high)
        & (data["abs_y"] >= kin.abs_y_low)
        & (data["abs_y"] < kin.abs_y_high)
    )


def event_mask(data: dict[str, np.ndarray], kin: KinBin) -> np.ndarray:
    trigger = data["is_l1_zdc_or"].astype(bool)
    if kin.pt_low >= 5.0:
        trigger = data["is_l1_zdc_xor_jet8"].astype(bool)
    return (
        (data["selected_vtx_filter"] == 1)
        & (data["csc_halo_filter"] == 1)
        & (data["cluster_compatibility_filter"] == 1)
        & (data["nvtx"] <= 3)
        & (data["zdc_gamma_n"] == 1)
        & trigger
        & (data["hfemax_plus"] < 9.2)
    )


def cut_mask(data: dict[str, np.ndarray], cuts: dict[str, float]) -> np.ndarray:
    return (
        (data["alpha"] < cuts["alpha_max"])
        & (data["dls3d"] > cuts["dls3d_min"])
        & (data["vprob"] > cuts["vprob_min"])
        & (data["dtheta"] < cuts["dtheta_max"])
        & (data["min_trk_pt"] > cuts["min_trk_pt_min"])
    )


def unit_norm(values: np.ndarray) -> np.ndarray:
    total = float(np.sum(values))
    if total <= 0.0:
        return np.zeros_like(values)
    return values / total


def gaussian_unit(centers: np.ndarray, mu: float, sigma: float) -> np.ndarray:
    return unit_norm(np.exp(-0.5 * ((centers - mu) / sigma) ** 2))


def double_gaussian_unit(centers: np.ndarray, mu: float, sigma1: float, sigma2: float, frac1: float) -> np.ndarray:
    narrow = np.exp(-0.5 * ((centers - mu) / sigma1) ** 2)
    wide = np.exp(-0.5 * ((centers - mu) / sigma2) ** 2)
    return unit_norm(frac1 * narrow + (1.0 - frac1) * wide)


def exp_unit(centers: np.ndarray, slope: float) -> np.ndarray:
    return unit_norm(np.exp(slope * (centers - D0_MASS)))


def gammaincc(a: float, x: float) -> float:
    if x <= 0:
        return 1.0
    if a <= 0:
        return float("nan")
    gln = math.lgamma(a)
    if x < a + 1.0:
        ap = a
        total = 1.0 / a
        delta = total
        for _ in range(200):
            ap += 1.0
            delta *= x / ap
            total += delta
            if abs(delta) < abs(total) * 3.0e-14:
                break
        lower_p = total * math.exp(-x + a * math.log(x) - gln)
        return max(0.0, min(1.0, 1.0 - lower_p))
    b = x + 1.0 - a
    c = 1.0 / 1.0e-300
    d = 1.0 / b
    h = d
    for i in range(1, 200):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < 1.0e-300:
            d = 1.0e-300
        c = b + an / c
        if abs(c) < 1.0e-300:
            c = 1.0e-300
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 3.0e-14:
            break
    return max(0.0, min(1.0, math.exp(-x + a * math.log(x) - gln) * h))


def chi2_sf(chi2: float, ndof: int) -> float:
    if ndof <= 0:
        return float("nan")
    return gammaincc(0.5 * ndof, 0.5 * chi2)


def positive_linear_unit(centers: np.ndarray, slope: float) -> np.ndarray:
    z = centers - D0_MASS
    return unit_norm(np.maximum(1.0 + slope * z, 1.0e-6))


def unpack_params(params: np.ndarray, include_swap: bool) -> dict[str, float]:
    if include_swap:
        signal_yield, mu, sigma1, sigma_delta, frac1, swap_fraction, background_yield, slope = params
    else:
        signal_yield, mu, sigma1, sigma_delta, frac1, background_yield, slope = params
        swap_fraction = 0.0
    return {
        "signal_yield": float(signal_yield),
        "mu_GeV": float(mu),
        "sigma1_GeV": float(sigma1),
        "sigma2_GeV": float(sigma1 + sigma_delta),
        "frac1": float(frac1),
        "swap_fraction": float(swap_fraction),
        "swap_yield": float(signal_yield * swap_fraction),
        "background_yield": float(background_yield),
        "background_slope": float(slope),
    }


def fit_model_counts(
    centers: np.ndarray,
    params: np.ndarray,
    background: str,
    include_swap: bool,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict[str, float]]:
    parsed = unpack_params(params, include_swap)
    signal_shape = double_gaussian_unit(
        centers,
        parsed["mu_GeV"],
        parsed["sigma1_GeV"],
        parsed["sigma2_GeV"],
        parsed["frac1"],
    )
    swap_shape = gaussian_unit(centers, SWAP_FALLBACK["mean_GeV"], SWAP_FALLBACK["sigma_GeV"])
    if background == "exponential":
        background_shape = exp_unit(centers, parsed["background_slope"])
    elif background == "positive_linear":
        background_shape = positive_linear_unit(centers, parsed["background_slope"])
    else:
        raise ValueError(f"unknown background: {background}")
    signal = parsed["signal_yield"] * signal_shape
    swapped = parsed["swap_yield"] * swap_shape if include_swap else np.zeros_like(signal)
    background_counts = parsed["background_yield"] * background_shape
    return signal + swapped + background_counts, signal, swapped, background_counts, parsed


def fit_variant(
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
        upper = np.asarray([max_yield, 1.890, 0.025, 0.045, 0.95, SWAP_FALLBACK["max_fraction_of_signal"], max_yield, 30.0])
    else:
        lower = np.asarray([0.0, 1.840, 0.004, 0.002, 0.05, 0.0, -30.0])
        upper = np.asarray([max_yield, 1.890, 0.025, 0.045, 0.95, max_yield, 30.0])

    def residuals(params: np.ndarray) -> np.ndarray:
        model, *_ = fit_model_counts(centers, params, background, include_swap)
        return (model - counts) / err

    signal_guesses = [max(total * 0.20, 3.0), max(total * 0.35, 5.0)]
    mu_guesses = [D0_MASS, 1.862, 1.867]
    sigma_guesses = [(0.008, 0.012), (0.010, 0.018), (0.012, 0.024)]
    frac_guesses = [0.60, 0.80]
    slope_guesses = [-5.0, 0.0, 5.0]
    best = None
    for signal_guess in signal_guesses:
        for mu_guess in mu_guesses:
            for sigma1_guess, sigma_delta_guess in sigma_guesses:
                for frac_guess in frac_guesses:
                    for slope_guess in slope_guesses:
                        background_guess = max(total - signal_guess, total * 0.30, 1.0)
                        if include_swap:
                            guess = np.asarray(
                                [
                                    signal_guess,
                                    mu_guess,
                                    sigma1_guess,
                                    sigma_delta_guess,
                                    frac_guess,
                                    0.05,
                                    background_guess,
                                    slope_guess,
                                ]
                            )
                        else:
                            guess = np.asarray(
                                [
                                    signal_guess,
                                    mu_guess,
                                    sigma1_guess,
                                    sigma_delta_guess,
                                    frac_guess,
                                    background_guess,
                                    slope_guess,
                                ]
                            )
                        guess = np.minimum(np.maximum(guess, lower + 1.0e-8), upper - 1.0e-8)
                        result = least_squares(
                            residuals,
                            guess,
                            bounds=(lower, upper),
                            method="trf",
                            loss="linear",
                            max_nfev=5000,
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
    model, signal, swapped, background_counts, parsed = fit_model_counts(centers, result.x, background, include_swap)
    pulls = (counts - model) / err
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
        "variant": name,
        "background": background,
        "include_swap": include_swap,
        "fit_status": "converged" if result.success else "optimizer_stopped",
        "optimizer": "scipy.optimize.least_squares",
        "optimizer_status": int(result.status),
        "optimizer_message": str(result.message),
        "n_function_evaluations": int(result.nfev),
        "parameters": parsed,
        "mu_GeV": parsed["mu_GeV"],
        "sigma1_GeV": parsed["sigma1_GeV"],
        "sigma2_GeV": parsed["sigma2_GeV"],
        "frac1": parsed["frac1"],
        "background_slope": parsed["background_slope"],
        "signal_shape": [float(value) for value in signal / parsed["signal_yield"]] if parsed["signal_yield"] > 0 else [0.0 for _ in signal],
        "swap_shape": [float(value) for value in swapped / parsed["swap_yield"]] if include_swap and parsed["swap_yield"] > 0 else ([0.0 for _ in signal] if include_swap else None),
        "model_counts": [float(value) for value in model],
        "signal_counts": [float(value) for value in signal],
        "swapped_counts": [float(value) for value in swapped],
        "background_counts": [float(value) for value in background_counts],
        "pulls": [float(value) for value in pulls],
        "chi2": chi2,
        "ndof": ndof,
        "chi2_ndof": chi2 / ndof,
        "p_value": chi2_sf(chi2, ndof),
        "covariance": cov.tolist() if cov is not None else None,
        "signal_yield": parsed["signal_yield"],
        "signal_yield_uncertainty": yield_unc,
        "swap_fraction": parsed["swap_fraction"],
        "swap_yield": parsed["swap_yield"],
        "background_yield": parsed["background_yield"],
    }


def fit_bin(masses: np.ndarray) -> dict[str, object]:
    edges = np.arange(MASS_LOW, MASS_HIGH + 0.5 * BIN_WIDTH, BIN_WIDTH)
    counts, _ = np.histogram(masses, bins=edges)
    centers = 0.5 * (edges[:-1] + edges[1:])
    counts = counts.astype(float)
    variants = [
        fit_variant(centers, counts, "nominal_exponential_with_swapped_fallback", "exponential", True),
        fit_variant(centers, counts, "alternate_positive_linear_with_swapped_fallback", "positive_linear", True),
        fit_variant(centers, counts, "no_swapped_exponential_crosscheck", "exponential", False),
    ]
    nominal = variants[0]
    return {
        "edges": [float(value) for value in edges],
        "centers": [float(value) for value in centers],
        "counts": [float(value) for value in counts],
        "nominal": nominal,
        "variants": variants,
    }


def fit_status(row: dict[str, object]) -> str:
    nominal = row["fit"]["nominal"]
    if nominal.get("fit_status") != "converged":
        return "failed"
    unc = nominal.get("signal_yield_uncertainty")
    if unc is None or not math.isfinite(float(unc)) or float(unc) <= 0.0:
        return "converged_positive_yield_uncertainty_limited"
    if float(nominal["signal_yield"]) <= 0:
        return "failed_nonpositive_yield"
    return "converged_positive_yield"


def parameter_cautions(row: dict[str, object]) -> list[str]:
    nominal = row["fit"]["nominal"]
    cautions: list[str] = []
    if row["fit_range_candidates"] < 100:
        cautions.append("statistics limited reduced-table bin")
    if nominal.get("fit_status") == "converged":
        if abs(float(nominal.get("swap_yield") or 0.0)) < 1.0e-3:
            cautions.append("swapped fallback fitted numerically to zero")
        if float(nominal.get("frac1") or 0.0) > 0.94:
            cautions.append("double-Gaussian fraction near upper bound")
        if float(nominal.get("sigma1_GeV") or 1.0) < 0.0045:
            cautions.append("narrow Gaussian width near lower bound")
    return cautions


def run_smoke_test(all_bins: bool = False) -> dict[str, object]:
    data = load_candidates()
    cuts_by_bin = load_recommended_cuts()
    readiness = read_json(READINESS_JSON)
    priority_bins = readiness.get("priority_bins_for_smoke_test", ["pt2_5_absy0_1", "pt5_8_absy1_2"])
    selected_bins = list(KIN_BINS) if all_bins else priority_bins
    rows = []
    for bin_name in selected_bins:
        kin = KIN_BINS[bin_name]
        source = bin_mask(data, kin) & event_mask(data, kin)
        selected = source & cut_mask(data, cuts_by_bin[bin_name])
        mass_window = selected & (data["mass"] >= MASS_LOW) & (data["mass"] <= MASS_HIGH)
        masses = data["mass"][mass_window]
        fit = fit_bin(masses)
        row = {
            "kinematic_bin": bin_name,
            "source_candidates_before_topology": int(np.count_nonzero(source)),
            "selected_candidates": int(np.count_nonzero(selected)),
            "fit_range_candidates": int(len(masses)),
            "cuts": cuts_by_bin[bin_name],
            "fit": fit,
        }
        row["smoke_status"] = fit_status(row)
        if row["smoke_status"] == "converged_positive_yield" and row["fit_range_candidates"] < 100:
            row["smoke_status"] = "converged_positive_yield_statistics_limited"
        row["parameter_cautions"] = parameter_cautions(row)
        rows.append(row)
    status = "completed_with_limitations"
    if any(row["smoke_status"].startswith("failed") for row in rows):
        status = "partial_or_failed_with_limitations"
    scope = (
        "all-bin reduced-table final-style raw-yield diagnostic only"
        if all_bins
        else "reduced-table final-style raw-yield smoke test only"
    )
    return {
        "status": status,
        "scope": scope,
        "all_bins_requested": all_bins,
        "bin_selection": "all six reduced-table analysis bins" if all_bins else "priority promoted-cut bins",
        "model": {
            "signal": "double Gaussian with shared mean",
            "nominal_background": "exponential",
            "alternate_background": "positive linear-shape background",
            "swapped_component": "single Gaussian fallback",
            "swapped_fallback": SWAP_FALLBACK,
            "fit_range_GeV": [MASS_LOW, MASS_HIGH],
            "bin_width_GeV": BIN_WIDTH,
            "yield_uncertainty": "local covariance from the bounded SciPy least-squares Jacobian; does not include full systematic or model-selection uncertainty",
        },
        "limitations": [
            "uses reduced candidate table, not canonical full forest production",
            "uses bounded scipy.optimize.least_squares smoke fits, not RooFit workspaces",
            "uses a broad swapped-component fallback because no local MC swapped template is available",
            "nominal swapped fallback yields fit numerically to zero in the current reduced-table smoke test",
            "not efficiency corrected, trigger corrected, luminosity normalized, prompt-fraction corrected, or systematic complete",
        ],
        "priority_bins": priority_bins,
        "selected_bins": selected_bins,
        "bins": rows,
        "inputs": {
            "candidate_table": rel(CANDIDATE_CSV),
            "recommendations_csv": rel(RECOMMENDATIONS_CSV),
            "readiness_json": rel(READINESS_JSON),
        },
        "hashes": {
            "candidate_table": sha256(CANDIDATE_CSV),
            "recommendations_csv": sha256(RECOMMENDATIONS_CSV),
            "readiness_json": sha256(READINESS_JSON),
        },
        "next_exact_check": "Run the same final-style fit on the canonical skim with a real MC-derived swapped template, starting from master_agent/forest_to_skim_run_2026-06-16/produced_skims/data_merged_d0_candidate_events.root, and save per-bin fit workspaces plus pull plots for the priority bins before extending to all final bins.",
    }


def write_summary(result: dict[str, object]) -> None:
    fields = [
        "kinematic_bin",
        "smoke_status",
        "source_candidates_before_topology",
        "selected_candidates",
        "fit_range_candidates",
        "signal_yield",
        "signal_yield_uncertainty",
        "mu_GeV",
        "sigma1_MeV",
        "sigma2_MeV",
        "frac1",
        "swap_yield",
        "chi2_ndof",
        "p_value",
        "alternate_signal_yield",
        "no_swapped_signal_yield",
        "parameter_cautions",
    ]
    with OUT_SUMMARY.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in result["bins"]:
            nominal = row["fit"]["nominal"]
            alt = row["fit"]["variants"][1]
            no_swap = row["fit"]["variants"][2]
            writer.writerow(
                {
                    "kinematic_bin": row["kinematic_bin"],
                    "smoke_status": row["smoke_status"],
                    "source_candidates_before_topology": row["source_candidates_before_topology"],
                    "selected_candidates": row["selected_candidates"],
                    "fit_range_candidates": row["fit_range_candidates"],
                    "signal_yield": nominal.get("signal_yield"),
                    "signal_yield_uncertainty": nominal.get("signal_yield_uncertainty"),
                    "mu_GeV": nominal.get("mu_GeV"),
                    "sigma1_MeV": 1000.0 * float(nominal["sigma1_GeV"]) if nominal.get("sigma1_GeV") is not None else None,
                    "sigma2_MeV": 1000.0 * float(nominal["sigma2_GeV"]) if nominal.get("sigma2_GeV") is not None else None,
                    "frac1": nominal.get("frac1"),
                    "swap_yield": nominal.get("swap_yield"),
                    "chi2_ndof": nominal.get("chi2_ndof"),
                    "p_value": nominal.get("p_value"),
                    "alternate_signal_yield": alt.get("signal_yield"),
                    "no_swapped_signal_yield": no_swap.get("signal_yield"),
                    "parameter_cautions": "; ".join(row["parameter_cautions"]),
                }
            )


def model_components(fit: dict[str, object]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    total = np.asarray(fit["model_counts"], dtype=float)
    signal = float(fit["signal_yield"]) * np.asarray(fit["signal_shape"], dtype=float)
    if fit.get("include_swap"):
        swapped = float(fit["swap_yield"]) * np.asarray(fit["swap_shape"], dtype=float)
    else:
        swapped = np.zeros_like(signal)
    background = np.maximum(total - signal - swapped, 0.0)
    return total, signal, swapped, background


def sx(x: float, x0: float, width: float) -> float:
    return x0 + (x - MASS_LOW) / (MASS_HIGH - MASS_LOW) * width


def sy(y: float, y0: float, height: float, y_max: float) -> float:
    return y0 + y / y_max * height


def draw_polyline(c: canvas.Canvas, xs: np.ndarray, ys: np.ndarray, x0: float, y0: float, width: float, height: float, y_max: float, color: colors.Color, dash: tuple[int, int] | None = None) -> None:
    c.setStrokeColor(color)
    c.setLineWidth(1.5)
    if dash:
        c.setDash(dash[0], dash[1])
    else:
        c.setDash()
    path = c.beginPath()
    for i, (xv, yv) in enumerate(zip(xs, ys)):
        px = sx(float(xv), x0, width)
        py = sy(float(yv), y0, height, y_max)
        if i == 0:
            path.moveTo(px, py)
        else:
            path.lineTo(px, py)
    c.drawPath(path)
    c.setDash()


def wrap(text: str, font: str, size: float, width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else current + " " + word
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_wrapped(c: canvas.Canvas, text: str, x: float, y: float, width: float, size: float = 8.5, leading: float = 11.0) -> float:
    c.setFont("Helvetica", size)
    for line in wrap(text, "Helvetica", size, width):
        c.drawString(x, y, line)
        y -= leading
    return y


def compact_status(status: str) -> str:
    if status == "converged_positive_yield":
        return "converged"
    if status == "converged_positive_yield_statistics_limited":
        return "stat-limited"
    if status == "converged_positive_yield_uncertainty_limited":
        return "unc-limited"
    return status.replace("converged_positive_yield_", "")


def draw_fit_page(c: canvas.Canvas, row: dict[str, object], page: int, all_bins: bool = False) -> None:
    width, height = letter
    margin = 0.62 * inch
    c.setFont("Helvetica-Bold", 15)
    c.setFillColor(colors.HexColor("#17212b"))
    page_title = "Final-Style Raw-Yield All-Bin Diagnostic" if all_bins else "Final-Style Raw-Yield Smoke Test"
    c.drawString(margin, height - 0.60 * inch, f"{page_title}: {row['kinematic_bin']}")
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#66717f"))
    c.drawRightString(width - margin, height - 0.58 * inch, f"Page {page}")
    c.setStrokeColor(colors.HexColor("#cfd6de"))
    c.line(margin, height - 0.75 * inch, width - margin, height - 0.75 * inch)

    fit = row["fit"]["nominal"]
    centers = np.asarray(row["fit"]["centers"], dtype=float)
    counts = np.asarray(row["fit"]["counts"], dtype=float)
    total, signal, swapped, background = model_components(fit)
    x0 = margin
    plot_y = 2.80 * inch
    plot_w = width - 2 * margin
    plot_h = 3.05 * inch
    pull_y = 1.45 * inch
    pull_h = 0.85 * inch
    y_max = max(float(np.max(counts)) if len(counts) else 1.0, float(np.max(total)) if len(total) else 1.0, 1.0) * 1.22

    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor("#d4d9df"))
    c.rect(x0, plot_y, plot_w, plot_h, fill=1, stroke=1)
    edges = np.asarray(row["fit"]["edges"], dtype=float)
    for left, right, count in zip(edges[:-1], edges[1:], counts):
        bx = sx(float(left), x0, plot_w)
        bw = max(0.35, sx(float(right), x0, plot_w) - bx - 0.15)
        c.setFillColor(colors.HexColor("#d9e8f6"))
        c.rect(bx, plot_y, bw, sy(float(count), plot_y, plot_h, y_max) - plot_y, fill=1, stroke=0)
    for frac in [0.25, 0.50, 0.75, 1.0]:
        yy = sy(y_max * frac, plot_y, plot_h, y_max)
        c.setStrokeColor(colors.HexColor("#edf1f5"))
        c.line(x0, yy, x0 + plot_w, yy)
        c.setFillColor(colors.HexColor("#66717f"))
        c.setFont("Helvetica", 7)
        c.drawRightString(x0 - 4, yy - 2, f"{y_max * frac:.0f}")

    draw_polyline(c, centers, total, x0, plot_y, plot_w, plot_h, y_max, colors.HexColor("#b91c1c"))
    draw_polyline(c, centers, background, x0, plot_y, plot_w, plot_h, y_max, colors.HexColor("#4b5563"), (3, 3))
    draw_polyline(c, centers, signal, x0, plot_y, plot_w, plot_h, y_max, colors.HexColor("#2563eb"), (2, 2))
    draw_polyline(c, centers, swapped, x0, plot_y, plot_w, plot_h, y_max, colors.HexColor("#7c3aed"), (5, 3))
    c.setStrokeColor(colors.HexColor("#111827"))
    c.setLineWidth(0.8)
    c.line(sx(D0_MASS, x0, plot_w), plot_y, sx(D0_MASS, x0, plot_w), plot_y + plot_h)

    c.setFillColor(colors.HexColor("#111827"))
    c.setFont("Helvetica", 8)
    for tick in np.arange(1.70, 2.001, 0.05):
        tx = sx(float(tick), x0, plot_w)
        c.line(tx, plot_y, tx, plot_y - 3)
        c.drawCentredString(tx, plot_y - 12, f"{tick:.2f}")
    c.drawCentredString(x0 + plot_w / 2.0, plot_y - 27, "m(K pi) [GeV]")

    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor("#d4d9df"))
    c.rect(x0, pull_y, plot_w, pull_h, fill=1, stroke=1)
    pulls = np.asarray(fit["pulls"], dtype=float)
    pull_max = max(4.0, float(np.max(np.abs(pulls))) if len(pulls) else 1.0)
    zero = pull_y + pull_h / 2.0
    c.setStrokeColor(colors.HexColor("#9ca3af"))
    c.line(x0, zero, x0 + plot_w, zero)
    c.setFillColor(colors.HexColor("#2f855a"))
    bar_w = plot_w / len(pulls)
    for center, pull in zip(centers, pulls):
        px = sx(float(center), x0, plot_w)
        py = zero + float(pull) / pull_max * (pull_h / 2.0)
        c.rect(px - bar_w * 0.35, min(zero, py), bar_w * 0.7, abs(py - zero), fill=1, stroke=0)
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#66717f"))
    c.drawString(x0, pull_y + pull_h + 4, "Pulls")

    y = height - 0.98 * inch
    c.setFont("Helvetica", 9)
    c.setFillColor(colors.HexColor("#202b35"))
    fit_scope = "Reduced-table diagnostic fit" if all_bins else "Reduced-table smoke fit"
    y = draw_wrapped(
        c,
        f"{fit_scope} with double-Gaussian shared-mean signal, nominal exponential background, and a broad single-Gaussian swapped fallback constrained below 20% of the signal yield.",
        margin,
        y,
        plot_w,
        8.7,
        11,
    )
    y -= 4
    unc = fit.get("signal_yield_uncertainty")
    unc_text = f"{float(unc):.1f}" if unc is not None else "n/a"
    lines = [
        f"Status: {row['smoke_status']}; selected candidates: {row['selected_candidates']}; fit-range candidates: {row['fit_range_candidates']}",
        f"Yield: {float(fit['signal_yield']):.1f} +/- {unc_text}; mu: {float(fit['mu_GeV']):.5f} GeV; sigma1/sigma2: {1000.0 * float(fit['sigma1_GeV']):.1f}/{1000.0 * float(fit['sigma2_GeV']):.1f} MeV; frac1: {float(fit['frac1']):.2f}",
        f"Swap fallback yield: {float(fit['swap_yield']):.1f}; chi2/ndof: {float(fit['chi2_ndof']):.2f}; p-value: {float(fit['p_value']):.3f}",
    ]
    for line in lines:
        c.drawString(margin, y, line)
        y -= 11
    c.showPage()


def write_pdf(result: dict[str, object]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT_PDF), pagesize=letter)
    width, height = letter
    margin = 0.65 * inch
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(colors.HexColor("#17212b"))
    title = "D0 Final-Style Raw-Yield All-Bin Diagnostic" if result.get("all_bins_requested") else "D0 Final-Style Raw-Yield Smoke Test"
    c.drawString(margin, height - 0.72 * inch, title)
    c.setFont("Helvetica", 9.5)
    c.setFillColor(colors.HexColor("#202b35"))
    y = height - 1.08 * inch
    scope_sentence = (
        "This PDF is a reduced-table all-bin diagnostic, not the final raw-yield extraction. It checks how the final-style components behave across the six available D0 pT/y bins before the canonical production and RooFit workspace layer exists."
        if result.get("all_bins_requested")
        else "This PDF is a reduced-table smoke test, not the final raw-yield extraction. It checks whether the two priority promoted-cut bins can be fit with final-style components before the canonical production and RooFit workspace layer exists."
    )
    for paragraph in [
        scope_sentence,
        "The nominal model uses a double-Gaussian shared-mean signal, exponential combinatorial background, and a broad single-Gaussian swapped fallback. The fallback is explicitly constrained because no local MC swapped template is available.",
    ]:
        y = draw_wrapped(c, paragraph, margin, y, width - 2 * margin, 9.5, 12.0)
        y -= 8
    rows_y = y - 8
    c.setFont("Helvetica-Bold", 8)
    headers = ["Bin", "Status", "N", "Yield", "Unc", "chi2/ndof"]
    col_x = [margin, margin + 1.35 * inch, margin + 3.05 * inch, margin + 3.65 * inch, margin + 4.35 * inch, margin + 5.00 * inch]
    for x, header in zip(col_x, headers):
        c.drawString(x, rows_y, header)
    c.setFont("Helvetica", 8)
    rows_y -= 12
    for row in result["bins"]:
        fit = row["fit"]["nominal"]
        values = [
            row["kinematic_bin"],
            compact_status(str(row["smoke_status"])),
            str(row["fit_range_candidates"]),
            f"{float(fit['signal_yield']):.1f}",
            f"{float(fit['signal_yield_uncertainty']):.1f}" if fit.get("signal_yield_uncertainty") is not None else "n/a",
            f"{float(fit['chi2_ndof']):.2f}",
        ]
        for x, value in zip(col_x, values):
            c.drawString(x, rows_y, value)
        rows_y -= 12
    c.showPage()
    for i, row in enumerate(result["bins"], start=2):
        draw_fit_page(c, row, i, bool(result.get("all_bins_requested")))
    c.save()
    OUT_PDF_SHA.write_text(f"{sha256(OUT_PDF)}  {rel(OUT_PDF)}\n")


def write_report(result: dict[str, object]) -> None:
    title = (
        "# D0 Final-Style Raw-Yield All-Bin Diagnostic Reviewer Report"
        if result.get("all_bins_requested")
        else "# D0 Final-Style Raw-Yield Smoke-Test Reviewer Report"
    )
    decision_text = (
        "The all-bin diagnostic is accepted only as a reduced-table implementation and stability check. It shows where final-style components converge across the six available D0 pT/y bins, but it is not a final raw-yield extraction."
        if result.get("all_bins_requested")
        else "The smoke test is accepted only as a reduced-table implementation check. It shows whether the two priority promoted-cut bins can be fit with final-style components, but it is not a final raw-yield extraction."
    )
    lines = [
        title,
        "",
        "## Decision",
        "",
        f"Status: {result['status']}",
        "",
        decision_text,
        "",
        "## Results",
        "",
        "| Bin | Status | N fit | Signal yield | Yield unc | mu GeV | chi2/ndof | Alternate yield | No-swap yield |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in result["bins"]:
        nominal = row["fit"]["nominal"]
        alt = row["fit"]["variants"][1]
        no_swap = row["fit"]["variants"][2]
        unc = nominal.get("signal_yield_uncertainty")
        unc_text = f"{float(unc):.1f}" if unc is not None else "n/a"
        lines.append(
            f"| `{row['kinematic_bin']}` | `{row['smoke_status']}` | {row['fit_range_candidates']} | "
            f"{float(nominal['signal_yield']):.1f} | {unc_text} | "
            f"{float(nominal['mu_GeV']):.5f} | {float(nominal['chi2_ndof']):.2f} | "
            f"{float(alt['signal_yield']):.1f} | {float(no_swap['signal_yield']):.1f} |"
        )
    lines.extend(["", "## Per-Bin Cautions", ""])
    for row in result["bins"]:
        cautions = "; ".join(row["parameter_cautions"]) or "none"
        lines.append(f"- `{row['kinematic_bin']}`: {cautions}.")
    lines.extend(
        [
            "",
            "## Reviewer Findings",
            "",
            "- The fit objects use the requested final-style components in a bounded SciPy least-squares smoke-test form.",
            "- The swapped component is not final: it is a documented broad fallback constrained below 20% of the signal yield because no local MC swapped template is available, and it often fits numerically to zero in the current nominal bins.",
            "- Bins with fewer than 100 fit-range candidates are explicitly marked statistics-limited even when the smoke fit converges.",
            "- Low-statistics bins or bins with fit parameters near bounds should be treated as plumbing checks rather than stable analysis results.",
            "- The yield uncertainties are local covariance estimates from the optimizer Jacobian and do not include final systematic uncertainty.",
            "- These products must not replace RooFit workspaces, canonical forest production, efficiency corrections, luminosity/trigger corrections, prompt-fraction treatment, or systematic variations.",
            "",
            "## Next Exact Check",
            "",
            result["next_exact_check"],
            "",
            "## Artifacts",
            "",
            f"- Summary CSV: `{rel(OUT_SUMMARY)}`",
            f"- Fit objects JSON: `{rel(OUT_FIT_OBJECTS)}`",
            f"- Smoke-test PDF: `{rel(OUT_PDF)}`",
            f"- Reviewer report: `{rel(OUT_REPORT)}`",
            "",
            "## Hashes",
            "",
            f"- Candidate table: `{result['hashes']['candidate_table']}`",
            f"- Recommendations CSV: `{result['hashes']['recommendations_csv']}`",
            f"- Readiness JSON: `{result['hashes']['readiness_json']}`",
        ]
    )
    OUT_REPORT.write_text("\n".join(lines) + "\n")


def main() -> None:
    global OUT_SUMMARY, OUT_FIT_OBJECTS, OUT_REPORT, OUT_PDF, OUT_PDF_SHA
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--all-bins",
        action="store_true",
        help="write separate all-bin reduced-table diagnostic outputs instead of the default priority-bin smoke test",
    )
    args = parser.parse_args()
    if args.all_bins:
        OUT_SUMMARY = ALL_BIN_OUT_SUMMARY
        OUT_FIT_OBJECTS = ALL_BIN_OUT_FIT_OBJECTS
        OUT_REPORT = ALL_BIN_OUT_REPORT
        OUT_PDF = ALL_BIN_OUT_PDF
        OUT_PDF_SHA = ALL_BIN_OUT_PDF_SHA
    DERIVED.mkdir(parents=True, exist_ok=True)
    REVIEWER.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = run_smoke_test(all_bins=args.all_bins)
    OUT_FIT_OBJECTS.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    write_summary(result)
    write_pdf(result)
    write_report(result)
    print(
        json.dumps(
            {
                "status": result["status"],
                "summary": rel(OUT_SUMMARY),
                "fit_objects": rel(OUT_FIT_OBJECTS),
                "pdf": rel(OUT_PDF),
                "report": rel(OUT_REPORT),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
