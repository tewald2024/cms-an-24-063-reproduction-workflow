#!/usr/bin/env python3
"""Build a final-systematics scaffold for the analysis-note package.

This is not a systematic-uncertainty result. It records the contracted source taxonomy,
known scalar variation points, missing derivations, and the bin-level quadrature blocker.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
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
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_053_055"
FINAL_CORRECTION_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
FINAL_NORMALIZATION_AUDIT = NOTE_DIR / "final_normalization_audit.csv"
FINAL_TRIGGER_LUMI_FAMILY = NOTE_DIR / "final_trigger_lumi_family_audit.csv"
DERIVED_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15" / "derived_datasets"
EMD_PILEUP_READINESS_SUMMARY = DERIVED_DIR / "emd_pileup_correction_readiness_summary.json"
LOCAL_EFFICIENCY_SUMMARY = (
    DERIVED_DIR
    / "local_pthat0_event_efficiency_diagnostic_summary.json"
)
LOCAL_D0_RECO_SUMMARY = (
    DERIVED_DIR
    / "local_pthat0_d0_reco_efficiency_diagnostic_summary.json"
)
LOCAL_REWEIGHT_SUMMARY = (
    DERIVED_DIR
    / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.json"
)
LOCAL_TRACK_MULTIPLICITY_REWEIGHT_SUMMARY = (
    DERIVED_DIR
    / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.json"
)
LOCAL_PROMPT_SUMMARY = (
    DERIVED_DIR
    / "local_pthat0_prompt_fraction_diagnostic_summary.json"
)
RAW_YIELD_ALL_BIN_SUMMARY = (
    DERIVED_DIR
    / "d0_final_style_raw_yield_all_bins_diagnostic_summary.csv"
)

SOURCE_CSV = NOTE_DIR / "final_systematic_source_scaffold.csv"
BIN_CSV = NOTE_DIR / "final_systematic_bin_scaffold.csv"
SUMMARY_JSON = NOTE_DIR / "final_systematic_uncertainty_scaffold_summary.json"
PLOT_PNG = PLOT_DIR / "final_systematic_uncertainty_scaffold_dashboard.png"

SOURCE_COLUMNS = [
    "systematic_group",
    "source_name",
    "contract_variation",
    "contract_relative_uncertainty",
    "unit",
    "current_evidence",
    "promotion_status",
    "applies_to",
    "blocking_gap",
    "next_action",
]

BIN_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "systematic_source_rows",
    "contract_value_rows",
    "promoted_source_rows",
    "blocked_source_rows",
    "quadrature_status",
    "next_action",
]

PROMOTED_STATUS = "not_promoted_final_quadrature_missing"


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


def number_text(value: float | None) -> str:
    if value is None or math.isnan(value):
        return ""
    return f"{value:.8g}"


def is_contract_or_default_status(status: object) -> bool:
    text = str(status)
    return (
        "contract_value_available" in text
        or "calculator_default" in text
        or "contract_variation_available" in text
    )


def source_rows() -> list[dict[str, object]]:
    contract_rel_emd = abs(0.96 - 0.92) / 0.96
    rows: list[dict[str, object]] = [
        {
            "systematic_group": "normalization",
            "source_name": "luminosity",
            "contract_variation": "contract target luminosity uncertainty",
            "contract_relative_uncertainty": "0.064",
            "unit": "fraction",
            "current_evidence": rel(FINAL_NORMALIZATION_AUDIT),
            "promotion_status": "contract_value_available_not_final",
            "applies_to": "all final cross-section rows",
            "blocking_gap": "independent luminosity and prescale audit missing",
            "next_action": "complete run/lumi/prescale audit and propagate to final rows",
        },
        {
            "systematic_group": "normalization",
            "source_name": "branching_fraction_D0_to_Kpi",
            "contract_variation": "PDG branching-fraction uncertainty",
            "contract_relative_uncertainty": "0.0076",
            "unit": "fraction",
            "current_evidence": rel(FINAL_NORMALIZATION_AUDIT),
            "promotion_status": "calculator_default_verified_but_not_quadrature_input",
            "applies_to": "all final cross-section rows",
            "blocking_gap": "final row-level correction stack is not ready",
            "next_action": "include in quadrature only after final cross-section rows pass preflight",
        },
        {
            "systematic_group": "normalization",
            "source_name": "track_reconstruction",
            "contract_variation": "flat tracking uncertainty",
            "contract_relative_uncertainty": "0.046",
            "unit": "fraction",
            "current_evidence": rel(CONTRACT),
            "promotion_status": "contract_value_available_not_final",
            "applies_to": "D0 daughter-track reconstruction",
            "blocking_gap": "tracking uncertainty not propagated to final D0 efficiency rows",
            "next_action": "attach accepted tracking systematic to final D0-efficiency table",
        },
        {
            "systematic_group": "trigger",
            "source_name": "mixed_leading_jet_no_purity_else_track",
            "contract_variation": "alternate high-pT trigger correction",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(FINAL_TRIGGER_LUMI_FAMILY),
            "promotion_status": "blocked_missing_trigger_derivation",
            "applies_to": "high-pT trigger family",
            "blocking_gap": "leading-track/jet efficiency maps and D0-binned trigger weights missing",
            "next_action": "derive nominal and alternate trigger maps, then compute bin-level shifts",
        },
        {
            "systematic_group": "trigger",
            "source_name": "high_purity_jet",
            "contract_variation": "alternate high-pT trigger correction",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(FINAL_TRIGGER_LUMI_FAMILY),
            "promotion_status": "blocked_missing_trigger_derivation",
            "applies_to": "high-pT trigger family",
            "blocking_gap": "high-purity jet correction and closure products missing",
            "next_action": "derive alternate trigger correction and compare to nominal",
        },
        {
            "systematic_group": "trigger",
            "source_name": "high_purity_mixed_else_track",
            "contract_variation": "alternate high-pT trigger correction",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(FINAL_TRIGGER_LUMI_FAMILY),
            "promotion_status": "blocked_missing_trigger_derivation",
            "applies_to": "high-pT trigger family",
            "blocking_gap": "mixed object trigger-correction closure missing",
            "next_action": "derive alternate trigger correction and compare to nominal",
        },
        {
            "systematic_group": "event_and_efficiency",
            "source_name": "binomial_mc_event_selection",
            "contract_variation": "MC statistical propagation",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(LOCAL_EFFICIENCY_SUMMARY),
            "promotion_status": "partial_local_diagnostic_not_final",
            "applies_to": "event-efficiency maps",
            "blocking_gap": "accepted full MC denominators and pThat stitching missing",
            "next_action": "derive final generated denominators and selected numerators with MC uncertainties",
        },
        {
            "systematic_group": "event_and_efficiency",
            "source_name": "emd_pileup",
            "contract_variation": "f_EMDPU 0.96 vs 0.92",
            "contract_relative_uncertainty": number_text(contract_rel_emd),
            "unit": "fraction",
            "current_evidence": rel(EMD_PILEUP_READINESS_SUMMARY),
            "promotion_status": "contract_variation_available_not_final",
            "applies_to": "all final cross-section rows",
            "blocking_gap": "local EMD pileup derivation, no-breakup theory table, and final propagation missing",
            "next_action": "derive local EMD pileup correction, no-breakup table, and propagate nominal/variation to rows",
        },
        {
            "systematic_group": "event_and_efficiency",
            "source_name": "direct_resolved_fraction",
            "contract_variation": "direct/resolved composition stress test",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(CONTRACT),
            "promotion_status": "blocked_missing_final_mc_composition",
            "applies_to": "signal-MC efficiencies",
            "blocking_gap": "accepted direct/resolved split and pThat-stitched MC weights missing",
            "next_action": "separate direct/resolved components in accepted MC and recompute efficiencies",
        },
        {
            "systematic_group": "event_and_efficiency",
            "source_name": "d0_topological_selection_variations",
            "contract_variation": "D0 topology selection alternatives",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(LOCAL_D0_RECO_SUMMARY),
            "promotion_status": "partial_local_diagnostic_not_final",
            "applies_to": "D0 reconstruction/selection efficiency and raw-yield fits",
            "blocking_gap": "final fit/systematic refit suite and final efficiency propagation missing",
            "next_action": "rerun final raw-yield and efficiency chain for topology variations",
        },
        {
            "systematic_group": "reweighting",
            "source_name": "no_FONLL_reweighting_use_UPC_PYTHIA_shape",
            "contract_variation": "disable FONLL reweighting",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(LOCAL_REWEIGHT_SUMMARY),
            "promotion_status": "partial_local_diagnostic_not_final",
            "applies_to": "D0 pT/y reweighting",
            "blocking_gap": "final pThat-stitched and background-subtracted reweighting closure missing",
            "next_action": "derive final nominal and no-FONLL weights from accepted MC/theory chain",
        },
        {
            "systematic_group": "reweighting",
            "source_name": "additional_track_multiplicity_reweighting",
            "contract_variation": "track-multiplicity reweighting",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(LOCAL_TRACK_MULTIPLICITY_REWEIGHT_SUMMARY),
            "promotion_status": "partial_local_diagnostic_not_final_track_multiplicity",
            "applies_to": "D0 efficiency/reweighting closure",
            "blocking_gap": "final background-subtracted data shape, pThat stitching, alternate weights, and propagation missing",
            "next_action": "promote accepted track-multiplicity weights and propagate through final efficiency/cross-section rows",
        },
        {
            "systematic_group": "reweighting",
            "source_name": "reweight_to_final_data_with_EMD_correction",
            "contract_variation": "final data-shape with EMD correction",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(LOCAL_REWEIGHT_SUMMARY),
            "promotion_status": "partial_local_diagnostic_not_final",
            "applies_to": "D0 pT/y reweighting",
            "blocking_gap": "background-subtracted final data shape and EMD-corrected closure missing",
            "next_action": "derive final data-driven weights after raw yields and EMD correction exist",
        },
        {
            "systematic_group": "signal_extraction",
            "source_name": "fix_signal_mean_to_MC",
            "contract_variation": "fit model variation",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(RAW_YIELD_ALL_BIN_SUMMARY),
            "promotion_status": "partial_diagnostic_not_final_workspace",
            "applies_to": "raw-yield extraction",
            "blocking_gap": "final RooFit-compatible workspaces and systematic refits missing",
            "next_action": "rerun final fit suite with MC-fixed signal mean",
        },
        {
            "systematic_group": "signal_extraction",
            "source_name": "fix_signal_width_and_swap_to_MC",
            "contract_variation": "fit model variation",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(RAW_YIELD_ALL_BIN_SUMMARY),
            "promotion_status": "partial_diagnostic_not_final_workspace",
            "applies_to": "raw-yield extraction",
            "blocking_gap": "final MC templates and systematic refits missing",
            "next_action": "rerun final fit suite with MC width/swap constraints",
        },
        {
            "systematic_group": "signal_extraction",
            "source_name": "Chebyshev2_background_instead_of_exponential",
            "contract_variation": "fit model variation",
            "contract_relative_uncertainty": "",
            "unit": "",
            "current_evidence": rel(RAW_YIELD_ALL_BIN_SUMMARY),
            "promotion_status": "partial_diagnostic_not_final_workspace",
            "applies_to": "raw-yield extraction",
            "blocking_gap": "final alternate-background refits missing",
            "next_action": "rerun final fit suite with Chebyshev background and compare yields",
        },
        {
            "systematic_group": "signal_extraction",
            "source_name": "KK_pipi_reflection",
            "contract_variation": "flat reflection uncertainty",
            "contract_relative_uncertainty": "0.13",
            "unit": "fraction",
            "current_evidence": rel(CONTRACT),
            "promotion_status": "contract_value_available_not_final",
            "applies_to": "raw-yield extraction",
            "blocking_gap": "reflection uncertainty not attached to final yields",
            "next_action": "propagate reflection uncertainty after final signal-yield table exists",
        },
        {
            "systematic_group": "prompt_fraction",
            "source_name": "DCA_template_fit_with_sideband_subtraction",
            "contract_variation": "flat assignment if stable",
            "contract_relative_uncertainty": "0.05",
            "unit": "fraction",
            "current_evidence": rel(LOCAL_PROMPT_SUMMARY),
            "promotion_status": "partial_local_diagnostic_not_final_dca",
            "applies_to": "prompt-fraction correction",
            "blocking_gap": "accepted DCA templates and sideband-subtracted prompt-fraction fits missing",
            "next_action": "derive DCA prompt/nonprompt templates and assign stability systematic",
        },
    ]
    return rows


def bin_rows(sources: list[dict[str, object]]) -> list[dict[str, object]]:
    stack = read_csv(FINAL_CORRECTION_STACK)
    contract_value_rows = sum(is_contract_or_default_status(row["promotion_status"]) for row in sources)
    promoted_rows = sum(row["promotion_status"] == "promoted_final_systematic" for row in sources)
    blocked_rows = len(sources) - promoted_rows
    rows: list[dict[str, object]] = []
    for row in stack:
        rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": f"{row['pt_min_GeV']}-{row['pt_max_GeV']}",
                "y_range": f"[{row['y_min']},{row['y_max']}]",
                "systematic_source_rows": len(sources),
                "contract_value_rows": contract_value_rows,
                "promoted_source_rows": promoted_rows,
                "blocked_source_rows": blocked_rows,
                "quadrature_status": PROMOTED_STATUS,
                "next_action": "complete final correction stack and source variations, then compute bin-level quadrature",
            }
        )
    return rows


def make_plot(sources: list[dict[str, object]], bins: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    groups = [
        "normalization",
        "trigger",
        "event_and_efficiency",
        "reweighting",
        "signal_extraction",
        "prompt_fraction",
    ]
    group_labels = ["norm.", "trigger", "event/eff.", "reweight", "signal fit", "prompt"]
    known = []
    partial = []
    missing = []
    for group in groups:
        group_rows = [row for row in sources if row["systematic_group"] == group]
        known.append(
            sum(
                is_contract_or_default_status(row["promotion_status"])
                for row in group_rows
            )
        )
        partial.append(sum("partial" in str(row["promotion_status"]) for row in group_rows))
        missing.append(len(group_rows) - known[-1] - partial[-1])

    value_rows = [
        row
        for row in sources
        if str(row["contract_relative_uncertainty"]).strip()
    ]
    value_label_map = {
        "branching_fraction_D0_to_Kpi": "branching frac.",
        "track_reconstruction": "track reco.",
        "KK_pipi_reflection": "KK/pipi refl.",
        "DCA_template_fit_with_sideband_subtraction": "DCA prompt",
    }
    value_labels = [value_label_map.get(str(row["source_name"]), str(row["source_name"]).replace("_", " ")) for row in value_rows]
    value_numbers = [100.0 * float(row["contract_relative_uncertainty"]) for row in value_rows]

    bin_status = np.asarray(
        [
            [sum(row["topology"] == "Xn0n" for row in bins), 0],
            [sum(row["topology"] == "0nXn" for row in bins), 0],
        ],
        dtype=float,
    )

    fig = plt.figure(figsize=(13.2, 5.25), facecolor="white")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.12, 1.12, 1.0], wspace=0.56)

    ax_group = fig.add_subplot(gs[0, 0])
    x = np.arange(len(groups))
    ax_group.bar(x, known, color="#4f8f6f", label="contract value")
    ax_group.bar(x, partial, bottom=known, color="#d7b84d", label="local diagnostic")
    ax_group.bar(x, missing, bottom=np.asarray(known) + np.asarray(partial), color="#c65b55", label="missing")
    ax_group.set_title("Systematic source readiness", fontsize=12)
    ax_group.set_ylabel("source rows")
    ax_group.set_xticks(x)
    ax_group.set_xticklabels(group_labels, rotation=30, ha="right", fontsize=8)
    ax_group.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_group.set_axisbelow(True)
    ax_group.legend(frameon=False, fontsize=8, loc="upper left")

    ax_values = fig.add_subplot(gs[0, 1])
    y = np.arange(len(value_rows))
    ax_values.barh(y, value_numbers, color="#5176a3")
    ax_values.set_yticks(y)
    ax_values.set_yticklabels(value_labels, fontsize=8)
    ax_values.invert_yaxis()
    ax_values.set_xlabel("contract relative uncertainty [%]")
    ax_values.set_title("Known scalar variation points", fontsize=12)
    ax_values.grid(axis="x", color="#d8dee6", linewidth=0.6)
    ax_values.set_axisbelow(True)
    for yi, value in enumerate(value_numbers):
        ax_values.text(value + 0.25, yi, f"{value:.2g}%", va="center", fontsize=8)

    ax_bins = fig.add_subplot(gs[0, 2])
    im = ax_bins.imshow(bin_status, cmap="magma", vmin=0.0, vmax=max(9.0, float(np.max(bin_status))), aspect="auto")
    ax_bins.set_title("Bin-level quadrature status", fontsize=12)
    ax_bins.set_xticks([0, 1], ["blocked", "promoted"])
    ax_bins.set_yticks([0, 1], ["Xn0n", "0nXn"])
    for iy in range(2):
        for ix in range(2):
            ax_bins.text(ix, iy, f"{int(bin_status[iy, ix])}", ha="center", va="center", color="white", fontsize=13, fontweight="bold")
    fig.colorbar(im, ax=ax_bins, fraction=0.046, pad=0.05, shrink=0.82, label="bins")

    fig.suptitle("Final Systematic-Uncertainty Scaffold", fontsize=15, fontweight="bold")
    fig.subplots_adjust(bottom=0.19, top=0.82)
    fig.text(
        0.5,
        0.045,
        "No systematic source is promoted to final quadrature; this dashboard tracks contracted sources and missing derivations.",
        ha="center",
        fontsize=9,
        color="#4b5563",
    )
    fig.savefig(PLOT_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    image = Image.open(PLOT_PNG).convert("RGB")
    image.save(PLOT_PNG)


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    sources = source_rows()
    bins = bin_rows(sources)
    write_csv(SOURCE_CSV, SOURCE_COLUMNS, sources)
    write_csv(BIN_CSV, BIN_COLUMNS, bins)
    make_plot(sources, bins)

    contract_value_rows = sum(is_contract_or_default_status(row["promotion_status"]) for row in sources)
    partial_diagnostic_rows = sum("partial" in str(row["promotion_status"]) for row in sources)
    promoted_source_rows = sum(row["promotion_status"] == "promoted_final_systematic" for row in sources)
    summary = {
        "accepted_scope_requested": "Final systematic-uncertainty source and bin scaffold; not final systematic quadrature.",
        "source_csv": rel(SOURCE_CSV),
        "bin_csv": rel(BIN_CSV),
        "plot_png": rel(PLOT_PNG),
        "source_rows": len(sources),
        "bin_rows": len(bins),
        "contract_value_rows": contract_value_rows,
        "partial_diagnostic_source_rows": partial_diagnostic_rows,
        "promoted_source_rows": promoted_source_rows,
        "blocked_source_rows": len(sources) - promoted_source_rows,
        "blocked_bin_rows": sum(row["quadrature_status"] == PROMOTED_STATUS for row in bins),
        "promotion_status": PROMOTED_STATUS,
        "input_sha256": {
            "analysis_contract": sha256(CONTRACT),
            "final_correction_stack_scaffold": sha256(FINAL_CORRECTION_STACK),
            "final_normalization_audit": sha256(FINAL_NORMALIZATION_AUDIT),
            "final_trigger_lumi_family_audit": sha256(FINAL_TRIGGER_LUMI_FAMILY),
            "local_track_multiplicity_reweighting": sha256(LOCAL_TRACK_MULTIPLICITY_REWEIGHT_SUMMARY),
        },
        "remaining_blockers": [
            "final raw-yield workspaces and systematic refits",
            "final-source signal-MC efficiency and reweighting products",
            "trigger/luminosity/prescale closure",
            "prompt-fraction DCA template fits",
            "EMD pileup derivation",
            "bin-by-bin quadrature and correlation model",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
