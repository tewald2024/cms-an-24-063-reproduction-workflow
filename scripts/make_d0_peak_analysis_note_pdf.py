#!/usr/bin/env python3
"""Build a prose-style D0 peak diagnostic analysis note PDF."""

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
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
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
OUT_PDF = OUT_DIR / "d0_peak_analysis_note.pdf"
OUT_SHA = OUT_DIR / "d0_peak_analysis_note.sha256.txt"
OUT_META = OUT_DIR / "d0_peak_analysis_note.meta.json"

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


def table(data: list[list[object]], col_widths: list[float] | None = None, font_size: float = 7.2) -> Table:
    out = Table(data, colWidths=col_widths, hAlign="LEFT", repeatRows=1)
    out.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243447")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), font_size),
                ("FONTSIZE", (0, 1), (-1, -1), font_size - 0.3),
                ("LEADING", (0, 0), (-1, -1), font_size + 2.0),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d4d9df")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7fa")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return out


def figure(path: Path, caption: str, styles, max_w: float = 6.35 * inch, max_h: float = 4.45 * inch):
    return KeepTogether(
        [
            scaled_image(path, max_w, max_h),
            Spacer(1, 0.05 * inch),
            Paragraph(caption, styles["Caption"]),
            Spacer(1, 0.11 * inch),
        ]
    )


def compact_status(text: str) -> str:
    return {
        "accepted_algorithmic_update": "accepted update",
        "retain_paper_contract": "retain paper",
    }.get(text, text)


def compact_diagnostic_status(text: str) -> str:
    return {
        "accepted_diagnostic": "accepted",
        "entry_limited": "entry limited",
        "low_sideband_significance": "low sideband Z",
    }.get(text, text)


def compact_readiness(text: str) -> str:
    return {
        "priority_smoke_test_blocked": "priority smoke test blocked",
        "contract_cut_fit_blocked": "contract fit blocked",
        "not_ready_low_sideband_significance": "low sideband Z",
        "not_ready_statistics_limited": "entry limited",
    }.get(text, text)


def compact_smoke_status(text: str) -> str:
    return {
        "converged_positive_yield": "converged",
        "converged_positive_yield_statistics_limited": "converged, stat limited",
    }.get(text, text)


def page_header_footer(canvas, doc) -> None:
    canvas.saveState()
    width, height = letter
    canvas.setStrokeColor(colors.HexColor("#cfd6de"))
    canvas.setLineWidth(0.5)
    canvas.line(0.62 * inch, height - 0.45 * inch, width - 0.62 * inch, height - 0.45 * inch)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#5f6b78"))
    canvas.drawString(0.62 * inch, 0.34 * inch, "D0 peak diagnostic analysis note")
    canvas.drawRightString(width - 0.62 * inch, 0.34 * inch, f"{doc.page}")
    canvas.restoreState()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    peak_result = read_json(DERIVED / "d0_mass_peak_fit_result.json")
    peak_rows = read_csv(DERIVED / "d0_mass_peak_fit_summary.csv")
    plot_rows = read_csv(WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_fit_summary.csv")
    reco_rows = read_csv(DERIVED / "algorithmic_selection_cut_recommendations.csv")
    promoted_rows = read_csv(DERIVED / "d0_promoted_cut_mass_fit_check_summary.csv")
    readiness_result = read_json(DERIVED / "d0_final_yield_extraction_readiness.json")
    smoke_rows = read_csv(DERIVED / "d0_final_style_raw_yield_smoke_test_summary.csv")
    mc_template_rows = read_csv(DERIVED / "d0_mc_template_raw_yield_check_summary.csv")

    nominal_sidecar = peak_result["nominal"]
    data_inclusive = next(row for row in plot_rows if row["sample"] == "data" and row["bin"] == "inclusive")
    data_bins = [row for row in plot_rows if row["sample"] == "data" and row["bin"] != "inclusive"]
    mc_combined = next(row for row in plot_rows if row["sample"] == "mc_combined_pthat0")
    accepted_topo = [
        row
        for row in reco_rows
        if row["component"] == "d0_topology" and row["status"] == "accepted_algorithmic_update"
    ]
    all_topo = [row for row in reco_rows if row["component"] == "d0_topology"]
    promoted_full = [
        row
        for row in promoted_rows
        if row["selection_label"] == "recommended_current" and row["split"] == "full"
    ]
    promoted_full.sort(key=lambda row: row["kinematic_bin"])
    promoted_accepted = [
        row for row in promoted_full if row["decision_status"] == "accepted_algorithmic_update"
    ]
    readiness_rows = sorted(readiness_result["per_bin_readiness"], key=lambda row: row["kinematic_bin"])
    priority_bins = readiness_result["priority_bins_for_smoke_test"]
    smoke_rows.sort(key=lambda row: row["kinematic_bin"])
    mc_template_rows.sort(key=lambda row: row["kinematic_bin"])
    peak_variants = [
        float(row["peak_mass_GeV"])
        for row in peak_rows
        if row["method"] == "gaussian_plus_polynomial" and row["peak_mass_GeV"]
    ]
    peak_span_mev = (max(peak_variants) - min(peak_variants)) * 1000.0
    sidecar_delta_mev = (float(nominal_sidecar["peak_mass_GeV"]) - D0_REF_MASS_GEV) * 1000.0
    nominal_delta_mev = (float(data_inclusive["peak_mass_GeV"]) - D0_REF_MASS_GEV) * 1000.0
    mc_delta_mev = (float(mc_combined["peak_mass_GeV"]) - D0_REF_MASS_GEV) * 1000.0

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="NoteTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=27,
            alignment=0,
            textColor=colors.HexColor("#17212b"),
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="NoteSubtitle",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#3d4955"),
            spaceAfter=16,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Section",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=13.5,
            leading=17,
            textColor=colors.HexColor("#243447"),
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodyNote",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=9.6,
            leading=13.4,
            textColor=colors.HexColor("#202b35"),
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Caption",
            parent=styles["BodyText"],
            fontName="Helvetica-Oblique",
            fontSize=7.7,
            leading=9.5,
            textColor=colors.HexColor("#4b5866"),
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Small",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=7.3,
            leading=9.2,
            textColor=colors.HexColor("#202b35"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="Callout",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=9.1,
            leading=12.2,
            textColor=colors.HexColor("#17324a"),
            backColor=colors.HexColor("#eef5fb"),
            borderColor=colors.HexColor("#b9cad8"),
            borderWidth=0.5,
            borderPadding=7,
            spaceBefore=4,
            spaceAfter=9,
        )
    )

    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=letter,
        rightMargin=0.70 * inch,
        leftMargin=0.70 * inch,
        topMargin=0.68 * inch,
        bottomMargin=0.62 * inch,
        title="D0 Peak Diagnostic Analysis Note",
        author="Codex reproduction workflow",
    )

    story = []
    story.append(Paragraph("D0 Peak Diagnostic Analysis Note", styles["NoteTitle"]))
    story.append(
        Paragraph(
            "This note summarizes the strongest locally reproduced evidence for the D0 mass peak "
            "in the current workflow. It focuses on the mass peak, the stability checks around that "
            "peak, and the limited topology-cut cross-checks that are available now. It deliberately "
            "does not claim a final corrected cross section.",
            styles["NoteSubtitle"],
        )
    )

    story.append(Paragraph("Scope and present status", styles["Section"]))
    story.append(
        Paragraph(
            "The available evidence supports a diagnostic statement: the reduced data sidecars and "
            "the local limited D0 skim contain a visible D0-like invariant-mass peak near the reference "
            f"mass used by the scripts, {D0_REF_MASS_GEV:.5f} GeV. The inclusive sidecar fit gives "
            f"a nominal peak at {float(nominal_sidecar['peak_mass_GeV']):.6f} GeV, while the nominal-cut "
            f"local skim fit gives {float(data_inclusive['peak_mass_GeV']):.6f} GeV. These are close "
            "enough for the current reproduction layer to treat the D0 peak as present and usable for "
            "diagnostic follow-up.",
            styles["BodyNote"],
        )
    )
    story.append(
        Paragraph(
            "The status remains diagnostic because the current artifacts are not the final analysis "
            "fit products. The final note still needs frozen mass-fit workspaces, systematic refits, "
            "efficiency corrections, trigger and luminosity corrections, prompt-fraction treatment, "
            "EM pileup corrections, and uncertainty propagation before any corrected physics result "
            "can be quoted.",
            styles["Callout"],
        )
    )

    story.append(Paragraph("Inputs and selections used here", styles["Section"]))
    story.append(
        Paragraph(
            "Two related but distinct inputs enter this check. The first is the inclusive Dmass "
            "histogram sidecar produced from the real reduced skim. That sidecar is used for the "
            "mass-position stability fit because it is compact, hash-tracked, and easy to rerun. The "
            "second input is the local limited D0 candidate skim, from which the nominal-cut peak plots "
            "are made using DpassCutNominal together with the plotted mass and kinematic requirements. "
            "The inclusive nominal-cut selection is 1.7 < m(K pi) < 2.0 GeV, 2 < pT(D0) < 12 GeV, "
            "|y(D0)| < 2, and DpassCutNominal.",
            styles["BodyNote"],
        )
    )
    story.append(
        Paragraph(
            "The local MC overlay comes from capped pThat0 prompt and nonprompt BeamA/BeamB samples. "
            "It is included only as a qualitative mass-shape and peak-position sanity check. It is not "
            "pThat stitched, not efficiency weighted, and not normalized as a final signal model.",
            styles["BodyNote"],
        )
    )

    story.append(Paragraph("Inclusive sidecar mass peak", styles["Section"]))
    story.append(
        Paragraph(
            "The inclusive sidecar gives the cleanest compact check of the peak position. The nominal "
            "reviewer fit uses a Gaussian signal plus a quadratic polynomial background over "
            "1.74 < m(K pi) < 1.98 GeV. It finds a peak at "
            f"{float(nominal_sidecar['peak_mass_GeV']):.6f} GeV, with a fitted width of "
            f"{float(nominal_sidecar['sigma_GeV']) * 1000.0:.2f} MeV and chi2/ndof "
            f"{float(nominal_sidecar['chi2_ndof']):.3f}. Relative to the reference mass, this fit is "
            f"{sidecar_delta_mev:+.2f} MeV shifted. Across the Gaussian-plus-polynomial fit variants, "
            f"the fitted peak positions span {peak_span_mev:.3f} MeV, which is small compared with the "
            "diagnostic resolution scale.",
            styles["BodyNote"],
        )
    )
    story.append(
        figure(
            WORKDIR / "plots" / "data_plot_001" / "data_plot_001_inclusive_d0_mass.png",
            "Figure 1: Inclusive D0 mass sidecar used for the compact peak-position check. The vertical guide marks the reference mass used by the scripts.",
            styles,
        )
    )
    fit_table = [["Fit variant", "Range", "Background", "Peak GeV", "Sigma MeV", "chi2/ndof"]]
    for row in peak_rows:
        if row["method"] != "gaussian_plus_polynomial":
            continue
        fit_table.append(
            [
                row["notes"].replace("nominal reviewer peak fit", "nominal"),
                row["fit_range"].replace("_", " "),
                row["background_model"],
                fmt(row["peak_mass_GeV"], 6),
                f"{float(row['sigma_GeV']) * 1000.0:.2f}",
                fmt(row["chi2_ndof"], 3),
            ]
        )
    story.append(table(fit_table, [1.45 * inch, 1.25 * inch, 0.85 * inch, 0.88 * inch, 0.78 * inch, 0.75 * inch], 7.3))

    story.append(Paragraph("Nominal-cut peak in the local skim", styles["Section"]))
    story.append(
        Paragraph(
            "The nominal-cut local skim check is the most useful visual confirmation. It applies "
            "DpassCutNominal and shows a clear peak on top of a smooth combinatorial background. The "
            f"inclusive plot contains {fmt_int(data_inclusive['hist_integral'])} candidates and the "
            f"diagnostic fit returns m(D0) = {float(data_inclusive['peak_mass_GeV']):.6f} GeV with "
            f"sigma = {float(data_inclusive['sigma_GeV']) * 1000.0:.2f} MeV and chi2/ndof "
            f"{float(data_inclusive['chi2_ndof']):.3f}. The fitted mass is {nominal_delta_mev:+.2f} MeV "
            "relative to the reference value.",
            styles["BodyNote"],
        )
    )
    story.append(
        figure(
            WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_data_nominal_inclusive.png",
            "Figure 2: Inclusive nominal-cut D0 mass distribution from the local limited data skim. This is a diagnostic fit, not the final raw-yield extraction.",
            styles,
        )
    )

    story.append(Paragraph("Behavior in analysis bins", styles["Section"]))
    story.append(
        Paragraph(
            "The analysis-bin view shows where the present local skim has enough entries for meaningful "
            "diagnostic fits. The 2-5 GeV and 5-8 GeV bins provide visible peaks and usable fit checks. "
            "The split 8-12 GeV bins are sparse; the current script therefore marks those fits as "
            "skipped_low_entries. That is a sensible reviewer outcome: the bin view supports a peak "
            "sanity check, but it should not be promoted into final bin-by-bin yield evidence.",
            styles["BodyNote"],
        )
    )
    story.append(
        figure(
            WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_data_nominal_analysis_bins.png",
            "Figure 3: Nominal-cut D0 mass distributions split into the current analysis bins. Sparse high-pT split bins are intentionally not overfit.",
            styles,
            max_h=4.85 * inch,
        )
    )
    bin_table = [["Bin", "Candidates", "Fit status", "Peak GeV", "Sigma MeV", "chi2/ndof"]]
    for row in data_bins:
        sigma = float_or_none(row["sigma_GeV"])
        bin_table.append(
            [
                row["bin"],
                fmt_int(row["hist_integral"]),
                row["fit_status"],
                fmt(row["peak_mass_GeV"], 6),
                f"{sigma * 1000.0:.2f}" if sigma is not None else "n/a",
                fmt(row["chi2_ndof"], 3),
            ]
        )
    story.append(table(bin_table, [1.35 * inch, 0.72 * inch, 1.18 * inch, 0.82 * inch, 0.78 * inch, 0.72 * inch], 6.9))

    story.append(PageBreak())
    story.append(Paragraph("MC overlay sanity check", styles["Section"]))
    story.append(
        Paragraph(
            "The area-normalized MC overlay confirms that the limited local signal MC samples also "
            "contain a strong D0-like mass structure. The combined capped pThat0 sample gives a peak "
            f"at {float(mc_combined['peak_mass_GeV']):.6f} GeV, corresponding to {mc_delta_mev:+.2f} MeV "
            "relative to the same reference mass. The combined MC fit has a larger chi2/ndof than the "
            "data diagnostic fit, so it should be read as a mass-shape sanity check rather than a final "
            "resolution or calibration model.",
            styles["BodyNote"],
        )
    )
    story.append(
        figure(
            WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_data_mc_nominal_overlay.png",
            "Figure 4: Area-normalized comparison of data and local capped pThat0 MC. The overlay is qualitative; it is not a stitched or reweighted MC prediction.",
            styles,
        )
    )

    story.append(Paragraph("Topology-cut checks tied to the peak", styles["Section"]))
    story.append(
        Paragraph(
            "The D0 topology checks are included because any future raw-yield extraction depends on the "
            "chosen rectangular cuts. The current guarded decision layer compares paper-contract cuts "
            "with algorithmic alternatives using odd-event data sideband validation and a local pThat0 "
            "MC signal-retention guardrail. Only two of the six D0 topology bins pass all guardrails and "
            "are accepted as algorithmic updates. The other four bins retain the paper-contract cuts.",
            styles["BodyNote"],
        )
    )
    topo_table = [["Bin", "Recommended cut", "Decision", "Score", "MC retention"]]
    for row in all_topo:
        topo_table.append(
            [
                row["scope"],
                row["recommended_value"],
                compact_status(row["status"]),
                fmt(row["primary_metric_value"], 3),
                fmt(row["secondary_metric_value"], 3),
            ]
        )
    story.append(table(topo_table, [0.96 * inch, 2.58 * inch, 0.88 * inch, 0.60 * inch, 0.72 * inch], 6.3))
    accepted_text = "; ".join(f"{row['scope']}: {row['recommended_value']}" for row in accepted_topo)
    story.append(
        KeepTogether(
            [
                Paragraph(
                    f"The accepted updates are {accepted_text}. These updates are still part of a "
                    "diagnostic decision layer, not a final physics selection; the full efficiency, "
                    "trigger, luminosity, prompt-fraction, and systematic stack has not yet been propagated.",
                    styles["BodyNote"],
                )
            ]
        )
    )

    story.append(Paragraph("Promoted-cut mass-fit follow-up", styles["Section"]))
    story.append(
        Paragraph(
            "The next local check applies the current recommended topology cuts back to the real-data "
            "candidate table and refits the D0 mass peak in each bin. This is a stricter test than the "
            "cut-recommendation table alone because the promoted cuts must still leave a visible, stable "
            "mass peak. The full-split result accepts the low-pT central update and the mid-pT forward "
            "update as diagnostic follow-up candidates. The high-pT split bins remain weak in the local "
            "reduced table: one has low sideband significance and the other is entry limited.",
            styles["BodyNote"],
        )
    )
    promoted_table = [["Bin", "Decision", "Status", "N", "S-sub", "Fit yield", "Peak d MeV"]]
    for row in promoted_full:
        promoted_table.append(
            [
                row["kinematic_bin"],
                compact_status(row["decision_status"]),
                compact_diagnostic_status(row["diagnostic_status"]),
                fmt_int(row["candidates"]),
                fmt(row["sideband_subtracted_signal"], 1),
                fmt(row["fit_yield_count"], 1),
                fmt(row["peak_delta_mev"], 2),
            ]
        )
    story.append(
        table(
            promoted_table,
            [1.02 * inch, 0.86 * inch, 0.90 * inch, 0.45 * inch, 0.52 * inch, 0.58 * inch, 0.62 * inch],
            6.1,
        )
    )
    accepted_promoted_text = "; ".join(
        f"{row['kinematic_bin']} ({fmt_int(row['candidates'])} candidates, "
        f"S-sub = {fmt(row['sideband_subtracted_signal'], 1)}, "
        f"fit yield = {fmt(row['fit_yield_count'], 1)})"
        for row in promoted_accepted
    )
    story.append(
        Paragraph(
            f"The accepted promoted-cut rows are {accepted_promoted_text}. These rows are useful "
            "for deciding where final-style raw-yield fits should be attempted first, but they are "
            "still diagnostic single-Gaussian-plus-polynomial fits. They do not yet include the final "
            "double-Gaussian signal model, swapped component, archived RooFit-style workspaces, or "
            "systematic variations.",
            styles["BodyNote"],
        )
    )

    story.append(PageBreak())
    story.append(Paragraph("Final yield-extraction readiness", styles["Section"]))
    story.append(
        Paragraph(
            "A reviewer pass was then run against the final raw-yield-extraction requirements. The "
            "result is deliberately blocking rather than permissive. The analysis contract requires a "
            "double-Gaussian shared-mean signal, exponential combinatorial background, a single-Gaussian "
            "swapped component, and a nominal 1.70-2.00 GeV fit range. The local promoted-cut products "
            "do not yet provide saved final fit workspaces or equivalent serialized final fit objects "
            "with convergence status, yield uncertainties, pull checks, and systematic variants.",
            styles["BodyNote"],
        )
    )
    story.append(
        Paragraph(
            "The two accepted promoted-cut bins therefore become the priority smoke-test bins for the "
            f"next reproducibility pass: {', '.join(priority_bins)}. This was a useful narrowing of the "
            "work, but it is not a physics yield result. The high-pT split bins remain statistics "
            "limited in the reduced table and should be flagged explicitly if final-style fits are "
            "attempted before canonical inputs are available.",
            styles["Callout"],
        )
    )
    readiness_table = [["Bin", "Diagnostic", "Fit yield", "Peak d MeV", "Readiness"]]
    for row in readiness_rows:
        readiness_table.append(
            [
                row["kinematic_bin"],
                compact_diagnostic_status(row["diagnostic_status"]),
                fmt(row["diagnostic_fit_yield"], 1),
                fmt(row["diagnostic_peak_delta_mev"], 2),
                compact_readiness(row["readiness"]),
            ]
        )
    story.append(table(readiness_table, [1.05 * inch, 0.88 * inch, 0.65 * inch, 0.70 * inch, 1.65 * inch], 6.3))
    story.append(
        Paragraph(
            "The exact follow-up check is a final-style D0 raw-yield extraction smoke test in the "
            "priority bins, producing per-bin serialized fit objects, fit-result JSON/CSV, mass plots "
            "with pull panels, nominal and alternate-background variants, and an explicit swapped-component "
            "constraint or documented fallback.",
            styles["BodyNote"],
        )
    )

    story.append(Paragraph("Reduced-table final-style smoke test", styles["Section"]))
    story.append(
        Paragraph(
            "That smoke test was run with SciPy's bounded least-squares optimizer. Its nominal model uses "
            "a double-Gaussian shared-mean signal, an exponential background, and a broad single-Gaussian "
            "swapped fallback constrained below 20 percent of the signal yield. An alternate positive "
            "linear-shape background and a no-swapped cross-check are also serialized. This is useful "
            "fit plumbing: both priority bins converge with positive yields, and the fitted peaks remain "
            "near the D0 mass region.",
            styles["BodyNote"],
        )
    )
    smoke_table = [["Bin", "Status", "N fit", "Yield", "Unc", "Peak GeV", "chi2/ndof", "Alt yield"]]
    for row in smoke_rows:
        smoke_table.append(
            [
                row["kinematic_bin"],
                compact_smoke_status(row["smoke_status"]),
                fmt_int(row["fit_range_candidates"]),
                fmt(row["signal_yield"], 1),
                fmt(row["signal_yield_uncertainty"], 1),
                fmt(row["mu_GeV"], 5),
                fmt(row["chi2_ndof"], 2),
                fmt(row["alternate_signal_yield"], 1),
            ]
        )
    story.append(
        table(
            smoke_table,
            [1.02 * inch, 1.08 * inch, 0.45 * inch, 0.55 * inch, 0.50 * inch, 0.62 * inch, 0.58 * inch, 0.58 * inch],
            6.0,
        )
    )
    story.append(
        Paragraph(
            "The reviewer limitation is still strong. The smoke test is not a final raw-yield extraction, "
            "because it uses the reduced candidate table rather than canonical full production, uses a "
            "fallback swapped component rather than the analysis-note MC-template treatment available "
            "in the full workflow, and the nominal swapped fallback fits numerically to zero in both "
            "priority bins. The mid-pT forward priority bin is explicitly statistics limited and has "
            "parameters near bounds even though the optimizer converges. This result is therefore best "
            "read as a plumbing check that motivates replacing the analytic swapped fallback with an "
            "MC-derived template.",
            styles["Callout"],
        )
    )

    story.append(Paragraph("Local MC-template raw-yield check", styles["Section"]))
    story.append(
        Paragraph(
            "The next check moves closer to the analysis note mass model by replacing the analytic "
            "signal and swapped fallback shapes with fixed templates derived from local capped pThat0 "
            "MC candidates. The signal template is selected with DisSignalCalc, and the swapped proxy "
            "is selected with Dgen == 23344 and not DisSignalCalc. The data fit keeps the same priority "
            "bins, event selection, promoted topology cuts, 1.70-2.00 GeV fit range, and an exponential "
            "combinatorial background. A positive linear-background variant is saved as a local shape "
            "stability cross-check.",
            styles["BodyNote"],
        )
    )
    mc_template_table = [
        ["Bin", "Data N", "MC sig", "MC swap", "Signal", "Unc", "Swap", "Bkg", "M/D", "Alt sig"]
    ]
    for row in mc_template_rows:
        mc_template_table.append(
            [
                row["kinematic_bin"],
                fmt_int(row["data_entries"]),
                fmt_int(row["mc_signal_entries"]),
                fmt_int(row["mc_swapped_entries"]),
                fmt(row["signal_yield"], 1),
                fmt(row["signal_yield_uncertainty"], 1),
                fmt(row["swapped_yield"], 1),
                fmt(row["background_yield"], 1),
                fmt(row["model_to_data_fraction"], 2),
                fmt(row["alternate_signal_yield"], 1),
            ]
        )
    story.append(
        table(
            mc_template_table,
            [0.92 * inch, 0.45 * inch, 0.50 * inch, 0.52 * inch, 0.50 * inch, 0.42 * inch, 0.45 * inch, 0.55 * inch, 0.42 * inch, 0.60 * inch],
            5.65,
        )
    )
    central_template = next(row for row in mc_template_rows if row["kinematic_bin"] == "pt2_5_absy0_1")
    forward_template = next(row for row in mc_template_rows if row["kinematic_bin"] == "pt5_8_absy1_2")
    story.append(
        Paragraph(
            "This check changes the interpretation of the priority bins in a useful way. In the "
            f"central low-pT bin, the fitted signal yield becomes {fmt(central_template['signal_yield'], 1)} "
            f"+/- {fmt(central_template['signal_yield_uncertainty'], 1)} with a nonzero swapped component "
            f"of {fmt(central_template['swapped_yield'], 1)} candidates and chi2/ndof "
            f"{fmt(central_template['chi2_ndof'], 2)}; the total model integral is "
            f"{fmt(central_template['model_to_data_fraction'], 2)} of the data count. In the mid-pT forward bin, the corresponding "
            f"signal yield is {fmt(forward_template['signal_yield'], 1)} +/- "
            f"{fmt(forward_template['signal_yield_uncertainty'], 1)}, with a swapped component of "
            f"{fmt(forward_template['swapped_yield'], 1)} and chi2/ndof "
            f"{fmt(forward_template['chi2_ndof'], 2)}, but the total model integral is only "
            f"{fmt(forward_template['model_to_data_fraction'], 2)} of the data count. The central yield is "
            f"lower than the analytic smoke-test yield by {fmt(central_template['nominal_minus_smoke_yield'], 1)} "
            "candidates, which is exactly the kind of model dependence this reproduction needs to expose "
            "before any final raw-yield claim.",
            styles["BodyNote"],
        )
    )
    story.append(
        Paragraph(
            "The reviewer accepts this only as a local MC-template raw-yield check. It is closer to the "
            "analysis note than the analytic smoke test, but it is still a binned least-squares sanity "
            "check rather than an extended-likelihood raw-yield extraction. The swapped component is fit "
            "with a local MC proxy shape, but its uncertainty is large in both bins, so this is not a "
            "final swapped-fraction constraint. The templates are candidate-level local capped pThat0 "
            "MC shapes: not pThat stitched, not D0 pT/y reweighted, not validated as the official "
            "swapped-template treatment, and not saved as RooFit workspaces.",
            styles["Callout"],
        )
    )

    story.append(Paragraph("Reviewer interpretation and next checks", styles["Section"]))
    story.append(
        Paragraph(
            "The strongest conclusion from this note is modest but important: the reproduced local "
            "artifacts contain a stable D0 mass peak, and the nominal-cut data visualization is consistent "
            "with that sidecar-level mass check. The peak persists in the low- and mid-pT diagnostic bins, "
            "while the sparse high-pT split bins are correctly treated as entry-limited. The local MC "
            "overlay provides a useful signal-shape cross-check, but it is not yet suitable for final "
            "normalization or efficiency work.",
            styles["BodyNote"],
        )
    )
    story.append(
        Paragraph(
            "The next analysis-note-quality step is to replace the capped pThat0 templates with "
            "pThat-stitched and D0 pT/y reweighted MC templates, then rerun the fixed-template fit "
            "and save RooFit-compatible per-bin workspaces plus pull plots. Only after those products "
            "are stable should the workflow move to efficiency maps, trigger/luminosity corrections, "
            "prompt fraction, EM pileup, and cross-section combination.",
            styles["Callout"],
        )
    )

    story.append(Paragraph("Reproducibility", styles["Section"]))
    story.append(
        Paragraph(
            "This PDF was generated with the workspace-local Python packages in vendor/python. The source "
            "script imports that directory before ReportLab, so the note can be regenerated with plain "
            "python3 from the workspace root. The report uses only local sidecars and plots from the "
            "current reproduction workspace. Paths below that begin with derived_datasets are run-local "
            "shorthand for master_agent/real_cern_derivation_run_2026-06-15/derived_datasets.",
            styles["BodyNote"],
        )
    )
    reproducibility = [
        ["Item", "Path or value"],
        ["Generator", "scripts/make_d0_peak_analysis_note_pdf.py"],
        ["Output", rel(OUT_PDF)],
        ["Primary mass-fit sidecar", "derived_datasets/d0_mass_peak_fit_result.json"],
        ["Plot-fit summary", "plots/d0_peak_plots/d0_peak_fit_summary.csv"],
        ["Cut recommendations", "derived_datasets/algorithmic_selection_cut_recommendations.csv"],
        ["Promoted-cut mass-fit check", "derived_datasets/d0_promoted_cut_mass_fit_check_summary.csv"],
        ["Final-yield readiness check", "derived_datasets/d0_final_yield_extraction_readiness.json"],
        ["Final-style smoke test", "derived_datasets/d0_final_style_raw_yield_smoke_test_summary.csv"],
        ["MC-template raw-yield check", "derived_datasets/d0_mc_template_raw_yield_check_summary.csv"],
    ]
    story.append(table(reproducibility, [1.65 * inch, 4.55 * inch], 6.8))

    doc.build(story, onFirstPage=page_header_footer, onLaterPages=page_header_footer)

    digest = sha256(OUT_PDF)
    OUT_SHA.write_text(f"{digest}  {rel(OUT_PDF)}\n")
    metadata = {
        "pdf": rel(OUT_PDF),
        "pages": len(PdfReader(str(OUT_PDF)).pages),
        "sha256": digest,
        "status": "ok",
    }
    OUT_META.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    print(json.dumps(metadata, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
