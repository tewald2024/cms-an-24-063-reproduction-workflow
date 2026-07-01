#!/usr/bin/env python3
"""Build the current trigger/luminosity/prescale promotion-attempt inputs."""

from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
OUT_DIR = DERIVED_DIR / "trigger_lumi_prescale_promotion"

TAG = "20260623"
OFFICIAL_INPUT_POLICY = "user_20260623_accept_twiki_inputs_as_official"
OFFICIAL_INPUT_POLICY_NOTE = (
    "User instruction on 2026-06-23: accept the HIPhysicsRawPrime0-5 PromptReco MINIAOD "
    "family as the ZDCOR denominator source and treat Twiki-listed inputs as official for "
    "this working analysis pass."
)
ACCEPTED_DENOMINATOR_FAMILY = "HIPhysicsRawPrime0-5 PromptReco MINIAOD"
DENOMINATOR_ACCEPTANCE_STATUS = "accepted_official_denominator_source_by_user_instruction"

FINAL_TRIGGER_LUMI_BIN_AUDIT = NOTE_DIR / "final_trigger_lumi_bin_audit.csv"
FINAL_TRIGGER_LUMI_FAMILY_AUDIT = NOTE_DIR / "final_trigger_lumi_family_audit.csv"
FINAL_TRIGGER_LUMI_SUMMARY = NOTE_DIR / "final_trigger_lumi_audit_summary.json"
PROMOTION_GATE_AUDIT = NOTE_DIR / "figure005_trigger_lumi_promotion_gate_audit.csv"
PROMOTION_GATE_SUMMARY = NOTE_DIR / "figure005_trigger_lumi_promotion_gate_summary.json"
FINAL_NORMALIZATION_BIN_MAP = NOTE_DIR / "final_normalization_bin_map.csv"
NORMALIZATION_CONSTANTS = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "normalization_constants.csv"
)
REMOTE_BRIL_TYPE_SUMMARY = (
    RUN_DIR
    / "parallel_agents"
    / "remote_bril_good_zdc_lumi"
    / "remote_bril_good_zdc_lumi_type_summary.csv"
)
REMOTE_BRIL_SUMMARY = (
    RUN_DIR
    / "parallel_agents"
    / "remote_bril_good_zdc_lumi"
    / "remote_bril_good_zdc_lumi_summary.json"
)
DENOMINATOR_SOURCE_SUMMARY = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_probe" / "denominator_source_summary.json"
)
DENOMINATOR_EVENT_SUMMARY = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_event_probe" / "event_readout_summary.json"
)
DENOMINATOR_SIDECAR_SUBMISSION_STATUS = (
    DERIVED_DIR
    / "trigger_denominator_sidecar"
    / "crab_20260623_mit"
    / "trigger_denominator_sidecar_crab_submission_status_20260623.json"
)
TRIGGER_DENOMINATOR_AGGREGATE_SUMMARY = (
    DERIVED_DIR
    / "trigger_denominator_sidecar"
    / "crab_20260623_mit"
    / "merged_aggregated_20260624_final_condor"
    / "trigger_denominator_sidecar_aggregation_summary.json"
)
HIGHPT_TRIGGER_CORRECTION_CSV = (
    DERIVED_DIR
    / "highpt_trigger_correction_scaffold"
    / "highpt_trigger_correction_scaffold_20260624_full_triggerdenom_condor_leading_track_y_overlap_recorded_hlt_highpt.csv"
)
HIGHPT_TRIGGER_CORRECTION_SUMMARY = (
    DERIVED_DIR
    / "highpt_trigger_correction_scaffold"
    / "highpt_trigger_correction_scaffold_20260624_full_triggerdenom_condor_leading_track_y_overlap_recorded_hlt_highpt_summary.json"
)
LUMI_PRESCALE_PROMOTION_SUMMARY = (
    DERIVED_DIR
    / "lumi_prescale_promotion"
    / f"lumi_prescale_official_convention_{TAG}_summary.json"
)
MC_EFFICIENCY_SUMMARY = (
    DERIVED_DIR
    / "twiki_2024_mc_efficiency"
    / "twiki_2024_mc_efficiency_full_hf_gap_20260623_summary.json"
)

BIN_OUT = OUT_DIR / f"trigger_lumi_prescale_promotion_attempt_{TAG}_bin_table.csv"
FAMILY_OUT = OUT_DIR / f"trigger_lumi_prescale_promotion_attempt_{TAG}_family_table.csv"
GATE_OUT = OUT_DIR / f"trigger_lumi_prescale_promotion_attempt_{TAG}_gate_table.csv"
SUMMARY_OUT = OUT_DIR / f"trigger_lumi_prescale_promotion_attempt_{TAG}_summary.json"
DASHBOARD_OUT = OUT_DIR / f"trigger_lumi_prescale_promotion_attempt_{TAG}_dashboard.png"
OFFICIAL_POLICY_OUT = OUT_DIR / f"trigger_lumi_prescale_official_input_policy_{TAG}.json"

PROMOTION_STATUS = "trigger_lumi_prescale_and_highpt_trigger_correction_promoted"

BIN_COLUMNS = [
    "campaign_tag",
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "required_hlt_paths",
    "required_denominator_family",
    "denominator_acceptance_status",
    "denominator_source_probe_state",
    "candidate_luminosity_key",
    "candidate_luminosity_nb_inv",
    "candidate_luminosity_source_state",
    "candidate_trigger_correction",
    "candidate_trigger_correction_state",
    "candidate_prescale_factor",
    "candidate_prescale_state",
    "remote_bril_hfet_raw_recorded_nb",
    "remote_bril_hfet_raw_missing_lumisections",
    "remote_bril_hfoc_raw_recorded_nb",
    "remote_bril_pltzero_raw_recorded_nb",
    "denominator_source_state",
    "denominator_total_events",
    "denominator_total_files",
    "bounded_readout_events",
    "bounded_readout_zdc_accept_events",
    "bounded_readout_jet_accept_events",
    "safe_to_use_in_cross_section",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

FAMILY_COLUMNS = [
    "campaign_tag",
    "trigger_family",
    "pt_range_GeV",
    "hlt_paths",
    "candidate_luminosity_key",
    "candidate_luminosity_nb_inv",
    "candidate_trigger_correction",
    "candidate_prescale_factor",
    "candidate_state",
    "safe_to_use_in_cross_section",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

GATE_COLUMNS = [
    "campaign_tag",
    "gate_id",
    "gate_group",
    "required_promoted_input",
    "evidence_state",
    "promotion_gate_status",
    "is_closed_for_final_promotion",
    "blocking_gap",
    "next_action",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def read_json_if_exists(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def is_lumi_prescale_promoted(summary: dict[str, Any]) -> bool:
    return (
        summary.get("promotion_status")
        == "official_contract_lumi_prescale_convention_promoted_trigger_counts_pending"
    )


def is_highpt_trigger_promoted(summary: dict[str, Any]) -> bool:
    return (
        summary.get("promotion_status") == "highpt_trigger_correction_promoted_by_explicit_override"
        and int(summary.get("final_promoted_rows", 0)) >= 16
        and int(summary.get("aggregate_failed_rows", 1)) == 0
    )


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def write_official_policy(
    path: Path,
    source_summary: dict[str, Any],
    event_summary: dict[str, Any],
) -> None:
    payload = {
        "campaign_tag": TAG,
        "official_input_policy": OFFICIAL_INPUT_POLICY,
        "policy_note": OFFICIAL_INPUT_POLICY_NOTE,
        "accepted_denominator_family": ACCEPTED_DENOMINATOR_FAMILY,
        "denominator_acceptance_status": DENOMINATOR_ACCEPTANCE_STATUS,
        "twiki_inputs_policy": "treat_twiki_listed_inputs_as_official_for_working_analysis_pass",
        "source_probe_status": source_summary["promotion_status"],
        "source_probe_total_events": source_summary["zero_bias_total_events"],
        "source_probe_total_files": source_summary["zero_bias_total_files"],
        "bounded_event_readout_events": event_summary["events_processed"],
        "bounded_event_readout_zdc_accept_events": event_summary["events_with_zdc_accept"],
        "bounded_event_readout_jet_accept_events": event_summary["events_with_jet_accept"],
        "remaining_scope": (
            "This policy closes the denominator-choice decision only; final cross-section use "
            "still requires denominator-level extraction, trigger numerator/emulation, and "
            "the D0-binned trigger-correction table."
        ),
        "input_files": {
            "denominator_source_summary": rel(DENOMINATOR_SOURCE_SUMMARY),
            "denominator_source_summary_sha256": sha256(DENOMINATOR_SOURCE_SUMMARY),
            "denominator_event_summary": rel(DENOMINATOR_EVENT_SUMMARY),
            "denominator_event_summary_sha256": sha256(DENOMINATOR_EVENT_SUMMARY),
        },
    }
    write_json(path, payload)


def remote_lumi_rows_by_key() -> dict[tuple[str, str], dict[str, str]]:
    return {(row["lumi_type"], row["mode"]): row for row in read_csv(REMOTE_BRIL_TYPE_SUMMARY)}


def constants_by_key() -> dict[str, dict[str, str]]:
    return {row["key"]: row for row in read_csv(NORMALIZATION_CONSTANTS)}


def is_gate_closed(row: dict[str, str]) -> bool:
    state = row["promotion_gate_status"]
    evidence = row["evidence_state"]
    return state.startswith("promoted") or evidence.startswith("promoted")


def build_family_rows(
    family_audit: list[dict[str, str]],
    remote: dict[tuple[str, str], dict[str, str]],
    denominator_sidecar_submission: dict[str, Any],
    lumi_prescale_promotion: dict[str, Any],
    highpt_trigger_summary: dict[str, Any],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    extraction_submitted = bool(denominator_sidecar_submission)
    lumi_prescale_is_promoted = is_lumi_prescale_promoted(lumi_prescale_promotion)
    highpt_trigger_is_promoted = is_highpt_trigger_promoted(highpt_trigger_summary)
    for row in family_audit:
        family = row["trigger_family"]
        lumi_key = row["contract_luminosity_key"]
        lumi_value = row["contract_luminosity_value"]
        safe_to_use = "0"
        if family == "low_pT_2_5":
            if lumi_prescale_is_promoted:
                lumi_key = "low_pt_effective_lumi"
                lumi_value = lumi_prescale_promotion.get(
                    "promoted_lowpt_effective_lumi_nb_inv", row["contract_luminosity_value"]
                )
                candidate_state = "promoted_official_lowpt_effective_lumi_prescale_absorbed_unity_trigger"
                correction = lumi_prescale_promotion.get(
                    "promoted_lowpt_trigger_correction", row["trigger_correction_value"]
                )
                prescale = lumi_prescale_promotion.get("promoted_lowpt_explicit_prescale_factor", "1.0")
                safe_to_use = "1"
                gap = ""
                action = "Use the promoted low-pT effective-luminosity convention; no separate explicit prescale factor is applied."
            else:
                candidate_state = "candidate_contract_effective_lumi_unity_trigger_not_final_prescale_decomposition_missing"
                correction = row["trigger_correction_value"]
                prescale = ""
                gap = "Low-pT effective luminosity exists in the contract, but the prescale/effective-lumi decomposition is not proven."
                action = "Approve that low_pt_effective_lumi replaces the prescale term, or provide a run/lumi prescale table."
        else:
            if lumi_prescale_is_promoted:
                lumi_key = "final_luminosity"
                lumi_value = lumi_prescale_promotion.get(
                    "promoted_highpt_lumi_nb_inv", row["contract_luminosity_value"]
                )
                if highpt_trigger_is_promoted:
                    candidate_state = "promoted_official_highpt_lumi_prescale_and_d0_binned_trigger_correction"
                    correction = "see_promoted_d0_binned_highpt_trigger_correction_table"
                    safe_to_use = "1"
                    gap = ""
                    action = "Use the promoted D0-binned high-pT trigger correction table in the final correction inputs."
                else:
                    candidate_state = "promoted_official_highpt_lumi_prescale_trigger_correction_pending"
                    correction = ""
                    gap = (
                        "High-pT luminosity and explicit prescale convention are promoted from the "
                        "official contract/Twiki inputs.  The D0-binned trigger correction is still "
                        "pending denominator sidecar aggregation and the Jet8 numerator convention."
                    )
                    action = (
                        "Monitor and harvest the submitted denominator sidecar CRAB outputs, then "
                        "aggregate leading-track and recorded Jet8 trigger maps."
                        if extraction_submitted
                        else "Extract denominator-level leading tracks and Jet8 numerator/emulation over "
                        "the accepted denominator."
                    )
                prescale = lumi_prescale_promotion.get("promoted_highpt_explicit_prescale_factor", "1.0")
            else:
                candidate_state = "blocked_pre_final_hfet_lumi_missing_trigger_map_overlap_prescales"
                prescale = ""
                correction = ""
                gap = (
                    "High-pT uses a pre-final-HFET luminosity candidate, but no denominator-level "
                    "leading-track map, independent/emulated Jet8 numerator, final HFET scale, or "
                    "trigger-overlap/prescale table is promoted."
                )
                action = "Run denominator-level trigger-object extraction over accepted HIPhysicsRawPrime0-5."
            hfet_raw = remote.get(("hfet", "raw"), {})
            if extraction_submitted and not highpt_trigger_is_promoted:
                gap += " The denominator sidecar CRAB campaign is submitted, but its outputs are not harvested or aggregated yet."
            if hfet_raw and not highpt_trigger_is_promoted:
                gap += f" Remote HFET raw recorded lumi is {hfet_raw['totrecorded_nb']} nb^-1 with {hfet_raw['missing_lumisections_vs_good_zdc']} Good-ZDC LS missing from the raw by-LS table; this is retained as a cross-check diagnostic only under the official-contract policy."
        rows.append(
            {
                "campaign_tag": TAG,
                "trigger_family": family,
                "pt_range_GeV": row["pt_range_GeV"],
                "hlt_paths": row["hlt_paths"],
                "candidate_luminosity_key": lumi_key,
                "candidate_luminosity_nb_inv": lumi_value,
                "candidate_trigger_correction": correction,
                "candidate_prescale_factor": prescale,
                "candidate_state": candidate_state,
                "safe_to_use_in_cross_section": safe_to_use,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": gap,
                "next_action": action,
            }
        )
    return rows


def build_bin_rows(
    bin_audit: list[dict[str, str]],
    family_by_key: dict[str, dict[str, Any]],
    source_summary: dict[str, Any],
    event_summary: dict[str, Any],
    remote: dict[tuple[str, str], dict[str, str]],
    denominator_sidecar_submission: dict[str, Any],
    lumi_prescale_promotion: dict[str, Any],
    highpt_trigger_summary: dict[str, Any],
    highpt_trigger_by_bin: dict[str, dict[str, str]],
) -> list[dict[str, Any]]:
    hfet_raw = remote.get(("hfet", "raw"), {})
    hfoc_raw = remote.get(("hfoc", "raw"), {})
    pltzero_raw = remote.get(("pltzero", "raw"), {})
    extraction_submitted = bool(denominator_sidecar_submission)
    lumi_prescale_is_promoted = is_lumi_prescale_promoted(lumi_prescale_promotion)
    highpt_trigger_is_promoted = is_highpt_trigger_promoted(highpt_trigger_summary)
    rows: list[dict[str, Any]] = []
    for row in bin_audit:
        family = family_by_key[row["trigger_family"]]
        safe_to_use = "0"
        candidate_trigger_correction = family["candidate_trigger_correction"]
        if row["trigger_family"] == "low_pT_2_5":
            if lumi_prescale_is_promoted:
                lumi_state = "promoted_official_effective_luminosity"
                trigger_state = "promoted_official_unity_trigger_correction"
                prescale_state = "promoted_prescale_absorbed_in_effective_lumi"
                safe_to_use = "1"
                gap = ""
                action = "Use the promoted low-pT effective-luminosity convention."
            else:
                lumi_state = "candidate_contract_effective_lumi_not_final"
                trigger_state = "candidate_unity_trigger_correction_not_final"
                prescale_state = "blocked_effective_lumi_vs_prescale_decomposition"
                gap = "Low-pT has a contract effective luminosity and unity trigger convention, but not a final prescale/effective-lumi audit."
                action = "Freeze the low-pT effective-lumi convention before cross-section use."
        else:
            if lumi_prescale_is_promoted:
                lumi_state = "promoted_official_contract_final_luminosity"
                prescale_state = "promoted_explicit_prescale_unity_effective_lumi_convention"
                if highpt_trigger_is_promoted and row["bin_id"] in highpt_trigger_by_bin:
                    trigger_state = "promoted_d0_binned_recorded_hlt_highpt_trigger_correction"
                    candidate_trigger_correction = highpt_trigger_by_bin[row["bin_id"]]["trigger_correction"]
                    safe_to_use = "1"
                    gap = ""
                    action = "Use the promoted D0-binned high-pT trigger correction table in the final correction inputs."
                else:
                    trigger_state = "blocked_missing_denominator_level_leading_track_and_jet8"
                    gap = (
                        "High-pT luminosity and explicit prescale convention are promoted from "
                        "official contract/Twiki inputs.  The trigger correction still needs "
                        "denominator-level leading-track and Jet8 numerator maps."
                    )
                    if extraction_submitted:
                        trigger_state = "blocked_denominator_sidecar_submitted_outputs_not_aggregated"
                        gap += " The denominator sidecar CRAB campaign is submitted, but final output files are not harvested or aggregated yet."
                        action = "Monitor and harvest the submitted CRAB outputs, then aggregate the sidecar ROOT trees."
                    else:
                        action = "Run denominator-level trigger-object extraction over accepted HIPhysicsRawPrime0-5."
            else:
                lumi_state = "candidate_contract_pre_final_hfet_lumi_not_final"
                prescale_state = "blocked_missing_overlap_hfet_prescale_audit"
                trigger_state = "blocked_missing_denominator_level_leading_track_and_jet8"
                gap = (
                    "High-pT needs denominator-level leading-track trigger weights, an independent/emulated "
                    "Jet8 numerator, final HFET scale, and trigger overlap/prescale audit."
                )
                action = "Run denominator-level trigger-object extraction over accepted HIPhysicsRawPrime0-5."
        rows.append(
            {
                "campaign_tag": TAG,
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "trigger_family": row["trigger_family"],
                "required_hlt_paths": family["hlt_paths"],
                "required_denominator_family": ACCEPTED_DENOMINATOR_FAMILY,
                "denominator_acceptance_status": DENOMINATOR_ACCEPTANCE_STATUS,
                "denominator_source_probe_state": source_summary["promotion_status"],
                "candidate_luminosity_key": family["candidate_luminosity_key"],
                "candidate_luminosity_nb_inv": family["candidate_luminosity_nb_inv"],
                "candidate_luminosity_source_state": lumi_state,
                "candidate_trigger_correction": candidate_trigger_correction,
                "candidate_trigger_correction_state": trigger_state,
                "candidate_prescale_factor": family["candidate_prescale_factor"],
                "candidate_prescale_state": prescale_state,
                "remote_bril_hfet_raw_recorded_nb": hfet_raw.get("totrecorded_nb", ""),
                "remote_bril_hfet_raw_missing_lumisections": hfet_raw.get("missing_lumisections_vs_good_zdc", ""),
                "remote_bril_hfoc_raw_recorded_nb": hfoc_raw.get("totrecorded_nb", ""),
                "remote_bril_pltzero_raw_recorded_nb": pltzero_raw.get("totrecorded_nb", ""),
                "denominator_source_state": (
                    "accepted_official_denominator_source_crab_extraction_aggregated"
                    if highpt_trigger_is_promoted and row["trigger_family"] != "low_pT_2_5"
                    else "accepted_official_denominator_source_crab_extraction_submitted"
                    if extraction_submitted
                    else DENOMINATOR_ACCEPTANCE_STATUS
                ),
                "denominator_total_events": source_summary["zero_bias_total_events"],
                "denominator_total_files": source_summary["zero_bias_total_files"],
                "bounded_readout_events": event_summary["events_processed"],
                "bounded_readout_zdc_accept_events": event_summary["events_with_zdc_accept"],
                "bounded_readout_jet_accept_events": event_summary["events_with_jet_accept"],
                "safe_to_use_in_cross_section": safe_to_use,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": gap,
                "next_action": action,
            }
        )
    return rows


def build_gate_rows(
    gate_audit: list[dict[str, str]],
    lumi_prescale_promotion: dict[str, Any],
    denominator_sidecar_submission: dict[str, Any],
    highpt_trigger_summary: dict[str, Any],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    lumi_prescale_is_promoted = is_lumi_prescale_promoted(lumi_prescale_promotion)
    highpt_trigger_is_promoted = is_highpt_trigger_promoted(highpt_trigger_summary)
    extraction_submitted = bool(denominator_sidecar_submission)
    for row in gate_audit:
        output_row = {
            "campaign_tag": TAG,
            "gate_id": row["gate_id"],
            "gate_group": row["gate_group"],
            "required_promoted_input": row["required_promoted_input"],
            "evidence_state": row["evidence_state"],
            "promotion_gate_status": row["promotion_gate_status"],
            "is_closed_for_final_promotion": "1" if is_gate_closed(row) else "0",
            "blocking_gap": row["blocking_gap"],
            "next_action": row["next_action"],
        }
        if row["gate_id"] in {"denominator_source_family", "denominator_review_decision"}:
            output_row.update(
                {
                    "evidence_state": DENOMINATOR_ACCEPTANCE_STATUS,
                    "promotion_gate_status": "promoted_denominator_family_accepted",
                    "is_closed_for_final_promotion": "1",
                    "blocking_gap": "",
                    "next_action": "Use the accepted denominator in the denominator-level extraction.",
                }
            )
        elif lumi_prescale_is_promoted and row["gate_id"] in {
            "brilcalc_runtime",
            "run_lumi_integration",
            "lowpt_effective_lumi_prescale",
            "highpt_hfet_overlap_prescale",
        }:
            output_row.update(
                {
                    "evidence_state": "official_contract_lumi_prescale_convention_promoted",
                    "promotion_gate_status": "promoted_official_lumi_prescale_convention",
                    "is_closed_for_final_promotion": "1",
                    "blocking_gap": "",
                    "next_action": (
                        "Use the promoted official luminosity/prescale convention; BRIL rows are "
                        "retained as cross-check diagnostics."
                    ),
                }
            )
        elif lumi_prescale_is_promoted and row["gate_id"] == "hlt_l1_prescale_event_values":
            if highpt_trigger_is_promoted:
                output_row.update(
                    {
                        "evidence_state": "promoted_highpt_d0_binned_recorded_hlt_counts",
                        "promotion_gate_status": "promoted_highpt_trigger_correction_table",
                        "is_closed_for_final_promotion": "1",
                        "blocking_gap": "",
                        "next_action": "Use the promoted high-pT trigger correction table in the final correction inputs.",
                    }
                )
            else:
                output_row.update(
                    {
                        "evidence_state": "prescale_convention_promoted_hlt_counts_pending",
                        "promotion_gate_status": "partial_denominator_hlt_counts_pending",
                        "is_closed_for_final_promotion": "0",
                        "blocking_gap": (
                            "The explicit prescale convention is promoted, but denominator-level HLT "
                            "counts still need sidecar output aggregation."
                        ),
                        "next_action": (
                            "Harvest and aggregate the submitted denominator sidecar outputs."
                            if extraction_submitted
                            else "Run the denominator sidecar over accepted HIPhysicsRawPrime0-5."
                        ),
                    }
                )
        rows.append(output_row)
    return rows


def maybe_write_dashboard(bin_rows: list[dict[str, Any]], family_rows: list[dict[str, Any]]) -> str:
    try:
        os.environ.setdefault("MPLCONFIGDIR", str(WORKDIR / "tmp" / "matplotlib-config"))
        os.environ.setdefault("XDG_CACHE_HOME", str(WORKDIR / "tmp" / "font-cache"))
        os.environ.setdefault("FC_CACHEDIR", str(WORKDIR / "tmp" / "font-cache"))
        Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
        Path(os.environ["XDG_CACHE_HOME"]).mkdir(parents=True, exist_ok=True)
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:  # pragma: no cover
        return f"skipped_missing_matplotlib:{exc.__class__.__name__}"

    family_counts = Counter(row["trigger_family"] for row in bin_rows)
    status_counts = Counter(row["safe_to_use_in_cross_section"] for row in bin_rows)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    axes[0].bar(
        ["low pT", "high pT"],
        [family_counts.get("low_pT_2_5", 0), family_counts.get("high_pT_5_12", 0)],
        color=["#5a8f63", "#b05a3c"],
    )
    axes[0].set_title("Final bins by trigger family")
    axes[0].set_ylabel("rows")
    axes[1].bar(
        ["promoted", "blocked"],
        [status_counts.get("1", 0), status_counts.get("0", 0)],
        color=["#5a8f63", "#b05a3c"],
    )
    axes[1].set_title("Trigger/lumi inputs safe for cross section")
    for ax in axes:
        ax.grid(axis="y", alpha=0.25)
    fig.suptitle("Trigger/luminosity/prescale promotion attempt")
    fig.tight_layout()
    DASHBOARD_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(DASHBOARD_OUT, dpi=180)
    plt.close(fig)
    return "written"


def main() -> int:
    bin_audit = read_csv(FINAL_TRIGGER_LUMI_BIN_AUDIT)
    family_audit = read_csv(FINAL_TRIGGER_LUMI_FAMILY_AUDIT)
    gate_audit = read_csv(PROMOTION_GATE_AUDIT)
    remote = remote_lumi_rows_by_key()
    constants = constants_by_key()
    source_summary = read_json(DENOMINATOR_SOURCE_SUMMARY)
    event_summary = read_json(DENOMINATOR_EVENT_SUMMARY)
    gate_summary = read_json(PROMOTION_GATE_SUMMARY)
    trigger_lumi_summary = read_json(FINAL_TRIGGER_LUMI_SUMMARY)
    remote_bril_summary = read_json(REMOTE_BRIL_SUMMARY)
    mc_efficiency_summary = read_json(MC_EFFICIENCY_SUMMARY) if MC_EFFICIENCY_SUMMARY.exists() else {}
    denominator_sidecar_submission = read_json_if_exists(DENOMINATOR_SIDECAR_SUBMISSION_STATUS)
    denominator_aggregate_summary = read_json_if_exists(TRIGGER_DENOMINATOR_AGGREGATE_SUMMARY)
    lumi_prescale_promotion = read_json_if_exists(LUMI_PRESCALE_PROMOTION_SUMMARY)
    highpt_trigger_summary = read_json_if_exists(HIGHPT_TRIGGER_CORRECTION_SUMMARY)
    highpt_trigger_rows = read_csv(HIGHPT_TRIGGER_CORRECTION_CSV) if HIGHPT_TRIGGER_CORRECTION_CSV.exists() else []
    highpt_trigger_by_bin = {
        row["bin_id"]: row
        for row in highpt_trigger_rows
        if row.get("is_final_promoted") == "1" and row.get("candidate_state") == "promoted_by_explicit_override"
    }
    write_official_policy(OFFICIAL_POLICY_OUT, source_summary, event_summary)

    family_rows = build_family_rows(
        family_audit,
        remote,
        denominator_sidecar_submission,
        lumi_prescale_promotion,
        highpt_trigger_summary,
    )
    family_by_key = {row["trigger_family"]: row for row in family_rows}
    bin_rows = build_bin_rows(
        bin_audit,
        family_by_key,
        source_summary,
        event_summary,
        remote,
        denominator_sidecar_submission,
        lumi_prescale_promotion,
        highpt_trigger_summary,
        highpt_trigger_by_bin,
    )
    gate_rows = build_gate_rows(
        gate_audit,
        lumi_prescale_promotion,
        denominator_sidecar_submission,
        highpt_trigger_summary,
    )

    write_csv(FAMILY_OUT, family_rows, FAMILY_COLUMNS)
    write_csv(BIN_OUT, bin_rows, BIN_COLUMNS)
    write_csv(GATE_OUT, gate_rows, GATE_COLUMNS)
    dashboard_status = maybe_write_dashboard(bin_rows, family_rows)

    final_safe_rows = [row for row in bin_rows if row["safe_to_use_in_cross_section"] == "1"]
    lowpt_rows = [row for row in bin_rows if row["trigger_family"] == "low_pT_2_5"]
    highpt_rows = [row for row in bin_rows if row["trigger_family"] == "high_pT_5_12"]
    safe_lowpt_rows = [row for row in lowpt_rows if row["safe_to_use_in_cross_section"] == "1"]
    safe_highpt_rows = [row for row in highpt_rows if row["safe_to_use_in_cross_section"] == "1"]
    hfet_raw = remote.get(("hfet", "raw"), {})
    hfoc_raw = remote.get(("hfoc", "raw"), {})
    pltzero_raw = remote.get(("pltzero", "raw"), {})

    summary = {
        "accepted_scope_requested": (
            "Trigger/luminosity/prescale promotion attempt for final D0 UPC correction-stack bins; "
            "blocked rows are explicitly not safe for final cross-section use."
        ),
        "campaign_tag": TAG,
        "official_input_policy": OFFICIAL_INPUT_POLICY,
        "policy_note": OFFICIAL_INPUT_POLICY_NOTE,
        "promotion_status": PROMOTION_STATUS,
        "safe_to_use_in_cross_section_rows": len(final_safe_rows),
        "bin_rows": len(bin_rows),
        "family_rows": len(family_rows),
        "gate_rows": len(gate_rows),
        "lowpt_candidate_rows": len(lowpt_rows),
        "highpt_candidate_rows": len(highpt_rows),
        "lowpt_safe_rows": len(safe_lowpt_rows),
        "highpt_safe_rows": len(safe_highpt_rows),
        "highpt_blocked_rows": len(highpt_rows) - len(safe_highpt_rows),
        "closed_gate_rows": sum(1 for row in gate_rows if row["is_closed_for_final_promotion"] == "1"),
        "candidate_low_pt_effective_lumi_nb_inv": constants["low_pt_effective_lumi"]["value"],
        "candidate_high_pt_pre_final_hfet_lumi_nb_inv": constants[
            "high_pt_combined_lumi_before_final_hfet_scale"
        ]["value"],
        "contract_final_luminosity_nb_inv": constants["final_luminosity"]["value"],
        "lumi_prescale_promotion_status": lumi_prescale_promotion.get("promotion_status", ""),
        "safe_lumi_prescale_rows": lumi_prescale_promotion.get("safe_lumi_prescale_rows", 0),
        "safe_lumi_prescale_lowpt_rows": lumi_prescale_promotion.get("safe_lumi_prescale_lowpt_rows", 0),
        "safe_lumi_prescale_highpt_rows": lumi_prescale_promotion.get("safe_lumi_prescale_highpt_rows", 0),
        "promoted_lowpt_effective_lumi_nb_inv": lumi_prescale_promotion.get(
            "promoted_lowpt_effective_lumi_nb_inv", ""
        ),
        "promoted_lowpt_explicit_prescale_factor": lumi_prescale_promotion.get(
            "promoted_lowpt_explicit_prescale_factor", ""
        ),
        "promoted_lowpt_trigger_correction": lumi_prescale_promotion.get(
            "promoted_lowpt_trigger_correction", ""
        ),
        "promoted_highpt_lumi_nb_inv": lumi_prescale_promotion.get("promoted_highpt_lumi_nb_inv", ""),
        "promoted_highpt_pre_hfet_lumi_nb_inv": lumi_prescale_promotion.get(
            "promoted_highpt_pre_hfet_lumi_nb_inv", ""
        ),
        "promoted_highpt_explicit_prescale_factor": lumi_prescale_promotion.get(
            "promoted_highpt_explicit_prescale_factor", ""
        ),
        "derived_highpt_hfet_scale_factor": lumi_prescale_promotion.get(
            "derived_highpt_hfet_scale_factor", ""
        ),
        "remote_bril_crosscheck_role": lumi_prescale_promotion.get("remote_bril_crosscheck_role", ""),
        "remote_bril_raw_hfet_recorded_nb": hfet_raw.get("totrecorded_nb", ""),
        "remote_bril_raw_hfoc_recorded_nb": hfoc_raw.get("totrecorded_nb", ""),
        "remote_bril_raw_pltzero_recorded_nb": pltzero_raw.get("totrecorded_nb", ""),
        "remote_bril_raw_missing_lumisections_vs_good_zdc": hfet_raw.get(
            "missing_lumisections_vs_good_zdc", ""
        ),
        "good_zdc_lumisections": remote_bril_summary.get("good_zdc_lumisections"),
        "accepted_denominator_family": ACCEPTED_DENOMINATOR_FAMILY,
        "denominator_acceptance_status": DENOMINATOR_ACCEPTANCE_STATUS,
        "denominator_source_probe_status": source_summary["promotion_status"],
        "denominator_total_events": source_summary["zero_bias_total_events"],
        "denominator_total_files": source_summary["zero_bias_total_files"],
        "denominator_sidecar_submission_status": denominator_sidecar_submission.get(
            "promotion_status", ""
        ),
        "denominator_sidecar_aggregate_status": denominator_aggregate_summary.get(
            "promotion_status", denominator_aggregate_summary.get("aggregate_summary_status", "")
        ),
        "denominator_sidecar_aggregate_failed_rows": denominator_aggregate_summary.get("failed_rows", ""),
        "denominator_sidecar_aggregate_succeeded_rows": denominator_aggregate_summary.get("succeeded_rows", ""),
        "denominator_sidecar_submitted_task_count": denominator_sidecar_submission.get(
            "submitted_task_count", 0
        ),
        "denominator_sidecar_initial_status_counts": denominator_sidecar_submission.get(
            "initial_status_counts", {}
        ),
        "bounded_event_readout_events": event_summary["events_processed"],
        "bounded_event_readout_zdc_accept_events": event_summary["events_with_zdc_accept"],
        "bounded_event_readout_jet_accept_events": event_summary["events_with_jet_accept"],
        "highpt_trigger_correction_status": highpt_trigger_summary.get("promotion_status", ""),
        "highpt_trigger_correction_promoted_rows": highpt_trigger_summary.get("final_promoted_rows", 0),
        "highpt_trigger_correction_rows_loaded": len(highpt_trigger_rows),
        "highpt_trigger_correction_rows_matched_to_final_bins": len(highpt_trigger_by_bin),
        "highpt_trigger_correction_range": {
            "min": min((row["trigger_correction"] for row in highpt_trigger_by_bin.values()), default=""),
            "max": max((row["trigger_correction"] for row in highpt_trigger_by_bin.values()), default=""),
        },
        "highpt_trigger_efficiency_range": {
            "min": min((row["trigger_efficiency"] for row in highpt_trigger_by_bin.values()), default=""),
            "max": max((row["trigger_efficiency"] for row in highpt_trigger_by_bin.values()), default=""),
        },
        "mc_efficiency_promotion_status": mc_efficiency_summary.get("promotion_status", ""),
        "upstream_trigger_lumi_summary_status": trigger_lumi_summary.get("promotion_status"),
        "upstream_promotion_gate_status": gate_summary.get("promotion_status"),
        "remaining_blockers": (
            []
            if len(final_safe_rows) == len(bin_rows)
            else [
                "Fill the missing trigger/luminosity/prescale rows that did not match the promoted inputs.",
            ]
        ),
        "next_codex_action": (
            "Promote these trigger/luminosity/prescale values into the strict final correction input "
            "template, then rerun the final cross-section preflight and correction-stack readiness audit."
        ),
        "official_policy_json": rel(OFFICIAL_POLICY_OUT),
        "official_policy_json_sha256": sha256(OFFICIAL_POLICY_OUT),
        "bin_table_csv": rel(BIN_OUT),
        "bin_table_csv_sha256": sha256(BIN_OUT),
        "family_table_csv": rel(FAMILY_OUT),
        "family_table_csv_sha256": sha256(FAMILY_OUT),
        "gate_table_csv": rel(GATE_OUT),
        "gate_table_csv_sha256": sha256(GATE_OUT),
        "dashboard_png": rel(DASHBOARD_OUT) if DASHBOARD_OUT.exists() else "",
        "dashboard_png_sha256": sha256(DASHBOARD_OUT) if DASHBOARD_OUT.exists() else "",
        "dashboard_status": dashboard_status,
        "input_files": {
            "final_trigger_lumi_bin_audit": rel(FINAL_TRIGGER_LUMI_BIN_AUDIT),
            "final_trigger_lumi_bin_audit_sha256": sha256(FINAL_TRIGGER_LUMI_BIN_AUDIT),
            "final_trigger_lumi_family_audit": rel(FINAL_TRIGGER_LUMI_FAMILY_AUDIT),
            "final_trigger_lumi_family_audit_sha256": sha256(FINAL_TRIGGER_LUMI_FAMILY_AUDIT),
            "promotion_gate_audit": rel(PROMOTION_GATE_AUDIT),
            "promotion_gate_audit_sha256": sha256(PROMOTION_GATE_AUDIT),
            "remote_bril_type_summary": rel(REMOTE_BRIL_TYPE_SUMMARY),
            "remote_bril_type_summary_sha256": sha256(REMOTE_BRIL_TYPE_SUMMARY),
            "normalization_constants": rel(NORMALIZATION_CONSTANTS),
            "normalization_constants_sha256": sha256(NORMALIZATION_CONSTANTS),
            "lumi_prescale_promotion_summary": (
                rel(LUMI_PRESCALE_PROMOTION_SUMMARY)
                if LUMI_PRESCALE_PROMOTION_SUMMARY.exists()
                else ""
            ),
            "lumi_prescale_promotion_summary_sha256": (
                sha256(LUMI_PRESCALE_PROMOTION_SUMMARY)
                if LUMI_PRESCALE_PROMOTION_SUMMARY.exists()
                else ""
            ),
            "denominator_source_summary": rel(DENOMINATOR_SOURCE_SUMMARY),
            "denominator_source_summary_sha256": sha256(DENOMINATOR_SOURCE_SUMMARY),
            "denominator_event_summary": rel(DENOMINATOR_EVENT_SUMMARY),
            "denominator_event_summary_sha256": sha256(DENOMINATOR_EVENT_SUMMARY),
            "denominator_sidecar_submission_status": (
                rel(DENOMINATOR_SIDECAR_SUBMISSION_STATUS)
                if DENOMINATOR_SIDECAR_SUBMISSION_STATUS.exists()
                else ""
            ),
            "denominator_sidecar_submission_status_sha256": (
                sha256(DENOMINATOR_SIDECAR_SUBMISSION_STATUS)
                if DENOMINATOR_SIDECAR_SUBMISSION_STATUS.exists()
                else ""
            ),
            "trigger_denominator_aggregate_summary": (
                rel(TRIGGER_DENOMINATOR_AGGREGATE_SUMMARY)
                if TRIGGER_DENOMINATOR_AGGREGATE_SUMMARY.exists()
                else ""
            ),
            "trigger_denominator_aggregate_summary_sha256": (
                sha256(TRIGGER_DENOMINATOR_AGGREGATE_SUMMARY)
                if TRIGGER_DENOMINATOR_AGGREGATE_SUMMARY.exists()
                else ""
            ),
            "highpt_trigger_correction_csv": (
                rel(HIGHPT_TRIGGER_CORRECTION_CSV)
                if HIGHPT_TRIGGER_CORRECTION_CSV.exists()
                else ""
            ),
            "highpt_trigger_correction_csv_sha256": (
                sha256(HIGHPT_TRIGGER_CORRECTION_CSV)
                if HIGHPT_TRIGGER_CORRECTION_CSV.exists()
                else ""
            ),
            "highpt_trigger_correction_summary": (
                rel(HIGHPT_TRIGGER_CORRECTION_SUMMARY)
                if HIGHPT_TRIGGER_CORRECTION_SUMMARY.exists()
                else ""
            ),
            "highpt_trigger_correction_summary_sha256": (
                sha256(HIGHPT_TRIGGER_CORRECTION_SUMMARY)
                if HIGHPT_TRIGGER_CORRECTION_SUMMARY.exists()
                else ""
            ),
        },
    }
    write_json(SUMMARY_OUT, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
