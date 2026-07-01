#!/usr/bin/env python3
"""Build a curated D0 peak and validation-check PDF report."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

from PIL import Image as PILImage
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED = RUN_DIR / "derived_datasets"
OUT_DIR = WORKDIR / "output" / "pdf"
OUT_PDF = OUT_DIR / "d0_peak_best_checks_report.pdf"
OUT_SHA = OUT_DIR / "d0_peak_best_checks_report.sha256.txt"
OUT_META = OUT_DIR / "d0_peak_best_checks_report.meta.json"

D0_REF_MASS_GEV = 1.86484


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


def float_or_none(value: object) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    return float(text)


def fmt(value: object, digits: int = 4, none: str = "n/a") -> str:
    number = float_or_none(value)
    if number is None:
        return none
    return f"{number:.{digits}f}"


def fmt_int(value: object, none: str = "n/a") -> str:
    number = float_or_none(value)
    if number is None:
        return none
    return f"{int(round(number)):,}"


def compact_method(text: str) -> str:
    return {
        "gaussian_plus_polynomial": "gauss+poly",
        "three_bin_parabola": "3-bin parabola",
        "raw_max_bin": "raw max",
    }.get(text, text)


def compact_status(text: str) -> str:
    return {
        "accepted_algorithmic_update": "accept update",
        "retain_paper_contract": "retain paper",
    }.get(text, text)


def compact_note(text: str) -> str:
    if "nominal reviewer" in text:
        return "nominal"
    if "raw maximum" in text:
        return "raw maximum"
    if "local interpolation" in text:
        return "3-bin interpolation"
    return text


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def scaled_image(path: Path, max_w: float, max_h: float) -> RLImage:
    with PILImage.open(path) as img:
        width, height = img.size
    scale = min(max_w / width, max_h / height)
    out = RLImage(str(path))
    out.drawWidth = width * scale
    out.drawHeight = height * scale
    return out


def small_table(data: list[list[object]], col_widths: list[float] | None = None) -> Table:
    table = Table(data, colWidths=col_widths, hAlign="LEFT", repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#203040")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7.0),
                ("FONTSIZE", (0, 1), (-1, -1), 6.6),
                ("LEADING", (0, 0), (-1, -1), 8.2),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d5d9df")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f8fb")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def paragraph_table(data: list[list[object]], col_widths: list[float], style: ParagraphStyle) -> Table:
    converted: list[list[object]] = []
    for row_idx, row in enumerate(data):
        converted_row: list[object] = []
        for cell in row:
            text = str(cell)
            if row_idx == 0:
                converted_row.append(text)
            else:
                converted_row.append(Paragraph(text, style))
        converted.append(converted_row)
    return small_table(converted, col_widths)


def bullet_list(items: list[str], style: ParagraphStyle) -> list[Paragraph]:
    return [Paragraph("- " + item, style) for item in items]


def page_header_footer(canvas, doc) -> None:
    canvas.saveState()
    width, height = landscape(letter)
    canvas.setStrokeColor(colors.HexColor("#d6dbe3"))
    canvas.setLineWidth(0.5)
    canvas.line(0.45 * inch, height - 0.35 * inch, width - 0.45 * inch, height - 0.35 * inch)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#55606c"))
    canvas.drawString(0.45 * inch, 0.25 * inch, "D0 peak best-check report")
    canvas.drawRightString(width - 0.45 * inch, 0.25 * inch, f"page {doc.page}")
    canvas.restoreState()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    peak_result = read_json(DERIVED / "d0_mass_peak_fit_result.json")
    peak_rows = read_csv(DERIVED / "d0_mass_peak_fit_summary.csv")
    plot_rows = read_csv(WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_fit_summary.csv")
    topo_rows = read_csv(DERIVED / "algorithmic_topology_cut_metrics.csv")
    reco_rows = read_csv(DERIVED / "algorithmic_selection_cut_recommendations.csv")

    nominal_peak = peak_result["nominal"]
    data_inclusive = next(row for row in plot_rows if row["sample"] == "data" and row["bin"] == "inclusive")
    mc_combined = next(row for row in plot_rows if row["sample"] == "mc_combined_pthat0")
    data_bins = [row for row in plot_rows if row["sample"] == "data" and row["bin"] != "inclusive"]
    mc_rows = [row for row in plot_rows if row["sample"].startswith("mc_")]
    accepted_topo = [
        row
        for row in reco_rows
        if row["component"] == "d0_topology" and row["status"] == "accepted_algorithmic_update"
    ]
    all_topo_reco = [row for row in reco_rows if row["component"] == "d0_topology"]

    variant_peaks = [
        float(row["peak_mass_GeV"])
        for row in peak_rows
        if row["method"] == "gaussian_plus_polynomial" and row["peak_mass_GeV"]
    ]
    peak_span_mev = (max(variant_peaks) - min(variant_peaks)) * 1000.0
    nominal_delta_mev = (float(nominal_peak["peak_mass_GeV"]) - D0_REF_MASS_GEV) * 1000.0
    plot_delta_mev = (float(data_inclusive["peak_mass_GeV"]) - D0_REF_MASS_GEV) * 1000.0
    mc_delta_mev = (float(mc_combined["peak_mass_GeV"]) - D0_REF_MASS_GEV) * 1000.0

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=28,
            textColor=colors.HexColor("#17202a"),
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Section",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=17,
            textColor=colors.HexColor("#203040"),
            spaceBefore=4,
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodySmall",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.3,
            leading=10.5,
            textColor=colors.HexColor("#27313b"),
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Tiny",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=6.4,
            leading=7.6,
            textColor=colors.HexColor("#27313b"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="Callout",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=colors.HexColor("#19324a"),
            backColor=colors.HexColor("#eef5fb"),
            borderColor=colors.HexColor("#b8cadb"),
            borderWidth=0.5,
            borderPadding=6,
            spaceAfter=7,
        )
    )

    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=landscape(letter),
        rightMargin=0.45 * inch,
        leftMargin=0.45 * inch,
        topMargin=0.50 * inch,
        bottomMargin=0.42 * inch,
        title="D0 Peak Best Checks Report",
        author="Codex reproduction workflow",
    )

    flow = []

    flow.append(Paragraph("D0 Peak Best Checks Report", styles["ReportTitle"]))
    flow.append(
        Paragraph(
            "Curated from the locally reproduced D0 peak plots, mass-fit sidecars, cut checks, and reviewer gates.",
            styles["BodySmall"],
        )
    )
    flow.append(
        Paragraph(
            "Reviewer status: accepted as diagnostic evidence with limitations. This is not a final corrected cross-section package.",
            styles["Callout"],
        )
    )
    summary_table = [
        ["Check", "Value", "Interpretation"],
        [
            "Inclusive sidecar nominal peak",
            f"{fmt(nominal_peak['peak_mass_GeV'], 6)} GeV",
            f"{nominal_delta_mev:+.2f} MeV relative to script reference {D0_REF_MASS_GEV:.5f} GeV",
        ],
        [
            "Inclusive sidecar width",
            f"{float(nominal_peak['sigma_GeV']) * 1000.0:.2f} MeV",
            f"fit chi2/ndof {fmt(nominal_peak['chi2_ndof'], 3)}; selected candidates {fmt_int(nominal_peak['selected_candidates'])}",
        ],
        [
            "DpassCutNominal data peak",
            f"{fmt(data_inclusive['peak_mass_GeV'], 6)} GeV",
            f"{plot_delta_mev:+.2f} MeV relative to script reference; chi2/ndof {fmt(data_inclusive['chi2_ndof'], 3)}",
        ],
        [
            "Fit-variant peak span",
            f"{peak_span_mev:.3f} MeV",
            "Gaussian-plus-polynomial variants are tightly clustered for the inclusive sidecar.",
        ],
        [
            "Combined local MC overlay",
            f"{fmt(mc_combined['peak_mass_GeV'], 6)} GeV",
            f"{mc_delta_mev:+.2f} MeV relative to reference; pThat0-only, area-normalized, not final MC.",
        ],
    ]
    flow.append(paragraph_table(summary_table, [1.65 * inch, 1.75 * inch, 6.25 * inch], styles["Tiny"]))
    flow.append(Spacer(1, 0.10 * inch))
    flow.extend(
        bullet_list(
            [
                "Best current evidence: a stable D0 mass peak is present in both the inclusive sidecar and nominal-cut local skim plots.",
                "Most important check: the peak remains near the reference mass across fit ranges and background polynomial choices.",
                "Most important limitation: these are diagnostic fits from limited/reduced inputs, not final analysis raw-yield workspaces.",
            ],
            styles["BodySmall"],
        )
    )
    flow.append(PageBreak())

    flow.append(Paragraph("Inclusive D0 Mass Sidecar", styles["Section"]))
    flow.append(
        Paragraph(
            "This check uses the skim-derived inclusive Dmass sidecar and the reviewer nominal Gaussian-plus-quadratic fit.",
            styles["BodySmall"],
        )
    )
    image = scaled_image(WORKDIR / "plots" / "data_plot_001" / "data_plot_001_inclusive_d0_mass.png", 4.65 * inch, 3.85 * inch)
    selected_variant_rows = [
        row
        for row in peak_rows
        if row["method"] in {"raw_max_bin", "three_bin_parabola", "gaussian_plus_polynomial"}
    ]
    fit_table = [["Method", "Range", "Bkg", "Peak GeV", "Sigma MeV", "chi2/ndof", "Note"]]
    for row in selected_variant_rows:
        fit_table.append(
            [
                compact_method(row["method"]),
                row["fit_range"],
                row["background_model"],
                fmt(row["peak_mass_GeV"], 6),
                f"{float_or_none(row['sigma_GeV']) * 1000.0:.2f}" if float_or_none(row["sigma_GeV"]) is not None else "n/a",
                fmt(row["chi2_ndof"], 3),
                compact_note(row["notes"]),
            ]
        )
    flow.append(
        Table(
            [[image, paragraph_table(fit_table, [0.82 * inch, 0.77 * inch, 0.36 * inch, 0.62 * inch, 0.55 * inch, 0.55 * inch, 0.78 * inch], styles["Tiny"])]],
            colWidths=[4.9 * inch, 5.15 * inch],
            hAlign="LEFT",
        )
    )
    flow.append(Spacer(1, 0.08 * inch))
    flow.append(
        Paragraph(
            f"Sidecar fit result: nominal peak {fmt(nominal_peak['peak_mass_GeV'], 6)} GeV, "
            f"stat -{fmt(nominal_peak['stat_minus_GeV'], 6)} / +{fmt(nominal_peak['stat_plus_GeV'], 6)} GeV, "
            f"signal area {fmt(nominal_peak['signal_area_counts'], 1)} counts.",
            styles["BodySmall"],
        )
    )
    flow.append(PageBreak())

    flow.append(Paragraph("Nominal-Cut Data Peak", styles["Section"]))
    flow.append(
        Paragraph(
            "This is the strongest visual D0 peak check from the local limited D0 candidate skim using DpassCutNominal.",
            styles["BodySmall"],
        )
    )
    image = scaled_image(WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_data_nominal_inclusive.png", 5.15 * inch, 3.85 * inch)
    nominal_table = [
        ["Quantity", "Value"],
        ["Candidates in plot", fmt_int(data_inclusive["hist_integral"])],
        ["Peak mass", f"{fmt(data_inclusive['peak_mass_GeV'], 6)} GeV"],
        ["Delta vs reference", f"{plot_delta_mev:+.2f} MeV"],
        ["Sigma", f"{float(data_inclusive['sigma_GeV']) * 1000.0:.2f} MeV"],
        ["Signal area", fmt(data_inclusive["signal_area_counts"], 1)],
        ["chi2/ndof", fmt(data_inclusive["chi2_ndof"], 3)],
        ["Fit status", data_inclusive["fit_status"]],
    ]
    flow.append(Table([[image, small_table(nominal_table, [1.55 * inch, 1.55 * inch])]], colWidths=[5.35 * inch, 3.25 * inch]))
    flow.append(Spacer(1, 0.10 * inch))
    flow.extend(
        bullet_list(
            [
                "The nominal-cut data peak is close to the D0 reference mass used by the scripts.",
                "The inclusive fit quality is good for a diagnostic plot: chi2/ndof below 1.",
                "The peak is not used here as a final raw yield; final analysis fits need saved workspaces and systematic variations.",
            ],
            styles["BodySmall"],
        )
    )
    flow.append(PageBreak())

    flow.append(Paragraph("Analysis-Bin D0 Peak Checks", styles["Section"]))
    flow.append(
        Paragraph(
            "The analysis-bin page checks where the diagnostic local skim has enough entries for a mass fit.",
            styles["BodySmall"],
        )
    )
    image = scaled_image(WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_data_nominal_analysis_bins.png", 4.85 * inch, 3.80 * inch)
    bin_table = [["Bin", "Candidates", "Status", "Peak GeV", "Sigma MeV", "chi2/ndof"]]
    for row in data_bins:
        bin_table.append(
            [
                row["bin"],
                fmt_int(row["hist_integral"]),
                row["fit_status"],
                fmt(row["peak_mass_GeV"], 6),
                f"{float_or_none(row['sigma_GeV']) * 1000.0:.2f}" if float_or_none(row["sigma_GeV"]) is not None else "n/a",
                fmt(row["chi2_ndof"], 3),
            ]
        )
    flow.append(
        Table(
            [[image, small_table(bin_table, [1.22 * inch, 0.60 * inch, 0.92 * inch, 0.70 * inch, 0.58 * inch, 0.58 * inch])]],
            colWidths=[5.0 * inch, 4.85 * inch],
            hAlign="LEFT",
        )
    )
    flow.append(Spacer(1, 0.08 * inch))
    flow.append(
        Paragraph(
            "Reviewer reading: the 2-5 and 5-8 GeV bins show useful diagnostic fits; the 8-12 GeV split bins are entry-limited and should not be over-interpreted.",
            styles["BodySmall"],
        )
    )
    flow.append(PageBreak())

    flow.append(Paragraph("Local MC Overlay Sanity Check", styles["Section"]))
    flow.append(
        Paragraph(
            "The MC overlay is useful for a peak-shape sanity check only. It uses capped pThat0 prompt/nonprompt BeamA/BeamB skims and is area-normalized.",
            styles["BodySmall"],
        )
    )
    image = scaled_image(WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_data_mc_nominal_overlay.png", 5.0 * inch, 3.75 * inch)
    mc_table = [["Sample", "Candidates", "Peak GeV", "Sigma MeV", "chi2/ndof"]]
    for row in mc_rows:
        mc_table.append(
            [
                row["sample"],
                fmt_int(row["hist_integral"]),
                fmt(row["peak_mass_GeV"], 6),
                f"{float(row['sigma_GeV']) * 1000.0:.2f}",
                fmt(row["chi2_ndof"], 3),
            ]
        )
    flow.append(Table([[image, small_table(mc_table, [1.35 * inch, 0.76 * inch, 0.72 * inch, 0.62 * inch, 0.58 * inch])]], colWidths=[5.15 * inch, 4.5 * inch]))
    flow.append(Spacer(1, 0.08 * inch))
    flow.extend(
        bullet_list(
            [
                "The overlay confirms a strong D0-like mass structure in local signal MC.",
                "The combined MC peak is shifted upward relative to the data diagnostic peak; this is a follow-up calibration/resolution check, not a correction here.",
                "No pThat stitching, D0 pT/y reweighting, efficiency correction, or final MC normalization is applied.",
            ],
            styles["BodySmall"],
        )
    )
    flow.append(PageBreak())

    flow.append(Paragraph("D0 Topology and Cut Checks", styles["Section"]))
    flow.append(
        Paragraph(
            "The cut-decision layer was rerun with data sideband validation and local pThat0 MC signal-retention guardrails.",
            styles["BodySmall"],
        )
    )
    reco_table = [["Bin", "Recommendation", "Status", "Metric", "MC retention"]]
    for row in all_topo_reco:
        reco_table.append(
            [
                row["scope"],
                row["recommended_value"],
                compact_status(row["status"]),
                fmt(row["primary_metric_value"], 3),
                fmt(row["secondary_metric_value"], 3),
            ]
        )
    flow.append(paragraph_table(reco_table, [0.98 * inch, 3.70 * inch, 1.55 * inch, 0.80 * inch, 0.85 * inch], styles["Tiny"]))
    flow.append(Spacer(1, 0.10 * inch))
    accepted_lines = [
        f"{row['scope']}: {row['recommended_value']}" for row in accepted_topo
    ]
    flow.append(Paragraph("Accepted algorithmic updates", styles["BodySmall"]))
    flow.extend(bullet_list(accepted_lines, styles["BodySmall"]))
    flow.append(
        Paragraph(
            "Reviewer interpretation: two bins pass both the odd-event data checks and the local MC-retention guardrail. The remaining four bins retain the paper-contract cuts.",
            styles["Callout"],
        )
    )
    flow.append(PageBreak())

    flow.append(Paragraph("Reproducibility and Limits", styles["Section"]))
    flow.append(
        Paragraph(
            "The PDF dependency was installed locally under vendor/python, and this report generator imports it from there before touching any global Python environment.",
            styles["BodySmall"],
        )
    )
    reproducibility_table = [
        ["Item", "Value"],
        ["Generator", "scripts/make_d0_peak_best_checks_report_pdf.py"],
        ["Output PDF", rel(OUT_PDF)],
        ["Installed local packages", "reportlab, pypdf, pillow under vendor/python"],
        ["Primary D0 sidecar", "derived_datasets/d0_mass_peak_fit_result.json"],
        ["Primary plot summary", "plots/d0_peak_plots/d0_peak_fit_summary.csv"],
        ["Cut-decision source", "derived_datasets/algorithmic_selection_cut_recommendations.csv"],
    ]
    flow.append(paragraph_table(reproducibility_table, [2.15 * inch, 6.90 * inch], styles["Tiny"]))
    flow.append(Spacer(1, 0.14 * inch))
    flow.append(Paragraph("What this report should not be used for", styles["BodySmall"]))
    flow.extend(
        bullet_list(
            [
                "It is not a final corrected D0 cross-section result.",
                "It does not replace final raw-yield workspaces, fit variations, or systematic uncertainty propagation.",
                "It does not validate trigger/luminosity corrections, EM pileup, prompt fraction, or pThat-stitched efficiencies.",
                "It does not make Figures 017/018 plot-ready; those still need exact MINIAOD event matching and charged-candidate spectra.",
            ],
            styles["BodySmall"],
        )
    )
    flow.append(Spacer(1, 0.08 * inch))
    flow.append(
        Paragraph(
            "Best next check: generate final-style D0 mass fit workspaces in the accepted bins using the promoted rectangular cuts, then compare yields and peak stability before any efficiency or cross-section combination.",
            styles["Callout"],
        )
    )

    doc.build(flow, onFirstPage=page_header_footer, onLaterPages=page_header_footer)

    digest = sha256(OUT_PDF)
    OUT_SHA.write_text(f"{digest}  {rel(OUT_PDF)}\n")
    page_count = len(PdfReader(str(OUT_PDF)).pages)
    metadata = {
        "pdf": rel(OUT_PDF),
        "sha256": digest,
        "pages": page_count,
        "status": "ok",
    }
    OUT_META.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    print(json.dumps(metadata, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
