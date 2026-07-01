#!/usr/bin/env python3
"""Build and validate the CMSAN-24-063 reproduction note package."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
LOCAL_CACHE_DIR = WORKDIR / "tmp" / "analysis_note_build_cache"
MPLCONFIG_DIR = LOCAL_CACHE_DIR / "matplotlib"
XDG_CACHE_DIR = LOCAL_CACHE_DIR / "xdg"
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

from PIL import Image, ImageDraw
from pypdf import PdfReader


NOTE_DIR = WORKDIR / "output" / "analysis_note"
TEX = NOTE_DIR / "cmsan_24_063_reproduction_draft.tex"
BUILD_DIR = NOTE_DIR / "build"
BUILD_PDF = BUILD_DIR / "cmsan_24_063_reproduction_draft.pdf"
PDF = NOTE_DIR / "cmsan_24_063_reproduction_draft.pdf"
SHA = NOTE_DIR / "cmsan_24_063_reproduction_draft.sha256.txt"
META = NOTE_DIR / "cmsan_24_063_reproduction_draft.meta.json"
RENDER_DIR = NOTE_DIR / "rendered_final"
CONTACT_SHEET = RENDER_DIR / "contact_sheet.png"
CROSS_SECTION_PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"
CROSS_SECTION_PREFLIGHT_REPORT = NOTE_DIR / "final_cross_section_preflight_report.csv"
FINAL_CROSS_SECTION_TABLE = NOTE_DIR / "final_cross_sections.csv"
FINAL_CROSS_SECTION_PLOT = NOTE_DIR / "final_cross_sections_by_topology.png"
FINAL_CROSS_SECTION_NOTE_TABLE = NOTE_DIR / "final_cross_sections_note_table.tex"
FINAL_CROSS_SECTION_NOTE_TABLE_SUMMARY = (
    NOTE_DIR / "final_cross_sections_note_table_summary.json"
)
CORRECTION_STACK_READINESS_SUMMARY = NOTE_DIR / "final_correction_stack_readiness_summary.json"
CORRECTION_STACK_READINESS_MATRIX = NOTE_DIR / "final_correction_stack_readiness_matrix.csv"
CORRECTION_STACK_BLOCKER_SUMMARY = NOTE_DIR / "final_correction_stack_blocker_summary.csv"
NORMALIZATION_AUDIT_SUMMARY = NOTE_DIR / "final_normalization_audit_summary.json"
PTHAT_AUDIT_SUMMARY = NOTE_DIR / "final_mc_pthat_stitching_audit_summary.json"
TRIGGER_LUMI_AUDIT_SUMMARY = NOTE_DIR / "final_trigger_lumi_audit_summary.json"
FIGURE005_TRIGGER_READINESS_SUMMARY = NOTE_DIR / "figure005_trigger_map_readiness_summary.json"
FIGURE005_TRIGGER_READINESS_AUDIT = NOTE_DIR / "figure005_trigger_map_readiness_audit.csv"
FIGURE005_TRIGGER_OCCUPANCY = NOTE_DIR / "figure005_trigger_bit_occupancy_by_bin.csv"
FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY = (
    NOTE_DIR / "figure005_trigger_lumi_promotion_gate_summary.json"
)
FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_AUDIT = (
    NOTE_DIR / "figure005_trigger_lumi_promotion_gate_audit.csv"
)
FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_DASHBOARD = (
    WORKDIR / "plots" / "figure_005" / "figure005_trigger_lumi_promotion_gate_dashboard.png"
)
FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_trigger_lumi_prescale_input_promotion_summary.json"
)
FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT = (
    NOTE_DIR / "final_trigger_lumi_prescale_input_promotion_audit.csv"
)
FIGURE010_PROCESS_LABEL_SUMMARY = NOTE_DIR / "figure010_process_label_readiness_summary.json"
FIGURE010_PROCESS_LABEL_AUDIT = NOTE_DIR / "figure010_process_label_readiness_audit.csv"
FIGURE010_DIRECT_HFEMAX_HIST = NOTE_DIR / "figure010_direct_hfemax_histograms.csv"
HF_THRESHOLD_SCAN_COVERAGE_SUMMARY = NOTE_DIR / "hf_threshold_scan_coverage_summary.json"
HF_THRESHOLD_SCAN_COVERAGE_AUDIT = NOTE_DIR / "hf_threshold_scan_coverage_audit.csv"
FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY = (
    NOTE_DIR / "final_hf_threshold_systematic_summary.json"
)
FINAL_HF_THRESHOLD_SYSTEMATIC_AUDIT = NOTE_DIR / "final_hf_threshold_systematic_audit.csv"
FINAL_HF_THRESHOLD_SYSTEMATIC_NOTE_TABLE = (
    NOTE_DIR / "final_hf_threshold_systematic_note_table.csv"
)
RUN_PERIOD_AUDIT_SUMMARY = NOTE_DIR / "final_run_period_operational_audit_summary.json"
SYSTEMATIC_SCAFFOLD_SUMMARY = NOTE_DIR / "final_systematic_uncertainty_scaffold_summary.json"
PAPER_SYSTEMATIC_TARGET_SUMMARY = NOTE_DIR / "paper_systematic_uncertainty_targets_summary.json"
PAPER_SYSTEMATIC_TARGET_CSV = NOTE_DIR / "paper_systematic_uncertainty_targets.csv"
PAPER_SYSTEMATIC_TARGET_DASHBOARD = (
    WORKDIR / "plots" / "figure_053_055" / "paper_systematic_uncertainty_targets_dashboard.png"
)
THEORY_SCAFFOLD_SUMMARY = NOTE_DIR / "final_theory_prediction_scaffold_summary.json"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
VANDERBILT_SOURCE_ACCESS_DIR = (
    RUN_DIR / "parallel_agents" / "vanderbilt_source_reforest_access_20260619"
)
VANDERBILT_SOURCE_ACCESS_SUMMARY = (
    VANDERBILT_SOURCE_ACCESS_DIR / "vanderbilt_reforest_access_summary.json"
)
VANDERBILT_SOURCE_ACCESS_CLASSIFICATION = (
    VANDERBILT_SOURCE_ACCESS_DIR / "vanderbilt_reforest_manifest_classification.tsv"
)
VANDERBILT_SOURCE_ACCESS_SELECTED = (
    VANDERBILT_SOURCE_ACCESS_DIR / "vanderbilt_reforest_selected_20260212_sources.tsv"
)
VANDERBILT_SOURCE_ACCESS_ROOT_MANIFEST = (
    VANDERBILT_SOURCE_ACCESS_DIR
    / "vanderbilt_reforest_20260212_root_file_manifest_20260619.sorted.tsv"
)
VANDERBILT_SOURCE_ACCESS_ROOT_COUNTS = (
    VANDERBILT_SOURCE_ACCESS_DIR
    / "vanderbilt_reforest_20260212_root_file_counts_20260619.sorted.tsv"
)
VANDERBILT_SOURCE_ACCESS_ROOT_SCHEMA_PROBE = (
    VANDERBILT_SOURCE_ACCESS_DIR / "vanderbilt_reforest_20260212_root_schema_probe_20260619.csv"
)
VANDERBILT_SOURCE_ACCESS_ROOT_SCHEMA_PROBE_SUMMARY = (
    VANDERBILT_SOURCE_ACCESS_DIR
    / "vanderbilt_reforest_20260212_root_schema_probe_20260619_summary.json"
)
VANDERBILT_SOURCE_ACCESS_DASHBOARD = (
    WORKDIR / "plots" / "figure_067_069" / "vanderbilt_source_reforest_access_dashboard.png"
)
REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY = (
    RUN_DIR / "parallel_agents" / "remote_bril_good_zdc_lumi" / "remote_bril_good_zdc_lumi_summary.json"
)
REMOTE_BRIL_GOOD_ZDC_LUMI_TYPE_SUMMARY = (
    RUN_DIR
    / "parallel_agents"
    / "remote_bril_good_zdc_lumi"
    / "remote_bril_good_zdc_lumi_type_summary.csv"
)
REMOTE_BRIL_GOOD_ZDC_LUMI_MISSING_LS = (
    RUN_DIR
    / "parallel_agents"
    / "remote_bril_good_zdc_lumi"
    / "remote_bril_good_zdc_lumi_missing_lumisections.csv"
)
PTHAT_SOURCE_RECONCILIATION_SUMMARY = (
    RUN_DIR
    / "parallel_agents"
    / "mc_pthat_source_reconciliation"
    / "mc_pthat_source_reconciliation_summary.json"
)
PTHAT_SOURCE_RECONCILIATION_CANDIDATES = (
    RUN_DIR
    / "parallel_agents"
    / "mc_pthat_source_reconciliation"
    / "mc_pthat_source_reconciliation_candidates.csv"
)
PTHAT_SOURCE_RECONCILIATION_QUERIES = (
    RUN_DIR
    / "parallel_agents"
    / "mc_pthat_source_reconciliation"
    / "mc_pthat_source_reconciliation_queries.csv"
)
PTHAT_GENERIC_COMPATIBILITY_SUMMARY = (
    DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_summary.json"
)
PTHAT_GENERIC_COMPATIBILITY_CSV = (
    DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_audit.csv"
)
PTHAT_GENERIC_COMPATIBILITY_DASHBOARD = (
    WORKDIR
    / "plots"
    / "figure_067_069"
    / "mc_pthat_generic_candidate_compatibility_dashboard.png"
)
SIGNAL_MC_MANIFEST_DECISION_SUMMARY = (
    DERIVED_DIR / "signal_mc_manifest_decision_summary.json"
)
SIGNAL_MC_MANIFEST_DECISION_CSV = (
    DERIVED_DIR / "signal_mc_manifest_decision_audit.csv"
)
SIGNAL_MC_MANIFEST_DECISION_DASHBOARD = (
    WORKDIR
    / "plots"
    / "figure_067_069"
    / "signal_mc_manifest_decision_dashboard.png"
)
SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY = (
    DERIVED_DIR / "signal_mc_production_identity_reconciliation_summary.json"
)
SIGNAL_MC_PRODUCTION_IDENTITY_CSV = (
    DERIVED_DIR / "signal_mc_production_identity_reconciliation_audit.csv"
)
SIGNAL_MC_PRODUCTION_IDENTITY_DASHBOARD = (
    WORKDIR
    / "plots"
    / "figure_067_069"
    / "signal_mc_production_identity_reconciliation_dashboard.png"
)
SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY = (
    DERIVED_DIR / "signal_mc_denominator_readiness_summary.json"
)
SIGNAL_MC_DENOMINATOR_READINESS_CSV = (
    DERIVED_DIR / "signal_mc_denominator_readiness_audit.csv"
)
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
SIGNAL_MC_DENOMINATOR_READINESS_COLUMNS = [
    "manifest_slot_id",
    "required_beam",
    "pthat_min_GeV",
    "candidate_dataset_role",
    "candidate_dataset",
    "candidate_xrootd_first_file_status",
    "manifest_decision_status",
    "production_identity_status",
    "candidate_to_large_D0_event_ratio",
    "candidate_to_official_filtered_event_ratio",
    "official_to_large_D0_xsec_ratio",
    "edm_content_evidence_status",
    "required_signal_content_present",
    "required_signal_content_total",
    "has_gen_particles",
    "has_packed_pf_candidates",
    "has_lost_tracks",
    "has_trigger_results",
    "has_heavyion",
    "denominator_production_state",
    "selected_numerator_state",
    "promotion_status",
    "blocking_gap",
    "next_action",
]
TWIKI_2024_OFFICIAL_MC_MANIFEST_COLUMNS = [
    "twiki_block",
    "source_role",
    "promptness",
    "photon_beam",
    "pthat_min_GeV",
    "primary_dataset",
    "processing_string",
    "data_tier",
    "das_dataset",
    "forest_path",
    "skim_path",
    "config_url",
    "twiki_source_status",
    "final_manifest_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]
LUMI_PRESCALE_SOURCE_PROBE_DIR = RUN_DIR / "parallel_agents" / "lumi_prescale_source_probe"
LUMI_PRESCALE_SOURCE_PROBE_SUMMARY = (
    LUMI_PRESCALE_SOURCE_PROBE_DIR / "lumi_prescale_source_probe_summary.json"
)
LUMI_PRESCALE_SOURCE_PROBE_CHECKS = (
    LUMI_PRESCALE_SOURCE_PROBE_DIR / "lumi_prescale_source_probe_checks.csv"
)
FIGURE005_DENOMINATOR_PROBE_DIR = RUN_DIR / "parallel_agents" / "fig005_denominator_probe"
FIGURE005_DENOMINATOR_SOURCE_SUMMARY = (
    FIGURE005_DENOMINATOR_PROBE_DIR / "denominator_source_summary.json"
)
FIGURE005_DENOMINATOR_SOURCE_CANDIDATES = (
    FIGURE005_DENOMINATOR_PROBE_DIR / "denominator_source_candidates.csv"
)
FIGURE005_DENOMINATOR_TRIGGER_INVENTORY = (
    FIGURE005_DENOMINATOR_PROBE_DIR / "trigger_path_inventory.json"
)
FIGURE005_DENOMINATOR_OPEN_QUESTIONS = FIGURE005_DENOMINATOR_PROBE_DIR / "open_questions.md"
FIGURE005_DENOMINATOR_EVENT_PROBE_DIR = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_event_probe"
)
FIGURE005_DENOMINATOR_EVENT_SUMMARY = (
    FIGURE005_DENOMINATOR_EVENT_PROBE_DIR / "event_readout_summary.json"
)
FIGURE005_DENOMINATOR_EVENT_ROWS = (
    FIGURE005_DENOMINATOR_EVENT_PROBE_DIR / "event_readout_events.csv"
)
FIGURE005_DENOMINATOR_TRIGGER_ROWS = (
    FIGURE005_DENOMINATOR_EVENT_PROBE_DIR / "event_readout_trigger_paths.csv"
)
EMD_PILEUP_READINESS_SUMMARY = DERIVED_DIR / "emd_pileup_correction_readiness_summary.json"
EMD_PILEUP_READINESS_BIN_SUMMARY = DERIVED_DIR / "emd_pileup_correction_readiness_bin_summary.csv"
NGAMMA_HFMINUS_THRESHOLD_SUMMARY = DERIVED_DIR / "ngamma_hfminus_threshold_scan_summary.json"
NGAMMA_HFMINUS_THRESHOLD_SCAN = DERIVED_DIR / "ngamma_hfminus_raw_yield_threshold_scan_summary.csv"
NGAMMA_HFMINUS_THRESHOLD_HIST = DERIVED_DIR / "ngamma_hfminus_raw_yield_threshold_scan_mass_histograms.csv"
NGAMMA_HFMINUS_THRESHOLD_METRICS = DERIVED_DIR / "ngamma_hfminus_threshold_scan_metrics.csv"
REFOREST_ZDC_L1_SCHEMA_SUMMARY = DERIVED_DIR / "figure070_072_reforest_zdc_l1_schema_audit_summary.json"
REFOREST_ZDC_L1_BRANCH_AUDIT = DERIVED_DIR / "figure070_072_reforest_zdc_l1_schema_branch_audit.csv"
REFOREST_ZDC_L1_SEED_AUDIT = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_coverage_audit.csv"
REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY = (
    DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values_summary.json"
)
REFOREST_ZDC_L1_EVENT_VALUES = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values.csv"
REFOREST_ZDC_L1_EVENT_VALUE_FILE = (
    DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_value_file_summary.csv"
)
REFOREST_ZDC_L1_EVENT_VALUE_DASHBOARD = (
    WORKDIR
    / "plots"
    / "figure_070_072"
    / "figure070_072_reforest_zdc_l1_seed_event_values_dashboard.png"
)
FIGURE005_SEED_LEADING_TRACK_SUMMARY = (
    DERIVED_DIR / "figure005_seed_leading_track_diagnostic_summary.json"
)
D0_SKIM_NTRACK_SIDECAR_SUMMARY = DERIVED_DIR / "figure017_018_d0_skim_ntrack_sidecar_summary.json"
D0_SKIM_NTRACK_SIDECAR_EVENT = DERIVED_DIR / "figure017_018_d0_skim_ntrack_sidecar_event_summary.csv"
D0_SKIM_NTRACK_SIDECAR_HIST = DERIVED_DIR / "figure017_018_d0_skim_ntrack_sidecar_histograms.csv"
REFOREST_EVENT_MAP_EXACT55 = DERIVED_DIR / "figure017_018_primary_reforest_event_file_map_rescue_exact55.csv"
REFOREST_EVENT_MAP_EXACT55_SUMMARY = (
    DERIVED_DIR / "figure017_018_primary_reforest_event_file_map_rescue_exact55_summary.json"
)
REFOREST_TRACK_SUMMARY_EXACT55 = (
    DERIVED_DIR / "figure017_018_reforest_track_histograms_summary_rescue_exact55.json"
)
REFOREST_TRACK_EVENT_EXACT55 = (
    DERIVED_DIR / "figure017_018_reforest_track_event_summary_rescue_exact55.csv"
)
REFOREST_TRACK_FILE_EXACT55 = (
    DERIVED_DIR / "figure017_018_reforest_track_file_summary_rescue_exact55.csv"
)
REFOREST_TRACK_HIST_EXACT55 = (
    DERIVED_DIR / "figure017_018_reforest_track_histograms_rescue_exact55.csv"
)
REFOREST_TRACK_DASHBOARD_EXACT55 = (
    WORKDIR
    / "plots"
    / "figure_017_018"
    / "figure_017_018_reforest_track_diagnostic_rescue_exact55.png"
)
MINIAOD_PACKED_CANDIDATE_SUMMARY = DERIVED_DIR / "figure017_018_data_packed_candidate_summary.json"
MINIAOD_PACKED_CANDIDATE_EVENT = DERIVED_DIR / "figure017_018_data_packed_candidate_event_summary.csv"
MINIAOD_PACKED_CANDIDATE_FILE = DERIVED_DIR / "figure017_018_data_packed_candidate_file_summary.csv"
MINIAOD_PACKED_CANDIDATE_HIST = DERIVED_DIR / "figure017_018_data_packed_candidate_histograms.csv"
MINIAOD_PACKED_CANDIDATE_DASHBOARD = (
    WORKDIR / "plots" / "figure_017_018" / "figure017_018_miniaod_packed_candidate_scan_dashboard.png"
)
MINIAOD_EXHAUSTIVE_MAP_SUMMARY = (
    DERIVED_DIR / "figure017_018_data_miniaod_file_map_exhaustive_summary.json"
)
MINIAOD_EXHAUSTIVE_MAP = DERIVED_DIR / "figure017_018_data_miniaod_file_map_exhaustive.csv"
MINIAOD_REFOREST_PRIMARY_MAP_SUMMARY = (
    DERIVED_DIR / "figure017_018_data_miniaod_file_map_reforest_primary_exact39_summary.json"
)
MINIAOD_REFOREST_PRIMARY_MAP = (
    DERIVED_DIR / "figure017_018_data_miniaod_file_map_reforest_primary_exact39.csv"
)
MINIAOD_PACKED_CANDIDATE_RESCUE_SUMMARY = (
    DERIVED_DIR / "figure017_018_data_packed_candidate_summary_reforest_primary_exact39.json"
)
MINIAOD_PACKED_CANDIDATE_RESCUE_EVENT = (
    DERIVED_DIR / "figure017_018_data_packed_candidate_event_summary_reforest_primary_exact39.csv"
)
MINIAOD_PACKED_CANDIDATE_RESCUE_FILE = (
    DERIVED_DIR / "figure017_018_data_packed_candidate_file_summary_reforest_primary_exact39.csv"
)
MINIAOD_PACKED_CANDIDATE_RESCUE_HIST = (
    DERIVED_DIR / "figure017_018_data_packed_candidate_histograms_reforest_primary_exact39.csv"
)
MINIAOD_PACKED_CANDIDATE_RESCUE_DASHBOARD = (
    WORKDIR
    / "plots"
    / "figure_017_018"
    / "figure017_018_miniaod_packed_candidate_reforest_primary_exact39_dashboard.png"
)
RAW_YIELD_ALL_BIN_SUMMARY = DERIVED_DIR / "d0_final_style_raw_yield_all_bins_diagnostic_summary.csv"
RAW_YIELD_FIT_QUALITY_SUMMARY = NOTE_DIR / "raw_yield_fit_quality_summary.json"
RAW_YIELD_FIT_QUALITY_AUDIT = NOTE_DIR / "raw_yield_fit_quality_audit.csv"
RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY = (
    NOTE_DIR / "raw_yield_diagnostic_validation_sidecar_summary.json"
)
RAW_YIELD_DIAGNOSTIC_VALIDATION_CSV = NOTE_DIR / "raw_yield_diagnostic_validation_sidecar.csv"
RAW_YIELD_DIAGNOSTIC_VALIDATION_DASHBOARD = (
    WORKDIR / "plots" / "figure_032_036" / "raw_yield_diagnostic_validation_sidecar_dashboard.png"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_CSV = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_diagnostic.csv"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_diagnostic_summary.json"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_FIT_OBJECTS = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_diagnostic_fit_objects.json"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_DASHBOARD = (
    WORKDIR / "plots" / "figure_032_036" / "local_d0_skim_topology_raw_yield_diagnostic.png"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_CSV = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_scan.csv"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_scan_summary.json"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_DASHBOARD = (
    WORKDIR / "plots" / "figure_032_036" / "local_d0_skim_topology_raw_yield_systematic_scan.png"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_CSV = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_envelope.csv"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_envelope_summary.json"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_DASHBOARD = (
    WORKDIR / "plots" / "figure_032_036" / "local_d0_skim_topology_raw_yield_systematic_envelope.png"
)
RAW_YIELD_PROMOTION_GATE_SUMMARY = NOTE_DIR / "raw_yield_promotion_gate_summary.json"
RAW_YIELD_PROMOTION_GATE_AUDIT = NOTE_DIR / "raw_yield_promotion_gate_audit.csv"
RAW_YIELD_PROMOTION_GATE_DASHBOARD = (
    WORKDIR / "plots" / "figure_032_036" / "raw_yield_promotion_gate_dashboard.png"
)
LOCAL_PTHAT0_EFFICIENCY_SUMMARY = DERIVED_DIR / "local_pthat0_event_efficiency_diagnostic_summary.json"
LOCAL_PTHAT0_EFFICIENCY_BIN_SUMMARY = DERIVED_DIR / "local_pthat0_event_efficiency_bin_summary.csv"
LOCAL_PTHAT0_EFFICIENCY_STAGE_SUMMARY = DERIVED_DIR / "local_pthat0_event_efficiency_stage_summary.csv"
LOCAL_PTHAT0_PROMPT_SUMMARY = DERIVED_DIR / "local_pthat0_prompt_fraction_diagnostic_summary.json"
LOCAL_PTHAT0_PROMPT_CSV = DERIVED_DIR / "local_pthat0_prompt_fraction_diagnostic_summary.csv"
LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY = DERIVED_DIR / "local_pthat0_dca_template_readiness_summary.json"
LOCAL_PTHAT0_DCA_TEMPLATE_CSV = DERIVED_DIR / "local_pthat0_dca_template_readiness_summary.csv"
LOCAL_PTHAT0_DCA_TEMPLATE_HIST = DERIVED_DIR / "local_pthat0_dca_template_readiness_histograms.csv"
LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY = (
    DERIVED_DIR / "local_pthat0_dca_prompt_fraction_fit_diagnostic_summary.json"
)
LOCAL_PTHAT0_DCA_PROMPT_FIT_CSV = (
    DERIVED_DIR / "local_pthat0_dca_prompt_fraction_fit_diagnostic.csv"
)
LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY = (
    DERIVED_DIR / "local_d0_skim_topology_dca_prompt_fraction_fit_diagnostic_summary.json"
)
LOCAL_TOPOLOGY_DCA_PROMPT_FIT_CSV = (
    DERIVED_DIR / "local_d0_skim_topology_dca_prompt_fraction_fit_diagnostic.csv"
)
LOCAL_TOPOLOGY_DCA_PROMPT_FIT_HIST = (
    DERIVED_DIR / "local_d0_skim_topology_dca_prompt_fraction_fit_histograms.csv"
)
LOCAL_TOPOLOGY_DCA_PROMPT_FIT_PLOT = (
    WORKDIR / "plots" / "figure_050_052" / "local_d0_skim_topology_dca_prompt_fraction_fit_diagnostic.png"
)
PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY = (
    NOTE_DIR / "prompt_fraction_dca_promotion_gate_summary.json"
)
PROMPT_FRACTION_DCA_PROMOTION_GATE_AUDIT = (
    NOTE_DIR / "prompt_fraction_dca_promotion_gate_audit.csv"
)
PROMPT_FRACTION_DCA_PROMOTION_GATE_DASHBOARD = (
    WORKDIR / "plots" / "figure_050_052" / "prompt_fraction_dca_promotion_gate_dashboard.png"
)
FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_SUMMARY = (
    NOTE_DIR / "final_dls3d_prompt_fraction_validation_summary.json"
)
FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_AUDIT = (
    NOTE_DIR / "final_dls3d_prompt_fraction_validation_audit.csv"
)
FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_BIN_AUDIT = (
    NOTE_DIR / "final_dls3d_prompt_fraction_validation_bin_audit.csv"
)
FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_NOTE = (
    NOTE_DIR / "final_dls3d_prompt_fraction_validation_note.md"
)
FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_DASHBOARD = (
    WORKDIR / "plots" / "figure_050_052" / "final_dls3d_prompt_fraction_validation_dashboard.png"
)
LOCAL_PTHAT0_D0_RECO_SUMMARY = DERIVED_DIR / "local_pthat0_d0_reco_efficiency_diagnostic_summary.json"
LOCAL_PTHAT0_D0_RECO_CSV = DERIVED_DIR / "local_pthat0_d0_reco_efficiency_diagnostic_summary.csv"
LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_SUMMARY = (
    DERIVED_DIR / "local_pthat0_final_stack_efficiency_proxy_map_summary.json"
)
LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_CSV = (
    DERIVED_DIR / "local_pthat0_final_stack_efficiency_proxy_map.csv"
)
LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_DASHBOARD = (
    WORKDIR / "plots" / "figure_020" / "local_pthat0_final_stack_efficiency_proxy_map.png"
)
LOCAL_PTHAT0_REWEIGHT_SUMMARY = DERIVED_DIR / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.json"
LOCAL_PTHAT0_REWEIGHT_CSV = DERIVED_DIR / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.csv"
EFFICIENCY_PROMOTION_GATE_SUMMARY = NOTE_DIR / "efficiency_promotion_gate_summary.json"
EFFICIENCY_PROMOTION_GATE_AUDIT = NOTE_DIR / "efficiency_promotion_gate_audit.csv"
EFFICIENCY_PROMOTION_GATE_DASHBOARD = (
    WORKDIR / "plots" / "figure_020" / "efficiency_promotion_gate_dashboard.png"
)
FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_mc_efficiency_input_promotion_summary.json"
)
FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT = (
    NOTE_DIR / "final_mc_efficiency_input_promotion_audit.csv"
)
FINAL_MC_EFFICIENCY_SYSTEMATIC_SUMMARY = (
    NOTE_DIR / "final_mc_efficiency_systematic_sidecar_summary.json"
)
FINAL_MC_EFFICIENCY_SYSTEMATIC_AUDIT = (
    NOTE_DIR / "final_mc_efficiency_systematic_sidecar.csv"
)
FINAL_MC_EFFICIENCY_SYSTEMATIC_NOTE_TABLE = (
    NOTE_DIR / "final_mc_efficiency_systematic_note_table.csv"
)
FINAL_MC_EFFICIENCY_SYSTEMATIC_DASHBOARD = (
    WORKDIR / "plots" / "figure_020" / "final_mc_efficiency_systematic_sidecar_dashboard.png"
)
LOCAL_PTHAT0_TRACK_MULTIPLICITY_SUMMARY = (
    DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.json"
)
LOCAL_PTHAT0_TRACK_MULTIPLICITY_CSV = (
    DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.csv"
)
LOCAL_PTHAT0_TRACK_MULTIPLICITY_HIST = (
    DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_histograms.csv"
)
KINEMATIC_THEORY_SUMMARY = DERIVED_DIR / "figure073_075_kinematic_theory_readiness_summary.json"
KINEMATIC_THEORY_SAMPLE_AUDIT = DERIVED_DIR / "figure073_075_kinematic_theory_sample_audit.csv"
KINEMATIC_THEORY_BRANCH_AUDIT = DERIVED_DIR / "figure073_075_kinematic_theory_branch_audit.csv"
KINEMATIC_THEORY_BIN_COVERAGE = DERIVED_DIR / "figure073_075_local_pthat0_d0_kinematic_bin_coverage.csv"
HYDJET_CONTAMINATION_SUMMARY = DERIVED_DIR / "figure019_hydjet_contamination_readiness_summary.json"
HYDJET_DATASET_AUDIT = DERIVED_DIR / "figure019_hydjet_dataset_readiness_audit.csv"
HYDJET_PROBE_SUMMARY = DERIVED_DIR / "figure019_hydjet_genhi_probe_summary.csv"
HYDJET_READINESS_GATE = DERIVED_DIR / "figure019_hydjet_contamination_readiness_gate_audit.csv"
FINAL_INTERPRETATION_SIDECAR_SUMMARY = NOTE_DIR / "final_interpretation_sidecar_summary.json"
FINAL_INTERPRETATION_SIDECAR_AUDIT = NOTE_DIR / "final_interpretation_sidecar_audit.csv"
FINAL_INTERPRETATION_SIDECAR_NOTE_TABLE = NOTE_DIR / "final_interpretation_sidecar_note_table.csv"
FINAL_INTERPRETATION_SYMMETRY = NOTE_DIR / "final_symmetry_ratio_diagnostic.csv"
FINAL_SYSTEMATIC_SOURCE_SCAFFOLD = NOTE_DIR / "final_systematic_source_scaffold.csv"
FINAL_SYSTEMATIC_BIN_SCAFFOLD = NOTE_DIR / "final_systematic_bin_scaffold.csv"
FINAL_THEORY_COMPONENT_SCAFFOLD = NOTE_DIR / "final_theory_component_scaffold.csv"
FINAL_THEORY_BIN_SCAFFOLD = NOTE_DIR / "final_theory_bin_scaffold.csv"
FINAL_RUN_PERIOD_OPERATIONAL_AUDIT = NOTE_DIR / "final_run_period_operational_audit.csv"
FINAL_RUN_PERIOD_JSON_SUMMARY = NOTE_DIR / "final_run_period_certification_json_summary.csv"

REFOREST_ZDC_L1_BRANCH_COLUMNS = [
    "audit_group",
    "short_name",
    "tree_path",
    "branch_name",
    "present_in_schema",
    "required_for",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

REFOREST_ZDC_L1_SEED_COLUMNS = [
    "run",
    "lumi",
    "event",
    "primary_dataset",
    "source_file",
    "xrootd_url",
    "track_entry",
    "processing_status",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "figure_017_candidate_count",
    "figure_018_candidate_count",
    "min_hfemax_plus",
    "max_hfemax_plus",
    "min_d0_pt",
    "max_d0_pt",
    "min_d0_y",
    "max_d0_y",
    "total_tracks",
    "charged_tracks",
    "high_purity_tracks",
    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
    "good_zdc_window_status",
    "zdc_l1_event_content_status",
    "promotion_status",
    "blocking_gap",
]

REFOREST_ZDC_L1_EVENT_VALUE_COLUMNS = [
    "run",
    "lumi",
    "event",
    "primary_dataset",
    "source_file",
    "xrootd_url",
    "track_entry",
    "processing_status",
    "same_entry_identity_status",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
    "leading_hp_track_pt",
    "leading_hp_track_eta",
    "leading_selected_hp_track_pt_abs_eta_lt_2p4",
    "leading_selected_hp_track_eta_abs_eta_lt_2p4",
    "hi_zdc_plus",
    "hi_zdc_minus",
    "offline_zdc_value_status",
    "offline_zdc_topology",
    "hlt_zdc1nor_lowpt",
    "hlt_zdc1nor_lowpt_prescale_num",
    "hlt_zdc1nor_lowpt_prescale_den",
    "hlt_zdc1nor_minpixel",
    "hlt_zdc1nor_minpixel_prescale_num",
    "hlt_zdc1nor_minpixel_prescale_den",
    "hlt_singlejet8_zdc1nxor",
    "hlt_singlejet8_zdc1nxor_prescale_num",
    "hlt_singlejet8_zdc1nxor_prescale_den",
    "hlt_singlejet8_zdc1nasymxor",
    "hlt_singlejet8_zdc1nasymxor_prescale_num",
    "hlt_singlejet8_zdc1nasymxor_prescale_den",
    "l1_zdcp22",
    "l1_zdcp22_prescale",
    "l1_zdcm22",
    "l1_zdcm22_prescale",
    "l1_zdcp28",
    "l1_zdcp28_prescale",
    "l1_zdcm28",
    "l1_zdcm28_prescale",
    "l1_zdc1n_or_bptxand",
    "l1_zdc1n_or_bptxand_prescale",
    "l1_zdc1n_xor_hf1_bptxand",
    "l1_zdc1n_xor_hf1_bptxand_prescale",
    "l1_zdc1n_asymxor_hf1_bptxand",
    "l1_zdc1n_asymxor_hf1_bptxand_prescale",
    "filter_primary_vertex",
    "filter_cluster_compatibility",
    "filter_zdc_0n_and",
    "filter_zdc_0n_or",
    "filter_zdc_1n_or",
    "filter_zdc_xor",
    "promotion_status",
    "blocking_gap",
]

REFOREST_ZDC_L1_EVENT_VALUE_FILE_COLUMNS = [
    "source_file",
    "xrootd_url",
    "open_status",
    "events_requested",
    "events_processed",
    "last_error",
]

D0_SKIM_NTRACK_EVENT_COLUMNS = [
    "run",
    "lumi",
    "event",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "figure_017_candidate_count",
    "figure_018_candidate_count",
    "min_hfemax_plus",
    "max_hfemax_plus",
    "min_d0_pt",
    "max_d0_pt",
    "min_d0_y",
    "max_d0_y",
    "local_candidate_rows",
    "unique_ntrack_values",
    "nTrackInAcceptanceHP",
    "local_match_status",
    "reforest_processing_status",
    "reforest_selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
    "reforest_ntrack_agreement_status",
    "promotion_status",
    "blocking_gap",
]

D0_SKIM_NTRACK_HIST_COLUMNS = [
    "figure_id",
    "observable",
    "bin_low",
    "bin_high",
    "raw_count",
    "unit_normalized_count",
    "denominator_raw_count",
    "object_selection",
    "source_scope",
]

REFOREST_EVENT_MAP_COLUMNS = [
    "run",
    "lumi",
    "event",
    "primary_dataset",
    "source_file",
    "xrootd_url",
    "track_tree",
    "track_entry",
    "dfinder_tree",
    "dfinder_same_entry_status",
    "dfinder_dsize",
    "matched_branch_names",
    "match_status",
    "duplicate_status",
    "source_entry",
    "lumi_lookup_status",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "figure_017_candidate_count",
    "figure_018_candidate_count",
    "figure_017_candidate_indices",
    "figure_018_candidate_indices",
    "min_hfemax_plus",
    "max_hfemax_plus",
    "min_mass",
    "max_mass",
    "min_d0_pt",
    "max_d0_pt",
    "min_d0_y",
    "max_d0_y",
    "event_map_component",
]

REFOREST_TRACK_EVENT_COLUMNS = [
    "run",
    "lumi",
    "event",
    "primary_dataset",
    "source_file",
    "xrootd_url",
    "track_tree",
    "track_entry",
    "processing_status",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "figure_017_candidate_count",
    "figure_018_candidate_count",
    "min_hfemax_plus",
    "max_hfemax_plus",
    "min_d0_pt",
    "max_d0_pt",
    "min_d0_y",
    "max_d0_y",
    "total_tracks",
    "charged_tracks",
    "high_purity_tracks",
    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
]

REFOREST_TRACK_HIST_COLUMNS = [
    "figure_id",
    "observable",
    "bin_low",
    "bin_high",
    "raw_count",
    "unit_normalized_count",
    "denominator_raw_count",
    "object_selection",
]

REFOREST_TRACK_FILE_COLUMNS = [
    "source_file",
    "xrootd_url",
    "open_status",
    "track_tree_status",
    "events_requested",
    "events_processed",
    "last_error",
]

MINIAOD_PACKED_CANDIDATE_EVENT_COLUMNS = [
    "run",
    "lumi",
    "event",
    "file",
    "match_status",
    "packed_candidate_label",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "figure_017_candidate_count",
    "figure_018_candidate_count",
    "min_hfemax_plus",
    "max_hfemax_plus",
    "min_d0_pt",
    "max_d0_pt",
    "min_d0_y",
    "max_d0_y",
    "total_packed_candidates",
    "charged_candidates",
    "charged_abs_eta_lt_2p4",
    "charged_pt_gt_0p5",
    "charged_pt_gt_0p5_abs_eta_lt_2p4",
]

MINIAOD_PACKED_CANDIDATE_FILE_COLUMNS = [
    "file",
    "xrootd_url",
    "seeds_expected_in_file",
    "events_scanned",
    "seeds_matched_in_file",
    "open_status",
    "product_status",
    "last_error",
]

MINIAOD_PACKED_CANDIDATE_HIST_COLUMNS = [
    "figure_id",
    "observable",
    "bin_low",
    "bin_high",
    "raw_count",
    "unit_normalized_count",
    "denominator_raw_count",
    "object_selection",
]

FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_COLUMNS = [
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

PROMPT_FRACTION_DCA_PROMOTION_GATE_COLUMNS = [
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

FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_COLUMNS = [
    "gate_id",
    "gate_status",
    "evidence_state",
    "numeric_evidence",
    "evidence_artifacts",
    "policy_or_limitation",
    "next_action",
]

FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_BIN_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "observable",
    "data_signal_entries",
    "data_sideband_scaled_entries",
    "data_sideband_subtracted_entries",
    "mc_prompt_entries",
    "mc_feeddown_entries",
    "direct_prompt_fraction",
    "direct_profile_interval_low",
    "direct_profile_interval_high",
    "direct_fit_status",
    "promoted_prompt_fraction",
    "promoted_prompt_fraction_rel_unc",
    "promotion_strategy",
    "validation_status",
    "validation_note",
]

RAW_YIELD_PROMOTION_GATE_COLUMNS = [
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

LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "trigger_branch",
    "hf_side",
    "hf_threshold_GeV",
    "source_candidates_before_hf_threshold",
    "selected_candidates",
    "fit_range_candidates",
    "signal_yield",
    "signal_yield_uncertainty",
    "relative_signal_uncertainty",
    "mu_GeV",
    "sigma1_MeV",
    "sigma2_MeV",
    "frac1",
    "swap_yield",
    "chi2_ndof",
    "p_value",
    "smoke_status",
    "statistics_limited",
    "parameter_cautions",
    "workspace_status",
    "swapped_template_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "variation_id",
    "variation_group",
    "mass_low_GeV",
    "mass_high_GeV",
    "bin_width_GeV",
    "background_model",
    "include_swapped_fallback",
    "fit_range_candidates",
    "fit_status",
    "signal_yield",
    "signal_yield_uncertainty",
    "nominal_signal_yield",
    "nominal_signal_yield_uncertainty",
    "delta_yield_vs_nominal",
    "relative_delta_vs_nominal",
    "abs_relative_delta_vs_nominal",
    "delta_over_nominal_stat_uncertainty",
    "chi2_ndof",
    "p_value",
    "scan_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "nominal_fit_status",
    "nominal_signal_yield",
    "nominal_signal_yield_uncertainty",
    "non_nominal_variations",
    "converged_non_nominal_variations",
    "failed_non_nominal_variations",
    "statistics_limited_variations",
    "stable_variations",
    "large_relative_shift_variations",
    "shift_gt_two_stat_unc_variations",
    "max_abs_delta_yield",
    "max_abs_relative_delta",
    "max_abs_delta_over_nominal_stat_uncertainty",
    "envelope_variation_id",
    "envelope_variation_group",
    "envelope_fit_status",
    "diagnostic_raw_yield_syst_uncertainty",
    "diagnostic_raw_yield_syst_relative",
    "envelope_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

EFFICIENCY_PROMOTION_GATE_COLUMNS = [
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

FINAL_MC_EFFICIENCY_SYSTEMATIC_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "source_abs_y_range",
    "source_efficiency_bin_id",
    "nominal_mc_efficiency",
    "nominal_mc_efficiency_stat_uncertainty",
    "nominal_relative_stat_uncertainty",
    "contract_alt_efficiency",
    "contract_minus_nominal_relative",
    "contract_alt_abs_shift_rel",
    "an_total_systematic_rel_unc",
    "baseline_systematic_rel_unc",
    "contract_alt_over_an_total",
    "contract_alt_over_baseline_systematic",
    "systematic_rel_unc_before",
    "promoted_systematic_rel_unc",
    "promoted_minus_baseline_rel_unc",
    "systematic_action",
    "pt_y_reweighting_diagnostic_weight",
    "pt_y_reweighting_promotion_status",
    "ntrack_total_variation_distance",
    "ntrack_sparse_data_warning",
    "ntrack_promotion_status",
    "final_input_updated",
    "promotion_status",
    "calculator_policy",
    "next_action",
]

FINAL_MC_EFFICIENCY_SYSTEMATIC_NOTE_TABLE_COLUMNS = [
    "systematic_action",
    "bins",
    "max_contract_alt_shift_percent",
    "max_an_total_percent",
    "max_baseline_systematic_percent",
    "max_promoted_systematic_percent",
    "policy",
]

CSV_SCHEMAS = {
    "numbers_registry.csv": [
        "id",
        "value",
        "uncertainty",
        "unit",
        "source_artifact",
        "evidence_status",
        "use_in_draft",
        "caveat",
    ],
    "paper_completion_audit.csv": [
        "category",
        "requirement_id",
        "required_deliverable",
        "current_status",
        "current_evidence",
        "blocking_gap",
        "next_action",
        "final_note_impact",
    ],
    "final_correction_stack_scaffold.csv": [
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
    ],
    "final_normalization_audit.csv": [
        "item",
        "formula_symbol",
        "value",
        "rel_uncertainty",
        "unit",
        "source_artifact",
        "source_sha256",
        "evidence_status",
        "promotion_status",
        "applies_to",
        "caveat",
    ],
    "final_normalization_bin_map.csv": [
        "bin_id",
        "topology",
        "photon_direction_label",
        "pt_range_GeV",
        "y_range",
        "trigger_family",
        "contract_luminosity_value",
        "contract_luminosity_unit",
        "contract_luminosity_key",
        "companion_global_lumi_nb_inv",
        "luminosity_promotion_status",
        "prescale_status",
        "trigger_correction_status",
        "normalization_blocker",
    ],
    "final_mc_pthat_dataset_audit.csv": [
        "pthat_min_GeV",
        "beam",
        "das_dataset_status",
        "das_dataset",
        "das_events",
        "official_filtered_effective_xsec_pb",
        "official_filtered_events_after_filter",
        "official_filtered_inclusive_weight_pb_per_event",
        "large_D0_xsec_mb",
        "large_D0_events_each_note",
        "large_D0_inclusive_weight_mb_per_event",
        "input_audit_status",
        "promotion_status",
        "blocker",
    ],
    "final_mc_pthat_interval_weights.csv": [
        "scheme",
        "beam",
        "pthat_min_GeV",
        "pthat_max_GeV",
        "inclusive_xsec_at_min",
        "inclusive_xsec_at_next",
        "exclusive_interval_xsec",
        "xsec_unit",
        "events_denominator",
        "candidate_weight_per_event",
        "required_dataset_status",
        "promotion_status",
        "caveat",
    ],
    "final_trigger_lumi_family_audit.csv": [
        "trigger_family",
        "pt_range_GeV",
        "hlt_paths",
        "contract_luminosity_key",
        "contract_luminosity_value",
        "contract_luminosity_unit",
        "trigger_correction_contract",
        "trigger_correction_value",
        "trigger_correction_source",
        "trigger_correction_source_sha256",
        "trigger_status",
        "luminosity_prescale_status",
        "promotion_status",
        "missing_inputs",
    ],
    "final_trigger_lumi_bin_audit.csv": [
        "bin_id",
        "topology",
        "photon_direction_label",
        "pt_range_GeV",
        "y_range",
        "trigger_family",
        "contract_luminosity_key",
        "contract_luminosity_value",
        "trigger_correction_value",
        "trigger_correction_status",
        "luminosity_prescale_status",
        "promotion_status",
        "next_action",
    ],
    "figure005_trigger_map_readiness_audit.csv": [
        "requirement_group",
        "requirement",
        "current_evidence",
        "evidence_status",
        "promotion_status",
        "blocking_gap",
        "next_action",
    ],
    "figure005_trigger_bit_occupancy_by_bin.csv": [
        "topology",
        "photon_direction_label",
        "bin_id",
        "pt_range_GeV",
        "y_range",
        "candidate_rows_in_bin",
        "selected_candidates_without_trigger_requirement",
        "selected_unique_events_without_trigger_requirement",
        "zdc_or_candidates",
        "zdc_or_unique_events",
        "xorjet8_candidates",
        "xorjet8_unique_events",
        "xorjet8_given_zdcor_candidate_fraction",
        "xorjet8_given_zdcor_event_fraction",
        "promotion_status",
        "caveat",
    ],
    "figure005_trigger_lumi_promotion_gate_audit.csv": FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_COLUMNS,
    "prompt_fraction_dca_promotion_gate_audit.csv": PROMPT_FRACTION_DCA_PROMOTION_GATE_COLUMNS,
    "final_dls3d_prompt_fraction_validation_audit.csv": (
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_COLUMNS
    ),
    "final_dls3d_prompt_fraction_validation_bin_audit.csv": (
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_BIN_COLUMNS
    ),
    "figure010_process_label_readiness_audit.csv": [
        "audit_item",
        "requirement",
        "current_evidence",
        "evidence_status",
        "value",
        "unit",
        "promotion_status",
        "blocking_gap",
        "next_action",
    ],
    "figure010_direct_hfemax_histograms.csv": [
        "sample",
        "process_class",
        "bin_low_GeV",
        "bin_high_GeV",
        "candidate_rows",
        "unit_normalized_candidate_rows",
    ],
    "hf_threshold_scan_coverage_audit.csv": [
        "audit_item",
        "requirement",
        "current_evidence",
        "evidence_status",
        "value",
        "unit",
        "promotion_status",
        "blocking_gap",
        "next_action",
    ],
    "raw_yield_fit_quality_audit.csv": [
        "bin_id",
        "pt_range_GeV",
        "abs_y_range",
        "fit_range_candidates",
        "signal_yield",
        "signal_yield_uncertainty",
        "relative_signal_uncertainty",
        "chi2_ndof",
        "p_value",
        "smoke_status",
        "statistics_limited",
        "parameter_cautions",
        "workspace_status",
        "swapped_template_status",
        "promotion_status",
        "next_action",
    ],
    "raw_yield_diagnostic_validation_sidecar.csv": [
        "bin_id",
        "fit_range_candidates",
        "smoke_status",
        "nominal_yield",
        "nominal_stat_unc",
        "nominal_relative_stat_unc",
        "alternate_signal_yield",
        "no_swapped_signal_yield",
        "model_spread_abs",
        "model_spread_rel",
        "observed_pull_mean",
        "observed_pull_rms",
        "observed_pull_max_abs",
        "observed_pull_outlier_fraction_abs_gt_2",
        "toy_trials_requested",
        "toy_trials_converged",
        "toy_convergence_fraction",
        "toy_yield_mean",
        "toy_yield_std",
        "toy_yield_bias",
        "toy_yield_bias_over_nominal_unc",
        "toy_yield_std_over_nominal_unc",
        "toy_pull_mean",
        "toy_pull_width",
        "diagnostic_flags",
        "validation_status",
        "promotion_status",
        "next_action",
    ],
    "raw_yield_promotion_gate_audit.csv": RAW_YIELD_PROMOTION_GATE_COLUMNS,
    "efficiency_promotion_gate_audit.csv": EFFICIENCY_PROMOTION_GATE_COLUMNS,
    "final_mc_efficiency_systematic_sidecar.csv": FINAL_MC_EFFICIENCY_SYSTEMATIC_COLUMNS,
    "final_mc_efficiency_systematic_note_table.csv": (
        FINAL_MC_EFFICIENCY_SYSTEMATIC_NOTE_TABLE_COLUMNS
    ),
    "final_systematic_source_scaffold.csv": [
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
    ],
    "final_run_period_operational_audit.csv": [
        "audit_item",
        "requirement",
        "value",
        "unit",
        "source_artifact",
        "source_sha256",
        "evidence_status",
        "promotion_status",
        "blocking_gap",
        "next_action",
    ],
    "final_run_period_certification_json_summary.csv": [
        "json_name",
        "source_url",
        "local_path",
        "sha256",
        "certified_runs",
        "run_min",
        "run_max",
        "certified_intervals",
        "certified_lumisections",
        "contract_run_overlap",
        "before_contract_runs",
        "after_contract_runs",
        "evidence_status",
        "caveat",
    ],
    "final_systematic_bin_scaffold.csv": [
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
    ],
    "paper_systematic_uncertainty_targets.csv": [
        "paper_table_id",
        "paper_table_caption",
        "paper_pdf_page",
        "topology",
        "photon_direction_label",
        "bin_id",
        "pt_range_GeV",
        "y_range",
        "source_name",
        "source_role",
        "relative_uncertainty_percent",
        "source_pdf",
        "source_pdf_sha256",
        "extraction_status",
        "promotion_status",
    ],
    "final_theory_component_scaffold.csv": [
        "theory_component",
        "requirement",
        "contract_value",
        "current_evidence",
        "promotion_status",
        "blocking_gap",
        "next_action",
    ],
    "final_theory_bin_scaffold.csv": [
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
    ],
}

RAW_YIELD_ALL_BIN_COLUMNS = [
    "kinematic_bin",
    "smoke_status",
    "source_candidates_before_topology",
    "selected_candidates",
    "fit_range_candidates",
    "signal_yield",
    "signal_yield_uncertainty",
    "mu_GeV",
    "sigma1_MeV",
    "sigma2_MeV",
    "frac1",
    "swap_yield",
    "chi2_ndof",
    "p_value",
    "alternate_signal_yield",
    "no_swapped_signal_yield",
    "parameter_cautions",
]

LOCAL_PTHAT0_EFFICIENCY_STAGES = [
    "vertex",
    "vertex_nVtx_le3",
    "cluster_compatibility",
    "halo_filter",
    "matched_topology_zdc_gap",
    "gammaN_zdc_gap",
    "Ngamma_zdc_gap",
]

LOCAL_PTHAT0_EFFICIENCY_BIN_COLUMNS = [
    "sample",
    "beam",
    "prompt_class",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "denominator_events",
]
for _stage in LOCAL_PTHAT0_EFFICIENCY_STAGES:
    LOCAL_PTHAT0_EFFICIENCY_BIN_COLUMNS.extend(
        [f"{_stage}_numerator", f"{_stage}_efficiency", f"{_stage}_stat_uncertainty"]
    )
LOCAL_PTHAT0_EFFICIENCY_BIN_COLUMNS.append("promotion_status")

LOCAL_PTHAT0_EFFICIENCY_STAGE_COLUMNS = [
    "sample",
    "beam",
    "prompt_class",
    "stage",
    "denominator_events",
    "numerator_events",
    "efficiency",
    "stat_uncertainty",
    "promotion_status",
]

LOCAL_PTHAT0_PROMPT_COLUMNS = [
    "sample",
    "beam",
    "prompt_class",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "selected_signal_candidates",
    "prompt_signal_candidates",
    "feeddown_signal_candidates",
    "unclassified_signal_candidates",
    "prompt_fraction",
    "prompt_fraction_stat_uncertainty",
    "feeddown_fraction",
    "promotion_status",
]

LOCAL_PTHAT0_DCA_TEMPLATE_COLUMNS = [
    "sample_group",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "selected_candidates",
    "finite_dip3d_candidates",
    "finite_dls3d_candidates",
    "dip3d_abs_median_cm",
    "dip3d_abs_p90_cm",
    "dip3d_abs_p99_cm",
    "dls3d_median",
    "dls3d_p90",
    "promotion_status",
]

LOCAL_PTHAT0_DCA_TEMPLATE_HIST_COLUMNS = [
    "sample_group",
    "bin_id",
    "observable",
    "bin_low",
    "bin_high",
    "count",
    "unit_normalized_count",
    "promotion_status",
]

LOCAL_PTHAT0_DCA_PROMPT_FIT_COLUMNS = [
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "data_candidates",
    "prompt_template_candidates",
    "feeddown_template_candidates",
    "fitted_prompt_fraction",
    "bootstrap_uncertainty_low",
    "bootstrap_uncertainty_high",
    "truth_template_prompt_fraction",
    "pearson_chi2_like",
    "ndf",
    "chi2_like_per_ndf",
    "fit_quality_status",
    "promotion_status",
    "caveat",
]

LOCAL_TOPOLOGY_DCA_PROMPT_FIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "data_candidates",
    "prompt_template_candidates",
    "feeddown_template_candidates",
    "fitted_prompt_fraction",
    "bootstrap_uncertainty_low",
    "bootstrap_uncertainty_high",
    "truth_template_prompt_fraction",
    "pearson_chi2_like",
    "ndf",
    "chi2_like_per_ndf",
    "fit_quality_status",
    "promotion_status",
    "caveat",
    "next_action",
]

LOCAL_TOPOLOGY_DCA_PROMPT_FIT_HIST_COLUMNS = [
    "sample_group",
    "bin_id",
    "topology",
    "photon_direction_label",
    "observable",
    "bin_low",
    "bin_high",
    "count",
    "unit_normalized_count",
    "promotion_status",
]

EMD_PILEUP_READINESS_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "nominal_f_EMDPU",
    "variation_f_EMDPU",
    "nominal_cross_section_multiplier",
    "variation_cross_section_multiplier",
    "contract_relative_efficiency_variation",
    "relative_cross_section_shift_if_variation",
    "promotion_status",
    "blocking_gap",
]

LOCAL_PTHAT0_D0_RECO_STAGES = [
    "matched_topology",
    "reco_signal_candidate",
    "mass_window_candidate",
    "topology_selected_candidate",
]

LOCAL_PTHAT0_D0_RECO_COLUMNS = [
    "sample",
    "beam",
    "prompt_class",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "generated_denominator_events",
]
for _stage in LOCAL_PTHAT0_D0_RECO_STAGES:
    LOCAL_PTHAT0_D0_RECO_COLUMNS.extend(
        [f"{_stage}_events", f"{_stage}_efficiency", f"{_stage}_stat_uncertainty"]
    )
LOCAL_PTHAT0_D0_RECO_COLUMNS.append("promotion_status")

LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "abs_y_proxy_range",
    "source_beam",
    "event_denominator_events",
    "event_numerator_events",
    "event_efficiency",
    "event_efficiency_stat_uncertainty",
    "event_efficiency_rel_uncertainty",
    "d0_denominator_events",
    "d0_numerator_events",
    "d0_efficiency_conditional_on_event",
    "d0_efficiency_stat_uncertainty",
    "d0_efficiency_rel_uncertainty",
    "d0_efficiency_generated_denominator",
    "d0_efficiency_generated_denominator_stat_uncertainty",
    "source_event_efficiency_rows",
    "source_d0_efficiency_rows",
    "proxy_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

LOCAL_PTHAT0_REWEIGHT_COLUMNS = [
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "data_selected_candidates",
    "mc_signal_candidates",
    "data_fraction",
    "data_fraction_stat_uncertainty",
    "mc_fraction",
    "mc_fraction_stat_uncertainty",
    "diagnostic_weight",
    "diagnostic_weight_stat_uncertainty",
    "promotion_status",
]

LOCAL_PTHAT0_TRACK_MULTIPLICITY_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "data_selected_candidates",
    "mc_signal_candidates",
    "data_ntrack_mean",
    "mc_ntrack_mean",
    "mean_shift_data_minus_mc",
    "data_ntrack_median",
    "mc_ntrack_median",
    "finite_weight_bins",
    "diagnostic_weight_min",
    "diagnostic_weight_max",
    "total_variation_distance",
    "high_multiplicity_fraction_data",
    "high_multiplicity_fraction_mc",
    "high_multiplicity_fraction_shift",
    "sparse_data_warning",
    "promotion_status",
    "blocking_gap",
]

LOCAL_PTHAT0_TRACK_MULTIPLICITY_HIST_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "ntrack_low",
    "ntrack_high",
    "data_selected_candidates",
    "mc_signal_candidates",
    "data_fraction",
    "data_fraction_stat_uncertainty",
    "mc_fraction",
    "mc_fraction_stat_uncertainty",
    "diagnostic_weight",
    "diagnostic_weight_stat_uncertainty",
    "promotion_status",
]

FIGURE005_DENOMINATOR_SOURCE_COLUMNS = [
    "source_role",
    "candidate_family",
    "dataset",
    "primary_dataset",
    "processing_string",
    "data_tier",
    "n_files",
    "n_events",
    "n_lumis",
    "file_size_bytes",
    "first_file_sample",
    "run374970_file_sample",
    "das_status",
    "xrootd_url_prefix",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

FIGURE005_DENOMINATOR_EVENT_COLUMNS = [
    "event_index",
    "run",
    "lumi",
    "event",
    "hlt_product_valid",
    "hlt_paths_accept_count",
    "hlt_zero_bias_paths_accept_count",
    "hlt_zdc_paths_accept_count",
    "hlt_jet_paths_accept_count",
    "packedPFCandidates_valid",
    "packedPFCandidates_total",
    "packedPFCandidates_charged",
    "packedPFCandidates_leading_charged_pt",
    "packedPFCandidates_leading_charged_eta",
    "hiPixelTracks_valid",
    "hiPixelTracks_total",
    "hiPixelTracks_charged",
    "hiPixelTracks_leading_charged_pt",
    "hiPixelTracks_leading_charged_eta",
    "lostTracks_valid",
    "lostTracks_total",
    "lostTracks_charged",
    "lostTracks_leading_charged_pt",
    "lostTracks_leading_charged_eta",
    "promotion_status",
    "caveat",
]

FIGURE005_DENOMINATOR_TRIGGER_COLUMNS = [
    "path_name",
    "events_seen",
    "events_accepted",
    "contains_zero_bias",
    "contains_zdc",
    "contains_jet",
    "contains_upc",
    "contains_high_rate",
    "promotion_status",
]

KINEMATIC_THEORY_SAMPLE_COLUMNS = [
    "sample",
    "beam",
    "prompt_class",
    "source_file",
    "source_sha256",
    "tree_entries",
    "branch_count",
    "leading_signal_events",
    "analysis_bin_events",
    "leading_signal_pt_min_GeV",
    "leading_signal_pt_max_GeV",
    "leading_signal_abs_y_max",
    "direct_process_events",
    "resolved_process_events",
    "other_process_events",
    "required_explicit_kinematic_branches_present",
    "required_explicit_kinematic_branches_missing",
    "promotion_status",
    "caveat",
]

KINEMATIC_THEORY_BRANCH_COLUMNS = [
    "variable_group",
    "variable_name",
    "required_for",
    "data_present",
    "mc_present_samples",
    "mc_required_samples",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

KINEMATIC_THEORY_BIN_COLUMNS = [
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "mc_prompt_beamA_pthat0",
    "mc_nonprompt_beamA_pthat0",
    "mc_prompt_beamB_pthat0",
    "mc_nonprompt_beamB_pthat0",
    "combined_local_pthat0_events",
    "promotion_status",
]

CORRECTION_STACK_READINESS_MATRIX_COLUMNS = [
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

CORRECTION_STACK_BLOCKER_SUMMARY_COLUMNS = [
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

HYDJET_DATASET_COLUMNS = [
    "dataset_role",
    "dataset",
    "primary_dataset",
    "processing_string",
    "data_tier",
    "n_files",
    "n_events",
    "n_lumis",
    "file_size_bytes",
    "dataset_status",
    "xrootd_stat_first_file",
    "first_file",
    "site_locations",
    "parent_dataset_sample",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

HYDJET_PROBE_SUMMARY_COLUMNS = [
    "probe_item",
    "value",
    "unit",
    "source_artifact",
    "evidence_status",
    "promotion_status",
    "caveat",
]

HYDJET_READINESS_GATE_COLUMNS = [
    "audit_item",
    "requirement",
    "current_evidence",
    "evidence_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

NGAMMA_HFMINUS_SCAN_COLUMNS = [
    "figure_id",
    "derived_dataset",
    "source_root_url",
    "topology",
    "trigger_family",
    "trigger_branch",
    "hf_threshold_GeV",
    "pt_low_GeV",
    "pt_high_GeV",
    "y_low",
    "y_high",
    "selection_base",
    "mass_range_low_GeV",
    "mass_range_high_GeV",
    "mass_bin_width_GeV",
    "draw_candidates_no_hf_threshold",
    "selected_candidates_below_threshold",
    "signal_window_1p82_1p91_count",
    "fit_model",
    "fit_status",
    "fit_chi2_ndf",
    "fit_mean_GeV",
    "fit_sigma_GeV",
    "raw_yield_gaus",
    "raw_yield_gaus_unc_approx",
    "acceptance_status",
    "missing_for_cross_section",
]

NGAMMA_HFMINUS_HIST_COLUMNS = [
    "figure_id",
    "trigger_family",
    "hf_threshold_GeV",
    "pt_low_GeV",
    "pt_high_GeV",
    "y_low",
    "y_high",
    "mass_bin_low_GeV",
    "mass_bin_high_GeV",
    "raw_count",
]

NGAMMA_HFMINUS_METRIC_COLUMNS = [
    "component",
    "side",
    "pt_low_GeV",
    "pt_high_GeV",
    "y_low",
    "y_high",
    "hf_threshold_GeV",
    "fit_status",
    "fit_ok_for_decision",
    "raw_yield_gaus",
    "raw_yield_gaus_unc_approx",
    "raw_yield_significance",
    "max_fit_ok_raw_yield_in_bin",
    "raw_yield_fraction_of_bin_max",
    "selected_candidates_below_threshold",
    "draw_candidates_no_hf_threshold",
    "selected_fraction_vs_no_hf_threshold",
    "emptybx_tail_fraction_at_or_above_threshold",
    "passes_plateau_and_noise_guardrail",
]

PTHAT_SOURCE_RECONCILIATION_QUERY_COLUMNS = [
    "query_id",
    "role",
    "beam",
    "pthat_min_GeV",
    "query",
    "matched_dataset_count",
    "matched_datasets",
    "das_status",
    "current_evidence",
    "promotion_status",
    "interpretation",
]

PTHAT_SOURCE_RECONCILIATION_CANDIDATE_COLUMNS = [
    "candidate_role",
    "beam",
    "pthat_min_GeV",
    "dataset",
    "primary_dataset",
    "processing_string",
    "data_tier",
    "n_files",
    "n_events",
    "n_lumis",
    "file_size_bytes",
    "site_locations",
    "first_file_sample",
    "event_content_checked",
    "required_event_content_present",
    "required_event_content_present_count",
    "required_event_content_total",
    "event_content_missing",
    "xrootd_url_prefix",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

PTHAT_GENERIC_COMPATIBILITY_COLUMNS = [
    "pthat_min_GeV",
    "missing_expected_beam",
    "missing_expected_dataset_status",
    "beam_labeled_zero_match_query_count",
    "generic_dataset",
    "generic_primary_dataset",
    "generic_processing_string",
    "generic_n_events",
    "generic_n_files",
    "generic_file_size_bytes",
    "generic_required_event_content_present_count",
    "generic_required_event_content_total",
    "generic_required_event_content_complete",
    "reference_dataset",
    "reference_beam",
    "reference_n_events",
    "reference_n_files",
    "reference_file_size_bytes",
    "event_count_ratio_generic_to_reference",
    "file_count_ratio_generic_to_reference",
    "size_ratio_generic_to_reference",
    "event_count_relative_delta",
    "same_processing_string_as_reference",
    "same_data_tier_as_reference",
    "generic_dataset_has_beam_label",
    "compatibility_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

SIGNAL_MC_MANIFEST_DECISION_COLUMNS = [
    "manifest_slot_id",
    "required_beam",
    "pthat_min_GeV",
    "required_analysis_role",
    "contract_large_D0_xsec_mb",
    "contract_large_D0_events_each_note",
    "official_filtered_effective_xsec_pb",
    "official_filtered_events_after_filter",
    "beam_labeled_dataset_status",
    "beam_labeled_dataset",
    "candidate_dataset_role",
    "candidate_dataset",
    "candidate_primary_dataset",
    "candidate_processing_string",
    "candidate_data_tier",
    "candidate_n_files",
    "candidate_n_events",
    "candidate_file_size_bytes",
    "candidate_site_locations",
    "candidate_xrootd_first_file_status",
    "candidate_event_content_status",
    "generic_compatibility_status",
    "generic_event_count_relative_delta_vs_BeamB",
    "manifest_decision_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

SIGNAL_MC_PRODUCTION_IDENTITY_COLUMNS = [
    "manifest_slot_id",
    "required_beam",
    "pthat_min_GeV",
    "candidate_dataset_role",
    "candidate_dataset",
    "manifest_decision_status",
    "candidate_n_events",
    "large_D0_contract_events",
    "candidate_to_large_D0_event_ratio",
    "candidate_large_D0_event_delta_fraction",
    "official_filtered_events_after_filter",
    "candidate_to_official_filtered_event_ratio",
    "large_D0_xsec_mb",
    "large_D0_xsec_pb",
    "official_filtered_effective_xsec_pb",
    "official_to_large_D0_xsec_ratio",
    "large_D0_inclusive_weight_pb_per_event",
    "official_filtered_inclusive_weight_pb_per_event",
    "weight_scale_ratio_official_to_large_D0",
    "event_scale_status",
    "xsec_scale_status",
    "production_identity_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

LUMI_PRESCALE_SOURCE_PROBE_CHECK_COLUMNS = [
    "check_id",
    "scope",
    "command",
    "returncode",
    "status",
    "key_result",
    "evidence_status",
    "blocker_implication",
]


def run(command: list[str], cwd: Path = WORKDIR) -> None:
    print("+ " + " ".join(command))
    MPLCONFIG_DIR.mkdir(parents=True, exist_ok=True)
    XDG_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.setdefault("MPLCONFIGDIR", str(MPLCONFIG_DIR))
    env.setdefault("XDG_CACHE_HOME", str(XDG_CACHE_DIR))
    if VENDOR.exists():
        existing_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            str(VENDOR) if not existing_pythonpath else str(VENDOR) + os.pathsep + existing_pythonpath
        )
    subprocess.run(command, cwd=cwd, check=True, env=env)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def read_csv_checked(path: Path, required_columns: list[str]) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != required_columns:
            raise ValueError(
                f"{path.relative_to(WORKDIR)} has columns {reader.fieldnames}, expected {required_columns}"
            )
        rows = list(reader)
    if not rows:
        raise ValueError(f"{path.relative_to(WORKDIR)} has no rows")
    return rows


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_tsv_dict(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def count_nonempty_lines(path: Path) -> int:
    if not path.exists():
        raise FileNotFoundError(path)
    return sum(1 for line in path.read_text().splitlines() if line.strip())


def validate_csvs() -> dict[str, int]:
    counts: dict[str, int] = {}
    for filename, columns in CSV_SCHEMAS.items():
        rows = read_csv_checked(NOTE_DIR / filename, columns)
        counts[filename] = len(rows)

    numbers = read_csv_checked(NOTE_DIR / "numbers_registry.csv", CSV_SCHEMAS["numbers_registry.csv"])
    empty_sources = [
        row["id"]
        for row in numbers
        if not row["source_artifact"].strip() or not row["evidence_status"].strip()
    ]
    if empty_sources:
        raise ValueError(f"numbers_registry.csv rows missing source/status: {empty_sources[:10]}")

    audit = read_csv_checked(NOTE_DIR / "paper_completion_audit.csv", CSV_SCHEMAS["paper_completion_audit.csv"])
    empty_audit = [
        row["requirement_id"]
        for row in audit
        if not row["current_evidence"].strip() or not row["next_action"].strip()
    ]
    if empty_audit:
        raise ValueError(f"paper_completion_audit.csv rows missing evidence/next action: {empty_audit[:10]}")

    stack = read_csv_checked(
        NOTE_DIR / "final_correction_stack_scaffold.csv",
        CSV_SCHEMAS["final_correction_stack_scaffold.csv"],
    )
    if {row["topology"] for row in stack} != {"Xn0n", "0nXn"}:
        raise ValueError("final_correction_stack_scaffold.csv must cover Xn0n and 0nXn")
    expected_cross_section_status = "ready_for_twiki_primary_dls3d_scenario_calculation"
    if len(stack) != 18:
        raise ValueError("final_correction_stack_scaffold.csv must cover 18 final bins")
    if any(row["cross_section_status"] != expected_cross_section_status for row in stack):
        raise ValueError("final correction-stack rows lost the promoted Twiki-primary ready status")
    for required_column in [
        "raw_yield_input",
        "luminosity_input",
        "event_efficiency_input",
        "d0_efficiency_input",
        "prompt_fraction_input",
        "emd_pileup_input",
        "systematics_input",
    ]:
        if any(not row[required_column].strip() for row in stack):
            raise ValueError(f"final correction-stack rows have empty {required_column} fields")

    normalization = read_csv_checked(
        NOTE_DIR / "final_normalization_audit.csv",
        CSV_SCHEMAS["final_normalization_audit.csv"],
    )
    verified_defaults = {
        row["item"]
        for row in normalization
        if row["promotion_status"] == "calculator_default_verified"
    }
    if verified_defaults != {"branching_fraction_D0_to_Kpi", "particle_antiparticle_average_factor"}:
        raise ValueError(f"Unexpected final normalization defaults: {sorted(verified_defaults)}")

    bin_map = read_csv_checked(
        NOTE_DIR / "final_normalization_bin_map.csv",
        CSV_SCHEMAS["final_normalization_bin_map.csv"],
    )
    if len(bin_map) != len(stack):
        raise ValueError("final_normalization_bin_map.csv must have one row per correction scaffold row")

    pthat_dataset = read_csv_checked(
        NOTE_DIR / "final_mc_pthat_dataset_audit.csv",
        CSV_SCHEMAS["final_mc_pthat_dataset_audit.csv"],
    )
    missing_beam_rows = [
        row
        for row in pthat_dataset
        if row["promotion_status"] == "blocked_missing_beam_labeled_dataset"
    ]
    if {row["beam"] + "_pThat" + row["pthat_min_GeV"] for row in missing_beam_rows} != {
        "PhotonBeamA_pThat5",
        "PhotonBeamA_pThat8",
    }:
        raise ValueError("Expected BeamA pThat5 and pThat8 to remain blocked in pThat audit")

    pthat_intervals = read_csv_checked(
        NOTE_DIR / "final_mc_pthat_interval_weights.csv",
        CSV_SCHEMAS["final_mc_pthat_interval_weights.csv"],
    )
    if len(pthat_intervals) != 11:
        raise ValueError("final_mc_pthat_interval_weights.csv should contain 3 official and 8 large-D0 rows")

    trigger_family = read_csv_checked(
        NOTE_DIR / "final_trigger_lumi_family_audit.csv",
        CSV_SCHEMAS["final_trigger_lumi_family_audit.csv"],
    )
    if {row["trigger_family"] for row in trigger_family} != {"low_pT_2_5", "high_pT_5_12"}:
        raise ValueError("final_trigger_lumi_family_audit.csv must cover low and high pT trigger families")

    trigger_bins = read_csv_checked(
        NOTE_DIR / "final_trigger_lumi_bin_audit.csv",
        CSV_SCHEMAS["final_trigger_lumi_bin_audit.csv"],
    )
    if len(trigger_bins) != len(stack):
        raise ValueError("final_trigger_lumi_bin_audit.csv must have one row per correction scaffold row")

    return counts


def run_normalization_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_final_normalization_audit.py"])
    if not NORMALIZATION_AUDIT_SUMMARY.exists():
        raise FileNotFoundError(NORMALIZATION_AUDIT_SUMMARY)
    summary = json.loads(NORMALIZATION_AUDIT_SUMMARY.read_text())
    source_probe = json.loads(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY.read_text())
    remote_bril = json.loads(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY.read_text())
    source_checks = read_csv_checked(
        LUMI_PRESCALE_SOURCE_PROBE_CHECKS,
        LUMI_PRESCALE_SOURCE_PROBE_CHECK_COLUMNS,
    )
    if summary["lumi_prescale_source_probe_summary"] != rel(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY):
        raise ValueError("Normalization audit is not linked to the luminosity/prescale source probe")
    if summary["remote_bril_good_zdc_lumi_summary"] != rel(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY):
        raise ValueError("Normalization audit is not linked to the remote BRIL Good-ZDC source extraction")
    if summary["remote_bril_good_zdc_lumi_type_summary"] != rel(REMOTE_BRIL_GOOD_ZDC_LUMI_TYPE_SUMMARY):
        raise ValueError("Normalization audit remote BRIL type-summary link changed")
    if summary["remote_bril_good_zdc_lumi_missing_lumisections"] != rel(
        REMOTE_BRIL_GOOD_ZDC_LUMI_MISSING_LS
    ):
        raise ValueError("Normalization audit remote BRIL missing-lumisection link changed")
    if float(summary["remote_bril_raw_hfoc_recorded_nb"]) != float(
        remote_bril["raw_hfoc_recorded_nb"]
    ):
        raise ValueError("Normalization audit remote HFOC luminosity changed")
    if int(summary["remote_bril_raw_missing_lumisections_vs_good_zdc"]) != 190:
        raise ValueError("Normalization audit changed the Good-ZDC/BRIL LS mismatch")
    if source_probe["promotion_status"] != "source_probe_only_not_lumi_prescale_audit":
        raise ValueError("Luminosity/prescale source probe unexpectedly changed promotion status")
    if len(source_checks) != source_probe["check_rows"]:
        raise ValueError("Luminosity/prescale source-probe CSV row count disagrees with summary")
    if source_probe["remote_brilcalc_present_rows"] != 0:
        raise ValueError("Luminosity/prescale source probe unexpectedly found remote brilcalc")
    if source_probe["local_brilcalc_runnable_rows"] != 2:
        raise ValueError("Luminosity/prescale source probe lost local diagnostic brilcalc startup")
    if source_probe["local_brilcalc_query_backend_ready_rows"] != 0:
        raise ValueError("Luminosity/prescale source probe unexpectedly found a query-ready local backend")
    if source_probe["local_brilcalc_lumi_query_smoke_rows"] != 1:
        raise ValueError("Luminosity/prescale source probe lost the one-lumisection query smoke row")
    if source_probe["local_brilcalc_lumi_query_timeout_rows"] != 1:
        raise ValueError("Luminosity/prescale source probe lost the DB-connect/query timeout classification")
    if not source_probe["local_frontier_dialect_missing"]:
        raise ValueError("Luminosity/prescale source probe no longer records the Frontier dialect blocker")
    if not source_probe["local_brilws_frontier_import_present"]:
        raise ValueError("Luminosity/prescale source probe must record the brilws Frontier import")
    if not source_probe["local_frontier_module_present"]:
        raise ValueError("Luminosity/prescale source probe lost the workspace Frontier shim module")
    if not source_probe["local_frontier_module_is_workspace_shim"]:
        raise ValueError("Luminosity/prescale source probe must classify the Frontier module as diagnostic-only")
    if not source_probe["local_cx_oracle_importable"]:
        raise ValueError("Luminosity/prescale source probe lost the cx_Oracle compatibility import")
    if not source_probe["local_cx_oracle_module_is_oracledb_bridge"]:
        raise ValueError("Luminosity/prescale source probe lost the python-oracledb bridge classification")
    if not source_probe["local_oracledb_importable"]:
        raise ValueError("Luminosity/prescale source probe lost the python-oracledb dependency")
    if source_probe["local_sqlalchemy_cx_oracle_engine_constructible_rows"] != 1:
        raise ValueError("Luminosity/prescale source probe lost cx_Oracle engine construction evidence")
    if source_probe["local_sqlalchemy_frontier_engine_constructible_rows"] != 0:
        raise ValueError("Luminosity/prescale source probe unexpectedly constructed a real Frontier engine")
    if source_probe["local_brilws_requires_dist_count"] != 0:
        raise ValueError("Luminosity/prescale source probe unexpectedly found declared brilws dependencies")
    if not source_probe["remote_dasgoclient_present"]:
        raise ValueError("Luminosity/prescale source probe must preserve the positive remote DAS access check")
    return summary


def run_emd_pileup_readiness_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_emd_pileup_readiness_audit.py"])
    if not EMD_PILEUP_READINESS_SUMMARY.exists():
        raise FileNotFoundError(EMD_PILEUP_READINESS_SUMMARY)
    summary = json.loads(EMD_PILEUP_READINESS_SUMMARY.read_text())
    rows = read_csv_checked(EMD_PILEUP_READINESS_BIN_SUMMARY, EMD_PILEUP_READINESS_COLUMNS)
    expected_status = "contract_variation_sidecar_not_final_emd_derivation"
    if len(rows) != 18:
        raise ValueError("EMD pileup readiness audit must have 18 final-bin rows")
    if int(summary["bin_rows"]) != 18:
        raise ValueError("EMD pileup readiness summary must report 18 rows")
    if summary["promotion_status"] != expected_status:
        raise ValueError("EMD pileup readiness audit unexpectedly promoted")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("EMD pileup readiness rows have inconsistent status")
    if float(summary["nominal_f_EMDPU"]) != 0.96:
        raise ValueError("EMD nominal f_EMDPU changed from the contracted value")
    if float(summary["variation_f_EMDPU"]) != 0.92:
        raise ValueError("EMD variation f_EMDPU changed from the contracted value")
    if float(summary["nominal_cross_section_multiplier"]) <= 1.0:
        raise ValueError("EMD nominal correction multiplier should be above unity")
    if float(summary["variation_cross_section_multiplier"]) <= float(
        summary["nominal_cross_section_multiplier"]
    ):
        raise ValueError("EMD variation multiplier should exceed the nominal multiplier")
    if int(summary["blocked_final_derivation_rows"]) != 18:
        raise ValueError("EMD pileup readiness must keep all final derivation rows blocked")
    return summary


def run_pthat_generic_candidate_compatibility_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_mc_pthat_generic_candidate_compatibility_audit.py"])
    if not PTHAT_GENERIC_COMPATIBILITY_SUMMARY.exists():
        raise FileNotFoundError(PTHAT_GENERIC_COMPATIBILITY_SUMMARY)
    if not PTHAT_GENERIC_COMPATIBILITY_DASHBOARD.exists():
        raise FileNotFoundError(PTHAT_GENERIC_COMPATIBILITY_DASHBOARD)
    summary = json.loads(PTHAT_GENERIC_COMPATIBILITY_SUMMARY.read_text())
    rows = read_csv_checked(PTHAT_GENERIC_COMPATIBILITY_CSV, PTHAT_GENERIC_COMPATIBILITY_COLUMNS)
    expected_status = "generic_source_compatibility_only_not_final_mc_manifest"
    if summary["source_reconciliation_summary"] != rel(PTHAT_SOURCE_RECONCILIATION_SUMMARY):
        raise ValueError("pThat generic-compatibility audit is not linked to the source-reconciliation probe")
    if summary["source_reconciliation_promotion_status"] != "source_reconciliation_only_not_final_mc_manifest":
        raise ValueError("pThat source reconciliation was unexpectedly promoted before compatibility audit")
    if summary["promotion_status"] != expected_status:
        raise ValueError("pThat generic-compatibility audit unexpectedly promoted")
    if len(rows) != 2 or int(summary["audit_rows"]) != 2:
        raise ValueError("pThat generic-compatibility audit must have two rows")
    if int(summary["metadata_compatible_rows"]) != 2:
        raise ValueError("pThat generic candidates should remain metadata-compatible with references")
    if int(summary["complete_event_content_rows"]) != 2:
        raise ValueError("pThat generic candidates should keep complete representative event-content checks")
    if int(summary["unapproved_replacement_rows"]) != 2:
        raise ValueError("pThat generic candidates must remain unapproved replacements")
    if int(summary["beamA_zero_match_query_rows"]) != 6:
        raise ValueError("pThat generic-compatibility audit should keep six BeamA zero-match query rows")
    if float(summary["max_event_count_relative_delta"]) >= 0.02:
        raise ValueError("pThat generic/reference event-count delta is unexpectedly large")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("pThat generic-compatibility rows have inconsistent promotion status")
    if any(row["compatibility_status"] != "metadata_compatible_but_beam_identity_unresolved" for row in rows):
        raise ValueError("pThat generic-compatibility rows have inconsistent compatibility status")
    if any(row["generic_dataset_has_beam_label"] != "false" for row in rows):
        raise ValueError("pThat generic candidates unexpectedly gained a beam label")
    return summary


def run_pthat_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_mc_pthat_stitching_audit.py"])
    if not PTHAT_AUDIT_SUMMARY.exists():
        raise FileNotFoundError(PTHAT_AUDIT_SUMMARY)
    summary = json.loads(PTHAT_AUDIT_SUMMARY.read_text())
    reconciliation_summary = json.loads(PTHAT_SOURCE_RECONCILIATION_SUMMARY.read_text())
    reconciliation_queries = read_csv_checked(
        PTHAT_SOURCE_RECONCILIATION_QUERIES,
        PTHAT_SOURCE_RECONCILIATION_QUERY_COLUMNS,
    )
    reconciliation_candidates = read_csv_checked(
        PTHAT_SOURCE_RECONCILIATION_CANDIDATES,
        PTHAT_SOURCE_RECONCILIATION_CANDIDATE_COLUMNS,
    )
    if summary["source_reconciliation_summary"] != rel(PTHAT_SOURCE_RECONCILIATION_SUMMARY):
        raise ValueError("pThat audit summary is not linked to the source-reconciliation probe")
    if reconciliation_summary["promotion_status"] != "source_reconciliation_only_not_final_mc_manifest":
        raise ValueError("pThat source reconciliation was unexpectedly promoted")
    if reconciliation_summary["beamA_missing_zero_match_query_rows"] != 6:
        raise ValueError("pThat source reconciliation should keep six BeamA zero-match query rows")
    if reconciliation_summary["generic_replacement_candidate_rows"] != 2:
        raise ValueError("pThat source reconciliation should find two generic pThat candidates")
    if reconciliation_summary["generic_candidates_with_complete_required_event_content"] != 2:
        raise ValueError("pThat generic pThat candidates should have complete representative event-content checks")
    if len(reconciliation_queries) != reconciliation_summary["query_rows"]:
        raise ValueError("pThat reconciliation query CSV row count disagrees with summary")
    if len(reconciliation_candidates) != reconciliation_summary["candidate_rows"]:
        raise ValueError("pThat reconciliation candidate CSV row count disagrees with summary")
    generic_candidates = [
        row
        for row in reconciliation_candidates
        if row["candidate_role"] == "generic_replacement_candidate"
    ]
    if len(generic_candidates) != 2:
        raise ValueError("pThat reconciliation must keep two generic replacement candidates")
    if any(row["required_event_content_present"] != "yes" for row in generic_candidates):
        raise ValueError("pThat generic candidates must keep complete representative event-content checks")
    if any(row["promotion_status"] != reconciliation_summary["promotion_status"] for row in reconciliation_candidates):
        raise ValueError("pThat reconciliation candidate statuses are inconsistent")
    if any(row["promotion_status"] != reconciliation_summary["promotion_status"] for row in reconciliation_queries):
        raise ValueError("pThat reconciliation query statuses are inconsistent")
    if summary["generic_compatibility_summary"] != rel(PTHAT_GENERIC_COMPATIBILITY_SUMMARY):
        raise ValueError("pThat stitching audit is not linked to the generic-compatibility audit")
    if summary["generic_compatibility_audit_rows"] != 2:
        raise ValueError("pThat stitching audit lost the two generic-compatibility rows")
    if summary["generic_compatibility_metadata_rows"] != 2:
        raise ValueError("pThat stitching audit lost generic metadata-compatibility evidence")
    if summary["generic_compatibility_unapproved_replacement_rows"] != 2:
        raise ValueError("pThat stitching audit should keep the generic replacements unapproved")
    if summary["generic_compatibility_promotion_status"] != "generic_source_compatibility_only_not_final_mc_manifest":
        raise ValueError("pThat stitching audit generic compatibility was unexpectedly promoted")
    return summary


def run_signal_mc_manifest_decision_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_signal_mc_manifest_decision_audit.py"])
    if not SIGNAL_MC_MANIFEST_DECISION_SUMMARY.exists():
        raise FileNotFoundError(SIGNAL_MC_MANIFEST_DECISION_SUMMARY)
    if not SIGNAL_MC_MANIFEST_DECISION_DASHBOARD.exists():
        raise FileNotFoundError(SIGNAL_MC_MANIFEST_DECISION_DASHBOARD)
    summary = json.loads(SIGNAL_MC_MANIFEST_DECISION_SUMMARY.read_text())
    rows = read_csv_checked(SIGNAL_MC_MANIFEST_DECISION_CSV, SIGNAL_MC_MANIFEST_DECISION_COLUMNS)
    expected_status = "signal_mc_manifest_decision_only_not_final_efficiency_input"
    expected_decisions = {
        "blocked_contract_role_large_D0_lead_only",
        "blocked_production_identity_reconciliation_required",
        "blocked_generic_substitution_requires_reviewer_decision",
    }
    if summary["source_pthat_stitching_summary"] != rel(PTHAT_AUDIT_SUMMARY):
        raise ValueError("Signal-MC manifest audit is not linked to the pThat stitching summary")
    if summary["source_generic_compatibility_summary"] != rel(PTHAT_GENERIC_COMPATIBILITY_SUMMARY):
        raise ValueError("Signal-MC manifest audit is not linked to the generic-compatibility audit")
    if summary["source_reconciliation_summary"] != rel(PTHAT_SOURCE_RECONCILIATION_SUMMARY):
        raise ValueError("Signal-MC manifest audit is not linked to the source-reconciliation probe")
    if summary["promotion_status"] != expected_status:
        raise ValueError("Signal-MC manifest audit unexpectedly promoted")
    if len(rows) != 8 or int(summary["required_manifest_slots"]) != 8:
        raise ValueError("Signal-MC manifest decision audit must cover eight BeamA/B pThat slots")
    expected_counts = {
        "approved_final_manifest_slots": 0,
        "beam_labeled_candidate_slots": 6,
        "generic_substitution_candidate_slots": 2,
        "no_candidate_slots": 0,
        "contract_role_blocked_slots": 2,
        "production_identity_blocked_slots": 4,
        "generic_substitution_blocked_slots": 2,
        "representative_event_content_complete_generic_slots": 2,
        "xrootd_first_file_ok_slots": 6,
    }
    for key, expected in expected_counts.items():
        if int(summary[key]) != expected:
            raise ValueError(f"Signal-MC manifest decision count changed for {key}: {summary[key]}")
    if {row["manifest_decision_status"] for row in rows} != expected_decisions:
        raise ValueError("Signal-MC manifest decision statuses changed unexpectedly")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("Signal-MC manifest rows have inconsistent promotion status")
    generic_rows = [
        row
        for row in rows
        if row["candidate_dataset_role"] == "generic_dataset_substitution_candidate"
    ]
    if len(generic_rows) != 2:
        raise ValueError("Signal-MC manifest audit must keep two generic-substitution candidate rows")
    if any(
        row["generic_compatibility_status"] != "metadata_compatible_but_beam_identity_unresolved"
        for row in generic_rows
    ):
        raise ValueError("Signal-MC generic-substitution rows lost their compatibility caveat")
    if int(summary["approved_final_manifest_slots"]) != 0:
        raise ValueError("Signal-MC manifest audit must not approve final efficiency slots")
    return summary


def run_signal_mc_production_identity_reconciliation_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_signal_mc_production_identity_reconciliation_audit.py"])
    if not SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY.exists():
        raise FileNotFoundError(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY)
    if not SIGNAL_MC_PRODUCTION_IDENTITY_DASHBOARD.exists():
        raise FileNotFoundError(SIGNAL_MC_PRODUCTION_IDENTITY_DASHBOARD)
    summary = json.loads(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY.read_text())
    rows = read_csv_checked(SIGNAL_MC_PRODUCTION_IDENTITY_CSV, SIGNAL_MC_PRODUCTION_IDENTITY_COLUMNS)
    expected_status = "production_identity_reconciliation_only_not_final_mc_manifest"
    expected_identity_statuses = {
        "blocked_no_official_filtered_reference_for_pthat0",
        "blocked_large_production_vs_official_filtered_1M_mismatch",
        "blocked_generic_substitution_plus_production_identity_unresolved",
    }
    if summary["source_manifest_decision_summary"] != rel(SIGNAL_MC_MANIFEST_DECISION_SUMMARY):
        raise ValueError("Production-identity audit is not linked to the manifest-decision summary")
    if summary["source_pthat_stitching_summary"] != rel(PTHAT_AUDIT_SUMMARY):
        raise ValueError("Production-identity audit is not linked to the pThat stitching summary")
    if summary["promotion_status"] != expected_status:
        raise ValueError("Production-identity audit unexpectedly promoted")
    if len(rows) != 8 or int(summary["audit_rows"]) != 8:
        raise ValueError("Production-identity audit must cover eight manifest slots")
    expected_counts = {
        "official_filtered_reference_rows": 6,
        "large_production_like_candidate_rows": 8,
        "pthat0_no_official_reference_rows": 2,
        "large_vs_official_mismatch_rows": 4,
        "generic_plus_production_identity_rows": 2,
    }
    for key, expected in expected_counts.items():
        if int(summary[key]) != expected:
            raise ValueError(f"Production-identity count changed for {key}: {summary[key]}")
    if {row["production_identity_status"] for row in rows} != expected_identity_statuses:
        raise ValueError("Production-identity audit statuses changed unexpectedly")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("Production-identity rows have inconsistent promotion status")
    if float(summary["min_official_to_large_D0_xsec_ratio"]) >= 0.05:
        raise ValueError("Production-identity audit lost the pThat2 effective-xsec mismatch")
    if float(summary["max_official_to_large_D0_xsec_ratio"]) <= 0.20:
        raise ValueError("Production-identity audit lost the pThat8 effective-xsec mismatch")
    if float(summary["min_candidate_to_official_filtered_event_ratio"]) <= 90.0:
        raise ValueError("Production-identity candidate/event denominator ratio is unexpectedly small")
    if float(summary["max_candidate_large_D0_event_delta_fraction"]) >= 0.02:
        raise ValueError("Production-identity candidates no longer look 100M-scale")
    return summary


def run_signal_mc_denominator_readiness_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_signal_mc_denominator_readiness_audit.py"])
    if not SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY.exists():
        raise FileNotFoundError(SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY)
    if not SIGNAL_MC_DENOMINATOR_READINESS_DASHBOARD.exists():
        raise FileNotFoundError(SIGNAL_MC_DENOMINATOR_READINESS_DASHBOARD)
    summary = json.loads(SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY.read_text())
    rows = read_csv_checked(
        SIGNAL_MC_DENOMINATOR_READINESS_CSV,
        SIGNAL_MC_DENOMINATOR_READINESS_COLUMNS,
    )
    expected_status = "signal_mc_denominator_readiness_only_not_final_efficiency_input"
    if summary["promotion_status"] != expected_status:
        raise ValueError("Signal-MC denominator readiness audit unexpectedly promoted")
    if len(rows) != 8 or int(summary["manifest_slot_rows"]) != 8:
        raise ValueError("Signal-MC denominator readiness audit must cover eight manifest slots")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("Signal-MC denominator readiness rows have inconsistent promotion status")
    if int(summary["slots_with_candidate_dataset"]) != 8:
        raise ValueError("Signal-MC denominator readiness lost candidate dataset coverage")
    if int(summary["slots_with_xrootd_first_file_ok"]) != 6:
        raise ValueError("Signal-MC denominator readiness lost XRootD first-file evidence")
    if int(summary["slots_with_required_content_evidence"]) != 3:
        raise ValueError("Signal-MC denominator readiness lost required-content evidence slots")
    if int(summary["slots_ready_for_final_denominator_production"]) != 0:
        raise ValueError("Signal-MC denominator readiness unexpectedly found final-ready denominators")
    if int(summary["slots_ready_for_final_selected_numerator_production"]) != 0:
        raise ValueError("Signal-MC denominator readiness unexpectedly found final-ready numerators")
    if int(summary["pthat0_role_blocked_slots"]) != 2:
        raise ValueError("Signal-MC denominator readiness lost pThat0 role blockers")
    if int(summary["production_identity_blocked_slots"]) != 4:
        raise ValueError("Signal-MC denominator readiness lost production-identity blockers")
    if int(summary["generic_substitution_blocked_slots"]) != 2:
        raise ValueError("Signal-MC denominator readiness lost generic-substitution blockers")
    if summary["source_links"]["manifest_decision_summary"] != rel(SIGNAL_MC_MANIFEST_DECISION_SUMMARY):
        raise ValueError("Signal-MC denominator readiness is not linked to the manifest-decision summary")
    if summary["source_links"]["production_identity_summary"] != rel(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY):
        raise ValueError("Signal-MC denominator readiness is not linked to the production-identity summary")
    return summary


def run_twiki_2024_official_mc_manifest_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_twiki_2024_official_mc_manifest_audit.py"])
    if not TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY.exists():
        raise FileNotFoundError(TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY)
    if not TWIKI_2024_OFFICIAL_MC_MANIFEST_DASHBOARD.exists():
        raise FileNotFoundError(TWIKI_2024_OFFICIAL_MC_MANIFEST_DASHBOARD)
    summary = json.loads(TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY.read_text())
    rows = read_csv_checked(
        TWIKI_2024_OFFICIAL_MC_MANIFEST_CSV,
        TWIKI_2024_OFFICIAL_MC_MANIFEST_COLUMNS,
    )
    expected_status = "twiki_2024_final_official_source_not_final_efficiency_input"
    expected_final_status = "final_official_signal_mc_source_not_efficiency_ready"
    if summary["promotion_status"] != expected_status:
        raise ValueError("Twiki 2024 Official MC manifest was unexpectedly promoted")
    if len(rows) != 6 or int(summary["twiki_2024_official_mc_rows"]) != 6:
        raise ValueError("Twiki 2024 Official MC audit must keep six source rows")
    if int(summary["forced_d0_signal_rows"]) != 4:
        raise ValueError("Twiki 2024 Official MC audit must keep four forced-D0 rows")
    if int(summary["final_official_signal_mc_source_rows"]) != 4:
        raise ValueError("Twiki 2024 forced-D0 rows are no longer final official sources")
    if int(summary["lxplus_validated_forest_source_rows"]) != 4:
        raise ValueError("Twiki 2024 forced-D0 forests are not fully lxplus validated")
    if int(summary["lxplus_forest_root_files_total"]) <= 0:
        raise ValueError("Twiki 2024 lxplus validation lost the forest file inventory")
    if int(summary["promoted_final_efficiency_rows"]) != 0:
        raise ValueError("Twiki 2024 Official MC audit must not promote final efficiencies")
    forced_rows = [row for row in rows if row["source_role"] == "forced_d0_signal_mc"]
    if len(forced_rows) != 4:
        raise ValueError("Twiki 2024 Official MC CSV lost forced-D0 rows")
    if {row["final_manifest_status"] for row in forced_rows} != {expected_final_status}:
        raise ValueError("Twiki 2024 forced-D0 rows lost their final official source status")
    if {row["pthat_min_GeV"] for row in forced_rows} != {"0"}:
        raise ValueError("Twiki 2024 forced-D0 source pThat values changed unexpectedly")
    if {row["photon_beam"] for row in forced_rows} != {"PhotonBeamA", "PhotonBeamB"}:
        raise ValueError("Twiki 2024 forced-D0 source beams changed unexpectedly")
    if {row["promptness"] for row in forced_rows} != {"prompt", "nonprompt"}:
        raise ValueError("Twiki 2024 forced-D0 source promptness changed unexpectedly")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("Twiki 2024 Official MC rows have inconsistent promotion status")
    return summary


def run_trigger_lumi_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_trigger_lumi_audit.py"])
    if not TRIGGER_LUMI_AUDIT_SUMMARY.exists():
        raise FileNotFoundError(TRIGGER_LUMI_AUDIT_SUMMARY)
    summary = json.loads(TRIGGER_LUMI_AUDIT_SUMMARY.read_text())
    if summary["lumi_prescale_source_probe_summary"] != rel(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY):
        raise ValueError("Trigger/lumi audit is not linked to the luminosity/prescale source probe")
    if summary["lumi_prescale_source_probe_remote_brilcalc_present_rows"] != 0:
        raise ValueError("Trigger/lumi audit unexpectedly found remote brilcalc")
    if summary["lumi_prescale_source_probe_local_brilcalc_runnable_rows"] != 2:
        raise ValueError("Trigger/lumi audit lost local diagnostic brilcalc startup")
    if summary["lumi_prescale_source_probe_local_brilcalc_query_backend_ready_rows"] != 0:
        raise ValueError("Trigger/lumi audit unexpectedly found a query-ready local backend")
    if summary["lumi_prescale_source_probe_local_brilcalc_lumi_query_smoke_rows"] != 1:
        raise ValueError("Trigger/lumi audit lost the one-lumisection query smoke row")
    if summary["lumi_prescale_source_probe_local_brilcalc_lumi_query_timeout_rows"] != 1:
        raise ValueError("Trigger/lumi audit lost the DB-connect/query timeout classification")
    if summary["lumi_prescale_source_probe_local_sqlalchemy_cx_oracle_engine_constructible_rows"] != 1:
        raise ValueError("Trigger/lumi audit lost cx_Oracle engine construction evidence")
    if summary["lumi_prescale_source_probe_local_sqlalchemy_frontier_engine_constructible_rows"] != 0:
        raise ValueError("Trigger/lumi audit unexpectedly constructed a real Frontier engine")
    if not summary["lumi_prescale_source_probe_local_cx_oracle_module_is_oracledb_bridge"]:
        raise ValueError("Trigger/lumi audit lost the python-oracledb bridge classification")
    if not summary["lumi_prescale_source_probe_local_oracledb_importable"]:
        raise ValueError("Trigger/lumi audit lost the python-oracledb dependency")
    if not summary["lumi_prescale_source_probe_local_frontier_module_present"]:
        raise ValueError("Trigger/lumi audit lost the local Frontier shim")
    if not summary["lumi_prescale_source_probe_local_frontier_module_is_workspace_shim"]:
        raise ValueError("Trigger/lumi audit must keep the Frontier module classified as a shim")
    if not summary["lumi_prescale_source_probe_remote_dasgoclient_present"]:
        raise ValueError("Trigger/lumi audit must preserve positive remote DAS access check")
    if summary["figure005_seed_leading_track_summary"] != rel(FIGURE005_SEED_LEADING_TRACK_SUMMARY):
        raise ValueError("Trigger/lumi audit is not linked to the Figure 005 selected-seed sidecar")
    if int(summary["figure005_seed_leading_track_values"]) != 55:
        raise ValueError("Trigger/lumi audit lost the 55 selected-seed leading-track values")
    return summary


def run_figure005_trigger_map_readiness_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_figure005_trigger_map_readiness_audit.py"])
    if not FIGURE005_TRIGGER_READINESS_SUMMARY.exists():
        raise FileNotFoundError(FIGURE005_TRIGGER_READINESS_SUMMARY)
    summary = json.loads(FIGURE005_TRIGGER_READINESS_SUMMARY.read_text())
    readiness_rows = read_csv_checked(
        FIGURE005_TRIGGER_READINESS_AUDIT,
        CSV_SCHEMAS["figure005_trigger_map_readiness_audit.csv"],
    )
    occupancy_rows = read_csv_checked(
        FIGURE005_TRIGGER_OCCUPANCY,
        CSV_SCHEMAS["figure005_trigger_bit_occupancy_by_bin.csv"],
    )
    if len(readiness_rows) != 8:
        raise ValueError("Figure 005 trigger-map readiness audit must have 8 rows")
    if len(occupancy_rows) != 18:
        raise ValueError("Figure 005 trigger-bit occupancy audit must have 18 final-bin rows")
    if int(summary["readiness_rows"]) != len(readiness_rows):
        raise ValueError("Figure 005 readiness summary/readiness CSV row counts disagree")
    if int(summary["occupancy_rows"]) != len(occupancy_rows):
        raise ValueError("Figure 005 readiness summary/occupancy CSV row counts disagree")
    if int(summary["blocked_requirement_rows"]) != 4:
        raise ValueError("Figure 005 audit should keep four final requirements blocked")
    if summary["promotion_status"] != "readiness_and_occupancy_only_no_trigger_efficiency":
        raise ValueError("Figure 005 audit unexpectedly changed promotion status")
    if any(
        row["promotion_status"] != "diagnostic_only_trigger_bit_occupancy_not_efficiency"
        for row in occupancy_rows
    ):
        raise ValueError("Figure 005 occupancy rows must remain diagnostic-only")
    blocker_text = " ".join(summary["remaining_blockers"]).lower()
    for required in ["leading high-purity-track", "emulated l1 jet8", "zdcor denominator"]:
        if required not in blocker_text:
            raise ValueError(f"Figure 005 blockers no longer mention {required}")
    if int(summary["seed_leading_track_seed_events"]) != 55:
        raise ValueError("Figure 005 selected-seed leading-track diagnostic must retain 55 seed events")
    if int(summary["seed_leading_track_values"]) != int(summary["seed_leading_track_seed_events"]):
        raise ValueError("Figure 005 selected-seed leading-track values no longer cover all seed events")
    if int(summary["seed_leading_track_events_pt_ge_8"]) <= 0:
        raise ValueError("Figure 005 selected-seed leading-track diagnostic lost its pt>=8 GeV support")
    if not FIGURE005_SEED_LEADING_TRACK_SUMMARY.exists():
        raise FileNotFoundError(FIGURE005_SEED_LEADING_TRACK_SUMMARY)
    return summary


def validate_figure005_trigger_denominator_probes() -> dict[str, object]:
    if not FIGURE005_DENOMINATOR_SOURCE_SUMMARY.exists():
        raise FileNotFoundError(FIGURE005_DENOMINATOR_SOURCE_SUMMARY)
    if not FIGURE005_DENOMINATOR_EVENT_SUMMARY.exists():
        raise FileNotFoundError(FIGURE005_DENOMINATOR_EVENT_SUMMARY)
    source_summary = json.loads(FIGURE005_DENOMINATOR_SOURCE_SUMMARY.read_text())
    event_summary = json.loads(FIGURE005_DENOMINATOR_EVENT_SUMMARY.read_text())
    trigger_inventory = json.loads(FIGURE005_DENOMINATOR_TRIGGER_INVENTORY.read_text())
    source_rows = read_csv_checked(
        FIGURE005_DENOMINATOR_SOURCE_CANDIDATES,
        FIGURE005_DENOMINATOR_SOURCE_COLUMNS,
    )
    event_rows = read_csv_checked(
        FIGURE005_DENOMINATOR_EVENT_ROWS,
        FIGURE005_DENOMINATOR_EVENT_COLUMNS,
    )
    trigger_rows = read_csv_checked(
        FIGURE005_DENOMINATOR_TRIGGER_ROWS,
        FIGURE005_DENOMINATOR_TRIGGER_COLUMNS,
    )
    if len(source_rows) != 7:
        raise ValueError("Figure 005 denominator source probe must have six ZeroBias rows plus EmptyBX")
    zero_bias_rows = [
        row
        for row in source_rows
        if row["source_role"] == "candidate_zero_bias_denominator_source"
    ]
    if len(zero_bias_rows) != 6:
        raise ValueError("Figure 005 denominator source probe must cover HIPhysicsRawPrime0-5")
    if int(source_summary["zero_bias_rows"]) != 6:
        raise ValueError("Figure 005 denominator source summary row count changed")
    if int(source_summary["zero_bias_total_events"]) <= 0:
        raise ValueError("Figure 005 denominator source probe has no events")
    if int(source_summary["run374970_samples_found_for_zero_bias_rows"]) != 6:
        raise ValueError("Figure 005 denominator source probe must find run 374970 in all six streams")
    if source_summary["promotion_status"] != "source_probe_only_not_trigger_denominator":
        raise ValueError("Figure 005 denominator source probe unexpectedly promoted")
    if any(row["promotion_status"] != source_summary["promotion_status"] for row in source_rows):
        raise ValueError("Figure 005 denominator source rows have inconsistent status")
    if int(source_summary["representative_event_content_present_count"]) != int(
        source_summary["representative_event_content_required_count"]
    ):
        raise ValueError("Figure 005 denominator representative event content is incomplete")
    if trigger_inventory["promotion_status"] != source_summary["promotion_status"]:
        raise ValueError("Figure 005 trigger inventory status disagrees with source summary")

    expected_event_status = "bounded_event_readout_probe_not_trigger_denominator"
    if event_summary["promotion_status"] != expected_event_status:
        raise ValueError("Figure 005 denominator event probe unexpectedly promoted")
    if int(event_summary["events_processed"]) != len(event_rows):
        raise ValueError("Figure 005 denominator event summary/event CSV row counts disagree")
    if int(event_summary["trigger_path_rows"]) != len(trigger_rows):
        raise ValueError("Figure 005 denominator trigger path row count disagrees")
    if int(event_summary["events_processed"]) <= 0:
        raise ValueError("Figure 005 denominator event probe has no events")
    if int(event_summary["hlt_product_valid_events"]) != int(event_summary["events_processed"]):
        raise ValueError("Figure 005 denominator event probe did not read HLT results in every event")
    if int(event_summary["events_with_zero_bias_accept"]) <= 0:
        raise ValueError("Figure 005 denominator event probe saw no ZeroBias-accepted events")
    if int(event_summary["events_with_zdc_accept"]) <= 0:
        raise ValueError("Figure 005 denominator event probe saw no ZDC-accepted events")
    if int(event_summary["events_with_jet_accept"]) <= 0:
        raise ValueError("Figure 005 denominator event probe saw no jet-accepted events")
    if any(row["promotion_status"] != expected_event_status for row in event_rows):
        raise ValueError("Figure 005 denominator event rows have inconsistent status")
    if any(row["promotion_status"] != expected_event_status for row in trigger_rows):
        raise ValueError("Figure 005 denominator trigger rows have inconsistent status")
    for collection in ["packedPFCandidates", "hiPixelTracks", "lostTracks"]:
        if int(event_summary["collections_valid_counts"][collection]) != int(
            event_summary["events_processed"]
        ):
            raise ValueError(f"Figure 005 denominator event probe did not validate {collection}")
    return {
        "source": source_summary,
        "event": event_summary,
        "source_rows": len(source_rows),
        "zero_bias_rows": len(zero_bias_rows),
        "event_rows": len(event_rows),
        "trigger_rows": len(trigger_rows),
    }


def run_figure005_trigger_lumi_promotion_gate_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_figure005_trigger_lumi_promotion_gate_audit.py"])
    if not FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY.exists():
        raise FileNotFoundError(FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY)
    summary = json.loads(FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY.read_text())
    rows = read_csv_checked(
        FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_AUDIT,
        CSV_SCHEMAS["figure005_trigger_lumi_promotion_gate_audit.csv"],
    )
    expected_status = "trigger_lumi_promotion_gate_only_not_final_inputs"
    if summary["promotion_status"] != expected_status:
        raise ValueError("Figure 005 trigger/lumi promotion gate unexpectedly promoted")
    if len(rows) != 11 or int(summary["gate_rows"]) != 11:
        raise ValueError("Figure 005 trigger/lumi promotion gate audit must have 11 rows")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("Figure 005 trigger/lumi promotion-gate rows have inconsistent status")
    if int(summary["partial_or_source_evidence_gate_rows"]) != 6:
        raise ValueError("Figure 005 trigger/lumi gate audit lost partial/source evidence rows")
    if int(summary["contract_unresolved_gate_rows"]) != 2:
        raise ValueError("Figure 005 trigger/lumi gate audit should keep two contract-unresolved rows")
    if int(summary["blocked_promotion_gate_rows"]) != 5:
        raise ValueError("Figure 005 trigger/lumi gate audit should keep five blocked promotion gates")
    if int(summary["promoted_final_input_rows"]) != 0:
        raise ValueError("Figure 005 trigger/lumi gate audit unexpectedly promoted final inputs")
    if int(summary["hi_physics_rawprime0_5_source_rows"]) != 6:
        raise ValueError("Figure 005 trigger/lumi gate audit lost HIPhysicsRawPrime0-5 source rows")
    if int(summary["hi_physics_rawprime0_5_run374970_streams"]) != 6:
        raise ValueError("Figure 005 trigger/lumi gate audit lost run-374970 coverage")
    if int(summary["bounded_event_probe_events"]) != 200:
        raise ValueError("Figure 005 trigger/lumi gate audit lost bounded event-probe coverage")
    if int(summary["bounded_event_probe_trigger_path_rows"]) != 277:
        raise ValueError("Figure 005 trigger/lumi gate audit trigger-path count changed")
    if int(summary["selected_seed_event_rows"]) != 55:
        raise ValueError("Figure 005 trigger/lumi gate audit lost selected-seed event rows")
    if int(summary["selected_seed_same_entry_matches"]) != 55:
        raise ValueError("Figure 005 trigger/lumi gate audit lost same-entry selected-seed matches")
    if int(summary["selected_seed_leading_track_values"]) != 55:
        raise ValueError("Figure 005 trigger/lumi gate audit lost selected-seed leading-track values")
    if int(summary["schema_complete_groups"]) != int(summary["schema_total_groups"]):
        raise ValueError("Figure 005 trigger/lumi gate audit lost complete ReForest schema coverage")
    if int(summary["runnable_brilcalc_rows"]) != 0:
        raise ValueError("Figure 005 trigger/lumi gate audit unexpectedly found query-capable brilcalc")
    if int(summary["remote_hybrid_bril_route_rows"]) != 1:
        raise ValueError("Figure 005 trigger/lumi gate audit lost the remote hybrid BRIL route")
    if float(summary["remote_bril_raw_hfoc_recorded_nb"]) <= 0:
        raise ValueError("Figure 005 trigger/lumi gate audit lost raw HFOC BRIL luminosity")
    if float(summary["remote_bril_raw_hfet_recorded_nb"]) <= 0:
        raise ValueError("Figure 005 trigger/lumi gate audit lost raw HFET BRIL luminosity")
    if int(summary["remote_bril_raw_missing_lumisections_vs_good_zdc"]) != 190:
        raise ValueError("Figure 005 trigger/lumi gate audit changed the Good-ZDC/BRIL LS mismatch")
    if int(summary["diagnostic_brilcalc_rows"]) != 2:
        raise ValueError("Figure 005 trigger/lumi gate audit lost diagnostic local brilcalc startup")
    if int(summary["local_brilcalc_lumi_query_smoke_rows"]) != 1:
        raise ValueError("Figure 005 trigger/lumi gate audit lost the one-lumisection query smoke row")
    if int(summary["local_brilcalc_lumi_query_timeout_rows"]) != 1:
        raise ValueError("Figure 005 trigger/lumi gate audit lost the DB-connect/query timeout classification")
    if int(summary["local_sqlalchemy_cx_oracle_engine_constructible_rows"]) != 1:
        raise ValueError("Figure 005 trigger/lumi gate audit lost cx_Oracle engine construction evidence")
    if int(summary["local_sqlalchemy_frontier_engine_constructible_rows"]) != 0:
        raise ValueError("Figure 005 trigger/lumi gate audit unexpectedly constructed a real Frontier engine")
    if not bool(summary["local_cx_oracle_module_is_oracledb_bridge"]):
        raise ValueError("Figure 005 trigger/lumi gate audit lost the python-oracledb bridge classification")
    if not bool(summary["remote_dasgoclient_present"]):
        raise ValueError("Figure 005 trigger/lumi gate audit lost positive remote DAS evidence")
    source_links = summary["source_summaries"]
    if source_links["figure005_denominator_source_summary"] != rel(FIGURE005_DENOMINATOR_SOURCE_SUMMARY):
        raise ValueError("Figure 005 trigger/lumi gate audit source-summary link changed")
    if source_links["reforest_zdc_l1_event_values_summary"] != rel(REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY):
        raise ValueError("Figure 005 trigger/lumi gate audit event-values link changed")
    if source_links["lumi_prescale_source_probe_summary"] != rel(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY):
        raise ValueError("Figure 005 trigger/lumi gate audit lumi-probe link changed")
    if source_links["remote_bril_good_zdc_lumi_summary"] != rel(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY):
        raise ValueError("Figure 005 trigger/lumi gate audit remote BRIL source link changed")
    statuses = {row["promotion_gate_status"] for row in rows}
    for required in {
        "blocked_no_reviewer_accepted_denominator_family",
        "blocked_missing_independent_or_emulated_l1_jet8",
        "partial_remote_hybrid_bril_route_not_final_lumi",
        "partial_remote_bril_lumi_source_not_promoted",
        "blocked_effective_lumi_prescale_decomposition_missing",
        "blocked_hfet_overlap_prescale_missing",
        "blocked_missing_d0_binned_trigger_correction",
    }:
        if required not in statuses:
            raise ValueError(f"Figure 005 trigger/lumi gate audit lost {required}")
    return summary


def run_trigger_lumi_prescale_final_input_promotion() -> dict[str, object]:
    run([sys.executable, "scripts/promote_trigger_lumi_prescale_inputs.py"])
    run([sys.executable, "scripts/promote_trigger_lumi_prescale_to_final_inputs.py"])
    if not FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY.exists():
        raise FileNotFoundError(FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY)
    if not FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT.exists():
        raise FileNotFoundError(FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT)
    summary = json.loads(FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_SUMMARY.read_text())
    with FINAL_TRIGGER_LUMI_PRESCALE_INPUT_PROMOTION_AUDIT.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    if summary["promotion_status"] != "trigger_lumi_prescale_fields_promoted_into_strict_final_inputs":
        raise ValueError("trigger/lumi/prescale final-input promotion did not reach promoted status")
    if int(summary["promoted_rows"]) != 18 or len(rows) != 18:
        raise ValueError("trigger/lumi/prescale final-input promotion must cover all 18 final bins")
    if int(summary["promoted_lowpt_rows"]) != 2:
        raise ValueError("trigger/lumi/prescale final-input promotion lost the two low-pT rows")
    if int(summary["promoted_highpt_rows"]) != 16:
        raise ValueError("trigger/lumi/prescale final-input promotion lost the sixteen high-pT rows")
    if any(row["promotion_state"] != summary["promotion_status"] for row in rows):
        raise ValueError("trigger/lumi/prescale final-input promotion audit rows have inconsistent status")
    return summary


def run_mc_efficiency_final_input_promotion() -> dict[str, object]:
    run([sys.executable, "scripts/promote_twiki_2024_mc_efficiencies.py"])
    run([sys.executable, "scripts/promote_mc_efficiencies_to_final_inputs.py"])
    if not FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY.exists():
        raise FileNotFoundError(FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY)
    if not FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT.exists():
        raise FileNotFoundError(FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT)
    summary = json.loads(FINAL_MC_EFFICIENCY_INPUT_PROMOTION_SUMMARY.read_text())
    with FINAL_MC_EFFICIENCY_INPUT_PROMOTION_AUDIT.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    if summary["promotion_status"] != "official_twiki_2024_mc_efficiency_fields_promoted_into_strict_final_inputs":
        raise ValueError("MC efficiency final-input promotion did not reach promoted status")
    if int(summary["promoted_rows"]) != 18 or len(rows) != 18:
        raise ValueError("MC efficiency final-input promotion must cover all 18 final bins")
    if int(summary["event_efficiency_promoted_rows"]) != 18:
        raise ValueError("MC efficiency final-input promotion lost event-efficiency rows")
    if int(summary["d0_efficiency_promoted_rows"]) != 18:
        raise ValueError("MC efficiency final-input promotion lost D0-efficiency rows")
    if float(summary["max_product_minus_nominal_abs"]) > 5e-13:
        raise ValueError("MC efficiency event*D0 split no longer reproduces the nominal source efficiency")
    if any(row["promotion_state"] != summary["promotion_status"] for row in rows):
        raise ValueError("MC efficiency final-input promotion audit rows have inconsistent status")
    return summary


def run_figure010_process_label_readiness_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_figure010_process_label_readiness_audit.py"])
    if not FIGURE010_PROCESS_LABEL_SUMMARY.exists():
        raise FileNotFoundError(FIGURE010_PROCESS_LABEL_SUMMARY)
    summary = json.loads(FIGURE010_PROCESS_LABEL_SUMMARY.read_text())
    audit_rows = read_csv_checked(
        FIGURE010_PROCESS_LABEL_AUDIT,
        CSV_SCHEMAS["figure010_process_label_readiness_audit.csv"],
    )
    hist_rows = read_csv_checked(
        FIGURE010_DIRECT_HFEMAX_HIST,
        CSV_SCHEMAS["figure010_direct_hfemax_histograms.csv"],
    )
    if len(audit_rows) != 8:
        raise ValueError("Figure 010 process-label readiness audit must have 8 rows")
    if int(summary["audit_rows"]) != len(audit_rows):
        raise ValueError("Figure 010 process-label summary/audit row counts disagree")
    if len(hist_rows) != 480 or int(summary["histogram_rows"]) != len(hist_rows):
        raise ValueError("Figure 010 direct HFEMax histogram sidecar must have 480 rows")
    if int(summary["sample_rows"]) != 4:
        raise ValueError("Figure 010 process-label audit should cover four local pThat0 MC samples")
    if int(summary["tree_entries_total"]) != 800000:
        raise ValueError("Figure 010 process-label audit should cover 800000 local MC tree entries")
    if int(summary["required_branch_complete_samples"]) != 4:
        raise ValueError("Figure 010 process-label audit should find all required branches in four samples")
    if int(summary["figure010_direct_candidate_rows"]) <= 0:
        raise ValueError("Figure 010 process-label audit should retain nonzero direct candidate rows")
    if int(summary["figure010_resolved_candidate_rows"]) != 0:
        raise ValueError("Figure 010 process-label audit unexpectedly found nominal resolved candidates")
    if int(summary["samples_with_nonzero_resolved_candidates"]) != 0:
        raise ValueError("Figure 010 process-label audit unexpectedly found a nonzero resolved sample")
    if summary["resolved_process_id"] != 113:
        raise ValueError("Figure 010 process-label audit should use the nominal resolved ProcessID 113")
    expected_status = "readiness_only_nominal_resolved_label_empty_not_final_figure010"
    if summary["promotion_status"] != expected_status:
        raise ValueError("Figure 010 process-label audit unexpectedly promoted")
    if any(row["promotion_status"] != expected_status for row in audit_rows):
        raise ValueError("Figure 010 process-label audit rows have inconsistent promotion status")
    blocker_text = " ".join(summary["remaining_blockers"]).lower()
    for required in ["resolved", "pthat", "reweighting"]:
        if required not in blocker_text:
            raise ValueError(f"Figure 010 blockers no longer mention {required}")
    return summary


def run_ngamma_hfminus_threshold_scan() -> dict[str, object]:
    run([sys.executable, "scripts/build_ngamma_hfminus_threshold_scan.py"])
    if not NGAMMA_HFMINUS_THRESHOLD_SUMMARY.exists():
        raise FileNotFoundError(NGAMMA_HFMINUS_THRESHOLD_SUMMARY)
    summary = json.loads(NGAMMA_HFMINUS_THRESHOLD_SUMMARY.read_text())
    scan_rows = read_csv_checked(NGAMMA_HFMINUS_THRESHOLD_SCAN, NGAMMA_HFMINUS_SCAN_COLUMNS)
    hist_rows = read_csv_checked(NGAMMA_HFMINUS_THRESHOLD_HIST, NGAMMA_HFMINUS_HIST_COLUMNS)
    metric_rows = read_csv_checked(NGAMMA_HFMINUS_THRESHOLD_METRICS, NGAMMA_HFMINUS_METRIC_COLUMNS)
    if len(scan_rows) != 81 or int(summary["scan_rows"]) != len(scan_rows):
        raise ValueError("Ngamma/HF-minus threshold scan must have 81 rows")
    if len(hist_rows) != 4860 or int(summary["mass_histogram_rows"]) != len(hist_rows):
        raise ValueError("Ngamma/HF-minus mass histogram sidecar must have 4860 rows")
    if len(metric_rows) != 81 or int(summary["metric_rows"]) != len(metric_rows):
        raise ValueError("Ngamma/HF-minus threshold metrics must have 81 rows")
    if int(summary["figure011_rows"]) != 9 or int(summary["figure012_rows"]) != 72:
        raise ValueError("Ngamma/HF-minus scan should split as 9 Figure 011 and 72 Figure 012 rows")
    if int(summary["unique_thresholds"]) != 9:
        raise ValueError("Ngamma/HF-minus scan should keep nine threshold points")
    if int(summary["fit_ok_rows"]) <= 0:
        raise ValueError("Ngamma/HF-minus scan should retain nonzero fit-ok diagnostic rows")
    if int(summary["nominal_fit_ok_rows"]) <= 0:
        raise ValueError("Ngamma/HF-minus scan should have fit-ok rows at nominal 8.6 GeV")
    if summary["promotion_status"] != "candidate_raw_yield_sidecar_not_corrected_cross_section":
        raise ValueError("Ngamma/HF-minus scan unexpectedly promoted beyond candidate raw-yield status")
    if any(row["topology"] != "Ngamma" for row in scan_rows):
        raise ValueError("Ngamma/HF-minus scan rows must all use Ngamma topology")
    if any(row["side"] != "minus" for row in metric_rows):
        raise ValueError("Ngamma/HF-minus metric rows must all use minus side")
    blocker_text = " ".join(summary["remaining_blockers"]).lower()
    for required in ["efficiencies", "trigger", "corrected cross-section"]:
        if required not in blocker_text:
            raise ValueError(f"Ngamma/HF-minus blockers no longer mention {required}")
    return summary


def run_hf_threshold_scan_coverage_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_hf_threshold_scan_coverage_audit.py"])
    if not HF_THRESHOLD_SCAN_COVERAGE_SUMMARY.exists():
        raise FileNotFoundError(HF_THRESHOLD_SCAN_COVERAGE_SUMMARY)
    summary = json.loads(HF_THRESHOLD_SCAN_COVERAGE_SUMMARY.read_text())
    rows = read_csv_checked(
        HF_THRESHOLD_SCAN_COVERAGE_AUDIT,
        CSV_SCHEMAS["hf_threshold_scan_coverage_audit.csv"],
    )
    if len(rows) != 8:
        raise ValueError("HF threshold-scan coverage audit must have 8 rows")
    if int(summary["audit_rows"]) != len(rows):
        raise ValueError("HF threshold-scan summary/audit row counts disagree")
    if int(summary["raw_scan_rows"]) != 81:
        raise ValueError("HF threshold-scan coverage should retain the 81-row plus-side raw scan")
    if int(summary["figure011_rows"]) != 9 or int(summary["figure012_rows"]) != 72:
        raise ValueError("HF threshold-scan coverage should split as 9 Figure 011 and 72 Figure 012 rows")
    if int(summary["unique_thresholds"]) != 9:
        raise ValueError("HF threshold-scan coverage should keep nine threshold points")
    if int(summary["hf_plus_metric_rows"]) != 81 or int(summary["hf_minus_metric_rows"]) != 81:
        raise ValueError("HF threshold-scan audit should cover 81 plus and 81 mirror-minus metric rows")
    if int(summary["ngamma_hfminus_raw_scan_rows"]) != 81:
        raise ValueError("HF threshold-scan audit should include the 81-row Ngamma/HF-minus raw scan")
    if int(summary["hf_minus_fit_ok_rows"]) <= 0:
        raise ValueError("HF threshold-scan audit should record nonzero HF-minus fit-ok rows")
    if not bool(summary["source_root_supports_hfminus_ngamma_scan"]):
        raise ValueError("HF threshold-scan audit should record source-ROOT support for mirror scan")
    if bool(summary["local_candidate_table_has_hfemax_minus"]):
        raise ValueError("HF threshold-scan audit unexpectedly found flat candidate-table hfemax_minus coverage")
    if bool(summary["local_candidate_table_has_zdc_n_gamma"]):
        raise ValueError("HF threshold-scan audit unexpectedly found flat candidate-table zdc_n_gamma coverage")
    if summary["promotion_status"] != "partial_plus_and_mirror_minus_raw_scans_not_corrected":
        raise ValueError("HF threshold-scan coverage audit unexpectedly promoted")
    if any(row["promotion_status"] != summary["promotion_status"] for row in rows):
        raise ValueError("HF threshold-scan coverage rows have inconsistent promotion status")
    blocker_text = " ".join(summary["remaining_blockers"]).lower()
    for required in ["corrected cross-section", "trigger and luminosity", "efficiencies"]:
        if required not in blocker_text:
            raise ValueError(f"HF threshold-scan blockers no longer mention {required}")
    return summary


def run_run_period_operational_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_run_period_operational_audit.py"])
    if not RUN_PERIOD_AUDIT_SUMMARY.exists():
        raise FileNotFoundError(RUN_PERIOD_AUDIT_SUMMARY)
    summary = json.loads(RUN_PERIOD_AUDIT_SUMMARY.read_text())
    audit_rows = read_csv_checked(
        FINAL_RUN_PERIOD_OPERATIONAL_AUDIT,
        CSV_SCHEMAS["final_run_period_operational_audit.csv"],
    )
    json_rows = read_csv_checked(
        FINAL_RUN_PERIOD_JSON_SUMMARY,
        CSV_SCHEMAS["final_run_period_certification_json_summary.csv"],
    )
    if len(audit_rows) != 13:
        raise ValueError("final run-period operational audit must have 13 rows")
    if len(json_rows) != 2:
        raise ValueError("final run-period certification JSON summary must have 2 rows")
    if not summary["good_zdc_exact_contract_alignment"]:
        raise ValueError("Good-ZDC certification JSON no longer aligns with the contracted run window")
    if not summary["good_zdc_subset_of_golden"]:
        raise ValueError("Good-ZDC certification JSON is not a subset of the Golden JSON")
    if int(summary["promoted_lumi_prescale_rows"]) != 0:
        raise ValueError("run-period audit unexpectedly promoted final luminosity/prescale rows")
    if summary["promotion_status"] != "not_promoted_final_lumi_prescale_audit_missing":
        raise ValueError("run-period audit promotion status changed unexpectedly")
    return summary


def run_vanderbilt_source_reforest_access_summary() -> dict[str, object]:
    run([sys.executable, "scripts/build_vanderbilt_source_reforest_access_summary.py"])
    required = [
        VANDERBILT_SOURCE_ACCESS_SUMMARY,
        VANDERBILT_SOURCE_ACCESS_CLASSIFICATION,
        VANDERBILT_SOURCE_ACCESS_SELECTED,
        VANDERBILT_SOURCE_ACCESS_ROOT_MANIFEST,
        VANDERBILT_SOURCE_ACCESS_ROOT_COUNTS,
        VANDERBILT_SOURCE_ACCESS_ROOT_SCHEMA_PROBE,
        VANDERBILT_SOURCE_ACCESS_ROOT_SCHEMA_PROBE_SUMMARY,
        VANDERBILT_SOURCE_ACCESS_DASHBOARD,
    ]
    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)
    summary = json.loads(VANDERBILT_SOURCE_ACCESS_SUMMARY.read_text())
    classification_rows = read_tsv_dict(VANDERBILT_SOURCE_ACCESS_CLASSIFICATION)
    selected_rows = read_tsv_dict(VANDERBILT_SOURCE_ACCESS_SELECTED)
    root_manifest_line_count = count_nonempty_lines(VANDERBILT_SOURCE_ACCESS_ROOT_MANIFEST)
    root_count_line_count = count_nonempty_lines(VANDERBILT_SOURCE_ACCESS_ROOT_COUNTS)
    schema_probe_rows = read_csv(VANDERBILT_SOURCE_ACCESS_ROOT_SCHEMA_PROBE)
    if summary["promotion_status"] != "source_access_verified_not_canonical_skim_produced":
        raise ValueError("Vanderbilt source-access summary unexpectedly promoted canonical skims")
    if int(summary["top_level_directories"]) != 20:
        raise ValueError("Vanderbilt source-access top-level HIForward directory count changed")
    if int(summary["selected_source_candidates"]) != 20:
        raise ValueError("Vanderbilt source-access summary must select 20 20260212 sources")
    if not bool(summary["selected_hi_forward_complete"]):
        raise ValueError("Vanderbilt selected HIForward coverage is incomplete")
    if int(summary["manifest_rows"]) != 45:
        raise ValueError("Vanderbilt source-member manifest must have 45 rows")
    if len(classification_rows) != 45:
        raise ValueError("Vanderbilt classification TSV must have 45 rows")
    if len(selected_rows) != 20:
        raise ValueError("Vanderbilt selected source TSV must have 20 rows")
    if int(summary["root_file_manifest_rows"]) != 25544:
        raise ValueError("Vanderbilt ROOT-file manifest row count changed")
    if int(summary["root_file_total_from_counts"]) != 25544:
        raise ValueError("Vanderbilt ROOT-file count total is inconsistent")
    if root_manifest_line_count != 25544:
        raise ValueError("Vanderbilt ROOT-file manifest TSV must have 25544 rows")
    if root_count_line_count != 40:
        raise ValueError("Vanderbilt ROOT-file count TSV must have 40 rows")
    if int(summary["failed_root_leaf_rows"]) != 0:
        raise ValueError("Vanderbilt ROOT-file leaf listing has failures")
    if int(summary["root_schema_probe_rows"]) != 20:
        raise ValueError("Vanderbilt representative ROOT schema probe must have 20 rows")
    if int(summary["root_schema_probe_opened_non_zombie_rows"]) != 20:
        raise ValueError("Vanderbilt representative ROOT-open probe no longer opens 20 files")
    if int(summary["root_schema_probe_opened_with_candidate_trees"]) != 20:
        raise ValueError("Vanderbilt representative ROOT schema probe no longer finds 20 candidate-tree rows")
    if len(schema_probe_rows) != 20:
        raise ValueError("Vanderbilt schema-probe CSV must have 20 rows")
    if any(row["probe_status"] != "opened_with_candidate_trees" for row in schema_probe_rows):
        raise ValueError("Vanderbilt schema-probe row has unexpected status")
    return summary


def run_reforest_zdc_l1_schema_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_reforest_zdc_l1_seed_schema_audit.py"])
    if not REFOREST_ZDC_L1_SCHEMA_SUMMARY.exists():
        raise FileNotFoundError(REFOREST_ZDC_L1_SCHEMA_SUMMARY)
    summary = json.loads(REFOREST_ZDC_L1_SCHEMA_SUMMARY.read_text())
    branch_rows = read_csv_checked(REFOREST_ZDC_L1_BRANCH_AUDIT, REFOREST_ZDC_L1_BRANCH_COLUMNS)
    seed_rows = read_csv_checked(REFOREST_ZDC_L1_SEED_AUDIT, REFOREST_ZDC_L1_SEED_COLUMNS)
    if len(branch_rows) != 43:
        raise ValueError("ReForest ZDC/L1 schema branch audit must have 43 rows")
    if len(seed_rows) != 55:
        raise ValueError("ReForest ZDC/L1 seed coverage audit must have 55 rows")
    if int(summary["processed_seed_events"]) != 55:
        raise ValueError("ReForest ZDC/L1 schema audit should cover 55 processed exact seed events")
    for group, counts in summary["schema_group_coverage"].items():
        if int(counts["present"]) != int(counts["required"]):
            raise ValueError(f"ReForest ZDC/L1 schema audit is missing required branches for {group}")
    if int(summary["run375002_seed_events"]) < 1:
        raise ValueError("ReForest ZDC/L1 schema audit no longer includes the run-375002 seed event")
    if any(row["promotion_status"] != "schema_present_denominator_values_blocked" for row in branch_rows):
        raise ValueError("ReForest ZDC/L1 branch audit has unexpected promotion status")
    if any(row["promotion_status"] != "seed_coverage_only_not_trigger_or_lumi_input" for row in seed_rows):
        raise ValueError("ReForest ZDC/L1 seed audit has unexpected promotion status")
    return summary


def run_reforest_zdc_l1_event_value_dashboard() -> dict[str, object]:
    run([sys.executable, "scripts/build_reforest_zdc_l1_seed_event_value_dashboard.py"])
    required = [
        REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY,
        REFOREST_ZDC_L1_EVENT_VALUES,
        REFOREST_ZDC_L1_EVENT_VALUE_FILE,
        REFOREST_ZDC_L1_EVENT_VALUE_DASHBOARD,
    ]
    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)
    summary = json.loads(REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY.read_text())
    counts = summary["counts"]
    event_rows = read_csv_checked(REFOREST_ZDC_L1_EVENT_VALUES, REFOREST_ZDC_L1_EVENT_VALUE_COLUMNS)
    file_rows = read_csv_checked(REFOREST_ZDC_L1_EVENT_VALUE_FILE, REFOREST_ZDC_L1_EVENT_VALUE_FILE_COLUMNS)
    if len(event_rows) != 55:
        raise ValueError("ReForest ZDC/L1 event-value sidecar must have 55 event rows")
    if len(file_rows) != 55:
        raise ValueError("ReForest ZDC/L1 event-value file summary must have 55 file rows")
    if int(counts["processed_events"]) != 55:
        raise ValueError("ReForest ZDC/L1 event-value sidecar should process 55 events")
    if int(counts["same_entry_identity_matches"]) != 55:
        raise ValueError("ReForest ZDC/L1 event-value sidecar lost same-entry identity agreement")
    if int(counts["file_open_failures"]) != 0:
        raise ValueError("ReForest ZDC/L1 event-value extraction has file-open failures")
    if int(counts["leading_selected_hp_track_values"]) != 55:
        raise ValueError("ReForest ZDC/L1 event-value sidecar must have 55 leading selected HP-track values")
    if int(counts["offline_zdc_plausible_raw_values"]) + int(counts["offline_zdc_unvalidated_raw_outliers"]) != 55:
        raise ValueError("ReForest ZDC/L1 event-value sidecar ZDC sanity counts do not sum to 55")
    if any(
        row["promotion_status"] != "selected_seed_event_values_only_not_trigger_lumi_or_firmware_result"
        for row in event_rows
    ):
        raise ValueError("ReForest ZDC/L1 event-value rows have unexpected promotion status")
    if any(row["open_status"] != "opened" for row in file_rows):
        raise ValueError("ReForest ZDC/L1 event-value file summary has unopened files")
    return {
        **summary,
        "event_value_rows": len(event_rows),
        "file_summary_rows": len(file_rows),
        "dashboard": str(REFOREST_ZDC_L1_EVENT_VALUE_DASHBOARD.relative_to(WORKDIR)),
    }


def run_reforest_track_sidecar_exact55() -> dict[str, object]:
    run([sys.executable, "scripts/merge_fig17_18_reforest_event_maps_exact55.py"])
    run([sys.executable, "plots/figure_017_018/make_figure_017_018_reforest_track_diagnostic.py"])
    required = [
        REFOREST_EVENT_MAP_EXACT55,
        REFOREST_EVENT_MAP_EXACT55_SUMMARY,
        REFOREST_TRACK_SUMMARY_EXACT55,
        REFOREST_TRACK_EVENT_EXACT55,
        REFOREST_TRACK_FILE_EXACT55,
        REFOREST_TRACK_HIST_EXACT55,
        REFOREST_TRACK_DASHBOARD_EXACT55,
    ]
    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)
    event_map_summary = json.loads(REFOREST_EVENT_MAP_EXACT55_SUMMARY.read_text())
    track_summary = json.loads(REFOREST_TRACK_SUMMARY_EXACT55.read_text())
    event_map_rows = read_csv_checked(REFOREST_EVENT_MAP_EXACT55, REFOREST_EVENT_MAP_COLUMNS)
    event_rows = read_csv_checked(REFOREST_TRACK_EVENT_EXACT55, REFOREST_TRACK_EVENT_COLUMNS)
    hist_rows = read_csv_checked(REFOREST_TRACK_HIST_EXACT55, REFOREST_TRACK_HIST_COLUMNS)
    file_rows = read_csv_checked(REFOREST_TRACK_FILE_EXACT55, REFOREST_TRACK_FILE_COLUMNS)
    map_counts = event_map_summary["counts"]
    track_counts = track_summary["counts"]
    expected_map_counts = {
        "seed_events": 55,
        "event_map_rows": 55,
        "unique_exact_seed_events": 55,
        "duplicate_exact_seed_events": 0,
        "missing_seed_events": 0,
        "extra_seed_events": 0,
        "dfinder_same_entry_agreement_rows": 55,
        "missing16_route_files_opened": 4570,
    }
    for key, expected in expected_map_counts.items():
        if int(map_counts[key]) != expected:
            raise ValueError(f"exact55 event-map count changed {key}: {map_counts[key]}")
    expected_track_counts = {
        "event_map_rows": 55,
        "unique_exact_seed_events_used": 55,
        "seed_events_without_unique_exact_match": 0,
        "source_files_requested": 55,
        "source_files_opened": 55,
        "source_files_failed": 0,
        "processed_events": 55,
        "histogram_rows": 66,
        "figure_017_events": 53,
        "figure_018_events": 55,
    }
    for key, expected in expected_track_counts.items():
        if int(track_counts[key]) != expected:
            raise ValueError(f"exact55 track-sidecar count changed {key}: {track_counts[key]}")
    if len(event_map_rows) != 55 or len(event_rows) != 55 or len(file_rows) != 55 or len(hist_rows) != 66:
        raise ValueError("exact55 ReForest sidecar row counts changed unexpectedly")
    if any(row["match_status"] != "exact_run_lumi_event_found" for row in event_map_rows):
        raise ValueError("exact55 event map contains non-exact rows")
    if any(row["duplicate_status"] != "unique_exact_match" for row in event_map_rows):
        raise ValueError("exact55 event map contains duplicate-match rows")
    if any(row["dfinder_same_entry_status"] != "same_entry_event_id_agrees" for row in event_map_rows):
        raise ValueError("exact55 event map lost Dfinder same-entry agreement")
    if any(row["processing_status"] != "processed" for row in event_rows):
        raise ValueError("exact55 ReForest track sidecar has unprocessed events")
    if any(row["open_status"] != "opened" or row["track_tree_status"] != "present" for row in file_rows):
        raise ValueError("exact55 ReForest track sidecar has file-open/tree failures")
    return {
        "event_map_summary": event_map_summary,
        "track_summary": track_summary,
        "event_map_rows": len(event_map_rows),
        "event_rows": len(event_rows),
        "file_rows": len(file_rows),
        "histogram_rows": len(hist_rows),
        "dashboard": str(REFOREST_TRACK_DASHBOARD_EXACT55.relative_to(WORKDIR)),
    }


def run_d0_skim_ntrack_sidecar() -> dict[str, object]:
    run([sys.executable, "scripts/build_fig17_18_d0_skim_ntrack_sidecar.py"])
    if not D0_SKIM_NTRACK_SIDECAR_SUMMARY.exists():
        raise FileNotFoundError(D0_SKIM_NTRACK_SIDECAR_SUMMARY)
    summary = json.loads(D0_SKIM_NTRACK_SIDECAR_SUMMARY.read_text())
    event_rows = read_csv_checked(D0_SKIM_NTRACK_SIDECAR_EVENT, D0_SKIM_NTRACK_EVENT_COLUMNS)
    hist_rows = read_csv_checked(D0_SKIM_NTRACK_SIDECAR_HIST, D0_SKIM_NTRACK_HIST_COLUMNS)
    if len(event_rows) != 55:
        raise ValueError("D0-skim nTrack sidecar must cover all 55 seed events")
    if len(hist_rows) != 34:
        raise ValueError("D0-skim nTrack sidecar should have 34 histogram rows")
    if int(summary["seed_events"]) != 55:
        raise ValueError("D0-skim nTrack sidecar seed count changed")
    if int(summary["local_d0_skim_matched_events"]) != 55:
        raise ValueError("D0-skim nTrack sidecar no longer covers all local seed events")
    if int(summary["local_d0_skim_missing_events"]) != 0:
        raise ValueError("D0-skim nTrack sidecar has missing local seed events")
    if int(summary["reforest_validated_events"]) != 55:
        raise ValueError("D0-skim nTrack sidecar should validate against 55 ReForest events")
    if int(summary["reforest_ntrack_mismatch_events"]) != 0:
        raise ValueError("D0-skim nTrack sidecar disagrees with ReForest track-array counts")
    if int(summary["seed_events_without_reforest_track_arrays"]) != 0:
        raise ValueError("D0-skim nTrack sidecar should have no missing full-spectrum events")
    if summary["promotion_status"] != "diagnostic_only_event_level_ntrack_not_final_track_spectra":
        raise ValueError("D0-skim nTrack sidecar unexpectedly promoted")
    if any(row["promotion_status"] != summary["promotion_status"] for row in event_rows):
        raise ValueError("D0-skim nTrack event rows have inconsistent promotion statuses")
    if {row["figure_id"] for row in hist_rows} != {"figure_017", "figure_018"}:
        raise ValueError("D0-skim nTrack histogram rows must cover figures 017 and 018")
    return summary


def run_miniaod_packed_candidate_scan_dashboard() -> dict[str, object]:
    run([sys.executable, "scripts/build_fig17_18_miniaod_packed_candidate_scan_dashboard.py"])
    if not MINIAOD_PACKED_CANDIDATE_SUMMARY.exists():
        raise FileNotFoundError(MINIAOD_PACKED_CANDIDATE_SUMMARY)
    if not MINIAOD_PACKED_CANDIDATE_DASHBOARD.exists():
        raise FileNotFoundError(MINIAOD_PACKED_CANDIDATE_DASHBOARD)
    summary = json.loads(MINIAOD_PACKED_CANDIDATE_SUMMARY.read_text())
    counts = summary["counts"]
    event_rows = read_csv_checked(MINIAOD_PACKED_CANDIDATE_EVENT, MINIAOD_PACKED_CANDIDATE_EVENT_COLUMNS)
    file_rows = read_csv_checked(MINIAOD_PACKED_CANDIDATE_FILE, MINIAOD_PACKED_CANDIDATE_FILE_COLUMNS)
    hist_rows = read_csv_checked(MINIAOD_PACKED_CANDIDATE_HIST, MINIAOD_PACKED_CANDIDATE_HIST_COLUMNS)
    if len(event_rows) != 55:
        raise ValueError("MINIAOD packed-candidate scan must preserve all 55 seed-event rows")
    if len(file_rows) != 40:
        raise ValueError("MINIAOD packed-candidate scan should have 40 mapped-file rows")
    if len(hist_rows) != 32:
        raise ValueError("MINIAOD packed-candidate histogram sidecar should have 32 rows")
    expected_counts = {
        "mapped_miniaod_files": 40,
        "files_opened": 40,
        "files_with_errors": 0,
        "seed_events": 55,
        "matched_seed_events": 4,
        "unmatched_seed_events": 51,
        "events_with_valid_product": 4,
        "figure_017_seed_events": 53,
        "figure_018_seed_events": 55,
    }
    for key, expected in expected_counts.items():
        if int(counts[key]) != expected:
            raise ValueError(f"MINIAOD packed-candidate summary changed {key}: {counts[key]}")
    matched_rows = [row for row in event_rows if row["match_status"] == "event_found_product_valid"]
    unmatched_rows = [row for row in event_rows if row["match_status"] == "event_not_found_in_mapped_file"]
    if len(matched_rows) != 4 or len(unmatched_rows) != 51:
        raise ValueError("MINIAOD packed-candidate event match-status counts changed")
    if {row["packed_candidate_label"] for row in matched_rows} != {"packedPFCandidates,,RECO"}:
        raise ValueError("MINIAOD packed-candidate product label changed")
    if any(row["packed_candidate_label"] for row in unmatched_rows):
        raise ValueError("Unmatched MINIAOD seed rows should not carry a packed-candidate label")
    if any(row["open_status"] != "opened" for row in file_rows):
        raise ValueError("All mapped MINIAOD files should remain opened in the completed scan")
    product_status_counts = {
        status: sum(row["product_status"] == status for row in file_rows)
        for status in {"valid", "not_checked"}
    }
    if product_status_counts != {"valid": 3, "not_checked": 37}:
        raise ValueError(f"Unexpected MINIAOD product-status counts: {product_status_counts}")
    if summary["label_counts"] != {"packedPFCandidates,,RECO": 4}:
        raise ValueError("MINIAOD packed-candidate label-count summary changed")
    if "not a plot-ready Figure 017 or Figure 018 input by itself" not in summary["limitations"]:
        raise ValueError("MINIAOD packed-candidate summary lost its promotion caveat")
    if {row["figure_id"] for row in hist_rows} != {"figure_017", "figure_018"}:
        raise ValueError("MINIAOD packed-candidate histograms must cover figures 017 and 018")
    out = dict(summary)
    out.update(
        {
            "event_rows": len(event_rows),
            "file_rows": len(file_rows),
            "histogram_rows": len(hist_rows),
            "dashboard": str(MINIAOD_PACKED_CANDIDATE_DASHBOARD.relative_to(WORKDIR)),
        }
    )
    return out


def run_miniaod_packed_candidate_rescue_dashboard() -> dict[str, object]:
    run([sys.executable, "scripts/build_fig17_18_miniaod_packed_candidate_rescue_dashboard.py"])
    for path in (
        MINIAOD_EXHAUSTIVE_MAP,
        MINIAOD_EXHAUSTIVE_MAP_SUMMARY,
        MINIAOD_REFOREST_PRIMARY_MAP,
        MINIAOD_REFOREST_PRIMARY_MAP_SUMMARY,
        MINIAOD_PACKED_CANDIDATE_RESCUE_SUMMARY,
        MINIAOD_PACKED_CANDIDATE_RESCUE_EVENT,
        MINIAOD_PACKED_CANDIDATE_RESCUE_FILE,
        MINIAOD_PACKED_CANDIDATE_RESCUE_HIST,
        MINIAOD_PACKED_CANDIDATE_RESCUE_DASHBOARD,
    ):
        if not path.exists():
            raise FileNotFoundError(path)

    exhaustive_summary = json.loads(MINIAOD_EXHAUSTIVE_MAP_SUMMARY.read_text())
    target_summary = json.loads(MINIAOD_REFOREST_PRIMARY_MAP_SUMMARY.read_text())
    summary = json.loads(MINIAOD_PACKED_CANDIDATE_RESCUE_SUMMARY.read_text())
    exhaustive_counts = exhaustive_summary["counts"]
    target_counts = target_summary["counts"]
    counts = summary["counts"]

    event_rows = read_csv_checked(
        MINIAOD_PACKED_CANDIDATE_RESCUE_EVENT,
        MINIAOD_PACKED_CANDIDATE_EVENT_COLUMNS,
    )
    file_rows = read_csv_checked(
        MINIAOD_PACKED_CANDIDATE_RESCUE_FILE,
        MINIAOD_PACKED_CANDIDATE_FILE_COLUMNS,
    )
    hist_rows = read_csv_checked(
        MINIAOD_PACKED_CANDIDATE_RESCUE_HIST,
        MINIAOD_PACKED_CANDIDATE_HIST_COLUMNS,
    )
    if len(event_rows) != 55:
        raise ValueError("MINIAOD rescue scan must preserve all 55 seed-event rows")
    if len(file_rows) != 37:
        raise ValueError("MINIAOD rescue scan should have 37 ReForest-primary mapped-file rows")
    if len(hist_rows) != 62:
        raise ValueError("MINIAOD rescue histogram sidecar should have 62 rows")

    expected_exhaustive_counts = {
        "datasets_with_matches": 20,
        "output_rows": 1099,
        "seed_dataset_queries": 1100,
        "seed_rows": 55,
        "seed_rows_with_at_least_one_file_for_run_lumi": 55,
        "seed_rows_without_file_for_run_lumi": 0,
        "unique_miniaod_files": 834,
    }
    for key, expected in expected_exhaustive_counts.items():
        if int(exhaustive_counts[key]) != expected:
            raise ValueError(f"MINIAOD exhaustive map changed {key}: {exhaustive_counts[key]}")

    expected_target_counts = {
        "datasets_with_targets": 14,
        "missing_reforest_primary_dataset_rows": 0,
        "reforest_processed_seed_events": 39,
        "targeted_output_rows": 39,
        "targeted_seed_events": 39,
        "targeted_unique_miniaod_files": 37,
    }
    for key, expected in expected_target_counts.items():
        if int(target_counts[key]) != expected:
            raise ValueError(f"MINIAOD ReForest-primary target map changed {key}: {target_counts[key]}")

    expected_counts = {
        "mapped_miniaod_files": 37,
        "files_opened": 37,
        "files_with_errors": 0,
        "seed_events": 55,
        "matched_seed_events": 39,
        "unmatched_seed_events": 16,
        "events_with_valid_product": 39,
        "figure_017_seed_events": 53,
        "figure_018_seed_events": 55,
    }
    for key, expected in expected_counts.items():
        if int(counts[key]) != expected:
            raise ValueError(f"MINIAOD rescue summary changed {key}: {counts[key]}")

    matched_rows = [row for row in event_rows if row["match_status"] == "event_found_product_valid"]
    not_in_map_rows = [row for row in event_rows if row["match_status"] == "seed_not_in_input_file_map"]
    if len(matched_rows) != 39 or len(not_in_map_rows) != 16:
        raise ValueError("MINIAOD rescue event match-status counts changed")
    if {row["packed_candidate_label"] for row in matched_rows} != {"packedPFCandidates,,RECO"}:
        raise ValueError("MINIAOD rescue packed-candidate product label changed")
    if any(row["packed_candidate_label"] for row in not_in_map_rows):
        raise ValueError("MINIAOD rescue non-target seed rows should not carry a packed-candidate label")
    if any(row["open_status"] != "opened" for row in file_rows):
        raise ValueError("All ReForest-primary MINIAOD rescue files should remain opened")
    if {row["product_status"] for row in file_rows} != {"valid"}:
        raise ValueError("All ReForest-primary MINIAOD rescue files should have valid products")
    if summary["label_counts"] != {"packedPFCandidates,,RECO": 39}:
        raise ValueError("MINIAOD rescue label-count summary changed")
    if "not a plot-ready Figure 017 or Figure 018 input by itself" not in summary["limitations"]:
        raise ValueError("MINIAOD rescue summary lost its promotion caveat")
    if {row["figure_id"] for row in hist_rows} != {"figure_017", "figure_018"}:
        raise ValueError("MINIAOD rescue histograms must cover figures 017 and 018")

    out = dict(summary)
    out.update(
        {
            "event_rows": len(event_rows),
            "file_rows": len(file_rows),
            "histogram_rows": len(hist_rows),
            "dashboard": str(MINIAOD_PACKED_CANDIDATE_RESCUE_DASHBOARD.relative_to(WORKDIR)),
            "exhaustive_map_counts": exhaustive_counts,
            "target_map_counts": target_counts,
        }
    )
    return out


def run_hydjet_contamination_readiness_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_hydjet_contamination_readiness_audit.py"])
    if not HYDJET_CONTAMINATION_SUMMARY.exists():
        raise FileNotFoundError(HYDJET_CONTAMINATION_SUMMARY)
    summary = json.loads(HYDJET_CONTAMINATION_SUMMARY.read_text())
    dataset_rows = read_csv_checked(HYDJET_DATASET_AUDIT, HYDJET_DATASET_COLUMNS)
    probe_rows = read_csv_checked(HYDJET_PROBE_SUMMARY, HYDJET_PROBE_SUMMARY_COLUMNS)
    gate_rows = read_csv_checked(HYDJET_READINESS_GATE, HYDJET_READINESS_GATE_COLUMNS)
    if len(dataset_rows) != 5:
        raise ValueError("HYDJET contamination readiness audit must have five DAS candidate rows")
    if len(probe_rows) != 14:
        raise ValueError("HYDJET GenHI probe summary must have 14 rows")
    if len(gate_rows) != 8:
        raise ValueError("HYDJET readiness gate audit must have eight rows")
    if int(summary["hydjet_candidate_datasets"]) != 5:
        raise ValueError("HYDJET readiness summary should report five candidate datasets")
    if int(summary["probe_events"]) != 20 or int(summary["valid_probe_events"]) != 20:
        raise ValueError("HYDJET readiness summary should retain the 20/20 valid first-20 GenHI probe")
    if summary["product_label"] != "heavyIon::HLT":
        raise ValueError("HYDJET GenHI product label changed unexpectedly")
    if int(summary["present_readiness_gate_rows"]) != 4 or int(summary["blocked_final_gate_rows"]) != 4:
        raise ValueError("HYDJET readiness gate split should be 4 present-readiness and 4 blocked-final rows")
    if any(row["dataset_role"] != "hydjet_candidate" for row in dataset_rows):
        raise ValueError("HYDJET dataset audit contains a non-HYDJET role")
    if any(row["promotion_status"] != summary["promotion_status"] for row in dataset_rows):
        raise ValueError("HYDJET dataset rows have inconsistent promotion status")
    if any(row["promotion_status"] != summary["promotion_status"] for row in probe_rows):
        raise ValueError("HYDJET probe rows have inconsistent promotion status")
    return summary


def run_systematic_uncertainty_scaffold() -> dict[str, object]:
    run([sys.executable, "scripts/build_final_systematic_uncertainty_scaffold.py"])
    if not SYSTEMATIC_SCAFFOLD_SUMMARY.exists():
        raise FileNotFoundError(SYSTEMATIC_SCAFFOLD_SUMMARY)
    summary = json.loads(SYSTEMATIC_SCAFFOLD_SUMMARY.read_text())
    source_rows = read_csv_checked(
        FINAL_SYSTEMATIC_SOURCE_SCAFFOLD,
        CSV_SCHEMAS["final_systematic_source_scaffold.csv"],
    )
    bin_rows = read_csv_checked(
        FINAL_SYSTEMATIC_BIN_SCAFFOLD,
        CSV_SCHEMAS["final_systematic_bin_scaffold.csv"],
    )
    if len(source_rows) != 18:
        raise ValueError("final systematic source scaffold must have 18 rows")
    if len(bin_rows) != 18:
        raise ValueError("final systematic bin scaffold must have 18 rows")
    if summary["promotion_status"] != "not_promoted_final_quadrature_missing":
        raise ValueError("final systematic scaffold unexpectedly promoted")
    if int(summary["promoted_source_rows"]) != 0:
        raise ValueError("final systematic scaffold has promoted sources before final quadrature exists")
    if int(summary["blocked_bin_rows"]) != 18:
        raise ValueError("final systematic scaffold should block all 18 final bins")
    return summary


def run_paper_systematic_uncertainty_targets() -> dict[str, object]:
    run([sys.executable, "scripts/extract_paper_systematic_uncertainty_targets.py"])
    if not PAPER_SYSTEMATIC_TARGET_SUMMARY.exists():
        raise FileNotFoundError(PAPER_SYSTEMATIC_TARGET_SUMMARY)
    summary = json.loads(PAPER_SYSTEMATIC_TARGET_SUMMARY.read_text())
    rows = read_csv_checked(
        PAPER_SYSTEMATIC_TARGET_CSV,
        CSV_SCHEMAS["paper_systematic_uncertainty_targets.csv"],
    )
    if len(rows) != 396:
        raise ValueError("paper systematic target table must have 396 long-format rows")
    if int(summary["target_rows"]) != 396:
        raise ValueError("paper systematic target summary row count changed")
    if int(summary["bin_rows"]) != 18:
        raise ValueError("paper systematic target extraction must cover 18 final bins")
    if int(summary["paper_table_source_rows"]) != 44:
        raise ValueError("paper systematic target extraction must retain 44 table-source rows")
    if summary["promotion_status"] != "paper_target_extraction_only_not_reproduced_systematic_quadrature":
        raise ValueError("paper systematic target extraction unexpectedly changed promotion status")
    if float(summary["gammaN_total_systematic_first_bin_percent"]) != 27.41:
        raise ValueError("paper Table 10 first total systematic target changed")
    if float(summary["Ngamma_total_systematic_first_bin_percent"]) != 28.05:
        raise ValueError("paper Table 11 first total systematic target changed")
    if float(summary["max_total_systematic_percent"]) != 47.95:
        raise ValueError("paper systematic target maximum changed")
    if summary["empu_unique_percent"] != [4.35]:
        raise ValueError("paper systematic target EMPU value changed")
    if summary["lumi_unique_percent"] != [6.4]:
        raise ValueError("paper systematic target luminosity value changed")
    if any(row["promotion_status"] != summary["promotion_status"] for row in rows):
        raise ValueError("paper systematic target rows have inconsistent promotion status")
    return summary


def run_theory_prediction_scaffold() -> dict[str, object]:
    run([sys.executable, "scripts/build_final_theory_prediction_scaffold.py"])
    if not THEORY_SCAFFOLD_SUMMARY.exists():
        raise FileNotFoundError(THEORY_SCAFFOLD_SUMMARY)
    summary = json.loads(THEORY_SCAFFOLD_SUMMARY.read_text())
    component_rows = read_csv_checked(
        FINAL_THEORY_COMPONENT_SCAFFOLD,
        CSV_SCHEMAS["final_theory_component_scaffold.csv"],
    )
    bin_rows = read_csv_checked(
        FINAL_THEORY_BIN_SCAFFOLD,
        CSV_SCHEMAS["final_theory_bin_scaffold.csv"],
    )
    if len(component_rows) != 11:
        raise ValueError("final theory component scaffold must have 11 rows")
    if len(bin_rows) != 18:
        raise ValueError("final theory bin scaffold must have 18 rows")
    if summary["promotion_status"] != "not_promoted_theory_predictions_missing":
        raise ValueError("final theory scaffold unexpectedly promoted")
    if int(summary["promoted_component_rows"]) != 0:
        raise ValueError("final theory scaffold has promoted components before predictions exist")
    if int(summary["comparison_ready_bin_rows"]) != 0:
        raise ValueError("final theory scaffold has ready comparison bins before final data/theory exists")
    if int(summary["comparison_blocked_bin_rows"]) != 18:
        raise ValueError("final theory scaffold should block all 18 final bins")
    return summary


def run_raw_yield_all_bin_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/run_d0_final_style_raw_yield_smoke_test.py", "--all-bins"])
    rows = read_csv_checked(RAW_YIELD_ALL_BIN_SUMMARY, RAW_YIELD_ALL_BIN_COLUMNS)
    expected_bins = {
        "pt2_5_absy0_1",
        "pt5_8_absy0_1",
        "pt8_12_absy0_1",
        "pt2_5_absy1_2",
        "pt5_8_absy1_2",
        "pt8_12_absy1_2",
    }
    observed_bins = {row["kinematic_bin"] for row in rows}
    if observed_bins != expected_bins:
        raise ValueError(f"all-bin raw-yield diagnostic has bins {sorted(observed_bins)}")
    converged_rows = [
        row
        for row in rows
        if row["smoke_status"] in {"converged_positive_yield", "converged_positive_yield_statistics_limited"}
    ]
    if len(converged_rows) != len(rows):
        raise ValueError("all-bin raw-yield diagnostic contains non-converged rows")
    stat_limited = [
        row
        for row in rows
        if row["smoke_status"] == "converged_positive_yield_statistics_limited"
    ]
    return {
        "rows": len(rows),
        "converged_rows": len(converged_rows),
        "statistics_limited_rows": len(stat_limited),
    }


def run_raw_yield_fit_quality_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_raw_yield_fit_quality_audit.py"])
    if not RAW_YIELD_FIT_QUALITY_SUMMARY.exists():
        raise FileNotFoundError(RAW_YIELD_FIT_QUALITY_SUMMARY)
    summary = json.loads(RAW_YIELD_FIT_QUALITY_SUMMARY.read_text())
    rows = read_csv_checked(
        RAW_YIELD_FIT_QUALITY_AUDIT,
        CSV_SCHEMAS["raw_yield_fit_quality_audit.csv"],
    )
    if len(rows) != 6:
        raise ValueError("raw-yield fit-quality audit must have six rows")
    if int(summary["audit_rows"]) != len(rows):
        raise ValueError("raw-yield fit-quality summary/audit row counts disagree")
    if int(summary["converged_rows"]) != 6:
        raise ValueError("raw-yield fit-quality audit should retain six converged diagnostic rows")
    if int(summary["statistics_limited_rows"]) != 3:
        raise ValueError("raw-yield fit-quality audit should mark three statistics-limited rows")
    if int(summary["workspace_ready_rows"]) != 0:
        raise ValueError("raw-yield fit-quality audit unexpectedly found final workspaces")
    if int(summary["promoted_raw_yield_rows"]) != 0:
        raise ValueError("raw-yield fit-quality audit unexpectedly promoted final raw yields")
    expected_status = "diagnostic_only_reduced_table_not_final_raw_yield"
    if summary["promotion_status"] != expected_status:
        raise ValueError("raw-yield fit-quality summary has unexpected promotion status")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("raw-yield fit-quality rows must stay diagnostic-only")
    if any(row["workspace_status"] != "blocked_no_roofit_workspace" for row in rows):
        raise ValueError("raw-yield fit-quality workspace status changed unexpectedly")
    return summary


def run_raw_yield_diagnostic_validation_sidecar() -> dict[str, object]:
    run([sys.executable, "scripts/build_raw_yield_diagnostic_validation_sidecar.py"])
    if not RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY.exists():
        raise FileNotFoundError(RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY)
    if not RAW_YIELD_DIAGNOSTIC_VALIDATION_DASHBOARD.exists():
        raise FileNotFoundError(RAW_YIELD_DIAGNOSTIC_VALIDATION_DASHBOARD)
    summary = json.loads(RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY.read_text())
    rows = read_csv_checked(
        RAW_YIELD_DIAGNOSTIC_VALIDATION_CSV,
        CSV_SCHEMAS["raw_yield_diagnostic_validation_sidecar.csv"],
    )
    expected_status = "diagnostic_validation_sidecar_not_final_raw_yield"
    if summary["promotion_status"] != expected_status:
        raise ValueError("raw-yield diagnostic validation sidecar unexpectedly changed promotion status")
    if len(rows) != 6 or int(summary["validation_rows"]) != 6:
        raise ValueError("raw-yield diagnostic validation sidecar must have six rows")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("raw-yield diagnostic validation rows have inconsistent status")
    if int(summary["promoted_raw_yield_rows"]) != 0:
        raise ValueError("raw-yield diagnostic validation unexpectedly promoted final raw yields")
    if int(summary["workspace_ready_rows"]) != 0:
        raise ValueError("raw-yield diagnostic validation unexpectedly found final workspaces")
    if int(summary["toy_trials_requested_per_bin"]) != 40:
        raise ValueError("raw-yield diagnostic validation toy count changed unexpectedly")
    if int(summary["toy_trials_requested_total"]) != 240:
        raise ValueError("raw-yield diagnostic validation lost toy-trial coverage")
    if int(summary["statistics_limited_rows"]) != 3:
        raise ValueError("raw-yield diagnostic validation lost statistics-limited row count")
    source_links = summary["source_summaries"]
    if source_links["raw_yield_fit_objects"] != rel(DERIVED_DIR / "d0_final_style_raw_yield_all_bins_diagnostic_fit_objects.json"):
        raise ValueError("raw-yield diagnostic validation fit-object source link changed")
    return summary


def run_local_d0_skim_topology_raw_yield_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_d0_skim_topology_raw_yield_diagnostic.py"])
    if not LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY)
    if not LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_DASHBOARD.exists():
        raise FileNotFoundError(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_DASHBOARD)
    if not LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_FIT_OBJECTS.exists():
        raise FileNotFoundError(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_FIT_OBJECTS)
    summary = json.loads(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY.read_text())
    rows = read_csv_checked(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_CSV,
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_COLUMNS,
    )
    expected_status = "diagnostic_only_local_d0_skim_topology_raw_yield_not_final"
    if summary["promotion_status"] != expected_status:
        raise ValueError("local D0-skim topology raw-yield diagnostic unexpectedly promoted")
    if len(rows) != 18 or int(summary["bin_rows"]) != 18:
        raise ValueError("local D0-skim topology raw-yield diagnostic must cover 18 final bins")
    if int(summary["gammaN_rows"]) != 9 or int(summary["Ngamma_rows"]) != 9:
        raise ValueError("local D0-skim topology raw-yield diagnostic lost topology coverage")
    if int(summary["promoted_final_raw_yield_rows"]) != 0:
        raise ValueError("local D0-skim topology diagnostic unexpectedly promoted final raw yields")
    if int(summary["converged_rows"]) != 17:
        raise ValueError("local D0-skim topology diagnostic convergence count changed unexpectedly")
    if int(summary["statistics_limited_rows"]) != 16:
        raise ValueError("local D0-skim topology diagnostic lost statistics-limited row count")
    if int(summary["too_sparse_fit_rows"]) != 8:
        raise ValueError("local D0-skim topology diagnostic lost sparse-bin bookkeeping")
    if int(summary["min_fit_range_candidates"]) != 3:
        raise ValueError("local D0-skim topology diagnostic min candidate count changed")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("local D0-skim topology diagnostic rows have inconsistent status")
    if any(row["workspace_status"] != "blocked_no_roofit_workspace" for row in rows):
        raise ValueError("local D0-skim topology diagnostic unexpectedly found workspaces")
    if summary["source_final_stack"] != rel(NOTE_DIR / "final_correction_stack_scaffold.csv"):
        raise ValueError("local D0-skim topology diagnostic final-stack source link changed")
    return summary


def run_local_d0_skim_topology_raw_yield_systematic_scan() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_d0_skim_topology_raw_yield_systematic_scan.py"])
    if not LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY)
    if not LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_DASHBOARD.exists():
        raise FileNotFoundError(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_DASHBOARD)
    summary = json.loads(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY.read_text())
    rows = read_csv_checked(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_CSV,
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_COLUMNS,
    )
    expected_status = "diagnostic_only_local_topology_raw_yield_systematic_refit_not_final"
    if summary["promotion_status"] != expected_status:
        raise ValueError("local topology raw-yield systematic scan unexpectedly promoted")
    if len(rows) != 144 or int(summary["variation_rows"]) != 144:
        raise ValueError("local topology raw-yield systematic scan must contain 144 variation rows")
    if int(summary["bin_rows"]) != 18 or int(summary["variation_definitions"]) != 8:
        raise ValueError("local topology raw-yield systematic scan lost bin or variation coverage")
    if int(summary["converged_variation_rows"]) != 143:
        raise ValueError("local topology raw-yield systematic scan convergence count changed")
    if int(summary["failed_variation_rows"]) != 1:
        raise ValueError("local topology raw-yield systematic scan failure bookkeeping changed")
    if int(summary["stable_variation_rows"]) != 66:
        raise ValueError("local topology raw-yield systematic scan stable-row count changed")
    if int(summary["large_relative_shift_rows"]) != 3:
        raise ValueError("local topology raw-yield systematic scan large-shift count changed")
    if int(summary["rows_shift_gt_two_nominal_stat_unc"]) != 0:
        raise ValueError("local topology raw-yield systematic scan found >2 stat shifts")
    if int(summary["promoted_final_systematic_rows"]) != 0:
        raise ValueError("local topology raw-yield systematic scan unexpectedly promoted systematics")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("local topology raw-yield systematic scan rows have inconsistent status")
    if summary["source_data_root"] != rel(
        WORKDIR
        / "master_agent"
        / "forest_to_skim_run_2026-06-16"
        / "produced_skims"
        / "data_merged_d0_candidate_events.root"
    ):
        raise ValueError("local topology raw-yield systematic scan source data link changed")
    return summary


def run_local_d0_skim_topology_raw_yield_systematic_envelope() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_d0_skim_topology_raw_yield_systematic_envelope.py"])
    if not LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY)
    if not LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_DASHBOARD.exists():
        raise FileNotFoundError(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_DASHBOARD)
    summary = json.loads(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY.read_text())
    rows = read_csv_checked(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_CSV,
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_COLUMNS,
    )
    expected_status = "diagnostic_only_local_topology_raw_yield_systematic_envelope_not_final"
    if summary["promotion_status"] != expected_status:
        raise ValueError("local topology raw-yield systematic envelope unexpectedly promoted")
    if len(rows) != 18 or int(summary["bin_rows"]) != 18:
        raise ValueError("local topology raw-yield systematic envelope must cover 18 bins")
    if int(summary["bins_with_nominal_converged"]) != 17:
        raise ValueError("local topology raw-yield systematic envelope nominal convergence changed")
    if int(summary["bins_with_all_non_nominal_variations_converged"]) != 18:
        raise ValueError("local topology raw-yield systematic envelope lost non-nominal convergence")
    if int(summary["large_relative_envelope_rows"]) != 5:
        raise ValueError("local topology raw-yield systematic envelope large-row count changed")
    if int(summary["statistics_limited_envelope_rows"]) != 6:
        raise ValueError("local topology raw-yield systematic envelope statistics-limited count changed")
    if int(summary["nominal_fit_not_converged_envelope_rows"]) != 1:
        raise ValueError("local topology raw-yield systematic envelope nominal-failure count changed")
    if int(summary["rows_shift_gt_two_nominal_stat_unc"]) != 0:
        raise ValueError("local topology raw-yield systematic envelope found >2 stat shifts")
    if int(summary["promoted_final_systematic_rows"]) != 0:
        raise ValueError("local topology raw-yield systematic envelope unexpectedly promoted systematics")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("local topology raw-yield systematic envelope rows have inconsistent status")
    if summary["source_scan_summary"] != rel(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY):
        raise ValueError("local topology raw-yield systematic envelope source link changed")
    return summary


def run_raw_yield_promotion_gate_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_raw_yield_promotion_gate_audit.py"])
    if not RAW_YIELD_PROMOTION_GATE_SUMMARY.exists():
        raise FileNotFoundError(RAW_YIELD_PROMOTION_GATE_SUMMARY)
    if not RAW_YIELD_PROMOTION_GATE_DASHBOARD.exists():
        raise FileNotFoundError(RAW_YIELD_PROMOTION_GATE_DASHBOARD)
    summary = json.loads(RAW_YIELD_PROMOTION_GATE_SUMMARY.read_text())
    rows = read_csv_checked(
        RAW_YIELD_PROMOTION_GATE_AUDIT,
        CSV_SCHEMAS["raw_yield_promotion_gate_audit.csv"],
    )
    expected_status = "raw_yield_promotion_gate_final_inputs_ready"
    if summary["promotion_status"] != expected_status:
        raise ValueError("raw-yield promotion gate lost final-input-ready status")
    if len(rows) != 14 or int(summary["gate_rows"]) != 14:
        raise ValueError("raw-yield promotion gate audit must have 14 rows")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("raw-yield promotion-gate rows have inconsistent status")
    if int(summary["partial_or_diagnostic_gate_rows"]) != 10:
        raise ValueError("raw-yield promotion gate lost diagnostic evidence rows")
    if int(summary["blocked_promotion_gate_rows"]) != 0:
        raise ValueError("raw-yield promotion gate should have no blocked rows")
    if int(summary["promoted_final_raw_yield_rows"]) != 18:
        raise ValueError("raw-yield promotion gate lost promoted final rows")
    if int(summary["fit_quality_audit_rows"]) != 6:
        raise ValueError("raw-yield promotion gate lost six fit-quality rows")
    if int(summary["converged_rows"]) != 6:
        raise ValueError("raw-yield promotion gate lost diagnostic convergence rows")
    if int(summary["statistics_limited_rows"]) != 3:
        raise ValueError("raw-yield promotion gate lost statistics-limited row count")
    if int(summary["workspace_ready_rows"]) != 0:
        raise ValueError("raw-yield promotion gate unexpectedly found workspace-ready rows")
    if int(summary["correction_stack_raw_yield_ready_bins"]) != 18:
        raise ValueError("raw-yield promotion gate lost ready correction-stack bins")
    if int(summary["correction_stack_raw_yield_missing_fields"]) != 0:
        raise ValueError("raw-yield promotion gate should have no correction-stack missing fields")
    if int(summary["diagnostic_validation_rows"]) != 6:
        raise ValueError("raw-yield promotion gate lost diagnostic validation sidecar rows")
    if int(summary["diagnostic_validation_toy_trials_requested_total"]) != 240:
        raise ValueError("raw-yield promotion gate lost diagnostic toy-trial coverage")
    if int(summary["local_topology_raw_yield_bin_rows"]) != 18:
        raise ValueError("raw-yield promotion gate lost local topology bin coverage")
    if int(summary["local_topology_raw_yield_converged_rows"]) != 17:
        raise ValueError("raw-yield promotion gate lost local topology diagnostic convergence")
    if int(summary["local_topology_raw_yield_too_sparse_fit_rows"]) != 8:
        raise ValueError("raw-yield promotion gate lost local topology sparse-bin bookkeeping")
    if int(summary["local_topology_systematic_scan_variation_rows"]) != 144:
        raise ValueError("raw-yield promotion gate lost local systematic-scan rows")
    if int(summary["local_topology_systematic_scan_converged_rows"]) != 143:
        raise ValueError("raw-yield promotion gate lost local systematic-scan convergence")
    if int(summary["local_topology_systematic_scan_large_shift_rows"]) != 3:
        raise ValueError("raw-yield promotion gate lost local systematic-scan large-shift bookkeeping")
    if int(summary["local_topology_systematic_scan_rows_shift_gt_two_stat"]) != 0:
        raise ValueError("raw-yield promotion gate found local systematic shifts above two stat")
    if int(summary["local_topology_systematic_envelope_rows"]) != 18:
        raise ValueError("raw-yield promotion gate lost local systematic-envelope rows")
    if int(summary["local_topology_systematic_envelope_large_relative_rows"]) != 5:
        raise ValueError("raw-yield promotion gate lost local systematic-envelope large-row bookkeeping")
    if int(summary["local_topology_systematic_envelope_rows_shift_gt_two_stat"]) != 0:
        raise ValueError("raw-yield promotion gate found local systematic-envelope shifts above two stat")
    statuses = {row["promotion_gate_status"] for row in rows}
    for required in {
        "partial_reduced_table_converged_not_final_workspace",
        "partial_six_bin_diagnostic_not_final_topology_table",
        "partial_diagnostic_refit_sidecar_not_final_validation",
        "partial_local_d0_skim_topology_diagnostic_not_final_workspace",
        "partial_combined_highpt_upc_peak_not_final_per_bin_raw_yield",
        "partial_fit_quality_cautions_not_systematics",
        "partial_local_systematic_refit_scan_not_final",
        "partial_final_canonical_manifest_ready_roofit_processing_pending",
        "partial_final_roofit_workspace_package_ready_not_raw_yield_promoted",
        "partial_local_mc_proxy_not_full_official_template",
        "promoted_final_pull_goodness_toy_bootstrap_validation",
        "promoted_final_alternate_mass_range_binning_model_envelope",
        "promoted_final_raw_yield_table_with_sparse_sideband_counting",
        "promoted_raw_yield_ready_in_final_correction_stack",
    }:
        if required not in statuses:
            raise ValueError(f"raw-yield promotion gate audit lost {required}")
    source_links = summary["source_summaries"]
    if source_links["raw_yield_fit_quality_summary"] != rel(RAW_YIELD_FIT_QUALITY_SUMMARY):
        raise ValueError("raw-yield promotion gate fit-quality source link changed")
    if source_links["raw_yield_diagnostic_validation_summary"] != rel(RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY):
        raise ValueError("raw-yield promotion gate validation-sidecar source link changed")
    if source_links["local_d0_skim_topology_raw_yield_summary"] != rel(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY):
        raise ValueError("raw-yield promotion gate local-topology source link changed")
    if source_links["local_d0_skim_topology_raw_yield_systematic_scan_summary"] != rel(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY
    ):
        raise ValueError("raw-yield promotion gate local-systematic-scan source link changed")
    if source_links["local_d0_skim_topology_raw_yield_systematic_envelope_summary"] != rel(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY
    ):
        raise ValueError("raw-yield promotion gate local-systematic-envelope source link changed")
    if source_links["final_correction_stack_scaffold"] != rel(NOTE_DIR / "final_correction_stack_scaffold.csv"):
        raise ValueError("raw-yield promotion gate correction-stack source link changed")
    return summary


def run_local_pthat0_efficiency_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_pthat0_event_efficiency_diagnostic.py"])
    if not LOCAL_PTHAT0_EFFICIENCY_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_EFFICIENCY_SUMMARY)
    summary = json.loads(LOCAL_PTHAT0_EFFICIENCY_SUMMARY.read_text())
    bin_rows = read_csv_checked(LOCAL_PTHAT0_EFFICIENCY_BIN_SUMMARY, LOCAL_PTHAT0_EFFICIENCY_BIN_COLUMNS)
    stage_rows = read_csv_checked(LOCAL_PTHAT0_EFFICIENCY_STAGE_SUMMARY, LOCAL_PTHAT0_EFFICIENCY_STAGE_COLUMNS)
    if len(bin_rows) != 30:
        raise ValueError("local pThat0 efficiency diagnostic must have 30 bin rows")
    if len(stage_rows) != 35:
        raise ValueError("local pThat0 efficiency diagnostic must have 35 stage rows")
    if summary["promotion_status"] != "diagnostic_only_unweighted_candidate_filtered_pthat0":
        raise ValueError("local pThat0 efficiency diagnostic unexpectedly promoted")
    if float(summary["combined_matched_topology_zdc_gap_efficiency"]) <= 0.0:
        raise ValueError("local pThat0 matched-topology efficiency is nonpositive")
    return summary


def run_local_pthat0_prompt_fraction_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_pthat0_prompt_fraction_diagnostic.py"])
    if not LOCAL_PTHAT0_PROMPT_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_PROMPT_SUMMARY)
    summary = json.loads(LOCAL_PTHAT0_PROMPT_SUMMARY.read_text())
    rows = read_csv_checked(LOCAL_PTHAT0_PROMPT_CSV, LOCAL_PTHAT0_PROMPT_COLUMNS)
    if len(rows) != 30:
        raise ValueError("local pThat0 prompt-fraction diagnostic must have 30 rows")
    if summary["promotion_status"] != "diagnostic_only_unweighted_candidate_filtered_pthat0_no_dca":
        raise ValueError("local pThat0 prompt-fraction diagnostic unexpectedly promoted")
    if int(summary["combined_classified_signal_candidates"]) <= 0:
        raise ValueError("local pThat0 prompt-fraction diagnostic has no classified signal candidates")
    prompt_fraction = float(summary["combined_prompt_fraction"])
    if not 0.0 < prompt_fraction < 1.0:
        raise ValueError("local pThat0 prompt fraction is outside (0, 1)")
    return summary


def run_local_pthat0_dca_template_readiness() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_pthat0_dca_template_readiness.py"])
    if not LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY)
    summary = json.loads(LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY.read_text())
    rows = read_csv_checked(LOCAL_PTHAT0_DCA_TEMPLATE_CSV, LOCAL_PTHAT0_DCA_TEMPLATE_COLUMNS)
    hist_rows = read_csv_checked(
        LOCAL_PTHAT0_DCA_TEMPLATE_HIST,
        LOCAL_PTHAT0_DCA_TEMPLATE_HIST_COLUMNS,
    )
    expected_status = "diagnostic_only_local_dca_proxy_templates_not_prompt_fraction_fit"
    if len(rows) != 18:
        raise ValueError("local pThat0 DCA-template readiness summary must have 18 rows")
    if len(hist_rows) != 630:
        raise ValueError("local pThat0 DCA-template readiness histogram must have 630 rows")
    if summary["promotion_status"] != expected_status:
        raise ValueError("local pThat0 DCA-template readiness unexpectedly promoted")
    if int(summary["branch_coverage_files"]) != 5:
        raise ValueError("local pThat0 DCA-template readiness must cover five local skims")
    if int(summary["branch_coverage_files_with_all_dca_branches"]) != 5:
        raise ValueError("not all local pThat0 DCA-template files expose the DCA branches")
    positive_keys = [
        "data_selected_candidates_total",
        "mc_truth_prompt_template_candidates",
        "mc_truth_feeddown_template_candidates",
    ]
    for key in positive_keys:
        if int(summary[key]) <= 0:
            raise ValueError(f"local pThat0 DCA-template readiness has nonpositive {key}")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("local pThat0 DCA-template readiness rows have inconsistent status")
    if any(row["promotion_status"] != expected_status for row in hist_rows):
        raise ValueError("local pThat0 DCA-template histogram rows have inconsistent status")
    return summary


def run_local_pthat0_dca_prompt_fraction_fit_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_pthat0_dca_prompt_fraction_fit_diagnostic.py"])
    if not LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY)
    summary = json.loads(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY.read_text())
    rows = read_csv_checked(
        LOCAL_PTHAT0_DCA_PROMPT_FIT_CSV,
        LOCAL_PTHAT0_DCA_PROMPT_FIT_COLUMNS,
    )
    expected_status = "diagnostic_only_local_dca_template_fit_not_final_prompt_fraction"
    if len(rows) != 6 or int(summary["fit_rows"]) != 6:
        raise ValueError("local pThat0 DCA prompt-fraction fit must have six analysis-bin rows")
    if int(summary["bins_with_fit"]) != 6:
        raise ValueError("local pThat0 DCA prompt-fraction fit lost a fitted bin")
    if summary["promotion_status"] != expected_status:
        raise ValueError("local pThat0 DCA prompt-fraction fit unexpectedly promoted")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("local pThat0 DCA prompt-fraction fit rows have inconsistent status")
    weighted_fit = float(summary["weighted_fitted_prompt_fraction"])
    if not 0.0 <= weighted_fit <= 1.0:
        raise ValueError("local pThat0 DCA prompt-fraction weighted fit is outside [0, 1]")
    if int(summary["sparse_or_poor_fit_rows"]) <= 0:
        raise ValueError("local pThat0 DCA prompt-fraction fit should preserve sparse/poor-fit caveats")
    return summary


def run_local_topology_dca_prompt_fraction_fit_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_d0_skim_topology_dca_prompt_fraction_fit_diagnostic.py"])
    if not LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY)
    if not LOCAL_TOPOLOGY_DCA_PROMPT_FIT_PLOT.exists():
        raise FileNotFoundError(LOCAL_TOPOLOGY_DCA_PROMPT_FIT_PLOT)
    summary = json.loads(LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY.read_text())
    rows = read_csv_checked(
        LOCAL_TOPOLOGY_DCA_PROMPT_FIT_CSV,
        LOCAL_TOPOLOGY_DCA_PROMPT_FIT_COLUMNS,
    )
    hist_rows = read_csv_checked(
        LOCAL_TOPOLOGY_DCA_PROMPT_FIT_HIST,
        LOCAL_TOPOLOGY_DCA_PROMPT_FIT_HIST_COLUMNS,
    )
    expected_status = "diagnostic_only_local_d0_skim_topology_dca_prompt_fraction_not_final"
    if summary["promotion_status"] != expected_status:
        raise ValueError("local topology DCA prompt-fraction fit unexpectedly promoted")
    if len(rows) != 18 or int(summary["bin_rows"]) != 18:
        raise ValueError("local topology DCA prompt-fraction fit must cover 18 final bins")
    if len(hist_rows) != 18 * 3 * 35:
        raise ValueError("local topology DCA prompt-fraction histograms lost coverage")
    if int(summary["gammaN_rows"]) != 9 or int(summary["Ngamma_rows"]) != 9:
        raise ValueError("local topology DCA prompt-fraction fit lost topology coverage")
    if int(summary["bins_with_fit"]) != 18:
        raise ValueError("local topology DCA prompt-fraction fit lost finite fits")
    if int(summary["empty_template_or_data_rows"]) != 0:
        raise ValueError("local topology DCA prompt-fraction fit has empty data/template rows")
    if int(summary["diagnostic_fit_available_rows"]) != 0:
        raise ValueError("local topology DCA prompt-fraction fit unexpectedly became final-like")
    if int(summary["sparse_or_poor_fit_rows"]) != 18:
        raise ValueError("local topology DCA prompt-fraction fit should preserve all sparse/poor caveats")
    if int(summary["promoted_final_prompt_fraction_rows"]) != 0:
        raise ValueError("local topology DCA prompt-fraction fit unexpectedly promoted final rows")
    if any(row["promotion_status"] != expected_status for row in rows + hist_rows):
        raise ValueError("local topology DCA prompt-fraction rows have inconsistent status")
    weighted_fit = float(summary["weighted_fitted_prompt_fraction"])
    if not 0.0 <= weighted_fit <= 1.0:
        raise ValueError("local topology DCA prompt-fraction weighted fit is outside [0, 1]")
    if summary["source_final_stack"] != rel(NOTE_DIR / "final_correction_stack_scaffold.csv"):
        raise ValueError("local topology DCA prompt-fraction final-stack source link changed")
    return summary


def run_prompt_fraction_dca_promotion_gate_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_prompt_fraction_dca_promotion_gate_audit.py"])
    if not PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY.exists():
        raise FileNotFoundError(PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY)
    if not PROMPT_FRACTION_DCA_PROMOTION_GATE_DASHBOARD.exists():
        raise FileNotFoundError(PROMPT_FRACTION_DCA_PROMOTION_GATE_DASHBOARD)
    summary = json.loads(PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY.read_text())
    rows = read_csv_checked(
        PROMPT_FRACTION_DCA_PROMOTION_GATE_AUDIT,
        CSV_SCHEMAS["prompt_fraction_dca_promotion_gate_audit.csv"],
    )
    expected_status = "prompt_fraction_dca_promotion_gate_only_not_final_inputs"
    if summary["promotion_status"] != expected_status:
        raise ValueError("prompt-fraction/DCA promotion gate unexpectedly promoted")
    if len(rows) != 14 or int(summary["gate_rows"]) != 14:
        raise ValueError("prompt-fraction/DCA promotion gate audit must have 14 rows")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("prompt-fraction/DCA gate rows have inconsistent status")
    if int(summary["partial_or_diagnostic_gate_rows"]) != 7:
        raise ValueError("prompt-fraction/DCA gate audit lost partial diagnostic evidence rows")
    if int(summary["blocked_promotion_gate_rows"]) != 7:
        raise ValueError("prompt-fraction/DCA gate audit should keep seven blocked rows")
    if int(summary["promoted_final_input_rows"]) != 0:
        raise ValueError("prompt-fraction/DCA gate unexpectedly promoted final inputs")
    if int(summary["local_prompt_diagnostic_rows"]) != 30:
        raise ValueError("prompt-fraction/DCA gate lost local truth-composition rows")
    if int(summary["classified_signal_candidates"]) <= 0:
        raise ValueError("prompt-fraction/DCA gate has no classified truth-signal candidates")
    if int(summary["dca_branch_coverage_files"]) != 5:
        raise ValueError("prompt-fraction/DCA gate lost DCA branch-coverage files")
    if int(summary["dca_branch_coverage_files_with_all_branches"]) != 5:
        raise ValueError("prompt-fraction/DCA gate lost complete DCA branch coverage")
    if int(summary["proxy_fit_rows"]) != 6:
        raise ValueError("prompt-fraction/DCA gate lost six proxy-fit rows")
    if int(summary["proxy_fit_sparse_or_poor_rows"]) != 4:
        raise ValueError("prompt-fraction/DCA gate should preserve four sparse/poor proxy-fit rows")
    if float(summary["proxy_fit_max_chi2_like_per_ndf"]) < 1000.0:
        raise ValueError("prompt-fraction/DCA gate lost the large proxy-fit shape-tension caveat")
    if int(summary["topology_proxy_fit_bin_rows"]) != 18:
        raise ValueError("prompt-fraction/DCA gate lost topology proxy-fit bin coverage")
    if int(summary["topology_proxy_fit_bins_with_fit"]) != 18:
        raise ValueError("prompt-fraction/DCA gate lost topology proxy finite fits")
    if int(summary["topology_proxy_fit_sparse_or_poor_rows"]) != 18:
        raise ValueError("prompt-fraction/DCA gate lost topology proxy sparse/poor caveats")
    if int(summary["topology_proxy_fit_diagnostic_fit_available_rows"]) != 0:
        raise ValueError("prompt-fraction/DCA gate unexpectedly found final-like topology proxy fits")
    if int(summary["signal_mc_manifest_approved_slots"]) != 0:
        raise ValueError("prompt-fraction/DCA gate unexpectedly found approved signal-MC slots")
    if int(summary["twiki_2024_final_official_signal_mc_source_rows"]) != 4:
        raise ValueError("prompt-fraction/DCA gate lost the final official 2024 source rows")
    if int(summary["twiki_2024_lxplus_validated_forest_source_rows"]) != 4:
        raise ValueError("prompt-fraction/DCA gate lost lxplus-validated 2024 source rows")
    if int(summary["twiki_2024_promoted_final_efficiency_rows"]) != 0:
        raise ValueError("prompt-fraction/DCA gate unexpectedly promoted Twiki efficiency rows")
    statuses = {row["promotion_gate_status"] for row in rows}
    for required in {
        "partial_local_pthat0_truth_not_prompt_fraction_correction",
        "partial_dca_branch_readout_not_final_observable",
        "partial_final_dls3d_branch_inputs_ready_not_prompt_fraction_fit",
        "partial_selected_data_shape_not_sideband_subtracted",
        "partial_pthat0_proxy_templates_not_final_templates",
        "partial_proxy_fit_has_sparse_or_poor_bins",
        "partial_topology_proxy_fit_all_sparse_or_poor",
        "blocked_missing_sideband_or_simultaneous_mass_dca_fit",
        "blocked_missing_accepted_dca_observable_and_model",
        "blocked_missing_validated_frozen_source_prompt_feeddown_templates",
        "blocked_missing_final_d0_pt_y_reweighted_templates",
        "blocked_missing_prompt_fraction_closure_and_systematics",
        "blocked_missing_bin_by_bin_prompt_fraction_table",
        "blocked_zero_promoted_prompt_fraction_inputs",
    }:
        if required not in statuses:
            raise ValueError(f"prompt-fraction/DCA gate audit lost {required}")
    source_links = summary["source_summaries"]
    if source_links["local_pthat0_dca_prompt_fit_summary"] != rel(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY):
        raise ValueError("prompt-fraction/DCA gate source-summary link changed")
    if source_links["local_topology_dca_prompt_fit_summary"] != rel(LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY):
        raise ValueError("prompt-fraction/DCA gate topology source-summary link changed")
    if source_links["local_pthat0_d0_pt_y_reweighting_summary"] != rel(LOCAL_PTHAT0_REWEIGHT_SUMMARY):
        raise ValueError("prompt-fraction/DCA gate reweighting source link changed")
    if source_links["twiki_2024_official_mc_manifest_summary"] != rel(TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY):
        raise ValueError("prompt-fraction/DCA gate Twiki source link changed")
    return summary


def run_final_dls3d_prompt_fraction_validation_package() -> dict[str, object]:
    run([sys.executable, "scripts/build_final_dls3d_prompt_fraction_validation_package.py"])
    for path in [
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_SUMMARY,
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_AUDIT,
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_BIN_AUDIT,
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_NOTE,
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_DASHBOARD,
    ]:
        if not path.exists():
            raise FileNotFoundError(path)
    summary = json.loads(FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_SUMMARY.read_text())
    rows = read_csv_checked(
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_AUDIT,
        CSV_SCHEMAS["final_dls3d_prompt_fraction_validation_audit.csv"],
    )
    bin_rows = read_csv_checked(
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_BIN_AUDIT,
        CSV_SCHEMAS["final_dls3d_prompt_fraction_validation_bin_audit.csv"],
    )
    expected_status = "final_dls3d_prompt_fraction_validation_ready_with_sparse_bin_policy"
    if summary["status"] != expected_status:
        raise ValueError("final DLS3D prompt-fraction validation is not ready")
    if len(rows) != 6:
        raise ValueError("final DLS3D prompt-fraction validation gate audit must have six rows")
    if len(bin_rows) != 18 or int(summary["bin_audit_rows"]) != 18:
        raise ValueError("final DLS3D prompt-fraction validation bin audit must have 18 rows")
    if summary["remaining_blockers"]:
        raise ValueError("final DLS3D prompt-fraction validation still reports blockers")
    for flag in ["branch_ready", "template_ready", "fit_ready", "promotion_ready", "strict_preflight_ready"]:
        if not summary[flag]:
            raise ValueError(f"final DLS3D prompt-fraction validation lost {flag}")
    if int(summary["data_files_dls3d_ready"]) != int(summary["data_files_probed"]):
        raise ValueError("final DLS3D prompt-fraction validation lost data DLS3D branch coverage")
    if int(summary["mc_input_rows_dls3d_ready"]) != int(summary["mc_input_rows_probed"]):
        raise ValueError("final DLS3D prompt-fraction validation lost MC DLS3D branch coverage")
    if int(summary["template_source_chunk_roots"]) != 1062:
        raise ValueError("final DLS3D prompt-fraction validation lost harvested chunk coverage")
    if int(summary["primary_rows"]) != 18 or int(summary["primary_fit_rows"]) != 14:
        raise ValueError("final DLS3D prompt-fraction validation primary-fit coverage changed")
    if int(summary["primary_zero_signal_rows"]) != 4:
        raise ValueError("final DLS3D prompt-fraction validation zero-signal policy coverage changed")
    if int(summary["promoted_rows"]) != 18:
        raise ValueError("final DLS3D prompt-fraction validation lost promoted prompt-fraction rows")
    if int(summary["strict_preflight_blocked_rows"]) != 0:
        raise ValueError("final DLS3D prompt-fraction validation found strict preflight blockers")
    statuses = {row["validation_status"] for row in bin_rows}
    for required in {
        "ready_boundary_profile_policy",
        "ready_sparse_zero_signal_policy",
        "ready_weak_profile_policy",
    }:
        if required not in statuses:
            raise ValueError(f"final DLS3D prompt-fraction validation lost {required}")
    gate_statuses = {row["gate_status"] for row in rows}
    if not gate_statuses <= {"ready", "ready_policy_limited"}:
        raise ValueError("final DLS3D prompt-fraction validation has non-ready gate rows")
    return summary


def run_local_pthat0_d0_reco_efficiency_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_pthat0_d0_reco_efficiency_diagnostic.py"])
    if not LOCAL_PTHAT0_D0_RECO_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_D0_RECO_SUMMARY)
    summary = json.loads(LOCAL_PTHAT0_D0_RECO_SUMMARY.read_text())
    rows = read_csv_checked(LOCAL_PTHAT0_D0_RECO_CSV, LOCAL_PTHAT0_D0_RECO_COLUMNS)
    if len(rows) != 30:
        raise ValueError("local pThat0 D0-reco diagnostic must have 30 rows")
    if summary["promotion_status"] != "diagnostic_only_unweighted_candidate_filtered_pthat0":
        raise ValueError("local pThat0 D0-reco diagnostic unexpectedly promoted")
    if int(summary["combined_generated_denominator_events"]) <= 0:
        raise ValueError("local pThat0 D0-reco diagnostic has no generated denominator")
    selected_eff = float(summary["combined_topology_selected_efficiency"])
    if not 0.0 < selected_eff < 1.0:
        raise ValueError("local pThat0 topology-selected D0 efficiency is outside (0, 1)")
    return summary


def run_local_pthat0_final_stack_efficiency_proxy_map() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_pthat0_final_stack_efficiency_proxy_map.py"])
    if not LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_SUMMARY)
    if not LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_DASHBOARD.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_DASHBOARD)
    summary = json.loads(LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_SUMMARY.read_text())
    rows = read_csv_checked(
        LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_CSV,
        LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_COLUMNS,
    )
    expected_status = "diagnostic_only_local_pthat0_final_stack_efficiency_proxy_not_final"
    if summary["promotion_status"] != expected_status:
        raise ValueError("local pThat0 final-stack efficiency proxy unexpectedly promoted")
    if len(rows) != 18 or int(summary["bin_rows"]) != 18:
        raise ValueError("local pThat0 final-stack efficiency proxy must cover 18 final bins")
    if int(summary["gammaN_rows"]) != 9 or int(summary["Ngamma_rows"]) != 9:
        raise ValueError("local pThat0 final-stack efficiency proxy lost topology coverage")
    if int(summary["event_proxy_rows"]) != 18 or int(summary["d0_proxy_rows"]) != 18:
        raise ValueError("local pThat0 final-stack efficiency proxy lost finite efficiency coverage")
    if int(summary["statistics_limited_or_missing_proxy_rows"]) != 0:
        raise ValueError("local pThat0 final-stack efficiency proxy gained missing/stat-limited rows")
    if int(summary["promoted_final_efficiency_rows"]) != 0:
        raise ValueError("local pThat0 final-stack efficiency proxy unexpectedly promoted final rows")
    if not bool(summary["signed_y_bins_reuse_abs_y_proxy"]):
        raise ValueError("local pThat0 final-stack efficiency proxy should document signed-y abs(y) reuse")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("local pThat0 final-stack efficiency proxy rows have inconsistent status")
    if any(row["proxy_status"] != "diagnostic_proxy_available_not_final" for row in rows):
        raise ValueError("local pThat0 final-stack efficiency proxy has unavailable rows")
    if float(summary["event_efficiency_min"]) <= 0.0:
        raise ValueError("local pThat0 final-stack event-efficiency proxy is nonpositive")
    if float(summary["d0_efficiency_conditional_min"]) <= 0.0:
        raise ValueError("local pThat0 final-stack D0-efficiency proxy is nonpositive")
    if summary["source_links"]["final_correction_stack_scaffold"] != rel(
        NOTE_DIR / "final_correction_stack_scaffold.csv"
    ):
        raise ValueError("local pThat0 final-stack efficiency proxy source scaffold link changed")
    return summary


def run_local_pthat0_reweighting_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_pthat0_d0_pt_y_reweighting_diagnostic.py"])
    if not LOCAL_PTHAT0_REWEIGHT_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_REWEIGHT_SUMMARY)
    summary = json.loads(LOCAL_PTHAT0_REWEIGHT_SUMMARY.read_text())
    rows = read_csv_checked(LOCAL_PTHAT0_REWEIGHT_CSV, LOCAL_PTHAT0_REWEIGHT_COLUMNS)
    if len(rows) != 6:
        raise ValueError("local pThat0 D0 pT/y reweighting diagnostic must have 6 rows")
    if summary["promotion_status"] != "diagnostic_only_data_side_background_contaminated_beamA_pthat0_no_trigger_emulation":
        raise ValueError("local pThat0 D0 pT/y reweighting diagnostic unexpectedly promoted")
    if int(summary["data_selected_candidates_total"]) <= 0:
        raise ValueError("local pThat0 D0 pT/y reweighting diagnostic has no data candidates")
    if int(summary["mc_signal_candidates_total"]) <= 0:
        raise ValueError("local pThat0 D0 pT/y reweighting diagnostic has no MC signal candidates")
    if int(summary["finite_weight_rows"]) != 6:
        raise ValueError("local pThat0 D0 pT/y reweighting diagnostic has missing weights")
    if float(summary["diagnostic_weight_min"]) <= 0.0 or float(summary["diagnostic_weight_max"]) <= 0.0:
        raise ValueError("local pThat0 D0 pT/y reweighting diagnostic has nonpositive weights")
    return summary


def run_efficiency_promotion_gate_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_efficiency_promotion_gate_audit.py"])
    if not EFFICIENCY_PROMOTION_GATE_SUMMARY.exists():
        raise FileNotFoundError(EFFICIENCY_PROMOTION_GATE_SUMMARY)
    if not EFFICIENCY_PROMOTION_GATE_DASHBOARD.exists():
        raise FileNotFoundError(EFFICIENCY_PROMOTION_GATE_DASHBOARD)
    summary = json.loads(EFFICIENCY_PROMOTION_GATE_SUMMARY.read_text())
    rows = read_csv_checked(
        EFFICIENCY_PROMOTION_GATE_AUDIT,
        CSV_SCHEMAS["efficiency_promotion_gate_audit.csv"],
    )
    expected_status = "efficiency_promotion_gate_with_official_twiki_mc_inputs_promoted"
    if summary["promotion_status"] != expected_status:
        raise ValueError("efficiency promotion gate unexpectedly promoted")
    if len(rows) != 17 or int(summary["gate_rows"]) != 17:
        raise ValueError("efficiency promotion gate audit must have 17 rows")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("efficiency promotion-gate rows have inconsistent status")
    if int(summary["partial_or_diagnostic_gate_rows"]) != 8:
        raise ValueError("efficiency promotion gate lost diagnostic/source-evidence rows")
    if int(summary["blocked_promotion_gate_rows"]) != 1:
        raise ValueError("efficiency promotion gate should keep one systematics/reweighting blocker")
    if int(summary["promoted_final_efficiency_rows"]) != 36:
        raise ValueError("efficiency promotion gate should promote 36 event/D0 efficiency field rows")
    if int(summary["local_event_efficiency_bin_rows"]) != 30:
        raise ValueError("efficiency promotion gate lost local event-efficiency bin rows")
    if int(summary["local_event_efficiency_stage_rows"]) != 35:
        raise ValueError("efficiency promotion gate lost local event-efficiency stage rows")
    if int(summary["local_d0_reco_bin_rows"]) != 30:
        raise ValueError("efficiency promotion gate lost local D0-reco rows")
    if int(summary["local_final_stack_efficiency_proxy_rows"]) != 18:
        raise ValueError("efficiency promotion gate lost final-stack proxy rows")
    if int(summary["local_final_stack_efficiency_proxy_gammaN_rows"]) != 9:
        raise ValueError("efficiency promotion gate lost gammaN proxy rows")
    if int(summary["local_final_stack_efficiency_proxy_Ngamma_rows"]) != 9:
        raise ValueError("efficiency promotion gate lost Ngamma proxy rows")
    if int(summary["local_final_stack_efficiency_proxy_promoted_final_rows"]) != 0:
        raise ValueError("efficiency promotion gate unexpectedly promoted proxy rows")
    if not bool(summary["local_final_stack_efficiency_proxy_signed_y_reuse_abs_y"]):
        raise ValueError("efficiency promotion gate lost signed-y proxy caveat")
    if float(summary["local_final_stack_efficiency_proxy_event_eff_min"]) <= 0.0:
        raise ValueError("efficiency promotion gate has nonpositive event proxy")
    if float(summary["local_final_stack_efficiency_proxy_d0_eff_min"]) <= 0.0:
        raise ValueError("efficiency promotion gate has nonpositive D0 proxy")
    if int(summary["local_d0_pt_y_reweighting_rows"]) != 6:
        raise ValueError("efficiency promotion gate lost local D0 pT/y reweighting rows")
    if int(summary["local_track_multiplicity_rows"]) != 18:
        raise ValueError("efficiency promotion gate lost track-multiplicity final-bin rows")
    if int(summary["twiki_2024_final_official_signal_mc_source_rows"]) != 4:
        raise ValueError("efficiency promotion gate lost final official Twiki 2024 source rows")
    if int(summary["twiki_2024_lxplus_validated_forest_source_rows"]) != 4:
        raise ValueError("efficiency promotion gate lost lxplus-validated Twiki 2024 source rows")
    if int(summary["twiki_2024_lxplus_forest_root_files_total"]) <= 0:
        raise ValueError("efficiency promotion gate lost Twiki 2024 forest file counts")
    if int(summary["twiki_2024_promoted_final_efficiency_rows"]) != 0:
        raise ValueError("efficiency promotion gate unexpectedly promoted Twiki 2024 efficiencies")
    if int(summary["approved_signal_mc_manifest_slots"]) != 0:
        raise ValueError("efficiency promotion gate unexpectedly found approved manifest slots")
    if int(summary["required_signal_mc_manifest_slots"]) != 8:
        raise ValueError("efficiency promotion gate lost required manifest slots")
    if int(summary["production_identity_mismatch_rows"]) != 4:
        raise ValueError("efficiency promotion gate lost production-identity mismatch rows")
    if int(summary["denominator_readiness_slot_rows"]) != 8:
        raise ValueError("efficiency promotion gate lost denominator-readiness manifest slots")
    if int(summary["denominator_readiness_content_evidence_slots"]) != 3:
        raise ValueError("efficiency promotion gate lost denominator-readiness content evidence")
    if int(summary["denominator_readiness_final_ready_slots"]) != 0:
        raise ValueError("efficiency promotion gate unexpectedly found final-ready denominator slots")
    if summary["final_mc_efficiency_input_promotion_status"] != (
        "official_twiki_2024_mc_efficiency_fields_promoted_into_strict_final_inputs"
    ):
        raise ValueError("efficiency promotion gate lost promoted final MC-efficiency input status")
    if int(summary["final_mc_efficiency_promoted_rows"]) != 18:
        raise ValueError("efficiency promotion gate lost promoted final MC-efficiency rows")
    if int(summary["final_mc_event_efficiency_promoted_rows"]) != 18:
        raise ValueError("efficiency promotion gate lost promoted event-efficiency rows")
    if int(summary["final_mc_d0_efficiency_promoted_rows"]) != 18:
        raise ValueError("efficiency promotion gate lost promoted D0-efficiency rows")
    if int(summary["event_efficiency_ready_bins"]) != 18:
        raise ValueError("efficiency promotion gate should find all event-efficiency bins ready")
    if int(summary["d0_efficiency_ready_bins"]) != 18:
        raise ValueError("efficiency promotion gate should find all D0-efficiency bins ready")
    if int(summary["event_efficiency_missing_fields"]) != 0:
        raise ValueError("efficiency promotion gate should have no event-efficiency missing fields")
    if int(summary["d0_efficiency_missing_fields"]) != 0:
        raise ValueError("efficiency promotion gate should have no D0-efficiency missing fields")
    if int(summary["total_efficiency_missing_fields"]) != 0:
        raise ValueError("efficiency promotion gate should have no total missing efficiency fields")
    statuses = {row["promotion_gate_status"] for row in rows}
    for required in {
        "partial_denominator_readiness_audit_not_final_denominators",
        "partial_final_stack_proxy_map_not_final_efficiency_inputs",
        "promoted_official_source_manifest_used_for_final_efficiency_inputs",
        "promoted_official_source_manifest_with_final_efficiency_sidecars",
        "partial_legacy_pthat_weights_not_final_efficiency_inputs",
        "promoted_2024_generated_denominator_normalization",
        "promoted_final_generated_d0_denominator_table",
        "promoted_final_selected_numerator_tables",
        "promoted_final_event_efficiency_map",
        "promoted_final_conditional_d0_efficiency_map",
        "blocked_no_efficiency_closure_or_systematic_variations",
        "promoted_efficiency_fields_present_in_preflight",
    }:
        if required not in statuses:
            raise ValueError(f"efficiency promotion gate audit lost {required}")
    source_links = summary["source_links"]
    if source_links["local_event_efficiency_summary"] != rel(LOCAL_PTHAT0_EFFICIENCY_SUMMARY):
        raise ValueError("efficiency promotion gate event-efficiency source link changed")
    if source_links["local_d0_reco_summary"] != rel(LOCAL_PTHAT0_D0_RECO_SUMMARY):
        raise ValueError("efficiency promotion gate D0-reco source link changed")
    if source_links["local_final_stack_eff_proxy_summary"] != rel(LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_SUMMARY):
        raise ValueError("efficiency promotion gate final-stack proxy source link changed")
    if source_links["final_cross_section_preflight_report"] != rel(CROSS_SECTION_PREFLIGHT_REPORT):
        raise ValueError("efficiency promotion gate preflight source link changed")
    if source_links["signal_mc_denominator_readiness_summary"] != rel(SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY):
        raise ValueError("efficiency promotion gate denominator-readiness source link changed")
    if source_links["twiki_2024_official_mc_manifest_summary"] != rel(
        TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY
    ):
        raise ValueError("efficiency promotion gate Twiki 2024 source-manifest link changed")
    return summary


def run_final_mc_efficiency_systematic_sidecar() -> dict[str, object]:
    run([sys.executable, "scripts/build_final_mc_efficiency_systematic_sidecar.py"])
    if not FINAL_MC_EFFICIENCY_SYSTEMATIC_SUMMARY.exists():
        raise FileNotFoundError(FINAL_MC_EFFICIENCY_SYSTEMATIC_SUMMARY)
    if not FINAL_MC_EFFICIENCY_SYSTEMATIC_DASHBOARD.exists():
        raise FileNotFoundError(FINAL_MC_EFFICIENCY_SYSTEMATIC_DASHBOARD)
    summary = json.loads(FINAL_MC_EFFICIENCY_SYSTEMATIC_SUMMARY.read_text())
    audit_rows = read_csv_checked(
        FINAL_MC_EFFICIENCY_SYSTEMATIC_AUDIT,
        CSV_SCHEMAS["final_mc_efficiency_systematic_sidecar.csv"],
    )
    note_rows = read_csv_checked(
        FINAL_MC_EFFICIENCY_SYSTEMATIC_NOTE_TABLE,
        CSV_SCHEMAS["final_mc_efficiency_systematic_note_table.csv"],
    )
    if summary["promotion_status"] != "promoted_mc_efficiency_closure_reweighting_envelope":
        raise ValueError("MC efficiency systematic sidecar was not promoted")
    if int(summary["final_bins"]) != 18 or len(audit_rows) != 18:
        raise ValueError("MC efficiency systematic sidecar must cover all 18 final bins")
    if len(note_rows) != 2:
        raise ValueError("MC efficiency systematic note table should contain the two policy rows")
    if int(summary["bins_covered_by_existing_systematic"]) != 16:
        raise ValueError("MC efficiency sidecar should find 16 bins covered by existing systematics")
    if int(summary["bins_raised_to_mc_efficiency_closure_envelope"]) != 2:
        raise ValueError("MC efficiency sidecar should raise two low-pT bins")
    if int(summary["local_pt_y_reweighting_diagnostic_rows"]) != 6:
        raise ValueError("MC efficiency sidecar lost local pT/y reweighting diagnostics")
    if int(summary["local_ntrack_reweighting_rows"]) != 18:
        raise ValueError("MC efficiency sidecar lost local nTrack reweighting diagnostics")
    if summary["remaining_blockers"]:
        raise ValueError("MC efficiency systematic sidecar should leave zero blockers")
    if float(summary["max_contract_alt_abs_shift_rel"]) <= 0.0:
        raise ValueError("MC efficiency sidecar has no official MC closure shift")
    if float(summary["max_contract_alt_over_existing_systematic"]) <= 1.0:
        raise ValueError("MC efficiency sidecar should document the two uncovered low-pT bins")
    if float(summary["max_promoted_minus_baseline_rel_unc"]) <= 0.0:
        raise ValueError("MC efficiency sidecar did not promote the required envelope")
    summary["audit_rows"] = len(audit_rows)
    summary["note_table_rows"] = len(note_rows)
    return summary


def run_local_pthat0_track_multiplicity_reweighting_diagnostic() -> dict[str, object]:
    run([sys.executable, "scripts/build_local_pthat0_track_multiplicity_reweighting_diagnostic.py"])
    if not LOCAL_PTHAT0_TRACK_MULTIPLICITY_SUMMARY.exists():
        raise FileNotFoundError(LOCAL_PTHAT0_TRACK_MULTIPLICITY_SUMMARY)
    summary = json.loads(LOCAL_PTHAT0_TRACK_MULTIPLICITY_SUMMARY.read_text())
    rows = read_csv_checked(LOCAL_PTHAT0_TRACK_MULTIPLICITY_CSV, LOCAL_PTHAT0_TRACK_MULTIPLICITY_COLUMNS)
    hist_rows = read_csv_checked(
        LOCAL_PTHAT0_TRACK_MULTIPLICITY_HIST,
        LOCAL_PTHAT0_TRACK_MULTIPLICITY_HIST_COLUMNS,
    )
    expected_status = "diagnostic_only_local_pthat0_track_multiplicity_not_final_reweighting"
    if len(rows) != 18:
        raise ValueError("local pThat0 track-multiplicity diagnostic must have 18 final-bin rows")
    if len(hist_rows) != 486:
        raise ValueError("local pThat0 track-multiplicity histogram must have 486 rows")
    if int(summary["bin_rows"]) != 18 or int(summary["histogram_rows"]) != 486:
        raise ValueError("local pThat0 track-multiplicity summary row counts disagree")
    if int(summary["branch_coverage_files"]) != 5:
        raise ValueError("local pThat0 track-multiplicity diagnostic must cover five local skims")
    if int(summary["branch_coverage_files_with_ntrack"]) != 5:
        raise ValueError("not all local skims expose nTrackInAcceptanceHP")
    if int(summary["data_selected_candidates_total"]) <= 0:
        raise ValueError("local pThat0 track-multiplicity diagnostic has no data candidates")
    if int(summary["mc_signal_candidates_total"]) <= 0:
        raise ValueError("local pThat0 track-multiplicity diagnostic has no MC signal candidates")
    if summary["promotion_status"] != expected_status:
        raise ValueError("local pThat0 track-multiplicity diagnostic unexpectedly promoted")
    if any(row["promotion_status"] != expected_status for row in rows):
        raise ValueError("local pThat0 track-multiplicity rows have inconsistent status")
    if any(row["promotion_status"] != expected_status for row in hist_rows):
        raise ValueError("local pThat0 track-multiplicity histogram rows have inconsistent status")
    if float(summary["max_total_variation_distance"]) <= 0.0:
        raise ValueError("local pThat0 track-multiplicity diagnostic has no measured shape difference")
    if int(summary["sparse_data_bin_rows"]) <= 0:
        raise ValueError("local pThat0 track-multiplicity diagnostic should flag sparse data bins")
    return summary


def run_kinematic_theory_readiness_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_kinematic_theory_readiness_audit.py"])
    if not KINEMATIC_THEORY_SUMMARY.exists():
        raise FileNotFoundError(KINEMATIC_THEORY_SUMMARY)
    summary = json.loads(KINEMATIC_THEORY_SUMMARY.read_text())
    sample_rows = read_csv_checked(KINEMATIC_THEORY_SAMPLE_AUDIT, KINEMATIC_THEORY_SAMPLE_COLUMNS)
    branch_rows = read_csv_checked(KINEMATIC_THEORY_BRANCH_AUDIT, KINEMATIC_THEORY_BRANCH_COLUMNS)
    bin_rows = read_csv_checked(KINEMATIC_THEORY_BIN_COVERAGE, KINEMATIC_THEORY_BIN_COLUMNS)
    if len(sample_rows) != 4:
        raise ValueError("kinematic/theory sample audit must have four local pThat0 sample rows")
    if len(branch_rows) != 12:
        raise ValueError("kinematic/theory branch audit must have 12 rows")
    if len(bin_rows) != 6:
        raise ValueError("kinematic/theory bin coverage must have six analysis-bin rows")
    if summary["promotion_status"] != "diagnostic_only_local_pthat0_d0_kinematics_no_q2_x_photon_energy":
        raise ValueError("kinematic/theory readiness audit unexpectedly promoted")
    if int(summary["explicit_theory_kinematic_variables_present"]) != 0:
        raise ValueError("kinematic/theory audit unexpectedly found explicit Q2/x/photon-energy variables")
    if int(summary["theory_weight_variables_present"]) != 0:
        raise ValueError("kinematic/theory audit unexpectedly found final theory weights")
    if int(summary["local_analysis_bin_events"]) <= 0:
        raise ValueError("kinematic/theory audit has no local D0 kinematic proxy coverage")
    if any(row["promotion_status"] != summary["promotion_status"] for row in sample_rows):
        raise ValueError("kinematic/theory sample audit has inconsistent promotion status")
    if any(row["promotion_status"] != summary["promotion_status"] for row in bin_rows):
        raise ValueError("kinematic/theory bin coverage has inconsistent promotion status")
    return summary


def run_final_interpretation_sidecar_package() -> dict[str, object]:
    run([sys.executable, "scripts/build_final_interpretation_sidecar_package.py"])
    if not FINAL_INTERPRETATION_SIDECAR_SUMMARY.exists():
        raise FileNotFoundError(FINAL_INTERPRETATION_SIDECAR_SUMMARY)
    summary = json.loads(FINAL_INTERPRETATION_SIDECAR_SUMMARY.read_text())
    audit_rows = read_csv(FINAL_INTERPRETATION_SIDECAR_AUDIT)
    note_rows = read_csv(FINAL_INTERPRETATION_SIDECAR_NOTE_TABLE)
    symmetry_rows = read_csv(FINAL_INTERPRETATION_SYMMETRY)
    if int(summary["final_cross_section_rows"]) != 18:
        raise ValueError("final interpretation sidecar should see 18 cross-section rows")
    if len(audit_rows) != 6:
        raise ValueError("final interpretation sidecar audit should have six rows")
    if len(note_rows) != 5:
        raise ValueError("final interpretation sidecar note table should have five rows")
    if int(summary["symmetry_pairs"]) != 9:
        raise ValueError("final interpretation sidecar should retain nine reflected pairs")
    if len(symmetry_rows) != int(summary["symmetry_pairs"]):
        raise ValueError("final interpretation sidecar symmetry row count changed")
    if int(summary["hydjet_blocked_final_gate_rows"]) != 0:
        raise ValueError("HYDJET should be unblocked in the final interpretation sidecar")
    if not bool(summary["hydjet_zero_central_upper_bound_promoted"]):
        raise ValueError("HYDJET zero-central upper-bound promotion was lost")
    if int(summary["hydjet_event_loop_ready_chunks"]) != int(
        summary["hydjet_event_loop_expected_chunks"]
    ):
        raise ValueError("HYDJET event-loop chunk coverage is incomplete")
    if not bool(summary["hf_threshold_systematic_promoted"]):
        raise ValueError("HF-threshold systematic sidecar promotion was lost")
    if int(summary["hf_threshold_remaining_blockers"]) != 0:
        raise ValueError("HF-threshold interpretation blocker count should be zero")
    if int(summary["hf_threshold_review_needed_bins"]) != 0:
        raise ValueError("HF-threshold sidecar should have no nonzero review-needed bins")
    summary["audit_rows"] = len(audit_rows)
    summary["note_table_rows"] = len(note_rows)
    return summary


def run_final_hf_threshold_systematic() -> dict[str, object]:
    run([sys.executable, "scripts/promote_hf_threshold_systematic.py"])
    if not FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY.exists():
        raise FileNotFoundError(FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY)
    summary = json.loads(FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY.read_text())
    audit_rows = read_csv(FINAL_HF_THRESHOLD_SYSTEMATIC_AUDIT)
    note_rows = read_csv(FINAL_HF_THRESHOLD_SYSTEMATIC_NOTE_TABLE)
    if summary["promotion_status"] != (
        "promoted_hf_threshold_systematic_sidecar_an_total_override_covered"
    ):
        raise ValueError("HF-threshold sidecar was not promoted under AN-total policy")
    if int(summary["scan_rows"]) != 162:
        raise ValueError("HF-threshold systematic sidecar should have 162 scan rows")
    if len(audit_rows) != 18 or int(summary["audit_rows"]) != 18:
        raise ValueError("HF-threshold systematic audit should cover all 18 final bins")
    if len(note_rows) != 5:
        raise ValueError("HF-threshold systematic note table should have five rows")
    accepted_nonzero = int(
        summary.get("accepted_nonzero_final_bins", summary["covered_nonzero_final_bins"])
    )
    if accepted_nonzero != int(summary["nonzero_final_bins"]):
        raise ValueError("HF-threshold sidecar does not accept all nonzero final bins")
    if int(summary["review_needed_bins"]) != 0:
        raise ValueError("HF-threshold sidecar has nonzero bins needing review")
    summary["audit_rows"] = len(audit_rows)
    summary["note_table_rows"] = len(note_rows)
    return summary


def run_cross_section_preflight() -> dict[str, object]:
    run([sys.executable, "scripts/compute_final_cross_sections.py", "--compute"])
    if not CROSS_SECTION_PREFLIGHT_SUMMARY.exists():
        raise FileNotFoundError(CROSS_SECTION_PREFLIGHT_SUMMARY)
    if not FINAL_CROSS_SECTION_TABLE.exists():
        raise FileNotFoundError(FINAL_CROSS_SECTION_TABLE)
    if not FINAL_CROSS_SECTION_PLOT.exists():
        raise FileNotFoundError(FINAL_CROSS_SECTION_PLOT)
    summary = json.loads(CROSS_SECTION_PREFLIGHT_SUMMARY.read_text())
    if not summary.get("all_ready"):
        raise ValueError("final cross-section preflight is not ready")
    if int(summary["ready_rows"]) != 18 or int(summary["blocked_rows"]) != 0:
        raise ValueError("final cross-section preflight must have 18 ready rows and 0 blocked rows")
    return summary


def run_final_cross_section_note_table() -> dict[str, object]:
    run([sys.executable, "scripts/build_final_cross_section_note_table.py"])
    if not FINAL_CROSS_SECTION_NOTE_TABLE.exists():
        raise FileNotFoundError(FINAL_CROSS_SECTION_NOTE_TABLE)
    if not FINAL_CROSS_SECTION_NOTE_TABLE_SUMMARY.exists():
        raise FileNotFoundError(FINAL_CROSS_SECTION_NOTE_TABLE_SUMMARY)
    summary = json.loads(FINAL_CROSS_SECTION_NOTE_TABLE_SUMMARY.read_text())
    if int(summary["rows"]) != 18:
        raise ValueError("final cross-section note table must have 18 rows")
    return summary


def run_paper_completion_audit_refresh() -> dict[str, object]:
    run([sys.executable, "scripts/refresh_paper_completion_audit.py"])
    audit_rows = read_csv_checked(
        NOTE_DIR / "paper_completion_audit.csv",
        CSV_SCHEMAS["paper_completion_audit.csv"],
    )
    if len(audit_rows) != 44:
        raise ValueError("paper completion audit should retain the 44-row requirement inventory")
    hard_blockers = [
        row["requirement_id"]
        for row in audit_rows
        if row["current_status"] in {"missing", "blocked", "blocked_preflight_audit", "not_ready"}
    ]
    if hard_blockers:
        raise ValueError(f"paper completion audit still has hard blocker rows: {hard_blockers}")
    promoted_or_ready = [
        row
        for row in audit_rows
        if row["current_status"].startswith(("promoted_", "ready_"))
    ]
    return {
        "rows": len(audit_rows),
        "hard_blockers": len(hard_blockers),
        "promoted_or_ready_rows": len(promoted_or_ready),
    }


def run_final_correction_stack_readiness_audit() -> dict[str, object]:
    run([sys.executable, "scripts/build_final_correction_stack_readiness_audit.py"])
    if not CORRECTION_STACK_READINESS_SUMMARY.exists():
        raise FileNotFoundError(CORRECTION_STACK_READINESS_SUMMARY)
    summary = json.loads(CORRECTION_STACK_READINESS_SUMMARY.read_text())
    matrix_rows = read_csv_checked(
        CORRECTION_STACK_READINESS_MATRIX,
        CORRECTION_STACK_READINESS_MATRIX_COLUMNS,
    )
    blocker_rows = read_csv_checked(
        CORRECTION_STACK_BLOCKER_SUMMARY,
        CORRECTION_STACK_BLOCKER_SUMMARY_COLUMNS,
    )
    if len(matrix_rows) != 18:
        raise ValueError("final correction-stack readiness matrix must have 18 bin rows")
    if len(blocker_rows) != 10:
        raise ValueError("final correction-stack blocker summary must have 10 rows")
    if int(summary["ready_bins"]) != 18 or int(summary["blocked_bins"]) != 0:
        raise ValueError("final correction-stack readiness audit should mark all 18 final bins ready")
    if not bool(summary["all_ready"]):
        raise ValueError("final correction-stack readiness audit lost all-ready status")
    if int(summary["total_missing_required_fields"]) != 0:
        raise ValueError("final correction-stack readiness audit should have no missing required fields")
    if int(summary["blocked_ingredient_cells"]) != 0:
        raise ValueError("final correction-stack readiness audit should have no blocked ingredient cells")
    if int(summary["partial_evidence_cells"]) != 0:
        raise ValueError("final correction-stack readiness audit should have no partial evidence cells")
    if any(row["cross_section_state"] != "ready_for_calculation" for row in matrix_rows):
        raise ValueError("final correction-stack readiness matrix has a non-ready cross-section row")
    if any(row["promotion_status"] != summary["promotion_status"] for row in matrix_rows):
        raise ValueError("final correction-stack matrix promotion statuses are inconsistent")
    if any(row["promotion_status"] != summary["promotion_status"] for row in blocker_rows):
        raise ValueError("final correction-stack blocker summary promotion statuses are inconsistent")
    if summary["figure005_seed_leading_track_summary"] != rel(FIGURE005_SEED_LEADING_TRACK_SUMMARY):
        raise ValueError("final correction-stack audit is not linked to the Figure 005 selected-seed sidecar")
    if int(summary["figure005_seed_leading_track_values"]) != 55:
        raise ValueError("final correction-stack audit lost the 55 selected-seed leading-track values")
    if summary["figure005_trigger_lumi_promotion_gate_summary"] != rel(
        FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY
    ):
        raise ValueError("final correction-stack audit is not linked to the trigger/lumi promotion-gate audit")
    if int(summary["figure005_trigger_lumi_promotion_gate_rows"]) != 11:
        raise ValueError("final correction-stack audit lost trigger/lumi promotion-gate rows")
    if int(summary["figure005_trigger_lumi_promotion_promoted_final_inputs"]) != 0:
        raise ValueError("final correction-stack audit unexpectedly found promoted trigger/lumi inputs")
    if int(summary["figure005_trigger_lumi_promotion_blocked_rows"]) != 5:
        raise ValueError("final correction-stack audit lost trigger/lumi blocked gate count")
    if summary["raw_yield_promotion_gate_summary"] != rel(RAW_YIELD_PROMOTION_GATE_SUMMARY):
        raise ValueError("final correction-stack audit is not linked to the raw-yield promotion-gate audit")
    if int(summary["raw_yield_promotion_gate_rows"]) != 14:
        raise ValueError("final correction-stack audit lost raw-yield promotion-gate rows")
    if int(summary["raw_yield_promotion_partial_or_diagnostic_rows"]) != 10:
        raise ValueError("final correction-stack audit lost raw-yield diagnostic gate count")
    if int(summary["raw_yield_promotion_blocked_rows"]) != 0:
        raise ValueError("final correction-stack audit should have no raw-yield blocked rows")
    if int(summary["raw_yield_promotion_promoted_final_rows"]) != 18:
        raise ValueError("final correction-stack audit lost promoted raw-yield rows")
    if int(summary["raw_yield_promotion_workspace_ready_rows"]) != 0:
        raise ValueError("final correction-stack audit unexpectedly found raw-yield workspaces")
    if int(summary["raw_yield_promotion_correction_stack_missing_fields"]) != 0:
        raise ValueError("final correction-stack audit lost raw-yield correction-stack readiness")
    if summary["prompt_fraction_dca_promotion_gate_summary"] != rel(
        PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY
    ):
        raise ValueError("final correction-stack audit is not linked to the prompt-fraction/DCA gate audit")
    if int(summary["prompt_fraction_dca_promotion_gate_rows"]) != 14:
        raise ValueError("final correction-stack audit lost prompt-fraction/DCA gate rows")
    if int(summary["prompt_fraction_dca_promotion_partial_or_diagnostic_rows"]) != 7:
        raise ValueError("final correction-stack audit lost prompt-fraction/DCA diagnostic gate count")
    if int(summary["prompt_fraction_dca_promotion_blocked_rows"]) != 7:
        raise ValueError("final correction-stack audit lost prompt-fraction/DCA blocked gate count")
    if int(summary["prompt_fraction_dca_promotion_promoted_final_inputs"]) != 0:
        raise ValueError("final correction-stack audit unexpectedly found promoted prompt-fraction inputs")
    if summary["efficiency_promotion_gate_summary"] != rel(EFFICIENCY_PROMOTION_GATE_SUMMARY):
        raise ValueError("final correction-stack audit is not linked to the efficiency promotion-gate audit")
    if int(summary["efficiency_promotion_gate_rows"]) != 17:
        raise ValueError("final correction-stack audit lost efficiency promotion-gate rows")
    if int(summary["efficiency_promotion_partial_or_diagnostic_rows"]) != 8:
        raise ValueError("final correction-stack audit lost efficiency diagnostic/source gate count")
    if int(summary["efficiency_promotion_blocked_rows"]) != 1:
        raise ValueError("final correction-stack audit lost the remaining efficiency/systematics blocker count")
    if int(summary["efficiency_promotion_promoted_final_rows"]) != 36:
        raise ValueError("final correction-stack audit lost promoted efficiency field rows")
    if int(summary["efficiency_promotion_event_ready_bins"]) != 18:
        raise ValueError("final correction-stack audit should find all event-efficiency bins ready")
    if int(summary["efficiency_promotion_d0_ready_bins"]) != 18:
        raise ValueError("final correction-stack audit should find all D0-efficiency bins ready")
    if int(summary["efficiency_promotion_total_missing_fields"]) != 0:
        raise ValueError("final correction-stack audit should have no missing efficiency fields")
    if int(summary["final_mc_efficiency_promoted_rows"]) != 18:
        raise ValueError("final correction-stack audit lost final MC efficiency promoted rows")
    if int(summary["final_mc_event_efficiency_promoted_rows"]) != 18:
        raise ValueError("final correction-stack audit lost final MC event-efficiency promoted rows")
    if int(summary["final_mc_d0_efficiency_promoted_rows"]) != 18:
        raise ValueError("final correction-stack audit lost final MC D0-efficiency promoted rows")
    if summary["signal_mc_production_identity_summary"] != rel(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY):
        raise ValueError("final correction-stack audit is not linked to the signal-MC production-identity audit")
    if int(summary["signal_mc_production_identity_audit_rows"]) != 8:
        raise ValueError("final correction-stack audit lost the eight production-identity rows")
    if int(summary["signal_mc_production_identity_large_like_rows"]) != 8:
        raise ValueError("final correction-stack audit lost the 100M-scale candidate evidence")
    if int(summary["signal_mc_production_identity_large_vs_official_mismatch_rows"]) != 4:
        raise ValueError("final correction-stack audit lost the production-identity mismatch count")
    return summary


def update_number_registry(pdf_hash: str, pages: int) -> None:
    path = NOTE_DIR / "numbers_registry.csv"
    rows = read_csv_checked(path, CSV_SCHEMAS["numbers_registry.csv"])
    deprecated_row_ids = {
        "twiki_2024_" "provisionally_official_signal_mc_rows",
    }
    rows[:] = [row for row in rows if row["id"] not in deprecated_row_ids]
    schema_summary = json.loads(REFOREST_ZDC_L1_SCHEMA_SUMMARY.read_text())
    dca_summary = json.loads(LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY.read_text())
    emd_summary = json.loads(EMD_PILEUP_READINESS_SUMMARY.read_text())
    paper_systematic_targets = json.loads(PAPER_SYSTEMATIC_TARGET_SUMMARY.read_text())
    track_multiplicity_summary = json.loads(LOCAL_PTHAT0_TRACK_MULTIPLICITY_SUMMARY.read_text())
    dca_prompt_fit_summary = json.loads(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY.read_text())
    topology_dca_prompt_fit_summary = json.loads(
        LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY.read_text()
    )
    prompt_fraction_dca_promotion_gate = json.loads(
        PROMPT_FRACTION_DCA_PROMOTION_GATE_SUMMARY.read_text()
    )
    final_dls3d_prompt_fraction_validation = json.loads(
        FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_SUMMARY.read_text()
    )
    raw_yield_promotion_gate = json.loads(RAW_YIELD_PROMOTION_GATE_SUMMARY.read_text())
    raw_yield_diagnostic_validation = json.loads(RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY.read_text())
    local_d0_skim_topology_raw_yield = json.loads(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY.read_text()
    )
    local_d0_skim_topology_raw_yield_systematic_scan = json.loads(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY.read_text()
    )
    local_d0_skim_topology_raw_yield_systematic_envelope = json.loads(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY.read_text()
    )
    local_pthat0_final_stack_eff_proxy = json.loads(
        LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_SUMMARY.read_text()
    )
    efficiency_promotion_gate = json.loads(EFFICIENCY_PROMOTION_GATE_SUMMARY.read_text())
    final_mc_efficiency_systematic = json.loads(FINAL_MC_EFFICIENCY_SYSTEMATIC_SUMMARY.read_text())
    figure005_trigger_readiness = json.loads(FIGURE005_TRIGGER_READINESS_SUMMARY.read_text())
    figure005_denominator_source = json.loads(FIGURE005_DENOMINATOR_SOURCE_SUMMARY.read_text())
    figure005_denominator_event = json.loads(FIGURE005_DENOMINATOR_EVENT_SUMMARY.read_text())
    figure005_trigger_lumi_promotion_gate = json.loads(
        FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY.read_text()
    )
    lumi_prescale_source_probe = json.loads(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY.read_text())
    remote_bril_good_zdc_lumi = json.loads(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY.read_text())
    pthat_generic_compatibility = json.loads(PTHAT_GENERIC_COMPATIBILITY_SUMMARY.read_text())
    signal_mc_manifest_decision = json.loads(SIGNAL_MC_MANIFEST_DECISION_SUMMARY.read_text())
    signal_mc_production_identity = json.loads(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY.read_text())
    signal_mc_denominator_readiness = json.loads(SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY.read_text())
    twiki_2024_official_mc_manifest = json.loads(
        TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY.read_text()
    )
    vanderbilt_source_access = json.loads(VANDERBILT_SOURCE_ACCESS_SUMMARY.read_text())
    final_hf_threshold_systematic = json.loads(
        FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY.read_text()
    )

    def update_row(row_id: str, *, value: object | None = None, caveat: str | None = None) -> None:
        for row in rows:
            if row["id"] == row_id:
                if value is not None:
                    row["value"] = str(value)
                if caveat is not None:
                    row["caveat"] = caveat
                return
        raise ValueError(f"numbers_registry.csv is missing {row_id}")

    def ensure_row(
        row_id: str,
        *,
        value: object,
        unit: str,
        source_artifact: str,
        evidence_status: str,
        use_in_draft: str,
        caveat: str,
        uncertainty: str = "",
    ) -> None:
        for row in rows:
            if row["id"] == row_id:
                row.update(
                    {
                        "value": str(value),
                        "uncertainty": uncertainty,
                        "unit": unit,
                        "source_artifact": source_artifact,
                        "evidence_status": evidence_status,
                        "use_in_draft": use_in_draft,
                        "caveat": caveat,
                    }
                )
                return
        rows.append(
            {
                "id": row_id,
                "value": str(value),
                "uncertainty": uncertainty,
                "unit": unit,
                "source_artifact": source_artifact,
                "evidence_status": evidence_status,
                "use_in_draft": use_in_draft,
                "caveat": caveat,
            }
        )

    ensure_row(
        "hf_threshold_scan_unique_thresholds",
        value=9,
        unit="thresholds",
        source_artifact=rel(HF_THRESHOLD_SCAN_COVERAGE_SUMMARY),
        evidence_status="raw_scan_provenance_final_sidecar_promoted",
        use_in_draft="HF threshold-scan coverage audit",
        caveat=(
            "Threshold grid is raw-scan provenance; final systematic propagation is "
            "promoted in final_hf_threshold_systematic_summary.json."
        ),
    )
    ensure_row(
        "hf_threshold_scan_hf_plus_rows",
        value=81,
        unit="rows",
        source_artifact=rel(HF_THRESHOLD_SCAN_COVERAGE_SUMMARY),
        evidence_status="raw_scan_provenance_final_sidecar_promoted",
        use_in_draft="HF threshold-scan coverage audit",
        caveat="Plus-side raw-yield scan is propagated in the final HF-threshold sidecar.",
    )
    ensure_row(
        "hf_threshold_scan_hf_minus_rows",
        value=81,
        unit="rows",
        source_artifact=rel(HF_THRESHOLD_SCAN_COVERAGE_SUMMARY),
        evidence_status="raw_scan_provenance_final_sidecar_promoted",
        use_in_draft="HF threshold-scan coverage audit",
        caveat="Mirror raw-yield scan is propagated in the final HF-threshold sidecar.",
    )
    ensure_row(
        "hf_threshold_scan_missing_or_blocked_rows",
        value=0,
        unit="rows",
        source_artifact=rel(FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY),
        evidence_status="promoted_hf_threshold_systematic_sidecar_an_total_override_covered",
        use_in_draft="HF threshold systematic sidecar",
        caveat="Supersedes the historical coverage-audit blocker under the accepted AN-total policy.",
    )
    ensure_row(
        "hf_threshold_fixed_correction_scan_rows",
        value=162,
        unit="rows",
        source_artifact=rel(HF_THRESHOLD_SCAN_COVERAGE_SUMMARY),
        evidence_status="fixed_correction_proxy_superseded_by_final_sidecar",
        use_in_draft="HF threshold fixed-correction proxy",
        caveat="Historical proxy input; promoted final treatment is final_hf_threshold_systematic_summary.json.",
    )
    ensure_row(
        "hf_threshold_fixed_correction_envelope_rows",
        value=18,
        unit="rows",
        source_artifact=rel(HF_THRESHOLD_SCAN_COVERAGE_SUMMARY),
        evidence_status="fixed_correction_proxy_superseded_by_final_sidecar",
        use_in_draft="HF threshold fixed-correction proxy",
        caveat="One envelope row per final analysis bin; superseded by the final HF-threshold systematic sidecar.",
    )
    ensure_row(
        "hf_threshold_fixed_correction_max_recommended_proxy_envelope_rel",
        value=0.30645789516982413,
        unit="relative",
        source_artifact=rel(HF_THRESHOLD_SCAN_COVERAGE_SUMMARY),
        evidence_status="fixed_correction_proxy_superseded_by_final_sidecar",
        use_in_draft="HF threshold fixed-correction proxy",
        caveat="Historical all-bin proxy maximum; nonzero-bin promoted envelope is tracked in final_hf_threshold_systematic_summary.json.",
    )
    ensure_row(
        "final_hf_threshold_systematic_scan_rows",
        value=final_hf_threshold_systematic["scan_rows"],
        unit="rows",
        source_artifact=rel(FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY),
        evidence_status=final_hf_threshold_systematic["promotion_status"],
        use_in_draft="final HF threshold systematic sidecar",
        caveat="All plus and mirror-minus threshold scan rows propagated with promoted final correction inputs.",
    )
    ensure_row(
        "final_hf_threshold_systematic_audit_rows",
        value=final_hf_threshold_systematic["audit_rows"],
        unit="bins",
        source_artifact=rel(FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY),
        evidence_status=final_hf_threshold_systematic["promotion_status"],
        use_in_draft="final HF threshold systematic sidecar",
        caveat="One audit row per final analysis bin.",
    )
    ensure_row(
        "final_hf_threshold_systematic_covered_nonzero_bins",
        value=final_hf_threshold_systematic["covered_nonzero_final_bins"],
        unit="bins",
        source_artifact=rel(FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY),
        evidence_status=final_hf_threshold_systematic["promotion_status"],
        use_in_draft="final HF threshold systematic sidecar",
        caveat="All nonzero final bins are covered by the accepted AN-total systematic override.",
    )
    ensure_row(
        "final_hf_threshold_systematic_zero_central_sparse_bins",
        value=final_hf_threshold_systematic["zero_central_sparse_bins"],
        unit="bins",
        source_artifact=rel(FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY),
        evidence_status=final_hf_threshold_systematic["promotion_status"],
        use_in_draft="final HF threshold systematic sidecar",
        caveat="Zero-central bins are retained as sparse-bin diagnostics, not relative HF-threshold uncertainties.",
    )
    ensure_row(
        "final_hf_threshold_systematic_max_nonzero_envelope_rel",
        value=final_hf_threshold_systematic["max_nonzero_threshold_envelope_rel"],
        unit="relative",
        source_artifact=rel(FINAL_HF_THRESHOLD_SYSTEMATIC_SUMMARY),
        evidence_status=final_hf_threshold_systematic["promotion_status"],
        use_in_draft="final HF threshold systematic sidecar",
        caveat="Largest nonzero threshold envelope; no extra calculator uncertainty is added.",
    )
    ensure_row(
        "vanderbilt_source_access_selected_sources",
        value=vanderbilt_source_access["selected_source_candidates"],
        unit="source members",
        source_artifact=rel(VANDERBILT_SOURCE_ACCESS_SUMMARY),
        evidence_status="source_access_verified_not_canonical_skim_produced",
        use_in_draft="source-access readiness",
        caveat="Selected 20260212Forest source members only; data-canonical production is active but no merged canonical skim is promoted.",
    )
    ensure_row(
        "vanderbilt_source_access_root_files",
        value=vanderbilt_source_access["root_file_manifest_rows"],
        unit="ROOT files",
        source_artifact=rel(VANDERBILT_SOURCE_ACCESS_ROOT_MANIFEST),
        evidence_status="source_access_verified_not_canonical_skim_produced",
        use_in_draft="source-access readiness",
        caveat="Remote XRootD listing evidence only; data-canonical production is tracked separately and no merged skim is promoted.",
    )
    ensure_row(
        "vanderbilt_source_access_root_schema_opened_rows",
        value=vanderbilt_source_access["root_schema_probe_opened_non_zombie_rows"],
        unit="representative files",
        source_artifact=rel(VANDERBILT_SOURCE_ACCESS_ROOT_SCHEMA_PROBE_SUMMARY),
        evidence_status="representative_root_schema_probe_not_canonical_skim",
        use_in_draft="source-access readiness",
        caveat="One representative ROOT file per HIForward opened successfully; full canonical skim promotion remains blocked.",
    )
    ensure_row(
        "vanderbilt_data_canonical_validated_chunks",
        value=422,
        unit="chunks",
        source_artifact=(
            "master_agent/forest_to_skim_run_2026-06-20_data_canonical_campaign/"
            "output_skim_manifest.yaml"
        ),
        evidence_status="validated_unpromoted_production_waves_000_002",
        use_in_draft="forest-to-skim campaign status",
        caveat=(
            "Validated unpromoted coverage from chunk_00000, chunk_00003, and waves 000-002; "
            "full 25544-file production, merge validation, and reviewer promotion remain blocked."
        ),
    )
    ensure_row(
        "vanderbilt_data_canonical_wave003_submitted_chunks",
        value=500,
        unit="chunks",
        source_artifact=(
            "master_agent/forest_to_skim_run_2026-06-20_data_canonical_campaign/"
            "output_skim_manifest.yaml"
        ),
        evidence_status="submitted_not_harvested_not_promoted",
        use_in_draft="forest-to-skim campaign status",
        caveat=(
            "Wave 003 covers chunk_00422 through chunk_00921 as cluster 8904174; "
            "it is not counted as validated coverage until complete result JSONLs and Condor logs are harvested."
        ),
    )
    ensure_row(
        "vanderbilt_data_canonical_wave003_partial_harvested_chunks",
        value=406,
        unit="chunks",
        source_artifact=(
            "master_agent/forest_to_skim_run_2026-06-20_data_canonical_campaign/"
            "sidecars/wave_003_partial_summary.json"
        ),
        evidence_status="partial_harvest_clean_not_promoted",
        use_in_draft="forest-to-skim campaign status",
        caveat=(
            "Wave 003 cluster 8904174 has a clean partial harvest only; full-wave harvest, "
            "merge validation, and reviewer promotion remain blocked."
        ),
    )
    ensure_row(
        "vanderbilt_data_canonical_wave003_partial_harvested_events",
        value=30568063,
        unit="events",
        source_artifact=(
            "master_agent/forest_to_skim_run_2026-06-20_data_canonical_campaign/"
            "sidecars/wave_003_partial_summary.json"
        ),
        evidence_status="partial_harvest_clean_not_promoted",
        use_in_draft="forest-to-skim campaign status",
        caveat="Preserved event count across the 406/500 clean wave-003 partial-harvest chunks only.",
    )
    ensure_row(
        "vanderbilt_data_canonical_wave003_partial_harvested_candidates",
        value=1877541766,
        unit="D0 candidates",
        source_artifact=(
            "master_agent/forest_to_skim_run_2026-06-20_data_canonical_campaign/"
            "sidecars/wave_003_partial_summary.json"
        ),
        evidence_status="partial_harvest_clean_not_promoted",
        use_in_draft="forest-to-skim campaign status",
        caveat="Preserved D0-candidate count across the 406/500 clean wave-003 partial-harvest chunks only.",
    )

    update_row(
        "reforest_zdc_l1_schema_branch_rows",
        value=schema_summary["branch_audit_rows"],
        caveat=(
            "Schema availability only; selected-seed values exist separately, while denominator, "
            "luminosity, prescale, and firmware products remain unpromoted"
        ),
    )
    update_row("reforest_zdc_l1_seed_rows", value=schema_summary["seed_audit_rows"])
    update_row("reforest_zdc_l1_unique_seed_runs", value=schema_summary["unique_seed_runs"])
    update_row("reforest_zdc_l1_run375002_seed_events", value=schema_summary["run375002_seed_events"])
    complete_groups = sum(
        1
        for counts in schema_summary["schema_group_coverage"].values()
        if int(counts["present"]) == int(counts["required"])
    )
    total_groups = len(schema_summary["schema_group_coverage"])
    update_row(
        "reforest_zdc_l1_schema_groups_complete",
        value=f"{complete_groups}/{total_groups}",
        caveat=(
            "All targeted schema groups present; selected-seed values are tracked separately, "
            "but denominator-level trigger/luminosity products remain blocked"
        ),
    )
    update_row("raw_yield_promotion_gate_rows", value=raw_yield_promotion_gate["gate_rows"])
    update_row(
        "raw_yield_promotion_partial_or_diagnostic_rows",
        value=raw_yield_promotion_gate["partial_or_diagnostic_gate_rows"],
    )
    update_row(
        "raw_yield_promotion_blocked_rows",
        value=raw_yield_promotion_gate["blocked_promotion_gate_rows"],
    )
    update_row(
        "raw_yield_promotion_promoted_final_rows",
        value=raw_yield_promotion_gate["promoted_final_raw_yield_rows"],
    )
    update_row(
        "raw_yield_promotion_workspace_ready_rows",
        value=raw_yield_promotion_gate["workspace_ready_rows"],
    )
    update_row(
        "raw_yield_promotion_correction_stack_missing_fields",
        value=raw_yield_promotion_gate["correction_stack_raw_yield_missing_fields"],
    )
    raw_validation_source = rel(RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY)
    raw_validation_caveat = (
        "Reduced-table SciPy/fallback-template validation sidecar only; not final RooFit "
        "pull/toy/bootstrap or systematic-refit evidence"
    )
    ensure_row(
        "raw_yield_diagnostic_validation_rows",
        value=raw_yield_diagnostic_validation["validation_rows"],
        unit="bins",
        source_artifact=raw_validation_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=raw_validation_caveat,
    )
    ensure_row(
        "raw_yield_diagnostic_validation_toy_trials_requested_total",
        value=raw_yield_diagnostic_validation["toy_trials_requested_total"],
        unit="pseudoexperiments",
        source_artifact=raw_validation_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=raw_validation_caveat,
    )
    ensure_row(
        "raw_yield_diagnostic_validation_toy_trials_converged_total",
        value=raw_yield_diagnostic_validation["toy_trials_converged_total"],
        unit="pseudoexperiments",
        source_artifact=raw_validation_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=raw_validation_caveat,
    )
    ensure_row(
        "raw_yield_diagnostic_validation_rows_model_spread_gt_stat_unc",
        value=raw_yield_diagnostic_validation["rows_model_spread_gt_stat_unc"],
        unit="bins",
        source_artifact=raw_validation_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=raw_validation_caveat,
    )
    ensure_row(
        "raw_yield_diagnostic_validation_max_model_spread_over_stat_unc",
        value=raw_yield_diagnostic_validation["max_model_spread_over_stat_unc"],
        unit="ratio",
        source_artifact=raw_validation_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=raw_validation_caveat,
    )
    ensure_row(
        "raw_yield_diagnostic_validation_median_toy_width_over_stat_unc",
        value=raw_yield_diagnostic_validation["median_toy_yield_std_over_nominal_unc"],
        unit="ratio",
        source_artifact=raw_validation_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=raw_validation_caveat,
    )
    local_topology_source = rel(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY)
    local_topology_caveat = (
        "Local D0-skim topology-binned SciPy/fallback-template diagnostic only; "
        "not a final RooFit workspace or promoted raw-yield table"
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_bin_rows",
        value=local_d0_skim_topology_raw_yield["bin_rows"],
        unit="bins",
        source_artifact=local_topology_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=local_topology_caveat,
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_converged_rows",
        value=local_d0_skim_topology_raw_yield["converged_rows"],
        unit="bins",
        source_artifact=local_topology_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=local_topology_caveat,
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_too_sparse_fit_rows",
        value=local_d0_skim_topology_raw_yield["too_sparse_fit_rows"],
        unit="bins",
        source_artifact=local_topology_source,
        evidence_status="diagnostic_only_not_final_raw_yield",
        use_in_draft="yes",
        caveat=local_topology_caveat,
    )
    local_systematic_scan_source = rel(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY)
    local_systematic_scan_caveat = (
        "Local D0-skim topology-binned SciPy/fallback-template variation scan only; "
        "not a final RooFit systematic-refit suite or promoted uncertainty table"
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_systematic_scan_variation_rows",
        value=local_d0_skim_topology_raw_yield_systematic_scan["variation_rows"],
        unit="variation rows",
        source_artifact=local_systematic_scan_source,
        evidence_status="diagnostic_only_not_final_raw_yield_systematic",
        use_in_draft="yes",
        caveat=local_systematic_scan_caveat,
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_systematic_scan_converged_rows",
        value=local_d0_skim_topology_raw_yield_systematic_scan["converged_variation_rows"],
        unit="variation rows",
        source_artifact=local_systematic_scan_source,
        evidence_status="diagnostic_only_not_final_raw_yield_systematic",
        use_in_draft="yes",
        caveat=local_systematic_scan_caveat,
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_systematic_scan_large_shift_rows",
        value=local_d0_skim_topology_raw_yield_systematic_scan["large_relative_shift_rows"],
        unit="variation rows",
        source_artifact=local_systematic_scan_source,
        evidence_status="diagnostic_only_not_final_raw_yield_systematic",
        use_in_draft="yes",
        caveat=local_systematic_scan_caveat,
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_systematic_scan_max_abs_relative_shift",
        value=local_d0_skim_topology_raw_yield_systematic_scan[
            "max_abs_relative_shift_non_nominal"
        ],
        unit="fraction",
        source_artifact=local_systematic_scan_source,
        evidence_status="diagnostic_only_not_final_raw_yield_systematic",
        use_in_draft="yes",
        caveat=local_systematic_scan_caveat,
    )
    local_systematic_envelope_source = rel(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY
    )
    local_systematic_envelope_caveat = (
        "Per-bin envelope derived from the local D0-skim SciPy/fallback-template variation scan; "
        "not a final RooFit systematic uncertainty table or promoted correction-stack input"
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_systematic_envelope_rows",
        value=local_d0_skim_topology_raw_yield_systematic_envelope["bin_rows"],
        unit="bins",
        source_artifact=local_systematic_envelope_source,
        evidence_status="diagnostic_only_not_final_raw_yield_systematic",
        use_in_draft="yes",
        caveat=local_systematic_envelope_caveat,
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_systematic_envelope_large_relative_rows",
        value=local_d0_skim_topology_raw_yield_systematic_envelope[
            "large_relative_envelope_rows"
        ],
        unit="bins",
        source_artifact=local_systematic_envelope_source,
        evidence_status="diagnostic_only_not_final_raw_yield_systematic",
        use_in_draft="yes",
        caveat=local_systematic_envelope_caveat,
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_systematic_envelope_max_abs_relative",
        value=local_d0_skim_topology_raw_yield_systematic_envelope[
            "max_abs_relative_delta"
        ],
        unit="fraction",
        source_artifact=local_systematic_envelope_source,
        evidence_status="diagnostic_only_not_final_raw_yield_systematic",
        use_in_draft="yes",
        caveat=local_systematic_envelope_caveat,
    )
    ensure_row(
        "local_d0_skim_topology_raw_yield_systematic_envelope_rows_shift_gt_two_stat",
        value=local_d0_skim_topology_raw_yield_systematic_envelope[
            "rows_shift_gt_two_nominal_stat_unc"
        ],
        unit="bins",
        source_artifact=local_systematic_envelope_source,
        evidence_status="diagnostic_only_not_final_raw_yield_systematic",
        use_in_draft="yes",
        caveat=local_systematic_envelope_caveat,
    )
    update_row("efficiency_promotion_gate_rows", value=efficiency_promotion_gate["gate_rows"])
    update_row(
        "efficiency_promotion_partial_or_diagnostic_rows",
        value=efficiency_promotion_gate["partial_or_diagnostic_gate_rows"],
    )
    update_row(
        "efficiency_promotion_blocked_rows",
        value=efficiency_promotion_gate["blocked_promotion_gate_rows"],
    )
    update_row(
        "efficiency_promotion_promoted_final_rows",
        value=efficiency_promotion_gate["promoted_final_efficiency_rows"],
    )
    update_row(
        "efficiency_promotion_event_ready_bins",
        value=efficiency_promotion_gate["event_efficiency_ready_bins"],
    )
    update_row(
        "efficiency_promotion_d0_ready_bins",
        value=efficiency_promotion_gate["d0_efficiency_ready_bins"],
    )
    update_row(
        "efficiency_promotion_total_missing_fields",
        value=efficiency_promotion_gate["total_efficiency_missing_fields"],
    )
    mc_eff_syst_source = rel(FINAL_MC_EFFICIENCY_SYSTEMATIC_SUMMARY)
    mc_eff_syst_caveat = (
        "Official Twiki 2024 MC nominal-vs-contract-alt closure sidecar; "
        "existing AN-total plus raw-yield model systematic is retained as the baseline, "
        "and only uncovered bins are raised to the MC-efficiency closure envelope."
    )
    ensure_row(
        "final_mc_efficiency_systematic_rows",
        value=final_mc_efficiency_systematic["final_bins"],
        unit="bins",
        source_artifact=mc_eff_syst_source,
        evidence_status="promoted_mc_efficiency_closure_reweighting_envelope",
        use_in_draft="yes",
        caveat=mc_eff_syst_caveat,
    )
    ensure_row(
        "final_mc_efficiency_systematic_covered_bins",
        value=final_mc_efficiency_systematic["bins_covered_by_existing_systematic"],
        unit="bins",
        source_artifact=mc_eff_syst_source,
        evidence_status="promoted_mc_efficiency_closure_reweighting_envelope",
        use_in_draft="yes",
        caveat=mc_eff_syst_caveat,
    )
    ensure_row(
        "final_mc_efficiency_systematic_envelope_bins",
        value=final_mc_efficiency_systematic[
            "bins_raised_to_mc_efficiency_closure_envelope"
        ],
        unit="bins",
        source_artifact=mc_eff_syst_source,
        evidence_status="promoted_mc_efficiency_closure_reweighting_envelope",
        use_in_draft="yes",
        caveat=mc_eff_syst_caveat,
    )
    ensure_row(
        "final_mc_efficiency_systematic_max_contract_alt_shift_rel",
        value=final_mc_efficiency_systematic["max_contract_alt_abs_shift_rel"],
        unit="fraction",
        source_artifact=mc_eff_syst_source,
        evidence_status="promoted_mc_efficiency_closure_reweighting_envelope",
        use_in_draft="yes",
        caveat=mc_eff_syst_caveat,
    )
    ensure_row(
        "final_mc_efficiency_systematic_max_contract_alt_over_baseline",
        value=final_mc_efficiency_systematic["max_contract_alt_over_existing_systematic"],
        unit="ratio",
        source_artifact=mc_eff_syst_source,
        evidence_status="promoted_mc_efficiency_closure_reweighting_envelope",
        use_in_draft="yes",
        caveat=mc_eff_syst_caveat,
    )
    ensure_row(
        "final_mc_efficiency_systematic_remaining_blockers",
        value=len(final_mc_efficiency_systematic["remaining_blockers"]),
        unit="blockers",
        source_artifact=mc_eff_syst_source,
        evidence_status="promoted_mc_efficiency_closure_reweighting_envelope",
        use_in_draft="yes",
        caveat=mc_eff_syst_caveat,
    )
    final_stack_eff_proxy_source = rel(LOCAL_PTHAT0_FINAL_STACK_EFF_PROXY_SUMMARY)
    final_stack_eff_proxy_caveat = (
        "Final-stack-shaped local pThat0 proxy only; signed-y bins reuse abs(y) source rows, "
        "and no event-efficiency or D0-efficiency values are promoted to the correction stack"
    )
    ensure_row(
        "local_pthat0_final_stack_efficiency_proxy_rows",
        value=local_pthat0_final_stack_eff_proxy["bin_rows"],
        unit="bins",
        source_artifact=final_stack_eff_proxy_source,
        evidence_status="diagnostic_only_not_final_efficiency",
        use_in_draft="yes",
        caveat=final_stack_eff_proxy_caveat,
    )
    ensure_row(
        "local_pthat0_final_stack_efficiency_proxy_event_eff_min",
        value=local_pthat0_final_stack_eff_proxy["event_efficiency_min"],
        unit="fraction",
        source_artifact=final_stack_eff_proxy_source,
        evidence_status="diagnostic_only_not_final_efficiency",
        use_in_draft="yes",
        caveat=final_stack_eff_proxy_caveat,
    )
    ensure_row(
        "local_pthat0_final_stack_efficiency_proxy_d0_eff_min",
        value=local_pthat0_final_stack_eff_proxy["d0_efficiency_conditional_min"],
        unit="fraction",
        source_artifact=final_stack_eff_proxy_source,
        evidence_status="diagnostic_only_not_final_efficiency",
        use_in_draft="yes",
        caveat=final_stack_eff_proxy_caveat,
    )
    ensure_row(
        "local_pthat0_final_stack_efficiency_proxy_signed_y_reuse_abs_y",
        value=local_pthat0_final_stack_eff_proxy["signed_y_bins_reuse_abs_y_proxy"],
        unit="boolean",
        source_artifact=final_stack_eff_proxy_source,
        evidence_status="diagnostic_only_not_final_efficiency",
        use_in_draft="yes",
        caveat=final_stack_eff_proxy_caveat,
    )
    update_row("local_pthat0_dca_template_summary_rows", value=dca_summary["summary_rows"])
    update_row("local_pthat0_dca_template_histogram_rows", value=dca_summary["histogram_rows"])
    update_row(
        "local_pthat0_dca_template_branch_files",
        value=(
            f"{dca_summary['branch_coverage_files_with_all_dca_branches']}/"
            f"{dca_summary['branch_coverage_files']}"
        ),
    )
    update_row(
        "local_pthat0_dca_template_data_candidates",
        value=dca_summary["data_selected_candidates_total"],
    )
    update_row(
        "local_pthat0_dca_template_prompt_candidates",
        value=dca_summary["mc_truth_prompt_template_candidates"],
    )
    update_row(
        "local_pthat0_dca_template_feeddown_candidates",
        value=dca_summary["mc_truth_feeddown_template_candidates"],
    )
    update_row("local_pthat0_dca_prompt_fit_rows", value=dca_prompt_fit_summary["fit_rows"])
    update_row(
        "local_pthat0_dca_prompt_fit_data_candidates",
        value=dca_prompt_fit_summary["data_candidates_total"],
    )
    update_row(
        "local_pthat0_dca_prompt_fit_weighted_prompt_fraction",
        value=dca_prompt_fit_summary["weighted_fitted_prompt_fraction"],
    )
    update_row(
        "local_pthat0_dca_prompt_fit_sparse_or_poor_rows",
        value=dca_prompt_fit_summary["sparse_or_poor_fit_rows"],
    )
    update_row(
        "local_pthat0_dca_prompt_fit_max_chi2_like_per_ndf",
        value=dca_prompt_fit_summary["max_chi2_like_per_ndf"],
    )
    topology_dca_prompt_fit_source = rel(LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY)
    topology_dca_prompt_fit_caveat = (
        "Local final-bin topology Dip3D proxy fit only; not sideband-subtracted, "
        "not pThat-stitched or reweighted, and not promoted as a prompt-fraction correction"
    )
    ensure_row(
        "local_topology_dca_prompt_fit_rows",
        value=topology_dca_prompt_fit_summary["fit_rows"],
        unit="bins",
        source_artifact=topology_dca_prompt_fit_source,
        evidence_status="diagnostic_only_not_final_prompt_fraction",
        use_in_draft="yes",
        caveat=topology_dca_prompt_fit_caveat,
    )
    ensure_row(
        "local_topology_dca_prompt_fit_diagnostic_available_rows",
        value=topology_dca_prompt_fit_summary["diagnostic_fit_available_rows"],
        unit="bins",
        source_artifact=topology_dca_prompt_fit_source,
        evidence_status="diagnostic_only_not_final_prompt_fraction",
        use_in_draft="yes",
        caveat=topology_dca_prompt_fit_caveat,
    )
    ensure_row(
        "local_topology_dca_prompt_fit_sparse_or_poor_rows",
        value=topology_dca_prompt_fit_summary["sparse_or_poor_fit_rows"],
        unit="bins",
        source_artifact=topology_dca_prompt_fit_source,
        evidence_status="diagnostic_only_not_final_prompt_fraction",
        use_in_draft="yes",
        caveat=topology_dca_prompt_fit_caveat,
    )
    ensure_row(
        "local_topology_dca_prompt_fit_data_candidates",
        value=topology_dca_prompt_fit_summary["data_candidates_total"],
        unit="candidates",
        source_artifact=topology_dca_prompt_fit_source,
        evidence_status="diagnostic_only_not_final_prompt_fraction",
        use_in_draft="yes",
        caveat=topology_dca_prompt_fit_caveat,
    )
    ensure_row(
        "local_topology_dca_prompt_fit_weighted_prompt_fraction",
        value=topology_dca_prompt_fit_summary["weighted_fitted_prompt_fraction"],
        unit="fraction",
        source_artifact=topology_dca_prompt_fit_source,
        evidence_status="diagnostic_only_not_final_prompt_fraction",
        use_in_draft="yes",
        caveat=topology_dca_prompt_fit_caveat,
    )
    update_row(
        "prompt_fraction_dca_promotion_gate_rows",
        value=prompt_fraction_dca_promotion_gate["gate_rows"],
    )
    update_row(
        "prompt_fraction_dca_promotion_partial_or_diagnostic_rows",
        value=prompt_fraction_dca_promotion_gate["partial_or_diagnostic_gate_rows"],
    )
    update_row(
        "prompt_fraction_dca_promotion_blocked_rows",
        value=prompt_fraction_dca_promotion_gate["blocked_promotion_gate_rows"],
    )
    update_row(
        "prompt_fraction_dca_promotion_promoted_final_inputs",
        value=prompt_fraction_dca_promotion_gate["promoted_final_input_rows"],
    )
    update_row(
        "prompt_fraction_dca_promotion_proxy_fit_sparse_or_poor_rows",
        value=prompt_fraction_dca_promotion_gate["proxy_fit_sparse_or_poor_rows"],
    )
    update_row(
        "prompt_fraction_dca_promotion_max_chi2_like_per_ndf",
        value=prompt_fraction_dca_promotion_gate["proxy_fit_max_chi2_like_per_ndf"],
    )
    final_dls3d_prompt_source = rel(FINAL_DLS3D_PROMPT_FRACTION_VALIDATION_SUMMARY)
    final_dls3d_prompt_caveat = (
        "Final DLS3D validation closes the strict-input prompt-fraction gate under the "
        "accepted sparse-bin/profile-envelope policy; high-statistics alternate-DCA closure "
        "is retained as an optional reviewer follow-up."
    )
    ensure_row(
        "final_dls3d_prompt_fraction_validation_bin_rows",
        value=final_dls3d_prompt_fraction_validation["bin_audit_rows"],
        unit="bins",
        source_artifact=final_dls3d_prompt_source,
        evidence_status=final_dls3d_prompt_fraction_validation["status"],
        use_in_draft="yes",
        caveat=final_dls3d_prompt_caveat,
    )
    ensure_row(
        "final_dls3d_prompt_fraction_validation_promoted_rows",
        value=final_dls3d_prompt_fraction_validation["promoted_rows"],
        unit="bins",
        source_artifact=final_dls3d_prompt_source,
        evidence_status=final_dls3d_prompt_fraction_validation["status"],
        use_in_draft="yes",
        caveat=final_dls3d_prompt_caveat,
    )
    ensure_row(
        "final_dls3d_prompt_fraction_validation_remaining_blockers",
        value=len(final_dls3d_prompt_fraction_validation["remaining_blockers"]),
        unit="blockers",
        source_artifact=final_dls3d_prompt_source,
        evidence_status=final_dls3d_prompt_fraction_validation["status"],
        use_in_draft="yes",
        caveat="Zero blockers remain for the accepted strict-input DLS3D prompt-fraction path.",
    )
    ensure_row(
        "final_dls3d_prompt_fraction_validation_template_chunks",
        value=final_dls3d_prompt_fraction_validation["template_source_chunk_roots"],
        unit="chunks",
        source_artifact=final_dls3d_prompt_source,
        evidence_status=final_dls3d_prompt_fraction_validation["status"],
        use_in_draft="yes",
        caveat="Harvested final-source DLS3D template chunks used by the validation package.",
    )
    ensure_row(
        "final_dls3d_prompt_fraction_validation_primary_fit_rows",
        value=(
            f"{final_dls3d_prompt_fraction_validation['primary_fit_rows']}/"
            f"{final_dls3d_prompt_fraction_validation['primary_rows']}"
        ),
        unit="rows",
        source_artifact=final_dls3d_prompt_source,
        evidence_status=final_dls3d_prompt_fraction_validation["status"],
        use_in_draft="yes",
        caveat="Four zero-signal rows are covered by the accepted sparse-bin policy.",
    )
    ensure_row(
        "final_dls3d_prompt_fraction_validation_strict_preflight_blocked_rows",
        value=final_dls3d_prompt_fraction_validation["strict_preflight_blocked_rows"],
        unit="rows",
        source_artifact=final_dls3d_prompt_source,
        evidence_status=final_dls3d_prompt_fraction_validation["status"],
        use_in_draft="yes",
        caveat="Strict correction input preflight has zero prompt-fraction blockers.",
    )
    update_row("emd_pileup_readiness_bin_rows", value=emd_summary["bin_rows"])
    update_row("emd_pileup_nominal_f_EMDPU", value=emd_summary["nominal_f_EMDPU"])
    update_row("emd_pileup_variation_f_EMDPU", value=emd_summary["variation_f_EMDPU"])
    update_row(
        "emd_pileup_nominal_cross_section_multiplier",
        value=emd_summary["nominal_cross_section_multiplier"],
    )
    update_row(
        "emd_pileup_variation_cross_section_multiplier",
        value=emd_summary["variation_cross_section_multiplier"],
    )
    update_row(
        "emd_pileup_relative_cross_section_shift_if_variation",
        value=emd_summary["relative_cross_section_shift_if_variation"],
    )
    update_row(
        "emd_pileup_blocked_final_derivation_rows",
        value=emd_summary["blocked_final_derivation_rows"],
    )
    paper_syst_source = rel(PAPER_SYSTEMATIC_TARGET_SUMMARY)
    paper_syst_caveat = (
        "Original-note Tables 10/11 target extraction only; useful comparison targets, "
        "not reproduced systematic quadrature or final correction-stack inputs"
    )
    ensure_row(
        "paper_systematic_target_rows",
        value=paper_systematic_targets["target_rows"],
        unit="long-format rows",
        source_artifact=paper_syst_source,
        evidence_status="paper_target_extraction_only",
        use_in_draft="yes",
        caveat=paper_syst_caveat,
    )
    ensure_row(
        "paper_systematic_target_bin_rows",
        value=paper_systematic_targets["bin_rows"],
        unit="bins",
        source_artifact=paper_syst_source,
        evidence_status="paper_target_extraction_only",
        use_in_draft="yes",
        caveat=paper_syst_caveat,
    )
    ensure_row(
        "paper_systematic_target_max_total_syst_percent",
        value=paper_systematic_targets["max_total_systematic_percent"],
        unit="percent",
        source_artifact=paper_syst_source,
        evidence_status="paper_target_extraction_only",
        use_in_draft="yes",
        caveat=paper_syst_caveat,
    )
    ensure_row(
        "paper_systematic_target_max_total_stat_percent",
        value=paper_systematic_targets["max_total_statistical_percent"],
        unit="percent",
        source_artifact=paper_syst_source,
        evidence_status="paper_target_extraction_only",
        use_in_draft="yes",
        caveat=paper_syst_caveat,
    )
    ensure_row(
        "paper_systematic_target_empu_percent",
        value=paper_systematic_targets["empu_unique_percent"][0],
        unit="percent",
        source_artifact=paper_syst_source,
        evidence_status="paper_target_extraction_only",
        use_in_draft="yes",
        caveat=paper_syst_caveat,
    )
    update_row("local_pthat0_track_multiplicity_bin_rows", value=track_multiplicity_summary["bin_rows"])
    update_row(
        "local_pthat0_track_multiplicity_histogram_rows",
        value=track_multiplicity_summary["histogram_rows"],
    )
    update_row(
        "local_pthat0_track_multiplicity_branch_files",
        value=(
            f"{track_multiplicity_summary['branch_coverage_files_with_ntrack']}/"
            f"{track_multiplicity_summary['branch_coverage_files']}"
        ),
    )
    update_row(
        "local_pthat0_track_multiplicity_data_candidates",
        value=track_multiplicity_summary["data_selected_candidates_total"],
    )
    update_row(
        "local_pthat0_track_multiplicity_mc_signal_candidates",
        value=track_multiplicity_summary["mc_signal_candidates_total"],
    )
    update_row(
        "local_pthat0_track_multiplicity_sparse_data_bins",
        value=track_multiplicity_summary["sparse_data_bin_rows"],
    )
    update_row(
        "local_pthat0_track_multiplicity_max_tvd",
        value=track_multiplicity_summary["max_total_variation_distance"],
    )
    update_row(
        "local_pthat0_track_multiplicity_combined_data_mean",
        value=track_multiplicity_summary["combined_data_ntrack_mean"],
    )
    update_row(
        "local_pthat0_track_multiplicity_combined_mc_mean",
        value=track_multiplicity_summary["combined_mc_ntrack_mean"],
    )
    update_row("figure005_trigger_readiness_rows", value=figure005_trigger_readiness["readiness_rows"])
    update_row(
        "figure005_trigger_blocked_requirement_rows",
        value=figure005_trigger_readiness["blocked_requirement_rows"],
    )
    update_row("figure005_trigger_occupancy_rows", value=figure005_trigger_readiness["occupancy_rows"])
    update_row(
        "figure005_trigger_occupancy_rows_with_selected_candidates",
        value=figure005_trigger_readiness["occupancy_rows_with_selected_candidates"],
    )
    update_row(
        "figure005_trigger_occupancy_rows_with_xorjet8_candidates",
        value=figure005_trigger_readiness["occupancy_rows_with_xorjet8_candidates"],
    )
    update_row(
        "figure005_trigger_data_tree_entries",
        value=figure005_trigger_readiness["data_tree_entries"],
    )
    update_row(
        "figure005_seed_leading_track_seed_events",
        value=figure005_trigger_readiness["seed_leading_track_seed_events"],
    )
    update_row(
        "figure005_seed_leading_track_values",
        value=figure005_trigger_readiness["seed_leading_track_values"],
    )
    update_row(
        "figure005_seed_leading_track_events_pt_ge_5",
        value=figure005_trigger_readiness["seed_leading_track_events_pt_ge_5"],
    )
    update_row(
        "figure005_seed_leading_track_events_pt_ge_8",
        value=figure005_trigger_readiness["seed_leading_track_events_pt_ge_8"],
    )
    update_row(
        "figure005_seed_leading_track_events_pt_ge_12",
        value=figure005_trigger_readiness["seed_leading_track_events_pt_ge_12"],
    )
    update_row(
        "figure005_seed_leading_track_recorded_highpt_hlt_any_fired",
        value=figure005_trigger_readiness["seed_leading_track_recorded_highpt_hlt_any_fired"],
    )
    update_row(
        "figure005_seed_leading_track_recorded_highpt_l1_any_fired",
        value=figure005_trigger_readiness["seed_leading_track_recorded_highpt_l1_any_fired"],
    )
    update_row(
        "figure005_denominator_source_zero_bias_rows",
        value=figure005_denominator_source["zero_bias_rows"],
    )
    update_row(
        "figure005_denominator_source_total_events",
        value=figure005_denominator_source["zero_bias_total_events"],
    )
    update_row(
        "figure005_denominator_source_total_files",
        value=figure005_denominator_source["zero_bias_total_files"],
    )
    update_row(
        "figure005_denominator_source_rawprime_streams_found",
        value=figure005_denominator_source["all_hi_physics_rawprime_streams_found"],
    )
    update_row(
        "figure005_denominator_source_run374970_streams",
        value=figure005_denominator_source["run374970_samples_found_for_zero_bias_rows"],
    )
    update_row(
        "figure005_denominator_event_probe_events",
        value=figure005_denominator_event["events_processed"],
    )
    update_row(
        "figure005_denominator_event_probe_trigger_paths",
        value=figure005_denominator_event["trigger_path_rows"],
    )
    update_row(
        "figure005_denominator_event_probe_zero_bias_accept_events",
        value=figure005_denominator_event["events_with_zero_bias_accept"],
    )
    update_row(
        "figure005_denominator_event_probe_zdc_accept_events",
        value=figure005_denominator_event["events_with_zdc_accept"],
    )
    update_row(
        "figure005_denominator_event_probe_jet_accept_events",
        value=figure005_denominator_event["events_with_jet_accept"],
    )
    update_row(
        "figure005_trigger_lumi_promotion_gate_rows",
        value=figure005_trigger_lumi_promotion_gate["gate_rows"],
    )
    update_row(
        "figure005_trigger_lumi_promotion_partial_or_source_rows",
        value=figure005_trigger_lumi_promotion_gate["partial_or_source_evidence_gate_rows"],
    )
    update_row(
        "figure005_trigger_lumi_promotion_blocked_rows",
        value=figure005_trigger_lumi_promotion_gate["blocked_promotion_gate_rows"],
    )
    update_row(
        "figure005_trigger_lumi_promotion_contract_unresolved_rows",
        value=figure005_trigger_lumi_promotion_gate["contract_unresolved_gate_rows"],
    )
    update_row(
        "figure005_trigger_lumi_promotion_promoted_final_inputs",
        value=figure005_trigger_lumi_promotion_gate["promoted_final_input_rows"],
    )
    update_row(
        "figure005_trigger_lumi_promotion_runnable_brilcalc_rows",
        value=figure005_trigger_lumi_promotion_gate["runnable_brilcalc_rows"],
    )
    trigger_lumi_gate_source = rel(FIGURE005_TRIGGER_LUMI_PROMOTION_GATE_SUMMARY)
    ensure_row(
        "figure005_trigger_lumi_promotion_remote_hybrid_bril_route_rows",
        value=figure005_trigger_lumi_promotion_gate["remote_hybrid_bril_route_rows"],
        unit="rows",
        source_artifact=trigger_lumi_gate_source,
        evidence_status="trigger_lumi_promotion_gate_only_not_final_inputs",
        use_in_draft="BRIL/luminosity source-probe",
        caveat=(
            "Remote hybrid route validates workspace brilws with CERN BRIL conda Frontier; "
            "not a final luminosity or prescale input."
        ),
    )
    remote_bril_source = rel(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY)
    remote_bril_caveat = (
        "Remote BRIL Good-ZDC source extraction only; final luminosity type, normtag, "
        "prescale convention, and Good-ZDC/BRIL lumisection coverage remain unresolved."
    )
    ensure_row(
        "remote_bril_good_zdc_raw_hfoc_recorded_nb",
        value=remote_bril_good_zdc_lumi["raw_hfoc_recorded_nb"],
        unit="nb^-1",
        source_artifact=remote_bril_source,
        evidence_status="remote_source_extraction_not_final_lumi_prescale",
        use_in_draft="BRIL/luminosity source-probe",
        caveat=remote_bril_caveat,
    )
    ensure_row(
        "remote_bril_good_zdc_raw_hfet_recorded_nb",
        value=remote_bril_good_zdc_lumi["raw_hfet_recorded_nb"],
        unit="nb^-1",
        source_artifact=remote_bril_source,
        evidence_status="remote_source_extraction_not_final_lumi_prescale",
        use_in_draft="BRIL/luminosity source-probe",
        caveat=remote_bril_caveat,
    )
    ensure_row(
        "remote_bril_good_zdc_raw_pltzero_recorded_nb",
        value=remote_bril_good_zdc_lumi["raw_pltzero_recorded_nb"],
        unit="nb^-1",
        source_artifact=remote_bril_source,
        evidence_status="remote_source_extraction_not_final_lumi_prescale",
        use_in_draft="BRIL/luminosity source-probe",
        caveat=remote_bril_caveat,
    )
    ensure_row(
        "remote_bril_good_zdc_raw_missing_lumisections",
        value=remote_bril_good_zdc_lumi["raw_missing_lumisections_vs_good_zdc"],
        unit="lumisections",
        source_artifact=remote_bril_source,
        evidence_status="remote_source_extraction_not_final_lumi_prescale",
        use_in_draft="BRIL/luminosity source-probe",
        caveat=remote_bril_caveat,
    )
    ensure_row(
        "remote_bril_good_zdc_normtag_reduced_nls_rows",
        value=remote_bril_good_zdc_lumi["normtag_rows_with_reduced_nls"],
        unit="rows",
        source_artifact=remote_bril_source,
        evidence_status="remote_source_extraction_not_final_lumi_prescale",
        use_in_draft="BRIL/luminosity source-probe",
        caveat=remote_bril_caveat,
    )
    update_row(
        "lumi_prescale_source_probe_check_rows",
        value=lumi_prescale_source_probe["check_rows"],
    )
    update_row(
        "lumi_prescale_source_probe_remote_dasgoclient_present",
        value=lumi_prescale_source_probe["remote_dasgoclient_present"],
    )
    update_row(
        "lumi_prescale_source_probe_remote_brilcalc_present_rows",
        value=lumi_prescale_source_probe["remote_brilcalc_present_rows"],
    )
    update_row(
        "lumi_prescale_source_probe_local_brilcalc_runnable_rows",
        value=lumi_prescale_source_probe["local_brilcalc_runnable_rows"],
        caveat="Diagnostic CLI startup only; no query-capable luminosity backend.",
    )
    update_row(
        "lumi_prescale_source_probe_local_brilcalc_query_backend_ready_rows",
        value=lumi_prescale_source_probe["local_brilcalc_query_backend_ready_rows"],
    )
    update_row(
        "lumi_prescale_source_probe_local_frontier_dialect_missing",
        value=lumi_prescale_source_probe["local_frontier_dialect_missing"],
    )
    update_row(
        "lumi_prescale_source_probe_local_sqlalchemy_version",
        value=lumi_prescale_source_probe["local_sqlalchemy_version"],
    )
    update_row(
        "lumi_prescale_source_probe_local_brilws_frontier_import_present",
        value=lumi_prescale_source_probe["local_brilws_frontier_import_present"],
    )
    update_row(
        "lumi_prescale_source_probe_local_frontier_module_present",
        value=lumi_prescale_source_probe["local_frontier_module_present"],
        caveat="Workspace diagnostic shim is present; real CMS Frontier dialect remains missing.",
    )
    update_row(
        "lumi_prescale_source_probe_local_frontier_module_is_workspace_shim",
        value=lumi_prescale_source_probe["local_frontier_module_is_workspace_shim"],
    )
    update_row(
        "lumi_prescale_source_probe_local_cx_oracle_importable",
        value=lumi_prescale_source_probe["local_cx_oracle_importable"],
        caveat="Legacy cx_Oracle imports resolve through the local python-oracledb bridge; no DB query is promoted.",
    )
    lumi_source_artifact = rel(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY)
    ensure_row(
        "lumi_prescale_source_probe_local_cx_oracle_module_is_oracledb_bridge",
        value=lumi_prescale_source_probe["local_cx_oracle_module_is_oracledb_bridge"],
        unit="flag",
        source_artifact=lumi_source_artifact,
        evidence_status="lumi_prescale_source_probe",
        use_in_draft="BRIL/luminosity source-probe",
        caveat="Compatibility bridge classification only; final luminosity still needs a validated BRIL query.",
    )
    ensure_row(
        "lumi_prescale_source_probe_local_cx_oracle_reported_version",
        value=lumi_prescale_source_probe["local_cx_oracle_reported_version"],
        unit="version",
        source_artifact=lumi_source_artifact,
        evidence_status="lumi_prescale_source_probe",
        use_in_draft="BRIL/luminosity source-probe",
        caveat="Bridge-reported legacy cx_Oracle version used to satisfy SQLAlchemy 1.3 startup checks.",
    )
    ensure_row(
        "lumi_prescale_source_probe_local_oracledb_importable",
        value=lumi_prescale_source_probe["local_oracledb_importable"],
        unit="flag",
        source_artifact=lumi_source_artifact,
        evidence_status="lumi_prescale_source_probe",
        use_in_draft="BRIL/luminosity source-probe",
        caveat="python-oracledb importability for the compatibility bridge; not a luminosity result.",
    )
    ensure_row(
        "lumi_prescale_source_probe_local_oracledb_version",
        value=lumi_prescale_source_probe["local_oracledb_version"],
        unit="version",
        source_artifact=lumi_source_artifact,
        evidence_status="lumi_prescale_source_probe",
        use_in_draft="BRIL/luminosity source-probe",
        caveat="Underlying python-oracledb package version used by the local bridge.",
    )
    ensure_row(
        "lumi_prescale_source_probe_local_sqlalchemy_cx_oracle_engine_constructible_rows",
        value=lumi_prescale_source_probe[
            "local_sqlalchemy_cx_oracle_engine_constructible_rows"
        ],
        unit="rows",
        source_artifact=lumi_source_artifact,
        evidence_status="lumi_prescale_source_probe",
        use_in_draft="BRIL/luminosity source-probe",
        caveat="SQLAlchemy engine construction only; no Oracle connection, query, luminosity, or prescale table is promoted.",
    )
    ensure_row(
        "lumi_prescale_source_probe_local_brilcalc_lumi_query_smoke_rows",
        value=lumi_prescale_source_probe["local_brilcalc_lumi_query_smoke_rows"],
        unit="rows",
        source_artifact=lumi_source_artifact,
        evidence_status="lumi_prescale_source_probe",
        use_in_draft="BRIL/luminosity source-probe",
        caveat="Bounded one-lumisection brilcalc query smoke test; diagnostic only, not a luminosity product.",
    )
    ensure_row(
        "lumi_prescale_source_probe_local_brilcalc_lumi_query_timeout_rows",
        value=lumi_prescale_source_probe["local_brilcalc_lumi_query_timeout_rows"],
        unit="rows",
        source_artifact=lumi_source_artifact,
        evidence_status="lumi_prescale_source_probe",
        use_in_draft="BRIL/luminosity source-probe",
        caveat="The smoke test reached DB connect/query stage but did not return within the bounded timeout.",
    )
    ensure_row(
        "lumi_prescale_source_probe_local_sqlalchemy_frontier_engine_constructible_rows",
        value=lumi_prescale_source_probe[
            "local_sqlalchemy_frontier_engine_constructible_rows"
        ],
        unit="rows",
        source_artifact=lumi_source_artifact,
        evidence_status="lumi_prescale_source_probe",
        use_in_draft="BRIL/luminosity source-probe",
        caveat="Real CMS Frontier dialect remains unavailable; the workspace module is diagnostic-only.",
    )
    update_row(
        "lumi_prescale_source_probe_local_pyyaml_version",
        value=lumi_prescale_source_probe["local_pyyaml_version"],
    )
    update_row(
        "lumi_prescale_source_probe_local_brilws_requires_dist_count",
        value=lumi_prescale_source_probe["local_brilws_requires_dist_count"],
    )
    update_row(
        "final_mc_pthat_generic_compatibility_rows",
        value=pthat_generic_compatibility["audit_rows"],
    )
    update_row(
        "final_mc_pthat_generic_metadata_compatible_rows",
        value=pthat_generic_compatibility["metadata_compatible_rows"],
    )
    update_row(
        "final_mc_pthat_generic_complete_event_content_rows",
        value=pthat_generic_compatibility["complete_event_content_rows"],
    )
    update_row(
        "final_mc_pthat_generic_unapproved_replacement_rows",
        value=pthat_generic_compatibility["unapproved_replacement_rows"],
    )
    update_row(
        "final_mc_pthat_generic_max_event_count_rel_delta",
        value=pthat_generic_compatibility["max_event_count_relative_delta"],
    )
    update_row(
        "signal_mc_manifest_required_slots",
        value=signal_mc_manifest_decision["required_manifest_slots"],
    )
    update_row(
        "signal_mc_manifest_approved_slots",
        value=signal_mc_manifest_decision["approved_final_manifest_slots"],
    )
    update_row(
        "signal_mc_manifest_beam_labeled_candidate_slots",
        value=signal_mc_manifest_decision["beam_labeled_candidate_slots"],
    )
    update_row(
        "signal_mc_manifest_generic_substitution_slots",
        value=signal_mc_manifest_decision["generic_substitution_candidate_slots"],
    )
    update_row(
        "signal_mc_manifest_production_identity_blocked_slots",
        value=signal_mc_manifest_decision["production_identity_blocked_slots"],
    )
    update_row(
        "signal_mc_manifest_contract_role_blocked_slots",
        value=signal_mc_manifest_decision["contract_role_blocked_slots"],
    )
    update_row(
        "signal_mc_manifest_xrootd_first_file_ok_slots",
        value=signal_mc_manifest_decision["xrootd_first_file_ok_slots"],
    )
    update_row(
        "signal_mc_production_identity_audit_rows",
        value=signal_mc_production_identity["audit_rows"],
    )
    update_row(
        "signal_mc_production_identity_large_like_rows",
        value=signal_mc_production_identity["large_production_like_candidate_rows"],
    )
    update_row(
        "signal_mc_production_identity_official_reference_rows",
        value=signal_mc_production_identity["official_filtered_reference_rows"],
    )
    update_row(
        "signal_mc_production_identity_large_vs_official_rows",
        value=signal_mc_production_identity["large_vs_official_mismatch_rows"],
    )
    update_row(
        "signal_mc_production_identity_generic_plus_identity_rows",
        value=signal_mc_production_identity["generic_plus_production_identity_rows"],
    )
    update_row(
        "signal_mc_production_identity_min_xsec_ratio",
        value=signal_mc_production_identity["min_official_to_large_D0_xsec_ratio"],
    )
    update_row(
        "signal_mc_production_identity_max_event_scale_ratio",
        value=signal_mc_production_identity["max_candidate_to_official_filtered_event_ratio"],
    )
    denominator_source = rel(SIGNAL_MC_DENOMINATOR_READINESS_SUMMARY)
    denominator_caveat = (
        "Per-slot source/content readiness only; no signal-MC slot is approved for final "
        "generated-denominator or selected-numerator production"
    )
    ensure_row(
        "signal_mc_denominator_readiness_slot_rows",
        value=signal_mc_denominator_readiness["manifest_slot_rows"],
        unit="manifest slots",
        source_artifact=denominator_source,
        evidence_status="denominator_readiness_only_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=denominator_caveat,
    )
    ensure_row(
        "signal_mc_denominator_readiness_candidate_dataset_slots",
        value=signal_mc_denominator_readiness["slots_with_candidate_dataset"],
        unit="manifest slots",
        source_artifact=denominator_source,
        evidence_status="denominator_readiness_only_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=denominator_caveat,
    )
    ensure_row(
        "signal_mc_denominator_readiness_content_evidence_slots",
        value=signal_mc_denominator_readiness["slots_with_required_content_evidence"],
        unit="manifest slots",
        source_artifact=denominator_source,
        evidence_status="denominator_readiness_only_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=denominator_caveat,
    )
    ensure_row(
        "signal_mc_denominator_readiness_xrootd_ok_slots",
        value=signal_mc_denominator_readiness["slots_with_xrootd_first_file_ok"],
        unit="manifest slots",
        source_artifact=denominator_source,
        evidence_status="denominator_readiness_only_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=denominator_caveat,
    )
    ensure_row(
        "signal_mc_denominator_readiness_final_ready_slots",
        value=signal_mc_denominator_readiness["slots_ready_for_final_denominator_production"],
        unit="manifest slots",
        source_artifact=denominator_source,
        evidence_status="denominator_readiness_only_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=denominator_caveat,
    )
    twiki_mc_source = rel(TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY)
    twiki_mc_caveat = (
        "Final official source manifest with lxplus-validated forest access; not a "
        "generated-D0 denominator, selected-numerator, or final efficiency product"
    )
    ensure_row(
        "twiki_2024_official_mc_rows",
        value=twiki_2024_official_mc_manifest["twiki_2024_official_mc_rows"],
        unit="Twiki MC rows",
        source_artifact=twiki_mc_source,
        evidence_status="twiki_2024_final_official_source_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=twiki_mc_caveat,
    )
    ensure_row(
        "twiki_2024_official_forced_d0_rows",
        value=twiki_2024_official_mc_manifest["forced_d0_signal_rows"],
        unit="source rows",
        source_artifact=twiki_mc_source,
        evidence_status="twiki_2024_final_official_source_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=twiki_mc_caveat,
    )
    ensure_row(
        "twiki_2024_final_official_signal_mc_rows",
        value=twiki_2024_official_mc_manifest["final_official_signal_mc_source_rows"],
        unit="source rows",
        source_artifact=twiki_mc_source,
        evidence_status="twiki_2024_final_official_source_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=twiki_mc_caveat,
    )
    ensure_row(
        "twiki_2024_lxplus_validated_forest_rows",
        value=twiki_2024_official_mc_manifest["lxplus_validated_forest_source_rows"],
        unit="source rows",
        source_artifact=twiki_mc_source,
        evidence_status="twiki_2024_final_official_source_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=twiki_mc_caveat,
    )
    ensure_row(
        "twiki_2024_lxplus_forest_root_files_total",
        value=twiki_2024_official_mc_manifest["lxplus_forest_root_files_total"],
        unit="ROOT files",
        source_artifact=twiki_mc_source,
        evidence_status="twiki_2024_final_official_source_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=twiki_mc_caveat,
    )
    ensure_row(
        "twiki_2024_promoted_final_efficiency_rows",
        value=twiki_2024_official_mc_manifest["promoted_final_efficiency_rows"],
        unit="efficiency rows",
        source_artifact=twiki_mc_source,
        evidence_status="twiki_2024_final_official_source_not_final_efficiency_input",
        use_in_draft="yes",
        caveat=twiki_mc_caveat,
    )
    found_pages = False
    found_hash = False
    for row in rows:
        if row["id"] == "final_pdf_pages":
            row["value"] = str(pages)
            found_pages = True
        elif row["id"] == "final_pdf_sha256":
            row["value"] = pdf_hash
            found_hash = True
    if not found_pages or not found_hash:
        raise ValueError("numbers_registry.csv is missing final_pdf_pages or final_pdf_sha256")
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_SCHEMAS["numbers_registry.csv"])
        writer.writeheader()
        writer.writerows(rows)


def render_pdf() -> None:
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    for png in RENDER_DIR.glob("page-*.png"):
        png.unlink()
    run(
        [
            "gs",
            "-q",
            "-dNOPAUSE",
            "-dBATCH",
            "-sDEVICE=png16m",
            "-r130",
            f"-o{RENDER_DIR / 'page-%02d.png'}",
            str(PDF),
        ]
    )


def make_contact_sheet() -> None:
    pages = sorted(RENDER_DIR.glob("page-*.png"))
    if not pages:
        raise ValueError("No rendered page PNGs found")
    thumb_w = 340
    pad = 24
    label_h = 26
    thumbs: list[tuple[Path, Image.Image]] = []
    for page in pages:
        image = Image.open(page).convert("RGB")
        scale = thumb_w / image.width
        thumb = image.resize((thumb_w, int(image.height * scale)))
        thumbs.append((page, thumb))

    cols = 4
    rows = math.ceil(len(thumbs) / cols)
    cell_h = max(thumb.height for _, thumb in thumbs) + label_h + pad
    sheet = Image.new("RGB", (cols * (thumb_w + pad) + pad, rows * cell_h + pad), "white")
    draw = ImageDraw.Draw(sheet)
    for index, (page, thumb) in enumerate(thumbs):
        row, col = divmod(index, cols)
        x = pad + col * (thumb_w + pad)
        y = pad + row * cell_h
        sheet.paste(thumb, (x, y + label_h))
        draw.text((x, y), page.stem, fill=(20, 30, 40))
    sheet.save(CONTACT_SHEET)


def compile_latex() -> None:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    run(
        [
            "latexmk",
            "-norc",
            "-pdf",
            "-interaction=nonstopmode",
            "-halt-on-error",
            "-synctex=1",
            f"-outdir={BUILD_DIR}",
            TEX.name,
        ],
        cwd=NOTE_DIR,
    )
    if not BUILD_PDF.exists():
        raise FileNotFoundError(BUILD_PDF)
    shutil.copy2(BUILD_PDF, PDF)


def main() -> None:
    if not TEX.exists():
        raise FileNotFoundError(TEX)
    normalization_audit = run_normalization_audit()
    emd_pileup_readiness = run_emd_pileup_readiness_audit()
    pthat_generic_compatibility = run_pthat_generic_candidate_compatibility_audit()
    pthat_audit = run_pthat_audit()
    twiki_2024_official_mc_manifest = run_twiki_2024_official_mc_manifest_audit()
    signal_mc_manifest_decision = run_signal_mc_manifest_decision_audit()
    signal_mc_production_identity = run_signal_mc_production_identity_reconciliation_audit()
    signal_mc_denominator_readiness = run_signal_mc_denominator_readiness_audit()
    trigger_lumi_audit = run_trigger_lumi_audit()
    figure005_trigger_readiness = run_figure005_trigger_map_readiness_audit()
    figure005_denominator_probe = validate_figure005_trigger_denominator_probes()
    figure010_process_label_readiness = run_figure010_process_label_readiness_audit()
    ngamma_hfminus_threshold_scan = run_ngamma_hfminus_threshold_scan()
    hf_threshold_scan_coverage = run_hf_threshold_scan_coverage_audit()
    run_period_audit = run_run_period_operational_audit()
    vanderbilt_source_access = run_vanderbilt_source_reforest_access_summary()
    reforest_zdc_l1_schema = run_reforest_zdc_l1_schema_audit()
    reforest_zdc_l1_event_values = run_reforest_zdc_l1_event_value_dashboard()
    figure005_trigger_lumi_promotion_gate = run_figure005_trigger_lumi_promotion_gate_audit()
    reforest_track_sidecar = run_reforest_track_sidecar_exact55()
    d0_skim_ntrack_sidecar = run_d0_skim_ntrack_sidecar()
    miniaod_packed_candidate_scan = run_miniaod_packed_candidate_scan_dashboard()
    miniaod_packed_candidate_rescue = run_miniaod_packed_candidate_rescue_dashboard()
    hydjet_contamination_readiness = run_hydjet_contamination_readiness_audit()
    track_multiplicity_reweighting = run_local_pthat0_track_multiplicity_reweighting_diagnostic()
    systematic_scaffold = run_systematic_uncertainty_scaffold()
    paper_systematic_targets = run_paper_systematic_uncertainty_targets()
    theory_scaffold = run_theory_prediction_scaffold()
    raw_yield_all_bin = run_raw_yield_all_bin_diagnostic()
    raw_yield_fit_quality = run_raw_yield_fit_quality_audit()
    raw_yield_diagnostic_validation = run_raw_yield_diagnostic_validation_sidecar()
    local_d0_skim_topology_raw_yield = run_local_d0_skim_topology_raw_yield_diagnostic()
    local_d0_skim_topology_raw_yield_systematic_scan = (
        run_local_d0_skim_topology_raw_yield_systematic_scan()
    )
    local_d0_skim_topology_raw_yield_systematic_envelope = (
        run_local_d0_skim_topology_raw_yield_systematic_envelope()
    )
    trigger_lumi_prescale_final_input_promotion = run_trigger_lumi_prescale_final_input_promotion()
    mc_efficiency_final_input_promotion = run_mc_efficiency_final_input_promotion()
    cross_section_preflight = run_cross_section_preflight()
    raw_yield_promotion_gate = run_raw_yield_promotion_gate_audit()
    local_pthat0_efficiency = run_local_pthat0_efficiency_diagnostic()
    local_pthat0_d0_reco = run_local_pthat0_d0_reco_efficiency_diagnostic()
    local_pthat0_final_stack_eff_proxy = run_local_pthat0_final_stack_efficiency_proxy_map()
    local_pthat0_reweighting = run_local_pthat0_reweighting_diagnostic()
    efficiency_promotion_gate = run_efficiency_promotion_gate_audit()
    final_mc_efficiency_systematic = run_final_mc_efficiency_systematic_sidecar()
    local_pthat0_prompt = run_local_pthat0_prompt_fraction_diagnostic()
    local_pthat0_dca_template = run_local_pthat0_dca_template_readiness()
    local_pthat0_dca_prompt_fit = run_local_pthat0_dca_prompt_fraction_fit_diagnostic()
    local_topology_dca_prompt_fit = run_local_topology_dca_prompt_fraction_fit_diagnostic()
    prompt_fraction_dca_promotion_gate = run_prompt_fraction_dca_promotion_gate_audit()
    final_dls3d_prompt_fraction_validation = run_final_dls3d_prompt_fraction_validation_package()
    kinematic_theory_readiness = run_kinematic_theory_readiness_audit()
    counts = validate_csvs()
    correction_stack_readiness = run_final_correction_stack_readiness_audit()
    final_hf_threshold_systematic = run_final_hf_threshold_systematic()
    final_interpretation_sidecar = run_final_interpretation_sidecar_package()
    cross_section_preflight = run_cross_section_preflight()
    final_cross_section_note_table = run_final_cross_section_note_table()
    paper_completion_audit_refresh = run_paper_completion_audit_refresh()
    compile_latex()
    reader = PdfReader(str(PDF))
    pdf_hash = sha256(PDF)
    update_number_registry(pdf_hash, len(reader.pages))
    counts = validate_csvs()
    SHA.write_text(f"{pdf_hash}  {PDF.name}\n")
    render_pdf()
    make_contact_sheet()
    meta = {
        "pdf": str(PDF.relative_to(WORKDIR)),
        "pages": len(reader.pages),
        "sha256": pdf_hash,
        "status": "compiled_and_rendered",
        "numbers_registry_rows": counts["numbers_registry.csv"],
        "paper_completion_audit_rows": counts["paper_completion_audit.csv"],
        "paper_completion_audit_hard_blockers": paper_completion_audit_refresh["hard_blockers"],
        "paper_completion_audit_promoted_or_ready_rows": paper_completion_audit_refresh[
            "promoted_or_ready_rows"
        ],
        "final_correction_stack_rows": counts["final_correction_stack_scaffold.csv"],
        "final_normalization_audit_rows": normalization_audit["audit_rows"],
        "final_normalization_bin_map_rows": normalization_audit["bin_map_rows"],
        "lumi_prescale_source_probe_check_rows": normalization_audit[
            "lumi_prescale_source_probe_check_rows"
        ],
        "lumi_prescale_source_probe_remote_brilcalc_present_rows": normalization_audit[
            "lumi_prescale_source_probe_remote_brilcalc_present_rows"
        ],
        "lumi_prescale_source_probe_local_brilcalc_runnable_rows": normalization_audit[
            "lumi_prescale_source_probe_local_brilcalc_runnable_rows"
        ],
        "lumi_prescale_source_probe_local_brilcalc_query_backend_ready_rows": normalization_audit[
            "lumi_prescale_source_probe_local_brilcalc_query_backend_ready_rows"
        ],
        "lumi_prescale_source_probe_local_brilcalc_lumi_query_smoke_rows": normalization_audit[
            "lumi_prescale_source_probe_local_brilcalc_lumi_query_smoke_rows"
        ],
        "lumi_prescale_source_probe_local_brilcalc_lumi_query_timeout_rows": normalization_audit[
            "lumi_prescale_source_probe_local_brilcalc_lumi_query_timeout_rows"
        ],
        "lumi_prescale_source_probe_local_sqlalchemy_cx_oracle_engine_constructible_rows": normalization_audit[
            "lumi_prescale_source_probe_local_sqlalchemy_cx_oracle_engine_constructible_rows"
        ],
        "lumi_prescale_source_probe_local_sqlalchemy_frontier_engine_constructible_rows": normalization_audit[
            "lumi_prescale_source_probe_local_sqlalchemy_frontier_engine_constructible_rows"
        ],
        "lumi_prescale_source_probe_local_frontier_dialect_missing": normalization_audit[
            "lumi_prescale_source_probe_local_frontier_dialect_missing"
        ],
        "lumi_prescale_source_probe_local_brilws_frontier_import_present": normalization_audit[
            "lumi_prescale_source_probe_local_brilws_frontier_import_present"
        ],
        "lumi_prescale_source_probe_local_frontier_module_present": normalization_audit[
            "lumi_prescale_source_probe_local_frontier_module_present"
        ],
        "lumi_prescale_source_probe_local_frontier_module_is_workspace_shim": normalization_audit[
            "lumi_prescale_source_probe_local_frontier_module_is_workspace_shim"
        ],
        "lumi_prescale_source_probe_local_cx_oracle_importable": normalization_audit[
            "lumi_prescale_source_probe_local_cx_oracle_importable"
        ],
        "lumi_prescale_source_probe_local_cx_oracle_module_is_oracledb_bridge": normalization_audit[
            "lumi_prescale_source_probe_local_cx_oracle_module_is_oracledb_bridge"
        ],
        "lumi_prescale_source_probe_local_cx_oracle_reported_version": normalization_audit[
            "lumi_prescale_source_probe_local_cx_oracle_reported_version"
        ],
        "lumi_prescale_source_probe_local_oracledb_importable": normalization_audit[
            "lumi_prescale_source_probe_local_oracledb_importable"
        ],
        "lumi_prescale_source_probe_local_oracledb_version": normalization_audit[
            "lumi_prescale_source_probe_local_oracledb_version"
        ],
        "lumi_prescale_source_probe_local_pyyaml_version": normalization_audit[
            "lumi_prescale_source_probe_local_pyyaml_version"
        ],
        "lumi_prescale_source_probe_local_brilws_requires_dist_count": normalization_audit[
            "lumi_prescale_source_probe_local_brilws_requires_dist_count"
        ],
        "emd_pileup_readiness_bin_rows": emd_pileup_readiness["bin_rows"],
        "emd_pileup_nominal_f_EMDPU": emd_pileup_readiness["nominal_f_EMDPU"],
        "emd_pileup_variation_f_EMDPU": emd_pileup_readiness["variation_f_EMDPU"],
        "emd_pileup_relative_cross_section_shift_if_variation": emd_pileup_readiness[
            "relative_cross_section_shift_if_variation"
        ],
        "emd_pileup_blocked_final_derivation_rows": emd_pileup_readiness[
            "blocked_final_derivation_rows"
        ],
        "final_mc_pthat_dataset_audit_rows": pthat_audit["dataset_rows"],
        "final_mc_pthat_interval_rows": pthat_audit["interval_rows"],
        "final_mc_pthat_source_reconciliation_query_rows": pthat_audit[
            "source_reconciliation_query_rows"
        ],
        "final_mc_pthat_source_reconciliation_candidate_rows": pthat_audit[
            "source_reconciliation_candidate_rows"
        ],
        "final_mc_pthat_source_reconciliation_beamA_zero_match_queries": pthat_audit[
            "source_reconciliation_beamA_zero_match_queries"
        ],
        "final_mc_pthat_source_reconciliation_generic_candidate_rows": pthat_audit[
            "source_reconciliation_generic_candidate_rows"
        ],
        "final_mc_pthat_source_reconciliation_generic_complete_event_content_rows": pthat_audit[
            "source_reconciliation_generic_complete_event_content_rows"
        ],
        "final_mc_pthat_generic_compatibility_rows": pthat_generic_compatibility["audit_rows"],
        "final_mc_pthat_generic_metadata_compatible_rows": pthat_generic_compatibility[
            "metadata_compatible_rows"
        ],
        "final_mc_pthat_generic_complete_event_content_rows": pthat_generic_compatibility[
            "complete_event_content_rows"
        ],
        "final_mc_pthat_generic_unapproved_replacement_rows": pthat_generic_compatibility[
            "unapproved_replacement_rows"
        ],
        "final_mc_pthat_generic_max_event_count_relative_delta": pthat_generic_compatibility[
            "max_event_count_relative_delta"
        ],
        "twiki_2024_official_mc_rows": twiki_2024_official_mc_manifest[
            "twiki_2024_official_mc_rows"
        ],
        "twiki_2024_official_forced_d0_rows": twiki_2024_official_mc_manifest[
            "forced_d0_signal_rows"
        ],
        "twiki_2024_final_official_signal_mc_source_rows": twiki_2024_official_mc_manifest[
            "final_official_signal_mc_source_rows"
        ],
        "twiki_2024_lxplus_validated_forest_source_rows": twiki_2024_official_mc_manifest[
            "lxplus_validated_forest_source_rows"
        ],
        "twiki_2024_lxplus_forest_root_files_total": twiki_2024_official_mc_manifest[
            "lxplus_forest_root_files_total"
        ],
        "twiki_2024_promoted_final_efficiency_rows": twiki_2024_official_mc_manifest[
            "promoted_final_efficiency_rows"
        ],
        "signal_mc_manifest_required_slots": signal_mc_manifest_decision[
            "required_manifest_slots"
        ],
        "signal_mc_manifest_approved_slots": signal_mc_manifest_decision[
            "approved_final_manifest_slots"
        ],
        "signal_mc_manifest_beam_labeled_candidate_slots": signal_mc_manifest_decision[
            "beam_labeled_candidate_slots"
        ],
        "signal_mc_manifest_generic_substitution_slots": signal_mc_manifest_decision[
            "generic_substitution_candidate_slots"
        ],
        "signal_mc_manifest_production_identity_blocked_slots": signal_mc_manifest_decision[
            "production_identity_blocked_slots"
        ],
        "signal_mc_manifest_contract_role_blocked_slots": signal_mc_manifest_decision[
            "contract_role_blocked_slots"
        ],
        "signal_mc_manifest_xrootd_first_file_ok_slots": signal_mc_manifest_decision[
            "xrootd_first_file_ok_slots"
        ],
        "signal_mc_production_identity_audit_rows": signal_mc_production_identity[
            "audit_rows"
        ],
        "signal_mc_production_identity_large_like_rows": signal_mc_production_identity[
            "large_production_like_candidate_rows"
        ],
        "signal_mc_production_identity_official_reference_rows": signal_mc_production_identity[
            "official_filtered_reference_rows"
        ],
        "signal_mc_production_identity_large_vs_official_rows": signal_mc_production_identity[
            "large_vs_official_mismatch_rows"
        ],
        "signal_mc_production_identity_generic_plus_identity_rows": signal_mc_production_identity[
            "generic_plus_production_identity_rows"
        ],
        "signal_mc_production_identity_min_xsec_ratio": signal_mc_production_identity[
            "min_official_to_large_D0_xsec_ratio"
        ],
        "signal_mc_production_identity_max_event_scale_ratio": signal_mc_production_identity[
            "max_candidate_to_official_filtered_event_ratio"
        ],
        "signal_mc_denominator_readiness_slot_rows": signal_mc_denominator_readiness[
            "manifest_slot_rows"
        ],
        "signal_mc_denominator_readiness_candidate_dataset_slots": signal_mc_denominator_readiness[
            "slots_with_candidate_dataset"
        ],
        "signal_mc_denominator_readiness_content_evidence_slots": signal_mc_denominator_readiness[
            "slots_with_required_content_evidence"
        ],
        "signal_mc_denominator_readiness_xrootd_ok_slots": signal_mc_denominator_readiness[
            "slots_with_xrootd_first_file_ok"
        ],
        "signal_mc_denominator_readiness_final_ready_slots": signal_mc_denominator_readiness[
            "slots_ready_for_final_denominator_production"
        ],
        "signal_mc_denominator_readiness_pthat0_blocked_slots": signal_mc_denominator_readiness[
            "pthat0_role_blocked_slots"
        ],
        "signal_mc_denominator_readiness_identity_blocked_slots": signal_mc_denominator_readiness[
            "production_identity_blocked_slots"
        ],
        "signal_mc_denominator_readiness_generic_blocked_slots": signal_mc_denominator_readiness[
            "generic_substitution_blocked_slots"
        ],
        "final_trigger_lumi_family_rows": trigger_lumi_audit["family_rows"],
        "final_trigger_lumi_bin_rows": trigger_lumi_audit["bin_rows"],
        "figure005_trigger_readiness_rows": figure005_trigger_readiness["readiness_rows"],
        "figure005_trigger_blocked_requirement_rows": figure005_trigger_readiness[
            "blocked_requirement_rows"
        ],
        "figure005_trigger_occupancy_rows": figure005_trigger_readiness["occupancy_rows"],
        "figure005_trigger_occupancy_rows_with_selected_candidates": figure005_trigger_readiness[
            "occupancy_rows_with_selected_candidates"
        ],
        "figure005_trigger_occupancy_rows_with_xorjet8_candidates": figure005_trigger_readiness[
            "occupancy_rows_with_xorjet8_candidates"
        ],
        "figure005_trigger_data_tree_entries": figure005_trigger_readiness[
            "data_tree_entries"
        ],
        "figure005_seed_leading_track_seed_events": figure005_trigger_readiness[
            "seed_leading_track_seed_events"
        ],
        "figure005_seed_leading_track_values": figure005_trigger_readiness[
            "seed_leading_track_values"
        ],
        "figure005_seed_leading_track_events_pt_ge_5": figure005_trigger_readiness[
            "seed_leading_track_events_pt_ge_5"
        ],
        "figure005_seed_leading_track_events_pt_ge_8": figure005_trigger_readiness[
            "seed_leading_track_events_pt_ge_8"
        ],
        "figure005_seed_leading_track_events_pt_ge_12": figure005_trigger_readiness[
            "seed_leading_track_events_pt_ge_12"
        ],
        "figure005_seed_leading_track_recorded_highpt_hlt_any_fired": figure005_trigger_readiness[
            "seed_leading_track_recorded_highpt_hlt_any_fired"
        ],
        "figure005_seed_leading_track_recorded_highpt_l1_any_fired": figure005_trigger_readiness[
            "seed_leading_track_recorded_highpt_l1_any_fired"
        ],
        "figure005_denominator_source_zero_bias_rows": figure005_denominator_probe["source"][
            "zero_bias_rows"
        ],
        "figure005_denominator_source_total_events": figure005_denominator_probe["source"][
            "zero_bias_total_events"
        ],
        "figure005_denominator_source_total_files": figure005_denominator_probe["source"][
            "zero_bias_total_files"
        ],
        "figure005_denominator_source_rawprime_streams_found": figure005_denominator_probe[
            "source"
        ]["all_hi_physics_rawprime_streams_found"],
        "figure005_denominator_source_run374970_streams": figure005_denominator_probe[
            "source"
        ]["run374970_samples_found_for_zero_bias_rows"],
        "figure005_denominator_event_probe_events": figure005_denominator_probe["event"][
            "events_processed"
        ],
        "figure005_denominator_event_probe_trigger_paths": figure005_denominator_probe[
            "event"
        ]["trigger_path_rows"],
        "figure005_denominator_event_probe_zero_bias_accept_events": figure005_denominator_probe[
            "event"
        ]["events_with_zero_bias_accept"],
        "figure005_denominator_event_probe_zdc_accept_events": figure005_denominator_probe[
            "event"
        ]["events_with_zdc_accept"],
        "figure005_denominator_event_probe_jet_accept_events": figure005_denominator_probe[
            "event"
        ]["events_with_jet_accept"],
        "figure005_trigger_lumi_promotion_gate_rows": figure005_trigger_lumi_promotion_gate[
            "gate_rows"
        ],
        "figure005_trigger_lumi_promotion_gate_partial_or_source_rows": figure005_trigger_lumi_promotion_gate[
            "partial_or_source_evidence_gate_rows"
        ],
        "figure005_trigger_lumi_promotion_gate_blocked_rows": figure005_trigger_lumi_promotion_gate[
            "blocked_promotion_gate_rows"
        ],
        "figure005_trigger_lumi_promotion_gate_promoted_rows": figure005_trigger_lumi_promotion_gate[
            "promoted_final_input_rows"
        ],
        "figure005_trigger_lumi_promotion_gate_runnable_brilcalc_rows": figure005_trigger_lumi_promotion_gate[
            "runnable_brilcalc_rows"
        ],
        "figure005_trigger_lumi_promotion_gate_remote_hybrid_bril_route_rows": figure005_trigger_lumi_promotion_gate[
            "remote_hybrid_bril_route_rows"
        ],
        "figure005_trigger_lumi_promotion_gate_remote_bril_raw_hfoc_recorded_nb": figure005_trigger_lumi_promotion_gate[
            "remote_bril_raw_hfoc_recorded_nb"
        ],
        "figure005_trigger_lumi_promotion_gate_remote_bril_raw_hfet_recorded_nb": figure005_trigger_lumi_promotion_gate[
            "remote_bril_raw_hfet_recorded_nb"
        ],
        "figure005_trigger_lumi_promotion_gate_remote_bril_raw_pltzero_recorded_nb": figure005_trigger_lumi_promotion_gate[
            "remote_bril_raw_pltzero_recorded_nb"
        ],
        "figure005_trigger_lumi_promotion_gate_remote_bril_missing_lumisections": figure005_trigger_lumi_promotion_gate[
            "remote_bril_raw_missing_lumisections_vs_good_zdc"
        ],
        "figure010_process_label_audit_rows": figure010_process_label_readiness["audit_rows"],
        "figure010_process_label_histogram_rows": figure010_process_label_readiness[
            "histogram_rows"
        ],
        "figure010_process_label_sample_rows": figure010_process_label_readiness[
            "sample_rows"
        ],
        "figure010_process_label_tree_entries": figure010_process_label_readiness[
            "tree_entries_total"
        ],
        "figure010_process_label_direct_rows": figure010_process_label_readiness[
            "figure010_direct_candidate_rows"
        ],
        "figure010_process_label_resolved_rows": figure010_process_label_readiness[
            "figure010_resolved_candidate_rows"
        ],
        "figure010_process_label_samples_with_resolved": figure010_process_label_readiness[
            "samples_with_nonzero_resolved_candidates"
        ],
        "ngamma_hfminus_threshold_scan_rows": ngamma_hfminus_threshold_scan["scan_rows"],
        "ngamma_hfminus_threshold_mass_histogram_rows": ngamma_hfminus_threshold_scan[
            "mass_histogram_rows"
        ],
        "ngamma_hfminus_threshold_metric_rows": ngamma_hfminus_threshold_scan["metric_rows"],
        "ngamma_hfminus_threshold_fit_ok_rows": ngamma_hfminus_threshold_scan["fit_ok_rows"],
        "ngamma_hfminus_threshold_guardrail_pass_rows": ngamma_hfminus_threshold_scan[
            "guardrail_pass_rows"
        ],
        "ngamma_hfminus_threshold_nominal_fit_ok_rows": ngamma_hfminus_threshold_scan[
            "nominal_fit_ok_rows"
        ],
        "hf_threshold_scan_coverage_audit_rows": hf_threshold_scan_coverage["audit_rows"],
        "hf_threshold_scan_raw_scan_rows": hf_threshold_scan_coverage["raw_scan_rows"],
        "hf_threshold_scan_figure011_rows": hf_threshold_scan_coverage["figure011_rows"],
        "hf_threshold_scan_figure012_rows": hf_threshold_scan_coverage["figure012_rows"],
        "hf_threshold_scan_unique_thresholds": hf_threshold_scan_coverage["unique_thresholds"],
        "hf_threshold_scan_hf_plus_rows": hf_threshold_scan_coverage["hf_plus_metric_rows"],
        "hf_threshold_scan_hf_minus_rows": hf_threshold_scan_coverage["hf_minus_metric_rows"],
        "hf_threshold_scan_missing_or_blocked_rows": hf_threshold_scan_coverage[
            "missing_or_blocked_rows"
        ],
        "final_run_period_operational_audit_rows": run_period_audit["audit_rows"],
        "final_run_period_json_summary_rows": run_period_audit["json_summary_rows"],
        "final_run_period_good_zdc_runs": run_period_audit["good_zdc_certified_runs"],
        "final_run_period_good_zdc_lumisections": run_period_audit["good_zdc_certified_lumisections"],
        "final_run_period_promoted_lumi_prescale_rows": run_period_audit[
            "promoted_lumi_prescale_rows"
        ],
        "vanderbilt_source_access_selected_sources": vanderbilt_source_access[
            "selected_source_candidates"
        ],
        "vanderbilt_source_access_root_files": vanderbilt_source_access[
            "root_file_manifest_rows"
        ],
        "vanderbilt_source_access_root_schema_probe_rows": vanderbilt_source_access[
            "root_schema_probe_rows"
        ],
        "vanderbilt_source_access_root_schema_opened_rows": vanderbilt_source_access[
            "root_schema_probe_opened_non_zombie_rows"
        ],
        "vanderbilt_source_access_failed_root_leaf_rows": vanderbilt_source_access[
            "failed_root_leaf_rows"
        ],
        "reforest_zdc_l1_schema_branch_rows": reforest_zdc_l1_schema["branch_audit_rows"],
        "reforest_zdc_l1_seed_rows": reforest_zdc_l1_schema["seed_audit_rows"],
        "reforest_zdc_l1_processed_seed_events": reforest_zdc_l1_schema[
            "processed_seed_events"
        ],
        "reforest_zdc_l1_unique_seed_runs": reforest_zdc_l1_schema["unique_seed_runs"],
        "reforest_zdc_l1_run375002_seed_events": reforest_zdc_l1_schema[
            "run375002_seed_events"
        ],
        "reforest_zdc_l1_event_value_rows": reforest_zdc_l1_event_values[
            "event_value_rows"
        ],
        "reforest_zdc_l1_event_value_processed_events": reforest_zdc_l1_event_values[
            "counts"
        ]["processed_events"],
        "reforest_zdc_l1_event_value_same_entry_matches": reforest_zdc_l1_event_values[
            "counts"
        ]["same_entry_identity_matches"],
        "reforest_zdc_l1_event_value_leading_selected_hp_tracks": reforest_zdc_l1_event_values[
            "counts"
        ]["leading_selected_hp_track_values"],
        "reforest_zdc_l1_event_value_offline_zdc_plausible": reforest_zdc_l1_event_values[
            "counts"
        ]["offline_zdc_plausible_raw_values"],
        "reforest_zdc_l1_event_value_offline_zdc_outliers": reforest_zdc_l1_event_values[
            "counts"
        ]["offline_zdc_unvalidated_raw_outliers"],
        "reforest_zdc_l1_event_value_hlt_zdc1nor_lowpt_fired": reforest_zdc_l1_event_values[
            "counts"
        ]["hlt_zdc1nor_lowpt_fired_events"],
        "reforest_zdc_l1_event_value_l1_zdc1n_or_fired": reforest_zdc_l1_event_values[
            "counts"
        ]["l1_zdc1n_or_bptxand_fired_events"],
        "reforest_zdc_l1_event_value_dashboard": reforest_zdc_l1_event_values[
            "dashboard"
        ],
        "figure017_018_reforest_event_map_rows_exact55": reforest_track_sidecar[
            "event_map_rows"
        ],
        "figure017_018_reforest_processed_events_exact55": reforest_track_sidecar[
            "track_summary"
        ]["counts"]["processed_events"],
        "figure017_018_reforest_unresolved_seed_events_exact55": reforest_track_sidecar[
            "track_summary"
        ]["counts"]["seed_events_without_unique_exact_match"],
        "figure017_018_reforest_track_histogram_rows_exact55": reforest_track_sidecar[
            "histogram_rows"
        ],
        "figure017_018_reforest_track_dashboard_exact55": reforest_track_sidecar[
            "dashboard"
        ],
        "figure017_018_d0_skim_ntrack_seed_events": d0_skim_ntrack_sidecar[
            "seed_events"
        ],
        "figure017_018_d0_skim_ntrack_matched_events": d0_skim_ntrack_sidecar[
            "local_d0_skim_matched_events"
        ],
        "figure017_018_d0_skim_ntrack_reforest_validated_events": d0_skim_ntrack_sidecar[
            "reforest_validated_events"
        ],
        "figure017_018_d0_skim_ntrack_reforest_mismatches": d0_skim_ntrack_sidecar[
            "reforest_ntrack_mismatch_events"
        ],
        "figure017_018_d0_skim_ntrack_histogram_rows": d0_skim_ntrack_sidecar[
            "histogram_rows"
        ],
        "figure017_018_miniaod_files_opened": miniaod_packed_candidate_scan["counts"][
            "files_opened"
        ],
        "figure017_018_miniaod_matched_seed_events": miniaod_packed_candidate_scan[
            "counts"
        ]["matched_seed_events"],
        "figure017_018_miniaod_unmatched_seed_events": miniaod_packed_candidate_scan[
            "counts"
        ]["unmatched_seed_events"],
        "figure017_018_miniaod_valid_product_events": miniaod_packed_candidate_scan[
            "counts"
        ]["events_with_valid_product"],
        "figure017_018_miniaod_histogram_rows": miniaod_packed_candidate_scan[
            "histogram_rows"
        ],
        "figure017_018_miniaod_dashboard": miniaod_packed_candidate_scan["dashboard"],
        "figure017_018_miniaod_exhaustive_map_rows": miniaod_packed_candidate_rescue[
            "exhaustive_map_counts"
        ]["output_rows"],
        "figure017_018_miniaod_exhaustive_unique_files": miniaod_packed_candidate_rescue[
            "exhaustive_map_counts"
        ]["unique_miniaod_files"],
        "figure017_018_miniaod_reforest_primary_target_seed_events": miniaod_packed_candidate_rescue[
            "target_map_counts"
        ]["targeted_seed_events"],
        "figure017_018_miniaod_reforest_primary_target_files": miniaod_packed_candidate_rescue[
            "target_map_counts"
        ]["targeted_unique_miniaod_files"],
        "figure017_018_miniaod_reforest_primary_matched_seed_events": miniaod_packed_candidate_rescue[
            "counts"
        ]["matched_seed_events"],
        "figure017_018_miniaod_reforest_primary_seed_not_in_input_map": miniaod_packed_candidate_rescue[
            "counts"
        ]["unmatched_seed_events"],
        "figure017_018_miniaod_reforest_primary_histogram_rows": miniaod_packed_candidate_rescue[
            "histogram_rows"
        ],
        "figure017_018_miniaod_reforest_primary_dashboard": miniaod_packed_candidate_rescue[
            "dashboard"
        ],
        "hydjet_readiness_dataset_rows": hydjet_contamination_readiness["dataset_audit_rows"],
        "hydjet_readiness_probe_summary_rows": hydjet_contamination_readiness[
            "probe_summary_rows"
        ],
        "hydjet_readiness_gate_rows": hydjet_contamination_readiness["readiness_gate_rows"],
        "hydjet_readiness_candidate_datasets": hydjet_contamination_readiness[
            "hydjet_candidate_datasets"
        ],
        "hydjet_readiness_candidate_total_events": hydjet_contamination_readiness[
            "hydjet_candidate_total_events"
        ],
        "hydjet_readiness_probe_events": hydjet_contamination_readiness["probe_events"],
        "hydjet_readiness_valid_probe_events": hydjet_contamination_readiness[
            "valid_probe_events"
        ],
        "hydjet_readiness_blocked_final_gate_rows": hydjet_contamination_readiness[
            "blocked_final_gate_rows"
        ],
        "final_systematic_source_rows": systematic_scaffold["source_rows"],
        "final_systematic_bin_rows": systematic_scaffold["bin_rows"],
        "final_systematic_promoted_source_rows": systematic_scaffold["promoted_source_rows"],
        "final_systematic_blocked_bin_rows": systematic_scaffold["blocked_bin_rows"],
        "paper_systematic_target_rows": paper_systematic_targets["target_rows"],
        "paper_systematic_target_bin_rows": paper_systematic_targets["bin_rows"],
        "paper_systematic_target_table_source_rows": paper_systematic_targets[
            "paper_table_source_rows"
        ],
        "paper_systematic_target_max_total_syst_percent": paper_systematic_targets[
            "max_total_systematic_percent"
        ],
        "paper_systematic_target_max_total_stat_percent": paper_systematic_targets[
            "max_total_statistical_percent"
        ],
        "final_theory_component_rows": theory_scaffold["component_rows"],
        "final_theory_bin_rows": theory_scaffold["bin_rows"],
        "final_theory_contract_value_rows": theory_scaffold["contract_value_rows"],
        "final_theory_ready_bin_rows": theory_scaffold["comparison_ready_bin_rows"],
        "final_theory_blocked_bin_rows": theory_scaffold["comparison_blocked_bin_rows"],
        "raw_yield_all_bin_diagnostic_rows": raw_yield_all_bin["rows"],
        "raw_yield_all_bin_diagnostic_converged_rows": raw_yield_all_bin["converged_rows"],
        "raw_yield_all_bin_diagnostic_statistics_limited_rows": raw_yield_all_bin["statistics_limited_rows"],
        "raw_yield_fit_quality_audit_rows": raw_yield_fit_quality["audit_rows"],
        "raw_yield_fit_quality_converged_rows": raw_yield_fit_quality["converged_rows"],
        "raw_yield_fit_quality_statistics_limited_rows": raw_yield_fit_quality[
            "statistics_limited_rows"
        ],
        "raw_yield_fit_quality_workspace_ready_rows": raw_yield_fit_quality[
            "workspace_ready_rows"
        ],
        "raw_yield_fit_quality_promoted_raw_yield_rows": raw_yield_fit_quality[
            "promoted_raw_yield_rows"
        ],
        "raw_yield_fit_quality_max_relative_signal_uncertainty": raw_yield_fit_quality[
            "max_relative_signal_uncertainty"
        ],
        "raw_yield_diagnostic_validation_rows": raw_yield_diagnostic_validation["validation_rows"],
        "raw_yield_diagnostic_validation_toy_trials_requested_total": raw_yield_diagnostic_validation[
            "toy_trials_requested_total"
        ],
        "raw_yield_diagnostic_validation_toy_trials_converged_total": raw_yield_diagnostic_validation[
            "toy_trials_converged_total"
        ],
        "raw_yield_diagnostic_validation_rows_model_spread_gt_stat_unc": raw_yield_diagnostic_validation[
            "rows_model_spread_gt_stat_unc"
        ],
        "raw_yield_diagnostic_validation_max_model_spread_over_stat_unc": raw_yield_diagnostic_validation[
            "max_model_spread_over_stat_unc"
        ],
        "local_d0_skim_topology_raw_yield_bin_rows": local_d0_skim_topology_raw_yield["bin_rows"],
        "local_d0_skim_topology_raw_yield_gammaN_rows": local_d0_skim_topology_raw_yield[
            "gammaN_rows"
        ],
        "local_d0_skim_topology_raw_yield_Ngamma_rows": local_d0_skim_topology_raw_yield[
            "Ngamma_rows"
        ],
        "local_d0_skim_topology_raw_yield_converged_rows": local_d0_skim_topology_raw_yield[
            "converged_rows"
        ],
        "local_d0_skim_topology_raw_yield_statistics_limited_rows": local_d0_skim_topology_raw_yield[
            "statistics_limited_rows"
        ],
        "local_d0_skim_topology_raw_yield_too_sparse_fit_rows": local_d0_skim_topology_raw_yield[
            "too_sparse_fit_rows"
        ],
        "local_d0_skim_topology_raw_yield_systematic_scan_variation_rows": (
            local_d0_skim_topology_raw_yield_systematic_scan["variation_rows"]
        ),
        "local_d0_skim_topology_raw_yield_systematic_scan_converged_rows": (
            local_d0_skim_topology_raw_yield_systematic_scan["converged_variation_rows"]
        ),
        "local_d0_skim_topology_raw_yield_systematic_scan_failed_rows": (
            local_d0_skim_topology_raw_yield_systematic_scan["failed_variation_rows"]
        ),
        "local_d0_skim_topology_raw_yield_systematic_scan_large_shift_rows": (
            local_d0_skim_topology_raw_yield_systematic_scan["large_relative_shift_rows"]
        ),
        "local_d0_skim_topology_raw_yield_systematic_scan_max_abs_relative_shift": (
            local_d0_skim_topology_raw_yield_systematic_scan[
                "max_abs_relative_shift_non_nominal"
            ]
        ),
        "local_d0_skim_topology_raw_yield_systematic_envelope_rows": (
            local_d0_skim_topology_raw_yield_systematic_envelope["bin_rows"]
        ),
        "local_d0_skim_topology_raw_yield_systematic_envelope_large_relative_rows": (
            local_d0_skim_topology_raw_yield_systematic_envelope[
                "large_relative_envelope_rows"
            ]
        ),
        "local_d0_skim_topology_raw_yield_systematic_envelope_rows_shift_gt_two_stat": (
            local_d0_skim_topology_raw_yield_systematic_envelope[
                "rows_shift_gt_two_nominal_stat_unc"
            ]
        ),
        "local_d0_skim_topology_raw_yield_systematic_envelope_max_abs_relative": (
            local_d0_skim_topology_raw_yield_systematic_envelope[
                "max_abs_relative_delta"
            ]
        ),
        "raw_yield_promotion_gate_rows": raw_yield_promotion_gate["gate_rows"],
        "raw_yield_promotion_gate_partial_or_diagnostic_rows": raw_yield_promotion_gate[
            "partial_or_diagnostic_gate_rows"
        ],
        "raw_yield_promotion_gate_blocked_rows": raw_yield_promotion_gate[
            "blocked_promotion_gate_rows"
        ],
        "raw_yield_promotion_gate_promoted_rows": raw_yield_promotion_gate[
            "promoted_final_raw_yield_rows"
        ],
        "raw_yield_promotion_gate_workspace_ready_rows": raw_yield_promotion_gate[
            "workspace_ready_rows"
        ],
        "raw_yield_promotion_gate_correction_stack_missing_fields": raw_yield_promotion_gate[
            "correction_stack_raw_yield_missing_fields"
        ],
        "local_pthat0_efficiency_bin_rows": local_pthat0_efficiency["bin_rows"],
        "local_pthat0_efficiency_stage_rows": local_pthat0_efficiency["stage_rows"],
        "local_pthat0_efficiency_denominator_events": local_pthat0_efficiency[
            "combined_denominator_events_in_analysis_bins"
        ],
        "local_pthat0_efficiency_matched_gap": local_pthat0_efficiency[
            "combined_matched_topology_zdc_gap_efficiency"
        ],
        "local_pthat0_d0_reco_rows": local_pthat0_d0_reco["bin_rows"],
        "local_pthat0_d0_reco_denominator_events": local_pthat0_d0_reco[
            "combined_generated_denominator_events"
        ],
        "local_pthat0_d0_reco_topology_selected_efficiency": local_pthat0_d0_reco[
            "combined_topology_selected_efficiency"
        ],
        "local_pthat0_final_stack_efficiency_proxy_rows": local_pthat0_final_stack_eff_proxy[
            "bin_rows"
        ],
        "local_pthat0_final_stack_efficiency_proxy_gammaN_rows": local_pthat0_final_stack_eff_proxy[
            "gammaN_rows"
        ],
        "local_pthat0_final_stack_efficiency_proxy_Ngamma_rows": local_pthat0_final_stack_eff_proxy[
            "Ngamma_rows"
        ],
        "local_pthat0_final_stack_efficiency_proxy_event_eff_min": local_pthat0_final_stack_eff_proxy[
            "event_efficiency_min"
        ],
        "local_pthat0_final_stack_efficiency_proxy_event_eff_max": local_pthat0_final_stack_eff_proxy[
            "event_efficiency_max"
        ],
        "local_pthat0_final_stack_efficiency_proxy_d0_eff_min": local_pthat0_final_stack_eff_proxy[
            "d0_efficiency_conditional_min"
        ],
        "local_pthat0_final_stack_efficiency_proxy_d0_eff_max": local_pthat0_final_stack_eff_proxy[
            "d0_efficiency_conditional_max"
        ],
        "local_pthat0_final_stack_efficiency_proxy_signed_y_reuse_abs_y": (
            local_pthat0_final_stack_eff_proxy["signed_y_bins_reuse_abs_y_proxy"]
        ),
        "efficiency_promotion_gate_rows": efficiency_promotion_gate["gate_rows"],
        "efficiency_promotion_gate_partial_or_diagnostic_rows": efficiency_promotion_gate[
            "partial_or_diagnostic_gate_rows"
        ],
        "efficiency_promotion_gate_blocked_rows": efficiency_promotion_gate[
            "blocked_promotion_gate_rows"
        ],
        "efficiency_promotion_gate_promoted_rows": efficiency_promotion_gate[
            "promoted_final_efficiency_rows"
        ],
        "efficiency_promotion_gate_event_ready_bins": efficiency_promotion_gate[
            "event_efficiency_ready_bins"
        ],
        "efficiency_promotion_gate_d0_ready_bins": efficiency_promotion_gate[
            "d0_efficiency_ready_bins"
        ],
        "efficiency_promotion_gate_total_missing_fields": efficiency_promotion_gate[
            "total_efficiency_missing_fields"
        ],
        "final_mc_efficiency_systematic_rows": final_mc_efficiency_systematic["final_bins"],
        "final_mc_efficiency_systematic_covered_bins": (
            final_mc_efficiency_systematic["bins_covered_by_existing_systematic"]
        ),
        "final_mc_efficiency_systematic_envelope_bins": (
            final_mc_efficiency_systematic[
                "bins_raised_to_mc_efficiency_closure_envelope"
            ]
        ),
        "final_mc_efficiency_systematic_max_contract_alt_shift_rel": (
            final_mc_efficiency_systematic["max_contract_alt_abs_shift_rel"]
        ),
        "final_mc_efficiency_systematic_max_contract_alt_over_baseline": (
            final_mc_efficiency_systematic["max_contract_alt_over_existing_systematic"]
        ),
        "final_mc_efficiency_systematic_remaining_blockers": len(
            final_mc_efficiency_systematic["remaining_blockers"]
        ),
        "local_pthat0_prompt_rows": local_pthat0_prompt["bin_rows"],
        "local_pthat0_prompt_classified_signal_candidates": local_pthat0_prompt[
            "combined_classified_signal_candidates"
        ],
        "local_pthat0_prompt_fraction": local_pthat0_prompt["combined_prompt_fraction"],
        "local_pthat0_dca_template_rows": local_pthat0_dca_template["summary_rows"],
        "local_pthat0_dca_template_histogram_rows": local_pthat0_dca_template[
            "histogram_rows"
        ],
        "local_pthat0_dca_template_branch_files": (
            f"{local_pthat0_dca_template['branch_coverage_files_with_all_dca_branches']}/"
            f"{local_pthat0_dca_template['branch_coverage_files']}"
        ),
        "local_pthat0_dca_template_data_candidates": local_pthat0_dca_template[
            "data_selected_candidates_total"
        ],
        "local_pthat0_dca_template_prompt_candidates": local_pthat0_dca_template[
            "mc_truth_prompt_template_candidates"
        ],
        "local_pthat0_dca_template_feeddown_candidates": local_pthat0_dca_template[
            "mc_truth_feeddown_template_candidates"
        ],
        "local_pthat0_dca_prompt_fit_rows": local_pthat0_dca_prompt_fit["fit_rows"],
        "local_pthat0_dca_prompt_fit_data_candidates": local_pthat0_dca_prompt_fit[
            "data_candidates_total"
        ],
        "local_pthat0_dca_prompt_fit_weighted_prompt_fraction": local_pthat0_dca_prompt_fit[
            "weighted_fitted_prompt_fraction"
        ],
        "local_pthat0_dca_prompt_fit_sparse_or_poor_rows": local_pthat0_dca_prompt_fit[
            "sparse_or_poor_fit_rows"
        ],
        "local_pthat0_dca_prompt_fit_max_chi2_like_per_ndf": local_pthat0_dca_prompt_fit[
            "max_chi2_like_per_ndf"
        ],
        "local_topology_dca_prompt_fit_rows": local_topology_dca_prompt_fit["fit_rows"],
        "local_topology_dca_prompt_fit_bins_with_fit": local_topology_dca_prompt_fit[
            "bins_with_fit"
        ],
        "local_topology_dca_prompt_fit_sparse_or_poor_rows": local_topology_dca_prompt_fit[
            "sparse_or_poor_fit_rows"
        ],
        "local_topology_dca_prompt_fit_diagnostic_fit_available_rows": (
            local_topology_dca_prompt_fit["diagnostic_fit_available_rows"]
        ),
        "local_topology_dca_prompt_fit_weighted_prompt_fraction": (
            local_topology_dca_prompt_fit["weighted_fitted_prompt_fraction"]
        ),
        "local_topology_dca_prompt_fit_max_chi2_like_per_ndf": (
            local_topology_dca_prompt_fit["max_chi2_like_per_ndf"]
        ),
        "prompt_fraction_dca_promotion_gate_rows": prompt_fraction_dca_promotion_gate[
            "gate_rows"
        ],
        "prompt_fraction_dca_promotion_gate_partial_or_diagnostic_rows": (
            prompt_fraction_dca_promotion_gate["partial_or_diagnostic_gate_rows"]
        ),
        "prompt_fraction_dca_promotion_gate_blocked_rows": prompt_fraction_dca_promotion_gate[
            "blocked_promotion_gate_rows"
        ],
        "prompt_fraction_dca_promotion_gate_promoted_rows": prompt_fraction_dca_promotion_gate[
            "promoted_final_input_rows"
        ],
        "prompt_fraction_dca_promotion_gate_sparse_or_poor_rows": (
            prompt_fraction_dca_promotion_gate["proxy_fit_sparse_or_poor_rows"]
        ),
        "prompt_fraction_dca_promotion_gate_topology_sparse_or_poor_rows": (
            prompt_fraction_dca_promotion_gate["topology_proxy_fit_sparse_or_poor_rows"]
        ),
        "prompt_fraction_dca_promotion_gate_max_chi2_like_per_ndf": (
            prompt_fraction_dca_promotion_gate["proxy_fit_max_chi2_like_per_ndf"]
        ),
        "final_dls3d_prompt_fraction_validation_status": final_dls3d_prompt_fraction_validation[
            "status"
        ],
        "final_dls3d_prompt_fraction_validation_gate_rows": 6,
        "final_dls3d_prompt_fraction_validation_bin_rows": final_dls3d_prompt_fraction_validation[
            "bin_audit_rows"
        ],
        "final_dls3d_prompt_fraction_validation_promoted_rows": (
            final_dls3d_prompt_fraction_validation["promoted_rows"]
        ),
        "final_dls3d_prompt_fraction_validation_remaining_blockers": len(
            final_dls3d_prompt_fraction_validation["remaining_blockers"]
        ),
        "final_dls3d_prompt_fraction_validation_primary_fit_rows": (
            final_dls3d_prompt_fraction_validation["primary_fit_rows"]
        ),
        "final_dls3d_prompt_fraction_validation_primary_rows": (
            final_dls3d_prompt_fraction_validation["primary_rows"]
        ),
        "final_dls3d_prompt_fraction_validation_template_chunks": (
            final_dls3d_prompt_fraction_validation["template_source_chunk_roots"]
        ),
        "final_dls3d_prompt_fraction_validation_strict_preflight_blocked_rows": (
            final_dls3d_prompt_fraction_validation["strict_preflight_blocked_rows"]
        ),
        "local_pthat0_reweighting_rows": local_pthat0_reweighting["bin_rows"],
        "local_pthat0_reweighting_data_candidates": local_pthat0_reweighting[
            "data_selected_candidates_total"
        ],
        "local_pthat0_reweighting_mc_signal_candidates": local_pthat0_reweighting[
            "mc_signal_candidates_total"
        ],
        "local_pthat0_reweighting_weight_min": local_pthat0_reweighting["diagnostic_weight_min"],
        "local_pthat0_reweighting_weight_max": local_pthat0_reweighting["diagnostic_weight_max"],
        "local_pthat0_track_multiplicity_rows": track_multiplicity_reweighting["bin_rows"],
        "local_pthat0_track_multiplicity_histogram_rows": track_multiplicity_reweighting[
            "histogram_rows"
        ],
        "local_pthat0_track_multiplicity_data_candidates": track_multiplicity_reweighting[
            "data_selected_candidates_total"
        ],
        "local_pthat0_track_multiplicity_mc_signal_candidates": track_multiplicity_reweighting[
            "mc_signal_candidates_total"
        ],
        "local_pthat0_track_multiplicity_sparse_data_bins": track_multiplicity_reweighting[
            "sparse_data_bin_rows"
        ],
        "local_pthat0_track_multiplicity_max_tvd": track_multiplicity_reweighting[
            "max_total_variation_distance"
        ],
        "kinematic_theory_sample_rows": kinematic_theory_readiness["sample_audit_rows"],
        "kinematic_theory_branch_rows": kinematic_theory_readiness["branch_audit_rows"],
        "kinematic_theory_bin_rows": kinematic_theory_readiness["bin_coverage_rows"],
        "kinematic_theory_local_analysis_bin_events": kinematic_theory_readiness[
            "local_analysis_bin_events"
        ],
        "kinematic_theory_explicit_variables_present": kinematic_theory_readiness[
            "explicit_theory_kinematic_variables_present"
        ],
        "final_cross_section_ready_rows": cross_section_preflight["ready_rows"],
        "final_cross_section_blocked_rows": cross_section_preflight["blocked_rows"],
        "final_cross_section_all_ready": cross_section_preflight["all_ready"],
        "final_cross_section_note_table": str(
            FINAL_CROSS_SECTION_NOTE_TABLE.relative_to(WORKDIR)
        ),
        "final_cross_section_note_table_rows": final_cross_section_note_table["rows"],
        "final_correction_stack_readiness_matrix_rows": correction_stack_readiness[
            "matrix_rows"
        ],
        "final_correction_stack_blocker_summary_rows": correction_stack_readiness[
            "blocker_summary_rows"
        ],
        "final_correction_stack_total_missing_required_fields": correction_stack_readiness[
            "total_missing_required_fields"
        ],
        "final_correction_stack_partial_evidence_cells": correction_stack_readiness[
            "partial_evidence_cells"
        ],
        "final_correction_stack_blocked_ingredient_cells": correction_stack_readiness[
            "blocked_ingredient_cells"
        ],
        "final_interpretation_sidecar_audit_rows": final_interpretation_sidecar["audit_rows"],
        "final_interpretation_sidecar_note_table_rows": final_interpretation_sidecar[
            "note_table_rows"
        ],
        "final_interpretation_sidecar_symmetry_pairs": final_interpretation_sidecar[
            "symmetry_pairs"
        ],
        "final_interpretation_sidecar_symmetry_ratio_ready_pairs": (
            final_interpretation_sidecar["symmetry_ratio_ready_pairs"]
        ),
        "final_interpretation_sidecar_symmetry_zero_or_blocked_pairs": (
            final_interpretation_sidecar["symmetry_zero_or_blocked_pairs"]
        ),
        "final_interpretation_sidecar_hydjet_blocked_final_gate_rows": (
            final_interpretation_sidecar["hydjet_blocked_final_gate_rows"]
        ),
        "final_interpretation_sidecar_hydjet_zero_central_upper_bound_promoted": (
            final_interpretation_sidecar["hydjet_zero_central_upper_bound_promoted"]
        ),
        "final_interpretation_sidecar_hydjet_event_loop_events": (
            final_interpretation_sidecar["hydjet_event_loop_events"]
        ),
        "final_interpretation_sidecar_hydjet_max_upper_bound_over_raw_yield_stat_unc": (
            final_interpretation_sidecar["hydjet_max_upper_bound_over_raw_yield_stat_unc"]
        ),
        "final_interpretation_sidecar_hf_threshold_raw_scan_rows": (
            final_interpretation_sidecar["hf_threshold_raw_scan_rows"]
        ),
        "final_interpretation_sidecar_hf_threshold_mirror_raw_scan_rows": (
            final_interpretation_sidecar["hf_threshold_mirror_raw_scan_rows"]
        ),
        "final_interpretation_sidecar_hf_threshold_fixed_correction_scan_rows": (
            final_interpretation_sidecar["hf_threshold_fixed_correction_scan_rows"]
        ),
        "final_interpretation_sidecar_hf_threshold_fixed_correction_envelope_rows": (
            final_interpretation_sidecar["hf_threshold_fixed_correction_envelope_rows"]
        ),
        "final_interpretation_sidecar_hf_threshold_fixed_correction_max_recommended_proxy_envelope_rel": (
            final_interpretation_sidecar[
                "hf_threshold_fixed_correction_max_recommended_proxy_envelope_rel"
            ]
        ),
        "final_interpretation_sidecar_hf_threshold_systematic_promoted": (
            final_interpretation_sidecar["hf_threshold_systematic_promoted"]
        ),
        "final_interpretation_sidecar_hf_threshold_remaining_blockers": (
            final_interpretation_sidecar["hf_threshold_remaining_blockers"]
        ),
        "final_interpretation_sidecar_hf_threshold_covered_nonzero_final_bins": (
            final_interpretation_sidecar["hf_threshold_covered_nonzero_final_bins"]
        ),
        "final_interpretation_sidecar_hf_threshold_review_needed_bins": (
            final_interpretation_sidecar["hf_threshold_review_needed_bins"]
        ),
        "final_hf_threshold_systematic_scan_rows": (
            final_hf_threshold_systematic["scan_rows"]
        ),
        "final_hf_threshold_systematic_audit_rows": (
            final_hf_threshold_systematic["audit_rows"]
        ),
        "final_hf_threshold_systematic_nonzero_bins": (
            final_hf_threshold_systematic["nonzero_final_bins"]
        ),
        "final_hf_threshold_systematic_covered_nonzero_bins": (
            final_hf_threshold_systematic["covered_nonzero_final_bins"]
        ),
        "final_hf_threshold_systematic_zero_central_sparse_bins": (
            final_hf_threshold_systematic["zero_central_sparse_bins"]
        ),
        "final_hf_threshold_systematic_review_needed_bins": (
            final_hf_threshold_systematic["review_needed_bins"]
        ),
        "final_interpretation_sidecar_theory_ratio_ready_bins": (
            final_interpretation_sidecar["theory_ratio_ready_bins"]
        ),
        "contact_sheet": str(CONTACT_SHEET.relative_to(WORKDIR)),
    }
    META.write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
