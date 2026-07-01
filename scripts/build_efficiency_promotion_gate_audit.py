#!/usr/bin/env python3
"""Build an efficiency promotion-gate audit.

This audit reconciles local pThat0 event-efficiency, D0-reconstruction, reweighting,
and MC-manifest diagnostics with the final efficiency inputs required by the correction
stack.  It is not a final event-efficiency or D0-efficiency map.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import textwrap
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


NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_020"

LOCAL_EVENT_EFF_SUMMARY = DERIVED_DIR / "local_pthat0_event_efficiency_diagnostic_summary.json"
LOCAL_EVENT_EFF_BIN_CSV = DERIVED_DIR / "local_pthat0_event_efficiency_bin_summary.csv"
LOCAL_EVENT_EFF_STAGE_CSV = DERIVED_DIR / "local_pthat0_event_efficiency_stage_summary.csv"
LOCAL_D0_RECO_SUMMARY = DERIVED_DIR / "local_pthat0_d0_reco_efficiency_diagnostic_summary.json"
LOCAL_D0_RECO_CSV = DERIVED_DIR / "local_pthat0_d0_reco_efficiency_diagnostic_summary.csv"
LOCAL_FINAL_STACK_EFF_PROXY_SUMMARY = (
    DERIVED_DIR / "local_pthat0_final_stack_efficiency_proxy_map_summary.json"
)
LOCAL_FINAL_STACK_EFF_PROXY_CSV = (
    DERIVED_DIR / "local_pthat0_final_stack_efficiency_proxy_map.csv"
)
LOCAL_FINAL_STACK_EFF_PROXY_DASHBOARD = (
    PLOT_DIR / "local_pthat0_final_stack_efficiency_proxy_map.png"
)
LOCAL_D0_PT_Y_REWEIGHT_SUMMARY = DERIVED_DIR / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.json"
LOCAL_D0_PT_Y_REWEIGHT_CSV = DERIVED_DIR / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.csv"
LOCAL_NTRACK_REWEIGHT_SUMMARY = DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.json"
LOCAL_NTRACK_REWEIGHT_CSV = DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.csv"
LOCAL_NTRACK_REWEIGHT_HIST = DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_histograms.csv"
PTHAT_STITCHING_SUMMARY = NOTE_DIR / "final_mc_pthat_stitching_audit_summary.json"
PTHAT_GENERIC_COMPATIBILITY_SUMMARY = DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_summary.json"
SIGNAL_MC_MANIFEST_DECISION_SUMMARY = DERIVED_DIR / "signal_mc_manifest_decision_summary.json"
SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY = DERIVED_DIR / "signal_mc_production_identity_reconciliation_summary.json"
SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY = DERIVED_DIR / "signal_mc_denominator_readiness_summary.json"
SIGNAL_MC_DENOMINATOR_READINESS_CSV = DERIVED_DIR / "signal_mc_denominator_readiness_audit.csv"
SIGNAL_MC_DENOMINATOR_READINESS_DASHBOARD = (
    WORKDIR / "plots" / "figure_067_069" / "signal_mc_denominator_readiness_dashboard.png"
)
TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY = (
    DERIVED_DIR / "twiki_2024_official_mc_manifest_summary.json"
)
TWIKI_2024_OFFICIAL_MC_MANIFEST_CSV = (
    DERIVED_DIR / "twiki_2024_official_mc_manifest_audit.csv"
)
TWIKI_2024_OFFICIAL_MC_MANIFEST_DASHBOARD = (
    WORKDIR / "plots" / "figure_067_069" / "twiki_2024_official_mc_manifest_dashboard.png"
)
TWIKI_2024_LXPLUS_VALIDATION_SUMMARY = (
    DERIVED_DIR / "lxplus_validation" / "twiki_2024_official_mc_lxplus_validation_summary.json"
)
TWIKI_2024_LXPLUS_VALIDATION_CSV = (
    DERIVED_DIR / "lxplus_validation" / "twiki_2024_official_mc_lxplus_validation.csv"
)
TWIKI_2024_MC_EFFICIENCY_SUMMARY = (
    DERIVED_DIR
    / "twiki_2024_mc_efficiency"
    / "twiki_2024_mc_efficiency_full_hf_gap_20260623_summary.json"
)
TWIKI_2024_MC_EFFICIENCY_CSV = (
    DERIVED_DIR
    / "twiki_2024_mc_efficiency"
    / "twiki_2024_mc_efficiency_prompt_final_bins_full_hf_gap_20260623.csv"
)
FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_mc_efficiency_input_promotion_summary.json"
)
FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT = (
    NOTE_DIR / "final_mc_efficiency_input_promotion_audit.csv"
)
FINAL_CORRECTION_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
FINAL_CROSS_SECTION_PREFLIGHT_REPORT = NOTE_DIR / "final_cross_section_preflight_report.csv"
FINAL_CROSS_SECTION_PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"

OUT_CSV = NOTE_DIR / "efficiency_promotion_gate_audit.csv"
OUT_SUMMARY = NOTE_DIR / "efficiency_promotion_gate_summary.json"
OUT_DASHBOARD = PLOT_DIR / "efficiency_promotion_gate_dashboard.png"

PROMOTION_STATUS = "efficiency_promotion_gate_with_official_twiki_mc_inputs_promoted"

GATE_COLUMNS = [
    "gate_id",
    "gate_group",
    "required_promoted_input",
    "current_evidence",
    "evidence_artifacts",
    "evidence_state",
    "scope",
    "numeric_evidence",
    "promotion_gate_status",
    "promotion_status",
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


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text())


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=GATE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def gate_class(status: str) -> str:
    if status.startswith("promoted"):
        return "promoted"
    if status.startswith("partial"):
        return "partial/diagnostic"
    if status.startswith("blocked"):
        return "blocked"
    return "other"


def wrap_label(label: str, width: int = 28) -> str:
    return "\n".join(textwrap.wrap(label, width=width, break_long_words=False))


def preflight_counts(
    scaffold_rows: list[dict[str, str]],
    preflight_rows: list[dict[str, str]],
    input_column: str,
    required_fields: list[str],
) -> dict[str, int]:
    preflight_by_bin = {row["bin_id"]: row for row in preflight_rows}
    counters: Counter[str] = Counter()
    missing_total = 0
    for row in scaffold_rows:
        preflight = preflight_by_bin[row["bin_id"]]
        missing = set(filter(None, preflight["missing_or_invalid_fields"].split(";")))
        missing_count = sum(1 for field in required_fields if field in missing)
        missing_total += missing_count
        current_state = row[input_column].strip().lower()
        if missing_count == 0 and not any(
            token in current_state for token in ["missing", "blocked", "diagnostic", "contract_target"]
        ):
            counters["ready"] += 1
        elif missing_count < len(required_fields):
            counters["partial_evidence_not_promoted"] += 1
        else:
            counters["missing_or_blocked"] += 1
    return {
        "partial_evidence_bin_rows": counters["partial_evidence_not_promoted"],
        "blocked_bin_rows": counters["missing_or_blocked"],
        "ready_bin_rows": counters["ready"],
        "missing_required_field_count": missing_total,
    }


def build_rows(
    event_eff: dict[str, object],
    d0_reco: dict[str, object],
    final_stack_eff_proxy: dict[str, object],
    pt_y_reweight: dict[str, object],
    ntrack_reweight: dict[str, object],
    pthat_stitching: dict[str, object],
    generic_compatibility: dict[str, object],
    twiki_2024_mc_manifest: dict[str, object],
    manifest: dict[str, object],
    production_identity: dict[str, object],
    denominator_readiness: dict[str, object],
    final_efficiency_promotion: dict[str, object],
    event_preflight: dict[str, int],
    d0_preflight: dict[str, int],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    final_eff_promoted = (
        final_efficiency_promotion.get("promotion_status")
        == "official_twiki_2024_mc_efficiency_fields_promoted_into_strict_final_inputs"
        and int(final_efficiency_promotion.get("event_efficiency_promoted_rows", 0)) == 18
        and int(final_efficiency_promotion.get("d0_efficiency_promoted_rows", 0)) == 18
        and event_preflight["ready_bin_rows"] == 18
        and d0_preflight["ready_bin_rows"] == 18
        and event_preflight["missing_required_field_count"] == 0
        and d0_preflight["missing_required_field_count"] == 0
    )

    def add(
        gate_id: str,
        gate_group: str,
        required: str,
        evidence: str,
        artifacts: list[Path],
        evidence_state: str,
        scope: str,
        numeric: str,
        gate_status: str,
        gap: str,
        action: str,
    ) -> None:
        rows.append(
            {
                "gate_id": gate_id,
                "gate_group": gate_group,
                "required_promoted_input": required,
                "current_evidence": evidence,
                "evidence_artifacts": ";".join(rel(path) for path in artifacts),
                "evidence_state": evidence_state,
                "scope": scope,
                "numeric_evidence": numeric,
                "promotion_gate_status": gate_status,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": gap,
                "next_action": action,
            }
        )

    add(
        "local_event_stage_bookkeeping",
        "event_efficiency",
        "Generated-D0 event-selection efficiency bookkeeping",
        "Local capped pThat0 BeamA/B prompt and nonprompt skims exercise the event-stage numerator and denominator code.",
        [LOCAL_EVENT_EFF_SUMMARY, LOCAL_EVENT_EFF_BIN_CSV, LOCAL_EVENT_EFF_STAGE_CSV],
        "partial_local_pthat0_event_efficiency_bookkeeping",
        "candidate-filtered pThat0 local diagnostic",
        (
            f"{event_eff['bin_rows']} bin rows, {event_eff['stage_rows']} stage rows, "
            f"{event_eff['combined_denominator_events_in_analysis_bins']} generated-D0 denominator events, "
            f"matched gap efficiency {float(event_eff['combined_matched_topology_zdc_gap_efficiency']):.4f}"
        ),
        "partial_local_pthat0_event_efficiency_not_final_map",
        "The local denominator is candidate-filtered, local-skim only, and unreweighted.",
        "Recompute event efficiencies from the final lxplus-validated 2024 Twiki sources and final generated-D0 denominator.",
    )
    add(
        "local_d0_reco_topology_bookkeeping",
        "d0_efficiency",
        "D0 reconstruction and topology-selection numerator bookkeeping",
        "The local D0-reco diagnostic measures truth-candidate, mass-window, and topology-selected stages.",
        [LOCAL_D0_RECO_SUMMARY, LOCAL_D0_RECO_CSV],
        "partial_local_pthat0_d0_reco_bookkeeping",
        "candidate-filtered pThat0 local diagnostic",
        (
            f"{d0_reco['bin_rows']} bin rows, {d0_reco['combined_generated_denominator_events']} generated-D0 events, "
            f"reco efficiency {float(d0_reco['combined_reco_signal_candidate_efficiency']):.4f}, "
            f"topology-selected efficiency {float(d0_reco['combined_topology_selected_efficiency']):.4f}"
        ),
        "partial_local_pthat0_d0_efficiency_not_final_map",
        "The diagnostic does not use the final inclusive denominator, pThat stitching, or final MC weights.",
        "Build final selected-candidate numerators and denominator tables from accepted MC production.",
    )
    add(
        "local_final_stack_efficiency_proxy_map",
        "event_and_d0_efficiency",
        "Final-stack-shaped event-efficiency and conditional D0-efficiency proxy map",
        (
            "The local pThat0 event and D0-reco diagnostics are mapped onto the 18 final "
            "topology/signed-y bins as a bookkeeping proxy."
        ),
        [
            LOCAL_FINAL_STACK_EFF_PROXY_SUMMARY,
            LOCAL_FINAL_STACK_EFF_PROXY_CSV,
            LOCAL_FINAL_STACK_EFF_PROXY_DASHBOARD,
        ],
        "partial_final_stack_proxy_not_promoted",
        "18 final bins using local pThat0 abs(y) proxy rows",
        (
            f"{final_stack_eff_proxy['bin_rows']} final-bin rows, "
            f"event proxy {float(final_stack_eff_proxy['event_efficiency_min']):.4f}-"
            f"{float(final_stack_eff_proxy['event_efficiency_max']):.4f}, "
            f"conditional D0 proxy {float(final_stack_eff_proxy['d0_efficiency_conditional_min']):.4f}-"
            f"{float(final_stack_eff_proxy['d0_efficiency_conditional_max']):.4f}, "
            f"{final_stack_eff_proxy['statistics_limited_or_missing_proxy_rows']} missing/stat-limited rows"
        ),
        "partial_final_stack_proxy_map_not_final_efficiency_inputs",
        (
            "The proxy reuses abs(y)-binned local pThat0 rows for signed-y bins and lacks "
            "accepted manifest, stitching, reweighting, and final systematic uncertainties."
        ),
        "Replace the proxy with promoted final event-efficiency and conditional D0-efficiency maps.",
    )
    add(
        "local_d0_pt_y_reweighting_shape",
        "shape_reweighting",
        "D0 pT/y shape reweighting diagnostic",
        "A local data/MC D0 pT and abs(y) comparison gives diagnostic weights in all six local bins.",
        [LOCAL_D0_PT_Y_REWEIGHT_SUMMARY, LOCAL_D0_PT_Y_REWEIGHT_CSV],
        "partial_background_contaminated_shape_weights",
        "selected data candidates versus BeamA pThat0 signal candidates",
        (
            f"{pt_y_reweight['bin_rows']} bins, {pt_y_reweight['finite_weight_rows']} finite weights, "
            f"{pt_y_reweight['data_selected_candidates_total']} data candidates, "
            f"{pt_y_reweight['mc_signal_candidates_total']} MC candidates, weights "
            f"{float(pt_y_reweight['diagnostic_weight_min']):.3f}-"
            f"{float(pt_y_reweight['diagnostic_weight_max']):.3f}"
        ),
        "partial_shape_weights_not_final_efficiency_reweighting",
        "The data shape is not background-subtracted and the MC is BeamA pThat0-only without trigger emulation.",
        "Derive accepted D0 pT/y weights from background-subtracted signal yields and final stitched MC.",
    )
    add(
        "local_ntrack_reweighting_shape",
        "occupancy_reweighting",
        "Track-multiplicity alternate weighting diagnostic",
        "The local final-bin nTrack comparison checks branch coverage and occupancy-shape tension.",
        [LOCAL_NTRACK_REWEIGHT_SUMMARY, LOCAL_NTRACK_REWEIGHT_CSV, LOCAL_NTRACK_REWEIGHT_HIST],
        "partial_local_ntrack_shape_diagnostic",
        "candidate-weighted selected data and local pThat0 MC",
        (
            f"{ntrack_reweight['bin_rows']} final-bin rows, "
            f"{ntrack_reweight['branch_coverage_files_with_ntrack']}/"
            f"{ntrack_reweight['branch_coverage_files']} files with nTrack, "
            f"{ntrack_reweight['sparse_data_bin_rows']} sparse data bins, "
            f"max TVD {float(ntrack_reweight['max_total_variation_distance']):.3f}"
        ),
        "partial_ntrack_diagnostic_not_efficiency_systematic",
        "Candidate-weighted nTrack differences are not propagated through final efficiencies.",
        "Promote only after alternate weights are propagated through final MC efficiencies and systematics.",
    )
    add(
        "mc_source_reconciliation_evidence",
        "mc_manifest",
        "Legacy Spring23 signal-MC source and generic-candidate compatibility evidence",
        "Source-reconciliation and generic-candidate compatibility audits provide legacy Spring23 context now that the 2024 Twiki forced-D0 rows are the final official source route.",
        [PTHAT_STITCHING_SUMMARY, PTHAT_GENERIC_COMPATIBILITY_SUMMARY, SIGNAL_MC_MANIFEST_DECISION_SUMMARY],
        "partial_legacy_source_reconciliation_not_current_manifest",
        "legacy DAS metadata and generic-candidate compatibility",
        (
            f"{pthat_stitching['source_reconciliation_candidate_rows']} source candidates, "
            f"{pthat_stitching['source_reconciliation_generic_candidate_rows']} generic candidates, "
            f"{generic_compatibility['complete_event_content_rows']} complete generic event-content rows"
        ),
        "partial_legacy_source_evidence_not_current_final_inputs",
        "This evidence is retained for reconciliation and cross-checks, not as the active official source manifest.",
        "Keep the Spring23 pThat audit as provenance, but run final efficiency production from the final 2024 Twiki sources.",
    )
    add(
        "twiki_2024_official_source_manifest",
        "mc_manifest",
        "Final official 2024 forced-D0 signal-MC source manifest",
        "The 2024 Twiki forced-D0 prompt/nonprompt PhotonBeamA/B pThat0 rows are the final official source manifest for the reproduction.",
        [
            TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY,
            TWIKI_2024_OFFICIAL_MC_MANIFEST_CSV,
            TWIKI_2024_OFFICIAL_MC_MANIFEST_DASHBOARD,
            TWIKI_2024_LXPLUS_VALIDATION_SUMMARY,
            TWIKI_2024_LXPLUS_VALIDATION_CSV,
            TWIKI_2024_MC_EFFICIENCY_SUMMARY,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY,
        ],
        (
            "promoted_official_source_manifest_and_efficiency_inputs"
            if final_eff_promoted
            else "partial_official_source_manifest_validated_not_efficiency_input"
        ),
        "four pThat0 prompt/nonprompt PhotonBeamA/B source rows",
        (
            f"{twiki_2024_mc_manifest['final_official_signal_mc_source_rows']} "
            "final official source rows, "
            f"{twiki_2024_mc_manifest['lxplus_validated_forest_source_rows']} lxplus-validated forest rows, "
            f"{twiki_2024_mc_manifest['lxplus_forest_root_files_total']} forest ROOT files, "
            f"{final_efficiency_promotion.get('promoted_rows', 0)} promoted strict-template efficiency rows"
        ),
        (
            "promoted_official_source_manifest_used_for_final_efficiency_inputs"
            if final_eff_promoted
            else "partial_official_source_manifest_not_final_efficiency_inputs"
        ),
        (
            ""
            if final_eff_promoted
            else "The source choice and forest access are validated, but final denominator/numerator production is still absent."
        ),
        (
            "Use the promoted official Twiki 2024 MC efficiency rows in the strict correction stack."
            if final_eff_promoted
            else "Produce generated-D0 denominator and selected-numerator sidecars from the validated forest inventory."
        ),
    )
    add(
        "signal_mc_denominator_production_readiness",
        "mc_manifest",
        "Legacy per-slot generated-denominator and selected-numerator production readiness",
        (
            "The older denominator-readiness sidecar maps Spring23 pThat-style manifest slots to "
            "candidate dataset access, content evidence, production-identity state, and blockers. "
            "It is retained as legacy operational evidence."
        ),
        [
            SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY,
            SIGNAL_MC_DENOMINATOR_READINESS_CSV,
            SIGNAL_MC_DENOMINATOR_READINESS_DASHBOARD,
        ],
        "partial_denominator_readiness_audit_not_final",
        "legacy eight BeamA/B pThat manifest slots",
        (
            f"{denominator_readiness['manifest_slot_rows']} slots; "
            f"{denominator_readiness['slots_with_candidate_dataset']} candidate datasets; "
            f"{denominator_readiness['slots_with_required_content_evidence']} content-evidence slots; "
            f"{denominator_readiness['slots_ready_for_final_denominator_production']} final-ready denominator slots"
        ),
        "partial_denominator_readiness_audit_not_final_denominators",
        "The sidecar is operational readiness evidence for the legacy Spring23 pThat route; it is not the active final 2024 Twiki source manifest.",
        "Use the final lxplus-validated 2024 Twiki sources for new denominator and numerator production.",
    )
    add(
        "accepted_signal_mc_manifest",
        "mc_manifest",
        "Final official signal-MC source manifest",
        (
            "The 2024 Twiki forced-D0 source manifest, lxplus forest access, and official "
            "efficiency sidecars are promoted into the strict correction-stack inputs."
            if final_eff_promoted
            else "The 2024 Twiki forced-D0 source manifest and lxplus forest access are validated, but it is not yet an efficiency input."
        ),
        [
            TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY,
            TWIKI_2024_LXPLUS_VALIDATION_SUMMARY,
            TWIKI_2024_MC_EFFICIENCY_SUMMARY,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY,
        ],
        (
            "promoted_source_manifest_with_final_efficiency_inputs"
            if final_eff_promoted
            else "partial_source_manifest_validated_not_efficiency_ready"
        ),
        "2024 pThat0 prompt/nonprompt PhotonBeamA/B forced-D0 sources",
        (
            f"{twiki_2024_mc_manifest['final_official_signal_mc_source_rows']}/"
            f"{twiki_2024_mc_manifest['forced_d0_signal_rows']} source rows lxplus-validated"
        ),
        (
            "promoted_official_source_manifest_with_final_efficiency_sidecars"
            if final_eff_promoted
            else "partial_official_source_manifest_not_final_denominators"
        ),
        (
            ""
            if final_eff_promoted
            else "The source manifest is final and access-validated, but it does not yet provide final generated denominators or selected numerators."
        ),
        (
            "Use the promoted official Twiki 2024 MC efficiency sidecars."
            if final_eff_promoted
            else "Produce final denominator and numerator tables from this validated source manifest."
        ),
    )
    add(
        "production_identity_reconciliation",
        "mc_identity",
        "Denominator normalization for validated 2024 sources",
        (
            "The final 2024 source manifest has lxplus forest counts and promoted generated-D0 "
            "denominator-normalization evidence through the official MC efficiency sidecars."
            if final_eff_promoted
            else "The final 2024 source manifest now has lxplus forest counts, but no generated-D0 denominator-normalization sidecar."
        ),
        [
            TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY,
            TWIKI_2024_LXPLUS_VALIDATION_SUMMARY,
            TWIKI_2024_MC_EFFICIENCY_SUMMARY,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY,
            SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY,
        ],
        (
            "promoted_2024_denominator_normalization_from_efficiency_sidecars"
            if final_eff_promoted
            else "blocked_2024_denominator_normalization_missing"
        ),
        "2024 final pThat0 sources plus legacy production-identity context",
        (
            f"{twiki_2024_mc_manifest['final_official_signal_mc_source_rows']} final source rows, "
            f"{twiki_2024_mc_manifest['lxplus_validated_forest_source_rows']} lxplus-validated rows, "
            f"{twiki_2024_mc_manifest['lxplus_forest_root_files_total']} forest ROOT files, "
            f"{final_efficiency_promotion.get('promoted_rows', 0)} promoted final efficiency rows, "
            f"{production_identity['large_vs_official_mismatch_rows']} legacy large-vs-official mismatch rows"
        ),
        (
            "promoted_2024_generated_denominator_normalization"
            if final_eff_promoted
            else "blocked_2024_generated_denominator_normalization_missing"
        ),
        (
            ""
            if final_eff_promoted
            else "The final source rows have validated forest counts but no generated-denominator normalization or output hashes."
        ),
        (
            "Use the promoted denominator/numerator efficiency sidecars; keep legacy identity checks as provenance."
            if final_eff_promoted
            else "Run generated-D0 denominator production over the validated 2024 forest files and write normalization sidecars."
        ),
    )
    add(
        "pthat_stitching_weights",
        "pthat_stitching",
        "Legacy pThat stitching weights for efficiency-map cross-checks",
        "The Spring23 pThat stitching audit remains as legacy evidence; it is not the active final 2024 source route.",
        [PTHAT_STITCHING_SUMMARY],
        "partial_legacy_pthat_weights_not_current_source",
        "legacy pThat intervals and beam-labeled dataset coverage",
        (
            f"{pthat_stitching['interval_rows']} interval rows, "
            f"{len(pthat_stitching['missing_beam_labeled_datasets'])} missing BeamA-labeled datasets, "
            f"status {pthat_stitching['promotion_status']}"
        ),
        "partial_legacy_pthat_weights_not_final_efficiency_inputs",
        "These weights are not promoted for the final 2024 Twiki pThat0 source route.",
        "Use this audit only as cross-check/provenance unless the Spring23 pThat route is explicitly reselected.",
    )
    add(
        "full_generated_denominators",
        "denominators",
        "Final inclusive generated-D0 denominator tables",
        (
            "Official Twiki 2024 generated-D0 denominator sidecars are promoted through the "
            "MC efficiency product and strict final input template."
            if final_eff_promoted
            else "Local pThat0 denominators are candidate-filtered and cannot represent the final inclusive generated denominator."
        ),
        [
            LOCAL_EVENT_EFF_SUMMARY,
            LOCAL_D0_RECO_SUMMARY,
            TWIKI_2024_MC_EFFICIENCY_SUMMARY,
            TWIKI_2024_MC_EFFICIENCY_CSV,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY,
            FINAL_CROSS_SECTION_PREFLIGHT_REPORT,
        ],
        (
            "promoted_official_twiki_2024_generated_denominators"
            if final_eff_promoted
            else "blocked_missing_final_generated_denominators"
        ),
        "full generated-D0 denominators before candidate filtering",
        (
            f"{final_efficiency_promotion.get('promoted_rows', 0)} strict final rows from official Twiki denominator/numerator sidecars"
            if final_eff_promoted
            else "0 promoted final denominator tables"
        ),
        (
            "promoted_final_generated_d0_denominator_table"
            if final_eff_promoted
            else "blocked_no_final_generated_d0_denominator_table"
        ),
        (
            ""
            if final_eff_promoted
            else "The current local denominators start from skimmed candidate events rather than the full generated phase space."
        ),
        (
            "Use the promoted official Twiki 2024 generated-D0 denominators."
            if final_eff_promoted
            else "Run the accepted MC loop over final signal-MC files and write denominator sidecars with hashes."
        ),
    )
    add(
        "selected_numerators",
        "numerators",
        "Final selected-event and selected-candidate numerator tables",
        (
            "Official Twiki 2024 selected-event and selected-candidate numerator sidecars are "
            "promoted through the MC efficiency product and strict final input template."
            if final_eff_promoted
            else "Local numerator bookkeeping exists, but no accepted final numerator sidecars are present."
        ),
        [
            LOCAL_EVENT_EFF_STAGE_CSV,
            LOCAL_D0_RECO_CSV,
            TWIKI_2024_MC_EFFICIENCY_SUMMARY,
            TWIKI_2024_MC_EFFICIENCY_CSV,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY,
            FINAL_CROSS_SECTION_PREFLIGHT_REPORT,
        ],
        (
            "promoted_official_twiki_2024_selected_numerators"
            if final_eff_promoted
            else "blocked_missing_final_selected_numerators"
        ),
        "selected event and D0 candidate numerators",
        (
            f"{final_efficiency_promotion.get('promoted_rows', 0)} strict final rows from official Twiki selected-numerator sidecars"
            if final_eff_promoted
            else "0 promoted final event-efficiency or D0-efficiency numerator tables"
        ),
        (
            "promoted_final_selected_numerator_tables"
            if final_eff_promoted
            else "blocked_no_final_selected_numerator_tables"
        ),
        (
            ""
            if final_eff_promoted
            else "Reduced local numerators are not tied to accepted MC production, trigger treatment, or final weights."
        ),
        (
            "Use the promoted official Twiki 2024 selected numerators."
            if final_eff_promoted
            else "Produce final selected-event and selected-D0 numerator sidecars from the accepted production."
        ),
    )
    add(
        "final_event_efficiency_map",
        "event_efficiency",
        "Promoted bin-by-bin event-efficiency map for the correction stack",
        (
            "The strict preflight has promoted official Twiki 2024 event-efficiency values, "
            "uncertainties, source files, and hashes for every final bin."
            if final_eff_promoted
            else "The strict preflight still marks every event-efficiency field missing."
        ),
        [
            FINAL_CORRECTION_STACK_SCAFFOLD,
            FINAL_CROSS_SECTION_PREFLIGHT_REPORT,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT,
        ],
        (
            "promoted_official_twiki_2024_event_efficiency_inputs"
            if final_eff_promoted
            else "blocked_missing_event_efficiency_inputs"
        ),
        "18 final correction-stack bins",
        (
            f"{event_preflight['ready_bin_rows']} ready bins, "
            f"{event_preflight['blocked_bin_rows']} blocked bins, "
            f"{event_preflight['missing_required_field_count']} missing event-efficiency fields"
        ),
        (
            "promoted_final_event_efficiency_map"
            if final_eff_promoted
            else "blocked_no_promoted_event_efficiency_map"
        ),
        (
            ""
            if final_eff_promoted
            else "No event_efficiency value, uncertainty, source, or hash is promoted to the correction stack."
        ),
        (
            "Use the promoted event-efficiency rows in the correction stack."
            if final_eff_promoted
            else "Fill event-efficiency values, uncertainties, source files, and hashes for every final bin."
        ),
    )
    add(
        "final_d0_efficiency_map",
        "d0_efficiency",
        "Promoted bin-by-bin D0 reconstruction-efficiency map for the correction stack",
        (
            "The strict preflight has promoted official Twiki 2024 conditional D0-efficiency "
            "values, uncertainties, source files, and hashes for every final bin."
            if final_eff_promoted
            else "The strict preflight still marks every D0-efficiency field missing."
        ),
        [
            FINAL_CORRECTION_STACK_SCAFFOLD,
            FINAL_CROSS_SECTION_PREFLIGHT_REPORT,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY,
            FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT,
        ],
        (
            "promoted_official_twiki_2024_conditional_d0_efficiency_inputs"
            if final_eff_promoted
            else "blocked_missing_d0_efficiency_inputs"
        ),
        "18 final correction-stack bins",
        (
            f"{d0_preflight['ready_bin_rows']} ready bins, "
            f"{d0_preflight['blocked_bin_rows']} blocked bins, "
            f"{d0_preflight['missing_required_field_count']} missing D0-efficiency fields"
        ),
        (
            "promoted_final_conditional_d0_efficiency_map"
            if final_eff_promoted
            else "blocked_no_promoted_d0_efficiency_map"
        ),
        (
            ""
            if final_eff_promoted
            else "No d0_efficiency value, uncertainty, source, or hash is promoted to the correction stack."
        ),
        (
            "Use the promoted conditional D0-efficiency rows in the correction stack."
            if final_eff_promoted
            else "Fill D0-efficiency values, uncertainties, source files, and hashes for every final bin."
        ),
    )
    add(
        "reweighting_closure_systematics",
        "systematics",
        "Efficiency reweighting closure and systematic propagation",
        "Local pT/y and nTrack diagnostics are not propagated into final efficiency variations.",
        [LOCAL_D0_PT_Y_REWEIGHT_SUMMARY, LOCAL_NTRACK_REWEIGHT_SUMMARY],
        "blocked_missing_efficiency_reweighting_systematics",
        "pT/y, nTrack, MC statistics, and closure variations",
        "0 promoted efficiency systematic-variation tables",
        "blocked_no_efficiency_closure_or_systematic_variations",
        "Final MC statistics, reweighting closure, alternate weights, and uncertainties are absent.",
        "Propagate accepted D0 pT/y and nTrack variations through efficiencies and bin-level uncertainties.",
    )
    add(
        "strict_correction_stack_coupling",
        "final_table",
        "Correction-stack-ready efficiency inputs with provenance",
        (
            "The strict final cross-section preflight accepts all event-efficiency and "
            "D0-efficiency fields."
            if final_eff_promoted
            else "No final efficiency rows are promoted into the strict final cross-section preflight."
        ),
        [FINAL_CROSS_SECTION_PREFLIGHT_SUMMARY, FINAL_CROSS_SECTION_PREFLIGHT_REPORT],
        (
            "promoted_strict_preflight_efficiency_rows"
            if final_eff_promoted
            else "blocked_no_strict_preflight_efficiency_rows"
        ),
        "event and D0 efficiency correction-stack fields",
        (
            f"{event_preflight['ready_bin_rows']} event-efficiency ready bins, "
            f"{d0_preflight['ready_bin_rows']} D0-efficiency ready bins, "
            f"{event_preflight['missing_required_field_count'] + d0_preflight['missing_required_field_count']} "
            "total missing efficiency fields"
        ),
        (
            "promoted_efficiency_fields_present_in_preflight"
            if final_eff_promoted
            else "blocked_efficiency_fields_missing_from_preflight"
        ),
        (
            ""
            if final_eff_promoted
            else "The calculator cannot run until all efficiency value, uncertainty, source, and hash fields are filled."
        ),
        (
            "Continue with the remaining raw-yield, prompt-fraction, EM-pileup, and systematic inputs."
            if final_eff_promoted
            else "Promote the final event-efficiency and D0-efficiency maps, then rerun strict preflight."
        ),
    )
    return rows


def make_dashboard(
    rows: list[dict[str, object]],
    event_eff: dict[str, object],
    d0_reco: dict[str, object],
    final_stack_eff_proxy: dict[str, object],
    event_preflight: dict[str, int],
    d0_preflight: dict[str, int],
    summary: dict[str, object],
) -> None:
    OUT_DASHBOARD.parent.mkdir(parents=True, exist_ok=True)
    classes = [gate_class(str(row["promotion_gate_status"])) for row in rows]
    class_counts = Counter(classes)

    fig = plt.figure(figsize=(10.8, 7.2), facecolor="white")
    grid = fig.add_gridspec(2, 2, wspace=0.32, hspace=0.40)

    ax_status = fig.add_subplot(grid[0, 0])
    status_labels = ["partial/diagnostic", "blocked", "promoted final"]
    status_values = [class_counts["partial/diagnostic"], class_counts["blocked"], class_counts["promoted"]]
    status_colors = ["#3c9278", "#b94545", "#3f7f5f"]
    bars = ax_status.bar(status_labels, status_values, color=status_colors, edgecolor="#202b35", linewidth=0.8)
    ax_status.set_ylabel("Gate rows")
    ax_status.set_title("Promotion status")
    ax_status.set_ylim(0, max(status_values) + 2)
    ax_status.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_status.set_axisbelow(True)
    for bar, value in zip(bars, status_values):
        ax_status.text(bar.get_x() + bar.get_width() / 2, value + 0.15, str(value), ha="center", va="bottom", fontsize=9)

    ax_diag = fig.add_subplot(grid[0, 1])
    diag_labels = ["event matched gap", "D0 reco candidate", "D0 topology selected"]
    diag_values = [
        float(event_eff["combined_matched_topology_zdc_gap_efficiency"]),
        float(d0_reco["combined_reco_signal_candidate_efficiency"]),
        float(d0_reco["combined_topology_selected_efficiency"]),
    ]
    bars = ax_diag.bar(np.arange(len(diag_values)), diag_values, color=["#2f7f95", "#4b9a88", "#c0922b"], edgecolor="#202b35", linewidth=0.8)
    ax_diag.set_ylim(0.0, 1.08)
    ax_diag.set_ylabel("Local diagnostic efficiency")
    ax_diag.set_title("Local pThat0 bookkeeping")
    ax_diag.set_xticks(np.arange(len(diag_labels)), [wrap_label(label, 15) for label in diag_labels], rotation=15, ha="right")
    ax_diag.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_diag.set_axisbelow(True)
    for bar, value in zip(bars, diag_values):
        ax_diag.text(bar.get_x() + bar.get_width() / 2, value + 0.025, f"{value:.3f}", ha="center", va="bottom", fontsize=9)

    ax_preflight = fig.add_subplot(grid[1, 0])
    preflight_labels = ["event eff\nmissing fields", "D0 eff\nmissing fields", "event eff\nready bins", "D0 eff\nready bins"]
    preflight_values = [
        event_preflight["missing_required_field_count"],
        d0_preflight["missing_required_field_count"],
        event_preflight["ready_bin_rows"],
        d0_preflight["ready_bin_rows"],
    ]
    preflight_colors = [
        "#b94545" if preflight_values[0] else "#3f7f5f",
        "#b94545" if preflight_values[1] else "#3f7f5f",
        "#3f7f5f",
        "#3f7f5f",
    ]
    bars = ax_preflight.barh(np.arange(len(preflight_labels)), preflight_values, color=preflight_colors, edgecolor="#202b35", linewidth=0.8)
    ax_preflight.set_yticks(np.arange(len(preflight_labels)), preflight_labels)
    ax_preflight.set_xlabel("Strict preflight count")
    ax_preflight.set_title("Correction-stack efficiency state")
    ax_preflight.set_xlim(0, max(preflight_values) + 10)
    ax_preflight.grid(axis="x", color="#d8dee6", linewidth=0.6)
    ax_preflight.set_axisbelow(True)
    for bar, value in zip(bars, preflight_values):
        ax_preflight.text(value + 1.0, bar.get_y() + bar.get_height() / 2, str(value), va="center", fontsize=9)

    ax_text = fig.add_subplot(grid[1, 1])
    ax_text.axis("off")
    blocking_text = textwrap.fill(
        "final-source denominator production, selected "
        "numerators, final event/D0 maps, reweighting systematics, MC statistics, and "
        "strict preflight fields.",
        width=58,
        break_long_words=False,
    )
    conclusion = (
        "Gate conclusion:\n"
        f"{summary['gate_rows']} gates tested; "
        f"{summary['partial_or_diagnostic_gate_rows']} diagnostic/source gates; "
        f"{summary['blocked_promotion_gate_rows']} blocked gates; "
        f"{summary['promoted_final_efficiency_rows']} promoted field rows.\n\n"
        "Positive evidence:\n"
        f"{event_eff['combined_denominator_events_in_analysis_bins']} local generated-D0 denominator events\n"
        f"event matched-gap efficiency {float(event_eff['combined_matched_topology_zdc_gap_efficiency']):.4f}\n"
        f"D0 topology-selected efficiency {float(d0_reco['combined_topology_selected_efficiency']):.4f}\n"
        f"18-bin proxy event range {float(final_stack_eff_proxy['event_efficiency_min']):.4f}-"
        f"{float(final_stack_eff_proxy['event_efficiency_max']):.4f}\n"
        f"18-bin conditional D0 range {float(final_stack_eff_proxy['d0_efficiency_conditional_min']):.4f}-"
        f"{float(final_stack_eff_proxy['d0_efficiency_conditional_max']):.4f}\n\n"
        "Blocking gates:\n"
        f"{blocking_text}"
    )
    ax_text.text(
        0.03,
        0.98,
        conclusion,
        va="top",
        ha="left",
        fontsize=9.0,
        linespacing=1.25,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#ffffff", "edgecolor": "#b8c0cc", "linewidth": 0.9},
    )

    fig.suptitle("Efficiency promotion-gate audit", fontsize=16, fontweight="bold")
    fig.savefig(OUT_DASHBOARD, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    event_eff = read_json(LOCAL_EVENT_EFF_SUMMARY)
    d0_reco = read_json(LOCAL_D0_RECO_SUMMARY)
    final_stack_eff_proxy = read_json(LOCAL_FINAL_STACK_EFF_PROXY_SUMMARY)
    pt_y_reweight = read_json(LOCAL_D0_PT_Y_REWEIGHT_SUMMARY)
    ntrack_reweight = read_json(LOCAL_NTRACK_REWEIGHT_SUMMARY)
    pthat_stitching = read_json(PTHAT_STITCHING_SUMMARY)
    generic_compatibility = read_json(PTHAT_GENERIC_COMPATIBILITY_SUMMARY)
    twiki_2024_mc_manifest = read_json(TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY)
    manifest = read_json(SIGNAL_MC_MANIFEST_DECISION_SUMMARY)
    production_identity = read_json(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY)
    denominator_readiness = read_json(SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY)
    final_efficiency_promotion = (
        read_json(FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY)
        if FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY.exists()
        else {}
    )
    scaffold_rows = read_csv(FINAL_CORRECTION_STACK_SCAFFOLD)
    preflight_rows = read_csv(FINAL_CROSS_SECTION_PREFLIGHT_REPORT)

    event_preflight = preflight_counts(
        scaffold_rows,
        preflight_rows,
        "event_efficiency_input",
        ["event_efficiency", "event_efficiency_rel_unc", "event_efficiency_source", "event_efficiency_sha256"],
    )
    d0_preflight = preflight_counts(
        scaffold_rows,
        preflight_rows,
        "d0_efficiency_input",
        ["d0_efficiency", "d0_efficiency_rel_unc", "d0_efficiency_source", "d0_efficiency_sha256"],
    )
    rows = build_rows(
        event_eff,
        d0_reco,
        final_stack_eff_proxy,
        pt_y_reweight,
        ntrack_reweight,
        pthat_stitching,
        generic_compatibility,
        twiki_2024_mc_manifest,
        manifest,
        production_identity,
        denominator_readiness,
        final_efficiency_promotion,
        event_preflight,
        d0_preflight,
    )
    write_csv(OUT_CSV, rows)

    classes = Counter(gate_class(str(row["promotion_gate_status"])) for row in rows)
    source_paths = {
        "local_event_efficiency_summary": LOCAL_EVENT_EFF_SUMMARY,
        "local_event_efficiency_bin_csv": LOCAL_EVENT_EFF_BIN_CSV,
        "local_event_efficiency_stage_csv": LOCAL_EVENT_EFF_STAGE_CSV,
        "local_d0_reco_summary": LOCAL_D0_RECO_SUMMARY,
        "local_d0_reco_csv": LOCAL_D0_RECO_CSV,
        "local_final_stack_eff_proxy_summary": LOCAL_FINAL_STACK_EFF_PROXY_SUMMARY,
        "local_final_stack_eff_proxy_csv": LOCAL_FINAL_STACK_EFF_PROXY_CSV,
        "local_final_stack_eff_proxy_dashboard": LOCAL_FINAL_STACK_EFF_PROXY_DASHBOARD,
        "local_d0_pt_y_reweight_summary": LOCAL_D0_PT_Y_REWEIGHT_SUMMARY,
        "local_ntrack_reweight_summary": LOCAL_NTRACK_REWEIGHT_SUMMARY,
        "pthat_stitching_summary": PTHAT_STITCHING_SUMMARY,
        "pthat_generic_compatibility_summary": PTHAT_GENERIC_COMPATIBILITY_SUMMARY,
        "twiki_2024_official_mc_manifest_summary": TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY,
        "twiki_2024_official_mc_manifest_csv": TWIKI_2024_OFFICIAL_MC_MANIFEST_CSV,
        "twiki_2024_official_mc_manifest_dashboard": TWIKI_2024_OFFICIAL_MC_MANIFEST_DASHBOARD,
        "twiki_2024_lxplus_validation_summary": TWIKI_2024_LXPLUS_VALIDATION_SUMMARY,
        "twiki_2024_lxplus_validation_csv": TWIKI_2024_LXPLUS_VALIDATION_CSV,
        "twiki_2024_mc_efficiency_summary": TWIKI_2024_MC_EFFICIENCY_SUMMARY,
        "twiki_2024_mc_efficiency_csv": TWIKI_2024_MC_EFFICIENCY_CSV,
        "final_mc_efficiency_input_promotion_summary": FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY,
        "final_mc_efficiency_input_promotion_audit": FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT,
        "signal_mc_manifest_decision_summary": SIGNAL_MC_MANIFEST_DECISION_SUMMARY,
        "signal_mc_production_identity_summary": SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY,
        "signal_mc_denominator_readiness_summary": SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY,
        "signal_mc_denominator_readiness_csv": SIGNAL_MC_DENOMINATOR_READINESS_CSV,
        "signal_mc_denominator_readiness_dashboard": SIGNAL_MC_DENOMINATOR_READINESS_DASHBOARD,
        "final_correction_stack_scaffold": FINAL_CORRECTION_STACK_SCAFFOLD,
        "final_cross_section_preflight_report": FINAL_CROSS_SECTION_PREFLIGHT_REPORT,
        "final_cross_section_preflight_summary": FINAL_CROSS_SECTION_PREFLIGHT_SUMMARY,
    }
    promoted_field_rows = event_preflight["ready_bin_rows"] + d0_preflight["ready_bin_rows"]
    final_eff_promoted = (
        final_efficiency_promotion.get("promotion_status")
        == "official_twiki_2024_mc_efficiency_fields_promoted_into_strict_final_inputs"
        and event_preflight["ready_bin_rows"] == 18
        and d0_preflight["ready_bin_rows"] == 18
        and event_preflight["missing_required_field_count"] == 0
        and d0_preflight["missing_required_field_count"] == 0
    )
    summary: dict[str, object] = {
        "accepted_scope_requested": (
            "Efficiency promotion-gate audit for official Twiki 2024 MC event/D0 efficiency inputs."
        ),
        "promotion_status": PROMOTION_STATUS,
        "gate_rows": len(rows),
        "partial_or_diagnostic_gate_rows": classes["partial/diagnostic"],
        "blocked_promotion_gate_rows": classes["blocked"],
        "promoted_final_efficiency_rows": promoted_field_rows,
        "local_event_efficiency_bin_rows": event_eff["bin_rows"],
        "local_event_efficiency_stage_rows": event_eff["stage_rows"],
        "local_event_efficiency_denominator_events": event_eff["combined_denominator_events_in_analysis_bins"],
        "local_event_efficiency_matched_gap": event_eff["combined_matched_topology_zdc_gap_efficiency"],
        "local_d0_reco_bin_rows": d0_reco["bin_rows"],
        "local_d0_reco_denominator_events": d0_reco["combined_generated_denominator_events"],
        "local_d0_reco_signal_candidate_efficiency": d0_reco["combined_reco_signal_candidate_efficiency"],
        "local_d0_reco_topology_selected_efficiency": d0_reco["combined_topology_selected_efficiency"],
        "local_final_stack_efficiency_proxy_rows": final_stack_eff_proxy["bin_rows"],
        "local_final_stack_efficiency_proxy_gammaN_rows": final_stack_eff_proxy["gammaN_rows"],
        "local_final_stack_efficiency_proxy_Ngamma_rows": final_stack_eff_proxy["Ngamma_rows"],
        "local_final_stack_efficiency_proxy_event_eff_min": final_stack_eff_proxy["event_efficiency_min"],
        "local_final_stack_efficiency_proxy_event_eff_max": final_stack_eff_proxy["event_efficiency_max"],
        "local_final_stack_efficiency_proxy_event_eff_max_rel_uncertainty": (
            final_stack_eff_proxy["event_efficiency_max_rel_uncertainty"]
        ),
        "local_final_stack_efficiency_proxy_d0_eff_min": (
            final_stack_eff_proxy["d0_efficiency_conditional_min"]
        ),
        "local_final_stack_efficiency_proxy_d0_eff_max": (
            final_stack_eff_proxy["d0_efficiency_conditional_max"]
        ),
        "local_final_stack_efficiency_proxy_d0_eff_max_rel_uncertainty": (
            final_stack_eff_proxy["d0_efficiency_conditional_max_rel_uncertainty"]
        ),
        "local_final_stack_efficiency_proxy_signed_y_reuse_abs_y": (
            final_stack_eff_proxy["signed_y_bins_reuse_abs_y_proxy"]
        ),
        "local_final_stack_efficiency_proxy_promoted_final_rows": (
            final_stack_eff_proxy["promoted_final_efficiency_rows"]
        ),
        "local_d0_pt_y_reweighting_rows": pt_y_reweight["bin_rows"],
        "local_d0_pt_y_reweighting_finite_weight_rows": pt_y_reweight["finite_weight_rows"],
        "local_d0_pt_y_reweighting_weight_min": pt_y_reweight["diagnostic_weight_min"],
        "local_d0_pt_y_reweighting_weight_max": pt_y_reweight["diagnostic_weight_max"],
        "local_track_multiplicity_rows": ntrack_reweight["bin_rows"],
        "local_track_multiplicity_sparse_data_bins": ntrack_reweight["sparse_data_bin_rows"],
        "local_track_multiplicity_max_tvd": ntrack_reweight["max_total_variation_distance"],
        "twiki_2024_official_mc_rows": twiki_2024_mc_manifest["twiki_2024_official_mc_rows"],
        "twiki_2024_final_official_signal_mc_source_rows": twiki_2024_mc_manifest[
            "final_official_signal_mc_source_rows"
        ],
        "twiki_2024_lxplus_validated_forest_source_rows": twiki_2024_mc_manifest[
            "lxplus_validated_forest_source_rows"
        ],
        "twiki_2024_lxplus_forest_root_files_total": twiki_2024_mc_manifest[
            "lxplus_forest_root_files_total"
        ],
        "twiki_2024_promoted_final_efficiency_rows": twiki_2024_mc_manifest[
            "promoted_final_efficiency_rows"
        ],
        "twiki_2024_mc_source_promotion_status": twiki_2024_mc_manifest["promotion_status"],
        "final_mc_efficiency_input_promotion_status": final_efficiency_promotion.get("promotion_status", ""),
        "final_mc_efficiency_promoted_rows": final_efficiency_promotion.get("promoted_rows", 0),
        "final_mc_event_efficiency_promoted_rows": final_efficiency_promotion.get(
            "event_efficiency_promoted_rows", 0
        ),
        "final_mc_d0_efficiency_promoted_rows": final_efficiency_promotion.get(
            "d0_efficiency_promoted_rows", 0
        ),
        "approved_signal_mc_manifest_slots": manifest["approved_final_manifest_slots"],
        "required_signal_mc_manifest_slots": manifest["required_manifest_slots"],
        "generic_substitution_blocked_slots": manifest["generic_substitution_blocked_slots"],
        "production_identity_mismatch_rows": production_identity["large_vs_official_mismatch_rows"],
        "denominator_readiness_slot_rows": denominator_readiness["manifest_slot_rows"],
        "denominator_readiness_candidate_dataset_slots": denominator_readiness[
            "slots_with_candidate_dataset"
        ],
        "denominator_readiness_content_evidence_slots": denominator_readiness[
            "slots_with_required_content_evidence"
        ],
        "denominator_readiness_xrootd_ok_slots": denominator_readiness[
            "slots_with_xrootd_first_file_ok"
        ],
        "denominator_readiness_final_ready_slots": denominator_readiness[
            "slots_ready_for_final_denominator_production"
        ],
        "denominator_readiness_generic_blocked_slots": denominator_readiness[
            "generic_substitution_blocked_slots"
        ],
        "denominator_readiness_identity_blocked_slots": denominator_readiness[
            "production_identity_blocked_slots"
        ],
        "denominator_readiness_pthat0_blocked_slots": denominator_readiness[
            "pthat0_role_blocked_slots"
        ],
        "event_efficiency_ready_bins": event_preflight["ready_bin_rows"],
        "event_efficiency_blocked_bins": event_preflight["blocked_bin_rows"],
        "event_efficiency_missing_fields": event_preflight["missing_required_field_count"],
        "d0_efficiency_ready_bins": d0_preflight["ready_bin_rows"],
        "d0_efficiency_blocked_bins": d0_preflight["blocked_bin_rows"],
        "d0_efficiency_missing_fields": d0_preflight["missing_required_field_count"],
        "total_efficiency_missing_fields": (
            event_preflight["missing_required_field_count"] + d0_preflight["missing_required_field_count"]
        ),
        "outputs": {
            "audit_csv": rel(OUT_CSV),
            "summary_json": rel(OUT_SUMMARY),
            "dashboard_png": rel(OUT_DASHBOARD),
        },
        "source_links": {key: rel(path) for key, path in source_paths.items()},
        "source_sha256": {key: sha256(path) for key, path in source_paths.items()},
        "remaining_blockers": (
            [
                "Fold MC efficiency closure/reweighting variations into the systematic-uncertainty input."
            ]
            if final_eff_promoted
            else [
                "Produce final inclusive generated-D0 denominator sidecars.",
                "Produce final selected-event and selected-candidate numerator sidecars.",
                "Derive event-efficiency and D0-efficiency maps with uncertainties, source files, and hashes.",
                "Propagate D0 pT/y and nTrack reweighting closure/systematic variations.",
                "Fill strict correction-stack efficiency fields and rerun preflight.",
            ]
        ),
    }
    make_dashboard(rows, event_eff, d0_reco, final_stack_eff_proxy, event_preflight, d0_preflight, summary)
    summary["outputs"]["dashboard_sha256"] = sha256(OUT_DASHBOARD)
    summary["audit_csv_sha256"] = sha256(OUT_CSV)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
