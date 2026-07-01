#!/usr/bin/env python3
"""Create a paper-style D0 mass-fit PDF for paper and optimized cuts."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

import make_d0_cut_gaussian_fit_pdf as base


OUT_DIR = WORKDIR / "output" / "pdf"
OUT_PDF = OUT_DIR / "d0_cut_paper_style_fit_comparison.pdf"
OUT_SHA = OUT_DIR / "d0_cut_paper_style_fit_comparison.sha256.txt"

PAGE_W, PAGE_H = landscape(letter)
MARGIN = 0.34 * inch
PLOT_LOW = 1.70
PLOT_HIGH = 2.00
BIN_WIDTH = 0.005
TICK_X = [1.70, 1.75, 1.80, 1.85, 1.90, 1.95, 2.00]
PULL_LOW = -3.0
PULL_HIGH = 3.0


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def paper_style_fit_histogram(masses: np.ndarray) -> dict[str, object]:
    edges = np.arange(PLOT_LOW, PLOT_HIGH + 0.5 * BIN_WIDTH, BIN_WIDTH)
    counts, _ = np.histogram(masses, bins=edges)
    centers = 0.5 * (edges[:-1] + edges[1:])
    counts = counts.astype(float)
    nominal = base.fit_counts(centers, counts, PLOT_LOW, PLOT_HIGH, degree=1, label="paper-style full linear")
    variants = [
        nominal,
        base.fit_counts(centers, counts, PLOT_LOW, PLOT_HIGH, degree=2, label="paper-style full quadratic", n_mu=81, n_sigma=81),
        base.fit_counts(centers, counts, 1.74, 1.98, degree=1, label="1.74-1.98 linear", n_mu=81, n_sigma=81),
        base.fit_counts(centers, counts, 1.74, 1.98, degree=2, label="1.74-1.98 quadratic", n_mu=81, n_sigma=81),
        base.fit_counts(centers, counts, 1.76, 1.96, degree=1, label="1.76-1.96 linear", n_mu=81, n_sigma=81),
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


def build_paper_style_entries(data: dict[str, np.ndarray], result: dict[str, object]) -> list[tuple[dict[str, str], list[dict[str, object]]]]:
    groups: list[tuple[dict[str, str], list[dict[str, object]]]] = []
    for comp in base.COMPARISONS:
        kin = base.KIN_BINS[comp["bin"]]
        record = base.find_record(result, comp["sample"], comp["bin"])
        own_cuts = record[comp["own_key"]]
        paper = base.paper_cuts(kin)
        base_mask = (
            base.bin_mask(data, kin)
            & base.sample_mask(data, comp["sample"], kin)
            & (data["event_parity"] == 1)
        )
        specs = [
            ("Paper", "Paper Table 6/7 reconstructed", paper),
            ("Own", "Independent " + comp["own_key"].replace("_", " "), own_cuts),
        ]
        entries: list[dict[str, object]] = []
        for short_label, label, cuts in specs:
            mask = base_mask & base.cut_mask(data, cuts)
            entries.append(
                {
                    "comparison_title": comp["title"],
                    "note": comp["note"],
                    "sample": comp["sample"],
                    "bin": comp["bin"],
                    "kin": kin,
                    "source_candidates": int(np.count_nonzero(base_mask)),
                    "selection_short": short_label,
                    "selection_label": label,
                    "cuts": cuts,
                    "cuts_text": base.format_cuts(cuts),
                    "hist": paper_style_fit_histogram(data["mass"][mask]),
                    "metric": base.metrics(data, mask),
                }
            )
        groups.append((comp, entries))
    return groups


def y_step_and_max(raw_max: float) -> tuple[float, float]:
    target = max(4.0, raw_max * 1.20)
    exponent = math.floor(math.log10(target / 4.0)) if target > 0 else 0
    base_step = 10.0**exponent
    for factor in (1.0, 2.0, 5.0, 10.0):
        step = factor * base_step
        y_max = math.ceil(target / step) * step
        if y_max / step <= 6:
            return step, y_max
    return base_step * 10.0, math.ceil(target / (base_step * 10.0)) * base_step * 10.0


def fill_under_curve(
    c: canvas.Canvas,
    x_values: np.ndarray,
    y_values: np.ndarray,
    sx,
    sy,
    color: colors.Color,
) -> None:
    path = c.beginPath()
    path.moveTo(sx(float(x_values[0])), sy(0.0))
    for xx, yy in zip(x_values, y_values):
        path.lineTo(sx(float(xx)), sy(max(float(yy), 0.0)))
    path.lineTo(sx(float(x_values[-1])), sy(0.0))
    path.close()
    c.setFillColor(color)
    c.drawPath(path, stroke=0, fill=1)


def draw_curve(
    c: canvas.Canvas,
    x_values: np.ndarray,
    y_values: np.ndarray,
    sx,
    sy,
    color: colors.Color,
    line_width: float = 1.0,
    dash: tuple[int, int] | None = None,
) -> None:
    path = c.beginPath()
    first = True
    for xx, yy in zip(x_values, y_values):
        if first:
            path.moveTo(sx(float(xx)), sy(float(yy)))
            first = False
        else:
            path.lineTo(sx(float(xx)), sy(float(yy)))
    c.setStrokeColor(color)
    c.setLineWidth(line_width)
    if dash:
        c.setDash(dash[0], dash[1])
    else:
        c.setDash()
    c.drawPath(path)
    c.setDash()


def draw_rotated_label(c: canvas.Canvas, text: str, x: float, y: float, size: float, bold: bool = False) -> None:
    c.saveState()
    c.translate(x, y)
    c.rotate(90)
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.setFillColor(colors.black)
    c.drawCentredString(0, 0, text)
    c.restoreState()


def sample_label(entry: dict[str, object]) -> str:
    sample = str(entry["sample"])
    if sample == "paper_like_gammaN":
        return "paper-like gammaN UPC collisions"
    return "inclusive validation UPC candidates"


def draw_panel_text(c: canvas.Canvas, entry: dict[str, object], x: float, y: float, width: float, y_max: float) -> None:
    kin = entry["kin"]
    metric = entry["metric"]
    fit = entry["hist"]["fit"]
    fit_yield = float(fit["yield_count"]) if fit.get("yield_count") is not None else 0.0
    nsig3 = fit_yield * math.erf(3.0 / math.sqrt(2.0)) if fit_yield > 0 else metric["sideband_subtracted_signal"]
    chi_text = "n/a"
    if fit.get("chi2") is not None and fit.get("ndof"):
        chi_text = f"{float(fit['chi2']):.1f}/{int(fit['ndof'])} = {float(fit['chi2']) / float(fit['ndof']):.1f}"
    mean_text = base.number_label(fit.get("mu"), 4)
    sigma_text = base.number_label(fit.get("sigma"), 4)
    p_text = base.pvalue_label(fit.get("p_value"))

    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 7.9)
    c.drawString(x, y, "CMS")
    c.setFont("Helvetica-Bold", 7.2)
    c.drawString(x + 20, y, "Internal")
    c.setFont("Helvetica", 7.2)
    c.drawRightString(x + width, y, "PbPb UPCs 1.38 nb^-1 (5.36 TeV)")

    y -= 11
    c.setFont("Helvetica", 8.3)
    c.drawString(x + 10, y, sample_label(entry))
    c.drawRightString(x + width - 2, y, f"{kin.pt_low:g} < pT < {kin.pt_high:g} GeV")
    y -= 10
    c.drawString(x + 10, y, "D0 -> K-pi+ & chg. conj.")
    c.drawRightString(x + width - 2, y, f"{kin.abs_y_low:g} < |y| < {kin.abs_y_high:g}")
    y -= 10
    c.drawString(x + 10, y, str(entry["selection_label"]))

    y -= 14
    c.setFont("Helvetica", 8.0)
    c.drawString(x + 10, y, f"N_sig(3s) = {nsig3:.0f}")
    y -= 12
    c.drawString(x + 10, y, f"S/sqrt(S+B) = {metric['score_s_over_sqrt_window']:.1f}")
    y -= 12
    c.drawString(x + 10, y, f"chi2/ndf = {chi_text}")
    y -= 12
    c.drawString(x + 10, y, f"mean = {mean_text}, sigma = {sigma_text}, p = {p_text}")
    y -= 12
    c.setFillColor(colors.red)
    c.drawString(x + 10, y, f"nSignal = {fit_yield:.0f}")

def draw_paper_style_panel(
    c: canvas.Canvas,
    entry: dict[str, object],
    x0: float,
    y0: float,
    width: float,
    height: float,
) -> None:
    pull_h = 0.33 * inch
    gap = 0.05 * inch
    main_h = height - pull_h - gap
    main_y = y0 + pull_h + gap
    pull_y = y0
    hist = entry["hist"]
    counts = hist["counts"]
    centers = hist["centers"]
    fit = hist["fit"]
    curve_x = np.linspace(PLOT_LOW, PLOT_HIGH, 300)
    total_curve = base.model_value(curve_x, fit, False)
    bkg_curve = base.model_value(curve_x, fit, True)
    signal_curve = np.maximum(total_curve - bkg_curve, 0.0)
    step, y_max = y_step_and_max(max(float(np.max(counts)) if len(counts) else 1.0, float(np.max(total_curve)) if len(total_curve) else 1.0))

    def sx(x: float) -> float:
        return x0 + (x - PLOT_LOW) / (PLOT_HIGH - PLOT_LOW) * width

    def sy(y: float) -> float:
        return main_y + y / y_max * main_h

    def py(pull: float) -> float:
        return pull_y + (pull - PULL_LOW) / (PULL_HIGH - PULL_LOW) * pull_h

    c.setFillColor(colors.white)
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.8)
    c.rect(x0, main_y, width, main_h, stroke=1, fill=1)
    c.rect(x0, pull_y, width, pull_h, stroke=1, fill=0)

    fill_under_curve(c, curve_x, signal_curve, sx, sy, colors.HexColor("#f45d65"))
    draw_curve(c, curve_x, bkg_curve, sx, sy, colors.HexColor("#8c8c8c"), 1.0, (3, 3))
    draw_curve(c, curve_x, total_curve, sx, sy, colors.HexColor("#2f80ff"), 1.0)

    for x_side in (base.D0_MASS - base.SIDEBAND_LOW, base.D0_MASS + base.SIDEBAND_LOW):
        c.setStrokeColor(colors.red)
        c.setLineWidth(0.75)
        c.setDash(1.5, 2.2)
        c.line(sx(x_side), main_y, sx(x_side), main_y + main_h * 0.34)
    c.setDash()

    c.setStrokeColor(colors.black)
    c.setFillColor(colors.black)
    c.setLineWidth(0.5)
    for yy in np.arange(0.0, y_max + 0.5 * step, step):
        ypix = sy(float(yy))
        c.line(x0, ypix, x0 + 8, ypix)
        c.line(x0 + width, ypix, x0 + width - 8, ypix)
        c.setFont("Helvetica", 6.8)
        c.drawRightString(x0 - 3, ypix - 2, f"{yy:.0f}")
    for tx in TICK_X:
        xpix = sx(tx)
        c.line(xpix, main_y, xpix, main_y + 5)
        c.line(xpix, main_y + main_h, xpix, main_y + main_h - 5)
        c.setFont("Helvetica-Bold", 6.8)
        c.drawCentredString(xpix, main_y + main_h + 4, f"{tx:.2f}")
        c.drawCentredString(xpix, pull_y - 9, f"{tx:.2f}")
    for tx in np.arange(PLOT_LOW, PLOT_HIGH + 0.001, 0.01):
        xpix = sx(float(tx))
        c.line(xpix, main_y, xpix, main_y + 2.5)
        c.line(xpix, pull_y + pull_h, xpix, pull_y + pull_h - 2.5)
        c.line(xpix, pull_y, xpix, pull_y + 2.5)

    err = np.sqrt(np.maximum(counts, 1.0))
    for xx, yy, ee in zip(centers, counts, err):
        xpix = sx(float(xx))
        ypix = sy(float(yy))
        c.setStrokeColor(colors.black)
        c.line(xpix, sy(max(float(yy - ee), 0.0)), xpix, sy(min(float(yy + ee), y_max)))
        c.line(xpix - 1.4, sy(max(float(yy - ee), 0.0)), xpix + 1.4, sy(max(float(yy - ee), 0.0)))
        c.line(xpix - 1.4, sy(min(float(yy + ee), y_max)), xpix + 1.4, sy(min(float(yy + ee), y_max)))
        c.setFillColor(colors.black)
        c.circle(xpix, ypix, 1.45, stroke=0, fill=1)

    draw_panel_text(c, entry, x0, main_y + main_h - 9, width, y_max)

    model_centers = base.model_value(centers, fit, False)
    pulls = (counts - model_centers) / np.sqrt(np.maximum(counts, 1.0))
    c.setStrokeColor(colors.red)
    c.setLineWidth(0.7)
    c.line(x0, py(0.0), x0 + width, py(0.0))
    c.setFillColor(colors.black)
    c.setStrokeColor(colors.black)
    for pull_tick in (-2, 0, 2):
        ypix = py(float(pull_tick))
        c.line(x0, ypix, x0 + 5, ypix)
        c.line(x0 + width, ypix, x0 + width - 5, ypix)
        c.setFont("Helvetica", 6.3)
        c.drawRightString(x0 - 3, ypix - 2, f"{pull_tick:g}")
    for xx, pp in zip(centers, pulls):
        if PULL_LOW <= pp <= PULL_HIGH:
            c.circle(sx(float(xx)), py(float(pp)), 0.8, stroke=0, fill=1)

    draw_rotated_label(c, "Events / (0.005)", x0 - 0.42 * inch, main_y + main_h / 2, 8.2, True)
    draw_rotated_label(c, "Pull", x0 - 0.42 * inch, pull_y + pull_h / 2, 7.8, True)
    c.setFont("Helvetica-Bold", 7.0)
    c.drawCentredString(x0 + width / 2, pull_y - 21, "m_Kpi [GeV]")


def draw_paper_grid_page(
    c: canvas.Canvas,
    title: str,
    groups: list[tuple[dict[str, str], list[dict[str, object]]]],
    page_num: int,
) -> None:
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN, PAGE_H - 0.30 * inch, title)
    c.setFont("Helvetica", 7)
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 0.28 * inch, f"Page {page_num}")
    panel_gap_x = 0.44 * inch
    panel_gap_y = 0.42 * inch
    panel_w = (PAGE_W - 2 * MARGIN - panel_gap_x - 0.18 * inch) / 2.0
    panel_h = (PAGE_H - 0.78 * inch - 0.56 * inch - panel_gap_y) / 2.0
    top_y = PAGE_H - 0.78 * inch - panel_h
    left_x = MARGIN + 0.18 * inch
    positions = [
        (left_x, top_y),
        (left_x + panel_w + panel_gap_x, top_y),
        (left_x, top_y - panel_h - panel_gap_y),
        (left_x + panel_w + panel_gap_x, top_y - panel_h - panel_gap_y),
    ]
    entries = [entry for _, group in groups for entry in group]
    for entry, (x0, y0) in zip(entries, positions):
        draw_paper_style_panel(c, entry, x0, y0, panel_w, panel_h)
    c.showPage()


def draw_title_page(c: canvas.Canvas, result: dict[str, object], page_num: int) -> None:
    base.draw_page_header(c, "D0 Cut Optimization - Paper-Style Fit Comparison", page_num)
    y = PAGE_H - 1.15 * inch
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(MARGIN, y, "Paper-style mass-fit panels for paper and independent cuts")
    y -= 0.35 * inch
    y = base.draw_wrapped(
        c,
        "This companion PDF uses the same validation candidates, paper-style cuts, and independent cut candidates as the Gaussian comparison report, but redraws the spectra in a cleaner CMS Internal mass-fit layout: black data points with error bars, blue total fit, red signal component, dashed background, sideband guides, and bottom pull pads.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=9.5,
        leading=12,
    )
    y -= 0.18 * inch
    rows = [
        ["Item", "Value"],
        ["Source ROOT skim", str(result["source_root_url"])],
        ["Candidate sidecar", str(base.CANDIDATE_CSV.relative_to(WORKDIR))],
        ["Candidate rows", str(result["candidate_rows"])],
        ["Validation split", "odd Event parity"],
        ["Plot mass window", f"{PLOT_LOW:.2f} < m_Kpi < {PLOT_HIGH:.2f} GeV, matching the available derived sidecar"],
        ["Bin width", f"{BIN_WIDTH:.3f} GeV"],
        ["Sidebands", f"Adjacent mass regions used for background estimates: {base.SIDEBAND_LOW:.2f} < abs(Dmass - {base.D0_MASS:.5f}) < {base.SIDEBAND_HIGH:.2f} GeV"],
        ["Fit model", "Gaussian signal plus polynomial background; simplified visual style keeps the data error bars and avoids decorative extra components."],
    ]
    table = base.make_table(rows, [1.65 * inch, PAGE_W - 2 * MARGIN - 1.65 * inch], 8)
    _, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, 4.0 * inch)
    table.drawOn(c, MARGIN, y - th)
    y -= th + 0.25 * inch
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#991b1b"))
    c.drawString(MARGIN, y, "Important interpretation note")
    y -= 0.16 * inch
    c.setFont("Helvetica", 8.5)
    c.setFillColor(colors.HexColor("#374151"))
    base.draw_wrapped(
        c,
        "The red fill is the fitted Gaussian signal component; the dashed gray line is the fitted background. Earlier purple/green decorative components were removed because they were not independent fitted peaks. Use the ranking and stability pages for cut comparison; use the CMS Internal plot pages for visual inspection.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=8.5,
        leading=11,
    )
    c.showPage()


def draw_appendix_page(c: canvas.Canvas, result: dict[str, object], page_num: int) -> None:
    base.draw_page_header(c, "Paths, Hashes, And Reproduction Commands", page_num)
    rows = [
        ["Artifact", "Path / command", "SHA256"],
        ["Candidate table", str(base.CANDIDATE_CSV.relative_to(WORKDIR)), sha256(base.CANDIDATE_CSV)],
        ["Optimization JSON", str(base.RESULT_JSON.relative_to(WORKDIR)), sha256(base.RESULT_JSON)],
        ["Optimization summary", str(base.SUMMARY_CSV.relative_to(WORKDIR)), sha256(base.SUMMARY_CSV)],
        ["Reviewer report", str(base.REVIEWER_REPORT.relative_to(WORKDIR)), sha256(base.REVIEWER_REPORT)],
        ["This PDF", str(OUT_PDF.relative_to(WORKDIR)), "see output/pdf/d0_cut_paper_style_fit_comparison.sha256.txt"],
        ["Make optimizer", "python3 scripts/optimize_d0_cuts_independent.py --refresh", ""],
        ["Make paper-style PDF", "python3 scripts/make_d0_cut_paper_style_fit_pdf.py", ""],
    ]
    table = base.make_table(rows, [1.25 * inch, 5.35 * inch, 3.45 * inch], 6.5)
    _, th = table.wrapOn(c, PAGE_W - 2 * MARGIN, PAGE_H - 2 * MARGIN)
    table.drawOn(c, MARGIN, PAGE_H - MARGIN - 0.35 * inch - th)

    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#111827"))
    y = MARGIN + 1.05 * inch
    c.drawString(MARGIN, y, "Limits of interpretation")
    y -= 0.17 * inch
    c.setFont("Helvetica", 8.2)
    c.setFillColor(colors.HexColor("#374151"))
    base.draw_wrapped(
        c,
        "This PDF is a diagnostic visualization of validation-split candidates. The independent cuts are not a final selection and do not include detector efficiency, trigger correction, luminosity normalization, prompt fraction, or systematic uncertainty propagation.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
        size=8.2,
        leading=10,
    )
    c.showPage()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = base.load_candidates()
    result = json.loads(base.RESULT_JSON.read_text())
    grouped_entries = build_paper_style_entries(data, result)
    flat_entries = [entry for _, group in grouped_entries for entry in group]

    c = canvas.Canvas(str(OUT_PDF), pagesize=landscape(letter))
    c.setTitle("D0 Cut Paper-Style Fit Comparison")
    c.setAuthor("Codex")
    page = 1
    draw_title_page(c, result, page)
    page += 1
    base.draw_metric_guide_page(c, page)
    page += 1
    base.draw_selection_metric_page(c, flat_entries, page)
    page += 1
    base.draw_fit_metric_page(c, flat_entries, page)
    page += 1
    base.draw_model_comparison_page(c, flat_entries, page)
    page += 1
    draw_paper_grid_page(c, "Paper-style robust-win panels", grouped_entries[:2], page)
    page += 1
    draw_paper_grid_page(c, "Paper-style score-only diagnostic panels", grouped_entries[2:], page)
    page += 1
    draw_appendix_page(c, result, page)
    c.save()
    pdf_hash = sha256(OUT_PDF)
    OUT_SHA.write_text(f"{pdf_hash}  {OUT_PDF.relative_to(WORKDIR)}\n")
    print(json.dumps({"pdf": str(OUT_PDF), "sha256": pdf_hash, "sha256_sidecar": str(OUT_SHA)}, indent=2))


if __name__ == "__main__":
    main()
