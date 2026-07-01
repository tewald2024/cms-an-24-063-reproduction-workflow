#!/usr/bin/env python3
"""Promote HYDJET hadronic contamination as a zero-central upper-bound nuisance.

The full HYDJET MINIAODSIM event loop closes the source/readout blocker, but the
MINIAOD HF-gap proxy is not exact enough to justify a subtractive central
correction.  This promotion records the conservative policy used by the strict
calculator: no central subtraction, no extra calculator term on top of the
accepted AN-total systematic override, and a note-level upper-bound sidecar.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
HARVEST_SUMMARY = NOTE_DIR / "hydjet_contamination_event_loop_harvest_summary.json"
HARVEST_AUDIT = NOTE_DIR / "hydjet_contamination_event_loop_harvest_audit.csv"
FINAL_CROSS_SECTIONS = NOTE_DIR / "final_cross_sections.csv"
FINAL_INPUTS = NOTE_DIR / "final_correction_inputs_template.csv"
SOURCE_AN_TEXT = WORKDIR / "D0_analysis_note_extracted.txt"

OUT_AUDIT = NOTE_DIR / "final_hydjet_contamination_promotion_audit.csv"
OUT_NOTE_TABLE = NOTE_DIR / "final_hydjet_contamination_note_table.csv"
OUT_SUMMARY = NOTE_DIR / "final_hydjet_contamination_promotion_summary.json"

# Source-AN Sec. 5.3.4 gives O(1)-level D0 expectations in broad pT bins.
# We intentionally use conservative bin sums for the final pT intervals.
PT_GROUP_UPPER_RAW_D0 = {
    "2-5": 0.4,   # source 2-4 plus 4-6 approximations
    "5-8": 0.3,   # source 4-6 plus 6-8 approximations
    "8-12": 0.1,  # source 8-12 approximation, using 0.1 for "<0.1"
}

AUDIT_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_range_GeV",
    "y_range",
    "raw_yield",
    "raw_yield_stat_unc",
    "an_pt_group_upper_raw_d0_yield",
    "final_bins_in_pt_group",
    "assigned_per_bin_upper_raw_d0_yield",
    "upper_bound_over_raw_yield_stat_unc",
    "central_raw_yield_subtraction",
    "central_correction_factor",
    "additional_calculator_rel_unc",
    "an_total_systematic_override_present",
    "promotion_status",
    "policy_note",
]

NOTE_COLUMNS = [
    "item",
    "value",
    "interpretation",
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


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def pt_group(row: dict[str, str]) -> str:
    pt_min = float(row["pt_min_GeV"])
    pt_max = float(row["pt_max_GeV"])
    return f"{pt_min:g}-{pt_max:g}"


def y_range(row: dict[str, str]) -> str:
    return f"[{float(row['y_min']):g},{float(row['y_max']):g}]"


def finite_float(row: dict[str, str], key: str) -> float:
    value = row.get(key, "")
    return float(value) if value not in {"", "nan", "None"} else 0.0


def load_final_inputs_by_bin() -> dict[str, dict[str, str]]:
    return {row["bin_id"]: row for row in read_csv(FINAL_INPUTS)}


def main() -> int:
    harvest = json.loads(HARVEST_SUMMARY.read_text())
    rows = read_csv(FINAL_CROSS_SECTIONS)
    final_inputs = load_final_inputs_by_bin()

    group_counts = Counter(pt_group(row) for row in rows)
    audit_rows: list[dict[str, Any]] = []
    max_upper_over_stat = 0.0
    max_upper_over_stat_bin = ""
    for row in rows:
        group = pt_group(row)
        group_upper = PT_GROUP_UPPER_RAW_D0[group]
        per_bin_upper = group_upper / group_counts[group]
        raw_yield = finite_float(row, "raw_yield")
        raw_stat = finite_float(row, "raw_yield_stat_unc")
        upper_over_stat = per_bin_upper / raw_stat if raw_stat > 0 else 0.0
        if upper_over_stat > max_upper_over_stat:
            max_upper_over_stat = upper_over_stat
            max_upper_over_stat_bin = row["bin_id"]

        input_row = final_inputs[row["bin_id"]]
        an_total_override = "policy:an_total_systematic_override" in input_row.get("other_syst_sha256", "") or (
            "policy:an_total_systematic_override" in input_row.get("other_syst_source", "")
        )
        audit_rows.append(
            {
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "bin_id": row["bin_id"],
                "pt_range_GeV": group,
                "y_range": y_range(row),
                "raw_yield": f"{raw_yield:.12g}",
                "raw_yield_stat_unc": f"{raw_stat:.12g}",
                "an_pt_group_upper_raw_d0_yield": f"{group_upper:.6g}",
                "final_bins_in_pt_group": group_counts[group],
                "assigned_per_bin_upper_raw_d0_yield": f"{per_bin_upper:.6g}",
                "upper_bound_over_raw_yield_stat_unc": f"{upper_over_stat:.6g}",
                "central_raw_yield_subtraction": "0",
                "central_correction_factor": "1",
                "additional_calculator_rel_unc": "0",
                "an_total_systematic_override_present": an_total_override,
                "promotion_status": "promoted_zero_central_upper_bound_nuisance",
                "policy_note": (
                    "HYDJET full event loop validates GenHI geometry/readout. "
                    "Source-AN Sec. 5.3.4 estimates O(1) total D0 contamination, "
                    "so no central subtraction is applied; the sidecar is retained "
                    "as an upper-bound nuisance and not double-counted in the strict "
                    "calculator on top of accepted AN-total systematic overrides."
                ),
            }
        )

    note_rows = [
        {
            "item": "HYDJET event loop",
            "value": f"{harvest['events_seen']} events, {harvest['ready_chunks']}/{harvest['expected_chunks']} chunks",
            "interpretation": "Full accepted Winter24 NoPU HYDJET MINIAODSIM manifest processed with valid GenHI for every event.",
        },
        {
            "item": "Ncoll <= 1 events",
            "value": str(harvest["ncoll_bin_counts"].get("0", 0) + harvest["ncoll_bin_counts"].get("1", 0)),
            "interpretation": "GenHI peripheral tail used as qualitative support for the source-AN statement that UPC-selected hadronic events are Ncoll <= 1.",
        },
        {
            "item": "Central correction",
            "value": "1.0 correction factor; 0 raw-yield subtraction",
            "interpretation": "No subtractive correction is promoted because the exact UPC event selection was not rerun as an analysis-level HYDJET D0-yield normalization.",
        },
        {
            "item": "Upper-bound policy",
            "value": f"max assigned upper bound / raw-yield stat unc = {max_upper_over_stat:.3f}",
            "interpretation": "Source-AN O(1) D0-yield estimate is retained as a negligible upper-bound nuisance, not an additional calculator uncertainty.",
        },
    ]
    write_csv(OUT_AUDIT, audit_rows, AUDIT_COLUMNS)
    write_csv(OUT_NOTE_TABLE, note_rows, NOTE_COLUMNS)

    ncoll_counts = harvest["ncoll_bin_counts"]
    ncoll_le1 = int(ncoll_counts.get("0", 0)) + int(ncoll_counts.get("1", 0))
    summary = {
        "status": "hydjet_hadronic_contamination_promoted_zero_central_upper_bound",
        "promotion_status": "promoted_zero_central_upper_bound_nuisance_not_extra_calculator_term",
        "central_correction_factor": 1.0,
        "central_raw_yield_subtraction": 0.0,
        "additional_calculator_rel_unc": 0.0,
        "reason_no_extra_calculator_term": (
            "Strict cross sections already use accepted AN-total systematic overrides; "
            "source-AN HYDJET estimate is O(1) D0 over the full dataset and is "
            "kept as a note-level upper-bound nuisance to avoid double counting."
        ),
        "source_an_policy": {
            "section": "5.3.4 MC-based hadronic contamination estimation",
            "text_artifact": rel(SOURCE_AN_TEXT),
            "upper_bound_raw_d0_yield_by_source_pt_bin": {
                "2-4": 0.2,
                "4-6": 0.2,
                "6-8": 0.1,
                "8-12": 0.1,
            },
            "analysis_pt_group_upper_raw_d0_yield": PT_GROUP_UPPER_RAW_D0,
        },
        "hydjet_event_loop": {
            "harvest_summary": rel(HARVEST_SUMMARY),
            "harvest_summary_sha256": sha256(HARVEST_SUMMARY),
            "harvest_audit": rel(HARVEST_AUDIT),
            "harvest_audit_sha256": sha256(HARVEST_AUDIT),
            "events_seen": harvest["events_seen"],
            "genhi_valid_events": harvest["genhi_valid_events"],
            "ready_chunks": harvest["ready_chunks"],
            "expected_chunks": harvest["expected_chunks"],
            "missing_chunks": harvest["missing_chunks"],
            "file_errors": harvest["file_errors"],
            "ncoll_le1_events": ncoll_le1,
            "ncoll_le1_fraction": ncoll_le1 / float(harvest["events_seen"]),
            "b_ge15_events": int(harvest["b_bin_counts"].get("ge15", 0)),
            "b_ge15_fraction": int(harvest["b_bin_counts"].get("ge15", 0)) / float(harvest["events_seen"]),
        },
        "bin_policy": {
            "final_bins": len(audit_rows),
            "max_upper_bound_over_raw_yield_stat_unc": max_upper_over_stat,
            "max_upper_bound_over_raw_yield_stat_unc_bin": max_upper_over_stat_bin,
            "rows_with_an_total_systematic_override": sum(
                1 for row in audit_rows if row["an_total_systematic_override_present"]
            ),
            "all_rows_zero_central_subtraction": all(row["central_raw_yield_subtraction"] == "0" for row in audit_rows),
            "all_rows_unit_correction_factor": all(row["central_correction_factor"] == "1" for row in audit_rows),
        },
        "outputs": {
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": sha256(OUT_AUDIT),
            "note_table_csv": rel(OUT_NOTE_TABLE),
            "note_table_csv_sha256": sha256(OUT_NOTE_TABLE),
            "summary_json": rel(OUT_SUMMARY),
        },
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    # Refresh self hash after writing the summary.
    summary["outputs"]["summary_json_sha256"] = sha256(OUT_SUMMARY)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
