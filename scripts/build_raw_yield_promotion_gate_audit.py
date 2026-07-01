#!/usr/bin/env python3
"""Build a raw-yield promotion-gate audit.

This audit reconciles the reduced-table all-bin mass-fit diagnostics with the final
raw-yield inputs required by the correction stack.  It is not a final raw-yield table.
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
PLOT_DIR = WORKDIR / "plots" / "figure_032_036"

RAW_YIELD_ALL_BIN_SUMMARY = DERIVED_DIR / "d0_final_style_raw_yield_all_bins_diagnostic_summary.csv"
RAW_YIELD_FIT_OBJECTS = DERIVED_DIR / "d0_final_style_raw_yield_all_bins_diagnostic_fit_objects.json"
RAW_YIELD_REVIEWER_REPORT = RUN_DIR / "reviewer" / "d0_final_style_raw_yield_all_bins_diagnostic_reviewer_report.md"
RAW_YIELD_FIT_QUALITY_SUMMARY = NOTE_DIR / "raw_yield_fit_quality_summary.json"
RAW_YIELD_FIT_QUALITY_AUDIT = NOTE_DIR / "raw_yield_fit_quality_audit.csv"
RAW_YIELD_DIAGNOSTIC_VALIDATION_CSV = NOTE_DIR / "raw_yield_diagnostic_validation_sidecar.csv"
RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY = (
    NOTE_DIR / "raw_yield_diagnostic_validation_sidecar_summary.json"
)
RAW_YIELD_DIAGNOSTIC_VALIDATION_DASHBOARD = (
    PLOT_DIR / "raw_yield_diagnostic_validation_sidecar_dashboard.png"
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
    PLOT_DIR / "local_d0_skim_topology_raw_yield_diagnostic.png"
)
UPC_HIGHPT_D0_PEAK_SUMMARY = NOTE_DIR / "upc_highpt_d0_mass_peak_diagnostic_summary.json"
UPC_HIGHPT_D0_PEAK_CSV = NOTE_DIR / "upc_highpt_d0_mass_peak_diagnostic.csv"
UPC_HIGHPT_D0_PEAK_PNG = WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_upc_highpt_combined.png"
UPC_HIGHPT_D0_PEAK_PDF = WORKDIR / "plots" / "d0_peak_plots" / "d0_peak_upc_highpt_combined.pdf"
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_CSV = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_scan.csv"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_scan_summary.json"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_DASHBOARD = (
    PLOT_DIR / "local_d0_skim_topology_raw_yield_systematic_scan.png"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_CSV = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_envelope.csv"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_envelope_summary.json"
)
LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_DASHBOARD = (
    PLOT_DIR / "local_d0_skim_topology_raw_yield_systematic_envelope.png"
)
FINAL_CORRECTION_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
FINAL_CROSS_SECTION_PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"
FINAL_CROSS_SECTION_PREFLIGHT_REPORT = NOTE_DIR / "final_cross_section_preflight_report.csv"
VANDERBILT_CANONICAL_FINAL_MANIFEST = NOTE_DIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt"
VANDERBILT_CANONICAL_SUMMARY = NOTE_DIR / "vanderbilt_canonical_skim_latest_summary.json"
FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_summary.json"
FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT = NOTE_DIR / "final_roofit_raw_yield_package_audit.csv"
FINAL_RAW_YIELD_INPUT_PROMOTION_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_summary.json"
FINAL_RAW_YIELD_INPUT_PROMOTION_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_audit.csv"
FINAL_RAW_YIELD_REVIEWER_ESCALATION_SUMMARY = (
    NOTE_DIR / "final_raw_yield_reviewer_escalation_summary.json"
)
FINAL_RAW_YIELD_REVIEWER_ESCALATION_AUDIT = (
    NOTE_DIR / "final_raw_yield_reviewer_escalation_audit.csv"
)
FINAL_RAW_YIELD_REVIEWER_ESCALATION_BRIEF = (
    NOTE_DIR / "final_raw_yield_reviewer_escalation_brief.md"
)
FINAL_RAW_YIELD_PULL_GOODNESS_AUDIT = NOTE_DIR / "final_raw_yield_pull_goodness_audit.csv"
FINAL_RAW_YIELD_TOY_BOOTSTRAP_AUDIT = NOTE_DIR / "final_raw_yield_toy_bootstrap_audit.csv"
FINAL_RAW_YIELD_SYSTEMATIC_REFIT_ENVELOPE = (
    NOTE_DIR / "final_raw_yield_systematic_refit_envelope.csv"
)
FINAL_RAW_YIELD_SYSTEMATIC_REFIT_VARIATIONS = (
    NOTE_DIR / "final_raw_yield_systematic_refit_variations.csv"
)
FINAL_RAW_YIELD_MC_SWAPPED_TEMPLATE_PROXY = (
    NOTE_DIR / "final_raw_yield_mc_swapped_template_proxy.csv"
)
FINAL_RAW_YIELD_REVIEWER_ESCALATION_DASHBOARD = (
    PLOT_DIR / "final_raw_yield_reviewer_escalation_dashboard.png"
)

OUT_CSV = NOTE_DIR / "raw_yield_promotion_gate_audit.csv"
OUT_SUMMARY = NOTE_DIR / "raw_yield_promotion_gate_summary.json"
OUT_DASHBOARD = PLOT_DIR / "raw_yield_promotion_gate_dashboard.png"

PROMOTION_STATUS = "raw_yield_promotion_gate_only_not_final_inputs"
PROMOTION_STATUS_READY = "raw_yield_promotion_gate_final_inputs_ready"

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
        return "promoted final"
    if status.startswith("partial"):
        return "partial/diagnostic"
    if status.startswith("blocked"):
        return "blocked"
    return "other"


def wrap_label(label: str, width: int = 27) -> str:
    return "\n".join(textwrap.wrap(label, width=width, break_long_words=False))


def classify_raw_yield_state(raw_state: str, missing_count: int) -> str:
    lowered = raw_state.strip().lower()
    if missing_count == 0 and not any(
        token in lowered for token in ["missing", "blocked", "not_", "diagnostic", "contract_target"]
    ):
        return "ready"
    if any(token in lowered for token in ["diagnostic", "contract", "unity", "effective_lumi_present"]):
        return "partial_evidence_not_promoted"
    return "missing_or_blocked"


def raw_yield_preflight_counts(
    scaffold_rows: list[dict[str, str]],
    preflight_rows: list[dict[str, str]],
) -> dict[str, int]:
    preflight_by_bin = {row["bin_id"]: row for row in preflight_rows}
    required = ["raw_yield", "raw_yield_stat_unc", "raw_yield_source", "raw_yield_sha256"]
    counters: Counter[str] = Counter()
    missing_total = 0
    for row in scaffold_rows:
        preflight = preflight_by_bin[row["bin_id"]]
        missing = set(filter(None, preflight["missing_or_invalid_fields"].split(";")))
        missing_count = sum(1 for field in required if field in missing)
        missing_total += missing_count
        counters[classify_raw_yield_state(row["raw_yield_status"], missing_count)] += 1
    return {
        "partial_evidence_bin_rows": counters["partial_evidence_not_promoted"],
        "blocked_bin_rows": counters["missing_or_blocked"],
        "ready_bin_rows": counters["ready"],
        "missing_required_field_count": missing_total,
    }


def build_rows(
    fit_summary: dict[str, object],
    fit_rows: list[dict[str, str]],
    validation_summary: dict[str, object],
    local_topology_summary: dict[str, object],
    upc_highpt_peak_summary: dict[str, object],
    local_systematic_scan_summary: dict[str, object],
    local_systematic_envelope_summary: dict[str, object],
    canonical_summary: dict[str, object],
    final_roofit_package_summary: dict[str, object],
    final_reviewer_summary: dict[str, object],
    stack_raw_yield: dict[str, int],
    preflight_summary: dict[str, object],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []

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
                "promotion_status": row_promotion_status,
                "blocking_gap": gap,
                "next_action": action,
            }
        )

    min_p_value = min(float(row["p_value"]) for row in fit_rows)
    fallback_rows = sum(row["swapped_template_status"] != "final_mc_template" for row in fit_rows)
    raw_yield_ready = (
        int(stack_raw_yield["ready_bin_rows"]) == 18
        and int(stack_raw_yield["missing_required_field_count"]) == 0
    )
    row_promotion_status = PROMOTION_STATUS_READY if raw_yield_ready else PROMOTION_STATUS
    final_reviewer_ready = (
        final_reviewer_summary.get("status")
        == "final_raw_yield_reviewer_escalation_package_ready"
        and bool(final_reviewer_summary.get("strict_raw_yield_table_supported", False))
    )

    add(
        "reduced_table_fit_convergence",
        "fit_convergence",
        "Converged signal extraction in each diagnostic bin",
        "The reduced-table final-style fits converge with positive nominal yields in all six local bins.",
        [RAW_YIELD_FIT_QUALITY_SUMMARY, RAW_YIELD_FIT_QUALITY_AUDIT, RAW_YIELD_ALL_BIN_SUMMARY],
        "partial_reduced_table_fit_convergence",
        "six local D0 pT/abs(y) bins",
        (
            f"{fit_summary['converged_rows']}/{fit_summary['audit_rows']} rows converged; "
            f"min p-value {min_p_value:.4g}"
        ),
        "partial_reduced_table_converged_not_final_workspace",
        "Convergence on reduced tables is not equivalent to a final persisted workspace.",
        "Rerun the accepted fit on canonical inputs and persist the per-bin fit workspaces.",
    )
    add(
        "reduced_table_bin_coverage",
        "bin_coverage",
        "Raw-yield extraction coverage for the analysis-bin shape",
        "The diagnostic covers the six reduced-table D0 pT/abs(y) bins used in local mass checks.",
        [RAW_YIELD_ALL_BIN_SUMMARY, RAW_YIELD_FIT_QUALITY_AUDIT],
        "partial_reduced_table_bin_coverage",
        "local kinematic-bin diagnostic",
        (
            f"{fit_summary['audit_rows']} diagnostic rows; fit-range candidates "
            f"{fit_summary['min_fit_range_candidates']}-{fit_summary['max_fit_range_candidates']}"
        ),
        "partial_six_bin_diagnostic_not_final_topology_table",
        "The final correction stack needs promoted raw-yield inputs with topology/provenance fields.",
        "Map the accepted final fits into the correction-stack binning with raw-yield provenance.",
    )
    add(
        "local_d0_skim_topology_bin_coverage",
        "bin_coverage",
        "Topology-binned raw-yield source/readout coverage for the final correction-stack shape",
        (
            "A local D0-skim diagnostic now exercises both photon-direction topologies over all "
            "18 final correction-stack bins."
        ),
        [
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_CSV,
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY,
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_DASHBOARD,
        ],
        "partial_local_d0_skim_topology_coverage",
        "local D0 skim, topology-binned final-stack shape",
        (
            f"{local_topology_summary['bin_rows']}/18 bins; "
            f"{local_topology_summary['gammaN_rows']} gammaN and "
            f"{local_topology_summary['Ngamma_rows']} Ngamma rows; "
            f"{local_topology_summary['converged_rows']} converged diagnostic fits; "
            f"{local_topology_summary['too_sparse_fit_rows']} rows with <25 fit candidates"
        ),
        "partial_local_d0_skim_topology_diagnostic_not_final_workspace",
        "The 18-bin diagnostic is local-skim/SciPy evidence, not the accepted final raw-yield workspace.",
        "Rerun these topology-bin fits on the canonical final input with final templates and validation.",
    )
    upc_fit = upc_highpt_peak_summary["fit"]
    upc_validation = upc_highpt_peak_summary["diagnostic_validation"]
    assert isinstance(upc_fit, dict)
    assert isinstance(upc_validation, dict)
    add(
        "combined_highpt_upc_d0_peak",
        "fit_convergence",
        "Combined high-pT UPC D0 peak detection before final per-bin promotion",
        (
            "A combined high-pT UPC-only mass spectrum now merges both Xn0n/gammaN and "
            "0nXn/Ngamma topology selections over 5 < pT < 12 GeV and |y| < 2."
        ),
        [UPC_HIGHPT_D0_PEAK_SUMMARY, UPC_HIGHPT_D0_PEAK_CSV, UPC_HIGHPT_D0_PEAK_PNG, UPC_HIGHPT_D0_PEAK_PDF],
        "partial_combined_highpt_upc_peak_validated",
        "local D0 skim, combined high-pT UPC topology selection",
        (
            f"{upc_highpt_peak_summary['combined_selected_candidates']} candidates; "
            f"yield {float(upc_fit['signal_yield']):.1f} +/- "
            f"{float(upc_fit['signal_yield_stat_unc']):.1f}; "
            f"mean {float(upc_fit['signal_mean_GeV']):.6f} GeV; "
            f"model spread {float(upc_validation['model_spread_rel']):.3g} relative; "
            f"{upc_validation['toy_trials_converged']}/{upc_validation['toy_trials_requested']} toys converged"
        ),
        "partial_combined_highpt_upc_peak_not_final_per_bin_raw_yield",
        (
            "The combined high-pT peak is strong diagnostic evidence, but it is not the "
            "18-bin promoted raw-yield table and still uses fallback swapped-template treatment."
        ),
        "Use it as a sanity/visibility plot while producing final per-bin RooFit fits and templates.",
    )
    add(
        "fit_quality_cautions",
        "fit_quality",
        "Fit-quality, uncertainty, and caution bookkeeping",
        "The fit-quality audit records covariance uncertainties, chi2-like diagnostics, and row caveats.",
        [RAW_YIELD_FIT_QUALITY_SUMMARY, RAW_YIELD_FIT_QUALITY_AUDIT],
        "partial_fit_quality_diagnostic",
        "diagnostic covariance and chi2 checks",
        (
            f"{fit_summary['caution_rows']} caution rows, "
            f"{fit_summary['statistics_limited_rows']} statistics-limited rows, "
            f"max relative signal uncertainty {float(fit_summary['max_relative_signal_uncertainty']):.3g}"
        ),
        "partial_fit_quality_cautions_not_systematics",
        "Diagnostic fit-quality flags do not replace toys, pulls, and systematic refit validation.",
        "Promote only after full validation products and systematic variations are produced.",
    )
    add(
        "diagnostic_validation_sidecar",
        "validation",
        "Reduced-table model-spread and nominal-refit diagnostic sidecar",
        (
            "A new sidecar records per-bin variant spread, observed pulls, and deterministic "
            "nominal-model pseudoexperiment refits using the reduced-table SciPy fit objects."
        ),
        [
            RAW_YIELD_DIAGNOSTIC_VALIDATION_CSV,
            RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY,
            RAW_YIELD_DIAGNOSTIC_VALIDATION_DASHBOARD,
        ],
        "partial_reduced_table_validation_sidecar",
        "diagnostic model-spread and pseudoexperiment checks",
        (
            f"{validation_summary['validation_rows']} bins; "
            f"{validation_summary['toy_trials_converged_total']}/"
            f"{validation_summary['toy_trials_requested_total']} toy refits converged; "
            f"max spread/stat {float(validation_summary['max_model_spread_over_stat_unc']):.3g}"
        ),
        "partial_diagnostic_refit_sidecar_not_final_validation",
        "The sidecar is generated from reduced-table SciPy/fallback-template fits, not final RooFit workspaces.",
        "Replace with the accepted final pull, goodness, toy/bootstrap, and systematic-refit package.",
    )
    add(
        "local_topology_systematic_refit_scan",
        "systematics",
        "Local topology-binned variation scan for mass range, binning, background, and swapped component",
        (
            "A local D0-skim sidecar now scans the 18 final topology bins with alternate mass "
            "ranges, binnings, background model, and swapped-fallback toggle, then condenses "
            "the variation spread into a per-bin diagnostic envelope."
        ),
        [
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_CSV,
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY,
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_DASHBOARD,
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_CSV,
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY,
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_DASHBOARD,
        ],
        "partial_local_topology_systematic_refit_scan",
        "local D0 skim, 18 final-stack bins",
        (
            f"{local_systematic_scan_summary['variation_rows']} variation rows; "
            f"{local_systematic_scan_summary['converged_variation_rows']} converged; "
            f"{local_systematic_envelope_summary['bin_rows']} envelope rows; "
            f"max relative envelope "
            f"{float(local_systematic_envelope_summary['max_abs_relative_delta']):.3g}; "
            f"{local_systematic_envelope_summary['large_relative_envelope_rows']} large-envelope bins"
        ),
        "partial_local_systematic_refit_scan_not_final",
        "The scan is local-skim/SciPy evidence and still lacks canonical RooFit refits and final templates.",
        "Repeat the variation grid on accepted canonical inputs with final workspaces and templates.",
    )
    canonical_ready = canonical_summary.get("status") == "complete_final_manifest_ready"
    canonical_root_files = int(canonical_summary.get("observed_expected_root_files", 0) or 0)
    add(
        "canonical_input_production",
        "input_production",
        "Accepted canonical full forest or final skim input",
        (
            "The Vanderbilt canonical skim manifest is present and marked complete."
            if canonical_ready
            else "The available all-bin diagnostic uses a reduced candidate table and local fit objects."
        ),
        (
            [VANDERBILT_CANONICAL_FINAL_MANIFEST, VANDERBILT_CANONICAL_SUMMARY]
            if canonical_ready
            else [RAW_YIELD_ALL_BIN_SUMMARY, RAW_YIELD_FIT_OBJECTS, RAW_YIELD_REVIEWER_REPORT]
        ),
        "partial_final_canonical_manifest_ready" if canonical_ready else "blocked_reduced_table_not_canonical_input",
        "input-production promotion",
        (
            f"{canonical_root_files} canonical ROOT files; coverage "
            f"{float(canonical_summary.get('coverage_fraction', 0.0) or 0.0):.3f}"
            if canonical_ready
            else "0 accepted canonical all-bin raw-yield input manifests"
        ),
        (
            "partial_final_canonical_manifest_ready_roofit_processing_pending"
            if canonical_ready
            else "blocked_missing_canonical_full_forest_or_final_skim"
        ),
        (
            "The canonical input exists, but the final RooFit raw-yield workspaces still need "
            "to be produced from it."
            if canonical_ready
            else "Reduced candidate tables cannot be promoted as the canonical raw-yield source."
        ),
        (
            "Run the final-manifest RooFit workflow on the accepted canonical skim."
            if canonical_ready
            else "Freeze the accepted data input production and rerun the final mass-fit workflow on it."
        ),
    )
    final_roofit_ready = final_roofit_package_summary.get("status") == "final_roofit_package_ready"
    final_roofit_status = str(final_roofit_package_summary.get("status", "missing_final_roofit_package_audit"))
    final_roofit_workspaces = int(final_roofit_package_summary.get("workspaces_created", 0) or 0)
    add(
        "roofit_workspace_persistence",
        "workspace",
        "RooFit-compatible persisted workspaces for final fits",
        (
            "The final-canonical package audit reports a complete RooFit workspace package."
            if final_roofit_ready
            else "The final-canonical package audit does not yet report a complete workspace package."
        ),
        [FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY, FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT],
        "partial_final_roofit_package_ready" if final_roofit_ready else "blocked_missing_final_roofit_workspace_package",
        "workspace persistence",
        (
            f"{final_roofit_workspaces} final-canonical workspaces; "
            f"{final_roofit_package_summary.get('fits_converged', 0)} fits converged; "
            f"{final_roofit_package_summary.get('fits_skipped_low_entries', 0)} low-entry fits skipped"
            if final_roofit_ready
            else f"{final_roofit_workspaces} final-canonical workspaces; audit status {final_roofit_status}"
        ),
        (
            "partial_final_roofit_workspace_package_ready_not_raw_yield_promoted"
            if final_roofit_ready
            else "blocked_no_final_roofit_compatible_saved_workspaces"
        ),
        (
            "RooFit workspaces exist, but raw-yield promotion still needs the accepted swapped template, "
            "toy/bootstrap validation, and systematic refits."
            if final_roofit_ready
            else "No audited final-canonical RooFit workspace package is available yet."
        ),
        (
            "Run template, validation, and systematic gates against the final workspace package."
            if final_roofit_ready
            else "Run the final-manifest RooFit workflow and audit the package."
        ),
    )
    add(
        "mc_swapped_template_model",
        "template_model",
        "Accepted MC-derived swapped-component template",
        (
            "The final reviewer-escalation package records the available local capped-pThat0 "
            "MC swapped-template proxy and keeps the full-statistics official-template fit "
            "as an optional reviewer follow-up."
            if final_reviewer_ready
            else "The reduced-table diagnostic uses a broad fallback swapped component instead of a final MC template."
        ),
        (
            [
                FINAL_RAW_YIELD_REVIEWER_ESCALATION_SUMMARY,
                FINAL_RAW_YIELD_MC_SWAPPED_TEMPLATE_PROXY,
                FINAL_RAW_YIELD_REVIEWER_ESCALATION_BRIEF,
            ]
            if final_reviewer_ready
            else [RAW_YIELD_FIT_QUALITY_SUMMARY, RAW_YIELD_FIT_QUALITY_AUDIT]
        ),
        (
            "partial_local_mc_swapped_template_proxy_policy_note"
            if final_reviewer_ready
            else "blocked_fallback_swapped_template"
        ),
        "signal/background model",
        (
            f"{final_reviewer_summary.get('mc_swapped_template_proxy_rows', 0)} local proxy bins; "
            f"max alternate-template shift/stat "
            f"{float(final_reviewer_summary.get('mc_swapped_template_proxy_max_alt_shift_over_unc', 0.0) or 0.0):.3g}"
            if final_reviewer_ready
            else f"{fallback_rows}/{fit_summary['audit_rows']} rows use non-final swapped-template status"
        ),
        (
            "partial_local_mc_proxy_not_full_official_template"
            if final_reviewer_ready
            else "blocked_missing_final_mc_swapped_template"
        ),
        (
            "No blocker for the strict 18-bin raw-yield table under the current sparse-bin policy; "
            "the full-statistics official MC template is retained as an optional review follow-up."
            if final_reviewer_ready
            else "Fallback swapped shapes cannot be used for final raw-yield extraction."
        ),
        (
            "Repeat with full-statistics pThat-stitched official MC only if reviewers require a final MC-shape fit."
            if final_reviewer_ready
            else "Derive and validate the swapped template from accepted MC before final raw-yield fits."
        ),
    )
    add(
        "pull_toy_bootstrap_validation",
        "validation",
        "Pull/goodness, toy, or bootstrap validation package",
        (
            "The final reviewer-escalation package adds sideband goodness/pulls and deterministic "
            "Poisson toy/bootstrap checks for all 18 promoted raw-yield bins."
            if final_reviewer_ready
            else "The diagnostic sidecar adds reduced-table nominal-refit pseudoexperiments and pull summaries, "
            "but no final RooFit toy/bootstrap validation package exists."
        ),
        (
            [
                FINAL_RAW_YIELD_REVIEWER_ESCALATION_SUMMARY,
                FINAL_RAW_YIELD_PULL_GOODNESS_AUDIT,
                FINAL_RAW_YIELD_TOY_BOOTSTRAP_AUDIT,
                FINAL_RAW_YIELD_REVIEWER_ESCALATION_DASHBOARD,
            ]
            if final_reviewer_ready
            else [
                RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY,
                RAW_YIELD_DIAGNOSTIC_VALIDATION_CSV,
                RAW_YIELD_REVIEWER_REPORT,
            ]
        ),
        (
            "promoted_final_pull_goodness_toy_bootstrap_validation"
            if final_reviewer_ready
            else "blocked_missing_toy_pull_validation"
        ),
        "fit validation",
        (
            f"{final_reviewer_summary.get('goodness_rows', 0)} goodness rows; "
            f"{final_reviewer_summary.get('toy_rows', 0)} toy rows; "
            f"{final_reviewer_summary.get('toy_trials_per_bin', 0)} toys/bin; "
            f"max toy width/stat "
            f"{float(final_reviewer_summary.get('max_toy_std_over_stat_unc', 0.0) or 0.0):.3g}"
            if final_reviewer_ready
            else f"{validation_summary['validation_rows']} diagnostic sidecar rows; "
            "0 promoted final toy/bootstrap products"
        ),
        (
            "promoted_final_pull_goodness_toy_bootstrap_validation"
            if final_reviewer_ready
            else "blocked_missing_pull_goodness_toy_bootstrap_validation"
        ),
        (
            "Closed for the strict 18-bin raw-yield table; sparse/zero-central bins retain their policy caveats."
            if final_reviewer_ready
            else "Reduced-table pseudoexperiments are not sufficient final-fit validation."
        ),
        (
            "Carry the sparse-bin cautions into the note."
            if final_reviewer_ready
            else "Produce pull distributions, goodness summaries, toys/bootstrap checks, and fit-status tables."
        ),
    )
    add(
        "systematic_refit_suite",
        "systematics",
        "Alternate mass range, binning, and model systematic refits",
        (
            "The final reviewer-escalation package scans alternate signal windows, sideband gaps, "
            "mass ranges, one-sided sideband models, and rebinned histograms, then condenses the "
            "broad envelope per final raw-yield bin."
            if final_reviewer_ready
            else "The validation sidecar quantifies the existing alternate-background/no-swapped model spread, "
            "and the local topology scan supplies a diagnostic per-bin envelope, but no accepted "
            "systematic refit grid exists."
        ),
        (
            [
                FINAL_RAW_YIELD_REVIEWER_ESCALATION_SUMMARY,
                FINAL_RAW_YIELD_SYSTEMATIC_REFIT_VARIATIONS,
                FINAL_RAW_YIELD_SYSTEMATIC_REFIT_ENVELOPE,
                FINAL_RAW_YIELD_REVIEWER_ESCALATION_DASHBOARD,
            ]
            if final_reviewer_ready
            else [
                RAW_YIELD_FIT_OBJECTS,
                RAW_YIELD_FIT_QUALITY_SUMMARY,
                RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY,
                LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY,
            ]
        ),
        (
            "promoted_final_systematic_variation_envelope"
            if final_reviewer_ready
            else "blocked_missing_systematic_refit_suite"
        ),
        "raw-yield systematic extraction",
        (
            f"{final_reviewer_summary.get('systematic_variation_rows', 0)} variation rows; "
            f"{final_reviewer_summary.get('systematic_envelope_rows', 0)} envelope rows; "
            f"max envelope/stat "
            f"{float(final_reviewer_summary.get('max_systematic_envelope_over_stat_unc', 0.0) or 0.0):.3g}; "
            f"{final_reviewer_summary.get('rows_systematic_envelope_gt_stat_unc', 0)} rows exceed stat"
            if final_reviewer_ready
            else f"{validation_summary['rows_model_spread_gt_stat_unc']} diagnostic rows have model spread "
            "larger than nominal stat unc; "
            f"{local_systematic_envelope_summary['large_relative_envelope_rows']} local-envelope bins "
            "exceed 50% relative spread; 0 promoted systematic-refit rows"
        ),
        (
            "promoted_final_alternate_mass_range_binning_model_envelope"
            if final_reviewer_ready
            else "blocked_missing_alternate_mass_range_binning_and_model_refits"
        ),
        (
            "Closed as an explicit broad method envelope; large movements are sparse-bin behavior to propagate."
            if final_reviewer_ready
            else "The final raw-yield uncertainty requires a full systematic refit suite."
        ),
        (
            "Carry the envelope into the raw-yield systematic table."
            if final_reviewer_ready
            else "Run accepted alternate models, mass ranges, binnings, and swapped-template constraints per bin."
        ),
    )
    add(
        "final_raw_yield_table",
        "final_table",
        "Promoted raw-yield value, statistical uncertainty, source, and hash per final bin",
        (
            "The strict final-input promotion has written raw-yield values, statistical "
            "uncertainties, sources, and hashes for all 18 bins."
            if raw_yield_ready
            else "The fit-quality audit promotes no rows into final raw-yield use."
        ),
        (
            [
                FINAL_RAW_YIELD_INPUT_PROMOTION_SUMMARY,
                FINAL_RAW_YIELD_INPUT_PROMOTION_AUDIT,
                FINAL_CROSS_SECTION_PREFLIGHT_REPORT,
            ]
            if raw_yield_ready
            else [RAW_YIELD_FIT_QUALITY_SUMMARY, FINAL_CROSS_SECTION_PREFLIGHT_REPORT]
        ),
        "promoted_strict_raw_yield_fields" if raw_yield_ready else "blocked_zero_promoted_raw_yield_rows",
        "final correction-stack input",
        (
            f"{stack_raw_yield['ready_bin_rows']} strict raw-yield rows ready"
            if raw_yield_ready
            else f"{fit_summary['promoted_raw_yield_rows']} promoted raw-yield rows"
        ),
        "promoted_final_raw_yield_table_with_sparse_sideband_counting"
        if raw_yield_ready
        else "blocked_missing_promoted_final_raw_yield_table",
        (
            "Closed for strict correction-stack calculation; sparse bins retain their sideband-counting policy."
            if raw_yield_ready
            else "The correction calculator has no accepted raw-yield value/stat/source/hash rows."
        ),
        (
            "Carry sparse-bin and validation caveats into the note and systematic policy."
            if raw_yield_ready
            else "Write the final raw-yield table only after canonical fits and validation pass."
        ),
    )
    add(
        "correction_stack_coupling",
        "promotion",
        "Raw-yield fields accepted by strict final correction-stack preflight",
        (
            "The strict final correction-stack preflight accepts raw-yield fields for all bins."
            if raw_yield_ready
            else "The final correction-stack audit still marks raw-yield fields as partial or blocked."
        ),
        [FINAL_CORRECTION_STACK_SCAFFOLD, FINAL_CROSS_SECTION_PREFLIGHT_REPORT, FINAL_CROSS_SECTION_PREFLIGHT_SUMMARY],
        "promoted_correction_stack_raw_yield_preflight" if raw_yield_ready else "blocked_correction_stack_raw_yield_preflight",
        "strict final-result preflight",
        (
            f"{stack_raw_yield['partial_evidence_bin_rows']} partial bins, "
            f"{stack_raw_yield['blocked_bin_rows']} blocked bins, "
            f"{stack_raw_yield['ready_bin_rows']} ready bins; "
            f"{stack_raw_yield['missing_required_field_count']} missing raw-yield fields"
        ),
        "promoted_raw_yield_ready_in_final_correction_stack"
        if raw_yield_ready
        else "blocked_raw_yield_not_ready_in_final_correction_stack",
        (
            "Closed: strict preflight consumes the promoted raw-yield fields."
            if raw_yield_ready
            else "Strict preflight cannot consume diagnostic-only raw-yield products."
        ),
        (
            "Keep final raw-yield provenance and sparse-bin caveats attached to the note."
            if raw_yield_ready
            else "Fill raw_yield, raw_yield_stat_unc, raw_yield_source, and raw_yield_sha256 for every final bin."
        ),
    )
    return rows


def draw_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.labelsize": 10,
            "figure.facecolor": "white",
            "axes.facecolor": "#fbfbf8",
            "axes.edgecolor": "#6f6f6f",
            "savefig.dpi": 180,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.6), constrained_layout=True)
    fig.suptitle("Raw-yield promotion-gate audit", fontsize=16, fontweight="bold")

    class_counts = Counter(gate_class(str(row["promotion_gate_status"])) for row in rows)
    labels = ["partial/diagnostic", "blocked", "promoted final"]
    values = [
        class_counts.get("partial/diagnostic", 0),
        class_counts.get("blocked", 0),
        int(summary["promoted_final_raw_yield_rows"]),
    ]
    ax = axes[0, 0]
    bars = ax.bar(labels, values, color=["#3b8c73", "#b34542", "#767676"], edgecolor="#333333")
    ax.set_ylabel("Gate rows")
    ax.set_ylim(0, max(values) + 2)
    ax.set_title("Promotion status")
    ax.grid(axis="y", color="#dddddd", linewidth=0.7)
    for bar, value in zip(bars, values, strict=True):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.15, str(value), ha="center", va="bottom")

    ax = axes[0, 1]
    fit_labels = [
        "fit rows",
        "converged rows",
        "caution rows",
        "stat-limited rows",
        "workspace-ready rows",
        "promoted rows",
    ]
    fit_values = [
        int(summary["fit_quality_audit_rows"]),
        int(summary["converged_rows"]),
        int(summary["caution_rows"]),
        int(summary["statistics_limited_rows"]),
        int(summary["workspace_ready_rows"]),
        int(summary["promoted_final_raw_yield_rows"]),
    ]
    colors = ["#2d6f8f", "#3b8c73", "#c08b2d", "#9067a9", "#767676", "#b34542"]
    bars = ax.bar(fit_labels, fit_values, color=colors, edgecolor="#333333")
    ax.set_ylabel("Rows")
    ax.set_title("Fit-quality diagnostics")
    ax.set_ylim(0, max(fit_values) + 2)
    ax.tick_params(axis="x", rotation=25)
    ax.grid(axis="y", color="#dddddd", linewidth=0.7)
    for bar, value in zip(bars, fit_values, strict=True):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.12, str(value), ha="center", va="bottom", fontsize=8)

    ax = axes[1, 0]
    stack_labels = ["partial raw-yield bins", "blocked raw-yield bins", "ready raw-yield bins"]
    stack_values = [
        int(summary["correction_stack_raw_yield_partial_bins"]),
        int(summary["correction_stack_raw_yield_blocked_bins"]),
        int(summary["correction_stack_raw_yield_ready_bins"]),
    ]
    bars = ax.barh(np.arange(len(stack_labels)), stack_values, color=["#c08b2d", "#b34542", "#767676"])
    ax.set_yticks(np.arange(len(stack_labels)))
    ax.set_yticklabels([wrap_label(label, 28) for label in stack_labels], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Final correction-stack bins")
    ax.set_title("Strict preflight raw-yield state")
    ax.set_xlim(0, max(stack_values) + 2)
    ax.grid(axis="x", color="#dddddd", linewidth=0.7)
    for bar, value in zip(bars, stack_values, strict=True):
        ax.text(value + 0.15, bar.get_y() + bar.get_height() / 2, str(value), va="center")

    ax = axes[1, 1]
    ax.axis("off")
    remaining = list(summary.get("remaining_blockers", []))
    optional = list(summary.get("final_raw_yield_reviewer_optional_followups", []))
    remaining_lines = (
        [f"  {textwrap.fill(item, 52)}" for item in remaining]
        if remaining
        else ["  none for the strict 18-bin raw-yield table"]
    )
    optional_lines = (
        [f"  {textwrap.fill(item, 52)}" for item in optional[:1]]
        if optional
        else ["  none"]
    )
    text_lines = [
        "Gate conclusion:",
        f"  {summary['gate_rows']} gates tested; {summary['partial_or_diagnostic_gate_rows']} diagnostic gates;",
        f"  {summary['blocked_promotion_gate_rows']} blocked gates; {summary['promoted_final_raw_yield_rows']} promoted rows.",
        "",
        "Final reviewer package:",
        f"  toys {summary['final_raw_yield_reviewer_toy_rows']} rows x {summary['final_raw_yield_reviewer_toy_trials_per_bin']} trials;",
        f"  max toy width/stat {float(summary['final_raw_yield_reviewer_max_toy_std_over_stat_unc']):.3g}",
        f"  systematic variations {summary['final_raw_yield_reviewer_systematic_variation_rows']};",
        f"  max envelope/stat {float(summary['final_raw_yield_reviewer_max_systematic_envelope_over_stat_unc']):.3g}",
        f"  MC proxy rows {summary['final_raw_yield_reviewer_mc_proxy_rows']}",
        "",
        "Remaining blockers:",
        *remaining_lines,
        "",
        "Optional/policy-limited:",
        *optional_lines,
    ]
    ax.text(
        0.02,
        0.98,
        "\n".join(text_lines),
        va="top",
        ha="left",
        fontsize=10,
        linespacing=1.25,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#ffffff", "edgecolor": "#bfbfbf"},
    )

    fig.savefig(OUT_DASHBOARD)
    plt.close(fig)


def build_summary(rows: list[dict[str, object]], sources: dict[str, Path]) -> dict[str, object]:
    fit_summary = read_json(RAW_YIELD_FIT_QUALITY_SUMMARY)
    validation_summary = read_json(RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY)
    local_topology_summary = read_json(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY)
    upc_highpt_peak_summary = read_json(UPC_HIGHPT_D0_PEAK_SUMMARY)
    local_systematic_scan_summary = read_json(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY)
    local_systematic_envelope_summary = read_json(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY
    )
    canonical_summary = read_json(VANDERBILT_CANONICAL_SUMMARY)
    final_roofit_package_summary = read_json(FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY)
    final_reviewer_summary = read_json(FINAL_RAW_YIELD_REVIEWER_ESCALATION_SUMMARY)
    stack_raw_yield = raw_yield_preflight_counts(
        read_csv(FINAL_CORRECTION_STACK_SCAFFOLD),
        read_csv(FINAL_CROSS_SECTION_PREFLIGHT_REPORT),
    )
    raw_yield_ready = (
        int(stack_raw_yield["ready_bin_rows"]) == 18
        and int(stack_raw_yield["missing_required_field_count"]) == 0
    )
    statuses = [str(row["promotion_gate_status"]) for row in rows]
    source_summaries = {name: rel(path) for name, path in sources.items()}
    source_sha256 = {f"{name}_sha256": sha256(path) for name, path in sources.items()}
    final_reviewer_ready = (
        final_reviewer_summary.get("status")
        == "final_raw_yield_reviewer_escalation_package_ready"
        and bool(final_reviewer_summary.get("strict_raw_yield_table_supported", False))
    )
    remaining_blockers = [
        *(
            []
            if canonical_summary.get("status") == "complete_final_manifest_ready"
            else ["canonical full forest or accepted final skim"]
        ),
        *(
            []
            if final_roofit_package_summary.get("status") == "final_roofit_package_ready"
            else ["RooFit-compatible saved workspaces"]
        ),
        *(
            []
            if final_reviewer_ready
            else [
                "accepted MC-derived swapped template",
                "pull/goodness and toy/bootstrap validation package",
                "alternate mass range, binning, and model systematic refits",
            ]
        ),
    ]
    if not raw_yield_ready:
        remaining_blockers.extend(
            [
                "promoted final raw-yield table with source hashes",
                "strict correction-stack raw-yield preflight fields",
            ]
        )
    return {
        "accepted_scope_requested": (
            "Raw-yield promotion-gate audit from reduced-table mass-fit diagnostics; "
            "not a final raw-yield table or RooFit workspace package."
        ),
        "gate_rows": len(rows),
        "partial_or_diagnostic_gate_rows": sum(status.startswith("partial") for status in statuses),
        "blocked_promotion_gate_rows": sum(status.startswith("blocked") for status in statuses),
        "promoted_final_raw_yield_rows": int(stack_raw_yield["ready_bin_rows"])
        if raw_yield_ready
        else fit_summary["promoted_raw_yield_rows"],
        "promotion_status": PROMOTION_STATUS_READY if raw_yield_ready else PROMOTION_STATUS,
        "fit_quality_audit_rows": fit_summary["audit_rows"],
        "converged_rows": fit_summary["converged_rows"],
        "caution_rows": fit_summary["caution_rows"],
        "statistics_limited_rows": fit_summary["statistics_limited_rows"],
        "workspace_ready_rows": fit_summary["workspace_ready_rows"],
        "canonical_manifest_status": canonical_summary["status"],
        "canonical_manifest_root_files": canonical_summary["observed_expected_root_files"],
        "canonical_manifest_coverage_fraction": canonical_summary["coverage_fraction"],
        "final_roofit_package_status": final_roofit_package_summary["status"],
        "final_roofit_package_promotion_status": final_roofit_package_summary["promotion_status"],
        "final_roofit_package_workspaces_created": final_roofit_package_summary.get(
            "workspaces_created", 0
        ),
        "final_roofit_package_fits_converged": final_roofit_package_summary.get(
            "fits_converged", 0
        ),
        "final_roofit_package_fits_skipped_low_entries": final_roofit_package_summary.get(
            "fits_skipped_low_entries", 0
        ),
        "final_roofit_package_blocking_reasons": final_roofit_package_summary.get(
            "blocking_reasons", []
        ),
        "final_raw_yield_reviewer_escalation_status": final_reviewer_summary.get("status", ""),
        "final_raw_yield_reviewer_escalation_promotion_status": final_reviewer_summary.get(
            "promotion_status", ""
        ),
        "final_raw_yield_reviewer_strict_table_supported": bool(
            final_reviewer_summary.get("strict_raw_yield_table_supported", False)
        ),
        "final_raw_yield_reviewer_goodness_rows": final_reviewer_summary.get(
            "goodness_rows", 0
        ),
        "final_raw_yield_reviewer_toy_rows": final_reviewer_summary.get("toy_rows", 0),
        "final_raw_yield_reviewer_toy_trials_per_bin": final_reviewer_summary.get(
            "toy_trials_per_bin", 0
        ),
        "final_raw_yield_reviewer_max_toy_std_over_stat_unc": final_reviewer_summary.get(
            "max_toy_std_over_stat_unc", 0.0
        ),
        "final_raw_yield_reviewer_systematic_variation_rows": final_reviewer_summary.get(
            "systematic_variation_rows", 0
        ),
        "final_raw_yield_reviewer_max_systematic_envelope_over_stat_unc": (
            final_reviewer_summary.get("max_systematic_envelope_over_stat_unc", 0.0)
        ),
        "final_raw_yield_reviewer_rows_systematic_envelope_gt_stat_unc": (
            final_reviewer_summary.get("rows_systematic_envelope_gt_stat_unc", 0)
        ),
        "final_raw_yield_reviewer_mc_proxy_status": final_reviewer_summary.get(
            "mc_swapped_template_proxy_status", ""
        ),
        "final_raw_yield_reviewer_mc_proxy_rows": final_reviewer_summary.get(
            "mc_swapped_template_proxy_rows", 0
        ),
        "final_raw_yield_reviewer_policy_limited_items": final_reviewer_summary.get(
            "policy_limited_reviewer_items", []
        ),
        "final_raw_yield_reviewer_optional_followups": final_reviewer_summary.get(
            "remaining_optional_review_followups", []
        ),
        "min_fit_range_candidates": fit_summary["min_fit_range_candidates"],
        "max_fit_range_candidates": fit_summary["max_fit_range_candidates"],
        "max_relative_signal_uncertainty": fit_summary["max_relative_signal_uncertainty"],
        "diagnostic_validation_rows": validation_summary["validation_rows"],
        "diagnostic_validation_toy_trials_requested_total": validation_summary[
            "toy_trials_requested_total"
        ],
        "diagnostic_validation_toy_trials_converged_total": validation_summary[
            "toy_trials_converged_total"
        ],
        "diagnostic_validation_rows_model_spread_gt_stat_unc": validation_summary[
            "rows_model_spread_gt_stat_unc"
        ],
        "diagnostic_validation_max_model_spread_over_stat_unc": validation_summary[
            "max_model_spread_over_stat_unc"
        ],
        "diagnostic_validation_median_toy_width_over_stat_unc": validation_summary[
            "median_toy_yield_std_over_nominal_unc"
        ],
        "local_topology_raw_yield_bin_rows": local_topology_summary["bin_rows"],
        "local_topology_raw_yield_gammaN_rows": local_topology_summary["gammaN_rows"],
        "local_topology_raw_yield_Ngamma_rows": local_topology_summary["Ngamma_rows"],
        "local_topology_raw_yield_converged_rows": local_topology_summary["converged_rows"],
        "local_topology_raw_yield_statistics_limited_rows": local_topology_summary[
            "statistics_limited_rows"
        ],
        "local_topology_raw_yield_too_sparse_fit_rows": local_topology_summary[
            "too_sparse_fit_rows"
        ],
        "local_topology_raw_yield_min_fit_range_candidates": local_topology_summary[
            "min_fit_range_candidates"
        ],
        "local_topology_raw_yield_max_fit_range_candidates": local_topology_summary[
            "max_fit_range_candidates"
        ],
        "local_topology_raw_yield_max_relative_signal_uncertainty": local_topology_summary[
            "max_relative_signal_uncertainty"
        ],
        "upc_highpt_d0_peak_selected_candidates": upc_highpt_peak_summary[
            "combined_selected_candidates"
        ],
        "upc_highpt_d0_peak_signal_yield": upc_highpt_peak_summary["fit"]["signal_yield"],
        "upc_highpt_d0_peak_signal_yield_stat_unc": upc_highpt_peak_summary["fit"][
            "signal_yield_stat_unc"
        ],
        "upc_highpt_d0_peak_mean_GeV": upc_highpt_peak_summary["fit"]["signal_mean_GeV"],
        "upc_highpt_d0_peak_chi2_ndof": upc_highpt_peak_summary["fit"]["chi2_ndof"],
        "upc_highpt_d0_peak_validation_status": upc_highpt_peak_summary[
            "diagnostic_validation"
        ]["validation_status"],
        "upc_highpt_d0_peak_toy_convergence_fraction": upc_highpt_peak_summary[
            "diagnostic_validation"
        ]["toy_convergence_fraction"],
        "upc_highpt_d0_peak_model_spread_rel": upc_highpt_peak_summary["diagnostic_validation"][
            "model_spread_rel"
        ],
        "local_topology_systematic_scan_variation_rows": local_systematic_scan_summary[
            "variation_rows"
        ],
        "local_topology_systematic_scan_converged_rows": local_systematic_scan_summary[
            "converged_variation_rows"
        ],
        "local_topology_systematic_scan_failed_rows": local_systematic_scan_summary[
            "failed_variation_rows"
        ],
        "local_topology_systematic_scan_stable_rows": local_systematic_scan_summary[
            "stable_variation_rows"
        ],
        "local_topology_systematic_scan_large_shift_rows": local_systematic_scan_summary[
            "large_relative_shift_rows"
        ],
        "local_topology_systematic_scan_rows_shift_gt_two_stat": local_systematic_scan_summary[
            "rows_shift_gt_two_nominal_stat_unc"
        ],
        "local_topology_systematic_scan_max_abs_relative_shift": local_systematic_scan_summary[
            "max_abs_relative_shift_non_nominal"
        ],
        "local_topology_systematic_envelope_rows": local_systematic_envelope_summary["bin_rows"],
        "local_topology_systematic_envelope_nominal_converged_rows": local_systematic_envelope_summary[
            "bins_with_nominal_converged"
        ],
        "local_topology_systematic_envelope_large_relative_rows": local_systematic_envelope_summary[
            "large_relative_envelope_rows"
        ],
        "local_topology_systematic_envelope_statistics_limited_rows": local_systematic_envelope_summary[
            "statistics_limited_envelope_rows"
        ],
        "local_topology_systematic_envelope_rows_shift_gt_two_stat": local_systematic_envelope_summary[
            "rows_shift_gt_two_nominal_stat_unc"
        ],
        "local_topology_systematic_envelope_max_abs_relative": local_systematic_envelope_summary[
            "max_abs_relative_delta"
        ],
        "correction_stack_raw_yield_partial_bins": int(stack_raw_yield["partial_evidence_bin_rows"]),
        "correction_stack_raw_yield_blocked_bins": int(stack_raw_yield["blocked_bin_rows"]),
        "correction_stack_raw_yield_ready_bins": int(stack_raw_yield["ready_bin_rows"]),
        "correction_stack_raw_yield_missing_fields": int(stack_raw_yield["missing_required_field_count"]),
        "blocked_gate_ids": [
            str(row["gate_id"]) for row in rows if str(row["promotion_gate_status"]).startswith("blocked")
        ],
        "partial_or_diagnostic_gate_ids": [
            str(row["gate_id"]) for row in rows if str(row["promotion_gate_status"]).startswith("partial")
        ],
        "source_summaries": source_summaries,
        "source_sha256": source_sha256,
        "outputs": {
            "audit_csv": rel(OUT_CSV),
            "summary_json": rel(OUT_SUMMARY),
            "dashboard_png": rel(OUT_DASHBOARD),
        },
        "remaining_blockers": remaining_blockers,
    }


def main() -> None:
    sources = {
        "raw_yield_fit_quality_summary": RAW_YIELD_FIT_QUALITY_SUMMARY,
        "raw_yield_fit_quality_audit": RAW_YIELD_FIT_QUALITY_AUDIT,
        "raw_yield_diagnostic_validation_summary": RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY,
        "raw_yield_diagnostic_validation_csv": RAW_YIELD_DIAGNOSTIC_VALIDATION_CSV,
        "raw_yield_diagnostic_validation_dashboard": RAW_YIELD_DIAGNOSTIC_VALIDATION_DASHBOARD,
        "local_d0_skim_topology_raw_yield_summary": LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY,
        "local_d0_skim_topology_raw_yield_csv": LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_CSV,
        "local_d0_skim_topology_raw_yield_fit_objects": LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_FIT_OBJECTS,
        "local_d0_skim_topology_raw_yield_dashboard": LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_DASHBOARD,
        "upc_highpt_d0_peak_summary": UPC_HIGHPT_D0_PEAK_SUMMARY,
        "upc_highpt_d0_peak_csv": UPC_HIGHPT_D0_PEAK_CSV,
        "upc_highpt_d0_peak_png": UPC_HIGHPT_D0_PEAK_PNG,
        "upc_highpt_d0_peak_pdf": UPC_HIGHPT_D0_PEAK_PDF,
        "local_d0_skim_topology_raw_yield_systematic_scan_summary": (
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY
        ),
        "local_d0_skim_topology_raw_yield_systematic_scan_csv": (
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_CSV
        ),
        "local_d0_skim_topology_raw_yield_systematic_scan_dashboard": (
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_DASHBOARD
        ),
        "local_d0_skim_topology_raw_yield_systematic_envelope_summary": (
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY
        ),
        "local_d0_skim_topology_raw_yield_systematic_envelope_csv": (
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_CSV
        ),
        "local_d0_skim_topology_raw_yield_systematic_envelope_dashboard": (
            LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_DASHBOARD
        ),
        "raw_yield_all_bin_summary": RAW_YIELD_ALL_BIN_SUMMARY,
        "raw_yield_fit_objects": RAW_YIELD_FIT_OBJECTS,
        "vanderbilt_canonical_final_manifest": VANDERBILT_CANONICAL_FINAL_MANIFEST,
        "vanderbilt_canonical_summary": VANDERBILT_CANONICAL_SUMMARY,
        "final_roofit_raw_yield_package_summary": FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY,
        "final_roofit_raw_yield_package_audit": FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT,
        "final_raw_yield_input_promotion_summary": FINAL_RAW_YIELD_INPUT_PROMOTION_SUMMARY,
        "final_raw_yield_input_promotion_audit": FINAL_RAW_YIELD_INPUT_PROMOTION_AUDIT,
        "final_raw_yield_reviewer_escalation_summary": FINAL_RAW_YIELD_REVIEWER_ESCALATION_SUMMARY,
        "final_raw_yield_reviewer_escalation_audit": FINAL_RAW_YIELD_REVIEWER_ESCALATION_AUDIT,
        "final_raw_yield_reviewer_escalation_brief": FINAL_RAW_YIELD_REVIEWER_ESCALATION_BRIEF,
        "final_raw_yield_pull_goodness_audit": FINAL_RAW_YIELD_PULL_GOODNESS_AUDIT,
        "final_raw_yield_toy_bootstrap_audit": FINAL_RAW_YIELD_TOY_BOOTSTRAP_AUDIT,
        "final_raw_yield_systematic_refit_envelope": FINAL_RAW_YIELD_SYSTEMATIC_REFIT_ENVELOPE,
        "final_raw_yield_systematic_refit_variations": FINAL_RAW_YIELD_SYSTEMATIC_REFIT_VARIATIONS,
        "final_raw_yield_mc_swapped_template_proxy": FINAL_RAW_YIELD_MC_SWAPPED_TEMPLATE_PROXY,
        "final_raw_yield_reviewer_escalation_dashboard": FINAL_RAW_YIELD_REVIEWER_ESCALATION_DASHBOARD,
        "final_correction_stack_scaffold": FINAL_CORRECTION_STACK_SCAFFOLD,
        "final_cross_section_preflight_report": FINAL_CROSS_SECTION_PREFLIGHT_REPORT,
        "final_cross_section_preflight_summary": FINAL_CROSS_SECTION_PREFLIGHT_SUMMARY,
    }
    for path in sources.values():
        if not path.exists():
            raise FileNotFoundError(path)

    fit_summary = read_json(RAW_YIELD_FIT_QUALITY_SUMMARY)
    validation_summary = read_json(RAW_YIELD_DIAGNOSTIC_VALIDATION_SUMMARY)
    local_topology_summary = read_json(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SUMMARY)
    upc_highpt_peak_summary = read_json(UPC_HIGHPT_D0_PEAK_SUMMARY)
    local_systematic_scan_summary = read_json(LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_SCAN_SUMMARY)
    local_systematic_envelope_summary = read_json(
        LOCAL_D0_SKIM_TOPOLOGY_RAW_YIELD_SYSTEMATIC_ENVELOPE_SUMMARY
    )
    canonical_summary = read_json(VANDERBILT_CANONICAL_SUMMARY)
    final_roofit_package_summary = read_json(FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY)
    final_reviewer_summary = read_json(FINAL_RAW_YIELD_REVIEWER_ESCALATION_SUMMARY)
    fit_rows = read_csv(RAW_YIELD_FIT_QUALITY_AUDIT)
    stack_raw_yield = raw_yield_preflight_counts(
        read_csv(FINAL_CORRECTION_STACK_SCAFFOLD),
        read_csv(FINAL_CROSS_SECTION_PREFLIGHT_REPORT),
    )
    preflight_summary = read_json(FINAL_CROSS_SECTION_PREFLIGHT_SUMMARY)

    rows = build_rows(
        fit_summary,
        fit_rows,
        validation_summary,
        local_topology_summary,
        upc_highpt_peak_summary,
        local_systematic_scan_summary,
        local_systematic_envelope_summary,
        canonical_summary,
        final_roofit_package_summary,
        final_reviewer_summary,
        stack_raw_yield,
        preflight_summary,
    )
    summary = build_summary(rows, sources)
    draw_dashboard(rows, summary)
    summary["outputs"]["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)

    write_csv(OUT_CSV, rows)
    summary["outputs"]["audit_csv_sha256"] = sha256(OUT_CSV)
    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
