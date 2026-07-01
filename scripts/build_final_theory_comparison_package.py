#!/usr/bin/env python3
"""Build the final theory-comparison package.

The workspace now has final corrected data rows, a source-AN Fig. 63 no-breakup
probability map, and a source-AN Fig. 64 digitized theory-reference table.  The
digitized Fig. 64 table is used as a reference overlay for the current draft; it is
not an independent FONLL/CGC run.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
for vendor in (WORKDIR / "vendor" / "python_site", WORKDIR / "vendor" / "python"):
    if vendor.exists():
        sys.path.insert(0, str(vendor))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_058_064"
CONTRACT = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"
WORKFLOW = WORKDIR / "master_agent" / "ANALYSIS_REPRODUCTION_WORKFLOW.md"
BLUEPRINT = WORKDIR / "master_agent" / "STANDALONE_ANALYSIS_BLUEPRINT.md"
SOURCE_TEXT = WORKDIR / "tmp" / "pdfs" / "original_an_text.txt"

FINAL_CROSS_SECTIONS = NOTE_DIR / "final_cross_sections.csv"
FINAL_CROSS_SECTION_SUMMARY = NOTE_DIR / "final_cross_sections_summary.json"
THEORY_COMPONENT_SCAFFOLD = NOTE_DIR / "final_theory_component_scaffold.csv"
THEORY_BIN_SCAFFOLD = NOTE_DIR / "final_theory_bin_scaffold.csv"
EMD_PROMOTION_SUMMARY = NOTE_DIR / "final_emd_pileup_input_promotion_summary.json"
THEORY_EMD_NO_BREAKUP_SUMMARY = NOTE_DIR / "theory_emd_no_breakup_probability_summary.json"
THEORY_EMD_NO_BREAKUP_FINAL_MAP = NOTE_DIR / "theory_emd_no_breakup_probability_final_bin_map.csv"
THEORY_DIGITIZED_FIG64_SUMMARY = NOTE_DIR / "theory_prediction_digitized_fig64_summary.json"
THEORY_DIGITIZED_FIG64_FINAL_MAP = NOTE_DIR / "theory_prediction_digitized_fig64_final_bin_map.csv"

COMPARISON_CSV = NOTE_DIR / "final_theory_comparison_slots.csv"
MODEL_REQUIREMENTS_CSV = NOTE_DIR / "final_theory_model_requirements.csv"
NOTE_TABLE_CSV = NOTE_DIR / "final_theory_comparison_note_table.csv"
SUMMARY_JSON = NOTE_DIR / "final_theory_comparison_summary.json"
DASHBOARD_PNG = PLOT_DIR / "final_theory_comparison_data_ready_dashboard.png"
RATIO_SLOTS_PNG = PLOT_DIR / "final_theory_comparison_ratio_slots.png"

NOMINAL_THEORY_MODEL = "GgammaA_FONLL_EPPS21"
POLICY = "policy:source_an_fig64_digitized_reference_nominal_epps21"

COMPARISON_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "data_d2sigma_dpTdy_nb_per_GeV",
    "data_stat_unc_nb_per_GeV",
    "data_syst_unc_nb_per_GeV",
    "data_total_unc_nb_per_GeV",
    "data_status",
    "expected_theory_models",
    "theory_source_model",
    "theory_source",
    "theory_central_nb_per_GeV",
    "theory_unc_low_nb_per_GeV",
    "theory_unc_high_nb_per_GeV",
    "theory_prediction_status",
    "theory_emd_no_breakup_status",
    "theory_emd_no_breakup_probability",
    "theory_emd_no_breakup_source",
    "data_over_theory",
    "data_over_theory_stat_unc",
    "data_over_theory_total_unc",
    "ratio_status",
    "policy_marker",
    "blocking_gap",
    "next_action",
]

MODEL_COLUMNS = [
    "model_key",
    "role",
    "required_inputs",
    "current_status",
    "source_evidence",
    "blocking_gap",
    "next_action",
]

NOTE_TABLE_COLUMNS = [
    "topology",
    "bins",
    "data_ready_bins",
    "theory_ready_bins",
    "ratio_ready_bins",
    "data_nonzero_bins",
    "data_cross_section_range_nb_per_GeV",
    "policy",
]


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


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def as_float(row: dict[str, str], key: str) -> float:
    value = row.get(key, "")
    if value == "":
        return math.nan
    return float(value)


def read_theory_contract() -> dict[str, str]:
    values: dict[str, str] = {}
    in_theory = False
    for raw_line in CONTRACT.read_text().splitlines():
        line = raw_line.rstrip()
        if line == "theory:":
            in_theory = True
            continue
        if in_theory and line and not raw_line.startswith(" "):
            break
        if in_theory and ":" in line:
            key, value = line.strip().split(":", 1)
            values[key.strip()] = value.strip().strip('"')
    return values


def build_model_requirements() -> list[dict[str, object]]:
    theory = read_theory_contract()
    source_refs = [rel(CONTRACT), rel(WORKFLOW), rel(BLUEPRINT)]
    if SOURCE_TEXT.exists():
        source_refs.append(rel(SOURCE_TEXT))
    digitized_ready = THEORY_DIGITIZED_FIG64_SUMMARY.exists() and THEORY_DIGITIZED_FIG64_FINAL_MAP.exists()
    if digitized_ready:
        source_refs.extend([rel(THEORY_DIGITIZED_FIG64_SUMMARY), rel(THEORY_DIGITIZED_FIG64_FINAL_MAP)])
    source_evidence = "; ".join(source_refs)
    return [
        {
            "model_key": "GgammaA_FONLL_EPPS21",
            "role": "nominal nuclear-PDF comparison",
            "required_inputs": (
                f"{theory.get('framework', 'FONLL')} with {theory.get('photon_pdf', 'GRV')} photon PDF, "
                f"{theory.get('proton_pdf', 'CT18')} proton PDF, "
                f"{theory.get('nuclear_pdf_nominal', 'EPPS21')} lead nuclear PDF, "
                f"D0 fragmentation fraction {theory.get('fragmentation_fraction_for_CMS_D0_comparison', '0.577')}, "
                "scale/mass envelope, and bin-integrated UPC photon flux"
            ),
            "current_status": "ready_source_an_fig64_digitized_reference" if digitized_ready else "blocked_no_machine_readable_prediction_table",
            "source_evidence": source_evidence,
            "blocking_gap": (
                "Closed for the current draft by source-AN Fig. 64 digitization; not an independent FONLL run"
                if digitized_ready
                else "No 18-bin central/lower/upper prediction values are present in the workspace"
            ),
            "next_action": (
                "Replace with original FONLL numeric table if reviewers require non-digitized theory provenance"
                if digitized_ready
                else "Load or generate the frozen EPPS21 FONLL table and rerun the ratio fill step"
            ),
        },
        {
            "model_key": "GgammaA_FONLL_CT18",
            "role": "free-proton PDF comparison",
            "required_inputs": (
                f"{theory.get('framework', 'FONLL')} with {theory.get('photon_pdf', 'GRV')} photon PDF, "
                f"{theory.get('proton_pdf', 'CT18')} proton PDF, no lead nuclear modification, "
                f"D0 fragmentation fraction {theory.get('fragmentation_fraction_for_CMS_D0_comparison', '0.577')}, "
                "and the same bin integration as the data"
            ),
            "current_status": "ready_source_an_fig64_digitized_reference" if digitized_ready else "blocked_no_machine_readable_prediction_table",
            "source_evidence": source_evidence,
            "blocking_gap": (
                "Closed for the current draft by source-AN Fig. 64 digitization; not an independent FONLL run"
                if digitized_ready
                else "No 18-bin central/lower/upper prediction values are present in the workspace"
            ),
            "next_action": (
                "Keep as digitized reference sidecar or replace with original CT18 numeric table"
                if digitized_ready
                else "Load or generate the frozen CT18 reference table and rerun the ratio fill step"
            ),
        },
        {
            "model_key": "GgammaA_FONLL_NNPDF30",
            "role": "alternative nuclear-PDF envelope",
            "required_inputs": (
                f"{theory.get('framework', 'FONLL')} with {theory.get('alternative_pdf', 'NNPDF3.0')} alternative PDF "
                "and matching UPC bin integration"
            ),
            "current_status": "not_in_source_an_fig64_final_comparison_optional",
            "source_evidence": source_evidence,
            "blocking_gap": "NNPDF3.0 appears in the theory-development plots but not in the final source-AN Fig. 64 comparison",
            "next_action": "Attach NNPDF3.0 only if reviewers want the alternative-PDF envelope retained in the final comparison",
        },
        {
            "model_key": "CGC_reference",
            "role": "optional saturation-model comparison",
            "required_inputs": "Accepted CGC central and uncertainty prediction values in the same 18 final bins",
            "current_status": "ready_source_an_fig64_digitized_central_reference" if digitized_ready else "blocked_no_machine_readable_prediction_table",
            "source_evidence": source_evidence if digitized_ready else rel(SOURCE_TEXT) if SOURCE_TEXT.exists() else rel(BLUEPRINT),
            "blocking_gap": (
                "Closed for the current draft by source-AN Fig. 64 central-line digitization; no CGC uncertainty band is present in the plot"
                if digitized_ready
                else "The source AN mentions a CGC comparison, but this workspace has no numeric CGC table"
            ),
            "next_action": (
                "Keep as central-only digitized reference unless an original CGC table is provided"
                if digitized_ready
                else "Attach the accepted CGC prediction table or remove the CGC slot from final comparisons"
            ),
        },
        {
            "model_key": "EMD_no_breakup",
            "role": "theory-side topology correction",
            "required_inputs": "Bin-by-bin no-breakup probability at D0 kinematic level for Xn0n/gammaN and 0nXn/Ngamma",
            "current_status": (
                "ready_source_an_fig63_probability_map"
                if THEORY_EMD_NO_BREAKUP_SUMMARY.exists() and THEORY_EMD_NO_BREAKUP_FINAL_MAP.exists()
                else "blocked_no_bin_no_breakup_probability_table"
            ),
            "source_evidence": (
                rel(THEORY_EMD_NO_BREAKUP_SUMMARY)
                if THEORY_EMD_NO_BREAKUP_SUMMARY.exists()
                else rel(EMD_PROMOTION_SUMMARY)
                if EMD_PROMOTION_SUMMARY.exists()
                else rel(CONTRACT)
            ),
            "blocking_gap": (
                "Closed by source-AN Fig. 63 probability map; not an independent Starlight/photon-flux recalculation."
                if THEORY_EMD_NO_BREAKUP_SUMMARY.exists() and THEORY_EMD_NO_BREAKUP_FINAL_MAP.exists()
                else "The data-side EMDPU input is promoted, but the theory-side no-breakup probability table is absent"
            ),
            "next_action": (
                "Apply the mapped no-breakup probabilities once frozen FONLL/CGC central predictions are attached"
                if THEORY_EMD_NO_BREAKUP_SUMMARY.exists() and THEORY_EMD_NO_BREAKUP_FINAL_MAP.exists()
                else "Produce or attach the no-breakup probability table and apply it to the theory predictions"
            ),
        },
    ]


def build_comparison_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    expected_models = "GgammaA_FONLL_EPPS21; GgammaA_FONLL_CT18; CGC_reference"
    emd_by_bin: dict[str, dict[str, str]] = {}
    if THEORY_EMD_NO_BREAKUP_FINAL_MAP.exists():
        emd_by_bin = {row["bin_id"]: row for row in read_csv(THEORY_EMD_NO_BREAKUP_FINAL_MAP)}
    digitized_by_bin: dict[str, dict[str, str]] = {}
    if THEORY_DIGITIZED_FIG64_FINAL_MAP.exists():
        digitized_by_bin = {
            row["bin_id"]: row
            for row in read_csv(THEORY_DIGITIZED_FIG64_FINAL_MAP)
            if row.get("model_key") == NOMINAL_THEORY_MODEL
        }
    for row in read_csv(FINAL_CROSS_SECTIONS):
        pt_range = f"{row['pt_min_GeV']}-{row['pt_max_GeV']}"
        y_range = f"[{row['y_min']},{row['y_max']}]"
        emd_row = emd_by_bin.get(row["bin_id"], {})
        emd_probability = emd_row.get("theory_emd_no_breakup_probability", "")
        emd_status = (
            "ready_source_an_fig63_probability_map"
            if emd_probability
            else "blocked_no_bin_no_breakup_probability_table"
        )
        theory_row = digitized_by_bin.get(row["bin_id"], {})
        theory_central = theory_row.get("theory_central_nb_per_GeV", "")
        theory_unc_low = theory_row.get("theory_unc_low_nb_per_GeV", "")
        theory_unc_high = theory_row.get("theory_unc_high_nb_per_GeV", "")
        theory_ready = bool(theory_central)
        data_value = float(row["d2sigma_dpTdy_nb_per_GeV"])
        data_stat = float(row["stat_unc_nb_per_GeV"])
        data_total = float(row["total_unc_nb_per_GeV"])
        if theory_ready:
            theory_value = float(theory_central)
            ratio = data_value / theory_value if theory_value > 0 else math.nan
            ratio_stat = data_stat / theory_value if theory_value > 0 else math.nan
            ratio_total = data_total / theory_value if theory_value > 0 else math.nan
        else:
            ratio = math.nan
            ratio_stat = math.nan
            ratio_total = math.nan
        rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range,
                "y_range": y_range,
                "data_d2sigma_dpTdy_nb_per_GeV": row["d2sigma_dpTdy_nb_per_GeV"],
                "data_stat_unc_nb_per_GeV": row["stat_unc_nb_per_GeV"],
                "data_syst_unc_nb_per_GeV": row["syst_unc_nb_per_GeV"],
                "data_total_unc_nb_per_GeV": row["total_unc_nb_per_GeV"],
                "data_status": "ready_promoted_final_cross_section",
                "expected_theory_models": expected_models,
                "theory_source_model": NOMINAL_THEORY_MODEL if theory_ready else "",
                "theory_source": rel(THEORY_DIGITIZED_FIG64_FINAL_MAP) if theory_ready else "",
                "theory_central_nb_per_GeV": theory_central,
                "theory_unc_low_nb_per_GeV": theory_unc_low,
                "theory_unc_high_nb_per_GeV": theory_unc_high,
                "theory_prediction_status": "ready_source_an_fig64_digitized_nominal_epps21" if theory_ready else "blocked_no_machine_readable_prediction_table",
                "theory_emd_no_breakup_status": emd_status,
                "theory_emd_no_breakup_probability": emd_probability,
                "theory_emd_no_breakup_source": rel(THEORY_EMD_NO_BREAKUP_FINAL_MAP) if emd_probability else "",
                "data_over_theory": "" if not math.isfinite(ratio) else ratio,
                "data_over_theory_stat_unc": "" if not math.isfinite(ratio_stat) else ratio_stat,
                "data_over_theory_total_unc": "" if not math.isfinite(ratio_total) else ratio_total,
                "ratio_status": "ready_source_an_fig64_digitized_reference_ratio" if theory_ready else "blocked_theory_missing_no_ratio_computed",
                "policy_marker": POLICY,
                "blocking_gap": (
                    "No blocking gap for the digitized-reference overlay; original FONLL/CGC numeric tables are still preferred for non-digitized provenance"
                    if theory_ready
                    else (
                        "Final data row and source-AN Fig. 63 no-breakup probability exist, but no accepted numeric theory central/uncertainty values exist for this bin"
                        if emd_probability
                        else "Final data row exists, but no accepted numeric theory central/uncertainty values or no-breakup probability exist for this bin"
                    )
                ),
                "next_action": (
                    "Replace digitized Fig. 64 reference with original numeric FONLL/CGC table if required by reviewers"
                    if theory_ready
                    else "Fill theory_central/uncertainty columns from frozen FONLL/CGC tables, then compute data/theory ratios"
                ),
            }
        )
    return rows


def build_note_table(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for topology in ["Xn0n", "0nXn"]:
        selected = [row for row in rows if row["topology"] == topology]
        values = [float(row["data_d2sigma_dpTdy_nb_per_GeV"]) for row in selected]
        nonzero = [value for value in values if value > 0.0]
        if nonzero:
            value_range = f"{min(nonzero):.3g}-{max(nonzero):.3g}"
        else:
            value_range = "no nonzero rows"
        output.append(
            {
                "topology": topology,
                "bins": len(selected),
                "data_ready_bins": sum(row["data_status"] == "ready_promoted_final_cross_section" for row in selected),
                "theory_ready_bins": sum(str(row["theory_prediction_status"]).startswith("ready") for row in selected),
                "ratio_ready_bins": sum(str(row["ratio_status"]).startswith("ready") for row in selected),
                "data_nonzero_bins": len(nonzero),
                "data_cross_section_range_nb_per_GeV": value_range,
                "policy": "Final data, EMD map, and digitized Fig. 64 nominal theory reference are filled; ratios are digitized-reference diagnostics.",
            }
        )
    return output


def bin_label(row: dict[str, object]) -> str:
    topology = str(row["photon_direction_label"])
    pt = str(row["pt_range_GeV"]).replace(".0", "")
    y_range = str(row["y_range"]).replace(".0", "")
    return f"{topology}\npt {pt}\ny {y_range}"


def make_dashboard(rows: list[dict[str, object]], model_rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(13.6, 8.0), facecolor="white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 0.95], width_ratios=[1.35, 1.0], hspace=0.5, wspace=0.32)

    ax_data = fig.add_subplot(gs[0, 0])
    colors = {"Xn0n": "#4c78a8", "0nXn": "#c4774d"}
    offsets = {"Xn0n": -0.12, "0nXn": 0.12}
    base_positions: dict[tuple[str, str], int] = {}
    order = []
    for row in rows:
        key = (str(row["pt_range_GeV"]), str(row["y_range"]))
        if key not in base_positions:
            base_positions[key] = len(base_positions)
            order.append(key)
    for topology in ["Xn0n", "0nXn"]:
        selected = [row for row in rows if row["topology"] == topology]
        xs = np.asarray([base_positions[(str(row["pt_range_GeV"]), str(row["y_range"]))] + offsets[topology] for row in selected])
        ys = np.asarray([float(row["data_d2sigma_dpTdy_nb_per_GeV"]) for row in selected])
        yerr = np.asarray([float(row["data_total_unc_nb_per_GeV"]) for row in selected])
        ax_data.errorbar(
            xs,
            ys,
            yerr=yerr,
            fmt="o",
            capsize=3,
            color=colors[topology],
            ecolor=colors[topology],
            label=topology,
            markersize=4.8,
            linewidth=1.0,
        )
    tick_labels = [f"pt {pt}\ny {yr}" for pt, yr in order]
    ax_data.set_xticks(range(len(order)), tick_labels, rotation=45, ha="right", fontsize=8)
    ax_data.set_ylabel(r"data $d^2\sigma/(dp_T dy)$ [nb/GeV]")
    ax_data.set_title("Promoted final data rows ready for theory overlay")
    ax_data.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_data.set_axisbelow(True)
    ax_data.legend(frameon=False, fontsize=9)

    ax_models = fig.add_subplot(gs[0, 1])
    status_counts = Counter(row["current_status"] for row in model_rows)
    labels = ["model slots", "digitized models", "EMD no-breakup", "ratios"]
    digitized_model_slots = len(
        [
            row
            for row in model_rows
            if row["model_key"] in {"GgammaA_FONLL_EPPS21", "GgammaA_FONLL_CT18", "CGC_reference"}
            and str(row["current_status"]).startswith("ready_source_an_fig64")
        ]
    )
    counts = [
        len([row for row in model_rows if row["model_key"] not in {"EMD_no_breakup", "GgammaA_FONLL_NNPDF30"}]),
        digitized_model_slots,
        sum(
            1
            for row in rows
            if row["theory_emd_no_breakup_status"] == "ready_source_an_fig63_probability_map"
        ),
        sum(str(row["ratio_status"]).startswith("ready") for row in rows),
    ]
    colors_status = ["#d7b84d", "#4f8f6f", "#4f8f6f", "#4f8f6f"]
    ax_models.bar(np.arange(len(labels)), counts, color=colors_status)
    ax_models.set_xticks(np.arange(len(labels)), labels, rotation=25, ha="right")
    ax_models.set_ylabel("ready rows / slots")
    ax_models.set_title("Theory side readiness")
    ax_models.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_models.set_axisbelow(True)
    for index, count in enumerate(counts):
        ax_models.text(index, count + 0.06, str(count), ha="center", fontsize=10)
    ax_models.text(
        0.02,
        0.86,
        "Present inputs:\n"
        "- source AN Fig. 64 digitized theory\n"
        "- source AN Fig. 63 EMD map\n"
        "Remaining caveat:\n"
        "- not an independent FONLL/CGC rerun",
        transform=ax_models.transAxes,
        fontsize=9,
        va="top",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#d8dee6"),
    )
    _ = status_counts

    ax_matrix = fig.add_subplot(gs[1, 0])
    matrix = np.asarray(
        [
            [
                sum(row["topology"] == topology and row["data_status"] == "ready_promoted_final_cross_section" for row in rows),
                sum(row["topology"] == topology and str(row["theory_prediction_status"]).startswith("ready") for row in rows),
                sum(row["topology"] == topology and str(row["ratio_status"]).startswith("ready") for row in rows),
            ]
            for topology in ["Xn0n", "0nXn"]
        ],
        dtype=float,
    )
    im = ax_matrix.imshow(matrix, cmap="viridis", vmin=0.0, vmax=9.0, aspect="auto")
    ax_matrix.set_title("Final-bin comparison gate")
    ax_matrix.set_xticks([0, 1, 2], ["data", "theory", "ratio"])
    ax_matrix.set_yticks([0, 1], ["Xn0n", "0nXn"])
    for iy in range(matrix.shape[0]):
        for ix in range(matrix.shape[1]):
            ax_matrix.text(ix, iy, f"{int(matrix[iy, ix])}", ha="center", va="center", color="white", fontsize=13, fontweight="bold")
    fig.colorbar(im, ax=ax_matrix, fraction=0.046, pad=0.04, label="bins")

    ax_text = fig.add_subplot(gs[1, 1])
    ax_text.axis("off")
    ax_text.set_title("Package result", loc="left")
    text = (
        "Filled 18 final-bin ratio slots.\n"
        "Data fields are filled from final_cross_sections.csv.\n"
        "EMD no-breakup fields are filled from source AN Fig. 63.\n"
        "Nominal theory fields are filled from digitized source AN Fig. 64.\n\n"
        "Nominal source model:\n"
        f"  {NOMINAL_THEORY_MODEL}\n\n"
        f"Policy marker:\n{POLICY}"
    )
    ax_text.text(0.0, 0.95, text, va="top", fontsize=10, family="monospace")

    fig.suptitle("Final Theory-Comparison Digitized-Reference Package", fontsize=15, fontweight="bold")
    fig.savefig(DASHBOARD_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    Image.open(DASHBOARD_PNG).convert("RGB").save(DASHBOARD_PNG)


def make_ratio_slots_plot(rows: list[dict[str, object]]) -> None:
    labels = [bin_label(row) for row in rows]
    ratios = np.asarray([float(row["data_over_theory"]) if row["data_over_theory"] != "" else math.nan for row in rows])
    total_unc = np.asarray(
        [float(row["data_over_theory_total_unc"]) if row["data_over_theory_total_unc"] != "" else math.nan for row in rows]
    )
    stat_unc = np.asarray(
        [float(row["data_over_theory_stat_unc"]) if row["data_over_theory_stat_unc"] != "" else math.nan for row in rows]
    )

    fig, ax = plt.subplots(figsize=(13.6, 5.2), facecolor="white")
    x = np.arange(len(rows))
    finite = np.isfinite(ratios)
    ax.errorbar(
        x[finite],
        ratios[finite],
        yerr=total_unc[finite],
        fmt="o",
        capsize=3,
        color="#4f8f6f",
        ecolor="#4f8f6f",
        label="data/theory total unc.",
        markersize=4.8,
    )
    ax.errorbar(
        x[finite],
        ratios[finite],
        yerr=stat_unc[finite],
        fmt="none",
        capsize=2,
        ecolor="#1f2937",
        label="stat. unc.",
    )
    ax.axhline(1.0, color="#6b7280", linestyle=":", linewidth=1.0)
    ax.set_yscale("symlog", linthresh=0.03)
    ax.set_ylim(-0.02, max(3.0, float(np.nanmax(ratios + np.nan_to_num(total_unc, nan=0.0))) * 1.25))
    ax.set_xticks(x, labels, rotation=75, ha="right", fontsize=7)
    ax.set_ylabel("data / nominal digitized EPPS21 theory")
    ax.set_title("Data/theory ratios from source-AN Fig. 64 digitized nominal EPPS21 reference")
    ax.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(ncol=2, frameon=False, loc="upper right")
    ax.text(
        0.01,
        0.91,
        "Ratios use the digitized source-AN Fig. 64 nominal EPPS21 reference; this is not an independent FONLL rerun.",
        transform=ax.transAxes,
        fontsize=9,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#d8dee6"),
    )
    fig.tight_layout()
    fig.savefig(RATIO_SLOTS_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    Image.open(RATIO_SLOTS_PNG).convert("RGB").save(RATIO_SLOTS_PNG)


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    comparison_rows = build_comparison_rows()
    model_rows = build_model_requirements()
    note_rows = build_note_table(comparison_rows)

    write_csv(COMPARISON_CSV, COMPARISON_COLUMNS, comparison_rows)
    write_csv(MODEL_REQUIREMENTS_CSV, MODEL_COLUMNS, model_rows)
    write_csv(NOTE_TABLE_CSV, NOTE_TABLE_COLUMNS, note_rows)
    make_dashboard(comparison_rows, model_rows)
    make_ratio_slots_plot(comparison_rows)

    data_values = [float(row["data_d2sigma_dpTdy_nb_per_GeV"]) for row in comparison_rows]
    nonzero = [value for value in data_values if value > 0.0]
    hashes = {
        "final_cross_sections": sha256(FINAL_CROSS_SECTIONS),
        "final_cross_sections_summary": sha256(FINAL_CROSS_SECTION_SUMMARY),
        "analysis_contract": sha256(CONTRACT),
        "analysis_reproduction_workflow": sha256(WORKFLOW),
        "standalone_analysis_blueprint": sha256(BLUEPRINT),
    }
    if THEORY_COMPONENT_SCAFFOLD.exists():
        hashes["theory_component_scaffold"] = sha256(THEORY_COMPONENT_SCAFFOLD)
    if THEORY_BIN_SCAFFOLD.exists():
        hashes["theory_bin_scaffold"] = sha256(THEORY_BIN_SCAFFOLD)
    if EMD_PROMOTION_SUMMARY.exists():
        hashes["emd_pileup_input_promotion_summary"] = sha256(EMD_PROMOTION_SUMMARY)
    if THEORY_EMD_NO_BREAKUP_SUMMARY.exists():
        hashes["theory_emd_no_breakup_summary"] = sha256(THEORY_EMD_NO_BREAKUP_SUMMARY)
    if THEORY_EMD_NO_BREAKUP_FINAL_MAP.exists():
        hashes["theory_emd_no_breakup_final_map"] = sha256(THEORY_EMD_NO_BREAKUP_FINAL_MAP)
    if THEORY_DIGITIZED_FIG64_SUMMARY.exists():
        hashes["theory_digitized_fig64_summary"] = sha256(THEORY_DIGITIZED_FIG64_SUMMARY)
    if THEORY_DIGITIZED_FIG64_FINAL_MAP.exists():
        hashes["theory_digitized_fig64_final_map"] = sha256(THEORY_DIGITIZED_FIG64_FINAL_MAP)
    if SOURCE_TEXT.exists():
        hashes["source_an_text"] = sha256(SOURCE_TEXT)

    outputs = {
        "comparison_csv": rel(COMPARISON_CSV),
        "comparison_csv_sha256": sha256(COMPARISON_CSV),
        "model_requirements_csv": rel(MODEL_REQUIREMENTS_CSV),
        "model_requirements_csv_sha256": sha256(MODEL_REQUIREMENTS_CSV),
        "note_table_csv": rel(NOTE_TABLE_CSV),
        "note_table_csv_sha256": sha256(NOTE_TABLE_CSV),
        "dashboard_png": rel(DASHBOARD_PNG),
        "dashboard_png_sha256": sha256(DASHBOARD_PNG),
        "ratio_slots_png": rel(RATIO_SLOTS_PNG),
        "ratio_slots_png_sha256": sha256(RATIO_SLOTS_PNG),
        "summary_json": rel(SUMMARY_JSON),
    }
    summary = {
        "status": "final_theory_comparison_package_digitized_reference_ready",
        "promotion_status": "source_an_fig64_digitized_reference_ratio_slots_filled",
        "policy_marker": POLICY,
        "final_bins": len(comparison_rows),
        "data_ready_bins": sum(row["data_status"] == "ready_promoted_final_cross_section" for row in comparison_rows),
        "theory_ready_bins": sum(str(row["theory_prediction_status"]).startswith("ready") for row in comparison_rows),
        "ratio_ready_bins": sum(str(row["ratio_status"]).startswith("ready") for row in comparison_rows),
        "data_nonzero_bins": len(nonzero),
        "data_zero_central_bins": len(data_values) - len(nonzero),
        "expected_model_slots": len([row for row in model_rows if row["model_key"] in {"GgammaA_FONLL_EPPS21", "GgammaA_FONLL_CT18", "CGC_reference"}]),
        "machine_readable_theory_tables_found": 1 if THEORY_DIGITIZED_FIG64_FINAL_MAP.exists() else 0,
        "digitized_source_an_fig64_theory_tables_found": 1 if THEORY_DIGITIZED_FIG64_FINAL_MAP.exists() else 0,
        "digitized_source_an_fig64_final_bin_model_rows": (
            len(read_csv(THEORY_DIGITIZED_FIG64_FINAL_MAP)) if THEORY_DIGITIZED_FIG64_FINAL_MAP.exists() else 0
        ),
        "nominal_theory_model": NOMINAL_THEORY_MODEL,
        "theory_emd_no_breakup_tables_found": (
            1 if THEORY_EMD_NO_BREAKUP_SUMMARY.exists() and THEORY_EMD_NO_BREAKUP_FINAL_MAP.exists() else 0
        ),
        "theory_emd_no_breakup_ready_bins": sum(
            row["theory_emd_no_breakup_status"] == "ready_source_an_fig63_probability_map"
            for row in comparison_rows
        ),
        "min_nonzero_data_cross_section_nb_per_GeV": min(nonzero) if nonzero else None,
        "max_data_cross_section_nb_per_GeV": max(data_values) if data_values else None,
        "validation_scope": (
            "The package validates that every promoted final data bin has a theory-comparison slot and fills "
            "nominal data/theory ratios from the source-AN Fig. 64 digitized EPPS21 reference. The digitized "
            "reference is not an independent FONLL/CGC rerun."
        ),
        "required_next_inputs": [
            "Original non-digitized FONLL+EPPS21 central/lower/upper table if reviewers require non-digitized provenance",
            "Original non-digitized FONLL+CT18 table if reviewers require non-digitized provenance",
            "Original CGC table if reviewers require non-digitized CGC provenance or uncertainties",
            "NNPDF3.0 alternative table only if retained outside the source-AN Fig. 64 final comparison",
        ],
        "input_sha256": hashes,
        "outputs": outputs,
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
