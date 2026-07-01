#!/usr/bin/env python3
"""Fit priority D0 bins with local MC-derived signal and swapped templates.

This is closer to the analysis-note yield model than the analytic smoke test, but it
is still a limited local check: the templates come from capped pThat0 candidate MC and
are not pThat stitched, reweighted, or canonical final production.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import awkward as ak
import numpy as np
import uproot
from scipy.optimize import least_squares
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
SKIM_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "produced_skims"
DERIVED = RUN_DIR / "derived_datasets"
REVIEWER = RUN_DIR / "reviewer"
OUT_DIR = WORKDIR / "output" / "pdf"

DATA_ROOT = SKIM_DIR / "data_merged_d0_candidate_events.root"
MC_ROOTS = sorted(SKIM_DIR.glob("mc_*_candidate_events.root"))
RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
SMOKE_SUMMARY_CSV = DERIVED / "d0_final_style_raw_yield_smoke_test_summary.csv"

OUT_SUMMARY = DERIVED / "d0_mc_template_raw_yield_check_summary.csv"
OUT_FIT_OBJECTS = DERIVED / "d0_mc_template_raw_yield_check_fit_objects.json"
OUT_REPORT = REVIEWER / "d0_mc_template_raw_yield_check_reviewer_report.md"
OUT_PDF = OUT_DIR / "d0_mc_template_raw_yield_check.pdf"
OUT_PDF_SHA = OUT_DIR / "d0_mc_template_raw_yield_check.sha256.txt"

D0_MASS = 1.86484
MASS_LOW = 1.70
MASS_HIGH = 2.00
BIN_WIDTH = 0.005
PRIORITY_BINS = {
    "pt2_5_absy0_1": {"pt": (2.0, 5.0), "abs_y": (0.0, 1.0)},
    "pt5_8_absy1_2": {"pt": (5.0, 8.0), "abs_y": (1.0, 2.0)},
}

BRANCHES_CANDIDATE = [
    "Dmass",
    "Dpt",
    "Dy",
    "Dalpha",
    "Ddtheta",
    "Dchi2cl",
    "DsvpvDistance",
    "DsvpvDisErr",
    "Dtrk1Pt",
    "Dtrk2Pt",
]
BRANCHES_DATA = BRANCHES_CANDIDATE + [
    "selectedVtxFilter",
    "cscTightHalo2015Filter",
    "ClusterCompatibilityFilter",
    "nVtx",
    "ZDCgammaN",
    "isL1ZDCOr",
    "isL1ZDCXORJet8",
    "HFEMaxPlus",
]
BRANCHES_MC = BRANCHES_CANDIDATE + [
    "Dgen",
    "DisSignalCalc",
    "DisSignalCalcPrompt",
    "DisSignalCalcFeeddown",
]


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


def cut_values(text: str) -> dict[str, float]:
    out = {}
    for piece in text.split(";"):
        item = piece.strip()
        if item.startswith("alpha<"):
            out["alpha"] = float(item.split("<", 1)[1])
        elif item.startswith("dls3d>"):
            out["dls3d"] = float(item.split(">", 1)[1])
        elif item.startswith("vprob>"):
            out["vprob"] = float(item.split(">", 1)[1])
        elif item.startswith("dtheta<"):
            out["dtheta"] = float(item.split("<", 1)[1])
        elif item.startswith("min_trk_pt>"):
            out["min_trk_pt"] = float(item.split(">", 1)[1])
    return out


def recommended_cuts() -> dict[str, dict[str, float]]:
    out = {}
    for row in read_csv(RECOMMENDATIONS_CSV):
        if row.get("component") == "d0_topology":
            out[row["scope"]] = cut_values(row["recommended_value"])
    return out


def local_template(values: np.ndarray, bins: np.ndarray, smooth: float = 0.5) -> np.ndarray:
    hist, _ = np.histogram(values, bins=bins)
    hist = hist.astype(float) + smooth
    total = float(np.sum(hist))
    return hist / total if total > 0.0 else np.ones(len(bins) - 1) / (len(bins) - 1)


def template_moments(values: np.ndarray, template: np.ndarray, centers: np.ndarray) -> dict[str, float | int]:
    if len(values) == 0:
        return {"entries": 0, "mean_GeV": None, "rms_MeV": None, "template_peak_GeV": None}
    return {
        "entries": int(len(values)),
        "mean_GeV": float(np.mean(values)),
        "rms_MeV": float(np.std(values) * 1000.0),
        "template_peak_GeV": float(centers[int(np.argmax(template))]),
    }


def topology_mask(arr: dict[str, ak.Array], cuts: dict[str, float]) -> ak.Array:
    dls = arr["DsvpvDistance"] / arr["DsvpvDisErr"]
    minpt = ak.where(arr["Dtrk1Pt"] < arr["Dtrk2Pt"], arr["Dtrk1Pt"], arr["Dtrk2Pt"])
    return (
        (arr["Dalpha"] < cuts["alpha"])
        & (dls > cuts["dls3d"])
        & (arr["Dchi2cl"] > cuts["vprob"])
        & (arr["Ddtheta"] < cuts["dtheta"])
        & (minpt > cuts["min_trk_pt"])
    )


def kinematic_mask(arr: dict[str, ak.Array], bin_name: str) -> ak.Array:
    cfg = PRIORITY_BINS[bin_name]
    pt_low, pt_high = cfg["pt"]
    y_low, y_high = cfg["abs_y"]
    return (
        (arr["Dmass"] >= MASS_LOW)
        & (arr["Dmass"] <= MASS_HIGH)
        & (arr["Dpt"] >= pt_low)
        & (arr["Dpt"] < pt_high)
        & (abs(arr["Dy"]) >= y_low)
        & (abs(arr["Dy"]) < y_high)
    )


def data_event_mask(arr: dict[str, ak.Array], bin_name: str) -> ak.Array:
    pt_low, _ = PRIORITY_BINS[bin_name]["pt"]
    trigger = arr["isL1ZDCOr"] if pt_low < 5.0 else arr["isL1ZDCXORJet8"]
    return (
        arr["selectedVtxFilter"]
        & arr["cscTightHalo2015Filter"]
        & arr["ClusterCompatibilityFilter"]
        & (arr["nVtx"] <= 3)
        & arr["ZDCgammaN"]
        & trigger
        & (arr["HFEMaxPlus"] < 9.2)
    )


def selected_data_masses(bin_name: str, cuts: dict[str, float]) -> np.ndarray:
    arr = uproot.open(f"{DATA_ROOT}:Tree").arrays(BRANCHES_DATA, library="ak")
    event_mask = data_event_mask(arr, bin_name)
    event_selected = {key: arr[key][event_mask] for key in arr.fields}
    mask = kinematic_mask(event_selected, bin_name) & topology_mask(event_selected, cuts)
    return ak.to_numpy(ak.flatten(event_selected["Dmass"][mask]))


def selected_mc_masses(bin_name: str, cuts: dict[str, float]) -> dict[str, np.ndarray | dict[str, int]]:
    signal_parts = []
    swapped_parts = []
    other_parts = []
    file_entries = {}
    for path in MC_ROOTS:
        arr = uproot.open(f"{path}:Tree").arrays(BRANCHES_MC, library="ak")
        mask = kinematic_mask(arr, bin_name) & topology_mask(arr, cuts)
        signal_mask = mask & arr["DisSignalCalc"]
        swapped_mask = mask & (arr["Dgen"] == 23344) & (~arr["DisSignalCalc"])
        other_mask = mask & (~arr["DisSignalCalc"]) & (arr["Dgen"] != 23344)
        signal = ak.to_numpy(ak.flatten(arr["Dmass"][signal_mask]))
        swapped = ak.to_numpy(ak.flatten(arr["Dmass"][swapped_mask]))
        other = ak.to_numpy(ak.flatten(arr["Dmass"][other_mask]))
        signal_parts.append(signal)
        swapped_parts.append(swapped)
        other_parts.append(other)
        file_entries[path.name] = int(len(signal) + len(swapped) + len(other))
    return {
        "signal": np.concatenate(signal_parts) if signal_parts else np.asarray([], dtype=float),
        "swapped": np.concatenate(swapped_parts) if swapped_parts else np.asarray([], dtype=float),
        "other": np.concatenate(other_parts) if other_parts else np.asarray([], dtype=float),
        "file_entries": file_entries,
    }


def exp_template(centers: np.ndarray, slope: float) -> np.ndarray:
    vals = np.exp(slope * (centers - D0_MASS))
    total = float(np.sum(vals))
    return vals / total


def positive_linear_template(centers: np.ndarray, slope: float) -> np.ndarray:
    vals = np.maximum(1.0 + slope * (centers - D0_MASS), 1.0e-6)
    total = float(np.sum(vals))
    return vals / total


def fit_with_templates(
    counts: np.ndarray,
    centers: np.ndarray,
    signal_template: np.ndarray,
    swapped_template: np.ndarray,
    background_kind: str,
) -> dict[str, object]:
    err = np.sqrt(np.maximum(counts.astype(float), 1.0))
    total = max(float(np.sum(counts)), 1.0)
    max_yield = max(3.0 * total, 20.0)
    lower = np.asarray([0.0, 0.0, 0.0, -30.0])
    upper = np.asarray([max_yield, max_yield, max_yield, 30.0])

    def model(params: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        signal_yield, swapped_yield, background_yield, slope = params
        if background_kind == "exponential":
            bkg_template = exp_template(centers, slope)
        elif background_kind == "positive_linear":
            bkg_template = positive_linear_template(centers, slope)
        else:
            raise ValueError(background_kind)
        values = signal_yield * signal_template + swapped_yield * swapped_template + background_yield * bkg_template
        return values, bkg_template

    def residuals(params: np.ndarray) -> np.ndarray:
        values, _ = model(params)
        return (values - counts) / err

    best = None
    for sig_frac in (0.15, 0.25, 0.40):
        for swap_frac in (0.02, 0.10, 0.30):
            for slope in (-5.0, 0.0, 5.0):
                guess_signal = max(total * sig_frac, 1.0)
                guess = np.asarray([
                    guess_signal,
                    max(total * swap_frac, 0.1),
                    max(total - guess_signal, 1.0),
                    slope,
                ])
                result = least_squares(residuals, guess, bounds=(lower, upper), method="trf", max_nfev=5000)
                chi2 = float(np.sum(result.fun * result.fun))
                if best is None or chi2 < best[0]:
                    best = (chi2, result)
    assert best is not None
    chi2, result = best
    values, bkg_template = model(result.x)
    data_integral = float(np.sum(counts))
    model_integral = float(np.sum(values))
    pulls = (counts - values) / err
    ndof = max(1, len(counts) - len(result.x))
    cov = None
    try:
        cov = np.linalg.pinv(result.jac.T.dot(result.jac)) * max(1.0, chi2 / ndof)
    except np.linalg.LinAlgError:
        pass

    def unc(index: int) -> float | None:
        if cov is None or cov[index][index] < 0.0:
            return None
        return float(math.sqrt(cov[index][index]))

    return {
        "fit_status": "converged" if result.success else "optimizer_stopped",
        "optimizer_status": int(result.status),
        "optimizer_message": str(result.message),
        "background_kind": background_kind,
        "signal_yield": float(result.x[0]),
        "signal_yield_uncertainty": unc(0),
        "swapped_yield": float(result.x[1]),
        "swapped_yield_uncertainty": unc(1),
        "background_yield": float(result.x[2]),
        "total_model_yield": model_integral,
        "model_to_data_fraction": model_integral / data_integral if data_integral > 0 else None,
        "data_minus_model_yield": data_integral - model_integral,
        "background_slope": float(result.x[3]),
        "swap_to_signal": float(result.x[1] / result.x[0]) if result.x[0] > 0 else None,
        "chi2": chi2,
        "ndof": ndof,
        "chi2_ndof": chi2 / ndof,
        "p_value": chi2_sf(chi2, ndof),
        "model_counts": [float(value) for value in values],
        "signal_counts": [float(value) for value in result.x[0] * signal_template],
        "swapped_counts": [float(value) for value in result.x[1] * swapped_template],
        "background_counts": [float(value) for value in result.x[2] * bkg_template],
        "pulls": [float(value) for value in pulls],
        "covariance": cov.tolist() if cov is not None else None,
    }


def gammaincc(a: float, x: float) -> float:
    if x <= 0:
        return 1.0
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
        return max(0.0, min(1.0, 1.0 - total * math.exp(-x + a * math.log(x) - gln)))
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


def load_smoke_yields() -> dict[str, float]:
    if not SMOKE_SUMMARY_CSV.exists():
        return {}
    return {row["kinematic_bin"]: float(row["signal_yield"]) for row in read_csv(SMOKE_SUMMARY_CSV)}


def run_check() -> dict[str, object]:
    cuts_by_bin = recommended_cuts()
    smoke_yields = load_smoke_yields()
    edges = np.arange(MASS_LOW, MASS_HIGH + 0.5 * BIN_WIDTH, BIN_WIDTH)
    centers = 0.5 * (edges[:-1] + edges[1:])
    results = []
    for bin_name in PRIORITY_BINS:
        data_masses = selected_data_masses(bin_name, cuts_by_bin[bin_name])
        mc = selected_mc_masses(bin_name, cuts_by_bin[bin_name])
        signal_template = local_template(mc["signal"], edges)
        swapped_template = local_template(mc["swapped"], edges)
        data_counts, _ = np.histogram(data_masses, bins=edges)
        nominal = fit_with_templates(data_counts.astype(float), centers, signal_template, swapped_template, "exponential")
        alternate = fit_with_templates(data_counts.astype(float), centers, signal_template, swapped_template, "positive_linear")
        smoke_yield = smoke_yields.get(bin_name)
        results.append(
            {
                "kinematic_bin": bin_name,
                "data_entries": int(len(data_masses)),
                "mc_file_entries": mc["file_entries"],
                "mc_signal_template": template_moments(mc["signal"], signal_template, centers),
                "mc_swapped_template": template_moments(mc["swapped"], swapped_template, centers),
                "mc_other_entries": int(len(mc["other"])),
                "nominal_fit": nominal,
                "alternate_fit": alternate,
                "smoke_test_signal_yield": smoke_yield,
                "nominal_minus_smoke_yield": float(nominal["signal_yield"] - smoke_yield) if smoke_yield is not None else None,
                "data_counts": [float(v) for v in data_counts],
                "edges": [float(v) for v in edges],
                "centers": [float(v) for v in centers],
                "signal_template": [float(v) for v in signal_template],
                "swapped_template": [float(v) for v in swapped_template],
            }
        )
    return {
        "status": "completed_with_limitations",
        "scope": "local MC-template raw-yield check for priority D0 bins",
        "template_definition": {
            "signal": "candidate-level DisSignalCalc == true in local capped pThat0 MC",
            "swapped_proxy": "candidate-level Dgen == 23344 and DisSignalCalc == false in local capped pThat0 MC",
            "data_selection": "local data candidate skim with paper-like gammaN event mask and promoted topology cuts",
            "limitations": [
                "MC templates are from capped pThat0 local skims, not pThat stitched or reweighted",
                "template extraction is candidate-level and does not provide event-efficiency denominators",
                "swapped proxy is branch-code based and not a final MC-constrained RooFit component",
            ],
        },
        "bins": results,
        "inputs": {
            "data_root": rel(DATA_ROOT),
            "mc_roots": [rel(path) for path in MC_ROOTS],
            "recommendations_csv": rel(RECOMMENDATIONS_CSV),
            "smoke_summary_csv": rel(SMOKE_SUMMARY_CSV),
        },
        "hashes": {
            "data_root": sha256(DATA_ROOT),
            "recommendations_csv": sha256(RECOMMENDATIONS_CSV),
            "smoke_summary_csv": sha256(SMOKE_SUMMARY_CSV),
            **{f"mc_root_{path.stem}": sha256(path) for path in MC_ROOTS},
        },
        "next_exact_check": "Replace the capped pThat0 candidate-level templates with pThat-stitched and D0 pT/y reweighted MC templates, then rerun the same fixed-template fit and save RooFit-compatible workspaces.",
    }


def write_summary(result: dict[str, object]) -> None:
    fields = [
        "kinematic_bin",
        "data_entries",
        "mc_signal_entries",
        "mc_signal_mean_GeV",
        "mc_signal_rms_MeV",
        "mc_swapped_entries",
        "mc_swapped_mean_GeV",
        "mc_swapped_rms_MeV",
        "signal_yield",
        "signal_yield_uncertainty",
        "swapped_yield",
        "swapped_yield_uncertainty",
        "background_yield",
        "total_model_yield",
        "model_to_data_fraction",
        "data_minus_model_yield",
        "swap_to_signal",
        "chi2_ndof",
        "p_value",
        "alternate_signal_yield",
        "smoke_test_signal_yield",
        "nominal_minus_smoke_yield",
    ]
    with OUT_SUMMARY.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in result["bins"]:
            nominal = row["nominal_fit"]
            alt = row["alternate_fit"]
            writer.writerow(
                {
                    "kinematic_bin": row["kinematic_bin"],
                    "data_entries": row["data_entries"],
                    "mc_signal_entries": row["mc_signal_template"]["entries"],
                    "mc_signal_mean_GeV": row["mc_signal_template"]["mean_GeV"],
                    "mc_signal_rms_MeV": row["mc_signal_template"]["rms_MeV"],
                    "mc_swapped_entries": row["mc_swapped_template"]["entries"],
                    "mc_swapped_mean_GeV": row["mc_swapped_template"]["mean_GeV"],
                    "mc_swapped_rms_MeV": row["mc_swapped_template"]["rms_MeV"],
                    "signal_yield": nominal["signal_yield"],
                    "signal_yield_uncertainty": nominal["signal_yield_uncertainty"],
                    "swapped_yield": nominal["swapped_yield"],
                    "swapped_yield_uncertainty": nominal["swapped_yield_uncertainty"],
                    "background_yield": nominal["background_yield"],
                    "total_model_yield": nominal["total_model_yield"],
                    "model_to_data_fraction": nominal["model_to_data_fraction"],
                    "data_minus_model_yield": nominal["data_minus_model_yield"],
                    "swap_to_signal": nominal["swap_to_signal"],
                    "chi2_ndof": nominal["chi2_ndof"],
                    "p_value": nominal["p_value"],
                    "alternate_signal_yield": alt["signal_yield"],
                    "smoke_test_signal_yield": row["smoke_test_signal_yield"],
                    "nominal_minus_smoke_yield": row["nominal_minus_smoke_yield"],
                }
            )


def draw_polyline(c: canvas.Canvas, xs: np.ndarray, ys: np.ndarray, x0: float, y0: float, width: float, height: float, y_max: float, color: colors.Color, dash: tuple[int, int] | None = None) -> None:
    def sx(x: float) -> float:
        return x0 + (x - MASS_LOW) / (MASS_HIGH - MASS_LOW) * width

    def sy(y: float) -> float:
        return y0 + y / y_max * height

    c.setStrokeColor(color)
    c.setLineWidth(1.45)
    if dash:
        c.setDash(dash[0], dash[1])
    else:
        c.setDash()
    path = c.beginPath()
    for i, (xv, yv) in enumerate(zip(xs, ys)):
        if i == 0:
            path.moveTo(sx(float(xv)), sy(float(yv)))
        else:
            path.lineTo(sx(float(xv)), sy(float(yv)))
    c.drawPath(path)
    c.setDash()


def wrap(text: str, size: float, width: float) -> list[str]:
    words = text.split()
    lines = []
    current = ""
    for word in words:
        trial = word if not current else current + " " + word
        if pdfmetrics.stringWidth(trial, "Helvetica", size) <= width:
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
    for line in wrap(text, size, width):
        c.drawString(x, y, line)
        y -= leading
    return y


def write_pdf(result: dict[str, object]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT_PDF), pagesize=letter)
    width, height = letter
    margin = 0.62 * inch
    c.setFont("Helvetica-Bold", 18)
    c.drawString(margin, height - 0.70 * inch, "D0 MC-Template Raw-Yield Check")
    y = height - 1.05 * inch
    for paragraph in [
        "This check fixes D0 signal and swapped mass shapes from local capped pThat0 MC candidates, then fits the local data candidate skim in the two priority promoted-cut bins.",
        "It is closer to the AN mass-fit model than the analytic smoke test, but it is not final: templates are not pThat stitched, not D0 pT/y reweighted, and not RooFit workspaces.",
        "The fit is a binned least-squares sanity check, not an extended-likelihood raw-yield extraction. Model/data integral closure is reported separately.",
    ]:
        y = draw_wrapped(c, paragraph, margin, y, width - 2 * margin, 9.2, 12)
        y -= 8
    c.setFont("Helvetica-Bold", 8)
    headers = ["Bin", "N data", "N sig MC", "N swap MC", "Yield", "Swap", "Bkg", "Model/Data"]
    xs = [
        margin,
        margin + 1.15 * inch,
        margin + 1.78 * inch,
        margin + 2.55 * inch,
        margin + 3.38 * inch,
        margin + 4.00 * inch,
        margin + 4.56 * inch,
        margin + 5.10 * inch,
    ]
    for x, header in zip(xs, headers):
        c.drawString(x, y, header)
    y -= 12
    c.setFont("Helvetica", 8)
    for row in result["bins"]:
        nominal = row["nominal_fit"]
        vals = [
            row["kinematic_bin"],
            str(row["data_entries"]),
            str(row["mc_signal_template"]["entries"]),
            str(row["mc_swapped_template"]["entries"]),
            f"{nominal['signal_yield']:.1f}",
            f"{nominal['swapped_yield']:.1f}",
            f"{nominal['background_yield']:.1f}",
            f"{nominal['model_to_data_fraction']:.2f}",
        ]
        for x, val in zip(xs, vals):
            c.drawString(x, y, val)
        y -= 12
    c.showPage()

    for page, row in enumerate(result["bins"], start=2):
        c.setFont("Helvetica-Bold", 14)
        c.drawString(margin, height - 0.65 * inch, f"MC-template fit: {row['kinematic_bin']}")
        c.setFont("Helvetica", 8)
        c.drawRightString(width - margin, height - 0.65 * inch, f"Page {page}")
        c.setStrokeColor(colors.HexColor("#cfd6de"))
        c.line(margin, height - 0.80 * inch, width - margin, height - 0.80 * inch)
        centers = np.asarray(row["centers"], dtype=float)
        counts = np.asarray(row["data_counts"], dtype=float)
        nominal = row["nominal_fit"]
        total = np.asarray(nominal["model_counts"], dtype=float)
        signal = np.asarray(nominal["signal_counts"], dtype=float)
        swapped = np.asarray(nominal["swapped_counts"], dtype=float)
        background = np.asarray(nominal["background_counts"], dtype=float)
        y_max = max(float(np.max(counts)), float(np.max(total)), 1.0) * 1.22
        x0, y0 = margin, 2.7 * inch
        plot_w, plot_h = width - 2 * margin, 3.05 * inch

        def sx(x: float) -> float:
            return x0 + (x - MASS_LOW) / (MASS_HIGH - MASS_LOW) * plot_w

        def sy(yv: float) -> float:
            return y0 + yv / y_max * plot_h

        c.setStrokeColor(colors.HexColor("#d4d9df"))
        c.setFillColor(colors.white)
        c.rect(x0, y0, plot_w, plot_h, fill=1, stroke=1)
        edges = np.asarray(row["edges"], dtype=float)
        for left, right, count in zip(edges[:-1], edges[1:], counts):
            bx = sx(float(left))
            bw = max(0.35, sx(float(right)) - bx - 0.15)
            c.setFillColor(colors.HexColor("#d9e8f6"))
            c.rect(bx, y0, bw, sy(float(count)) - y0, fill=1, stroke=0)
        for frac in [0.25, 0.5, 0.75, 1.0]:
            yy = sy(y_max * frac)
            c.setStrokeColor(colors.HexColor("#edf1f5"))
            c.line(x0, yy, x0 + plot_w, yy)
            c.setFillColor(colors.HexColor("#66717f"))
            c.setFont("Helvetica", 7)
            c.drawRightString(x0 - 4, yy - 2, f"{y_max * frac:.0f}")
        draw_polyline(c, centers, total, x0, y0, plot_w, plot_h, y_max, colors.HexColor("#b91c1c"))
        draw_polyline(c, centers, background, x0, y0, plot_w, plot_h, y_max, colors.HexColor("#4b5563"), (3, 3))
        draw_polyline(c, centers, signal, x0, y0, plot_w, plot_h, y_max, colors.HexColor("#2563eb"), (2, 2))
        draw_polyline(c, centers, swapped, x0, y0, plot_w, plot_h, y_max, colors.HexColor("#7c3aed"), (5, 3))
        legend_x = x0 + plot_w - 1.35 * inch
        legend_y = y0 + plot_h - 0.18 * inch
        for label, color, dash in [
            ("total", colors.HexColor("#b91c1c"), None),
            ("background", colors.HexColor("#4b5563"), (3, 3)),
            ("signal", colors.HexColor("#2563eb"), (2, 2)),
            ("swapped proxy", colors.HexColor("#7c3aed"), (5, 3)),
        ]:
            c.setStrokeColor(color)
            if dash:
                c.setDash(*dash)
            else:
                c.setDash()
            c.line(legend_x, legend_y, legend_x + 0.24 * inch, legend_y)
            c.setDash()
            c.setFillColor(colors.HexColor("#111827"))
            c.setFont("Helvetica", 7)
            c.drawString(legend_x + 0.30 * inch, legend_y - 2.5, label)
            legend_y -= 0.13 * inch
        c.setStrokeColor(colors.HexColor("#111827"))
        c.line(sx(D0_MASS), y0, sx(D0_MASS), y0 + plot_h)
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.HexColor("#111827"))
        for tick in np.arange(1.70, 2.001, 0.05):
            tx = sx(float(tick))
            c.line(tx, y0, tx, y0 - 3)
            c.drawCentredString(tx, y0 - 12, f"{tick:.2f}")
        c.drawCentredString(x0 + plot_w / 2.0, y0 - 27, "m(K pi) [GeV]")

        pull_y, pull_h = 1.42 * inch, 0.82 * inch
        c.setStrokeColor(colors.HexColor("#d4d9df"))
        c.setFillColor(colors.white)
        c.rect(x0, pull_y, plot_w, pull_h, fill=1, stroke=1)
        pulls = np.asarray(nominal["pulls"], dtype=float)
        pull_max = max(4.0, float(np.max(np.abs(pulls))) if len(pulls) else 1.0)
        zero = pull_y + pull_h / 2.0
        c.setStrokeColor(colors.HexColor("#9ca3af"))
        c.line(x0, zero, x0 + plot_w, zero)
        c.setFillColor(colors.HexColor("#2f855a"))
        bar_w = plot_w / len(pulls)
        for center, pull in zip(centers, pulls):
            px = sx(float(center))
            py = zero + float(pull) / pull_max * (pull_h / 2.0)
            c.rect(px - bar_w * 0.35, min(zero, py), bar_w * 0.7, abs(py - zero), fill=1, stroke=0)
        y_text = height - 1.00 * inch
        text = (
            f"Data N={row['data_entries']}; MC signal={row['mc_signal_template']['entries']}; "
            f"MC swapped proxy={row['mc_swapped_template']['entries']}; "
            f"yield={nominal['signal_yield']:.1f}; swapped={nominal['swapped_yield']:.1f}; "
            f"background={nominal['background_yield']:.1f}; model/data={nominal['model_to_data_fraction']:.2f}; "
            f"chi2/ndof={nominal['chi2_ndof']:.2f}; alternate yield={row['alternate_fit']['signal_yield']:.1f}."
        )
        draw_wrapped(c, text, margin, y_text, plot_w, 8.6, 11)
        c.showPage()
    c.save()
    OUT_PDF_SHA.write_text(f"{sha256(OUT_PDF)}  {rel(OUT_PDF)}\n")


def write_report(result: dict[str, object]) -> None:
    lines = [
        "# D0 MC-Template Raw-Yield Check Reviewer Report",
        "",
        "## Decision",
        "",
        f"Status: {result['status']}",
        "",
        "Accepted as a local MC-template sanity check only. It is closer to the analysis-note model than the analytic smoke test because the signal and swapped shapes come from local MC candidates, but the MC is capped pThat0 and the fit is not an extended-likelihood final raw-yield extraction.",
        "",
        "## Results",
        "",
        "| Bin | Data N | MC signal | MC swapped | Signal | Signal unc | Swapped | Swap unc | Bkg | Model/data | chi2/ndof | Alt signal | Delta vs smoke |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in result["bins"]:
        nominal = row["nominal_fit"]
        unc = nominal["signal_yield_uncertainty"]
        swap_unc = nominal["swapped_yield_uncertainty"]
        delta = row["nominal_minus_smoke_yield"]
        unc_text = f"{unc:.1f}" if unc is not None else "n/a"
        swap_unc_text = f"{swap_unc:.1f}" if swap_unc is not None else "n/a"
        delta_text = f"{delta:.1f}" if delta is not None else "n/a"
        lines.append(
            f"| `{row['kinematic_bin']}` | {row['data_entries']} | {row['mc_signal_template']['entries']} | "
            f"{row['mc_swapped_template']['entries']} | {nominal['signal_yield']:.1f} | "
            f"{unc_text} | {nominal['swapped_yield']:.1f} | {swap_unc_text} | "
            f"{nominal['background_yield']:.1f} | {nominal['model_to_data_fraction']:.2f} | "
            f"{nominal['chi2_ndof']:.2f} | {row['alternate_fit']['signal_yield']:.1f} | "
            f"{delta_text} |"
        )
    lines.extend(
        [
            "",
            "## Reviewer Findings",
            "",
            "- `DisSignalCalc == true` provides a high-statistics local MC signal template in both priority bins.",
            "- `Dgen == 23344 && !DisSignalCalc` provides a broad wrong-hypothesis swapped proxy, replacing the purely analytic fallback used in the previous smoke test.",
            "- The fit is a binned least-squares sanity check and does not enforce extended-likelihood model/data integral closure; the reported model/data fraction must be reviewed alongside chi2/ndof.",
            "- The check is still not final: the MC is capped pThat0 only, not stitched, not D0 pT/y reweighted, and not a RooFit workspace.",
            "- The swapped component is fit with a local MC proxy shape, but the swapped-yield uncertainties are large and should not be read as a final swapped-fraction constraint.",
            "",
            "## Next Exact Check",
            "",
            result["next_exact_check"],
            "",
            "## Artifacts",
            "",
            f"- Summary CSV: `{rel(OUT_SUMMARY)}`",
            f"- Fit objects JSON: `{rel(OUT_FIT_OBJECTS)}`",
            f"- PDF: `{rel(OUT_PDF)}`",
            f"- Reviewer report: `{rel(OUT_REPORT)}`",
        ]
    )
    OUT_REPORT.write_text("\n".join(lines) + "\n")


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    REVIEWER.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = run_check()
    OUT_FIT_OBJECTS.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    write_summary(result)
    write_pdf(result)
    write_report(result)
    print(json.dumps({"status": result["status"], "summary": rel(OUT_SUMMARY), "fit_objects": rel(OUT_FIT_OBJECTS), "pdf": rel(OUT_PDF), "report": rel(OUT_REPORT)}, indent=2))


if __name__ == "__main__":
    main()
