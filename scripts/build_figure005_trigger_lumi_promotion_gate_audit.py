#!/usr/bin/env python3
"""Build a Figure 005 trigger/luminosity promotion-gate audit.

This audit reconciles the local trigger-readiness, HIPhysicsRawPrime source/readout,
selected-seed ReForest, and BRIL/luminosity source probes.  It is intentionally not a
trigger-efficiency, prescale, luminosity, or D0-binned correction product.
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


NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_005"

TRIGGER_LUMI_AUDIT_SUMMARY = NOTE_DIR / "final_trigger_lumi_audit_summary.json"
FIGURE005_TRIGGER_READINESS_SUMMARY = NOTE_DIR / "figure005_trigger_map_readiness_summary.json"
FIGURE005_DENOMINATOR_SOURCE_SUMMARY = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_probe" / "denominator_source_summary.json"
)
FIGURE005_DENOMINATOR_SOURCE_CANDIDATES = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_probe" / "denominator_source_candidates.csv"
)
FIGURE005_DENOMINATOR_EVENT_SUMMARY = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_event_probe" / "event_readout_summary.json"
)
FIGURE005_DENOMINATOR_TRIGGER_ROWS = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_event_probe" / "event_readout_trigger_paths.csv"
)
FIGURE005_SEED_LEADING_TRACK_SUMMARY = (
    DERIVED_DIR / "figure005_seed_leading_track_diagnostic_summary.json"
)
REFOREST_ZDC_L1_SCHEMA_SUMMARY = DERIVED_DIR / "figure070_072_reforest_zdc_l1_schema_audit_summary.json"
REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY = (
    DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values_summary.json"
)
LUMI_PRESCALE_SOURCE_PROBE_SUMMARY = (
    RUN_DIR / "parallel_agents" / "lumi_prescale_source_probe" / "lumi_prescale_source_probe_summary.json"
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
NORMALIZATION_AUDIT_SUMMARY = NOTE_DIR / "final_normalization_audit_summary.json"
NORMALIZATION_BIN_MAP = NOTE_DIR / "final_normalization_bin_map.csv"

OUT_CSV = NOTE_DIR / "figure005_trigger_lumi_promotion_gate_audit.csv"
OUT_SUMMARY = NOTE_DIR / "figure005_trigger_lumi_promotion_gate_summary.json"
OUT_DASHBOARD = PLOT_DIR / "figure005_trigger_lumi_promotion_gate_dashboard.png"

PROMOTION_STATUS = "trigger_lumi_promotion_gate_only_not_final_inputs"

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


def evidence_class(state: str) -> str:
    if state.startswith("partial") or state.startswith("source") or state.startswith("schema"):
        return "partial/source evidence"
    if state.startswith("contract"):
        return "contract unresolved"
    return "blocked/missing"


def build_rows(
    source_summary: dict[str, object],
    event_summary: dict[str, object],
    seed_summary: dict[str, object],
    schema_summary: dict[str, object],
    event_values_summary: dict[str, object],
    lumi_probe: dict[str, object],
    remote_bril_lumi: dict[str, object],
    trigger_lumi_summary: dict[str, object],
    figure005_summary: dict[str, object],
) -> list[dict[str, object]]:
    complete_schema_groups = sum(
        1
        for counts in dict(schema_summary["schema_group_coverage"]).values()
        if int(counts["present"]) == int(counts["required"])
    )
    total_schema_groups = len(dict(schema_summary["schema_group_coverage"]))
    event_counts = dict(event_values_summary["counts"])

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
        "denominator_source_family",
        "denominator",
        "Accepted ZDCOR denominator source family",
        "HIPhysicsRawPrime0-5 PromptReco MINIAOD streams are found by the source probe.",
        [FIGURE005_DENOMINATOR_SOURCE_SUMMARY, FIGURE005_DENOMINATOR_SOURCE_CANDIDATES],
        "source_evidence_present",
        "DAS/source inventory only",
        (
            f"{source_summary['zero_bias_rows']} source rows, "
            f"{source_summary['zero_bias_total_events']} DAS events, "
            f"{source_summary['zero_bias_total_files']} files"
        ),
        "partial_source_inventory_not_denominator",
        "No reviewer-accepted denominator-family decision is recorded.",
        "Promote or reject HIPhysicsRawPrime0-5 as the denominator family with an explicit review decision.",
    )
    add(
        "denominator_review_decision",
        "denominator",
        "Reviewer-approved denominator family decision",
        "The source probe lists candidates and open questions, but its promotion status remains source-only.",
        [FIGURE005_DENOMINATOR_SOURCE_SUMMARY],
        "blocked_missing_decision",
        "decision gate",
        f"source promotion status {source_summary['promotion_status']}",
        "blocked_no_reviewer_accepted_denominator_family",
        "A source inventory cannot be used as a denominator without the analysis decision.",
        "Record the accepted denominator family and run/lumi selection, or produce a replacement source audit.",
    )
    add(
        "bounded_event_readout",
        "event_readout",
        "Event-level HLT/object readout over the accepted denominator",
        "One representative run-374970 HIPhysicsRawPrime0 file was opened and read out successfully.",
        [FIGURE005_DENOMINATOR_EVENT_SUMMARY, FIGURE005_DENOMINATOR_TRIGGER_ROWS],
        "partial_bounded_readout",
        "one file, bounded first-events probe",
        (
            f"{event_summary['events_processed']} events, "
            f"{event_summary['trigger_path_rows']} HLT path rows, "
            f"{event_summary['events_with_zdc_accept']} ZDC-like accepts, "
            f"{event_summary['events_with_jet_accept']} jet-like accepts"
        ),
        "partial_bounded_event_readout_not_denominator",
        "The probe is not the accepted denominator sample and has no luminosity/prescale weighting.",
        "Scale the readout to the accepted denominator sample after the denominator decision is fixed.",
    )
    add(
        "leading_track_denominator_map",
        "leading_track",
        "Denominator-level leading high-purity-track pt/eta map",
        "The selected-seed sidecar has leading high-purity-track pt/eta for all 55 exact seed events.",
        [FIGURE005_SEED_LEADING_TRACK_SUMMARY],
        "partial_selected_seed_evidence",
        "selected D0 seed events only",
        (
            f"{seed_summary['leading_track_values']}/{seed_summary['seed_events']} seed values; "
            f"{seed_summary['events_leading_pt_ge_8']} events with leading pt >= 8 GeV"
        ),
        "partial_selected_seed_leading_track_not_denominator_map",
        "Selected seed events are not an unbiased ZDCOR denominator-level leading-track distribution.",
        "Extract leading high-purity-track pt/eta over the accepted ZDCOR denominator sample.",
    )
    add(
        "independent_jet8_numerator",
        "numerator",
        "Independent or emulated L1 Jet8 numerator",
        "Recorded HLT/L1 high-pT bits exist in selected seeds and local skim occupancy, but no independent emulation is produced.",
        [FIGURE005_TRIGGER_READINESS_SUMMARY, REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY],
        "blocked_missing_input",
        "recorded-bit diagnostics only",
        (
            f"{figure005_summary['occupancy_rows_with_xorjet8_candidates']} final-bin occupancy rows; "
            f"{event_counts['l1_zdc1n_xor_hf1_bptxand_fired_events']} selected-seed L1 XOR fired events"
        ),
        "blocked_missing_independent_or_emulated_l1_jet8",
        "Recorded trigger bits are circular for a trigger-efficiency numerator.",
        "Provide an independent trigger object sidecar or accepted L1 Jet8 emulation over the denominator.",
    )
    add(
        "hlt_l1_prescale_event_values",
        "prescale",
        "Event-level HLT/L1 decisions and prescales over the denominator",
        "ReForest schema and exact55 event-value sidecars expose the targeted HLT/L1/prescale branches.",
        [REFOREST_ZDC_L1_SCHEMA_SUMMARY, REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY],
        "schema_and_selected_seed_evidence",
        "selected D0 seed events only",
        (
            f"{complete_schema_groups}/{total_schema_groups} schema groups complete; "
            f"{event_counts['event_rows']} selected-seed rows; "
            f"{event_counts['l1_zdc1n_or_bptxand_fired_events']} selected-seed L1 ZDCOR fired events"
        ),
        "partial_selected_seed_hlt_l1_prescale_values_not_final",
        "Selected-seed values do not form the final denominator-level prescale or overlap table.",
        "Run the same extraction over the accepted denominator and collapse it into run/lumi prescale weights.",
    )
    add(
        "brilcalc_runtime",
        "luminosity",
        "Runnable BRIL/brilcalc or accepted equivalent luminosity source",
        (
            "The BRIL source probe finds remote DAS access, local diagnostic BRIL CLI startup, "
            "and a constructible cx_Oracle/oracledb SQLAlchemy engine.  A separate lxplus "
            "hybrid route now runs the workspace brilws package with the CERN BRIL conda "
            "Frontier stack."
        ),
        [LUMI_PRESCALE_SOURCE_PROBE_SUMMARY, REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY],
        "source_remote_bril_route_validated",
        "tool/source probe plus remote extraction",
        (
            f"{lumi_probe['check_rows']} checks; "
            f"{lumi_probe['remote_brilcalc_present_rows']} remote brilcalc rows; "
            f"{lumi_probe['local_brilcalc_runnable_rows']} local diagnostic rows; "
            f"{lumi_probe['local_sqlalchemy_cx_oracle_engine_constructible_rows']} constructible cx_Oracle engine rows; "
            f"{lumi_probe['local_brilcalc_lumi_query_timeout_rows']} timed-out one-lumisection query rows; "
            f"{lumi_probe['local_brilcalc_query_backend_ready_rows']} local query-backend rows; "
            f"remote {remote_bril_lumi['remote_brilws_version']} brilws with CERN Frontier validated"
        ),
        "partial_remote_hybrid_bril_route_not_final_lumi",
        "The route returns luminosity, but the accepted type/normtag/prescale convention is unresolved.",
        "Use the remote BRIL route to produce the reviewer-approved luminosity/prescale table.",
    )
    add(
        "run_lumi_integration",
        "luminosity",
        "Run-by-run luminosity integrated over the Good-ZDC mask",
        "Remote BRIL HFOC/HFET/PLTZero source extractions now exist over the Good-ZDC mask.",
        [
            LUMI_PRESCALE_SOURCE_PROBE_SUMMARY,
            REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY,
            REMOTE_BRIL_GOOD_ZDC_LUMI_TYPE_SUMMARY,
            REMOTE_BRIL_GOOD_ZDC_LUMI_MISSING_LS,
            NORMALIZATION_AUDIT_SUMMARY,
        ],
        "source_remote_bril_lumi_extraction",
        "source extraction, not accepted final normalization",
        (
            f"{remote_bril_lumi['good_zdc_runs']} Good-ZDC runs; "
            f"{remote_bril_lumi['good_zdc_lumisections']} certified lumisections; "
            f"raw HFOC/HFET/PLTZero recorded = "
            f"{remote_bril_lumi['raw_hfoc_recorded_nb']}/"
            f"{remote_bril_lumi['raw_hfet_recorded_nb']}/"
            f"{remote_bril_lumi['raw_pltzero_recorded_nb']} nb^-1; "
            f"{remote_bril_lumi['raw_missing_lumisections_vs_good_zdc']} Good-ZDC LS missing from raw BRIL by-LS output"
        ),
        "partial_remote_bril_lumi_source_not_promoted",
        "Luminosity type, normtag coverage, and non-double-counted prescale treatment are not approved.",
        "Choose the accepted luminosity type/normtag and attach prescale treatment before final promotion.",
    )
    add(
        "lowpt_effective_lumi_prescale",
        "lowpt_normalization",
        "Low-pt effective-luminosity versus prescale decomposition",
        "The low-pt trigger family has a contract effective luminosity and unity trigger-correction convention.",
        [TRIGGER_LUMI_AUDIT_SUMMARY, NORMALIZATION_BIN_MAP],
        "contract_target_unresolved",
        "contract target only",
        (
            f"{trigger_lumi_summary['lowpt_bin_rows']} low-pt final bins; "
            "effective luminosity 0.007802890 nb^-1"
        ),
        "blocked_effective_lumi_prescale_decomposition_missing",
        "It is unresolved whether the effective luminosity replaces or accompanies the prescale factor.",
        "Produce a non-double-counted low-pt normalization prescription and attach it to final-bin inputs.",
    )
    add(
        "highpt_hfet_overlap_prescale",
        "highpt_normalization",
        "High-pt HFET scale, trigger overlap, and prescale treatment",
        "The high-pt trigger family has a pre-final-HFET contract luminosity target.",
        [TRIGGER_LUMI_AUDIT_SUMMARY, NORMALIZATION_BIN_MAP],
        "contract_target_unresolved",
        "contract target only",
        (
            f"{trigger_lumi_summary['highpt_bin_rows']} high-pt final bins; "
            "pre-HFET luminosity 1.230180259 nb^-1"
        ),
        "blocked_hfet_overlap_prescale_missing",
        "The final HFET scale, overlap/exclusivity, and prescale treatment are not promoted.",
        "Derive the accepted high-pt prescale/overlap/HFET normalization and uncertainty.",
    )
    add(
        "d0_binned_trigger_correction",
        "final_correction",
        "D0-binned trigger efficiency/correction table with uncertainties",
        "The readiness and trigger-family audits only provide blocker and occupancy diagnostics.",
        [FIGURE005_TRIGGER_READINESS_SUMMARY, TRIGGER_LUMI_AUDIT_SUMMARY],
        "missing_final_product",
        "final product absent",
        f"{figure005_summary['occupancy_rows']} diagnostic final-bin occupancy rows, 0 promoted trigger-correction rows",
        "blocked_missing_d0_binned_trigger_correction",
        "No per-D0-bin trigger weights, uncertainties, or provenance fields exist for the final calculator.",
        "Build the final trigger correction table only after denominator, numerator, prescale, and HFET inputs are accepted.",
    )

    return rows


def make_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.titlesize": 11,
            "axes.labelsize": 9,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "figure.facecolor": "white",
        }
    )
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    fig.suptitle("Figure 005 Trigger/Luminosity Promotion Gates", fontsize=16, fontweight="bold")

    class_counts = Counter(evidence_class(str(row["evidence_state"])) for row in rows)
    labels = ["partial/source evidence", "contract unresolved", "blocked/missing"]
    values = [class_counts[label] for label in labels]
    colors = ["#4f8f6b", "#d6a33a", "#c75a5a"]
    ax = axes[0, 0]
    ax.barh(range(len(labels)), values, color=colors)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlabel("promotion gates")
    ax.set_title("Gate evidence class")
    ax.set_xlim(0, max(values + [1]) + 1)
    for index, value in enumerate(values):
        ax.text(value + 0.05, index, str(value), va="center")

    groups = list(dict.fromkeys(str(row["gate_group"]) for row in rows))
    group_counts = Counter(str(row["gate_group"]) for row in rows)
    group_blocked = Counter(
        str(row["gate_group"])
        for row in rows
        if not str(row["evidence_state"]).startswith(("partial", "source", "schema"))
    )
    x = np.arange(len(groups))
    ax = axes[0, 1]
    partial = [group_counts[group] - group_blocked[group] for group in groups]
    blocked = [group_blocked[group] for group in groups]
    ax.bar(x, blocked, color="#c75a5a", label="blocked/unresolved")
    ax.bar(x, partial, bottom=blocked, color="#4f8f6b", label="partial/source evidence")
    ax.set_xticks(x)
    ax.set_xticklabels([group.replace("_", "\n") for group in groups], rotation=25, ha="right")
    ax.set_ylim(0, max(group_counts.values()) + 1)
    ax.set_ylabel("gates")
    ax.set_title("Gate groups")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.2)

    ax = axes[1, 0]
    metric_labels = [
        "HIPhysicsRawPrime\nstreams",
        "bounded\nevents",
        "selected seed\nevents",
        "schema groups\ncomplete",
        "remote hybrid\nBRIL route",
        "promoted\nfinal inputs",
    ]
    metric_values = [
        int(summary["hi_physics_rawprime0_5_source_rows"]),
        int(summary["bounded_event_probe_events"]),
        int(summary["selected_seed_event_rows"]),
        int(summary["schema_complete_groups"]),
        int(summary["remote_hybrid_bril_route_rows"]),
        int(summary["promoted_final_input_rows"]),
    ]
    metric_colors = ["#4f8f6b", "#4f8f6b", "#4f8f6b", "#4f8f6b", "#c75a5a", "#c75a5a"]
    ax.bar(np.arange(len(metric_labels)), metric_values, color=metric_colors)
    ax.set_xticks(np.arange(len(metric_labels)))
    ax.set_xticklabels(metric_labels)
    ax.set_yscale("symlog", linthresh=1)
    ax.set_ylabel("count")
    ax.set_title("Positive evidence versus promotable inputs")
    ax.grid(axis="y", alpha=0.2)
    for i, value in enumerate(metric_values):
        ax.text(i, value + (0.2 if value < 10 else value * 0.08), str(value), ha="center", fontsize=8)

    ax = axes[1, 1]
    ax.axis("off")
    text = [
        "Promotion result: no final trigger/luminosity input is approved.",
        "",
        "Positive evidence:",
        f"- {summary['hi_physics_rawprime0_5_source_rows']} HIPhysicsRawPrime0-5 source rows",
        f"- {summary['bounded_event_probe_events']} bounded readout events with HLT/object access",
        f"- {summary['selected_seed_event_rows']} selected-seed ReForest event-value rows",
        f"- {summary['schema_complete_groups']}/{summary['schema_total_groups']} schema groups complete",
        f"- remote BRIL Good-ZDC extraction: HFOC/HFET/PLTZero recorded "
        f"{summary['remote_bril_raw_hfoc_recorded_nb']}/"
        f"{summary['remote_bril_raw_hfet_recorded_nb']}/"
        f"{summary['remote_bril_raw_pltzero_recorded_nb']} nb^-1",
        "",
        "Blocking gates:",
        "- no reviewer-approved denominator family",
        "- no independent/emulated L1 Jet8 numerator",
        "- no accepted luminosity type/normtag or prescale table",
        "- low-pt effective lumi and high-pt HFET/prescale unresolved",
        "- no D0-binned trigger-correction table",
    ]
    ax.text(0.02, 0.98, "\n".join(text), va="top", ha="left", family="monospace", fontsize=9)

    fig.text(
        0.01,
        0.01,
        "This dashboard reconciles existing evidence into promotion gates only; it is not a trigger-efficiency, prescale, luminosity, or correction table.",
        fontsize=8,
        color="#444444",
    )
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(OUT_DASHBOARD, dpi=170)
    plt.close(fig)


def main() -> None:
    source_summary = read_json(FIGURE005_DENOMINATOR_SOURCE_SUMMARY)
    event_summary = read_json(FIGURE005_DENOMINATOR_EVENT_SUMMARY)
    seed_summary = read_json(FIGURE005_SEED_LEADING_TRACK_SUMMARY)
    schema_summary = read_json(REFOREST_ZDC_L1_SCHEMA_SUMMARY)
    event_values_summary = read_json(REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY)
    lumi_probe = read_json(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY)
    remote_bril_lumi = read_json(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY)
    trigger_lumi_summary = read_json(TRIGGER_LUMI_AUDIT_SUMMARY)
    figure005_summary = read_json(FIGURE005_TRIGGER_READINESS_SUMMARY)

    rows = build_rows(
        source_summary,
        event_summary,
        seed_summary,
        schema_summary,
        event_values_summary,
        lumi_probe,
        remote_bril_lumi,
        trigger_lumi_summary,
        figure005_summary,
    )
    write_csv(OUT_CSV, rows)

    evidence_counts = Counter(str(row["evidence_state"]) for row in rows)
    gate_counts = Counter(evidence_class(str(row["evidence_state"])) for row in rows)
    schema_groups = dict(schema_summary["schema_group_coverage"])
    schema_complete = sum(
        1 for counts in schema_groups.values() if int(counts["present"]) == int(counts["required"])
    )
    event_counts = dict(event_values_summary["counts"])
    blocked_gate_rows = sum(
        1
        for row in rows
        if str(row["promotion_gate_status"]).startswith("blocked")
    )
    partial_gate_rows = len(rows) - blocked_gate_rows
    summary = {
        "accepted_scope_requested": (
            "Figure 005 trigger/luminosity promotion-gate reconciliation audit; not a final "
            "trigger efficiency, luminosity, prescale, HFET scale, or D0-binned correction."
        ),
        "promotion_status": PROMOTION_STATUS,
        "audit_csv": rel(OUT_CSV),
        "dashboard_png": rel(OUT_DASHBOARD),
        "gate_rows": len(rows),
        "partial_or_source_evidence_gate_rows": gate_counts["partial/source evidence"],
        "contract_unresolved_gate_rows": gate_counts["contract unresolved"],
        "blocked_or_missing_gate_rows": gate_counts["blocked/missing"],
        "blocked_promotion_gate_rows": blocked_gate_rows,
        "partial_promotion_gate_rows": partial_gate_rows,
        "promoted_final_input_rows": 0,
        "evidence_state_counts": dict(sorted(evidence_counts.items())),
        "hi_physics_rawprime0_5_source_rows": source_summary["zero_bias_rows"],
        "hi_physics_rawprime0_5_total_events": source_summary["zero_bias_total_events"],
        "hi_physics_rawprime0_5_total_files": source_summary["zero_bias_total_files"],
        "hi_physics_rawprime0_5_run374970_streams": source_summary[
            "run374970_samples_found_for_zero_bias_rows"
        ],
        "bounded_event_probe_events": event_summary["events_processed"],
        "bounded_event_probe_trigger_path_rows": event_summary["trigger_path_rows"],
        "bounded_event_probe_zdc_accept_events": event_summary["events_with_zdc_accept"],
        "bounded_event_probe_jet_accept_events": event_summary["events_with_jet_accept"],
        "selected_seed_event_rows": event_counts["event_rows"],
        "selected_seed_same_entry_matches": event_counts["same_entry_identity_matches"],
        "selected_seed_leading_track_values": seed_summary["leading_track_values"],
        "selected_seed_leading_pt_ge_8": seed_summary["events_leading_pt_ge_8"],
        "selected_seed_hlt_zdc1nor_lowpt_fired": event_counts["hlt_zdc1nor_lowpt_fired_events"],
        "selected_seed_l1_zdc1n_or_fired": event_counts["l1_zdc1n_or_bptxand_fired_events"],
        "selected_seed_l1_zdc1n_xor_fired": event_counts["l1_zdc1n_xor_hf1_bptxand_fired_events"],
        "schema_complete_groups": schema_complete,
        "schema_total_groups": len(schema_groups),
        "lumi_prescale_source_probe_check_rows": lumi_probe["check_rows"],
        "runnable_brilcalc_rows": int(lumi_probe["remote_brilcalc_present_rows"])
        + int(lumi_probe["local_brilcalc_query_backend_ready_rows"]),
        "remote_hybrid_bril_route_rows": 1,
        "remote_bril_good_zdc_lumi_summary": rel(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY),
        "remote_bril_good_zdc_lumi_summary_sha256": sha256(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY),
        "remote_bril_good_zdc_lumi_type_summary": rel(REMOTE_BRIL_GOOD_ZDC_LUMI_TYPE_SUMMARY),
        "remote_bril_good_zdc_lumi_type_summary_sha256": sha256(
            REMOTE_BRIL_GOOD_ZDC_LUMI_TYPE_SUMMARY
        ),
        "remote_bril_good_zdc_lumi_missing_lumisections": rel(
            REMOTE_BRIL_GOOD_ZDC_LUMI_MISSING_LS
        ),
        "remote_bril_good_zdc_lumi_missing_lumisections_sha256": sha256(
            REMOTE_BRIL_GOOD_ZDC_LUMI_MISSING_LS
        ),
        "remote_bril_raw_hfoc_recorded_nb": remote_bril_lumi["raw_hfoc_recorded_nb"],
        "remote_bril_raw_hfet_recorded_nb": remote_bril_lumi["raw_hfet_recorded_nb"],
        "remote_bril_raw_pltzero_recorded_nb": remote_bril_lumi[
            "raw_pltzero_recorded_nb"
        ],
        "remote_bril_raw_hfoc_nls": remote_bril_lumi["raw_hfoc_nls"],
        "remote_bril_raw_hfet_nls": remote_bril_lumi["raw_hfet_nls"],
        "remote_bril_raw_pltzero_nls": remote_bril_lumi["raw_pltzero_nls"],
        "remote_bril_raw_missing_lumisections_vs_good_zdc": remote_bril_lumi[
            "raw_missing_lumisections_vs_good_zdc"
        ],
        "remote_bril_normtag_rows_with_reduced_nls": remote_bril_lumi[
            "normtag_rows_with_reduced_nls"
        ],
        "diagnostic_brilcalc_rows": int(lumi_probe["local_brilcalc_runnable_rows"]),
        "local_brilcalc_query_backend_ready_rows": lumi_probe[
            "local_brilcalc_query_backend_ready_rows"
        ],
        "local_brilcalc_lumi_query_smoke_rows": lumi_probe[
            "local_brilcalc_lumi_query_smoke_rows"
        ],
        "local_brilcalc_lumi_query_timeout_rows": lumi_probe[
            "local_brilcalc_lumi_query_timeout_rows"
        ],
        "local_sqlalchemy_cx_oracle_engine_constructible_rows": lumi_probe[
            "local_sqlalchemy_cx_oracle_engine_constructible_rows"
        ],
        "local_sqlalchemy_frontier_engine_constructible_rows": lumi_probe[
            "local_sqlalchemy_frontier_engine_constructible_rows"
        ],
        "local_frontier_module_is_workspace_shim": lumi_probe[
            "local_frontier_module_is_workspace_shim"
        ],
        "local_cx_oracle_importable": lumi_probe["local_cx_oracle_importable"],
        "local_cx_oracle_module_is_oracledb_bridge": lumi_probe[
            "local_cx_oracle_module_is_oracledb_bridge"
        ],
        "local_oracledb_version": lumi_probe["local_oracledb_version"],
        "remote_brilcalc_present_rows": lumi_probe["remote_brilcalc_present_rows"],
        "local_brilcalc_runnable_rows": lumi_probe["local_brilcalc_runnable_rows"],
        "remote_dasgoclient_present": lumi_probe["remote_dasgoclient_present"],
        "good_zdc_json_runs": lumi_probe["good_zdc_json_runs"],
        "good_zdc_json_lumisections": lumi_probe["good_zdc_json_lumisections"],
        "trigger_lumi_lowpt_bin_rows": trigger_lumi_summary["lowpt_bin_rows"],
        "trigger_lumi_highpt_bin_rows": trigger_lumi_summary["highpt_bin_rows"],
        "source_summaries": {
            "trigger_lumi_audit_summary": rel(TRIGGER_LUMI_AUDIT_SUMMARY),
            "trigger_lumi_audit_summary_sha256": sha256(TRIGGER_LUMI_AUDIT_SUMMARY),
            "figure005_trigger_readiness_summary": rel(FIGURE005_TRIGGER_READINESS_SUMMARY),
            "figure005_trigger_readiness_summary_sha256": sha256(
                FIGURE005_TRIGGER_READINESS_SUMMARY
            ),
            "figure005_denominator_source_summary": rel(FIGURE005_DENOMINATOR_SOURCE_SUMMARY),
            "figure005_denominator_source_summary_sha256": sha256(
                FIGURE005_DENOMINATOR_SOURCE_SUMMARY
            ),
            "figure005_denominator_event_summary": rel(FIGURE005_DENOMINATOR_EVENT_SUMMARY),
            "figure005_denominator_event_summary_sha256": sha256(
                FIGURE005_DENOMINATOR_EVENT_SUMMARY
            ),
            "figure005_seed_leading_track_summary": rel(FIGURE005_SEED_LEADING_TRACK_SUMMARY),
            "figure005_seed_leading_track_summary_sha256": sha256(
                FIGURE005_SEED_LEADING_TRACK_SUMMARY
            ),
            "reforest_zdc_l1_schema_summary": rel(REFOREST_ZDC_L1_SCHEMA_SUMMARY),
            "reforest_zdc_l1_schema_summary_sha256": sha256(REFOREST_ZDC_L1_SCHEMA_SUMMARY),
            "reforest_zdc_l1_event_values_summary": rel(REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY),
            "reforest_zdc_l1_event_values_summary_sha256": sha256(
                REFOREST_ZDC_L1_EVENT_VALUES_SUMMARY
            ),
            "lumi_prescale_source_probe_summary": rel(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY),
            "lumi_prescale_source_probe_summary_sha256": sha256(
                LUMI_PRESCALE_SOURCE_PROBE_SUMMARY
            ),
            "remote_bril_good_zdc_lumi_summary": rel(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY),
            "remote_bril_good_zdc_lumi_summary_sha256": sha256(
                REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY
            ),
        },
        "remaining_blockers": [
            "reviewer-approved ZDCOR denominator family decision",
            "denominator-level leading high-purity-track pt/eta map",
            "independent or emulated L1 Jet8 numerator",
            "reviewer-approved luminosity type/normtag and frozen prescale table",
            "low-pT effective luminosity versus prescale decomposition",
            "high-pT final HFET scale and trigger-overlap/prescale audit",
            "D0-binned trigger-correction table with uncertainties",
        ],
    }
    make_dashboard(rows, summary)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
