#!/usr/bin/env python3
"""Build the prompt-fraction/DCA promotion-gate audit.

The audit reconciles the existing local truth-composition, DCA-readout, proxy-fit,
signal-MC manifest, and D0 pT/y reweighting diagnostics.  It is deliberately a
promotion gate, not a prompt-fraction correction.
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
PLOT_DIR = WORKDIR / "plots" / "figure_050_052"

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
    PLOT_DIR / "local_d0_skim_topology_dca_prompt_fraction_fit_diagnostic.png"
)
FINAL_DCA_TEMPLATE_BRANCH_SUMMARY = NOTE_DIR / "final_dca_template_branch_readiness_summary.json"
FINAL_DCA_TEMPLATE_BRANCH_AUDIT = NOTE_DIR / "final_dca_template_branch_readiness_audit.csv"
LOCAL_PTHAT0_REWEIGHT_SUMMARY = DERIVED_DIR / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.json"
PTHAT_STITCHING_SUMMARY = NOTE_DIR / "final_mc_pthat_stitching_audit_summary.json"
TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY = (
    DERIVED_DIR / "twiki_2024_official_mc_manifest_summary.json"
)
SIGNAL_MC_MANIFEST_DECISION_SUMMARY = DERIVED_DIR / "signal_mc_manifest_decision_summary.json"
SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY = (
    DERIVED_DIR / "signal_mc_production_identity_reconciliation_summary.json"
)

OUT_CSV = NOTE_DIR / "prompt_fraction_dca_promotion_gate_audit.csv"
OUT_SUMMARY = NOTE_DIR / "prompt_fraction_dca_promotion_gate_summary.json"
OUT_DASHBOARD = PLOT_DIR / "prompt_fraction_dca_promotion_gate_dashboard.png"

PROMOTION_STATUS = "prompt_fraction_dca_promotion_gate_only_not_final_inputs"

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


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=GATE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def gate_class(status: str) -> str:
    if status.startswith("partial"):
        return "partial/diagnostic"
    if status.startswith("blocked"):
        return "blocked"
    return "other"


def wrap_label(label: str, width: int = 28) -> str:
    return "\n".join(textwrap.wrap(label, width=width, break_long_words=False))


def build_rows(
    prompt: dict[str, object],
    dca_template: dict[str, object],
    dca_fit: dict[str, object],
    topology_dca_fit: dict[str, object],
    final_dca_branch: dict[str, object],
    reweighting: dict[str, object],
    pthat_stitching: dict[str, object],
    twiki_manifest: dict[str, object],
    manifest: dict[str, object],
    production_identity: dict[str, object],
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
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": gap,
                "next_action": action,
            }
        )

    add(
        "truth_composition_diagnostic",
        "truth_composition",
        "Truth prompt/feeddown bookkeeping for signal MC",
        "Local capped pThat0 prompt/nonprompt BeamA/B skims provide truth-composition bookkeeping.",
        [LOCAL_PTHAT0_PROMPT_SUMMARY, LOCAL_PTHAT0_PROMPT_CSV],
        "partial_local_truth_composition",
        "local pThat0 candidate-filtered signal MC",
        (
            f"{prompt['bin_rows']} rows, {prompt['combined_classified_signal_candidates']} classified, "
            f"truth prompt fraction {float(prompt['combined_prompt_fraction']):.4f}"
        ),
        "partial_local_pthat0_truth_not_prompt_fraction_correction",
        "Truth composition alone is not a sideband-subtracted DCA prompt-fraction fit.",
        "Use it only as label/bookkeeping evidence while deriving the accepted template fit.",
    )
    add(
        "dca_branch_coverage",
        "dca_readout",
        "DCA/displacement branch readout for data and MC templates",
        "The local reduced data and MC skims expose Dip3D and companion displacement branches.",
        [LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY, LOCAL_PTHAT0_DCA_TEMPLATE_CSV, LOCAL_PTHAT0_DCA_TEMPLATE_HIST],
        "partial_dca_branch_readout",
        "local reduced data plus capped pThat0 MC",
        (
            f"{dca_template['branch_coverage_files_with_all_dca_branches']}/"
            f"{dca_template['branch_coverage_files']} files, "
            f"{dca_template['summary_rows']} summary rows, {dca_template['histogram_rows']} histogram rows"
        ),
        "partial_dca_branch_readout_not_final_observable",
        "Dip3D is a local proxy/readiness observable, not an accepted final DCA template definition.",
        "Freeze the final DCA observable and template variable definition in the analysis contract.",
    )
    final_dls3d_ready = str(final_dca_branch.get("status", "")).startswith("final_dls3d_template")
    add(
        "final_source_dls3d_branch_readiness",
        "dca_readout",
        "Final-source DLS3D branch readout for data and official MC",
        (
            "The final canonical data skim and all four official 2024 Twiki prompt/nonprompt "
            "MC sources expose the branches needed for DLS3D templates."
            if final_dls3d_ready
            else "The final-source DCA branch audit has at least one unresolved input blocker."
        ),
        [FINAL_DCA_TEMPLATE_BRANCH_SUMMARY, FINAL_DCA_TEMPLATE_BRANCH_AUDIT],
        (
            "partial_final_source_dls3d_ready_dip3d_missing_in_data"
            if final_dls3d_ready
            else "blocked_final_source_dca_branch_inputs"
        ),
        "final canonical data and official Twiki 2024 prompt/nonprompt MC",
        (
            f"{final_dca_branch.get('data_files_dls3d_ready', 0)}/"
            f"{final_dca_branch.get('data_files_probed', 0)} probed data files DLS3D-ready; "
            f"{final_dca_branch.get('mc_input_rows_dls3d_ready', 0)}/"
            f"{final_dca_branch.get('mc_input_rows_probed', 0)} MC inputs DLS3D-ready; "
            f"recommended observable {final_dca_branch.get('recommended_template_observable', '')}"
        ),
        (
            "partial_final_dls3d_branch_inputs_ready_not_prompt_fraction_fit"
            if final_dls3d_ready
            else "blocked_missing_final_dca_template_branch_inputs"
        ),
        (
            "Final data do not carry Dip3D/Dip3derr; the ready final observable is "
            "DLS3D = DsvpvDistance/DsvpvDisErr."
            if final_dls3d_ready
            else "One or more final data/MC inputs lacks the branches needed to form the template observable."
        ),
        (
            "Build final DLS3D templates and a sideband-treated prompt-fraction fit, or reforest "
            "only if strict Dip3D/IP3D is required."
        ),
    )
    add(
        "selected_data_dca_shape",
        "data_shape",
        "Background-treated data DCA distribution",
        "Selected data candidates have a populated local DCA-proxy shape.",
        [LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY, LOCAL_PTHAT0_DCA_TEMPLATE_HIST],
        "partial_background_contaminated_data_shape",
        "selected candidates before sideband subtraction",
        f"{dca_template['data_selected_candidates_total']} selected data candidates",
        "partial_selected_data_shape_not_sideband_subtracted",
        "The selected-candidate DCA shape includes combinatorial background.",
        "Derive a sideband-subtracted DCA distribution or perform a simultaneous mass-DCA fit.",
    )
    add(
        "mc_prompt_feeddown_templates",
        "mc_templates",
        "Accepted prompt/feeddown MC DCA templates",
        "Local prompt/feeddown template populations are available from capped pThat0 MC.",
        [LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY, LOCAL_PTHAT0_DCA_TEMPLATE_HIST],
        "partial_pthat0_proxy_templates",
        "local pThat0, not final-source validated, unreweighted",
        (
            f"{dca_template['mc_truth_prompt_template_candidates']} prompt-template and "
            f"{dca_template['mc_truth_feeddown_template_candidates']} feeddown-template candidates"
        ),
        "partial_pthat0_proxy_templates_not_final_templates",
        "Templates are local pThat0-only, candidate-filtered, not final-source validated, and not D0 pT/y reweighted.",
        "Build the template inputs from the final lxplus-validated 2024 Twiki sources and final reweighting scheme.",
    )
    add(
        "proxy_template_fit",
        "fit_diagnostic",
        "Diagnostic data/template fit closure",
        "A constrained six-bin Dip3D proxy fit exercises the prompt/feeddown fitting machinery.",
        [LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY, LOCAL_PTHAT0_DCA_PROMPT_FIT_CSV],
        "partial_proxy_template_fit",
        "local proxy fit, not correction input",
        (
            f"{dca_fit['fit_rows']} fit rows, weighted prompt fraction "
            f"{float(dca_fit['weighted_fitted_prompt_fraction']):.4f}, "
            f"{dca_fit['sparse_or_poor_fit_rows']} sparse/poor rows, "
            f"max chi2-like/ndf {float(dca_fit['max_chi2_like_per_ndf']):.1f}"
        ),
        "partial_proxy_fit_has_sparse_or_poor_bins",
        "Four of six bins are sparse or poorly closed, and the worst diagnostic chi2-like/ndf is large.",
        "Use the proxy fit as workflow evidence only; replace it with the final validated template fit.",
    )
    add(
        "topology_proxy_template_fit",
        "fit_diagnostic",
        "Topology-binned diagnostic data/template fit coverage",
        (
            "A local D0-skim Dip3D proxy fit now exercises the prompt/feeddown template "
            "machinery in all 18 final topology bins."
        ),
        [
            LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY,
            LOCAL_TOPOLOGY_DCA_PROMPT_FIT_CSV,
            LOCAL_TOPOLOGY_DCA_PROMPT_FIT_PLOT,
        ],
        "partial_topology_proxy_template_fit",
        "local D0 skim, final topology-bin shape",
        (
            f"{topology_dca_fit['bin_rows']}/18 bins; "
            f"{topology_dca_fit['bins_with_fit']} finite fits; "
            f"{topology_dca_fit['diagnostic_fit_available_rows']} diagnostic-fit-available rows; "
            f"{topology_dca_fit['sparse_or_poor_fit_rows']} sparse/poor rows"
        ),
        "partial_topology_proxy_fit_all_sparse_or_poor",
        (
            "The final-bin-shape fit plumbing is present, but all topology-bin fits are "
            "sparse or poor-closure diagnostics."
        ),
        "Replace the topology proxy fit with the accepted sideband/mass-DCA fit and final templates.",
    )
    add(
        "sideband_or_mass_dca_fit",
        "data_background",
        "Sideband-subtracted or simultaneous mass-DCA prompt-fraction fit",
        "No accepted sideband-subtracted DCA shape or simultaneous mass-DCA fit product is present.",
        [LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY],
        "blocked_missing_sideband_or_mass_dca_fit",
        "final data-background treatment",
        "0 promoted sideband-subtracted or simultaneous mass-DCA fit inputs",
        "blocked_missing_sideband_or_simultaneous_mass_dca_fit",
        "Selected-data proxy fits cannot remove combinatorial background.",
        "Produce the accepted data-background treatment and repeat the prompt/feeddown fit per final bin.",
    )
    add(
        "accepted_dca_observable_model",
        "fit_model",
        "Accepted DCA observable, binning, and fit model",
        "The final branch audit supports a DLS3D observable, but no final model sidecar is promoted.",
        [FINAL_DCA_TEMPLATE_BRANCH_SUMMARY, LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY, LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY],
        "blocked_missing_accepted_dca_model",
        "analysis-contract fit definition",
        f"recommended observable {final_dca_branch.get('recommended_template_observable', 'unresolved')}; 0 promoted final model files",
        "blocked_missing_accepted_dca_observable_and_model",
        "The template observable, fit constraints, and systematic variations are not frozen as final inputs.",
        "Record the final DCA-template definition, constraints, binning, and uncertainty variations.",
    )
    add(
        "signal_mc_manifest_stitching",
        "mc_manifest",
        "Validated final-source prompt/feeddown templates",
        "The 2024 forced-D0 source manifest and lxplus forest access are final/validated, but prompt/feeddown template production is not final.",
        [
            FINAL_DCA_TEMPLATE_BRANCH_SUMMARY,
            TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY,
            SIGNAL_MC_MANIFEST_DECISION_SUMMARY,
            SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY,
            PTHAT_STITCHING_SUMMARY,
        ],
        "blocked_missing_validated_frozen_source_templates",
        "final lxplus-validated 2024 Twiki sources plus legacy pThat context",
        (
            f"{twiki_manifest['final_official_signal_mc_source_rows']} final official source rows, "
            f"{twiki_manifest['lxplus_validated_forest_source_rows']} lxplus-validated forest rows, "
            f"{twiki_manifest['promoted_final_efficiency_rows']} promoted efficiency rows, "
            f"{production_identity['large_production_like_candidate_rows']} large-production-like rows, "
            f"legacy stitching status {pthat_stitching['promotion_status']}"
        ),
        "blocked_missing_validated_frozen_source_prompt_feeddown_templates",
        "The source manifest and forest access are validated, but final prompt/feeddown templates, denominators, reweighting, and hashes are not produced.",
        "Build prompt/feeddown templates from the validated final sources with final D0 pT/y reweighting and closure.",
    )
    add(
        "d0_pt_y_template_reweighting",
        "template_reweighting",
        "D0 pT/y reweighted prompt/feeddown templates",
        "A local D0 pT/|y| shape diagnostic exists, but it is not the final template reweighting product.",
        [LOCAL_PTHAT0_REWEIGHT_SUMMARY],
        "blocked_missing_final_template_reweighting",
        "diagnostic BeamA pThat0 shape ratio only",
        (
            f"{reweighting['bin_rows']} diagnostic bins, "
            f"{reweighting['data_selected_candidates_total']} data candidates, "
            f"{reweighting['mc_signal_candidates_total']} MC candidates, "
            f"weights {float(reweighting['diagnostic_weight_min']):.3f}-"
            f"{float(reweighting['diagnostic_weight_max']):.3f}"
        ),
        "blocked_missing_final_d0_pt_y_reweighted_templates",
        "The diagnostic is background-contaminated, BeamA pThat0-only, unstitched, and not propagated.",
        "Apply the accepted D0 pT/y reweighting to final prompt/feeddown template inputs.",
    )
    add(
        "closure_systematics",
        "systematics",
        "Prompt-fraction closure and systematic variations",
        "No promoted closure, alternate-template, fit-range, or sideband/systematic products are present.",
        [LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY],
        "blocked_missing_closure_systematics",
        "systematic propagation",
        "0 promoted closure/systematic variation tables",
        "blocked_missing_prompt_fraction_closure_and_systematics",
        "The diagnostic fit has known sparse and poor-closure bins and no uncertainty propagation.",
        "Run closure tests and propagate systematic variations into bin-level prompt-fraction uncertainties.",
    )
    add(
        "bin_by_bin_prompt_fraction_table",
        "final_table",
        "Promoted bin-by-bin prompt-fraction correction table",
        "No final prompt-fraction table is available for the correction stack.",
        [LOCAL_PTHAT0_PROMPT_SUMMARY, LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY],
        "blocked_missing_final_prompt_fraction_table",
        "final correction-stack input",
        "0 promoted final prompt-fraction rows",
        "blocked_missing_bin_by_bin_prompt_fraction_table",
        "The correction calculator has no accepted prompt-fraction value or uncertainty per final bin.",
        "Write the final table only after the accepted fit, reweighting, closure, and systematic steps pass.",
    )
    add(
        "final_correction_stack_promotion",
        "promotion",
        "Correction-stack promotion decision for prompt fraction",
        "All available prompt-fraction artifacts remain diagnostic or promotion-gate evidence.",
        [
            LOCAL_PTHAT0_PROMPT_SUMMARY,
            LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY,
            LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY,
            LOCAL_PTHAT0_REWEIGHT_SUMMARY,
        ],
        "blocked_zero_promoted_final_inputs",
        "strict final-result preflight",
        "0 promoted final prompt-fraction inputs",
        "blocked_zero_promoted_prompt_fraction_inputs",
        "The final cross-section preflight cannot consume diagnostic prompt-fraction sidecars.",
        "Keep the final cross-section blocked until a promoted prompt-fraction correction table is supplied.",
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

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.7), constrained_layout=True)
    fig.suptitle("Prompt-fraction/DCA promotion-gate audit", fontsize=16, fontweight="bold")

    class_counts = Counter(gate_class(str(row["promotion_gate_status"])) for row in rows)
    labels = ["partial/diagnostic", "blocked", "promoted final"]
    values = [
        class_counts.get("partial/diagnostic", 0),
        class_counts.get("blocked", 0),
        int(summary["promoted_final_input_rows"]),
    ]
    colors = ["#3b8c73", "#b34542", "#767676"]
    ax = axes[0, 0]
    bars = ax.bar(labels, values, color=colors, edgecolor="#333333", linewidth=0.8)
    ax.set_ylabel("Gate rows")
    ax.set_ylim(0, max(values) + 2)
    ax.set_title("Promotion status")
    ax.grid(axis="y", color="#dddddd", linewidth=0.7)
    for bar, value in zip(bars, values, strict=True):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.15, str(value), ha="center", va="bottom")

    group_status: dict[str, Counter[str]] = {}
    for row in rows:
        group = str(row["gate_group"])
        group_status.setdefault(group, Counter())[gate_class(str(row["promotion_gate_status"]))] += 1
    groups = list(group_status)
    partial = [group_status[group].get("partial/diagnostic", 0) for group in groups]
    blocked = [group_status[group].get("blocked", 0) for group in groups]
    y = np.arange(len(groups))
    ax = axes[0, 1]
    ax.barh(y, partial, color="#3b8c73", label="partial")
    ax.barh(y, blocked, left=partial, color="#b34542", label="blocked")
    ax.set_yticks(y)
    ax.set_yticklabels([wrap_label(group.replace("_", " "), 22) for group in groups], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Gate rows")
    ax.set_title("Gate group map")
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    ax.grid(axis="x", color="#dddddd", linewidth=0.7)

    ax = axes[1, 0]
    evidence_labels = [
        "classified truth candidates",
        "selected data DCA candidates",
        "prompt template candidates",
        "feeddown template candidates",
        "proxy-fit rows x 1000",
        "promoted final inputs",
    ]
    evidence_values = [
        int(summary["classified_signal_candidates"]),
        int(summary["data_selected_candidates"]),
        int(summary["prompt_template_candidates"]),
        int(summary["feeddown_template_candidates"]),
        int(summary["proxy_fit_rows"]) * 1000,
        max(int(summary["promoted_final_input_rows"]), 1),
    ]
    y = np.arange(len(evidence_labels))
    ax.barh(y, evidence_values, color=["#2d6f8f", "#8d6e63", "#4d8f3a", "#9067a9", "#c08b2d", "#767676"])
    ax.set_xscale("log")
    ax.set_yticks(y)
    ax.set_yticklabels([wrap_label(label, 25) for label in evidence_labels], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Count (log scale; proxy-fit rows scaled)")
    ax.set_title("Evidence population vs final inputs")
    ax.grid(axis="x", color="#dddddd", linewidth=0.7)
    ax.text(
        evidence_values[-1],
        len(evidence_labels) - 1,
        " 0 actual",
        va="center",
        ha="left",
        fontsize=8,
        color="#333333",
    )

    ax = axes[1, 1]
    ax.axis("off")
    text_lines = [
        "Gate conclusion:",
        f"  {summary['gate_rows']} gates tested; {summary['partial_or_diagnostic_gate_rows']} have local evidence;",
        f"  {summary['blocked_promotion_gate_rows']} remain blocked; {summary['promoted_final_input_rows']} final inputs are promoted.",
        "",
        "Positive evidence:",
        f"  truth prompt fraction = {float(summary['combined_truth_prompt_fraction']):.4f}",
        (
            f"  DCA branch coverage = {summary['dca_branch_coverage_files_with_all_branches']}/"
            f"{summary['dca_branch_coverage_files']} files"
        ),
        f"  proxy fit rows = {summary['proxy_fit_rows']} with weighted prompt fraction {float(summary['proxy_fit_weighted_prompt_fraction']):.4f}",
        "",
        "Blocking gates:",
        "  sideband/mass-DCA data fit, accepted DCA model,",
        "  stitched/reweighted MC templates, closure/systematics,",
        "  and promoted bin-by-bin correction table.",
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
    statuses = [str(row["promotion_gate_status"]) for row in rows]
    prompt = read_json(LOCAL_PTHAT0_PROMPT_SUMMARY)
    dca_template = read_json(LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY)
    dca_fit = read_json(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY)
    topology_dca_fit = read_json(LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY)
    final_dca_branch = read_json(FINAL_DCA_TEMPLATE_BRANCH_SUMMARY)
    reweighting = read_json(LOCAL_PTHAT0_REWEIGHT_SUMMARY)
    pthat_stitching = read_json(PTHAT_STITCHING_SUMMARY)
    twiki_manifest = read_json(TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY)
    manifest = read_json(SIGNAL_MC_MANIFEST_DECISION_SUMMARY)
    production_identity = read_json(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY)
    source_summaries = {name: rel(path) for name, path in sources.items()}
    source_sha256 = {f"{name}_sha256": sha256(path) for name, path in sources.items()}
    return {
        "accepted_scope_requested": (
            "Prompt-fraction/DCA promotion-gate audit from local diagnostics and MC-manifest "
            "evidence; not a final prompt-fraction correction."
        ),
        "gate_rows": len(rows),
        "partial_or_diagnostic_gate_rows": sum(status.startswith("partial") for status in statuses),
        "blocked_promotion_gate_rows": sum(status.startswith("blocked") for status in statuses),
        "promoted_final_input_rows": 0,
        "promotion_status": PROMOTION_STATUS,
        "local_prompt_diagnostic_rows": prompt["bin_rows"],
        "classified_signal_candidates": prompt["combined_classified_signal_candidates"],
        "combined_truth_prompt_fraction": prompt["combined_prompt_fraction"],
        "combined_truth_prompt_fraction_stat_uncertainty": prompt[
            "combined_prompt_fraction_stat_uncertainty"
        ],
        "dca_branch_coverage_files": dca_template["branch_coverage_files"],
        "dca_branch_coverage_files_with_all_branches": dca_template[
            "branch_coverage_files_with_all_dca_branches"
        ],
        "dca_template_summary_rows": dca_template["summary_rows"],
        "dca_template_histogram_rows": dca_template["histogram_rows"],
        "data_selected_candidates": dca_template["data_selected_candidates_total"],
        "prompt_template_candidates": dca_template["mc_truth_prompt_template_candidates"],
        "feeddown_template_candidates": dca_template["mc_truth_feeddown_template_candidates"],
        "proxy_fit_rows": dca_fit["fit_rows"],
        "proxy_fit_sparse_or_poor_rows": dca_fit["sparse_or_poor_fit_rows"],
        "proxy_fit_weighted_prompt_fraction": dca_fit["weighted_fitted_prompt_fraction"],
        "proxy_fit_max_chi2_like_per_ndf": dca_fit["max_chi2_like_per_ndf"],
        "topology_proxy_fit_bin_rows": topology_dca_fit["bin_rows"],
        "topology_proxy_fit_bins_with_fit": topology_dca_fit["bins_with_fit"],
        "topology_proxy_fit_diagnostic_fit_available_rows": topology_dca_fit[
            "diagnostic_fit_available_rows"
        ],
        "topology_proxy_fit_sparse_or_poor_rows": topology_dca_fit["sparse_or_poor_fit_rows"],
        "topology_proxy_fit_empty_template_or_data_rows": topology_dca_fit[
            "empty_template_or_data_rows"
        ],
        "topology_proxy_fit_data_candidates_total": topology_dca_fit["data_candidates_total"],
        "topology_proxy_fit_prompt_template_candidates_total": topology_dca_fit[
            "prompt_template_candidates_total"
        ],
        "topology_proxy_fit_feeddown_template_candidates_total": topology_dca_fit[
            "feeddown_template_candidates_total"
        ],
        "topology_proxy_fit_weighted_prompt_fraction": topology_dca_fit[
            "weighted_fitted_prompt_fraction"
        ],
        "topology_proxy_fit_max_chi2_like_per_ndf": topology_dca_fit["max_chi2_like_per_ndf"],
        "final_dca_template_branch_status": final_dca_branch["status"],
        "final_dca_template_recommended_observable": final_dca_branch[
            "recommended_template_observable"
        ],
        "final_dca_template_data_files_dls3d_ready": final_dca_branch["data_files_dls3d_ready"],
        "final_dca_template_data_files_dip3d_ready": final_dca_branch["data_files_dip3d_ready"],
        "final_dca_template_mc_input_rows_dls3d_ready": final_dca_branch[
            "mc_input_rows_dls3d_ready"
        ],
        "final_dca_template_mc_input_rows_dip3d_ready": final_dca_branch[
            "mc_input_rows_dip3d_ready"
        ],
        "twiki_2024_final_official_signal_mc_source_rows": twiki_manifest[
            "final_official_signal_mc_source_rows"
        ],
        "twiki_2024_lxplus_validated_forest_source_rows": twiki_manifest[
            "lxplus_validated_forest_source_rows"
        ],
        "twiki_2024_promoted_final_efficiency_rows": twiki_manifest[
            "promoted_final_efficiency_rows"
        ],
        "signal_mc_manifest_approved_slots": manifest["approved_final_manifest_slots"],
        "signal_mc_manifest_required_slots": manifest["required_manifest_slots"],
        "signal_mc_production_identity_large_like_rows": production_identity[
            "large_production_like_candidate_rows"
        ],
        "signal_mc_production_identity_mismatch_rows": production_identity[
            "large_vs_official_mismatch_rows"
        ],
        "pthat_stitching_promotion_status": pthat_stitching["promotion_status"],
        "d0_pt_y_reweighting_bin_rows": reweighting["bin_rows"],
        "d0_pt_y_reweighting_data_candidates": reweighting["data_selected_candidates_total"],
        "d0_pt_y_reweighting_mc_signal_candidates": reweighting["mc_signal_candidates_total"],
        "d0_pt_y_reweighting_weight_min": reweighting["diagnostic_weight_min"],
        "d0_pt_y_reweighting_weight_max": reweighting["diagnostic_weight_max"],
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
        "remaining_blockers": [
            "accepted final DCA-template observable and fit model",
            "sideband-subtracted or simultaneous mass-DCA data fit",
            "validated prompt/feeddown templates from the final lxplus-validated 2024 Twiki sources",
            "D0 pT/y template reweighting from final inputs",
            "prompt-fraction closure and systematic variations",
            "promoted bin-by-bin prompt-fraction table for the correction stack",
        ],
    }


def main() -> None:
    sources = {
        "local_pthat0_prompt_summary": LOCAL_PTHAT0_PROMPT_SUMMARY,
        "local_pthat0_dca_template_summary": LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY,
        "local_pthat0_dca_prompt_fit_summary": LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY,
        "local_topology_dca_prompt_fit_summary": LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY,
        "local_topology_dca_prompt_fit_csv": LOCAL_TOPOLOGY_DCA_PROMPT_FIT_CSV,
        "local_topology_dca_prompt_fit_histograms": LOCAL_TOPOLOGY_DCA_PROMPT_FIT_HIST,
        "local_topology_dca_prompt_fit_plot": LOCAL_TOPOLOGY_DCA_PROMPT_FIT_PLOT,
        "final_dca_template_branch_summary": FINAL_DCA_TEMPLATE_BRANCH_SUMMARY,
        "final_dca_template_branch_audit": FINAL_DCA_TEMPLATE_BRANCH_AUDIT,
        "local_pthat0_d0_pt_y_reweighting_summary": LOCAL_PTHAT0_REWEIGHT_SUMMARY,
        "twiki_2024_official_mc_manifest_summary": TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY,
        "pthat_stitching_summary": PTHAT_STITCHING_SUMMARY,
        "signal_mc_manifest_decision_summary": SIGNAL_MC_MANIFEST_DECISION_SUMMARY,
        "signal_mc_production_identity_summary": SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY,
    }
    for path in sources.values():
        if not path.exists():
            raise FileNotFoundError(path)

    prompt = read_json(LOCAL_PTHAT0_PROMPT_SUMMARY)
    dca_template = read_json(LOCAL_PTHAT0_DCA_TEMPLATE_SUMMARY)
    dca_fit = read_json(LOCAL_PTHAT0_DCA_PROMPT_FIT_SUMMARY)
    topology_dca_fit = read_json(LOCAL_TOPOLOGY_DCA_PROMPT_FIT_SUMMARY)
    final_dca_branch = read_json(FINAL_DCA_TEMPLATE_BRANCH_SUMMARY)
    reweighting = read_json(LOCAL_PTHAT0_REWEIGHT_SUMMARY)
    pthat_stitching = read_json(PTHAT_STITCHING_SUMMARY)
    twiki_manifest = read_json(TWIKI_2024_OFFICIAL_MC_MANIFEST_SUMMARY)
    manifest = read_json(SIGNAL_MC_MANIFEST_DECISION_SUMMARY)
    production_identity = read_json(SIGNAL_MC_PRODUCTION_IDENTITY_SUMMARY)

    rows = build_rows(
        prompt,
        dca_template,
        dca_fit,
        topology_dca_fit,
        final_dca_branch,
        reweighting,
        pthat_stitching,
        twiki_manifest,
        manifest,
        production_identity,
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
