#!/usr/bin/env python3
"""Build final interpretation-sidecar readiness and symmetry diagnostics.

This package is deliberately downstream of the strict correction-stack calculator.
It does not change any correction input. It records what interpretation material can
be shown from the promoted cross-section table and which sidecars remain blocked as
final physics claims.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np


NOTE_DIR = WORKDIR / "output" / "analysis_note"
DERIVED_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15" / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_076_078"

FINAL_XSEC = NOTE_DIR / "final_cross_sections.csv"
FINAL_XSEC_SUMMARY = NOTE_DIR / "final_cross_sections_summary.json"
CORRECTION_STACK_SUMMARY = NOTE_DIR / "final_correction_stack_readiness_summary.json"
HYDJET_READINESS_SUMMARY = DERIVED_DIR / "figure019_hydjet_contamination_readiness_summary.json"
HYDJET_PROMOTION_SUMMARY = NOTE_DIR / "final_hydjet_contamination_promotion_summary.json"
HF_THRESHOLD_SUMMARY = NOTE_DIR / "hf_threshold_scan_coverage_summary.json"
HF_THRESHOLD_FIXED_SUMMARY = NOTE_DIR / "hf_threshold_fixed_correction_summary.json"
HF_THRESHOLD_PROMOTION_SUMMARY = NOTE_DIR / "final_hf_threshold_systematic_summary.json"
THEORY_COMPARISON_SUMMARY = NOTE_DIR / "final_theory_comparison_summary.json"

OUT_AUDIT = NOTE_DIR / "final_interpretation_sidecar_audit.csv"
OUT_SYMMETRY = NOTE_DIR / "final_symmetry_ratio_diagnostic.csv"
OUT_NOTE_TABLE = NOTE_DIR / "final_interpretation_sidecar_note_table.csv"
OUT_SUMMARY = NOTE_DIR / "final_interpretation_sidecar_summary.json"
OUT_DASHBOARD = PLOT_DIR / "final_interpretation_sidecar_dashboard.png"
OUT_SYMMETRY_PLOT = PLOT_DIR / "final_symmetry_ratio_diagnostic.png"

PROMOTION_STATUS = "interpretation_sidecars_frozen_with_symmetry_diagnostic_not_final_claim"
SYMMETRY_POLICY = "policy:symmetry_ratio_diagnostic_only_zero_sparse_bins_not_final_claim"

AUDIT_COLUMNS = [
    "sidecar",
    "role",
    "current_evidence",
    "evidence_status",
    "value",
    "unit",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

SYMMETRY_COLUMNS = [
    "pair_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "gammaN_y_min",
    "gammaN_y_max",
    "Ngamma_reflected_y_min",
    "Ngamma_reflected_y_max",
    "gammaN_bin_id",
    "Ngamma_bin_id",
    "gammaN_xsec_nb_per_GeV",
    "Ngamma_reflected_xsec_nb_per_GeV",
    "ratio_Ngamma_reflected_over_gammaN",
    "ratio_stat_unc",
    "ratio_syst_unc",
    "ratio_total_unc",
    "difference_nb_per_GeV",
    "difference_total_sigma",
    "ratio_status",
    "policy_marker",
]

NOTE_TABLE_COLUMNS = [
    "interpretation_item",
    "status",
    "usable_rows",
    "blocked_rows",
    "reviewer_meaning",
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    with path.open() as handle:
        return json.load(handle)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def hydjet_promoted(summary: dict[str, Any]) -> bool:
    status = str(summary.get("status", ""))
    promotion_status = str(summary.get("promotion_status", ""))
    return (
        status == "hydjet_hadronic_contamination_promoted_zero_central_upper_bound"
        or promotion_status.startswith("promoted_zero_central_upper_bound")
    )


def hf_threshold_promoted(summary: dict[str, Any]) -> bool:
    return (
        summary.get("promotion_status")
        == "promoted_hf_threshold_systematic_sidecar_an_total_override_covered"
    )


def hydjet_events_seen(summary: dict[str, Any]) -> int:
    event_loop = summary.get("hydjet_event_loop", {})
    return int(
        event_loop.get(
            "events_seen",
            summary.get("primary_probe_dataset_events", summary.get("hydjet_candidate_total_events", 0)),
        )
        or 0
    )


def hydjet_blocked_rows(summary: dict[str, Any]) -> int:
    if hydjet_promoted(summary):
        return 0
    return int(summary.get("blocked_final_gate_rows", 0) or 0)


def hydjet_current_evidence(summary: dict[str, Any]) -> str:
    outputs = summary.get("outputs", {})
    evidence = outputs.get("summary_json", "")
    if hydjet_promoted(summary):
        audit = outputs.get("audit_csv", "")
        note_table = outputs.get("note_table_csv", "")
        return "; ".join(item for item in [evidence, audit, note_table] if item)
    return evidence


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def as_float(row: dict[str, str], key: str) -> float:
    value = row.get(key, "").strip()
    if value == "":
        return math.nan
    return float(value)


def fmt_range(low: float, high: float) -> str:
    return f"{low:g}_{high:g}".replace("-", "neg").replace(".", "p")


def row_key(row: dict[str, str]) -> tuple[str, float, float, float, float]:
    return (
        row["photon_direction_label"],
        as_float(row, "pt_min_GeV"),
        as_float(row, "pt_max_GeV"),
        as_float(row, "y_min"),
        as_float(row, "y_max"),
    )


def reflected_key(row: dict[str, str]) -> tuple[str, float, float, float, float]:
    return (
        "Ngamma",
        as_float(row, "pt_min_GeV"),
        as_float(row, "pt_max_GeV"),
        -as_float(row, "y_max"),
        -as_float(row, "y_min"),
    )


def ratio_uncertainty(
    numerator: float,
    denominator: float,
    numerator_unc: float,
    denominator_unc: float,
) -> float:
    if numerator <= 0.0 or denominator <= 0.0:
        return math.nan
    ratio = numerator / denominator
    rel2 = (numerator_unc / numerator) ** 2 + (denominator_unc / denominator) ** 2
    return ratio * math.sqrt(rel2)


def build_symmetry_rows(final_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    by_key = {row_key(row): row for row in final_rows}
    gamma_rows = [
        row
        for row in final_rows
        if row["photon_direction_label"] == "gammaN"
    ]
    gamma_rows.sort(
        key=lambda row: (
            as_float(row, "pt_min_GeV"),
            as_float(row, "pt_max_GeV"),
            as_float(row, "y_min"),
            as_float(row, "y_max"),
        )
    )

    out: list[dict[str, Any]] = []
    for gamma in gamma_rows:
        target = by_key.get(reflected_key(gamma))
        pt_min = as_float(gamma, "pt_min_GeV")
        pt_max = as_float(gamma, "pt_max_GeV")
        gy_min = as_float(gamma, "y_min")
        gy_max = as_float(gamma, "y_max")
        pair_id = f"pt{fmt_range(pt_min, pt_max)}_gammaN_y{fmt_range(gy_min, gy_max)}"

        if target is None:
            out.append(
                {
                    "pair_id": pair_id,
                    "pt_min_GeV": pt_min,
                    "pt_max_GeV": pt_max,
                    "gammaN_y_min": gy_min,
                    "gammaN_y_max": gy_max,
                    "Ngamma_reflected_y_min": -gy_max,
                    "Ngamma_reflected_y_max": -gy_min,
                    "gammaN_bin_id": gamma["bin_id"],
                    "Ngamma_bin_id": "",
                    "ratio_status": "blocked_missing_reflected_Ngamma_bin",
                    "policy_marker": SYMMETRY_POLICY,
                }
            )
            continue

        gamma_xsec = as_float(gamma, "d2sigma_dpTdy_nb_per_GeV")
        ngamma_xsec = as_float(target, "d2sigma_dpTdy_nb_per_GeV")
        gamma_stat = as_float(gamma, "stat_unc_nb_per_GeV")
        ngamma_stat = as_float(target, "stat_unc_nb_per_GeV")
        gamma_syst = as_float(gamma, "syst_unc_nb_per_GeV")
        ngamma_syst = as_float(target, "syst_unc_nb_per_GeV")
        gamma_total = as_float(gamma, "total_unc_nb_per_GeV")
        ngamma_total = as_float(target, "total_unc_nb_per_GeV")

        ratio = math.nan
        ratio_stat = math.nan
        ratio_syst = math.nan
        ratio_total = math.nan
        difference = ngamma_xsec - gamma_xsec
        difference_total_sigma = math.nan
        if gamma_xsec > 0.0 and ngamma_xsec > 0.0:
            ratio = ngamma_xsec / gamma_xsec
            ratio_stat = ratio_uncertainty(ngamma_xsec, gamma_xsec, ngamma_stat, gamma_stat)
            ratio_syst = ratio_uncertainty(ngamma_xsec, gamma_xsec, ngamma_syst, gamma_syst)
            ratio_total = ratio_uncertainty(ngamma_xsec, gamma_xsec, ngamma_total, gamma_total)
            denom = math.sqrt(gamma_total**2 + ngamma_total**2)
            if denom > 0:
                difference_total_sigma = difference / denom
            status = "diagnostic_ratio_ready_both_positive"
        elif gamma_xsec == 0.0 and ngamma_xsec == 0.0:
            status = "diagnostic_blocked_both_central_values_zero"
        elif gamma_xsec == 0.0:
            status = "diagnostic_blocked_gammaN_central_value_zero"
        else:
            status = "diagnostic_blocked_Ngamma_reflected_central_value_zero"

        out.append(
            {
                "pair_id": pair_id,
                "pt_min_GeV": pt_min,
                "pt_max_GeV": pt_max,
                "gammaN_y_min": gy_min,
                "gammaN_y_max": gy_max,
                "Ngamma_reflected_y_min": as_float(target, "y_min"),
                "Ngamma_reflected_y_max": as_float(target, "y_max"),
                "gammaN_bin_id": gamma["bin_id"],
                "Ngamma_bin_id": target["bin_id"],
                "gammaN_xsec_nb_per_GeV": gamma_xsec,
                "Ngamma_reflected_xsec_nb_per_GeV": ngamma_xsec,
                "ratio_Ngamma_reflected_over_gammaN": ratio if not math.isnan(ratio) else "",
                "ratio_stat_unc": ratio_stat if not math.isnan(ratio_stat) else "",
                "ratio_syst_unc": ratio_syst if not math.isnan(ratio_syst) else "",
                "ratio_total_unc": ratio_total if not math.isnan(ratio_total) else "",
                "difference_nb_per_GeV": difference,
                "difference_total_sigma": (
                    difference_total_sigma if not math.isnan(difference_total_sigma) else ""
                ),
                "ratio_status": status,
                "policy_marker": SYMMETRY_POLICY,
            }
        )
    return out


def build_audit_rows(
    final_xsec_summary: dict[str, Any],
    correction_stack_summary: dict[str, Any],
    hydjet_summary: dict[str, Any],
    hf_summary: dict[str, Any],
    hf_fixed_summary: dict[str, Any],
    hf_promoted_summary: dict[str, Any],
    theory_summary: dict[str, Any],
    symmetry_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    ratio_ready = sum(
        1 for row in symmetry_rows if row["ratio_status"] == "diagnostic_ratio_ready_both_positive"
    )
    zero_or_blocked = len(symmetry_rows) - ratio_ready
    theory_ratio_ready = int(theory_summary.get("ratio_ready_bins", 0) or 0)
    theory_ready = int(theory_summary.get("theory_ready_bins", 0) or 0)
    theory_final_bins = int(theory_summary.get("final_bins", 0) or 0)
    theory_digitized_ready = (
        theory_final_bins > 0
        and theory_ready == theory_final_bins
        and theory_ratio_ready == theory_final_bins
        and "digitized" in str(theory_summary.get("promotion_status", ""))
    )
    theory_evidence_status = (
        "digitized_reference_theory_and_ratio_slots_ready"
        if theory_digitized_ready
        else "data_slots_ready_theory_values_missing"
    )
    theory_next_action = (
        "Decide whether the source-AN Fig. 64 digitized reference is acceptable, "
        "or attach original non-digitized FONLL/CGC tables if reviewers require "
        "that provenance."
        if theory_digitized_ready
        else (
            "Attach frozen FONLL/CGC prediction tables and theory-side EMD "
            "no-breakup probabilities, then fill the ratio slots."
        )
    )
    hf_proxy_ready = hf_fixed_summary.get("status") == "hf_threshold_fixed_correction_proxy_written"
    hf_evidence = (
        f"{rel(HF_THRESHOLD_SUMMARY)}; {rel(HF_THRESHOLD_FIXED_SUMMARY)}"
        if hf_proxy_ready
        else f"{rel(HF_THRESHOLD_SUMMARY)}; {hf_summary.get('dashboard_png', '')}"
    )
    hf_evidence_status = (
        "fixed_correction_proxy_ready_final_threshold_systematic_missing"
        if hf_proxy_ready
        else "plus_and_mirror_minus_raw_scans_ready_corrected_propagation_missing"
    )
    hf_value = (
        f"{hf_fixed_summary.get('scan_rows', 0)} scan rows; "
        f"{hf_fixed_summary.get('envelope_rows', 0)} envelopes"
        if hf_proxy_ready
        else (
            f"{hf_summary.get('raw_scan_rows', 0)}+"
            f"{hf_summary.get('ngamma_hfminus_raw_scan_rows', 0)}"
        )
    )
    hf_unit = "proxy rows" if hf_proxy_ready else "raw scan rows"
    hf_promotion = (
        hf_fixed_summary.get("promotion_status", "")
        if hf_proxy_ready
        else hf_summary.get("promotion_status", "")
    )
    hf_blocking_gap = (
        "; ".join(hf_fixed_summary.get("remaining_blockers", []))
        if hf_proxy_ready
        else "; ".join(hf_summary.get("remaining_blockers", []))
    )
    hf_next_action = (
        "Replace the fixed-correction proxy with threshold-dependent efficiencies, "
        "trigger/lumi, prompt/EMD propagation, and final raw-yield refits."
        if hf_proxy_ready
        else (
            "Propagate each threshold point through the final correction ingredients "
            "and rerun the systematic refit/assignment."
        )
    )
    hf_is_promoted = hf_threshold_promoted(hf_promoted_summary)
    if hf_is_promoted:
        hf_outputs = hf_promoted_summary.get("outputs", {})
        hf_evidence = "; ".join(
            item
            for item in [
                hf_outputs.get("summary_json", rel(HF_THRESHOLD_PROMOTION_SUMMARY)),
                hf_outputs.get("audit_csv", ""),
                hf_outputs.get("note_table_csv", ""),
                hf_outputs.get("dashboard_png", ""),
            ]
            if item
        )
        hf_evidence_status = "threshold_scan_propagated_an_total_covered_promoted"
        accepted_nonzero = hf_promoted_summary.get(
            "accepted_nonzero_final_bins",
            hf_promoted_summary.get("covered_nonzero_final_bins", 0),
        )
        policy_override = hf_promoted_summary.get("policy_override_nonzero_bins", 0)
        hf_value = (
            f"{hf_promoted_summary.get('scan_rows', 0)} scan rows; "
            f"{accepted_nonzero}/"
            f"{hf_promoted_summary.get('nonzero_final_bins', 0)} nonzero bins accepted; "
            f"{policy_override} policy override"
        )
        hf_unit = "final systematic sidecar"
        hf_promotion = hf_promoted_summary.get("promotion_status", "")
        hf_blocking_gap = (
            "No HF-threshold blocker remains under the accepted AN-total systematic "
            "override; zero-central sparse-bin diagnostics are tracked separately."
        )
        hf_next_action = (
            "Document the AN-total-covered HF-threshold sidecar; run fully independent "
            "threshold-dependent workspaces only if reviewers reject the accepted policy."
        )
    hydjet_is_promoted = hydjet_promoted(hydjet_summary)
    hydjet_loop = hydjet_summary.get("hydjet_event_loop", {})
    hydjet_evidence_status = (
        "full_event_loop_harvested_zero_central_upper_bound_promoted"
        if hydjet_is_promoted
        else "source_readout_ready_full_cutflow_missing"
    )
    hydjet_value = (
        (
            f"{hydjet_loop.get('events_seen', 0)} events; "
            f"{hydjet_loop.get('ready_chunks', 0)}/{hydjet_loop.get('expected_chunks', 0)} chunks"
        )
        if hydjet_is_promoted
        else hydjet_summary.get("hydjet_candidate_total_events", "")
    )
    hydjet_unit = "event-loop coverage" if hydjet_is_promoted else "candidate events"
    hydjet_blocking_gap = (
        "No central-correction blocker remains; exact subtractive HYDJET correction "
        "is intentionally not promoted by the adopted zero-central upper-bound policy."
        if hydjet_is_promoted
        else "; ".join(hydjet_summary.get("remaining_blockers", []))
    )
    hydjet_next_action = (
        "Document the zero-central upper-bound nuisance in the AN and keep it separate "
        "from the strict calculator uncertainty to avoid double counting."
        if hydjet_is_promoted
        else (
            "Freeze the accepted HYDJET file manifest and run the full weighted event "
            "selection plus D0-contamination normalization."
        )
    )
    return [
        {
            "sidecar": "final_cross_section_table",
            "role": "interpretation_input",
            "current_evidence": f"{rel(FINAL_XSEC)}; {rel(FINAL_XSEC_SUMMARY)}",
            "evidence_status": "present_promoted_correction_stack_output",
            "value": final_xsec_summary.get("rows", ""),
            "unit": "final bins",
            "promotion_status": "promoted_data_table_for_interpretation_inputs",
            "blocking_gap": (
                "No calculator-input gap remains; interpretation caveats are tracked "
                "in the other sidecars."
            ),
            "next_action": "Use as the data source for symmetry and theory-comparison slots.",
        },
        {
            "sidecar": "reflected_topology_symmetry_ratio",
            "role": "diagnostic_interpretation_check",
            "current_evidence": f"{rel(FINAL_XSEC)}; {rel(OUT_SYMMETRY)}",
            "evidence_status": "present_partial_nonzero_ratio_diagnostic",
            "value": f"{ratio_ready}/{len(symmetry_rows)}",
            "unit": "usable reflected pairs",
            "promotion_status": "diagnostic_only_not_final_symmetry_claim",
            "blocking_gap": (
                f"{zero_or_blocked} reflected pairs include a zero central sparse-bin value "
                "or otherwise cannot support a stable ratio."
            ),
            "next_action": (
                "Use the diagnostic to guide review, but require an accepted sparse-bin "
                "treatment before quoting final symmetry ratios."
            ),
        },
        {
            "sidecar": "hydjet_hadronic_contamination",
            "role": "background_interpretation_systematic",
            "current_evidence": hydjet_current_evidence(hydjet_summary),
            "evidence_status": hydjet_evidence_status,
            "value": hydjet_value,
            "unit": hydjet_unit,
            "promotion_status": hydjet_summary.get("promotion_status", ""),
            "blocking_gap": hydjet_blocking_gap,
            "next_action": hydjet_next_action,
        },
        {
            "sidecar": "hf_threshold_propagation",
            "role": "selection_systematic",
            "current_evidence": hf_evidence,
            "evidence_status": hf_evidence_status,
            "value": hf_value,
            "unit": hf_unit,
            "promotion_status": hf_promotion,
            "blocking_gap": hf_blocking_gap,
            "next_action": hf_next_action,
        },
        {
            "sidecar": "theory_data_comparison",
            "role": "theory_interpretation",
            "current_evidence": f"{rel(THEORY_COMPARISON_SUMMARY)}",
            "evidence_status": theory_evidence_status,
            "value": (
                f"{theory_summary.get('data_ready_bins', 0)}/"
                f"{theory_summary.get('final_bins', 0)} data; "
                f"{theory_summary.get('ratio_ready_bins', 0)} ratios"
            ),
            "unit": "bins",
            "promotion_status": theory_summary.get("promotion_status", ""),
            "blocking_gap": "; ".join(theory_summary.get("required_next_inputs", [])),
            "next_action": theory_next_action,
        },
        {
            "sidecar": "strict_correction_stack",
            "role": "calculator_readiness_context",
            "current_evidence": rel(CORRECTION_STACK_SUMMARY),
            "evidence_status": "closed_for_calculator",
            "value": correction_stack_summary.get("ready_bins", ""),
            "unit": "ready bins",
            "promotion_status": correction_stack_summary.get("promotion_status", ""),
            "blocking_gap": "None for the strict calculator; remaining gaps are interpretation sidecars.",
            "next_action": "Keep separate from the interpretation caveat tracker.",
        },
    ]


def build_note_table(audit_rows: list[dict[str, Any]], symmetry_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ratio_ready = sum(
        1 for row in symmetry_rows if row["ratio_status"] == "diagnostic_ratio_ready_both_positive"
    )
    theory_row = next(row for row in audit_rows if row["sidecar"] == "theory_data_comparison")
    theory_digitized_ready = "digitized_reference" in theory_row["evidence_status"]
    hf_row = next(row for row in audit_rows if row["sidecar"] == "hf_threshold_propagation")
    hf_proxy_ready = "fixed_correction_proxy" in hf_row["evidence_status"]
    hf_is_promoted = "an_total_covered_promoted" in hf_row["evidence_status"]
    hydjet_row = next(row for row in audit_rows if row["sidecar"] == "hydjet_hadronic_contamination")
    hydjet_is_promoted = "zero_central_upper_bound_promoted" in hydjet_row["evidence_status"]
    hf_note_row = (
        {
            "interpretation_item": "HF-threshold propagation",
            "status": "AN-total covered sidecar",
            "usable_rows": "162 scan rows; 18 audited bins",
            "blocked_rows": "0 nonzero final bins",
            "reviewer_meaning": (
                "HF-plus and HF-minus threshold scans are propagated through the promoted "
                "final correction inputs; nonzero final bins are either directly covered "
                "by the AN-total systematic or retained under the accepted AN-total "
                "override policy, with sparse diagnostics kept separate."
            ),
        }
        if hf_is_promoted
        else
        {
            "interpretation_item": "HF-threshold propagation",
            "status": "fixed-correction proxy ready",
            "usable_rows": "162 scan rows; 18 envelopes",
            "blocked_rows": "full threshold-dependent propagation",
            "reviewer_meaning": (
                "Both HF sides have fixed-correction threshold-sensitivity envelopes; "
                "final threshold-dependent efficiency, trigger/lumi, prompt/EMD, and refit propagation is still missing."
            ),
        }
        if hf_proxy_ready
        else {
            "interpretation_item": "HF-threshold propagation",
            "status": "raw scans ready",
            "usable_rows": "162 raw scan rows",
            "blocked_rows": "corrected propagation",
            "reviewer_meaning": "Both HF sides have raw scans; no final corrected threshold systematic is assigned.",
        }
    )
    hydjet_note_row = (
        {
            "interpretation_item": "HYDJET hadronic contamination",
            "status": "zero-central upper-bound nuisance",
            "usable_rows": "161/161 event-loop chunks",
            "blocked_rows": "0 final gates",
            "reviewer_meaning": (
                "Full accepted HYDJET event loop is harvested; no central subtraction "
                "or extra calculator uncertainty is applied because the source-AN "
                "estimate is retained as a negligible upper-bound nuisance."
            ),
        }
        if hydjet_is_promoted
        else {
            "interpretation_item": "HYDJET hadronic contamination",
            "status": "source/readout ready",
            "usable_rows": "4 readiness gates",
            "blocked_rows": "4 final gates",
            "reviewer_meaning": "Candidate samples and GenHI readout exist; full weighted contamination correction is missing.",
        }
    )
    theory_note_row = (
        {
            "interpretation_item": "Theory comparison",
            "status": "digitized reference ratios ready",
            "usable_rows": "18 data rows; 18 ratios",
            "blocked_rows": "original non-digitized tables optional",
            "reviewer_meaning": (
                "Source-AN Fig. 64 digitized EPPS21 fills the nominal ratios; "
                "original FONLL/CGC tables remain preferred provenance if reviewers require them."
            ),
        }
        if theory_digitized_ready
        else {
            "interpretation_item": "Theory comparison",
            "status": "data slots ready",
            "usable_rows": "18 data rows",
            "blocked_rows": "18 theory/ratio slots",
            "reviewer_meaning": "Frozen FONLL/CGC tables are still required for ratios.",
        }
    )
    return [
        {
            "interpretation_item": "Correction-stack data table",
            "status": "promoted",
            "usable_rows": "18",
            "blocked_rows": "0",
            "reviewer_meaning": "Final data table is available for downstream interpretation inputs.",
        },
        {
            "interpretation_item": "Reflected topology symmetry",
            "status": "diagnostic only",
            "usable_rows": str(ratio_ready),
            "blocked_rows": str(len(symmetry_rows) - ratio_ready),
            "reviewer_meaning": "Only nonzero reflected pairs have ratios; zero sparse bins block a final symmetry claim.",
        },
        hydjet_note_row,
        hf_note_row,
        theory_note_row,
    ]


def make_symmetry_plot(rows: list[dict[str, Any]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    ready = [row for row in rows if row["ratio_status"] == "diagnostic_ratio_ready_both_positive"]
    blocked = [row for row in rows if row["ratio_status"] != "diagnostic_ratio_ready_both_positive"]

    fig, ax = plt.subplots(figsize=(12, 5.5))
    fig.patch.set_facecolor("white")
    ax.axhline(1.0, color="#2b2b2b", linewidth=1.1, linestyle="--", alpha=0.75)

    labels: list[str] = []
    x_values: list[int] = []
    ratio_values: list[float] = []
    ratio_errors: list[float] = []
    for i, row in enumerate(ready):
        labels.append(
            f"{row['pt_min_GeV']:g}-{row['pt_max_GeV']:g}\n"
            f"y {row['gammaN_y_min']:g}..{row['gammaN_y_max']:g}"
        )
        x_values.append(i)
        ratio_values.append(float(row["ratio_Ngamma_reflected_over_gammaN"]))
        ratio_errors.append(float(row["ratio_total_unc"]))

    if ready:
        ax.errorbar(
            x_values,
            ratio_values,
            yerr=ratio_errors,
            fmt="o",
            color="#2f7d63",
            ecolor="#8aa79b",
            capsize=4,
            markersize=8,
            label="both central values positive",
        )
    ax.set_xticks(x_values)
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel(r"$\sigma_{0nXn,N\gamma}(-y) / \sigma_{Xn0n,\gamma N}(y)$")
    ax.set_title("Final Reflected-Topology Symmetry Diagnostic")
    ax.grid(True, axis="y", alpha=0.25)
    if ratio_values:
        ymax = max(v + e for v, e in zip(ratio_values, ratio_errors) if math.isfinite(e))
        ax.set_ylim(0, min(max(2.5, ymax * 1.15), 10.0))
    ax.text(
        0.01,
        0.02,
        f"{len(ready)}/{len(rows)} reflected pairs have nonzero central values; "
        f"{len(blocked)} pairs remain zero/sparse. Diagnostic only.",
        transform=ax.transAxes,
        fontsize=9,
        color="#3a3a3a",
        va="bottom",
    )
    fig.tight_layout()
    fig.savefig(OUT_SYMMETRY_PLOT, dpi=180)
    plt.close(fig)


def make_dashboard(audit_rows: list[dict[str, Any]], symmetry_rows: list[dict[str, Any]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(16.0, 10.0))
    fig.patch.set_facecolor("white")

    names = [
        "Xsec\nstack",
        "Sym.\nratio",
        "HYDJET\ncontam.",
        "HF\nthreshold",
        "Theory\nratios",
    ]
    rows_by_sidecar = {
        row["sidecar"]: row for row in audit_rows
    }
    hydjet_row = rows_by_sidecar["hydjet_hadronic_contamination"]
    hydjet_is_promoted = "zero_central_upper_bound_promoted" in hydjet_row["evidence_status"]
    score_map = {
        "final_cross_section_table": 1.0,
        "reflected_topology_symmetry_ratio": 0.45,
        "hydjet_hadronic_contamination": 0.35,
        "hf_threshold_propagation": 0.45,
        "theory_data_comparison": 0.25,
    }
    theory_row = next(row for row in audit_rows if row["sidecar"] == "theory_data_comparison")
    theory_digitized_ready = "digitized_reference" in theory_row["evidence_status"]
    hf_row = next(row for row in audit_rows if row["sidecar"] == "hf_threshold_propagation")
    hf_proxy_ready = "fixed_correction_proxy" in hf_row["evidence_status"]
    hf_is_promoted = "an_total_covered_promoted" in hf_row["evidence_status"]
    if theory_digitized_ready:
        score_map["theory_data_comparison"] = 0.75
    if hf_is_promoted:
        score_map["hf_threshold_propagation"] = 0.85
    elif hf_proxy_ready:
        score_map["hf_threshold_propagation"] = 0.65
    if hydjet_is_promoted:
        score_map["hydjet_hadronic_contamination"] = 0.8
    colors = [
        "#2f7d63",
        "#c49a34",
        "#2f7d63" if hydjet_is_promoted else "#c46b45",
        "#2f7d63" if (hf_is_promoted or hf_proxy_ready) else "#c49a34",
        "#2f7d63" if theory_digitized_ready else "#b85f63",
    ]
    scores = [score_map[row["sidecar"]] for row in audit_rows[:5]]
    ax = axes[0, 0]
    ax.bar(names, scores, color=colors, edgecolor="#333333", linewidth=0.5)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("readiness score")
    ax.set_title("Sidecar Status")
    ax.grid(True, axis="y", alpha=0.2)
    ax.tick_params(axis="x", labelsize=8)
    for idx, value in enumerate(scores):
        ax.text(idx, value + 0.03, f"{value:.2f}", ha="center", fontsize=8)

    ax = axes[0, 1]
    ready = sum(
        1 for row in symmetry_rows if row["ratio_status"] == "diagnostic_ratio_ready_both_positive"
    )
    blocked = len(symmetry_rows) - ready
    ax.bar(["ready\nratio pairs", "zero/sparse\npairs"], [ready, blocked], color=["#2f7d63", "#b85f63"])
    ax.set_ylim(0, max(len(symmetry_rows), 1) + 1)
    ax.set_title("Reflected Pairs")
    ax.set_ylabel("pair count")
    for idx, value in enumerate([ready, blocked]):
        ax.text(idx, value + 0.15, str(value), ha="center", fontsize=10)

    ax = axes[1, 0]
    blocker_labels = [
        "HYDJET gates",
        "HF blockers",
        "Theory caveat",
        "Symmetry zero",
    ]
    blocker_counts = [
        0 if hydjet_is_promoted else 4,
        0 if hf_is_promoted else (3 if hf_proxy_ready else 4),
        0 if theory_digitized_ready else 5,
        blocked,
    ]
    ax.barh(blocker_labels, blocker_counts, color=["#b85f63", "#c46b45", "#b85f63", "#c49a34"])
    ax.set_xlabel("open requirements")
    ax.set_title("Remaining Interpretation Caveats")
    ax.grid(True, axis="x", alpha=0.2)
    for idx, value in enumerate(blocker_counts):
        label_x = value + 0.05 if value > 0 else 0.25
        ax.text(label_x, idx, str(value), va="center", fontsize=9)

    ax = axes[1, 1]
    ax.axis("off")
    text_lines = [
        "Package result",
        f"- correction stack: {rows_by_sidecar['strict_correction_stack']['value']} ready bins",
        f"- reflected pairs: {ready}/{len(symmetry_rows)} diagnostic",
        (
            "- HYDJET: zero-central upper bound promoted"
            if hydjet_is_promoted
            else "- HYDJET: source/readout ready"
        ),
        (
            "- HF threshold: AN-total sidecar promoted"
            if hf_is_promoted
            else (
                "- HF threshold: fixed proxy ready"
                if hf_proxy_ready
                else "- HF threshold: raw scans ready"
            )
        ),
        (
            "  no extra calculator term"
            if hf_is_promoted
            else ("  promotion sidecar absent" if hf_proxy_ready else "  systematic sidecar absent")
        ),
        (
            "- theory: digitized Fig. 64 ratios ready"
            if theory_digitized_ready
            else "- theory: data slots ready, prediction values missing"
        ),
        "",
        "policy: diagnostics only",
    ]
    ax.text(
        0.02,
        0.98,
        "\n".join(text_lines),
        va="top",
        ha="left",
        fontsize=9.2,
        family="DejaVu Sans Mono",
        color="#202020",
    )

    fig.suptitle("Final Interpretation-Sidecar Freeze Package", fontsize=15, fontweight="bold")
    fig.subplots_adjust(left=0.08, right=0.96, bottom=0.10, top=0.90, wspace=0.35, hspace=0.42)
    fig.savefig(OUT_DASHBOARD, dpi=180, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


def main() -> None:
    final_rows = read_csv(FINAL_XSEC)
    final_xsec_summary = read_json(FINAL_XSEC_SUMMARY)
    correction_stack_summary = read_json(CORRECTION_STACK_SUMMARY)
    hydjet_summary_path = (
        HYDJET_PROMOTION_SUMMARY if HYDJET_PROMOTION_SUMMARY.exists() else HYDJET_READINESS_SUMMARY
    )
    hydjet_summary = read_json(hydjet_summary_path)
    hf_summary = read_json(HF_THRESHOLD_SUMMARY)
    hf_fixed_summary = read_json(HF_THRESHOLD_FIXED_SUMMARY) if HF_THRESHOLD_FIXED_SUMMARY.exists() else {}
    hf_promoted_summary = (
        read_json(HF_THRESHOLD_PROMOTION_SUMMARY) if HF_THRESHOLD_PROMOTION_SUMMARY.exists() else {}
    )
    theory_summary = read_json(THEORY_COMPARISON_SUMMARY)

    symmetry_rows = build_symmetry_rows(final_rows)
    audit_rows = build_audit_rows(
        final_xsec_summary,
        correction_stack_summary,
        hydjet_summary,
        hf_summary,
        hf_fixed_summary,
        hf_promoted_summary,
        theory_summary,
        symmetry_rows,
    )
    note_rows = build_note_table(audit_rows, symmetry_rows)

    write_csv(OUT_SYMMETRY, SYMMETRY_COLUMNS, symmetry_rows)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)
    write_csv(OUT_NOTE_TABLE, NOTE_TABLE_COLUMNS, note_rows)
    make_symmetry_plot(symmetry_rows)
    make_dashboard(audit_rows, symmetry_rows)

    ratio_ready = sum(
        1 for row in symmetry_rows if row["ratio_status"] == "diagnostic_ratio_ready_both_positive"
    )
    hydjet_is_promoted = hydjet_promoted(hydjet_summary)
    hydjet_loop = hydjet_summary.get("hydjet_event_loop", {})
    hydjet_bin_policy = hydjet_summary.get("bin_policy", {})
    hf_is_promoted = hf_threshold_promoted(hf_promoted_summary)
    summary = {
        "status": "final_interpretation_sidecar_package_written",
        "promotion_status": PROMOTION_STATUS,
        "symmetry_policy_marker": SYMMETRY_POLICY,
        "final_cross_section_rows": len(final_rows),
        "strict_correction_stack_ready_bins": correction_stack_summary.get("ready_bins", 0),
        "symmetry_pairs": len(symmetry_rows),
        "symmetry_ratio_ready_pairs": ratio_ready,
        "symmetry_zero_or_blocked_pairs": len(symmetry_rows) - ratio_ready,
        "hydjet_summary_path": rel(hydjet_summary_path),
        "hydjet_promotion_status": hydjet_summary.get("promotion_status", ""),
        "hydjet_event_loop_events": hydjet_events_seen(hydjet_summary),
        "hydjet_event_loop_ready_chunks": hydjet_loop.get("ready_chunks", 0),
        "hydjet_event_loop_expected_chunks": hydjet_loop.get("expected_chunks", 0),
        "hydjet_ncoll_le1_fraction": hydjet_loop.get("ncoll_le1_fraction", ""),
        "hydjet_b_ge15_fraction": hydjet_loop.get("b_ge15_fraction", ""),
        "hydjet_candidate_total_events": hydjet_events_seen(hydjet_summary),
        "hydjet_blocked_final_gate_rows": hydjet_blocked_rows(hydjet_summary),
        "hydjet_zero_central_upper_bound_promoted": hydjet_is_promoted,
        "hydjet_central_correction_factor": hydjet_summary.get("central_correction_factor", ""),
        "hydjet_central_raw_yield_subtraction": hydjet_summary.get("central_raw_yield_subtraction", ""),
        "hydjet_additional_calculator_rel_unc": hydjet_summary.get("additional_calculator_rel_unc", ""),
        "hydjet_max_upper_bound_over_raw_yield_stat_unc": hydjet_bin_policy.get(
            "max_upper_bound_over_raw_yield_stat_unc", ""
        ),
        "hf_threshold_raw_scan_rows": hf_summary.get("raw_scan_rows", 0),
        "hf_threshold_mirror_raw_scan_rows": hf_summary.get("ngamma_hfminus_raw_scan_rows", 0),
        "hf_threshold_remaining_blockers": (
            len(hf_promoted_summary.get("remaining_blockers", []))
            if hf_is_promoted
            else len(hf_summary.get("remaining_blockers", []))
        ),
        "hf_threshold_systematic_promoted": hf_is_promoted,
        "hf_threshold_promotion_status": hf_promoted_summary.get("promotion_status", ""),
        "hf_threshold_promoted_summary_path": (
            rel(HF_THRESHOLD_PROMOTION_SUMMARY) if hf_is_promoted else ""
        ),
        "hf_threshold_systematic_scan_rows": hf_promoted_summary.get("scan_rows", 0),
        "hf_threshold_systematic_audit_rows": hf_promoted_summary.get("audit_rows", 0),
        "hf_threshold_nonzero_final_bins": hf_promoted_summary.get("nonzero_final_bins", 0),
        "hf_threshold_covered_nonzero_final_bins": hf_promoted_summary.get(
            "covered_nonzero_final_bins", 0
        ),
        "hf_threshold_zero_central_sparse_bins": hf_promoted_summary.get(
            "zero_central_sparse_bins", 0
        ),
        "hf_threshold_review_needed_bins": hf_promoted_summary.get("review_needed_bins", 0),
        "hf_threshold_max_nonzero_envelope_rel": hf_promoted_summary.get(
            "max_nonzero_threshold_envelope_rel", ""
        ),
        "hf_threshold_fixed_correction_scan_rows": hf_fixed_summary.get("scan_rows", 0),
        "hf_threshold_fixed_correction_envelope_rows": hf_fixed_summary.get("envelope_rows", 0),
        "hf_threshold_fixed_correction_bins_with_nominal_proxy": hf_fixed_summary.get(
            "bins_with_nominal_proxy", 0
        ),
        "hf_threshold_fixed_correction_max_recommended_proxy_envelope_rel": hf_fixed_summary.get(
            "max_recommended_proxy_envelope_rel", ""
        ),
        "hf_threshold_fixed_correction_max_recommended_proxy_envelope_bin_id": hf_fixed_summary.get(
            "max_recommended_proxy_envelope_bin_id", ""
        ),
        "theory_data_ready_bins": theory_summary.get("data_ready_bins", 0),
        "theory_ratio_ready_bins": theory_summary.get("ratio_ready_bins", 0),
        "theory_required_next_inputs": theory_summary.get("required_next_inputs", []),
        "outputs": {
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": sha256(OUT_AUDIT),
            "symmetry_csv": rel(OUT_SYMMETRY),
            "symmetry_csv_sha256": sha256(OUT_SYMMETRY),
            "note_table_csv": rel(OUT_NOTE_TABLE),
            "note_table_csv_sha256": sha256(OUT_NOTE_TABLE),
            "dashboard_png": rel(OUT_DASHBOARD),
            "dashboard_png_sha256": sha256(OUT_DASHBOARD),
            "symmetry_plot_png": rel(OUT_SYMMETRY_PLOT),
            "symmetry_plot_png_sha256": sha256(OUT_SYMMETRY_PLOT),
            "summary_json": rel(OUT_SUMMARY),
        },
        "input_sha256": {
            "final_cross_sections": sha256(FINAL_XSEC),
            "final_cross_sections_summary": sha256(FINAL_XSEC_SUMMARY),
            "correction_stack_summary": sha256(CORRECTION_STACK_SUMMARY),
            "hydjet_summary": sha256(hydjet_summary_path),
            "hf_threshold_summary": sha256(HF_THRESHOLD_SUMMARY),
            "hf_threshold_fixed_correction_summary": (
                sha256(HF_THRESHOLD_FIXED_SUMMARY) if HF_THRESHOLD_FIXED_SUMMARY.exists() else ""
            ),
            "hf_threshold_promoted_summary": (
                sha256(HF_THRESHOLD_PROMOTION_SUMMARY)
                if HF_THRESHOLD_PROMOTION_SUMMARY.exists()
                else ""
            ),
            "theory_comparison_summary": sha256(THEORY_COMPARISON_SUMMARY),
        },
        "validation_scope": (
            "This package freezes interpretation-sidecar readiness and computes a "
            "diagnostic reflected-topology ratio where both central values are positive. "
            "HYDJET is promoted only as a zero-central upper-bound nuisance, not as a "
            "subtractive correction or extra calculator uncertainty. HF-threshold "
            "propagation is promoted only as an AN-total-covered sidecar, not as a "
            "second calculator uncertainty. It does not promote final symmetry "
            "conclusions or an independent theory calculation."
        ),
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
