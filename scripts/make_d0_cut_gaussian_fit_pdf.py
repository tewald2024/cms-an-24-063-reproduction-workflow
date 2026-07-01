#!/usr/bin/env python3
"""Create a readable PDF comparing paper and optimized D0 cuts with Gaussian fits."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
CANDIDATE_CSV = RUN_DIR / "derived_datasets" / "independent_d0_cut_candidate_table.csv"
RESULT_JSON = RUN_DIR / "derived_datasets" / "independent_d0_cut_optimization_result.json"
SUMMARY_CSV = RUN_DIR / "derived_datasets" / "independent_d0_cut_optimization_summary.csv"
REVIEWER_REPORT = RUN_DIR / "reviewer" / "independent_d0_cut_optimization_reviewer_report.md"
OUT_DIR = WORKDIR / "output" / "pdf"
OUT_PDF = OUT_DIR / "d0_cut_gaussian_fit_comparison.pdf"
OUT_SHA = OUT_DIR / "d0_cut_gaussian_fit_comparison.sha256.txt"

D0_MASS = 1.86484
MASS_LOW = 1.70
MASS_HIGH = 2.00
BIN_WIDTH = 0.005
SIGNAL_HALF_WIDTH = 0.03
SIDEBAND_LOW = 0.07
SIDEBAND_HIGH = 0.12
SIDEBAND_SCALE = (2.0 * SIGNAL_HALF_WIDTH) / (2.0 * (SIDEBAND_HIGH - SIDEBAND_LOW))

PAGE_W, PAGE_H = landscape(letter)
MARGIN = 0.42 * inch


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


COMPARISONS = [
    {
        "sample": "paper_like_gammaN",
        "bin": "pt2_5_absy1_2",
        "own_key": "optimized_purity_constrained_cuts",
        "title": "Robust win: paper-like gammaN, 2 < pT < 5, 1 < |y| < 2",
        "note": "Validation score and validation purity both exceed the paper-style cuts.",
    },
    {
        "sample": "inclusive_candidate",
        "bin": "pt5_8_absy1_2",
        "own_key": "optimized_purity_constrained_cuts",
        "title": "Robust win: inclusive candidates, 5 < pT < 8, 1 < |y| < 2",
        "note": "Largest robust gain in the inclusive diagnostic sample.",
    },
    {
        "sample": "paper_like_gammaN",
        "bin": "pt2_5_absy0_1",
        "own_key": "optimized_score_cuts",
        "title": "Score-only win: paper-like gammaN, 2 < pT < 5, |y| < 1",
        "note": "Higher validation score, but validation purity is lower than paper-style cuts.",
    },
    {
        "sample": "inclusive_candidate",
        "bin": "pt5_8_absy0_1",
        "own_key": "optimized_score_cuts",
        "title": "Score-only win: inclusive candidates, 5 < pT < 8, |y| < 1",
        "note": "A looser sideband-score candidate, included for follow-up rather than adoption.",
    },
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def wrap_text(text: str, font: str, size: float, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else current + " " + word
        if pdfmetrics.stringWidth(trial, font, size) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_wrapped(c: canvas.Canvas, text: str, x: float, y: float, max_width: float, font: str = "Helvetica", size: float = 8.0, leading: float = 10.0) -> float:
    c.setFont(font, size)
    for line in wrap_text(text, font, size, max_width):
        c.drawString(x, y, line)
        y -= leading
    return y


def load_candidates() -> dict[str, np.ndarray]:
    with CANDIDATE_CSV.open() as handle:
        rows = list(csv.DictReader(handle))
    cols_float = [
        "hfemax_plus",
        "mass",
        "pt",
        "y",
        "abs_y",
        "alpha",
        "dtheta",
        "vprob",
        "dls3d",
        "min_trk_pt",
    ]
    cols_int = [
        "event_parity",
        "nvtx",
        "selected_vtx_filter",
        "csc_halo_filter",
        "cluster_compatibility_filter",
        "zdc_gamma_n",
        "is_l1_zdc_or",
        "is_l1_zdc_xor_jet8",
        "dpass_cut_nominal",
    ]
    data: dict[str, np.ndarray] = {}
    for col in cols_float:
        data[col] = np.asarray([float(row[col]) for row in rows], dtype=float)
    for col in cols_int:
        data[col] = np.asarray([int(row[col]) for row in rows], dtype=np.int64)
    return data


def load_summary_rows() -> list[dict[str, str]]:
    with SUMMARY_CSV.open() as handle:
        return list(csv.DictReader(handle))


def paper_cuts(kin: KinBin) -> dict[str, float]:
    dls = 2.5 if kin.pt_low < 5.0 else 3.5
    if kin.abs_y_high <= 1.0:
        if kin.pt_low < 5.0:
            alpha, dtheta = 0.4, 0.5
        elif kin.pt_low < 8.0:
            alpha, dtheta = 0.35, 0.3
        else:
            alpha, dtheta = 0.4, 0.3
    else:
        if kin.pt_low < 5.0:
            alpha, dtheta = 0.2, 0.3
        else:
            alpha, dtheta = 0.25, 0.3
    return {
        "alpha_max": alpha,
        "dls3d_min": dls,
        "vprob_min": 0.1,
        "dtheta_max": dtheta,
        "min_trk_pt_min": 1.0,
    }


def format_cuts(cuts: dict[str, float]) -> str:
    return (
        "alpha<%.3g; dls3d>%.3g; vprob>%.3g; dtheta<%.3g; min_trk_pt>%.3g"
        % (
            cuts["alpha_max"],
            cuts["dls3d_min"],
            cuts["vprob_min"],
            cuts["dtheta_max"],
            cuts["min_trk_pt_min"],
        )
    )


def bin_mask(data: dict[str, np.ndarray], kin: KinBin) -> np.ndarray:
    return (
        (data["pt"] >= kin.pt_low)
        & (data["pt"] < kin.pt_high)
        & (data["abs_y"] >= kin.abs_y_low)
        & (data["abs_y"] < kin.abs_y_high)
    )


def sample_mask(data: dict[str, np.ndarray], sample: str, kin: KinBin) -> np.ndarray:
    if sample == "inclusive_candidate":
        return np.ones_like(data["mass"], dtype=bool)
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


def metrics(data: dict[str, np.ndarray], mask: np.ndarray) -> dict[str, float]:
    dm = np.abs(data["mass"] - D0_MASS)
    signal = mask & (dm < SIGNAL_HALF_WIDTH)
    side = mask & (dm > SIDEBAND_LOW) & (dm < SIDEBAND_HIGH)
    n_window = int(np.count_nonzero(signal))
    n_side = int(np.count_nonzero(side))
    bkg = SIDEBAND_SCALE * n_side
    sig = n_window - bkg
    sig_unc = math.sqrt(n_window + SIDEBAND_SCALE * SIDEBAND_SCALE * n_side)
    score = max(0.0, sig) / math.sqrt(n_window) if n_window > 0 else 0.0
    sideband_z = sig / sig_unc if sig_unc > 0 else 0.0
    frac_unc = sig_unc / sig if sig > 0 else math.inf
    purity = sig / n_window if n_window > 0 else 0.0
    return {
        "candidates": int(np.count_nonzero(mask)),
        "signal_window": n_window,
        "sideband": n_side,
        "sideband_scaled_background": bkg,
        "sideband_subtracted_signal": sig,
        "sideband_signal_unc": sig_unc,
        "sideband_z": sideband_z,
        "sideband_frac_unc": frac_unc,
        "score_s_over_sqrt_window": score,
        "purity_estimate": purity,
    }


def gammaincc(a: float, x: float) -> float:
    """Regularized upper incomplete gamma Q(a, x), for chi-square p-values."""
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


def chi2_sf(chi2: float | None, ndof: int | None) -> float | None:
    if chi2 is None or ndof is None or ndof <= 0:
        return None
    return gammaincc(0.5 * ndof, 0.5 * chi2)


def design_matrix(x: np.ndarray, mu: float, sigma: float, degree: int) -> np.ndarray:
    g = np.exp(-0.5 * ((x - mu) / sigma) ** 2)
    z = x - D0_MASS
    cols = [g, np.ones_like(x), z]
    if degree >= 2:
        cols.append(z * z)
    return np.vstack(cols).T


def fit_counts(
    centers: np.ndarray,
    counts: np.ndarray,
    fit_low: float,
    fit_high: float,
    degree: int,
    label: str,
    n_mu: int = 101,
    n_sigma: int = 101,
) -> dict[str, object]:
    fit_mask = (centers >= fit_low) & (centers <= fit_high)
    x = centers[fit_mask]
    y = counts[fit_mask]
    err = np.sqrt(np.maximum(y.astype(float), 1.0))
    best: dict[str, object] | None = None
    if int(np.count_nonzero(y)) >= 5 and len(y) >= degree + 5:
        for mu in np.linspace(1.845, 1.885, n_mu):
            for sigma in np.linspace(0.005, 0.030, n_sigma):
                design = design_matrix(x, float(mu), float(sigma), degree)
                beta, *_ = np.linalg.lstsq(design / err[:, None], y / err, rcond=None)
                if beta[0] < 0:
                    continue
                model = design.dot(beta)
                pulls = (y - model) / err
                chi2 = float(np.sum(pulls * pulls))
                if best is None or chi2 < float(best["chi2"]):
                    n_params = degree + 4
                    ndof = max(1, len(y) - n_params)
                    yield_count = float(beta[0] * sigma * math.sqrt(2.0 * math.pi) / BIN_WIDTH)
                    aic = chi2 + 2.0 * n_params
                    aicc = aic + (2.0 * n_params * (n_params + 1.0) / (len(y) - n_params - 1.0)) if len(y) > n_params + 1 else None
                    bic = chi2 + n_params * math.log(len(y)) if len(y) > 0 else None
                    best = {
                        "label": label,
                        "mu": float(mu),
                        "sigma": float(sigma),
                        "amp": float(beta[0]),
                        "coefficients": [float(v) for v in beta],
                        "degree": degree,
                        "fit_low": fit_low,
                        "fit_high": fit_high,
                        "n_fit_bins": len(y),
                        "n_parameters": n_params,
                        "chi2": chi2,
                        "ndof": ndof,
                        "p_value": chi2_sf(chi2, ndof),
                        "pull_rms": float(math.sqrt(np.mean(pulls * pulls))),
                        "max_abs_pull": float(np.max(np.abs(pulls))),
                        "yield_count": yield_count,
                        "aic": aic,
                        "aicc": aicc,
                        "bic": bic,
                    }
    if best is None:
        best = {
            "label": label,
            "mu": None,
            "sigma": None,
            "amp": 0.0,
            "coefficients": [0.0, 0.0, 0.0] if degree == 1 else [0.0, 0.0, 0.0, 0.0],
            "degree": degree,
            "fit_low": fit_low,
            "fit_high": fit_high,
            "n_fit_bins": len(y),
            "n_parameters": degree + 4,
            "chi2": None,
            "ndof": None,
            "p_value": None,
            "pull_rms": None,
            "max_abs_pull": None,
            "yield_count": None,
            "aic": None,
            "aicc": None,
            "bic": None,
        }
    return best


def fit_histogram(masses: np.ndarray) -> dict[str, object]:
    edges = np.arange(MASS_LOW, MASS_HIGH + 0.5 * BIN_WIDTH, BIN_WIDTH)
    counts, _ = np.histogram(masses, bins=edges)
    centers = 0.5 * (edges[:-1] + edges[1:])
    counts = counts.astype(float)
    nominal = fit_counts(centers, counts, MASS_LOW, MASS_HIGH, degree=1, label="full linear")
    variants = [
        nominal,
        fit_counts(centers, counts, MASS_LOW, MASS_HIGH, degree=2, label="full quadratic", n_mu=81, n_sigma=81),
        fit_counts(centers, counts, 1.74, 1.98, degree=1, label="1.74-1.98 linear", n_mu=81, n_sigma=81),
        fit_counts(centers, counts, 1.74, 1.98, degree=2, label="1.74-1.98 quadratic", n_mu=81, n_sigma=81),
        fit_counts(centers, counts, 1.76, 1.96, degree=1, label="1.76-1.96 linear", n_mu=81, n_sigma=81),
    ]
    good = [v for v in variants if v.get("mu") is not None and v.get("yield_count") is not None]
    stability: dict[str, object] = {
        "n_variants": len(good),
        "mu_span": None,
        "sigma_span": None,
        "yield_span": None,
        "yield_rel_span": None,
        "aic_span": None,
        "bic_span": None,
        "best_aic_label": "n/a",
        "best_bic_label": "n/a",
        "delta_aic_quad_minus_linear": None,
        "delta_bic_quad_minus_linear": None,
    }
    if good:
        mus = np.asarray([float(v["mu"]) for v in good])
        sigmas = np.asarray([float(v["sigma"]) for v in good])
        yields = np.asarray([float(v["yield_count"]) for v in good])
        aics = np.asarray([float(v["aic"]) for v in good if v.get("aic") is not None])
        bics = np.asarray([float(v["bic"]) for v in good if v.get("bic") is not None])
        best_aic = min((v for v in good if v.get("aic") is not None), key=lambda v: float(v["aic"]), default=None)
        best_bic = min((v for v in good if v.get("bic") is not None), key=lambda v: float(v["bic"]), default=None)
        delta_aic_quad = None
        delta_bic_quad = None
        if variants[0].get("aic") is not None and variants[1].get("aic") is not None:
            delta_aic_quad = float(variants[1]["aic"]) - float(variants[0]["aic"])
        if variants[0].get("bic") is not None and variants[1].get("bic") is not None:
            delta_bic_quad = float(variants[1]["bic"]) - float(variants[0]["bic"])
        stability = {
            "n_variants": len(good),
            "mu_span": float(np.max(mus) - np.min(mus)),
            "sigma_span": float(np.max(sigmas) - np.min(sigmas)),
            "yield_span": float(np.max(yields) - np.min(yields)),
            "yield_rel_span": float((np.max(yields) - np.min(yields)) / np.mean(yields)) if np.mean(yields) > 0 else None,
            "aic_span": float(np.max(aics) - np.min(aics)) if len(aics) else None,
            "bic_span": float(np.max(bics) - np.min(bics)) if len(bics) else None,
            "best_aic_label": str(best_aic["label"]) if best_aic else "n/a",
            "best_bic_label": str(best_bic["label"]) if best_bic else "n/a",
            "delta_aic_quad_minus_linear": delta_aic_quad,
            "delta_bic_quad_minus_linear": delta_bic_quad,
        }
    return {"edges": edges, "centers": centers, "counts": counts, "fit": nominal, "variants": variants, "stability": stability}


def model_value(x: np.ndarray, fit: dict[str, object], background_only: bool = False) -> np.ndarray:
    coeffs = fit.get("coefficients") or [0.0, 0.0, 0.0]
    z = x - D0_MASS
    y = float(coeffs[1]) + float(coeffs[2]) * z
    if len(coeffs) > 3:
        y = y + float(coeffs[3]) * z * z
    if not background_only and fit.get("mu") is not None:
        y = y + float(coeffs[0]) * np.exp(-0.5 * ((x - float(fit["mu"])) / float(fit["sigma"])) ** 2)
    return np.maximum(y, 0.0)


def draw_page_header(c: canvas.Canvas, title: str, page_num: int) -> None:
    c.setFillColor(colors.HexColor("#1f2937"))
    c.setFont("Helvetica-Bold", 15)
    c.drawString(MARGIN, PAGE_H - MARGIN + 2, title)
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#6b7280"))
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - MARGIN + 4, f"Page {page_num}")
    c.setStrokeColor(colors.HexColor("#d1d5db"))
    c.line(MARGIN, PAGE_H - MARGIN - 8, PAGE_W - MARGIN, PAGE_H - MARGIN - 8)


def draw_hist_panel(
    c: canvas.Canvas,
    x0: float,
    y0: float,
    width: float,
    height: float,
    title: str,
    subtitle: str,
    hist: dict[str, object],
    metric: dict[str, float],
    cuts: str,
    color: colors.Color,
) -> None:
    plot_h = height * 0.66
    text_h = height - plot_h
    y_plot = y0 + text_h
    counts = hist["counts"]
    edges = hist["edges"]
    centers = hist["centers"]
    fit = hist["fit"]
    x_min, x_max = MASS_LOW, MASS_HIGH
    curve_x = np.linspace(MASS_LOW, MASS_HIGH, 240)
    total_curve = model_value(curve_x, fit, False)
    bkg_curve = model_value(curve_x, fit, True)
    y_max = max(float(np.max(counts)) if len(counts) else 1.0, float(np.max(total_curve)) if len(total_curve) else 1.0, 1.0) * 1.18

    def sx(x: float) -> float:
        return x0 + (x - x_min) / (x_max - x_min) * width

    def sy(y: float) -> float:
        return y_plot + y / y_max * plot_h

    c.setStrokeColor(colors.HexColor("#d1d5db"))
    c.setFillColor(colors.white)
    c.rect(x0, y_plot, width, plot_h, stroke=1, fill=1)

    for left, right, count in zip(edges[:-1], edges[1:], counts):
        bx = sx(float(left))
        bw = max(0.4, sx(float(right)) - bx - 0.2)
        bh = sy(float(count)) - y_plot
        c.setFillColor(color)
        c.rect(bx, y_plot, bw, bh, stroke=0, fill=1)

    def draw_curve(values: np.ndarray, stroke: colors.Color, dash: tuple[int, int] | None = None) -> None:
        c.setStrokeColor(stroke)
        c.setLineWidth(1.6)
        if dash:
            c.setDash(dash[0], dash[1])
        else:
            c.setDash()
        points = list(zip(curve_x, values))
        first = True
        path = c.beginPath()
        for xx, yy in points:
            if first:
                path.moveTo(sx(float(xx)), sy(float(yy)))
                first = False
            else:
                path.lineTo(sx(float(xx)), sy(float(yy)))
        c.drawPath(path)
        c.setDash()

    draw_curve(total_curve, colors.HexColor("#dc2626"))
    draw_curve(bkg_curve, colors.HexColor("#4b5563"), (3, 3))

    c.setStrokeColor(colors.HexColor("#2563eb"))
    c.setLineWidth(1.0)
    c.line(sx(D0_MASS), y_plot, sx(D0_MASS), y_plot + plot_h)

    c.setFillColor(colors.HexColor("#111827"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(x0, y0 + height - 12, title)
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#4b5563"))
    c.drawString(x0, y0 + height - 23, subtitle)

    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#374151"))
    for tick in np.arange(1.70, 2.001, 0.05):
        tx = sx(float(tick))
        c.line(tx, y_plot, tx, y_plot - 3)
        c.drawCentredString(tx, y_plot - 11, f"{tick:.2f}")
    for frac in [0.25, 0.5, 0.75, 1.0]:
        val = y_max * frac
        ty = sy(val)
        c.setStrokeColor(colors.HexColor("#eef2f7"))
        c.line(x0, ty, x0 + width, ty)
        c.setFillColor(colors.HexColor("#6b7280"))
        c.drawRightString(x0 - 3, ty - 2, f"{val:.0f}")

    c.setFillColor(colors.HexColor("#111827"))
    c.setFont("Helvetica", 8)
    fit_bits = "fit unavailable"
    if fit.get("mu") is not None:
        chi = float(fit["chi2"]) / float(fit["ndof"])
        fit_bits = (
            "mu={:.5f}, sigma={:.4f}, chi2/ndof={:.2f}, p={:.3f}, pullRMS={:.2f}, maxPull={:.1f}"
        ).format(
            float(fit["mu"]),
            float(fit["sigma"]),
            chi,
            float(fit["p_value"]) if fit.get("p_value") is not None else 0.0,
            float(fit["pull_rms"]) if fit.get("pull_rms") is not None else 0.0,
            float(fit["max_abs_pull"]) if fit.get("max_abs_pull") is not None else 0.0,
        )
    line1 = (
        "N={candidates}, Nwin={signal_window}, sideband={sideband}, Ssub={sideband_subtracted_signal:.1f}, "
        "Zsb*={sideband_z:.3f}, fracUnc={sideband_frac_unc:.3f}, purity={purity_estimate:.3f}"
    ).format(**metric)
    c.drawString(x0, y0 + 38, line1)
    c.drawString(x0, y0 + 26, fit_bits)
    draw_wrapped(c, "Cuts: " + cuts, x0, y0 + 14, width, size=7, leading=8)


def pvalue_label(p_value: float | None) -> str:
    if p_value is None:
        return "n/a"
    if p_value < 0.001:
        return "<0.001"
    return f"{p_value:.3f}"


def number_label(value: float | None, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and (math.isinf(value) or math.isnan(value)):
        return "n/a"
    return f"{value:.{digits}f}"


def make_table(data: list[list[str]], col_widths: list[float], font_size: int = 7) -> Table:
    styles = getSampleStyleSheet()
    cell_style = styles["BodyText"].clone("SmallTableBody")
    cell_style.fontName = "Helvetica"
    cell_style.fontSize = font_size
    cell_style.leading = font_size + 1.2
    wrapped = []
    for row in data:
        wrapped.append([Paragraph(str(cell), cell_style) for cell in row])
    table = Table(wrapped, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#111827")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), font_size),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def draw_title_page(c: canvas.Canvas, result: dict[str, object], page_num: int) -> None:
    draw_page_header(c, "D0 Cut Optimization - Gaussian Fit Comparison", page_num)
    y = PAGE_H - 1.15 * inch
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(MARGIN, y, "Paper-style cuts vs independent cut candidates")
    y -= 0.35 * inch
    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#374151"))
    y = draw_wrapped(
        c,
        "This PDF compares D0 mass spectra on the odd-event validation split. Each panel shows binned Dmass, a Gaussian plus linear-background fit, the fitted background, and the PDG D0 mass marker.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=10,
        leading=13,
    )
    y -= 0.15 * inch
    rows = [
        ["Item", "Value"],
        ["Source ROOT skim", str(result["source_root_url"])],
        ["Candidate sidecar", str(CANDIDATE_CSV.relative_to(WORKDIR))],
        ["Candidate rows", str(result["candidate_rows"])],
        ["Training split", "even Event parity"],
        ["Validation split", "odd Event parity"],
        ["Signal window", f"abs(Dmass - {D0_MASS}) < {SIGNAL_HALF_WIDTH} GeV"],
        ["Sideband", f"{SIDEBAND_LOW} < abs(Dmass - {D0_MASS}) < {SIDEBAND_HIGH} GeV"],
        ["Custom sideband score (Zsb*)", "S_hat / sqrt(Nwin + alpha^2 Nside), where S_hat = Nwin - alpha*Nside"],
    ]
    table = make_table(rows, [1.6 * inch, PAGE_W - 2 * MARGIN - 1.6 * inch], 8)
    tw, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, 4 * inch)
    table.drawOn(c, MARGIN, y - th)
    y -= th + 0.25 * inch

    verdict_rows = [
        ["Sample", "Score-only wins", "Score-and-purity wins", "Robust winning bins"],
        ["inclusive_candidate", "3/6", "1/6", "pt5_8_absy1_2"],
        ["paper_like_gammaN", "3/6", "1/6", "pt2_5_absy1_2"],
    ]
    table = make_table(verdict_rows, [1.55 * inch, 1.2 * inch, 1.4 * inch, 2.1 * inch], 8)
    _, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, 3 * inch)
    table.drawOn(c, MARGIN, y - th)
    y -= th + 0.2 * inch
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#991b1b"))
    c.drawString(MARGIN, y, "Reviewer interpretation")
    y -= 0.15 * inch
    c.setFont("Helvetica", 8.5)
    c.setFillColor(colors.HexColor("#374151"))
    draw_wrapped(
        c,
        "These are diagnostic cut candidates only. A better validation mass-window score is not a better physics result unless MC efficiency, trigger corrections, prompt/nonprompt treatment, corrected yields, and systematics are propagated.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=8.5,
        leading=11,
    )
    c.showPage()


def find_record(result: dict[str, object], sample: str, bin_name: str) -> dict[str, object]:
    for record in result["best_records"]:
        if record["sample"] == sample and record["kinematic_bin"] == bin_name:
            return record
    raise KeyError((sample, bin_name))


def build_panel_entries(data: dict[str, np.ndarray], result: dict[str, object], comp: dict[str, str]) -> list[dict[str, object]]:
    kin = KIN_BINS[comp["bin"]]
    record = find_record(result, comp["sample"], comp["bin"])
    own_cuts = record[comp["own_key"]]
    paper = paper_cuts(kin)
    base = (
        bin_mask(data, kin)
        & sample_mask(data, comp["sample"], kin)
        & (data["event_parity"] == 1)
    )
    specs = [
        ("Paper", "Paper Table 6/7 reconstructed", paper, colors.HexColor("#93c5fd")),
        ("Own", "Independent " + comp["own_key"].replace("_", " "), own_cuts, colors.HexColor("#bbf7d0")),
    ]
    entries: list[dict[str, object]] = []
    for short_label, label, cuts, color in specs:
        mask = base & cut_mask(data, cuts)
        hist = fit_histogram(data["mass"][mask])
        entry = {
            "comparison_title": comp["title"],
            "note": comp["note"],
            "sample": comp["sample"],
            "bin": comp["bin"],
            "kin": kin,
            "source_candidates": int(np.count_nonzero(base)),
            "selection_short": short_label,
            "selection_label": label,
            "cuts": cuts,
            "cuts_text": format_cuts(cuts),
            "color": color,
            "hist": hist,
            "metric": metrics(data, mask),
        }
        entries.append(entry)
    return entries


def collect_panel_entries(data: dict[str, np.ndarray], result: dict[str, object]) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for comp in COMPARISONS:
        entries.extend(build_panel_entries(data, result, comp))
    return entries


def draw_metric_guide_page(c: canvas.Canvas, page_num: int) -> None:
    draw_page_header(c, "Fit And Cut-Quality Metrics", page_num)
    y = PAGE_H - 0.90 * inch
    c.setFont("Helvetica", 9)
    c.setFillColor(colors.HexColor("#374151"))
    y = draw_wrapped(
        c,
        "A better cut is not just the curve that looks nicest. I use two metric families: selection-quality metrics from signal and sideband windows, and fit-quality metrics from Gaussian-plus-background fits. Zsb* is a custom sideband-subtracted validation score used only for screening cuts; it is not a standard CMS significance.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=9,
        leading=12,
    )
    y -= 0.15 * inch
    metric_rows = [
        ["Metric", "What it checks", "Good direction"],
        ["Sideband", "Mass regions next to, but outside, the D0 signal window. Here: 0.07 < abs(Dmass - 1.86484) < 0.12 GeV.", "estimates bkg."],
        ["Zsb*", "Custom sideband-subtracted validation score: S_hat / sqrt(Nwin + alpha^2 Nside), with S_hat = Nwin - alpha*Nside.", "larger"],
        ["fracUnc", "Approximate fractional uncertainty on S_hat from sideband counting.", "smaller"],
        ["purity", "S_hat / Nwin; guards against looser cuts just collecting background.", "larger"],
        ["chi2/ndof", "Fit residual size relative to expected bin errors.", "near 1"],
        ["p-value", "Probability for chi2 at the fitted ndof; very small means poor model.", "not tiny"],
        ["pull RMS / max pull", "Structure in (data-fit)/error residuals.", "RMS near 1, max modest"],
        ["AIC/BIC", "Model-comparison penalties for extra fit parameters, compared only within the same histogram.", "smaller"],
        ["Nfit", "Gaussian area from the fitted signal component.", "stable"],
        ["mu/sigma spans", "Fit stability across alternate windows and background models.", "smaller"],
        ["yield rel span", "Relative spread of Nfit across alternate fits.", "smaller"],
    ]
    table = make_table(metric_rows, [1.25 * inch, 6.5 * inch, 1.6 * inch], 7)
    _, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, 4.5 * inch)
    table.drawOn(c, MARGIN, y - th)
    y -= th + 0.25 * inch
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#991b1b"))
    c.drawString(MARGIN, y, "Decision rule used in this PDF")
    y -= 0.16 * inch
    c.setFont("Helvetica", 8.5)
    c.setFillColor(colors.HexColor("#374151"))
    draw_wrapped(
        c,
        "Score-only wins are shown, but they are weaker evidence. A more defensible candidate should beat the paper-style custom Zsb* value and have validation purity no worse than the paper-style cuts. Even then it remains a follow-up candidate until MC efficiency and systematics are propagated.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=8.5,
        leading=11,
    )
    c.showPage()


def draw_selection_metric_page(c: canvas.Canvas, entries: list[dict[str, object]], page_num: int) -> None:
    draw_page_header(c, "Selection-Quality Ranking", page_num)
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#374151"))
    draw_wrapped(
        c,
        "Zsb* is a custom sideband-subtracted validation score, not a standard CMS metric. Sidebands are mass regions adjacent to the D0 peak used to estimate background; Nside is scaled by alpha before subtracting it from Nwin.",
        MARGIN,
        PAGE_H - MARGIN - 0.30 * inch,
        PAGE_W - 2 * MARGIN,
        size=7.5,
        leading=9,
    )
    rows = [["Rank", "Panel", "Sel", "N", "Nwin", "Nside", "S_hat", "Zsb*", "fracUnc", "purity", "Cuts"]]
    ranked = sorted(entries, key=lambda e: (-float(e["metric"]["sideband_z"]), float(e["metric"]["sideband_frac_unc"])))
    for rank, entry in enumerate(ranked, start=1):
        m = entry["metric"]
        rows.append(
            [
                str(rank),
                str(entry["bin"]),
                str(entry["selection_short"]),
                str(m["candidates"]),
                str(m["signal_window"]),
                str(m["sideband"]),
                f"{m['sideband_subtracted_signal']:.1f}",
                f"{m['sideband_z']:.2f}",
                number_label(float(m["sideband_frac_unc"]), 2),
                f"{m['purity_estimate']:.2f}",
                str(entry["cuts_text"]),
            ]
        )
    table = make_table(
        rows,
        [0.35 * inch, 1.05 * inch, 0.42 * inch, 0.42 * inch, 0.48 * inch, 0.50 * inch, 0.55 * inch, 0.45 * inch, 0.55 * inch, 0.50 * inch, 4.85 * inch],
        5.5,
    )
    _, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, PAGE_H - 1.25 * inch)
    table.drawOn(c, MARGIN, PAGE_H - MARGIN - 0.70 * inch - th)
    c.showPage()


def draw_fit_metric_page(c: canvas.Canvas, entries: list[dict[str, object]], page_num: int) -> None:
    draw_page_header(c, "Mass-Fit Quality And Stability", page_num)
    rows = [["Panel", "Sel", "mu", "sigma", "Nfit", "chi2/ndof", "p", "pullRMS", "maxPull", "muSpan", "yieldRelSpan"]]
    for entry in entries:
        fit = entry["hist"]["fit"]
        stability = entry["hist"]["stability"]
        chi = None
        if fit.get("chi2") is not None and fit.get("ndof"):
            chi = float(fit["chi2"]) / float(fit["ndof"])
        rows.append(
            [
                str(entry["bin"]),
                str(entry["selection_short"]),
                number_label(fit.get("mu"), 5),
                number_label(fit.get("sigma"), 4),
                number_label(fit.get("yield_count"), 1),
                number_label(chi, 2),
                pvalue_label(fit.get("p_value")),
                number_label(fit.get("pull_rms"), 2),
                number_label(fit.get("max_abs_pull"), 1),
                number_label(stability.get("mu_span"), 5),
                number_label(stability.get("yield_rel_span"), 2),
            ]
        )
    rows.extend(
        [
            ["", "", "", "", "", "", "", "", "", "", ""],
            ["Guide", "p", "avoid tiny", "", "", "near 1", "not tiny", "near 1", "modest", "small", "small"],
        ]
    )
    table = make_table(
        rows,
        [1.15 * inch, 0.45 * inch, 0.68 * inch, 0.55 * inch, 0.58 * inch, 0.65 * inch, 0.55 * inch, 0.58 * inch, 0.58 * inch, 0.58 * inch, 0.78 * inch],
        6.0,
    )
    _, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, PAGE_H - 1.4 * inch)
    table.drawOn(c, MARGIN, PAGE_H - MARGIN - 0.35 * inch - th)
    y = MARGIN + 0.95 * inch
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#374151"))
    draw_wrapped(
        c,
        "Nfit is the Gaussian area in counts. Stability spans compare the nominal fit with alternate fit windows and linear/quadratic backgrounds. Large spans are a warning that the apparent yield depends on modeling choices.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=8,
        leading=10,
    )
    c.showPage()


def draw_model_comparison_page(c: canvas.Canvas, entries: list[dict[str, object]], page_num: int) -> None:
    draw_page_header(c, "Fit Model Comparison Cross-Checks", page_num)
    y = PAGE_H - 0.90 * inch
    c.setFont("Helvetica", 8.5)
    c.setFillColor(colors.HexColor("#374151"))
    y = draw_wrapped(
        c,
        "AIC and BIC are useful for comparing alternate fit models on the same mass histogram. Lower is better, but the absolute value is not meaningful across different selections with different candidate counts. The delta columns compare the full-range quadratic-background fit to the nominal full-range linear-background fit; positive values mean the extra quadratic term is not favored after the complexity penalty.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=8.5,
        leading=11,
    )
    y -= 0.15 * inch
    rows = [
        [
            "Panel",
            "Sel",
            "AIC",
            "BIC",
            "best AIC model",
            "best BIC model",
            "dAIC quad-lin",
            "dBIC quad-lin",
            "muSpan",
            "sigmaSpan",
            "yieldRelSpan",
        ]
    ]
    for entry in entries:
        fit = entry["hist"]["fit"]
        stability = entry["hist"]["stability"]
        rows.append(
            [
                str(entry["bin"]),
                str(entry["selection_short"]),
                number_label(fit.get("aic"), 1),
                number_label(fit.get("bic"), 1),
                str(stability.get("best_aic_label", "n/a")),
                str(stability.get("best_bic_label", "n/a")),
                number_label(stability.get("delta_aic_quad_minus_linear"), 1),
                number_label(stability.get("delta_bic_quad_minus_linear"), 1),
                number_label(stability.get("mu_span"), 5),
                number_label(stability.get("sigma_span"), 5),
                number_label(stability.get("yield_rel_span"), 2),
            ]
        )
    table = make_table(
        rows,
        [1.08 * inch, 0.40 * inch, 0.52 * inch, 0.52 * inch, 1.22 * inch, 1.22 * inch, 0.72 * inch, 0.72 * inch, 0.58 * inch, 0.62 * inch, 0.78 * inch],
        5.8,
    )
    _, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, PAGE_H - 1.7 * inch)
    table.drawOn(c, MARGIN, y - th)
    y = y - th - 0.25 * inch
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(MARGIN, y, "How I use this page")
    y -= 0.15 * inch
    c.setFont("Helvetica", 8.2)
    c.setFillColor(colors.HexColor("#374151"))
    draw_wrapped(
        c,
        "If a cut improves custom Zsb* but has unstable Nfit, a tiny p-value, large pulls, or strongly model-dependent AIC/BIC preferences, I would treat it as a diagnostic candidate rather than an analysis selection. The two robust-win pages remain the most interesting follow-ups because they improve the validation sideband metric without giving up estimated purity.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=8.2,
        leading=10,
    )
    c.showPage()


def draw_comparison_page(
    c: canvas.Canvas,
    entries: list[dict[str, object]],
    comp: dict[str, str],
    page_num: int,
) -> None:
    title = comp["title"]
    draw_page_header(c, title, page_num)
    kin = entries[0]["kin"]
    source_candidates = int(entries[0]["source_candidates"])

    y = PAGE_H - 0.85 * inch
    c.setFont("Helvetica", 8.5)
    c.setFillColor(colors.HexColor("#374151"))
    y = draw_wrapped(c, comp["note"], MARGIN, y, PAGE_W - 2 * MARGIN, size=8.5, leading=11)
    y -= 0.08 * inch
    meta = f"Sample: {comp['sample']}    Bin: {comp['bin']}    Plotted split: odd Event validation    Source candidates: {source_candidates}"
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#4b5563"))
    c.drawString(MARGIN, y, meta)
    y -= 0.13 * inch
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#6b7280"))
    c.drawString(MARGIN, y, "Zsb* = custom sideband-subtracted validation score; sidebands estimate background next to the D0 peak.")

    panel_y = MARGIN + 0.30 * inch
    panel_top = y - 0.14 * inch
    panel_h = panel_top - panel_y
    gap = 0.35 * inch
    panel_w = (PAGE_W - 2 * MARGIN - gap) / 2.0
    for idx, entry in enumerate(entries):
        x0 = MARGIN + idx * (panel_w + gap)
        draw_hist_panel(
            c,
            x0,
            panel_y,
            panel_w,
            panel_h,
            str(entry["selection_label"]),
            f"{kin.pt_low:g} < pT < {kin.pt_high:g}, {kin.abs_y_low:g} < |y| < {kin.abs_y_high:g}",
            entry["hist"],
            entry["metric"],
            str(entry["cuts_text"]),
            entry["color"],
        )
    c.showPage()


def draw_appendix_page(c: canvas.Canvas, result: dict[str, object], page_num: int) -> None:
    draw_page_header(c, "Paths, Hashes, And Reproduction Commands", page_num)
    rows = [
        ["Artifact", "Path / command", "SHA256"],
        ["Candidate table", str(CANDIDATE_CSV.relative_to(WORKDIR)), sha256(CANDIDATE_CSV)],
        ["Optimization JSON", str(RESULT_JSON.relative_to(WORKDIR)), sha256(RESULT_JSON)],
        ["Optimization summary", str(SUMMARY_CSV.relative_to(WORKDIR)), sha256(SUMMARY_CSV)],
        ["Reviewer report", str(REVIEWER_REPORT.relative_to(WORKDIR)), sha256(REVIEWER_REPORT)],
        ["This PDF", str(OUT_PDF.relative_to(WORKDIR)), "see output/pdf/d0_cut_gaussian_fit_comparison.sha256.txt"],
        ["Make optimizer", "python3 scripts/optimize_d0_cuts_independent.py --refresh", ""],
        ["Make PDF", "python3 scripts/make_d0_cut_gaussian_fit_pdf.py", ""],
    ]
    table = make_table(rows, [1.25 * inch, 5.35 * inch, 3.45 * inch], 6.5)
    _, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, PAGE_H - 2 * MARGIN)
    table.drawOn(c, MARGIN, PAGE_H - MARGIN - 0.35 * inch - th)

    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#111827"))
    y = MARGIN + 1.05 * inch
    c.drawString(MARGIN, y, "Limits of interpretation")
    y -= 0.17 * inch
    c.setFont("Helvetica", 8.2)
    c.setFillColor(colors.HexColor("#374151"))
    draw_wrapped(
        c,
        "The fits in this PDF are visual diagnostics for the validation split. The independent cuts are not a final selection and do not include detector efficiency, trigger correction, luminosity normalization, prompt fraction, or systematic uncertainty propagation.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=8.2,
        leading=10,
    )
    c.showPage()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = load_candidates()
    result = json.loads(RESULT_JSON.read_text())
    entry_groups = [(comp, build_panel_entries(data, result, comp)) for comp in COMPARISONS]
    entries = [entry for _, group in entry_groups for entry in group]
    c = canvas.Canvas(str(OUT_PDF), pagesize=landscape(letter))
    c.setTitle("D0 Cut Gaussian Fit Comparison")
    c.setAuthor("Codex")
    page = 1
    draw_title_page(c, result, page)
    page += 1
    draw_metric_guide_page(c, page)
    page += 1
    draw_selection_metric_page(c, entries, page)
    page += 1
    draw_fit_metric_page(c, entries, page)
    page += 1
    draw_model_comparison_page(c, entries, page)
    page += 1
    for comp, group in entry_groups:
        draw_comparison_page(c, group, comp, page)
        page += 1
    draw_appendix_page(c, result, page)
    c.save()
    pdf_hash = sha256(OUT_PDF)
    OUT_SHA.write_text(f"{pdf_hash}  {OUT_PDF.relative_to(WORKDIR)}\n")
    print(json.dumps({"pdf": str(OUT_PDF), "sha256": pdf_hash, "sha256_sidecar": str(OUT_SHA)}, indent=2))


if __name__ == "__main__":
    main()
