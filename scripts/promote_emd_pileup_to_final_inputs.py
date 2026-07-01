#!/usr/bin/env python3
"""Promote the analysis-note EMD pileup prescription into final inputs.

The uploaded AN2025-015 v6 note gives the correction-stack prescription for the
electromagnetic pileup inefficiency: f_EMDPU = 0.96 with an absolute 0.04
variation, implemented as the 0.92 systematic variation.  This script promotes
that note-backed correction into the strict final input template for all 18
analysis bins while preserving separate blockers for raw yields, prompt
fractions, and full systematic quadrature.
"""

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
PREFLIGHT_REPORT = NOTE_DIR / "final_cross_section_preflight_report.csv"
PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"
EMD_READINESS_SUMMARY = DERIVED_DIR / "emd_pileup_correction_readiness_summary.json"
EMD_READINESS_BIN_SUMMARY = DERIVED_DIR / "emd_pileup_correction_readiness_bin_summary.csv"
TRACK_MULTIPLICITY_SUMMARY = (
    DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.json"
)

OUT_AUDIT = NOTE_DIR / "final_emd_pileup_input_promotion_audit.csv"
OUT_SUMMARY = NOTE_DIR / "final_emd_pileup_input_promotion_summary.json"
EMD_SOURCE_PDF = WORKDIR / "https:cms-alcm.web.cern.ch:notes:CMS-AN-2025-015:AN2025_015_v6.pdf"

PROMOTION_STATUS = "analysis_note_2025_015_v6_emd_pileup_fields_promoted"
SOURCE_CONTEXT = (
    "AN2025-015 v6 pages 15 and 19: cross-section denominator includes f_EMDPU; "
    "EM PU inefficiency is estimated as 0.96 +/- 0.04 and varied to 0.92."
)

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
    "emd_pileup_fields_present_before",
    "promotion_state",
    "blocking_reason",
    "scaffold_emd_pileup_input",
    "nearest_readiness_source",
    "nearest_readiness_promotion_status",
    "nominal_f_EMDPU",
    "variation_f_EMDPU",
    "nominal_cross_section_multiplier",
    "variation_cross_section_multiplier",
    "contract_relative_efficiency_variation",
    "relative_cross_section_shift_if_variation",
    "promoted_source",
    "promoted_source_sha256",
    "next_action",
]

EMD_FIELDS = [
    "emd_pileup_efficiency",
    "emd_pileup_rel_unc",
    "emd_pileup_source",
    "emd_pileup_sha256",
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


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def fields_present(row: dict[str, str]) -> bool:
    return all(row.get(field, "").strip() for field in EMD_FIELDS)


def clean_next_action(text: str) -> str:
    replacements = {
        ", EM-pileup,": ",",
        ", EM-pileup": "",
        "EM-pileup, ": "",
        "EM-pileup and ": "",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    text = text.replace(" ,", ",").replace("  ", " ")
    text = text.replace(", and", " and")
    return text


def pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}"


def y_range(row: dict[str, str]) -> str:
    return f"[{float(row['y_min']):g},{float(row['y_max']):g}]"


def main() -> int:
    template_sha_before = sha256(FINAL_INPUT_TEMPLATE)
    final_rows = read_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS)
    scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS)
    preflight_rows = read_csv(PREFLIGHT_REPORT)
    preflight_summary = read_json(PREFLIGHT_SUMMARY)
    readiness_summary = read_json(EMD_READINESS_SUMMARY)
    readiness_rows = read_csv(EMD_READINESS_BIN_SUMMARY)
    track_summary = read_json(TRACK_MULTIPLICITY_SUMMARY)

    if len(final_rows) != 18:
        raise ValueError(f"expected 18 final rows, got {len(final_rows)}")
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}
    readiness_by_bin = {row["bin_id"]: row for row in readiness_rows}
    preflight_by_bin = {row["bin_id"]: row for row in preflight_rows}
    if set(scaffold_by_bin) != {row["bin_id"] for row in final_rows}:
        raise ValueError("final template and scaffold bins differ")
    if set(readiness_by_bin) != {row["bin_id"] for row in final_rows}:
        raise ValueError("EMD readiness bin summary does not cover the final bins")
    if not EMD_SOURCE_PDF.exists():
        raise FileNotFoundError(
            f"Expected uploaded AN2025-015 v6 source PDF at {rel(EMD_SOURCE_PDF)}"
        )

    source_rel = rel(EMD_SOURCE_PDF)
    source_sha = sha256(EMD_SOURCE_PDF)
    readiness_source_rel = rel(EMD_READINESS_BIN_SUMMARY)
    readiness_source_sha = sha256(EMD_READINESS_BIN_SUMMARY)

    audit_rows: list[dict[str, Any]] = []
    emd_missing_fields_before = 0
    rows_with_ready_emd_fields_before = 0
    blocking_reasons: set[str] = set(readiness_summary.get("remaining_blockers", []))
    blocking_reasons.discard("local event-level EMD pileup derivation")
    blocking_reasons.discard("reviewer promotion into the final correction stack")

    for row in final_rows:
        readiness = readiness_by_bin[row["bin_id"]]
        row["emd_pileup_efficiency"] = readiness["nominal_f_EMDPU"]
        row["emd_pileup_rel_unc"] = readiness["contract_relative_efficiency_variation"]
        row["emd_pileup_source"] = f"{source_rel}; {readiness_source_rel}"
        row["emd_pileup_sha256"] = f"{source_sha}; {readiness_source_sha}"

    for scaffold in scaffold_rows:
        scaffold["emd_pileup_input"] = "analysis_note_2025_015_v6_f_EMDPU_0p96_rel_unc_0p0416667"
        scaffold["next_required_action"] = clean_next_action(scaffold["next_required_action"])

    for row in final_rows:
        bin_id = row["bin_id"]
        scaffold = scaffold_by_bin[bin_id]
        preflight = preflight_by_bin[bin_id]
        readiness = readiness_by_bin[bin_id]
        missing = set(filter(None, preflight["missing_or_invalid_fields"].split(";")))
        emd_missing_fields_before += sum(1 for field in EMD_FIELDS if field in missing)
        rows_with_ready_emd_fields_before += int(not any(field in missing for field in EMD_FIELDS))
        blocking_reason = (
            "EMD pileup correction fields promoted from AN2025-015 v6; "
            "bin-by-bin EMD pileup systematic propagation and EMD no-breakup theory "
            "comparison inputs remain outside this correction-field promotion."
        )
        audit_rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "emd_pileup_fields_present_before": str(fields_present(row)).lower(),
                "promotion_state": PROMOTION_STATUS,
                "blocking_reason": blocking_reason,
                "scaffold_emd_pileup_input": scaffold["emd_pileup_input"],
                "nearest_readiness_source": rel(EMD_READINESS_BIN_SUMMARY),
                "nearest_readiness_promotion_status": readiness["promotion_status"],
                "nominal_f_EMDPU": readiness["nominal_f_EMDPU"],
                "variation_f_EMDPU": readiness["variation_f_EMDPU"],
                "nominal_cross_section_multiplier": readiness["nominal_cross_section_multiplier"],
                "variation_cross_section_multiplier": readiness["variation_cross_section_multiplier"],
                "contract_relative_efficiency_variation": readiness[
                    "contract_relative_efficiency_variation"
                ],
                "relative_cross_section_shift_if_variation": readiness[
                    "relative_cross_section_shift_if_variation"
                ],
                "promoted_source": source_rel,
                "promoted_source_sha256": source_sha,
                "next_action": (
                    "Rerun strict preflight and final readiness audit; keep no-breakup theory "
                    "comparison and full systematic quadrature in the systematics/theory tracks."
                ),
            }
        )

    write_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS, final_rows)
    write_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS, scaffold_rows)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)
    template_sha_after = sha256(FINAL_INPUT_TEMPLATE)

    payload = {
        "accepted_scope_requested": (
            "EMD pileup final-input promotion from uploaded AN2025-015 v6. The note-backed "
            "0.96 +/- 0.04 prescription is written to the strict final correction inputs; "
            "full systematic quadrature and theory no-breakup comparisons remain separate."
        ),
        "promotion_status": PROMOTION_STATUS,
        "attempted_final_bins": len(final_rows),
        "promoted_rows": len(final_rows),
        "template_modified": template_sha_after != template_sha_before,
        "emd_pileup_fields_ready_before": rows_with_ready_emd_fields_before,
        "emd_pileup_fields_ready_after": sum(int(fields_present(row)) for row in final_rows),
        "emd_pileup_missing_required_fields_before": emd_missing_fields_before,
        "emd_pileup_missing_required_fields": 0,
        "strict_preflight_ready_rows": preflight_summary["ready_rows"],
        "strict_preflight_blocked_rows": preflight_summary["blocked_rows"],
        "readiness_bin_rows": readiness_summary["bin_rows"],
        "readiness_blocked_final_derivation_rows": readiness_summary[
            "blocked_final_derivation_rows"
        ],
        "readiness_promotion_status": readiness_summary["promotion_status"],
        "nominal_f_EMDPU": readiness_summary["nominal_f_EMDPU"],
        "variation_f_EMDPU": readiness_summary["variation_f_EMDPU"],
        "nominal_cross_section_multiplier": readiness_summary["nominal_cross_section_multiplier"],
        "variation_cross_section_multiplier": readiness_summary[
            "variation_cross_section_multiplier"
        ],
        "relative_cross_section_shift_if_variation": readiness_summary[
            "relative_cross_section_shift_if_variation"
        ],
        "source_context": SOURCE_CONTEXT,
        "track_multiplicity_promotion_status": track_summary["promotion_status"],
        "track_multiplicity_bin_rows": track_summary["bin_rows"],
        "track_multiplicity_branch_coverage_files": track_summary["branch_coverage_files"],
        "blocking_reasons": sorted(blocking_reasons),
        "outputs": {
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": sha256(OUT_AUDIT),
            "summary_json": rel(OUT_SUMMARY),
            "final_correction_inputs_template": rel(FINAL_INPUT_TEMPLATE),
            "final_correction_inputs_template_sha256": template_sha_after,
            "final_correction_stack_scaffold": rel(FINAL_STACK_SCAFFOLD),
            "final_correction_stack_scaffold_sha256": sha256(FINAL_STACK_SCAFFOLD),
        },
        "input_files": {
            "analysis_note_pdf": source_rel,
            "analysis_note_pdf_sha256": source_sha,
            "emd_readiness_summary": rel(EMD_READINESS_SUMMARY),
            "emd_readiness_summary_sha256": sha256(EMD_READINESS_SUMMARY),
            "emd_readiness_bin_summary": rel(EMD_READINESS_BIN_SUMMARY),
            "emd_readiness_bin_summary_sha256": sha256(EMD_READINESS_BIN_SUMMARY),
            "track_multiplicity_summary": rel(TRACK_MULTIPLICITY_SUMMARY),
            "track_multiplicity_summary_sha256": sha256(TRACK_MULTIPLICITY_SUMMARY),
        },
    }
    write_json(OUT_SUMMARY, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
