#!/usr/bin/env python3
"""Build a PDF report for the local D0 peak diagnostic plots."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

WORKDIR = Path(__file__).resolve().parents[2]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.pdfgen import canvas


OUTDIR = WORKDIR / "plots" / "d0_peak_plots"
PDF_OUTDIR = WORKDIR / "output" / "pdf"
FIT_CSV = OUTDIR / "d0_peak_fit_summary.csv"
HIST_JSON = OUTDIR / "d0_peak_histograms.json"
VALIDATION = OUTDIR / "d0_peak_validation.md"
OUT_PDF = PDF_OUTDIR / "d0_peak_diagnostic_report.pdf"
OUT_SHA = PDF_OUTDIR / "d0_peak_diagnostic_report.sha256.txt"

D0_MASS = 1.86484
SIGNAL_HALF_WIDTH = 0.03
SIDEBAND_LOW = 0.07
SIDEBAND_HIGH = 0.12
SIDEBAND_SCALE = (2.0 * SIGNAL_HALF_WIDTH) / (2.0 * (SIDEBAND_HIGH - SIDEBAND_LOW))

PAGE_W, PAGE_H = landscape(letter)
MARGIN = 0.38 * inch


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def read_fit_rows() -> list[dict[str, str]]:
    with FIT_CSV.open() as handle:
        return list(csv.DictReader(handle))


def read_histograms() -> dict[tuple[str, str], dict]:
    payload = json.loads(HIST_JSON.read_text())
    binning = payload["binning"]
    low = float(binning["low"])
    width = float(binning["width"])
    nbins = int(binning["nbins"])
    centers = [low + (idx + 0.5) * width for idx in range(nbins)]
    out = {}
    for hist in payload["histograms"]:
        counts = [float(x) for x in hist["counts"]]
        signal_window = sum(
            count
            for center, count in zip(centers, counts)
            if abs(center - D0_MASS) < SIGNAL_HALF_WIDTH
        )
        sideband = sum(
            count
            for center, count in zip(centers, counts)
            if SIDEBAND_LOW < abs(center - D0_MASS) < SIDEBAND_HIGH
        )
        sideband_scaled = SIDEBAND_SCALE * sideband
        sideband_signal = signal_window - sideband_scaled
        score = max(0.0, sideband_signal) / math.sqrt(signal_window) if signal_window > 0 else 0.0
        purity = sideband_signal / signal_window if signal_window > 0 else 0.0
        hist["scores"] = {
            "signal_window": signal_window,
            "sideband": sideband,
            "sideband_scaled_background": sideband_scaled,
            "sideband_subtracted_signal": sideband_signal,
            "score_s_over_sqrt_window": score,
            "purity_estimate": purity,
        }
        out[(hist["sample"], hist["bin"])] = hist
    return out


def fnum(value: object, digits: int = 3, blank: str = "-") -> str:
    if value in ("", None):
        return blank
    try:
        val = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isnan(val):
        return blank
    if abs(val) >= 1000:
        return f"{val:.0f}"
    return f"{val:.{digits}f}"


def short_status(status: str) -> str:
    if status == "skipped_low_entries":
        return "skip_low_N"
    if status.startswith("limited_status"):
        return "limited"
    return status


def get_fit(rows: list[dict[str, str]], sample: str, bin_name: str) -> dict[str, str]:
    for row in rows:
        if row["sample"] == sample and row["bin"] == bin_name:
            return row
    raise KeyError((sample, bin_name))


def draw_header(c: canvas.Canvas, title: str, subtitle: str = "") -> None:
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(MARGIN, PAGE_H - MARGIN - 4, title)
    if subtitle:
        c.setFont("Helvetica", 8.5)
        c.setFillColor(colors.HexColor("#444444"))
        c.drawString(MARGIN, PAGE_H - MARGIN - 20, subtitle)
    c.setStrokeColor(colors.HexColor("#bbbbbb"))
    c.line(MARGIN, PAGE_H - MARGIN - 27, PAGE_W - MARGIN, PAGE_H - MARGIN - 27)


def draw_footer(c: canvas.Canvas, page_no: int) -> None:
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#555555"))
    c.drawString(MARGIN, 0.22 * inch, f"Generated from {rel(FIT_CSV)} and {rel(HIST_JSON)}")
    c.drawRightString(PAGE_W - MARGIN, 0.22 * inch, f"page {page_no}")


def image_box(c: canvas.Canvas, image_path: Path, x: float, y: float, w: float, h: float) -> None:
    reader = ImageReader(str(image_path))
    iw, ih = reader.getSize()
    scale = min(w / iw, h / ih)
    draw_w = iw * scale
    draw_h = ih * scale
    c.drawImage(reader, x + (w - draw_w) / 2.0, y + (h - draw_h) / 2.0, draw_w, draw_h)


def make_table(data, col_widths, font_size=7.0, header_fill="#e8eef6"):
    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_fill)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), font_size),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cfcfcf")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def draw_table(c: canvas.Canvas, table: Table, x: float, y_top: float, max_w: float, max_h: float) -> float:
    w, h = table.wrapOn(c, max_w, max_h)
    table.drawOn(c, x, y_top - h)
    return y_top - h


def headline_fit_table(fit_rows: list[dict[str, str]]):
    rows = [["sample", "cands", "mu", "sigma", "chi2/ndof"]]
    for sample, bin_name, label in [
        ("data", "inclusive", "data incl."),
        ("mc_combined_pthat0", "combined_mc_inclusive", "MC pThat0"),
    ]:
        fit = get_fit(fit_rows, sample, bin_name)
        rows.append(
            [
                label,
                fnum(fit["hist_integral"], 0),
                fnum(fit["peak_mass_GeV"], 5),
                fnum(fit["sigma_GeV"], 5),
                fnum(fit["chi2_ndof"], 2),
            ]
        )
    return rows


def headline_score_table(fit_rows: list[dict[str, str]], hists: dict[tuple[str, str], dict]):
    rows = [["sample", "S_win", "S_side", "score", "purity"]]
    for sample, bin_name, label in [
        ("data", "inclusive", "data incl."),
        ("mc_combined_pthat0", "combined_mc_inclusive", "MC pThat0"),
    ]:
        scores = hists[(sample, bin_name)]["scores"]
        rows.append(
            [
                label,
                fnum(scores["signal_window"], 0),
                fnum(scores["sideband_subtracted_signal"], 1),
                fnum(scores["score_s_over_sqrt_window"], 2),
                fnum(scores["purity_estimate"], 3),
            ]
        )
    return rows


def data_bin_table(fit_rows: list[dict[str, str]], hists: dict[tuple[str, str], dict]):
    labels = {
        "pt2_5_yneg1_pos1": "2-5, -1<y<1",
        "pt5_8_yneg2_neg1": "5-8, -2<y<-1",
        "pt5_8_yneg1_0": "5-8, -1<y<0",
        "pt5_8_y0_pos1": "5-8, 0<y<1",
        "pt5_8_ypos1_pos2": "5-8, 1<y<2",
        "pt8_12_yneg2_neg1": "8-12, -2<y<-1",
        "pt8_12_yneg1_0": "8-12, -1<y<0",
        "pt8_12_y0_pos1": "8-12, 0<y<1",
        "pt8_12_ypos1_pos2": "8-12, 1<y<2",
    }
    rows = [["bin", "cands", "fit", "mu", "sigma", "S_win", "S_side", "score", "purity"]]
    for bin_name, label in labels.items():
        fit = get_fit(fit_rows, "data", bin_name)
        scores = hists[("data", bin_name)]["scores"]
        rows.append(
            [
                label,
                fnum(fit["hist_integral"], 0),
                short_status(fit["fit_status"]),
                fnum(fit["peak_mass_GeV"], 4),
                fnum(fit["sigma_GeV"], 4),
                fnum(scores["signal_window"], 0),
                fnum(scores["sideband_subtracted_signal"], 1),
                fnum(scores["score_s_over_sqrt_window"], 2),
                fnum(scores["purity_estimate"], 3),
            ]
        )
    return rows


def mc_fit_table(fit_rows: list[dict[str, str]]):
    rows = [["sample", "cands", "mu", "sigma", "chi2/ndof"]]
    for sample, label in [
        ("mc_prompt_beamA", "prompt A"),
        ("mc_nonprompt_beamA", "nonprompt A"),
        ("mc_prompt_beamB", "prompt B"),
        ("mc_nonprompt_beamB", "nonprompt B"),
        ("mc_combined_pthat0", "combined"),
    ]:
        bin_name = "combined_mc_inclusive" if sample == "mc_combined_pthat0" else "inclusive"
        fit = get_fit(fit_rows, sample, bin_name)
        rows.append(
            [
                label,
                fnum(fit["hist_integral"], 0),
                fnum(fit["peak_mass_GeV"], 5),
                fnum(fit["sigma_GeV"], 5),
                fnum(fit["chi2_ndof"], 2),
            ]
        )
    return rows


def mc_score_table(hists: dict[tuple[str, str], dict]):
    rows = [["sample", "S_win", "S_side", "score", "purity"]]
    for sample, label in [
        ("mc_prompt_beamA", "prompt A"),
        ("mc_nonprompt_beamA", "nonprompt A"),
        ("mc_prompt_beamB", "prompt B"),
        ("mc_nonprompt_beamB", "nonprompt B"),
        ("mc_combined_pthat0", "combined"),
    ]:
        bin_name = "combined_mc_inclusive" if sample == "mc_combined_pthat0" else "inclusive"
        scores = hists[(sample, bin_name)]["scores"]
        rows.append(
            [
                label,
                fnum(scores["signal_window"], 0),
                fnum(scores["sideband_subtracted_signal"], 1),
                fnum(scores["score_s_over_sqrt_window"], 2),
                fnum(scores["purity_estimate"], 3),
            ]
        )
    return rows


def make_pdf() -> None:
    PDF_OUTDIR.mkdir(parents=True, exist_ok=True)
    fit_rows = read_fit_rows()
    hists = read_histograms()
    styles = getSampleStyleSheet()
    normal = styles["BodyText"]
    normal.fontName = "Helvetica"
    normal.fontSize = 8
    normal.leading = 10

    c = canvas.Canvas(str(OUT_PDF), pagesize=landscape(letter))

    # Page 1: inclusive data.
    draw_header(c, "D0 Peak Diagnostic Report", "Local limited D0 skims, nominal DpassCut selection")
    image_box(
        c,
        OUTDIR / "d0_peak_data_nominal_inclusive.png",
        MARGIN,
        1.55 * inch,
        6.2 * inch,
        4.8 * inch,
    )
    table = make_table(headline_fit_table(fit_rows), [0.72 * inch, 0.52 * inch, 0.52 * inch, 0.52 * inch, 0.62 * inch], font_size=6.8)
    draw_table(c, table, 7.0 * inch, 5.85 * inch, 3.45 * inch, 1.15 * inch)
    table = make_table(headline_score_table(fit_rows, hists), [0.72 * inch, 0.52 * inch, 0.56 * inch, 0.50 * inch, 0.50 * inch], font_size=6.8)
    draw_table(c, table, 7.0 * inch, 4.80 * inch, 3.45 * inch, 1.15 * inch)
    notes = Paragraph(
        "Scores use a +/-0.03 GeV signal window around m(D0)=1.86484 GeV and sidebands "
        "0.07-0.12 GeV away from the nominal mass. S_side is the sideband-subtracted "
        "signal-window count; score = max(0, S_side) / sqrt(signal-window count).",
        normal,
    )
    draw_table(c, Table([[notes]], colWidths=[3.45 * inch]), 7.0 * inch, 3.50 * inch, 3.45 * inch, 1.0 * inch)
    draw_footer(c, 1)
    c.showPage()

    # Page 2: analysis-bin plots plus table.
    draw_header(c, "Data Peak Panels And Scores", "Contract pT/y bins, nominal D0 candidate selection")
    image_box(
        c,
        OUTDIR / "d0_peak_data_nominal_analysis_bins.png",
        MARGIN,
        2.55 * inch,
        PAGE_W - 2 * MARGIN,
        4.6 * inch,
    )
    bin_rows = data_bin_table(fit_rows, hists)
    compact_widths = [
        0.90 * inch,
        0.42 * inch,
        0.68 * inch,
        0.42 * inch,
        0.42 * inch,
        0.42 * inch,
        0.50 * inch,
        0.40 * inch,
        0.40 * inch,
    ]
    left_table = make_table([bin_rows[0], *bin_rows[1:6]], compact_widths, font_size=5.4)
    right_table = make_table([bin_rows[0], *bin_rows[6:]], compact_widths, font_size=5.4)
    draw_table(c, left_table, MARGIN, 2.42 * inch, 4.6 * inch, 1.6 * inch)
    draw_table(c, right_table, 5.72 * inch, 2.42 * inch, 4.6 * inch, 1.6 * inch)
    draw_footer(c, 2)
    c.showPage()

    # Page 3: MC overlay.
    draw_header(c, "Data/MC Peak Overlay", "Area-normalized; MC is capped pThat0 only")
    image_box(
        c,
        OUTDIR / "d0_peak_data_mc_nominal_overlay.png",
        MARGIN,
        1.35 * inch,
        6.4 * inch,
        5.0 * inch,
    )
    table = make_table(mc_fit_table(fit_rows), [0.88 * inch, 0.55 * inch, 0.50 * inch, 0.50 * inch, 0.60 * inch], font_size=6.4)
    draw_table(c, table, 7.0 * inch, 5.95 * inch, 3.45 * inch, 1.8 * inch)
    table = make_table(mc_score_table(hists), [0.88 * inch, 0.55 * inch, 0.58 * inch, 0.50 * inch, 0.50 * inch], font_size=6.4)
    draw_table(c, table, 7.0 * inch, 4.05 * inch, 3.45 * inch, 1.8 * inch)
    caveats = Paragraph(
        "The overlay is a shape comparison only. It is not pThat-stitched, not efficiency-reweighted, "
        "and not a final signal extraction. The local skims are derivative limited skims, not byte-identical "
        "Twiki products or canonical source-forest reproductions.",
        normal,
    )
    draw_table(c, Table([[caveats]], colWidths=[3.45 * inch]), 7.0 * inch, 2.15 * inch, 3.45 * inch, 1.4 * inch)
    draw_footer(c, 3)
    c.showPage()

    # Page 4: provenance.
    draw_header(c, "Provenance And Reproducibility", "Files used to build this diagnostic report")
    rows = [
        ["artifact", "path", "sha256"],
        ["fit summary", rel(FIT_CSV), sha256(FIT_CSV)],
        ["histograms", rel(HIST_JSON), sha256(HIST_JSON)],
        ["validation", rel(VALIDATION), sha256(VALIDATION)],
        ["inclusive PNG", rel(OUTDIR / "d0_peak_data_nominal_inclusive.png"), sha256(OUTDIR / "d0_peak_data_nominal_inclusive.png")],
        ["bin PNG", rel(OUTDIR / "d0_peak_data_nominal_analysis_bins.png"), sha256(OUTDIR / "d0_peak_data_nominal_analysis_bins.png")],
        ["overlay PNG", rel(OUTDIR / "d0_peak_data_mc_nominal_overlay.png"), sha256(OUTDIR / "d0_peak_data_mc_nominal_overlay.png")],
    ]
    table = make_table(rows, [1.0 * inch, 4.1 * inch, 4.9 * inch], font_size=6.5)
    draw_table(c, table, MARGIN, 6.7 * inch, PAGE_W - 2 * MARGIN, 4.8 * inch)
    validation_note = Paragraph(
        "Rebuild command: python3 plots/d0_peak_plots/make_d0_peak_plots.py; "
        "then python3 plots/d0_peak_plots/make_d0_peak_report_pdf.py.",
        normal,
    )
    draw_table(c, Table([[validation_note]], colWidths=[PAGE_W - 2 * MARGIN]), MARGIN, 1.15 * inch, PAGE_W - 2 * MARGIN, 0.8 * inch)
    draw_footer(c, 4)
    c.save()

    OUT_SHA.write_text(f"{sha256(OUT_PDF)}  {rel(OUT_PDF)}\n")


def main() -> int:
    make_pdf()
    print(json.dumps({"pdf": rel(OUT_PDF), "sha256": sha256(OUT_PDF)}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
