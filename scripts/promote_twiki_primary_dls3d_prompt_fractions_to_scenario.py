#!/usr/bin/env python3
"""Promote Twiki-primary DLS3D prompt fractions into a strict-input scenario."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKDIR / "scripts"))

import compute_final_cross_sections as final_xsec  # noqa: E402


NOTE_DIR = WORKDIR / "output" / "analysis_note"
BASE_INPUT = NOTE_DIR / "final_correction_inputs_template.csv"
BASE_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
GATE_AUDIT = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_promotion_gate_audit.csv"
GATE_SUMMARY = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_promotion_gate_summary.json"

SCENARIO_INPUT = NOTE_DIR / "final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv"
SCENARIO_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold_twiki_primary_dls3d_prompt_fraction.csv"
PROMOTION_AUDIT = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_strict_input_promotion_audit.csv"
PROMOTION_SUMMARY = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_strict_input_promotion_summary.json"

NOTE_TAG = "Prompt fraction scenario: Twiki-primary DLS3D strict boundary-envelope policy."

AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "old_prompt_fraction",
    "old_prompt_fraction_rel_unc",
    "new_prompt_fraction",
    "new_prompt_fraction_rel_unc",
    "envelope_low",
    "envelope_high",
    "promotion_strategy",
    "gate_status",
    "source_fit_status",
    "boundary_flag",
    "direct_prompt_fraction",
    "direct_interval_low",
    "direct_interval_high",
    "direct_deviance_per_ndf",
    "pt_merged_prompt_fraction",
    "pt_merged_interval_low",
    "pt_merged_interval_high",
    "pt_merged_deviance_per_ndf",
    "prompt_fraction_source",
    "prompt_fraction_sha256",
    "note",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def as_float(row: dict[str, str], field: str) -> float:
    value = row.get(field, "").strip()
    if value == "":
        return math.nan
    return float(value)


def fmt(value: float) -> str:
    if not math.isfinite(value):
        return ""
    return f"{value:.10g}"


def relative_uncertainty(value: float, low: float, high: float) -> float:
    if value <= 0 or not all(math.isfinite(x) for x in [value, low, high]):
        return 1.0
    return max(abs(value - low), abs(high - value)) / value


def choose_prompt_policy(gate: dict[str, str]) -> dict[str, object]:
    direct = as_float(gate, "prompt_fraction")
    direct_low = as_float(gate, "profile_interval_low")
    direct_high = as_float(gate, "profile_interval_high")
    merged = as_float(gate, "pt_merged_prompt_fraction")
    merged_low = as_float(gate, "pt_merged_interval_low")
    merged_high = as_float(gate, "pt_merged_interval_high")
    gate_status = gate["gate_status"]
    pt_range = gate["pt_range_GeV"]

    if gate_status == "ready_after_physics_review":
        value = direct
        low = direct_low
        high = direct_high
        strategy = "direct_twiki_primary_dls3d_fit"
        note = "Direct Twiki-primary DLS3D fit is interior and promoted."
    elif gate_status == "ready_with_boundary_caution" and direct > 0:
        value = direct
        low = direct_low
        high = direct_high
        strategy = "direct_twiki_primary_dls3d_fit_boundary_caution"
        note = "Direct fit is positive but profile interval touches a boundary; promote with profile uncertainty."
    elif direct == 0 and (not math.isfinite(merged) or merged <= 0):
        value = 1.0
        low = 0.0
        high = 1.0
        strategy = "unity_full_uncertainty_for_zero_boundary_twiki_primary_dls3d_fit"
        note = (
            "Direct fit and pT-merged fallback sit at zero, which is invalid for strict cross-section inputs; "
            "use unity with full relative uncertainty as the conservative AN-style positive placeholder."
        )
        if pt_range == "2-5":
            strategy = "lowpt_" + strategy
    elif direct in (0.0, 1.0) and math.isfinite(merged) and merged > 0:
        value = merged
        low = min(direct_low, merged_low)
        high = max(direct_high, merged_high)
        kind = "zero" if direct == 0 else "unit"
        strategy = f"pt_merged_boundary_envelope_for_{kind}_direct_twiki_primary_dls3d_fit"
        note = "Hard boundary direct fit promoted through pT-merged central value with direct-plus-merged envelope."
    elif direct > 0:
        value = direct
        low = direct_low
        high = direct_high
        strategy = "direct_twiki_primary_dls3d_fit_fallback_positive"
        note = "Positive direct fit promoted by fallback rule."
    else:
        raise ValueError(f"no valid prompt-fraction policy for {gate['bin_id']}")

    value = min(max(value, 1.0e-6), 1.0)
    low = min(max(low, 0.0), 1.0)
    high = min(max(high, low), 1.0)
    rel_unc = relative_uncertainty(value, low, high)
    return {
        "value": value,
        "rel_unc": rel_unc,
        "low": low,
        "high": high,
        "strategy": strategy,
        "note": note,
    }


def promote_input_rows(
    input_rows: list[dict[str, str]],
    gate_by_bin: dict[str, dict[str, str]],
    source_text: str,
    source_hash: str,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    promoted_rows: list[dict[str, object]] = []
    audit_rows: list[dict[str, object]] = []

    for row in input_rows:
        bin_id = row["bin_id"]
        if bin_id not in gate_by_bin:
            raise KeyError(f"{bin_id} missing from {rel(GATE_AUDIT)}")
        gate = gate_by_bin[bin_id]
        policy = choose_prompt_policy(gate)
        promoted = dict(row)
        promoted["prompt_fraction"] = fmt(float(policy["value"]))
        promoted["prompt_fraction_rel_unc"] = fmt(float(policy["rel_unc"]))
        promoted["prompt_fraction_source"] = source_text
        promoted["prompt_fraction_sha256"] = source_hash
        old_notes = promoted.get("notes", "").strip()
        promoted["notes"] = f"{old_notes} {NOTE_TAG}".strip()
        promoted_rows.append(promoted)

        audit_rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": gate["pt_range_GeV"],
                "y_range": gate["y_range"],
                "old_prompt_fraction": row["prompt_fraction"],
                "old_prompt_fraction_rel_unc": row["prompt_fraction_rel_unc"],
                "new_prompt_fraction": promoted["prompt_fraction"],
                "new_prompt_fraction_rel_unc": promoted["prompt_fraction_rel_unc"],
                "envelope_low": fmt(float(policy["low"])),
                "envelope_high": fmt(float(policy["high"])),
                "promotion_strategy": policy["strategy"],
                "gate_status": gate["gate_status"],
                "source_fit_status": gate["source_fit_status"],
                "boundary_flag": gate["boundary_flag"],
                "direct_prompt_fraction": gate["prompt_fraction"],
                "direct_interval_low": gate["profile_interval_low"],
                "direct_interval_high": gate["profile_interval_high"],
                "direct_deviance_per_ndf": gate["deviance_per_ndf"],
                "pt_merged_prompt_fraction": gate["pt_merged_prompt_fraction"],
                "pt_merged_interval_low": gate["pt_merged_interval_low"],
                "pt_merged_interval_high": gate["pt_merged_interval_high"],
                "pt_merged_deviance_per_ndf": gate["pt_merged_deviance_per_ndf"],
                "prompt_fraction_source": source_text,
                "prompt_fraction_sha256": source_hash,
                "note": policy["note"],
            }
        )

    return promoted_rows, audit_rows


def promote_scaffold_rows(scaffold_rows: list[dict[str, str]]) -> list[dict[str, object]]:
    promoted_rows: list[dict[str, object]] = []
    for row in scaffold_rows:
        promoted = dict(row)
        promoted["prompt_fraction_input"] = "promoted_twiki_primary_dls3d_strict_boundary_envelope_scenario"
        promoted["cross_section_status"] = "ready_for_twiki_primary_dls3d_scenario_calculation"
        promoted["next_required_action"] = "Run compute_final_cross_sections.py with Twiki-primary DLS3D scenario inputs."
        promoted_rows.append(promoted)
    return promoted_rows


def main() -> int:
    input_rows = final_xsec.read_csv(BASE_INPUT, final_xsec.INPUT_COLUMNS)
    scaffold_rows = final_xsec.read_csv(BASE_SCAFFOLD, final_xsec.SCAFFOLD_COLUMNS)
    gate_rows = read_csv(GATE_AUDIT)
    gate_by_bin = {row["bin_id"]: row for row in gate_rows}

    if len(gate_by_bin) != len(input_rows):
        raise ValueError(f"gate rows {len(gate_by_bin)} do not match input rows {len(input_rows)}")

    source_paths = [
        GATE_AUDIT,
        GATE_SUMMARY,
        NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_fit_results.csv",
        NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_fit_summary.json",
        NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_template_summary.json",
    ]
    source_text = "; ".join(rel(path) for path in source_paths)
    source_hash = "; ".join(sha256(path) for path in source_paths)

    promoted_input, audit_rows = promote_input_rows(input_rows, gate_by_bin, source_text, source_hash)
    promoted_scaffold = promote_scaffold_rows(scaffold_rows)

    write_csv(SCENARIO_INPUT, final_xsec.INPUT_COLUMNS, promoted_input)
    write_csv(SCENARIO_SCAFFOLD, final_xsec.SCAFFOLD_COLUMNS, promoted_scaffold)
    write_csv(PROMOTION_AUDIT, AUDIT_COLUMNS, audit_rows)

    strategy_counts = Counter(row["promotion_strategy"] for row in audit_rows)
    gate_counts = Counter(row["gate_status"] for row in audit_rows)
    values = [float(row["new_prompt_fraction"]) for row in audit_rows]
    rel_uncs = [float(row["new_prompt_fraction_rel_unc"]) for row in audit_rows]
    summary = {
        "status": "twiki_primary_dls3d_prompt_fractions_promoted_to_strict_input_scenario",
        "base_input": rel(BASE_INPUT),
        "base_scaffold": rel(BASE_SCAFFOLD),
        "scenario_input": rel(SCENARIO_INPUT),
        "scenario_scaffold": rel(SCENARIO_SCAFFOLD),
        "promotion_audit": rel(PROMOTION_AUDIT),
        "gate_audit": rel(GATE_AUDIT),
        "rows": len(audit_rows),
        "strategy_counts": dict(sorted(strategy_counts.items())),
        "gate_status_counts": dict(sorted(gate_counts.items())),
        "prompt_fraction_min": min(values),
        "prompt_fraction_max": max(values),
        "prompt_fraction_rel_unc_min": min(rel_uncs),
        "prompt_fraction_rel_unc_max": max(rel_uncs),
        "default_inputs_overwritten": False,
        "policy": (
            "Direct interior Twiki-primary DLS3D fits are promoted directly. Positive boundary-caution fits "
            "are promoted with their profile interval. Hard zero/unit boundary fits use a pT-merged central "
            "value with the direct-plus-merged interval as the relative-uncertainty envelope when available. "
            "A zero direct fit with zero pT-merged fallback uses unity with full relative uncertainty to satisfy "
            "strict positive cross-section inputs."
        ),
        "source_files": [rel(path) for path in source_paths],
        "source_sha256": source_hash,
        "outputs_sha256": {
            rel(SCENARIO_INPUT): sha256(SCENARIO_INPUT),
            rel(SCENARIO_SCAFFOLD): sha256(SCENARIO_SCAFFOLD),
            rel(PROMOTION_AUDIT): sha256(PROMOTION_AUDIT),
        },
    }
    PROMOTION_SUMMARY.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
