#!/usr/bin/env python3
"""Build a final correction-stack readiness audit and dashboard.

This script makes the final cross-section blockers readable. It combines the existing
correction-stack scaffold with the strict final-cross-section preflight report, then
records which correction ingredients are still missing or only diagnostic/contract-level
for each final analysis bin. It must not be used as a final cross-section table.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from collections import Counter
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


NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
FIGURE005_DENOMINATOR_SOURCE_SUMMARY = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_probe" / "denominator_source_summary.json"
)
FIGURE005_DENOMINATOR_EVENT_SUMMARY = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_event_probe" / "event_readout_summary.json"
)
FIGURE005_SEED_LEADING_TRACK_SUMMARY = (
    DERIVED_DIR / "figure005_seed_leading_track_diagnostic_summary.json"
)
FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY = (
    NOTE_DIR / "figure005_trigger_lumi_promotion_gate_summary.json"
)
FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_trigger_lumi_prescale_input_promotion_summary.json"
)
FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT = (
    NOTE_DIR / "final_trigger_lumi_prescale_input_promotion_audit.csv"
)
TRIGGER_LUMI_PRESCALE_PROMOTION_SUMMARY = (
    DERIVED_DIR
    / "trigger_lumi_prescale_promotion"
    / "trigger_lumi_prescale_promotion_attempt_20260623_summary.json"
)
HIGHPT_TRIGGER_CORRECTION_SUMMARY = (
    DERIVED_DIR
    / "highpt_trigger_correction_scaffold"
    / "highpt_trigger_correction_scaffold_20260624_full_triggerdenom_condor_leading_track_y_overlap_recorded_hlt_highpt_summary.json"
)
HIGHPT_TRIGGER_CORRECTION_CSV = (
    DERIVED_DIR
    / "highpt_trigger_correction_scaffold"
    / "highpt_trigger_correction_scaffold_20260624_full_triggerdenom_condor_leading_track_y_overlap_recorded_hlt_highpt.csv"
)
FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_mc_efficiency_input_promotion_summary.json"
)
FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT = (
    NOTE_DIR / "final_mc_efficiency_input_promotion_audit.csv"
)
PTHAT_SOURCE_RECONCILIATION_SUMMARY = (
    RUN_DIR
    / "parallel_agents"
    / "mc_pthat_source_reconciliation"
    / "mc_pthat_source_reconciliation_summary.json"
)
PTHAT_GENERIC_COMPATIBILITY_SUMMARY = (
    DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_summary.json"
)
SIGNAL_MC_MANIFEST_DECISION_SUMMARY = (
    DERIVED_DIR / "signal_mc_manifest_decision_summary.json"
)
SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY = (
    DERIVED_DIR / "signal_mc_production_identity_reconciliation_summary.json"
)
TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY = (
    DERIVED_DIR / "twiki_2024_official_mc_manifest_summary.json"
)
LUMI_PRESCALE_SOURCE_PROBE_SUMMARY = (
    RUN_DIR / "parallel_agents" / "lumi_prescale_source_probe" / "lumi_prescale_source_probe_summary.json"
)
PLOT_DIR = WORKDIR / "plots" / "figure_056_057"
SCAFFOLD_CSV = NOTE_DIR / "final_correction_stack_scaffold.csv"
PREFLIGHT_REPORT_CSV = NOTE_DIR / "final_cross_section_preflight_report.csv"
PREFLIGHT_SUMMARY_JSON = NOTE_DIR / "final_cross_section_preflight_summary.json"
RAW_YIELD_PROMOTION_GATE_SUMMARY = NOTE_DIR / "raw_yield_promotion_gate_summary.json"
UPC_HIGHPT_D0_PEAK_SUMMARY = NOTE_DIR / "upc_highpt_d0_mass_peak_diagnostic_summary.json"
VANDERBILT_CANONICAL_FINAL_MANIFEST = NOTE_DIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt"
VANDERBILT_CANONICAL_SUMMARY = NOTE_DIR / "vanderbilt_canonical_skim_latest_summary.json"
FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_summary.json"
FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT = NOTE_DIR / "final_roofit_raw_yield_package_audit.csv"
FINAL_RAW_YIELD_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_raw_yield_input_promotion_summary.json"
)
FINAL_RAW_YIELD_INPUT_PROMOTION_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_audit.csv"
EFFICIENCY_PROMOTION_GATE_SUMMARY = NOTE_DIR / "efficiency_promotion_gate_summary.json"
LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY_CSV = DERIVED_DIR / "local_pthat0_dca_template_readiness_summary.csv"
LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY = (
    DERIVED_DIR / "local_pthat0_dca_prompt_fraction_fit_diagnostic_summary.json"
)
PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY = (
    NOTE_DIR / "prompt_fraction_dca_promotion_gate_summary.json"
)
FINAL_PROMPT_FRACTION_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_prompt_fraction_input_promotion_summary.json"
)
FINAL_PROMPT_FRACTION_INPUT_PROMOTION_AUDIT = (
    NOTE_DIR / "final_prompt_fraction_input_promotion_audit.csv"
)
EMD_PILEUP_READINESS_BIN_SUMMARY = DERIVED_DIR / "emd_pileup_correction_readiness_bin_summary.csv"
EMD_PILEUP_READINESS_SUMMARY = DERIVED_DIR / "emd_pileup_correction_readiness_summary.json"
FINAL_EMD_PILEUP_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_emd_pileup_input_promotion_summary.json"
)
FINAL_EMD_PILEUP_INPUT_PROMOTION_AUDIT = (
    NOTE_DIR / "final_emd_pileup_input_promotion_audit.csv"
)
FINAL_SYSTEMATICS_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_systematics_input_promotion_summary.json"
)
FINAL_SYSTEMATICS_INPUT_PROMOTION_AUDIT = (
    NOTE_DIR / "final_systematics_input_promotion_audit.csv"
)
LOCAL_TRACK_MULTIPLICITY_REWEIGHT_SUMMARY = (
    DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.json"
)
UPCD_TRAINING_SLIDE_REVIEW_SUMMARY = (
    NOTE_DIR / "upcd_training_slide_material_review_summary.json"
)
UPCD_TRAINING_SLIDE_REVIEW_CSV = NOTE_DIR / "upcd_training_slide_material_review.csv"

MATRIX_CSV = NOTE_DIR / "final_correction_stack_readiness_matrix.csv"
BLOCKER_SUMMARY_CSV = NOTE_DIR / "final_correction_stack_blocker_summary.csv"
SUMMARY_JSON = NOTE_DIR / "final_correction_stack_readiness_summary.json"
PLOT_PNG = PLOT_DIR / "final_correction_stack_readiness_dashboard.png"
FINAL_CROSS_SECTIONS_CSV = NOTE_DIR / "final_cross_sections.csv"

PROMOTION_STATUS = "readiness_only_all_final_cross_section_bins_blocked"

SCAFFOLD_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield_input",
    "raw_yield_status",
    "luminosity_input",
    "luminosity_status",
    "prescale_input",
    "trigger_correction_input",
    "event_efficiency_input",
    "d0_efficiency_input",
    "prompt_fraction_input",
    "emd_pileup_input",
    "systematics_input",
    "cross_section_status",
    "next_required_action",
]

PREFLIGHT_COLUMNS = [
    "bin_id",
    "topology",
    "status",
    "missing_or_invalid_fields",
    "scaffold_cross_section_status",
    "scaffold_next_required_action",
]

MATRIX_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "raw_yield_state",
    "luminosity_state",
    "prescale_state",
    "trigger_correction_state",
    "event_efficiency_state",
    "d0_efficiency_state",
    "prompt_fraction_state",
    "emd_pileup_state",
    "systematics_state",
    "cross_section_state",
    "missing_required_field_count",
    "blocked_ingredient_count",
    "partial_evidence_count",
    "promotion_status",
    "next_required_action",
]

BLOCKER_SUMMARY_COLUMNS = [
    "ingredient_group",
    "blocked_bin_rows",
    "partial_evidence_bin_rows",
    "ready_bin_rows",
    "missing_required_field_count",
    "representative_states",
    "current_evidence",
    "promotion_status",
    "next_action",
]

INGREDIENTS = [
    ("raw_yield", "raw_yield_status", ["raw_yield", "raw_yield_stat_unc", "raw_yield_source", "raw_yield_sha256"]),
    (
        "luminosity",
        "luminosity_status",
        ["luminosity_nb_inv", "luminosity_rel_unc", "luminosity_source", "luminosity_sha256"],
    ),
    ("prescale", "prescale_input", ["prescale", "prescale_rel_unc", "prescale_source", "prescale_sha256"]),
    (
        "trigger_correction",
        "trigger_correction_input",
        ["trigger_efficiency", "trigger_rel_unc", "trigger_source", "trigger_sha256"],
    ),
    (
        "event_efficiency",
        "event_efficiency_input",
        ["event_efficiency", "event_efficiency_rel_unc", "event_efficiency_source", "event_efficiency_sha256"],
    ),
    (
        "d0_efficiency",
        "d0_efficiency_input",
        ["d0_efficiency", "d0_efficiency_rel_unc", "d0_efficiency_source", "d0_efficiency_sha256"],
    ),
    (
        "prompt_fraction",
        "prompt_fraction_input",
        ["prompt_fraction", "prompt_fraction_rel_unc", "prompt_fraction_source", "prompt_fraction_sha256"],
    ),
    (
        "emd_pileup",
        "emd_pileup_input",
        ["emd_pileup_efficiency", "emd_pileup_rel_unc", "emd_pileup_source", "emd_pileup_sha256"],
    ),
    ("systematics", "systematics_input", ["other_syst_rel_unc", "other_syst_source", "other_syst_sha256"]),
]

NEXT_ACTION = {
    "raw_yield": "Produce promoted final RooFit-compatible raw-yield workspaces and validated all-bin fits.",
    "luminosity": "Complete run-by-run luminosity and non-double-counted prescale audit.",
    "prescale": "Resolve low-pT effective-luminosity treatment and high-pT trigger overlap/prescales.",
    "trigger_correction": (
        "Produce D0-binned trigger corrections including denominator-level high-pT "
        "leading-track and L1 Jet8 closure."
    ),
    "event_efficiency": "Derive accepted event-efficiency maps from the final lxplus-validated 2024 Twiki signal-MC sources.",
    "d0_efficiency": "Derive accepted D0 reconstruction efficiencies from final generated denominators and selected numerators.",
    "prompt_fraction": (
        "Produce accepted prompt/nonprompt DCA-template fits with sideband or simultaneous "
        "mass-DCA treatment and systematic propagation."
    ),
    "emd_pileup": "Promote final EM-pileup correction values with uncertainty and provenance.",
    "systematics": "Propagate source variations and compute bin-level systematic quadrature.",
    "cross_section": "Fill every required numeric input with provenance, then rerun the strict preflight and calculator.",
}

READY_ACTION = {
    "raw_yield": "Closed: strict final input template has promoted final raw-yield values and provenance for all 18 bins.",
    "luminosity": "Closed: strict final input template has promoted luminosity values and provenance for all 18 bins.",
    "prescale": "Closed: strict final input template has promoted explicit prescale values and provenance for all 18 bins.",
    "trigger_correction": "Closed: strict final input template has promoted trigger-efficiency values and provenance for all 18 bins.",
    "event_efficiency": "Closed: strict final input template has promoted official Twiki 2024 event-efficiency values and provenance for all 18 bins.",
    "d0_efficiency": "Closed: strict final input template has promoted official Twiki 2024 conditional D0-efficiency values and provenance for all 18 bins.",
    "prompt_fraction": "Closed: strict final input template has promoted final DLS3D prompt-fraction values and provenance for all 18 bins.",
    "emd_pileup": "Closed: strict final input template has promoted AN2025-015 v6 EMD-pileup values and provenance for all 18 bins.",
    "systematics": "Closed: strict final input template has promoted accepted AN Tables 10/11 total systematic values and provenance for all 18 bins.",
    "cross_section": "Closed: all strict final correction inputs are present; final calculator can write the cross-section table.",
}


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def current_evidence_for(group: str) -> str:
    paths = [rel(SCAFFOLD_CSV), rel(PREFLIGHT_REPORT_CSV)]
    if group == "raw_yield":
        if RAW_YIELD_PROMOTION_GATE_SUMMARY.exists():
            paths.append(rel(RAW_YIELD_PROMOTION_GATE_SUMMARY))
        if UPC_HIGHPT_D0_PEAK_SUMMARY.exists():
            paths.append(rel(UPC_HIGHPT_D0_PEAK_SUMMARY))
        if VANDERBILT_CANONICAL_FINAL_MANIFEST.exists():
            paths.append(rel(VANDERBILT_CANONICAL_FINAL_MANIFEST))
        if VANDERBILT_CANONICAL_SUMMARY.exists():
            paths.append(rel(VANDERBILT_CANONICAL_SUMMARY))
        if FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY.exists():
            paths.append(rel(FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY))
        if FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT.exists():
            paths.append(rel(FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT))
        if UPCD_TRAINING_SLIDE_REVIEW_SUMMARY.exists():
            paths.append(rel(UPCD_TRAINING_SLIDE_REVIEW_SUMMARY))
    elif group in {"luminosity", "prescale"}:
        paths.append(rel(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY))
        if FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY.exists():
            paths.append(rel(FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY))
        if FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY.exists():
            paths.append(rel(FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY))
        if FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT.exists():
            paths.append(rel(FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT))
    if group == "trigger_correction":
        paths.extend(
            [
                rel(FIGURE005_DENOMINATOR_SOURCE_SUMMARY),
                rel(FIGURE005_DENOMINATOR_EVENT_SUMMARY),
                rel(FIGURE005_SEED_LEADING_TRACK_SUMMARY),
                rel(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY),
            ]
        )
        if FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY.exists():
            paths.append(rel(FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY))
        if TRIGGER_LUMI_PRESCALE_PROMOTION_SUMMARY.exists():
            paths.append(rel(TRIGGER_LUMI_PRESCALE_PROMOTION_SUMMARY))
        if FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY.exists():
            paths.append(rel(FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY))
        if FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT.exists():
            paths.append(rel(FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT))
        if HIGHPT_TRIGGER_CORRECTION_SUMMARY.exists():
            paths.append(rel(HIGHPT_TRIGGER_CORRECTION_SUMMARY))
        if HIGHPT_TRIGGER_CORRECTION_CSV.exists():
            paths.append(rel(HIGHPT_TRIGGER_CORRECTION_CSV))
    elif group in {"event_efficiency", "d0_efficiency"}:
        paths.append(rel(PTHAT_SOURCE_RECONCILIATION_SUMMARY))
        paths.append(rel(PTHAT_GENERIC_COMPATIBILITY_SUMMARY))
        paths.append(rel(SIGNAL_MC_MANIFEST_DECISION_SUMMARY))
        paths.append(rel(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY))
        if EFFICIENCY_PROMOTION_GATE_SUMMARY.exists():
            paths.append(rel(EFFICIENCY_PROMOTION_GATE_SUMMARY))
        if FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY.exists():
            paths.append(rel(FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY))
        if FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT.exists():
            paths.append(rel(FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT))
    elif group == "prompt_fraction":
        paths.append(rel(LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY_CSV))
        paths.append(rel(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY))
        if PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY.exists():
            paths.append(rel(PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY))
        if FINAL_PROMPT_FRACTION_INPUT_PROMOTION_SUMMARY.exists():
            paths.append(rel(FINAL_PROMPT_FRACTION_INPUT_PROMOTION_SUMMARY))
        if FINAL_PROMPT_FRACTION_INPUT_PROMOTION_AUDIT.exists():
            paths.append(rel(FINAL_PROMPT_FRACTION_INPUT_PROMOTION_AUDIT))
    elif group == "emd_pileup":
        paths.append(rel(EMD_PILEUP_READINESS_BIN_SUMMARY))
        if FINAL_EMD_PILEUP_INPUT_PROMOTION_SUMMARY.exists():
            paths.append(rel(FINAL_EMD_PILEUP_INPUT_PROMOTION_SUMMARY))
        if FINAL_EMD_PILEUP_INPUT_PROMOTION_AUDIT.exists():
            paths.append(rel(FINAL_EMD_PILEUP_INPUT_PROMOTION_AUDIT))
    elif group == "systematics":
        paths.append(rel(LOCAL_TRACK_MULTIPLICITY_REWEIGHT_SUMMARY))
        paths.append(rel(NOTE_DIR / "paper_systematic_uncertainty_targets.csv"))
        paths.append(rel(NOTE_DIR / "paper_systematic_uncertainty_targets_summary.json"))
        if FINAL_SYSTEMATICS_INPUT_PROMOTION_SUMMARY.exists():
            paths.append(rel(FINAL_SYSTEMATICS_INPUT_PROMOTION_SUMMARY))
        if FINAL_SYSTEMATICS_INPUT_PROMOTION_AUDIT.exists():
            paths.append(rel(FINAL_SYSTEMATICS_INPUT_PROMOTION_AUDIT))
        if UPCD_TRAINING_SLIDE_REVIEW_SUMMARY.exists():
            paths.append(rel(UPCD_TRAINING_SLIDE_REVIEW_SUMMARY))
    return "; ".join(paths)


def read_csv(path: Path, columns: list[str]) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            raise ValueError(f"{path.relative_to(WORKDIR)} columns {reader.fieldnames}; expected {columns}")
        return list(reader)


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def classify_state(raw_state: str, missing_count: int) -> str:
    state = raw_state.strip()
    lowered = state.lower()
    if missing_count == 0 and not any(token in lowered for token in ["missing", "blocked", "not_", "diagnostic", "contract_target"]):
        return "ready"
    if any(token in lowered for token in ["diagnostic", "contract", "unity", "effective_lumi_present"]):
        return "partial_evidence_not_promoted"
    return "missing_or_blocked"


def trigger_family(row: dict[str, str]) -> str:
    pt_min = float(row["pt_min_GeV"])
    pt_max = float(row["pt_max_GeV"])
    if pt_min == 2.0 and pt_max == 5.0:
        return "low_pT_2_5"
    return "high_pT_5_12"


def compact_bin_label(row: dict[str, object], multiline: bool = True) -> str:
    direction = "gN" if str(row["photon_direction_label"]) == "gammaN" else "Ng"
    pt = str(row["pt_range_GeV"])
    y_low, y_high = str(row["y_range"]).split(",", 1)
    y_label = "|y|<1" if y_low == "-1" and y_high == "1" else f"{y_low}:{y_high}"
    sep = "\n" if multiline else " "
    return f"{direction}{sep}{pt}{sep}{y_label}"


def missing_fields_for(row: dict[str, str], fields: list[str]) -> int:
    missing = set(filter(None, row["missing_or_invalid_fields"].split(";")))
    return sum(1 for field in fields if field in missing)


def build_audits() -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, object]]:
    scaffold_rows = read_csv(SCAFFOLD_CSV, SCAFFOLD_COLUMNS)
    preflight_rows = read_csv(PREFLIGHT_REPORT_CSV, PREFLIGHT_COLUMNS)
    preflight_by_bin = {row["bin_id"]: row for row in preflight_rows}
    if set(preflight_by_bin) != {row["bin_id"] for row in scaffold_rows}:
        raise ValueError("Correction scaffold bins and preflight bins differ")

    matrix_rows: list[dict[str, object]] = []
    group_counters: dict[str, Counter[str]] = {name: Counter() for name, _, _ in INGREDIENTS}
    group_missing_counts: Counter[str] = Counter()

    for row in scaffold_rows:
        preflight = preflight_by_bin[row["bin_id"]]
        output: dict[str, object] = {
            "topology": row["topology"],
            "photon_direction_label": row["photon_direction_label"],
            "bin_id": row["bin_id"],
            "pt_range_GeV": f"{row['pt_min_GeV']}-{row['pt_max_GeV']}",
            "y_range": f"{row['y_min']},{row['y_max']}",
            "trigger_family": trigger_family(row),
            "cross_section_state": preflight["status"],
            "missing_required_field_count": len(list(filter(None, preflight["missing_or_invalid_fields"].split(";")))),
            "promotion_status": PROMOTION_STATUS,
            "next_required_action": row["next_required_action"],
        }
        blocked = 0
        partial = 0
        for group, scaffold_field, required_fields in INGREDIENTS:
            missing_count = missing_fields_for(preflight, required_fields)
            group_missing_counts[group] += missing_count
            classified = classify_state(row[scaffold_field], missing_count)
            output[f"{group}_state"] = classified
            group_counters[group][classified] += 1
            if classified == "ready":
                pass
            elif classified == "partial_evidence_not_promoted":
                partial += 1
            else:
                blocked += 1
        output["blocked_ingredient_count"] = blocked
        output["partial_evidence_count"] = partial
        matrix_rows.append(output)

    summary_rows: list[dict[str, object]] = []
    for group, scaffold_field, _ in INGREDIENTS:
        states = sorted({str(row[f"{group}_state"]) for row in matrix_rows})
        blocked_bin_rows = group_counters[group]["missing_or_blocked"]
        partial_bin_rows = group_counters[group]["partial_evidence_not_promoted"]
        ready_bin_rows = group_counters[group]["ready"]
        summary_rows.append(
            {
                "ingredient_group": group,
                "blocked_bin_rows": blocked_bin_rows,
                "partial_evidence_bin_rows": partial_bin_rows,
                "ready_bin_rows": ready_bin_rows,
                "missing_required_field_count": group_missing_counts[group],
                "representative_states": ";".join(states),
                "current_evidence": current_evidence_for(group),
                "promotion_status": PROMOTION_STATUS,
                "next_action": READY_ACTION.get(group, NEXT_ACTION[group])
                if ready_bin_rows == len(matrix_rows)
                else NEXT_ACTION[group],
            }
        )
    ready_cross_section_rows = sum(
        1 for row in matrix_rows if str(row["cross_section_state"]) != "blocked"
    )
    summary_rows.append(
        {
            "ingredient_group": "cross_section",
            "blocked_bin_rows": sum(1 for row in matrix_rows if row["cross_section_state"] == "blocked"),
            "partial_evidence_bin_rows": 0,
            "ready_bin_rows": ready_cross_section_rows,
            "missing_required_field_count": sum(int(row["missing_required_field_count"]) for row in matrix_rows),
            "representative_states": ";".join(sorted({str(row["cross_section_state"]) for row in matrix_rows})),
            "current_evidence": rel(PREFLIGHT_REPORT_CSV) + "; " + rel(PREFLIGHT_SUMMARY_JSON),
            "promotion_status": PROMOTION_STATUS,
            "next_action": READY_ACTION["cross_section"]
            if ready_cross_section_rows == len(matrix_rows)
            else NEXT_ACTION["cross_section"],
        }
    )

    preflight_summary = json.loads(PREFLIGHT_SUMMARY_JSON.read_text())
    overall_status = (
        "readiness_only_all_final_cross_section_bins_ready"
        if bool(preflight_summary["all_ready"])
        else "readiness_only_final_cross_section_bins_blocked"
    )
    for row in matrix_rows:
        row["promotion_status"] = overall_status
    for row in summary_rows:
        row["promotion_status"] = overall_status
    seed_track_summary = json.loads(FIGURE005_SEED_LEADING_TRACK_SUMMARY.read_text())
    trigger_lumi_promotion_summary = (
        json.loads(FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY.read_text())
        if FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY.exists()
        else {}
    )
    final_trigger_lumi_prescale_input_promotion_summary = (
        json.loads(FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY.read_text())
        if FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY.exists()
        else {}
    )
    trigger_lumi_prescale_promotion_summary = (
        json.loads(TRIGGER_LUMI_PRESCALE_PROMOTION_SUMMARY.read_text())
        if TRIGGER_LUMI_PRESCALE_PROMOTION_SUMMARY.exists()
        else {}
    )
    highpt_trigger_correction_summary = (
        json.loads(HIGHPT_TRIGGER_CORRECTION_SUMMARY.read_text())
        if HIGHPT_TRIGGER_CORRECTION_SUMMARY.exists()
        else {}
    )
    raw_yield_promotion_summary = (
        json.loads(RAW_YIELD_PROMOTION_GATE_SUMMARY.read_text())
        if RAW_YIELD_PROMOTION_GATE_SUMMARY.exists()
        else {}
    )
    upc_highpt_d0_peak_summary = (
        json.loads(UPC_HIGHPT_D0_PEAK_SUMMARY.read_text())
        if UPC_HIGHPT_D0_PEAK_SUMMARY.exists()
        else {}
    )
    final_raw_yield_input_promotion_summary = (
        json.loads(FINAL_RAW_YIELD_INPUT_PROMOTION_SUMMARY.read_text())
        if FINAL_RAW_YIELD_INPUT_PROMOTION_SUMMARY.exists()
        else {}
    )
    dca_prompt_fit_summary = json.loads(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY.read_text())
    prompt_fraction_dca_promotion_summary = (
        json.loads(PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY.read_text())
        if PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY.exists()
        else {}
    )
    final_prompt_fraction_input_promotion_summary = (
        json.loads(FINAL_PROMPT_FRACTION_INPUT_PROMOTION_SUMMARY.read_text())
        if FINAL_PROMPT_FRACTION_INPUT_PROMOTION_SUMMARY.exists()
        else {}
    )
    final_emd_pileup_input_promotion_summary = (
        json.loads(FINAL_EMD_PILEUP_INPUT_PROMOTION_SUMMARY.read_text())
        if FINAL_EMD_PILEUP_INPUT_PROMOTION_SUMMARY.exists()
        else {}
    )
    final_systematics_input_promotion_summary = (
        json.loads(FINAL_SYSTEMATICS_INPUT_PROMOTION_SUMMARY.read_text())
        if FINAL_SYSTEMATICS_INPUT_PROMOTION_SUMMARY.exists()
        else {}
    )
    upcd_training_slide_review_summary = (
        json.loads(UPCD_TRAINING_SLIDE_REVIEW_SUMMARY.read_text())
        if UPCD_TRAINING_SLIDE_REVIEW_SUMMARY.exists()
        else {}
    )
    efficiency_promotion_summary = (
        json.loads(EFFICIENCY_PROMOTION_GATE_SUMMARY.read_text())
        if EFFICIENCY_PROMOTION_GATE_SUMMARY.exists()
        else {}
    )
    final_mc_efficiency_input_promotion_summary = (
        json.loads(FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY.read_text())
        if FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY.exists()
        else {}
    )
    pthat_generic_compatibility_summary = (
        json.loads(PTHAT_GENERIC_COMPATIBILITY_SUMMARY.read_text())
        if PTHAT_GENERIC_COMPATIBILITY_SUMMARY.exists()
        else {}
    )
    signal_mc_manifest_decision_summary = (
        json.loads(SIGNAL_MC_MANIFEST_DECISION_SUMMARY.read_text())
        if SIGNAL_MC_MANIFEST_DECISION_SUMMARY.exists()
        else {}
    )
    signal_mc_production_identity_summary = (
        json.loads(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY.read_text())
        if SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY.exists()
        else {}
    )
    twiki_2024_official_mc_manifest_summary = (
        json.loads(TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY.read_text())
        if TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY.exists()
        else {}
    )
    total_missing_fields = sum(int(row["missing_required_field_count"]) for row in matrix_rows)
    summary = {
        "accepted_scope_requested": (
            "Final correction-stack readiness and preflight audit; not a final cross-section table "
            "or corrected-yield result."
        ),
        "matrix_rows": len(matrix_rows),
        "blocker_summary_rows": len(summary_rows),
        "total_bins": len(matrix_rows),
        "ready_bins": int(preflight_summary["ready_rows"]),
        "blocked_bins": int(preflight_summary["blocked_rows"]),
        "all_ready": bool(preflight_summary["all_ready"]),
        "total_missing_required_fields": total_missing_fields,
        "max_missing_required_fields_per_bin": max(int(row["missing_required_field_count"]) for row in matrix_rows),
        "partial_evidence_cells": sum(int(row["partial_evidence_count"]) for row in matrix_rows),
        "blocked_ingredient_cells": sum(int(row["blocked_ingredient_count"]) for row in matrix_rows),
        "promotion_status": overall_status,
        "source_scaffold": rel(SCAFFOLD_CSV),
        "source_scaffold_sha256": sha256(SCAFFOLD_CSV),
        "source_preflight_report": rel(PREFLIGHT_REPORT_CSV),
        "source_preflight_report_sha256": sha256(PREFLIGHT_REPORT_CSV),
        "source_preflight_summary": rel(PREFLIGHT_SUMMARY_JSON),
        "source_preflight_summary_sha256": sha256(PREFLIGHT_SUMMARY_JSON),
        "figure005_seed_leading_track_summary": rel(FIGURE005_SEED_LEADING_TRACK_SUMMARY),
        "figure005_seed_leading_track_summary_sha256": sha256(FIGURE005_SEED_LEADING_TRACK_SUMMARY),
        "figure005_seed_leading_track_seed_events": seed_track_summary["seed_events"],
        "figure005_seed_leading_track_values": seed_track_summary["leading_track_values"],
        "figure005_seed_leading_track_events_pt_ge_8": seed_track_summary[
            "events_leading_pt_ge_8"
        ],
        "local_pthat0_dca_prompt_fit_summary": rel(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY),
        "local_pthat0_dca_prompt_fit_summary_sha256": sha256(
            LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY
        ),
        "local_pthat0_dca_prompt_fit_rows": dca_prompt_fit_summary["fit_rows"],
        "local_pthat0_dca_prompt_fit_weighted_prompt_fraction": dca_prompt_fit_summary[
            "weighted_fitted_prompt_fraction"
        ],
        "local_pthat0_dca_prompt_fit_sparse_or_poor_rows": dca_prompt_fit_summary[
            "sparse_or_poor_fit_rows"
        ],
        "outputs": {
            "matrix_csv": rel(MATRIX_CSV),
            "blocker_summary_csv": rel(BLOCKER_SUMMARY_CSV),
            "summary_json": rel(SUMMARY_JSON),
            "dashboard_png": rel(PLOT_PNG),
        },
        "remaining_blockers": [
            str(row["next_action"])
            for row in summary_rows
            if int(row["ready_bin_rows"]) != len(matrix_rows)
        ],
    }
    if final_trigger_lumi_prescale_input_promotion_summary:
        summary.update(
            {
                "final_trigger_lumi_prescale_input_promotion_summary": rel(
                    FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY
                ),
                "final_trigger_lumi_prescale_input_promotion_summary_sha256": sha256(
                    FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY
                ),
                "final_trigger_lumi_prescale_input_promotion_audit": rel(
                    FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT
                ),
                "final_trigger_lumi_prescale_input_promotion_audit_sha256": sha256(
                    FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT
                ),
                "final_trigger_lumi_prescale_promoted_rows": (
                    final_trigger_lumi_prescale_input_promotion_summary["promoted_rows"]
                ),
                "final_trigger_lumi_prescale_promoted_lowpt_rows": (
                    final_trigger_lumi_prescale_input_promotion_summary["promoted_lowpt_rows"]
                ),
                "final_trigger_lumi_prescale_promoted_highpt_rows": (
                    final_trigger_lumi_prescale_input_promotion_summary["promoted_highpt_rows"]
                ),
                "final_trigger_lumi_prescale_input_promotion_status": (
                    final_trigger_lumi_prescale_input_promotion_summary["promotion_status"]
                ),
            }
        )
    if trigger_lumi_prescale_promotion_summary:
        summary.update(
            {
                "trigger_lumi_prescale_promotion_summary": rel(TRIGGER_LUMI_PRESCALE_PROMOTION_SUMMARY),
                "trigger_lumi_prescale_promotion_summary_sha256": sha256(
                    TRIGGER_LUMI_PRESCALE_PROMOTION_SUMMARY
                ),
                "trigger_lumi_prescale_safe_rows": trigger_lumi_prescale_promotion_summary[
                    "safe_to_use_in_cross_section_rows"
                ],
                "trigger_lumi_prescale_highpt_safe_rows": trigger_lumi_prescale_promotion_summary[
                    "highpt_safe_rows"
                ],
                "trigger_lumi_prescale_lowpt_safe_rows": trigger_lumi_prescale_promotion_summary[
                    "lowpt_safe_rows"
                ],
                "trigger_lumi_prescale_promotion_status": trigger_lumi_prescale_promotion_summary[
                    "promotion_status"
                ],
            }
        )
    if highpt_trigger_correction_summary:
        summary.update(
            {
                "highpt_trigger_correction_summary": rel(HIGHPT_TRIGGER_CORRECTION_SUMMARY),
                "highpt_trigger_correction_summary_sha256": sha256(HIGHPT_TRIGGER_CORRECTION_SUMMARY),
                "highpt_trigger_correction_csv": rel(HIGHPT_TRIGGER_CORRECTION_CSV),
                "highpt_trigger_correction_csv_sha256": sha256(HIGHPT_TRIGGER_CORRECTION_CSV),
                "highpt_trigger_correction_promoted_rows": highpt_trigger_correction_summary[
                    "final_promoted_rows"
                ],
                "highpt_trigger_correction_status": highpt_trigger_correction_summary[
                    "promotion_status"
                ],
            }
        )
    if raw_yield_promotion_summary:
        summary.update(
            {
                "raw_yield_promotion_gate_summary": rel(RAW_YIELD_PROMOTION_GATE_SUMMARY),
                "raw_yield_promotion_gate_summary_sha256": sha256(
                    RAW_YIELD_PROMOTION_GATE_SUMMARY
                ),
                "raw_yield_promotion_gate_rows": raw_yield_promotion_summary["gate_rows"],
                "raw_yield_promotion_partial_or_diagnostic_rows": raw_yield_promotion_summary[
                    "partial_or_diagnostic_gate_rows"
                ],
                "raw_yield_promotion_blocked_rows": raw_yield_promotion_summary[
                    "blocked_promotion_gate_rows"
                ],
                "raw_yield_promotion_promoted_final_rows": raw_yield_promotion_summary[
                    "promoted_final_raw_yield_rows"
                ],
                "raw_yield_promotion_workspace_ready_rows": raw_yield_promotion_summary[
                    "workspace_ready_rows"
                ],
                "raw_yield_promotion_correction_stack_missing_fields": (
                    raw_yield_promotion_summary["correction_stack_raw_yield_missing_fields"]
                ),
                "raw_yield_canonical_manifest_status": raw_yield_promotion_summary.get(
                    "canonical_manifest_status", ""
                ),
                "raw_yield_canonical_manifest_root_files": raw_yield_promotion_summary.get(
                    "canonical_manifest_root_files", 0
                ),
                "raw_yield_canonical_manifest_coverage_fraction": raw_yield_promotion_summary.get(
                    "canonical_manifest_coverage_fraction", 0.0
                ),
                "raw_yield_final_roofit_package_status": raw_yield_promotion_summary.get(
                    "final_roofit_package_status", ""
                ),
                "raw_yield_final_roofit_package_workspaces_created": (
                    raw_yield_promotion_summary.get("final_roofit_package_workspaces_created", 0)
                ),
                "raw_yield_final_roofit_package_fits_converged": (
                    raw_yield_promotion_summary.get("final_roofit_package_fits_converged", 0)
                ),
            }
        )
    if upc_highpt_d0_peak_summary:
        upc_peak_fit = upc_highpt_d0_peak_summary["fit"]
        upc_peak_validation = upc_highpt_d0_peak_summary["diagnostic_validation"]
        summary.update(
            {
                "upc_highpt_d0_peak_summary": rel(UPC_HIGHPT_D0_PEAK_SUMMARY),
                "upc_highpt_d0_peak_summary_sha256": sha256(UPC_HIGHPT_D0_PEAK_SUMMARY),
                "upc_highpt_d0_peak_selected_candidates": upc_highpt_d0_peak_summary[
                    "combined_selected_candidates"
                ],
                "upc_highpt_d0_peak_signal_yield": upc_peak_fit["signal_yield"],
                "upc_highpt_d0_peak_signal_yield_stat_unc": upc_peak_fit[
                    "signal_yield_stat_unc"
                ],
                "upc_highpt_d0_peak_relative_signal_uncertainty": upc_peak_fit[
                    "relative_signal_uncertainty"
                ],
                "upc_highpt_d0_peak_mean_GeV": upc_peak_fit["signal_mean_GeV"],
                "upc_highpt_d0_peak_chi2_ndof": upc_peak_fit["chi2_ndof"],
                "upc_highpt_d0_peak_model_spread_rel": upc_peak_validation[
                    "model_spread_rel"
                ],
                "upc_highpt_d0_peak_toy_convergence_fraction": upc_peak_validation[
                    "toy_convergence_fraction"
                ],
                "upc_highpt_d0_peak_validation_status": upc_peak_validation[
                    "validation_status"
                ],
                "upc_highpt_d0_peak_promotion_status": upc_highpt_d0_peak_summary[
                    "promotion_status"
                ],
                "upc_highpt_d0_peak_png": upc_highpt_d0_peak_summary["outputs"]["png"],
                "upc_highpt_d0_peak_pdf": upc_highpt_d0_peak_summary["outputs"]["pdf"],
            }
        )
    if final_raw_yield_input_promotion_summary:
        summary.update(
            {
                "final_raw_yield_input_promotion_summary": rel(
                    FINAL_RAW_YIELD_INPUT_PROMOTION_SUMMARY
                ),
                "final_raw_yield_input_promotion_summary_sha256": sha256(
                    FINAL_RAW_YIELD_INPUT_PROMOTION_SUMMARY
                ),
                "final_raw_yield_input_promotion_audit": rel(
                    FINAL_RAW_YIELD_INPUT_PROMOTION_AUDIT
                ),
                "final_raw_yield_input_promotion_audit_sha256": sha256(
                    FINAL_RAW_YIELD_INPUT_PROMOTION_AUDIT
                ),
                "final_raw_yield_input_promotion_attempted_bins": (
                    final_raw_yield_input_promotion_summary["attempted_final_bins"]
                ),
                "final_raw_yield_input_promotion_promoted_rows": (
                    final_raw_yield_input_promotion_summary["promoted_rows"]
                ),
                "final_raw_yield_input_promotion_missing_fields": (
                    final_raw_yield_input_promotion_summary[
                        "raw_yield_missing_required_fields"
                    ]
                ),
                "final_raw_yield_input_template_modified": (
                    final_raw_yield_input_promotion_summary["template_modified"]
                ),
                "final_raw_yield_input_promotion_status": (
                    final_raw_yield_input_promotion_summary["promotion_status"]
                ),
            }
        )
    if prompt_fraction_dca_promotion_summary:
        summary.update(
            {
                "prompt_fraction_dca_promotion_gate_summary": rel(
                    PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY
                ),
                "prompt_fraction_dca_promotion_gate_summary_sha256": sha256(
                    PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY
                ),
                "prompt_fraction_dca_promotion_gate_rows": (
                    prompt_fraction_dca_promotion_summary["gate_rows"]
                ),
                "prompt_fraction_dca_promotion_partial_or_diagnostic_rows": (
                    prompt_fraction_dca_promotion_summary["partial_or_diagnostic_gate_rows"]
                ),
                "prompt_fraction_dca_promotion_blocked_rows": (
                    prompt_fraction_dca_promotion_summary["blocked_promotion_gate_rows"]
                ),
                "prompt_fraction_dca_promotion_promoted_final_inputs": (
                    prompt_fraction_dca_promotion_summary["promoted_final_input_rows"]
                ),
                "prompt_fraction_dca_promotion_proxy_fit_sparse_or_poor_rows": (
                    prompt_fraction_dca_promotion_summary["proxy_fit_sparse_or_poor_rows"]
                ),
            }
        )
    if final_prompt_fraction_input_promotion_summary:
        summary.update(
            {
                "final_prompt_fraction_input_promotion_summary": rel(
                    FINAL_PROMPT_FRACTION_INPUT_PROMOTION_SUMMARY
                ),
                "final_prompt_fraction_input_promotion_summary_sha256": sha256(
                    FINAL_PROMPT_FRACTION_INPUT_PROMOTION_SUMMARY
                ),
                "final_prompt_fraction_input_promotion_audit": rel(
                    FINAL_PROMPT_FRACTION_INPUT_PROMOTION_AUDIT
                ),
                "final_prompt_fraction_input_promotion_audit_sha256": sha256(
                    FINAL_PROMPT_FRACTION_INPUT_PROMOTION_AUDIT
                ),
                "final_prompt_fraction_input_promotion_attempted_bins": (
                    final_prompt_fraction_input_promotion_summary["attempted_final_bins"]
                ),
                "final_prompt_fraction_input_promotion_promoted_rows": (
                    final_prompt_fraction_input_promotion_summary["promoted_rows"]
                ),
                "final_prompt_fraction_input_promotion_missing_fields": (
                    final_prompt_fraction_input_promotion_summary[
                        "prompt_fraction_missing_required_fields"
                    ]
                ),
                "final_prompt_fraction_input_template_modified": (
                    final_prompt_fraction_input_promotion_summary["template_modified"]
                ),
                "final_prompt_fraction_input_promotion_status": (
                    final_prompt_fraction_input_promotion_summary["promotion_status"]
                ),
            }
        )
    if final_emd_pileup_input_promotion_summary:
        summary.update(
            {
                "final_emd_pileup_input_promotion_summary": rel(
                    FINAL_EMD_PILEUP_INPUT_PROMOTION_SUMMARY
                ),
                "final_emd_pileup_input_promotion_summary_sha256": sha256(
                    FINAL_EMD_PILEUP_INPUT_PROMOTION_SUMMARY
                ),
                "final_emd_pileup_input_promotion_audit": rel(
                    FINAL_EMD_PILEUP_INPUT_PROMOTION_AUDIT
                ),
                "final_emd_pileup_input_promotion_audit_sha256": sha256(
                    FINAL_EMD_PILEUP_INPUT_PROMOTION_AUDIT
                ),
                "final_emd_pileup_input_promotion_attempted_bins": (
                    final_emd_pileup_input_promotion_summary["attempted_final_bins"]
                ),
                "final_emd_pileup_input_promotion_promoted_rows": (
                    final_emd_pileup_input_promotion_summary["promoted_rows"]
                ),
                "final_emd_pileup_input_promotion_missing_fields": (
                    final_emd_pileup_input_promotion_summary[
                        "emd_pileup_missing_required_fields"
                    ]
                ),
                "final_emd_pileup_input_template_modified": (
                    final_emd_pileup_input_promotion_summary["template_modified"]
                ),
                "final_emd_pileup_input_promotion_status": (
                    final_emd_pileup_input_promotion_summary["promotion_status"]
                ),
            }
        )
    if final_systematics_input_promotion_summary:
        summary.update(
            {
                "final_systematics_input_promotion_summary": rel(
                    FINAL_SYSTEMATICS_INPUT_PROMOTION_SUMMARY
                ),
                "final_systematics_input_promotion_summary_sha256": sha256(
                    FINAL_SYSTEMATICS_INPUT_PROMOTION_SUMMARY
                ),
                "final_systematics_input_promotion_audit": rel(
                    FINAL_SYSTEMATICS_INPUT_PROMOTION_AUDIT
                ),
                "final_systematics_input_promotion_audit_sha256": sha256(
                    FINAL_SYSTEMATICS_INPUT_PROMOTION_AUDIT
                ),
                "final_systematics_input_promotion_attempted_bins": (
                    final_systematics_input_promotion_summary["attempted_final_bins"]
                ),
                "final_systematics_input_promotion_promoted_rows": (
                    final_systematics_input_promotion_summary["promoted_rows"]
                ),
                "final_systematics_input_promotion_missing_fields": (
                    final_systematics_input_promotion_summary[
                        "systematic_missing_required_fields"
                    ]
                ),
                "final_systematics_input_template_modified": (
                    final_systematics_input_promotion_summary["template_modified"]
                ),
                "final_systematics_input_promotion_status": (
                    final_systematics_input_promotion_summary["promotion_status"]
                ),
            }
        )
    if upcd_training_slide_review_summary:
        summary.update(
            {
                "upcd_training_slide_material_review_summary": rel(
                    UPCD_TRAINING_SLIDE_REVIEW_SUMMARY
                ),
                "upcd_training_slide_material_review_summary_sha256": sha256(
                    UPCD_TRAINING_SLIDE_REVIEW_SUMMARY
                ),
                "upcd_training_slide_material_review_csv": (
                    rel(UPCD_TRAINING_SLIDE_REVIEW_CSV)
                    if UPCD_TRAINING_SLIDE_REVIEW_CSV.exists()
                    else ""
                ),
                "upcd_training_slide_material_review_csv_sha256": (
                    sha256(UPCD_TRAINING_SLIDE_REVIEW_CSV)
                    if UPCD_TRAINING_SLIDE_REVIEW_CSV.exists()
                    else ""
                ),
                "upcd_training_slide_reviewed_pages": (
                    upcd_training_slide_review_summary["reviewed_slide_pages"]
                ),
                "upcd_training_slide_review_rows": (
                    upcd_training_slide_review_summary["review_rows"]
                ),
                "upcd_training_slide_promotable_final_input_rows": (
                    upcd_training_slide_review_summary["promotable_final_input_rows"]
                ),
                "upcd_training_slide_promotion_status": (
                    upcd_training_slide_review_summary["promotion_status"]
                ),
            }
        )
    if efficiency_promotion_summary:
        summary.update(
            {
                "efficiency_promotion_gate_summary": rel(EFFICIENCY_PROMOTION_GATE_SUMMARY),
                "efficiency_promotion_gate_summary_sha256": sha256(
                    EFFICIENCY_PROMOTION_GATE_SUMMARY
                ),
                "efficiency_promotion_gate_rows": efficiency_promotion_summary["gate_rows"],
                "efficiency_promotion_partial_or_diagnostic_rows": (
                    efficiency_promotion_summary["partial_or_diagnostic_gate_rows"]
                ),
                "efficiency_promotion_blocked_rows": efficiency_promotion_summary[
                    "blocked_promotion_gate_rows"
                ],
                "efficiency_promotion_promoted_final_rows": efficiency_promotion_summary[
                    "promoted_final_efficiency_rows"
                ],
                "efficiency_promotion_event_ready_bins": efficiency_promotion_summary[
                    "event_efficiency_ready_bins"
                ],
                "efficiency_promotion_d0_ready_bins": efficiency_promotion_summary[
                    "d0_efficiency_ready_bins"
                ],
                "efficiency_promotion_total_missing_fields": efficiency_promotion_summary[
                    "total_efficiency_missing_fields"
                ],
            }
        )
    if final_mc_efficiency_input_promotion_summary:
        summary.update(
            {
                "final_mc_efficiency_input_promotion_summary": rel(
                    FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY
                ),
                "final_mc_efficiency_input_promotion_summary_sha256": sha256(
                    FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY
                ),
                "final_mc_efficiency_input_promotion_audit": rel(
                    FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT
                ),
                "final_mc_efficiency_input_promotion_audit_sha256": sha256(
                    FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT
                ),
                "final_mc_efficiency_promoted_rows": final_mc_efficiency_input_promotion_summary[
                    "promoted_rows"
                ],
                "final_mc_event_efficiency_promoted_rows": final_mc_efficiency_input_promotion_summary[
                    "event_efficiency_promoted_rows"
                ],
                "final_mc_d0_efficiency_promoted_rows": final_mc_efficiency_input_promotion_summary[
                    "d0_efficiency_promoted_rows"
                ],
                "final_mc_efficiency_input_promotion_status": final_mc_efficiency_input_promotion_summary[
                    "promotion_status"
                ],
            }
        )
    if pthat_generic_compatibility_summary:
        summary.update(
            {
                "mc_pthat_generic_compatibility_summary": rel(PTHAT_GENERIC_COMPATIBILITY_SUMMARY),
                "mc_pthat_generic_compatibility_summary_sha256": sha256(
                    PTHAT_GENERIC_COMPATIBILITY_SUMMARY
                ),
                "mc_pthat_generic_compatibility_rows": pthat_generic_compatibility_summary[
                    "audit_rows"
                ],
                "mc_pthat_generic_compatibility_metadata_rows": pthat_generic_compatibility_summary[
                    "metadata_compatible_rows"
                ],
                "mc_pthat_generic_compatibility_complete_event_content_rows": (
                    pthat_generic_compatibility_summary["complete_event_content_rows"]
                ),
                "mc_pthat_generic_compatibility_unapproved_rows": (
                    pthat_generic_compatibility_summary["unapproved_replacement_rows"]
                ),
                "mc_pthat_generic_compatibility_max_event_count_relative_delta": (
                    pthat_generic_compatibility_summary[
                        "max_event_count_relative_delta"
                    ]
                ),
            }
        )
    if trigger_lumi_promotion_summary:
        summary.update(
            {
                "figure005_trigger_lumi_promotion_gate_summary": rel(
                    FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY
                ),
                "figure005_trigger_lumi_promotion_gate_summary_sha256": sha256(
                    FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY
                ),
                "figure005_trigger_lumi_promotion_gate_rows": trigger_lumi_promotion_summary[
                    "gate_rows"
                ],
                "figure005_trigger_lumi_promotion_partial_or_source_rows": trigger_lumi_promotion_summary[
                    "partial_or_source_evidence_gate_rows"
                ],
                "figure005_trigger_lumi_promotion_blocked_rows": trigger_lumi_promotion_summary[
                    "blocked_promotion_gate_rows"
                ],
                "figure005_trigger_lumi_promotion_promoted_final_inputs": trigger_lumi_promotion_summary[
                    "promoted_final_input_rows"
                ],
                "figure005_trigger_lumi_promotion_runnable_brilcalc_rows": trigger_lumi_promotion_summary[
                    "runnable_brilcalc_rows"
                ],
            }
        )
    if signal_mc_manifest_decision_summary:
        summary.update(
            {
                "signal_mc_manifest_decision_summary": rel(
                    SIGNAL_MC_MANIFEST_DECISION_SUMMARY
                ),
                "signal_mc_manifest_decision_summary_sha256": sha256(
                    SIGNAL_MC_MANIFEST_DECISION_SUMMARY
                ),
                "signal_mc_manifest_required_slots": signal_mc_manifest_decision_summary[
                    "required_manifest_slots"
                ],
                "signal_mc_manifest_approved_slots": signal_mc_manifest_decision_summary[
                    "approved_final_manifest_slots"
                ],
                "signal_mc_manifest_generic_substitution_slots": signal_mc_manifest_decision_summary[
                    "generic_substitution_candidate_slots"
                ],
                "signal_mc_manifest_production_identity_blocked_slots": signal_mc_manifest_decision_summary[
                    "production_identity_blocked_slots"
                ],
                "signal_mc_manifest_contract_role_blocked_slots": signal_mc_manifest_decision_summary[
                    "contract_role_blocked_slots"
                ],
            }
        )
    if signal_mc_production_identity_summary:
        summary.update(
            {
                "signal_mc_production_identity_summary": rel(
                    SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY
                ),
                "signal_mc_production_identity_summary_sha256": sha256(
                    SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY
                ),
                "signal_mc_production_identity_audit_rows": signal_mc_production_identity_summary[
                    "audit_rows"
                ],
                "signal_mc_production_identity_large_like_rows": signal_mc_production_identity_summary[
                    "large_production_like_candidate_rows"
                ],
                "signal_mc_production_identity_official_reference_rows": signal_mc_production_identity_summary[
                    "official_filtered_reference_rows"
                ],
                "signal_mc_production_identity_large_vs_official_mismatch_rows": signal_mc_production_identity_summary[
                    "large_vs_official_mismatch_rows"
                ],
                "signal_mc_production_identity_generic_plus_identity_rows": signal_mc_production_identity_summary[
                    "generic_plus_production_identity_rows"
                ],
                "signal_mc_production_identity_pthat0_no_reference_rows": signal_mc_production_identity_summary[
                    "pthat0_no_official_reference_rows"
                ],
            }
        )
    if twiki_2024_official_mc_manifest_summary:
        summary.update(
            {
                "twiki_2024_official_mc_manifest_summary": rel(
                    TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY
                ),
                "twiki_2024_official_mc_manifest_summary_sha256": sha256(
                    TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY
                ),
                "twiki_2024_official_mc_rows": twiki_2024_official_mc_manifest_summary[
                    "twiki_2024_official_mc_rows"
                ],
                "twiki_2024_final_official_signal_mc_source_rows": (
                    twiki_2024_official_mc_manifest_summary[
                        "final_official_signal_mc_source_rows"
                    ]
                ),
                "twiki_2024_lxplus_validated_forest_source_rows": (
                    twiki_2024_official_mc_manifest_summary[
                        "lxplus_validated_forest_source_rows"
                    ]
                ),
                "twiki_2024_lxplus_forest_root_files_total": (
                    twiki_2024_official_mc_manifest_summary[
                        "lxplus_forest_root_files_total"
                    ]
                ),
                "twiki_2024_promoted_final_efficiency_rows": (
                    twiki_2024_official_mc_manifest_summary[
                        "promoted_final_efficiency_rows"
                    ]
                ),
                "twiki_2024_mc_source_promotion_status": (
                    twiki_2024_official_mc_manifest_summary["promotion_status"]
                ),
            }
        )
    return matrix_rows, summary_rows, summary


def build_dashboard(
    matrix_rows: list[dict[str, object]],
    summary_rows: list[dict[str, object]],
    summary: dict[str, object],
) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
    fig.suptitle("Final Correction-Stack Readiness for Figs. 056-057", fontsize=17, fontweight="bold")

    ingredient_labels = [group for group, _, _ in INGREDIENTS]
    state_value = {"ready": 2, "partial_evidence_not_promoted": 1, "missing_or_blocked": 0}
    matrix = np.array(
        [[state_value[str(row[f"{group}_state"])] for group in ingredient_labels] for row in matrix_rows],
        dtype=float,
    )
    ax = axes[0, 0]
    cmap = plt.matplotlib.colors.ListedColormap(["#c35d5d", "#d6a23a", "#3b7f5a"])
    norm = plt.matplotlib.colors.BoundaryNorm([-0.5, 0.5, 1.5, 2.5], cmap.N)
    ax.imshow(matrix, aspect="auto", cmap=cmap, norm=norm)
    ax.set_xticks(np.arange(len(ingredient_labels)))
    ax.set_xticklabels([label.replace("_", "\n") for label in ingredient_labels], fontsize=8)
    ax.set_yticks(np.arange(len(matrix_rows)))
    ax.set_yticklabels([str(index + 1) for index in range(len(matrix_rows))], fontsize=7)
    ax.set_title("Bin-by-ingredient preflight state")
    ax.tick_params(length=0)
    for y in range(matrix.shape[0]):
        for x in range(matrix.shape[1]):
            text = "P" if matrix[y, x] == 1 else ("R" if matrix[y, x] == 2 else "B")
            ax.text(x, y, text, ha="center", va="center", fontsize=6, color="white")
    ax.text(
        0.01,
        0.99,
        "Rows 1-18 follow the preflight bin order; bin labels are shown below.",
        transform=ax.transAxes,
        fontsize=8,
        va="top",
        bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "#cccccc"},
    )

    ax = axes[0, 1]
    groups = [row["ingredient_group"] for row in summary_rows if row["ingredient_group"] != "cross_section"]
    blocked_counts = [int(row["blocked_bin_rows"]) for row in summary_rows if row["ingredient_group"] != "cross_section"]
    partial_counts = [int(row["partial_evidence_bin_rows"]) for row in summary_rows if row["ingredient_group"] != "cross_section"]
    x = np.arange(len(groups))
    ax.bar(x, blocked_counts, color="#c35d5d", label="missing/blocked")
    ax.bar(x, partial_counts, bottom=blocked_counts, color="#d6a23a", label="partial evidence")
    ax.set_xticks(x)
    ax.set_xticklabels([group.replace("_", "\n") for group in groups], rotation=25, ha="right", fontsize=8)
    ax.set_ylim(0, len(matrix_rows) + 2)
    ax.set_ylabel("final-bin rows")
    ax.set_title("Blocked and partial correction ingredients")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(fontsize=8)
    for i, value in enumerate(blocked_counts):
        if value:
            ax.text(i, value + 0.25, str(value), ha="center", fontsize=8)

    ax = axes[1, 0]
    labels = [compact_bin_label(row, multiline=False) for row in matrix_rows]
    missing_counts = [int(row["missing_required_field_count"]) for row in matrix_rows]
    colors = ["#6b5aa6" if row["topology"] == "Xn0n" else "#4f8a8b" for row in matrix_rows]
    ax.bar(np.arange(len(labels)), missing_counts, color=colors)
    ax.set_xticks(np.arange(len(labels)))
    ax.set_xticklabels(labels, rotation=75, ha="right", fontsize=6)
    ax.set_ylabel("missing required numeric/provenance fields")
    ax.set_title("Strict calculator preflight blockers")
    ax.grid(True, axis="y", alpha=0.25)
    ax.text(
        0.02,
        0.94,
        "purple: Xn0n/gammaN\nteal: 0nXn/Ngamma",
        transform=ax.transAxes,
        fontsize=8,
        va="top",
        bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "#cccccc"},
    )

    ax = axes[1, 1]
    compute_allowed = bool(summary["all_ready"])
    final_table_written = compute_allowed and FINAL_CROSS_SECTIONS_CSV.exists()
    gate_labels = ["ready bins", "blocked bins", "final table", "compute allowed"]
    gate_values = [
        summary["ready_bins"],
        summary["blocked_bins"],
        len(matrix_rows) if final_table_written else 0,
        len(matrix_rows) if compute_allowed else 0,
    ]
    gate_colors = [
        "#3b7f5a",
        "#c35d5d",
        "#3b7f5a" if final_table_written else "#c35d5d",
        "#3b7f5a" if compute_allowed else "#c35d5d",
    ]
    ax.bar(gate_labels, gate_values, color=gate_colors)
    ax.set_ylim(0, len(matrix_rows) + 2)
    ax.set_title("Final result gate")
    ax.set_ylabel("bin rows or gate state")
    ax.grid(True, axis="y", alpha=0.25)
    for i, value in enumerate(gate_values):
        if i < 2:
            label = str(value)
        elif i == 2:
            label = "written" if final_table_written else "missing"
        else:
            label = "allowed" if compute_allowed else "blocked"
        ax.text(i, max(value, 0.4) + 0.25, label, ha="center", fontsize=9)

    fig.text(
        0.02,
        0.02,
        (
            f"{summary['blocked_bins']}/{summary['total_bins']} final bins fail strict preflight; "
            f"{summary['partial_evidence_cells']} cells have diagnostic/contract evidence but are not promoted. "
            "This dashboard audits readiness; the corrected cross-section table is written separately."
        ),
        fontsize=9,
        color="#222222",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(PLOT_PNG, dpi=180, facecolor="white", edgecolor="white", transparent=False)
    plt.close(fig)
    with Image.open(PLOT_PNG) as image:
        image.convert("RGB").save(PLOT_PNG)


def main() -> None:
    matrix_rows, summary_rows, summary = build_audits()
    write_csv(MATRIX_CSV, MATRIX_COLUMNS, matrix_rows)
    write_csv(BLOCKER_SUMMARY_CSV, BLOCKER_SUMMARY_COLUMNS, summary_rows)
    build_dashboard(matrix_rows, summary_rows, summary)
    with SUMMARY_JSON.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
