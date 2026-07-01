#!/usr/bin/env python3
"""Promote trigger/luminosity/prescale inputs into the strict final template."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"

FINAL_INPUT_TEMPLATE = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
OUT_AUDIT = NOTE_DIR / "final_trigger_lumi_prescale_input_promotion_audit.csv"
OUT_SUMMARY = NOTE_DIR / "final_trigger_lumi_prescale_input_promotion_summary.json"

LUMI_PRESCALE_BIN_TABLE = (
    DERIVED_DIR
    / "lumi_prescale_promotion"
    / "lumi_prescale_official_convention_20260623_bin_table.csv"
)
LUMI_PRESCALE_SUMMARY = (
    DERIVED_DIR
    / "lumi_prescale_promotion"
    / "lumi_prescale_official_convention_20260623_summary.json"
)
TRIGGER_LUMI_PRESCALE_SUMMARY = (
    DERIVED_DIR
    / "trigger_lumi_prescale_promotion"
    / "trigger_lumi_prescale_promotion_attempt_20260623_summary.json"
)
HIGHPT_TRIGGER_CSV = (
    DERIVED_DIR
    / "highpt_trigger_correction_scaffold"
    / "highpt_trigger_correction_scaffold_20260624_full_triggerdenom_condor_leading_track_y_overlap_recorded_hlt_highpt.csv"
)
HIGHPT_TRIGGER_SUMMARY = (
    DERIVED_DIR
    / "highpt_trigger_correction_scaffold"
    / "highpt_trigger_correction_scaffold_20260624_full_triggerdenom_condor_leading_track_y_overlap_recorded_hlt_highpt_summary.json"
)

PROMOTION_STATUS = "trigger_lumi_prescale_fields_promoted_into_strict_final_inputs"

INPUT_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield",
    "raw_yield_stat_unc",
    "raw_yield_source",
    "raw_yield_sha256",
    "luminosity_nb_inv",
    "luminosity_rel_unc",
    "luminosity_source",
    "luminosity_sha256",
    "prescale",
    "prescale_rel_unc",
    "prescale_source",
    "prescale_sha256",
    "trigger_efficiency",
    "trigger_rel_unc",
    "trigger_source",
    "trigger_sha256",
    "event_efficiency",
    "event_efficiency_rel_unc",
    "event_efficiency_source",
    "event_efficiency_sha256",
    "d0_efficiency",
    "d0_efficiency_rel_unc",
    "d0_efficiency_source",
    "d0_efficiency_sha256",
    "prompt_fraction",
    "prompt_fraction_rel_unc",
    "prompt_fraction_source",
    "prompt_fraction_sha256",
    "emd_pileup_efficiency",
    "emd_pileup_rel_unc",
    "emd_pileup_source",
    "emd_pileup_sha256",
    "other_syst_rel_unc",
    "other_syst_source",
    "other_syst_sha256",
    "notes",
]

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

AUDIT_COLUMNS = [
    "bin_id",
    "trigger_family",
    "luminosity_nb_inv",
    "prescale",
    "trigger_efficiency",
    "trigger_rel_unc",
    "trigger_correction",
    "promotion_state",
    "source_csv",
    "source_sha256",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path, columns: list[str] | None = None) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if columns is not None and reader.fieldnames != columns:
            raise ValueError(f"{rel(path)} columns {reader.fieldnames}; expected {columns}")
        return list(reader)


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def is_lowpt(row: dict[str, str]) -> bool:
    return float(row["pt_min_GeV"]) == 2.0 and float(row["pt_max_GeV"]) == 5.0


def concise_next_action(row: dict[str, str]) -> str:
    if is_lowpt(row):
        return "Produce final raw-yield workspace, efficiency tables, prompt fraction, EM pileup correction, and systematics."
    if row["photon_direction_label"] == "Ngamma":
        return "Produce Ngamma final high-pT raw-yield workspace, efficiency tables, prompt fraction, EM pileup correction, and systematics."
    if float(row["pt_min_GeV"]) >= 8.0:
        return "Rerun on canonical/full-stat input and produce efficiency, prompt-fraction, EM-pileup, and systematics inputs."
    return "Produce final high-pT raw-yield workspace, efficiency tables, prompt fraction, EM pileup correction, and systematics."


def main() -> int:
    input_rows = read_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS)
    scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS)
    lumi_rows = read_csv(LUMI_PRESCALE_BIN_TABLE)
    lumi_summary = read_json(LUMI_PRESCALE_SUMMARY)
    trigger_promotion_summary = (
        read_json(TRIGGER_LUMI_PRESCALE_SUMMARY) if TRIGGER_LUMI_PRESCALE_SUMMARY.exists() else {}
    )
    highpt_rows = read_csv(HIGHPT_TRIGGER_CSV)
    highpt_summary = read_json(HIGHPT_TRIGGER_SUMMARY)

    if trigger_promotion_summary.get("promotion_status") not in {
        "",
        "trigger_lumi_prescale_and_highpt_trigger_correction_promoted",
    }:
        raise ValueError("trigger/lumi/prescale promotion summary is not in a promoted state")
    if highpt_summary.get("promotion_status") != "highpt_trigger_correction_promoted_by_explicit_override":
        raise ValueError("high-pT trigger correction table is not promoted")
    if int(highpt_summary.get("final_promoted_rows", 0)) < 16:
        raise ValueError("high-pT trigger correction table does not cover the 16 high-pT final bins")

    lumi_by_bin = {row["bin_id"]: row for row in lumi_rows}
    highpt_by_bin = {
        row["bin_id"]: row
        for row in highpt_rows
        if row.get("is_final_promoted") == "1" and row.get("candidate_state") == "promoted_by_explicit_override"
    }
    input_by_bin = {row["bin_id"]: row for row in input_rows}
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}
    if set(input_by_bin) != set(scaffold_by_bin):
        raise ValueError("final template and scaffold bins differ")

    lumi_source = f"{rel(LUMI_PRESCALE_BIN_TABLE)}; {rel(LUMI_PRESCALE_SUMMARY)}"
    lumi_source_sha = f"{sha256(LUMI_PRESCALE_BIN_TABLE)}; {sha256(LUMI_PRESCALE_SUMMARY)}"
    highpt_source = f"{rel(HIGHPT_TRIGGER_CSV)}; {rel(HIGHPT_TRIGGER_SUMMARY)}"
    highpt_source_sha = f"{sha256(HIGHPT_TRIGGER_CSV)}; {sha256(HIGHPT_TRIGGER_SUMMARY)}"

    audit_rows: list[dict[str, Any]] = []
    for bin_id, row in input_by_bin.items():
        if bin_id not in lumi_by_bin:
            raise ValueError(f"{bin_id} missing from lumi/prescale bin table")
        lumi_row = lumi_by_bin[bin_id]
        lowpt = is_lowpt(row)

        row["luminosity_nb_inv"] = lumi_row["official_luminosity_nb_inv"]
        row["luminosity_rel_unc"] = lumi_summary["contract_final_luminosity_relative_uncertainty"]
        row["luminosity_source"] = lumi_source
        row["luminosity_sha256"] = lumi_source_sha
        row["prescale"] = lumi_row["explicit_prescale_factor"]
        row["prescale_rel_unc"] = "0.0"
        row["prescale_source"] = lumi_source
        row["prescale_sha256"] = lumi_source_sha

        scaffold = scaffold_by_bin[bin_id]
        if lowpt:
            row["trigger_efficiency"] = "1.0"
            row["trigger_rel_unc"] = "0.0"
            row["trigger_source"] = lumi_source
            row["trigger_sha256"] = lumi_source_sha
            trigger_correction = "1.0"
            scaffold["luminosity_input"] = (
                f"promoted low_pt_effective_lumi_nb_inv={row['luminosity_nb_inv']} "
                "from official Twiki/contract convention"
            )
            scaffold["luminosity_status"] = "promoted_official_lowpt_effective_luminosity"
            scaffold["prescale_input"] = "promoted_explicit_prescale_1_absorbed_in_effective_lumi"
            scaffold["trigger_correction_input"] = "promoted_official_lowpt_unity_trigger_efficiency"
            source_csv = lumi_source
            source_sha = lumi_source_sha
        else:
            if bin_id not in highpt_by_bin:
                raise ValueError(f"{bin_id} missing from promoted high-pT trigger table")
            trigger_row = highpt_by_bin[bin_id]
            row["trigger_efficiency"] = trigger_row["trigger_efficiency"]
            row["trigger_rel_unc"] = trigger_row["trigger_efficiency_stat_unc_rel"]
            row["trigger_source"] = highpt_source
            row["trigger_sha256"] = highpt_source_sha
            trigger_correction = trigger_row["trigger_correction"]
            scaffold["luminosity_input"] = (
                f"promoted final_luminosity_nb_inv={row['luminosity_nb_inv']} "
                "from official Twiki/contract convention"
            )
            scaffold["luminosity_status"] = "promoted_official_contract_final_luminosity"
            scaffold["prescale_input"] = "promoted_explicit_prescale_1"
            scaffold["trigger_correction_input"] = (
                "promoted_d0_binned_recorded_hlt_highpt_trigger_efficiency="
                f"{row['trigger_efficiency']}; correction={trigger_correction}"
            )
            source_csv = highpt_source
            source_sha = highpt_source_sha

        scaffold["next_required_action"] = concise_next_action(scaffold)
        row["notes"] = scaffold["next_required_action"]
        audit_rows.append(
            {
                "bin_id": bin_id,
                "trigger_family": "low_pT_2_5" if lowpt else "high_pT_5_12",
                "luminosity_nb_inv": row["luminosity_nb_inv"],
                "prescale": row["prescale"],
                "trigger_efficiency": row["trigger_efficiency"],
                "trigger_rel_unc": row["trigger_rel_unc"],
                "trigger_correction": trigger_correction,
                "promotion_state": PROMOTION_STATUS,
                "source_csv": source_csv,
                "source_sha256": source_sha,
            }
        )

    write_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS, input_rows)
    write_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS, scaffold_rows)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)

    highpt_audit_rows = [row for row in audit_rows if row["trigger_family"] == "high_pT_5_12"]
    lowpt_audit_rows = [row for row in audit_rows if row["trigger_family"] == "low_pT_2_5"]
    summary = {
        "accepted_scope_requested": (
            "Promote trigger/luminosity/prescale fields only into the strict final input "
            "template; other correction-stack ingredients remain intentionally untouched."
        ),
        "promotion_status": PROMOTION_STATUS,
        "promoted_rows": len(audit_rows),
        "promoted_lowpt_rows": len(lowpt_audit_rows),
        "promoted_highpt_rows": len(highpt_audit_rows),
        "remaining_scope": (
            "Raw yields, event efficiencies, D0 efficiencies, prompt fractions, EM pileup, "
            "and other systematics are still required before any final cross section can be computed."
        ),
        "outputs": {
            "final_correction_inputs_template": rel(FINAL_INPUT_TEMPLATE),
            "final_correction_inputs_template_sha256": sha256(FINAL_INPUT_TEMPLATE),
            "final_correction_stack_scaffold": rel(FINAL_STACK_SCAFFOLD),
            "final_correction_stack_scaffold_sha256": sha256(FINAL_STACK_SCAFFOLD),
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": sha256(OUT_AUDIT),
        },
        "input_files": {
            "lumi_prescale_bin_table": rel(LUMI_PRESCALE_BIN_TABLE),
            "lumi_prescale_bin_table_sha256": sha256(LUMI_PRESCALE_BIN_TABLE),
            "lumi_prescale_summary": rel(LUMI_PRESCALE_SUMMARY),
            "lumi_prescale_summary_sha256": sha256(LUMI_PRESCALE_SUMMARY),
            "trigger_lumi_prescale_summary": (
                rel(TRIGGER_LUMI_PRESCALE_SUMMARY) if TRIGGER_LUMI_PRESCALE_SUMMARY.exists() else ""
            ),
            "trigger_lumi_prescale_summary_sha256": (
                sha256(TRIGGER_LUMI_PRESCALE_SUMMARY) if TRIGGER_LUMI_PRESCALE_SUMMARY.exists() else ""
            ),
            "highpt_trigger_csv": rel(HIGHPT_TRIGGER_CSV),
            "highpt_trigger_csv_sha256": sha256(HIGHPT_TRIGGER_CSV),
            "highpt_trigger_summary": rel(HIGHPT_TRIGGER_SUMMARY),
            "highpt_trigger_summary_sha256": sha256(HIGHPT_TRIGGER_SUMMARY),
        },
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
