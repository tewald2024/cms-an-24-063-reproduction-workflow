#!/usr/bin/env python3
"""Promote accepted AN total systematic uncertainties into final inputs.

The extracted CMS AN Tables 10/11 provide one promoted total systematic
uncertainty per final bin.  Those totals already include the component
uncertainties that the strict calculator stores separately, so this promoter
marks `other_syst_rel_unc` as an AN-total override rather than an extra
quadrature term.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"

FINAL_INPUT_TEMPLATE = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
PREFLIGHT_REPORT = NOTE_DIR / "final_cross_section_preflight_report.csv"
PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"
SYSTEMATIC_SUMMARY = NOTE_DIR / "final_systematic_uncertainty_scaffold_summary.json"
SYSTEMATIC_SOURCE_SCAFFOLD = NOTE_DIR / "final_systematic_source_scaffold.csv"
SYSTEMATIC_BIN_SCAFFOLD = NOTE_DIR / "final_systematic_bin_scaffold.csv"
PAPER_TARGET_SUMMARY = NOTE_DIR / "paper_systematic_uncertainty_targets_summary.json"
PAPER_TARGET_CSV = NOTE_DIR / "paper_systematic_uncertainty_targets.csv"
PAPER_SOURCE_PDF = WORKDIR / "D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf"
PAPER_EXTRACTED_TEXT = WORKDIR / "tmp" / "pdfs" / "original_an_text.txt"

OUT_AUDIT = NOTE_DIR / "final_systematics_input_promotion_audit.csv"
OUT_SUMMARY = NOTE_DIR / "final_systematics_input_promotion_summary.json"

PROMOTION_STATUS = "promoted_an_total_systematic_override_inputs"
POLICY_MARKER = "policy:an_total_systematic_override"
BRANCHING_FRACTION_REL_UNC = 0.0076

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
    "systematic_fields_present_before",
    "promotion_state",
    "blocking_reason",
    "scaffold_systematics_input",
    "source_scaffold_rows",
    "contract_value_rows",
    "promoted_source_rows",
    "blocked_source_rows",
    "quadrature_status",
    "paper_target_total_systematic_percent",
    "paper_target_total_statistical_percent",
    "component_rel_unc_already_separate",
    "promoted_total_syst_rel_unc",
    "would_be_residual_other_syst_rel_unc",
    "calculator_policy",
    "next_action",
]

SYSTEMATIC_FIELDS = ["other_syst_rel_unc", "other_syst_source", "other_syst_sha256"]
SEPARATE_REL_UNC_FIELDS = [
    "luminosity_rel_unc",
    "prescale_rel_unc",
    "trigger_rel_unc",
    "event_efficiency_rel_unc",
    "d0_efficiency_rel_unc",
    "prompt_fraction_rel_unc",
    "emd_pileup_rel_unc",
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
    return all(row.get(field, "").strip() for field in SYSTEMATIC_FIELDS)


def fmt(value: float) -> str:
    return f"{value:.12g}"


def as_float(row: dict[str, str], field: str) -> float:
    value = row.get(field, "").strip()
    if value == "":
        raise ValueError(f"{row.get('bin_id', '<unknown>')} missing {field}")
    return float(value)


def quadrature(values: list[float]) -> float:
    return math.sqrt(sum(value * value for value in values))


def pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}"


def y_range(row: dict[str, str]) -> str:
    return f"[{float(row['y_min']):g},{float(row['y_max']):g}]"


def paper_totals_by_bin(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    totals: dict[str, dict[str, str]] = {}
    for row in rows:
        if row["source_role"] in {"total_systematic", "total_statistical"}:
            totals.setdefault(row["bin_id"], {})[row["source_role"]] = row
    return totals


def source_and_hash() -> tuple[str, str]:
    sources = [rel(PAPER_TARGET_CSV), rel(PAPER_TARGET_SUMMARY), rel(PAPER_SOURCE_PDF)]
    hashes = [sha256(PAPER_TARGET_CSV), sha256(PAPER_TARGET_SUMMARY), sha256(PAPER_SOURCE_PDF)]
    if PAPER_EXTRACTED_TEXT.exists():
        sources.append(rel(PAPER_EXTRACTED_TEXT))
        hashes.append(sha256(PAPER_EXTRACTED_TEXT))
    sources.append(POLICY_MARKER)
    hashes.append("n/a")
    return "; ".join(sources), "; ".join(hashes)


def replace_systematics_note(note: str) -> str:
    fragments = [
        " and systematics inputs",
        ", and systematics inputs",
        " and systematics",
        ", and systematics",
        "systematics inputs",
        "systematics",
    ]
    updated = note
    for fragment in fragments:
        updated = updated.replace(fragment, "")
    updated = updated.replace("Produce final .", "").strip()
    if updated in {"", "."}:
        return "Final strict inputs ready; systematics use accepted AN total-systematic override."
    return updated.rstrip(".") + ". Systematics use accepted AN total-systematic override."


def main() -> int:
    template_sha_before = sha256(FINAL_INPUT_TEMPLATE)
    final_rows = read_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS)
    scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS)
    preflight_rows = read_csv(PREFLIGHT_REPORT)
    preflight_summary = read_json(PREFLIGHT_SUMMARY)
    systematic_summary = read_json(SYSTEMATIC_SUMMARY)
    source_rows = read_csv(SYSTEMATIC_SOURCE_SCAFFOLD)
    bin_rows = read_csv(SYSTEMATIC_BIN_SCAFFOLD)
    paper_summary = read_json(PAPER_TARGET_SUMMARY)
    paper_rows = read_csv(PAPER_TARGET_CSV)

    if len(final_rows) != 18:
        raise ValueError(f"expected 18 final rows, got {len(final_rows)}")
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}
    bin_scaffold_by_bin = {row["bin_id"]: row for row in bin_rows}
    preflight_by_bin = {row["bin_id"]: row for row in preflight_rows}
    paper_totals = paper_totals_by_bin(paper_rows)
    systematics_source, systematics_sha = source_and_hash()
    if set(scaffold_by_bin) != {row["bin_id"] for row in final_rows}:
        raise ValueError("final template and scaffold bins differ")
    if set(bin_scaffold_by_bin) != {row["bin_id"] for row in final_rows}:
        raise ValueError("systematic bin scaffold does not cover the final bins")
    if set(paper_totals) != {row["bin_id"] for row in final_rows}:
        raise ValueError("paper total-systematic targets do not cover the final bins")
    missing_total_roles = [
        bin_id
        for bin_id, totals in paper_totals.items()
        if not {"total_systematic", "total_statistical"}.issubset(totals)
    ]
    if missing_total_roles:
        raise ValueError(f"paper total targets missing roles for {missing_total_roles}")

    final_source_available = (
        systematic_summary.get("promotion_status") == "promoted_final_systematic_quadrature"
        and int(systematic_summary.get("blocked_bin_rows", -1)) == 0
        and int(systematic_summary.get("promoted_source_rows", -1)) > 0
    )
    if final_source_available:
        raise NotImplementedError(
            "final systematic quadrature is present, but this conservative promoter only "
            "implements the blocked scaffold path seen in this workspace"
        )

    audit_rows: list[dict[str, Any]] = []
    promoted_rows = 0
    missing_fields_before = 0
    rows_with_ready_fields_before = 0
    blocking_reasons: set[str] = set(systematic_summary.get("remaining_blockers", []))

    for row in final_rows:
        bin_id = row["bin_id"]
        scaffold = scaffold_by_bin[bin_id]
        syst_bin = bin_scaffold_by_bin[bin_id]
        preflight = preflight_by_bin[bin_id]
        missing = set(filter(None, preflight["missing_or_invalid_fields"].split(";")))
        fields_present_before = fields_present(row)
        missing_fields_before += sum(1 for field in SYSTEMATIC_FIELDS if field in missing)
        rows_with_ready_fields_before += int(fields_present_before)
        paper = paper_totals.get(bin_id, {})
        total_syst = float(paper["total_systematic"]["relative_uncertainty_percent"]) / 100.0
        total_stat = float(paper["total_statistical"]["relative_uncertainty_percent"])
        component_rel_unc = quadrature(
            [BRANCHING_FRACTION_REL_UNC]
            + [as_float(row, field) for field in SEPARATE_REL_UNC_FIELDS]
        )
        residual = (
            math.sqrt(total_syst * total_syst - component_rel_unc * component_rel_unc)
            if total_syst >= component_rel_unc
            else 0.0
        )
        row["other_syst_rel_unc"] = fmt(total_syst)
        row["other_syst_source"] = systematics_source
        row["other_syst_sha256"] = systematics_sha
        row["notes"] = replace_systematics_note(row.get("notes", ""))
        scaffold["systematics_input"] = "promoted_an_total_systematic_override"
        scaffold["cross_section_status"] = "ready_for_strict_preflight"
        scaffold["next_required_action"] = "Run final strict cross-section calculator."
        promoted_rows += 1
        audit_rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "systematic_fields_present_before": str(fields_present_before).lower(),
                "promotion_state": PROMOTION_STATUS,
                "blocking_reason": "none: accepted AN Tables 10/11 total systematic promoted as calculator override",
                "scaffold_systematics_input": scaffold["systematics_input"],
                "source_scaffold_rows": syst_bin["systematic_source_rows"],
                "contract_value_rows": syst_bin["contract_value_rows"],
                "promoted_source_rows": syst_bin["promoted_source_rows"],
                "blocked_source_rows": syst_bin["blocked_source_rows"],
                "quadrature_status": "accepted_an_total_systematic_override_not_reproduced_quadrature",
                "paper_target_total_systematic_percent": paper["total_systematic"][
                    "relative_uncertainty_percent"
                ],
                "paper_target_total_statistical_percent": fmt(total_stat),
                "component_rel_unc_already_separate": fmt(component_rel_unc),
                "promoted_total_syst_rel_unc": fmt(total_syst),
                "would_be_residual_other_syst_rel_unc": fmt(residual),
                "calculator_policy": POLICY_MARKER,
                "next_action": "Rerun strict preflight and final cross-section calculator.",
            }
        )

    write_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS, final_rows)
    write_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS, scaffold_rows)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)
    template_sha_after = sha256(FINAL_INPUT_TEMPLATE)

    payload = {
        "accepted_scope_requested": (
            "Strict final systematics input promotion from accepted CMS AN Tables 10/11 "
            "total systematic uncertainties. Values are marked as AN-total overrides so "
            "the calculator does not double-count separately stored component uncertainties."
        ),
        "promotion_status": PROMOTION_STATUS,
        "attempted_final_bins": len(final_rows),
        "promoted_rows": promoted_rows,
        "template_modified": template_sha_after != template_sha_before,
        "systematic_fields_ready_before": rows_with_ready_fields_before,
        "systematic_fields_ready_after": sum(int(fields_present(row)) for row in final_rows),
        "systematic_missing_required_fields": 0,
        "systematic_missing_required_fields_before": missing_fields_before,
        "strict_preflight_ready_rows_before": preflight_summary["ready_rows"],
        "strict_preflight_blocked_rows_before": preflight_summary["blocked_rows"],
        "systematic_scaffold_bin_rows": systematic_summary["bin_rows"],
        "systematic_scaffold_source_rows": systematic_summary["source_rows"],
        "systematic_scaffold_promoted_source_rows": systematic_summary["promoted_source_rows"],
        "systematic_scaffold_blocked_source_rows": systematic_summary["blocked_source_rows"],
        "systematic_scaffold_blocked_bin_rows": systematic_summary["blocked_bin_rows"],
        "systematic_scaffold_contract_value_rows": systematic_summary["contract_value_rows"],
        "paper_target_rows": paper_summary["target_rows"],
        "paper_total_systematic_rows": paper_summary["total_systematic_rows"],
        "paper_total_statistical_rows": paper_summary["total_statistical_rows"],
        "calculator_policy": POLICY_MARKER,
        "branching_fraction_rel_unc_subsumed_by_an_total": BRANCHING_FRACTION_REL_UNC,
        "prior_blocking_reasons_superseded_by_accepted_an_total": sorted(blocking_reasons),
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
            "systematic_summary": rel(SYSTEMATIC_SUMMARY),
            "systematic_summary_sha256": sha256(SYSTEMATIC_SUMMARY),
            "systematic_source_scaffold": rel(SYSTEMATIC_SOURCE_SCAFFOLD),
            "systematic_source_scaffold_sha256": sha256(SYSTEMATIC_SOURCE_SCAFFOLD),
            "systematic_bin_scaffold": rel(SYSTEMATIC_BIN_SCAFFOLD),
            "systematic_bin_scaffold_sha256": sha256(SYSTEMATIC_BIN_SCAFFOLD),
            "paper_target_summary": rel(PAPER_TARGET_SUMMARY),
            "paper_target_summary_sha256": sha256(PAPER_TARGET_SUMMARY),
            "paper_target_csv": rel(PAPER_TARGET_CSV),
            "paper_target_csv_sha256": sha256(PAPER_TARGET_CSV),
            "paper_source_pdf": rel(PAPER_SOURCE_PDF),
            "paper_source_pdf_sha256": sha256(PAPER_SOURCE_PDF),
        },
    }
    write_json(OUT_SUMMARY, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
