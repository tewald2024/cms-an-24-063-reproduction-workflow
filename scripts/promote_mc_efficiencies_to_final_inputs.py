#!/usr/bin/env python3
"""Promote official Twiki 2024 MC efficiencies into the strict final template."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"

FINAL_INPUT_TEMPLATE = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
EFFICIENCY_CSV = (
    DERIVED_DIR
    / "twiki_2024_mc_efficiency"
    / "twiki_2024_mc_efficiency_prompt_final_bins_full_hf_gap_20260623.csv"
)
EFFICIENCY_SUMMARY = (
    DERIVED_DIR
    / "twiki_2024_mc_efficiency"
    / "twiki_2024_mc_efficiency_full_hf_gap_20260623_summary.json"
)
OUT_AUDIT = NOTE_DIR / "final_mc_efficiency_input_promotion_audit.csv"
OUT_SUMMARY = NOTE_DIR / "final_mc_efficiency_input_promotion_summary.json"

PROMOTION_STATUS = "official_twiki_2024_mc_efficiency_fields_promoted_into_strict_final_inputs"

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
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "source_abs_y_range",
    "source_efficiency_bin_id",
    "event_denominator_events",
    "event_numerator_events",
    "event_efficiency",
    "event_efficiency_rel_unc",
    "d0_denominator_events",
    "d0_numerator_events",
    "d0_efficiency",
    "d0_efficiency_rel_unc",
    "combined_efficiency_product",
    "nominal_efficiency_from_source",
    "product_minus_nominal_abs",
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


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def fmt(value: float) -> str:
    return f"{value:.12g}"


def rel_unc(unc: float, value: float) -> str:
    if value <= 0:
        raise ValueError("cannot compute relative uncertainty for nonpositive value")
    return fmt(unc / value)


def binomial_eff(numerator: int, denominator: int) -> tuple[float, float]:
    if denominator <= 0:
        raise ValueError("efficiency denominator is nonpositive")
    if numerator < 0 or numerator > denominator:
        raise ValueError("efficiency numerator is outside [0, denominator]")
    eff = numerator / denominator
    unc = math.sqrt(max(eff * (1.0 - eff), 0.0) / denominator)
    return eff, unc


def pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}"


def abs_y_range(row: dict[str, str]) -> str:
    y_min = float(row["y_min"])
    y_max = float(row["y_max"])
    if y_min < 0.0 < y_max:
        lo = 0.0
        hi = max(abs(y_min), abs(y_max))
    else:
        lo = min(abs(y_min), abs(y_max))
        hi = max(abs(y_min), abs(y_max))
    return f"{lo:g}-{hi:g}"


def concise_next_action(row: dict[str, str]) -> str:
    if float(row["pt_min_GeV"]) >= 8.0 and row["photon_direction_label"] == "gammaN":
        return "Rerun on canonical/full-stat input and produce prompt-fraction, EM-pileup, and systematics inputs."
    if row["photon_direction_label"] == "Ngamma":
        return "Produce Ngamma final raw-yield workspace, prompt-fraction, EM-pileup, and systematics inputs."
    return "Produce final raw-yield workspace, prompt-fraction, EM-pileup, and systematics inputs."


def main() -> int:
    final_rows = read_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS)
    scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS)
    efficiency_rows = read_csv(EFFICIENCY_CSV)
    summary = json.loads(EFFICIENCY_SUMMARY.read_text())

    if summary.get("promotion_status") != "official_twiki_2024_prompt_mc_efficiency_full_hf_gap":
        raise ValueError("Twiki 2024 MC efficiency summary is not promoted")
    if int(summary.get("nominal_prompt_final_rows", 0)) != 12:
        raise ValueError("Twiki 2024 MC efficiency summary does not contain 12 nominal prompt final rows")
    if not bool(summary.get("all_hf_gap_applied", False)):
        raise ValueError("Twiki 2024 MC efficiency summary does not have HF-gap applied to all rows")

    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}
    if {row["bin_id"] for row in final_rows} != set(scaffold_by_bin):
        raise ValueError("final template and scaffold bins differ")

    efficiency_by_key = {
        (row["topology"], row["pt_range_GeV"], row["abs_y_range"]): row
        for row in efficiency_rows
        if row["efficiency_role"] == "nominal_prompt_final_bin"
    }
    source = f"{rel(EFFICIENCY_CSV)}; {rel(EFFICIENCY_SUMMARY)}"
    source_hash = f"{sha256(EFFICIENCY_CSV)}; {sha256(EFFICIENCY_SUMMARY)}"
    audit_rows: list[dict[str, Any]] = []

    for row in final_rows:
        key = (row["topology"], pt_range(row), abs_y_range(row))
        if key not in efficiency_by_key:
            raise ValueError(f"{row['bin_id']} does not match a promoted Twiki MC efficiency row")
        eff = efficiency_by_key[key]

        event_den = int(eff["denominator_generated_leading_signal_event_count"])
        event_num = int(eff["primary_cluster_hf_gap_event_count"])
        d0_den = event_num
        d0_num = int(eff["primary_cluster_hf_gap_recommended_selected_same_genbin_event_count"])
        event_eff, event_unc = binomial_eff(event_num, event_den)
        d0_eff, d0_unc = binomial_eff(d0_num, d0_den)
        combined = event_eff * d0_eff
        nominal = float(eff["nominal_efficiency"])
        closure_abs = abs(combined - nominal)
        if closure_abs > 5e-13:
            raise ValueError(f"{row['bin_id']} event*D0 efficiency does not reproduce nominal source efficiency")

        row["event_efficiency"] = fmt(event_eff)
        row["event_efficiency_rel_unc"] = rel_unc(event_unc, event_eff)
        row["event_efficiency_source"] = source
        row["event_efficiency_sha256"] = source_hash
        row["d0_efficiency"] = fmt(d0_eff)
        row["d0_efficiency_rel_unc"] = rel_unc(d0_unc, d0_eff)
        row["d0_efficiency_source"] = source
        row["d0_efficiency_sha256"] = source_hash

        scaffold = scaffold_by_bin[row["bin_id"]]
        scaffold["event_efficiency_input"] = (
            "promoted_official_twiki_2024_event_efficiency="
            f"{row['event_efficiency']}"
        )
        scaffold["d0_efficiency_input"] = (
            "promoted_official_twiki_2024_conditional_d0_efficiency="
            f"{row['d0_efficiency']}"
        )
        scaffold["next_required_action"] = concise_next_action(scaffold)
        row["notes"] = scaffold["next_required_action"]

        audit_rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": f"{row['y_min']},{row['y_max']}",
                "source_abs_y_range": eff["abs_y_range"],
                "source_efficiency_bin_id": eff["bin_id"],
                "event_denominator_events": event_den,
                "event_numerator_events": event_num,
                "event_efficiency": row["event_efficiency"],
                "event_efficiency_rel_unc": row["event_efficiency_rel_unc"],
                "d0_denominator_events": d0_den,
                "d0_numerator_events": d0_num,
                "d0_efficiency": row["d0_efficiency"],
                "d0_efficiency_rel_unc": row["d0_efficiency_rel_unc"],
                "combined_efficiency_product": fmt(combined),
                "nominal_efficiency_from_source": eff["nominal_efficiency"],
                "product_minus_nominal_abs": fmt(closure_abs),
                "promotion_state": PROMOTION_STATUS,
                "source_csv": source,
                "source_sha256": source_hash,
            }
        )

    write_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS, final_rows)
    write_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS, scaffold_rows)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)

    event_values = [float(row["event_efficiency"]) for row in audit_rows]
    d0_values = [float(row["d0_efficiency"]) for row in audit_rows]
    payload = {
        "accepted_scope_requested": (
            "Promote official Twiki 2024 MC event-efficiency and conditional D0-efficiency "
            "fields into the strict final input template. The two factors reproduce the "
            "promoted nominal MC selection efficiency row-by-row."
        ),
        "promotion_status": PROMOTION_STATUS,
        "promoted_rows": len(audit_rows),
        "event_efficiency_promoted_rows": len(audit_rows),
        "d0_efficiency_promoted_rows": len(audit_rows),
        "signed_y_bins_reuse_abs_y_efficiency_rows": True,
        "event_efficiency_min": min(event_values),
        "event_efficiency_max": max(event_values),
        "d0_efficiency_min": min(d0_values),
        "d0_efficiency_max": max(d0_values),
        "max_product_minus_nominal_abs": max(float(row["product_minus_nominal_abs"]) for row in audit_rows),
        "remaining_scope": (
            "Raw yields, prompt fractions, EM pileup, and other systematic uncertainties "
            "are still required before any final cross section can be computed."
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
            "twiki_2024_mc_efficiency_csv": rel(EFFICIENCY_CSV),
            "twiki_2024_mc_efficiency_csv_sha256": sha256(EFFICIENCY_CSV),
            "twiki_2024_mc_efficiency_summary": rel(EFFICIENCY_SUMMARY),
            "twiki_2024_mc_efficiency_summary_sha256": sha256(EFFICIENCY_SUMMARY),
        },
    }
    write_json(OUT_SUMMARY, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
