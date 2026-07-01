#!/usr/bin/env python3
"""Build a final-theory prediction scaffold for the analysis-note package.

This is not a FONLL/theory result. It records the contracted theory setup, validation
requirements, missing prediction products, and bin-level comparison blockers.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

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
from PIL import Image


CONTRACT = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"
WORKFLOW = WORKDIR / "master_agent" / "ANALYSIS_REPRODUCTION_WORKFLOW.md"
BLUEPRINT = WORKDIR / "master_agent" / "STANDALONE_ANALYSIS_BLUEPRINT.md"
GATE_CHECKLIST = WORKDIR / "master_agent" / "dataset_acquisition_run" / "checklists" / "gate_checklist.md"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_058_064"
FINAL_CORRECTION_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
FINAL_CROSS_SECTIONS = NOTE_DIR / "final_cross_sections.csv"
THEORY_EMD_NO_BREAKUP_MAP = NOTE_DIR / "theory_emd_no_breakup_probability_final_bin_map.csv"
THEORY_EMD_NO_BREAKUP_SUMMARY = NOTE_DIR / "theory_emd_no_breakup_probability_summary.json"
COMPONENT_CSV = NOTE_DIR / "final_theory_component_scaffold.csv"
BIN_CSV = NOTE_DIR / "final_theory_bin_scaffold.csv"
SUMMARY_JSON = NOTE_DIR / "final_theory_prediction_scaffold_summary.json"
PLOT_PNG = PLOT_DIR / "final_theory_prediction_scaffold_dashboard.png"

PROMOTION_STATUS = "not_promoted_theory_predictions_missing"

COMPONENT_COLUMNS = [
    "theory_component",
    "requirement",
    "contract_value",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

BIN_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "theory_prediction_status",
    "data_cross_section_status",
    "emd_correction_status",
    "comparison_status",
    "blocking_gap",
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


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def csv_bin_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {row["bin_id"] for row in read_csv(path) if row.get("bin_id")}


def read_theory_contract() -> dict[str, str]:
    """Return the simple key/value theory block from the contract."""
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


def component_rows() -> list[dict[str, object]]:
    theory = read_theory_contract()
    evidence = "; ".join([rel(CONTRACT), rel(WORKFLOW), rel(BLUEPRINT), rel(GATE_CHECKLIST)])
    emd_map_available = THEORY_EMD_NO_BREAKUP_MAP.exists() and THEORY_EMD_NO_BREAKUP_SUMMARY.exists()
    emd_evidence = rel(CONTRACT)
    if emd_map_available:
        emd_evidence = "; ".join([rel(CONTRACT), rel(THEORY_EMD_NO_BREAKUP_MAP), rel(THEORY_EMD_NO_BREAKUP_SUMMARY)])
    rows: list[dict[str, object]] = [
        {
            "theory_component": "FONLL framework",
            "requirement": "Run FONLL or load frozen UPC D0 prediction tables",
            "contract_value": theory.get("framework", ""),
            "current_evidence": evidence,
            "promotion_status": "contract_value_available_runtime_missing",
            "blocking_gap": "No local FONLL code, settings manifest, or prediction output is promoted",
            "next_action": "Install or retrieve frozen FONLL framework and record an executable settings manifest",
        },
        {
            "theory_component": "photon PDF",
            "requirement": "Use specified photon PDF in the FONLL setup",
            "contract_value": theory.get("photon_pdf", ""),
            "current_evidence": rel(CONTRACT),
            "promotion_status": "contract_value_available_pdf_setup_missing",
            "blocking_gap": "No PDF-set installation or FONLL input card is recorded",
            "next_action": "Pin the photon PDF input and include it in the FONLL settings manifest",
        },
        {
            "theory_component": "proton PDF",
            "requirement": "Use specified proton PDF in the FONLL setup",
            "contract_value": theory.get("proton_pdf", ""),
            "current_evidence": rel(CONTRACT),
            "promotion_status": "contract_value_available_pdf_setup_missing",
            "blocking_gap": "No PDF-set installation or FONLL input card is recorded",
            "next_action": "Pin the proton PDF input and include it in the FONLL settings manifest",
        },
        {
            "theory_component": "nominal nuclear PDF",
            "requirement": "Use nominal nuclear PDF for the central UPC prediction",
            "contract_value": theory.get("nuclear_pdf_nominal", ""),
            "current_evidence": rel(CONTRACT),
            "promotion_status": "contract_value_available_pdf_setup_missing",
            "blocking_gap": "No nuclear-PDF input card or prediction table is recorded",
            "next_action": "Generate the nominal nuclear-PDF prediction and store the bin-integrated table",
        },
        {
            "theory_component": "alternative nuclear PDF",
            "requirement": "Use alternate PDF for uncertainty/comparison envelope",
            "contract_value": theory.get("alternative_pdf", ""),
            "current_evidence": rel(CONTRACT),
            "promotion_status": "contract_value_available_pdf_setup_missing",
            "blocking_gap": "No alternative-PDF prediction table is recorded",
            "next_action": "Generate the alternate prediction and store central/variation tables",
        },
        {
            "theory_component": "fragmentation fraction",
            "requirement": "Apply the D0 fragmentation fraction used for CMS comparison",
            "contract_value": theory.get("fragmentation_fraction_for_CMS_D0_comparison", ""),
            "current_evidence": rel(CONTRACT),
            "promotion_status": "contract_value_available_not_applied",
            "blocking_gap": "No final theory table applies this factor",
            "next_action": "Propagate the fragmentation factor into the frozen prediction table",
        },
        {
            "theory_component": "EMD no-breakup probability",
            "requirement": "Apply bin-by-bin EMD/no-breakup probability to theory",
            "contract_value": theory.get("apply_emd_no_breakup_probability", ""),
            "current_evidence": emd_evidence,
            "promotion_status": (
                "source_an_fig63_probability_map_available_not_applied_to_theory_prediction"
                if emd_map_available
                else "contract_value_available_bin_correction_missing"
            ),
            "blocking_gap": (
                "Source-AN Fig. 63 EMD map exists; no FONLL/CGC prediction table exists to apply it to"
                if emd_map_available
                else "No EMD no-breakup probability table exists for the analysis bins"
            ),
            "next_action": (
                "Apply the source-AN Fig. 63 map when frozen FONLL/CGC tables are attached"
                if emd_map_available
                else "Produce no-breakup probabilities and apply them to the bin-integrated theory"
            ),
        },
        {
            "theory_component": "HERA validation",
            "requirement": "Validate the FONLL setup against HERA references",
            "contract_value": "",
            "current_evidence": rel(WORKFLOW),
            "promotion_status": "blocked_missing_validation",
            "blocking_gap": "No reproduced HERA validation plots or tables are present",
            "next_action": "Run HERA validation and save plots, numerical tables, and settings hashes",
        },
        {
            "theory_component": "pp validation",
            "requirement": "Validate the FONLL setup against pp references",
            "contract_value": "",
            "current_evidence": rel(WORKFLOW),
            "promotion_status": "blocked_missing_validation",
            "blocking_gap": "No reproduced pp validation plots or tables are present",
            "next_action": "Run pp validation and save plots, numerical tables, and settings hashes",
        },
        {
            "theory_component": "UPC bin-integrated predictions",
            "requirement": "Integrate FONLL UPC predictions over the final pT/y bins",
            "contract_value": "",
            "current_evidence": rel(BLUEPRINT),
            "promotion_status": "blocked_missing_prediction_tables",
            "blocking_gap": "No bin-integrated central or variation prediction table exists",
            "next_action": "Generate central and variation predictions for every final analysis bin",
        },
        {
            "theory_component": "data/theory ratios",
            "requirement": "Compare theory to symmetrized final cross sections",
            "contract_value": "",
            "current_evidence": "; ".join([rel(WORKFLOW), rel(FINAL_CROSS_SECTIONS)]) if FINAL_CROSS_SECTIONS.exists() else rel(WORKFLOW),
            "promotion_status": "blocked_missing_prediction_tables",
            "blocking_gap": "Final data rows are present but frozen FONLL/CGC prediction tables are missing",
            "next_action": "Form ratios after frozen theory tables are accepted",
        },
    ]
    return rows


def bin_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    final_data_bins = csv_bin_ids(FINAL_CROSS_SECTIONS)
    emd_bins = csv_bin_ids(THEORY_EMD_NO_BREAKUP_MAP)
    for row in read_csv(FINAL_CORRECTION_STACK):
        bin_id = row["bin_id"]
        data_ready = bin_id in final_data_bins
        emd_ready = bin_id in emd_bins
        missing = []
        if not data_ready:
            missing.append("final corrected data row")
        missing.append("bin-integrated FONLL/CGC prediction")
        if not emd_ready:
            missing.append("EMD no-breakup probability")
        rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": f"{row['pt_min_GeV']}-{row['pt_max_GeV']}",
                "y_range": f"[{row['y_min']},{row['y_max']}]",
                "theory_prediction_status": "blocked_no_fonll_prediction",
                "data_cross_section_status": "ready_final_cross_section" if data_ready else "blocked_no_final_cross_section",
                "emd_correction_status": "ready_source_an_fig63_probability_map" if emd_ready else "blocked_no_bin_no_breakup_probability",
                "comparison_status": "not_ready",
                "blocking_gap": "; ".join(missing) + " missing",
                "next_action": "Attach frozen FONLL/CGC prediction for this bin and compute data/theory ratio with the promoted EMD map",
            }
        )
    return rows


def make_plot(components: list[dict[str, object]], bins: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    readiness_labels = [
        "contract specified",
        "validation missing",
        "prediction missing",
        "EMD map present",
        "ratio blocked",
    ]
    readiness_counts = [
        sum("contract_value_available" in str(row["promotion_status"]) for row in components),
        sum("validation" in str(row["promotion_status"]) for row in components),
        sum("prediction" in str(row["promotion_status"]) for row in components),
        sum("source_an_fig63_probability_map_available" in str(row["promotion_status"]) for row in components),
        sum(row["theory_component"] == "data/theory ratios" and "blocked" in str(row["promotion_status"]) for row in components),
    ]

    workflow = [
        ("FONLL setup", "specified"),
        ("HERA validation", "blocked"),
        ("pp validation", "blocked"),
        ("UPC prediction", "blocked"),
        ("EMD map", "present"),
        ("bin integration", "blocked"),
        ("data/theory ratio", "blocked"),
    ]

    bin_status = np.asarray(
        [
            [
                sum(row["topology"] == "Xn0n" and row["data_cross_section_status"].startswith("ready") and row["emd_correction_status"].startswith("ready") for row in bins),
                sum(row["topology"] == "Xn0n" and row["comparison_status"] == "ready" for row in bins),
            ],
            [
                sum(row["topology"] == "0nXn" and row["data_cross_section_status"].startswith("ready") and row["emd_correction_status"].startswith("ready") for row in bins),
                sum(row["topology"] == "0nXn" and row["comparison_status"] == "ready" for row in bins),
            ],
        ],
        dtype=float,
    )

    fig = plt.figure(figsize=(13.4, 5.15), facecolor="white")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.15, 1.0], wspace=0.48)

    ax_components = fig.add_subplot(gs[0, 0])
    colors = ["#4f8f6f", "#d7b84d", "#c65b55", "#6aaed6", "#8c5f9f"]
    comp_y = np.arange(len(readiness_labels))
    ax_components.barh(comp_y, readiness_counts, color=colors)
    ax_components.set_title("Theory component readiness", fontsize=12)
    ax_components.set_xlabel("component rows")
    ax_components.set_yticks(comp_y, readiness_labels, fontsize=8)
    ax_components.invert_yaxis()
    ax_components.grid(axis="x", color="#d8dee6", linewidth=0.6)
    ax_components.set_axisbelow(True)
    for index, count in enumerate(readiness_counts):
        ax_components.text(count + 0.12, index, str(count), va="center", fontsize=9)

    ax_flow = fig.add_subplot(gs[0, 1])
    flow_y = np.arange(len(workflow))
    flow_colors = [
        "#d7b84d" if status == "specified" else "#4f8f6f" if status == "present" else "#c65b55"
        for _, status in workflow
    ]
    ax_flow.barh(flow_y, np.ones(len(workflow)), color=flow_colors)
    ax_flow.set_title("Required theory workflow", fontsize=12)
    ax_flow.set_yticks(flow_y, [label for label, _ in workflow], fontsize=8)
    ax_flow.invert_yaxis()
    ax_flow.set_xlim(0.0, 1.0)
    ax_flow.set_xticks([])
    for iy, (_, status) in enumerate(workflow):
        ax_flow.text(
            0.5,
            iy,
            status,
            ha="center",
            va="center",
            color="white",
            fontsize=8,
            fontweight="bold",
        )
    for spine in ax_flow.spines.values():
        spine.set_visible(False)

    ax_bins = fig.add_subplot(gs[0, 2])
    im = ax_bins.imshow(bin_status, cmap="magma", vmin=0.0, vmax=9.0, aspect="auto")
    ax_bins.set_title("Bin-level theory-comparison inputs", fontsize=12)
    ax_bins.set_xticks([0, 1], ["data+EMD", "ratio"])
    ax_bins.set_yticks([0, 1], ["Xn0n", "0nXn"])
    for iy in range(2):
        for ix in range(2):
            ax_bins.text(
                ix,
                iy,
                f"{int(bin_status[iy, ix])}",
                ha="center",
                va="center",
                color="white",
                fontsize=13,
                fontweight="bold",
            )
    fig.colorbar(im, ax=ax_bins, fraction=0.046, pad=0.05, shrink=0.82, label="bins")

    fig.suptitle("Final Theory-Comparison Scaffold", fontsize=15, fontweight="bold")
    fig.subplots_adjust(bottom=0.2, top=0.82)
    fig.text(
        0.5,
        0.045,
        "No FONLL/CGC prediction is promoted; final data rows and the source AN Fig. 63 EMD map are present, while ratios await numeric theory tables.",
        ha="center",
        fontsize=9,
        color="#4b5563",
    )
    fig.savefig(PLOT_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    Image.open(PLOT_PNG).convert("RGB").save(PLOT_PNG)


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    components = component_rows()
    bins = bin_rows()
    write_csv(COMPONENT_CSV, COMPONENT_COLUMNS, components)
    write_csv(BIN_CSV, BIN_COLUMNS, bins)
    make_plot(components, bins)

    contract_value_rows = sum(str(row["contract_value"]).strip() != "" for row in components)
    source_ready_component_rows = sum(
        "source_an_fig63_probability_map_available" in str(row["promotion_status"]) for row in components
    )
    ready_bins = sum(row["comparison_status"] == "ready" for row in bins)
    data_ready_bins = sum(str(row["data_cross_section_status"]).startswith("ready") for row in bins)
    emd_ready_bins = sum(str(row["emd_correction_status"]).startswith("ready") for row in bins)
    input_sha256 = {
        "analysis_contract": sha256(CONTRACT),
        "analysis_reproduction_workflow": sha256(WORKFLOW),
        "standalone_analysis_blueprint": sha256(BLUEPRINT),
        "gate_checklist": sha256(GATE_CHECKLIST),
        "final_correction_stack_scaffold": sha256(FINAL_CORRECTION_STACK),
    }
    if FINAL_CROSS_SECTIONS.exists():
        input_sha256["final_cross_sections"] = sha256(FINAL_CROSS_SECTIONS)
    if THEORY_EMD_NO_BREAKUP_MAP.exists():
        input_sha256["theory_emd_no_breakup_final_map"] = sha256(THEORY_EMD_NO_BREAKUP_MAP)
    if THEORY_EMD_NO_BREAKUP_SUMMARY.exists():
        input_sha256["theory_emd_no_breakup_summary"] = sha256(THEORY_EMD_NO_BREAKUP_SUMMARY)
    summary = {
        "accepted_scope_requested": "Final theory-comparison component and bin scaffold; not final FONLL/CGC predictions.",
        "component_csv": rel(COMPONENT_CSV),
        "bin_csv": rel(BIN_CSV),
        "plot_png": rel(PLOT_PNG),
        "component_rows": len(components),
        "bin_rows": len(bins),
        "contract_value_rows": contract_value_rows,
        "source_ready_component_rows": source_ready_component_rows,
        "promoted_component_rows": 0,
        "blocked_component_rows": len(components) - source_ready_component_rows,
        "data_ready_bin_rows": data_ready_bins,
        "emd_ready_bin_rows": emd_ready_bins,
        "comparison_ready_bin_rows": ready_bins,
        "comparison_blocked_bin_rows": len(bins) - ready_bins,
        "promotion_status": PROMOTION_STATUS,
        "input_sha256": input_sha256,
        "remaining_blockers": [
            "FONLL executable or frozen prediction tables",
            "PDF and scale settings manifest",
            "HERA and pp validation products",
            "UPC D0 bin-integrated prediction tables",
            "application of the source-AN Fig. 63 EMD map to frozen theory tables",
            "data/theory ratios and uncertainty envelope",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
