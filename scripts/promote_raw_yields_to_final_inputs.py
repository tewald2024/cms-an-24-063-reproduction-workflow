#!/usr/bin/env python3
"""Attempt strict raw-yield promotion into the final correction inputs.

This script is intentionally conservative.  It only promotes raw yields if the
available source products are explicitly final/promoted.  The current workspace
contains useful local and reduced-table diagnostics, but no final RooFit
workspace package, so this run writes an audit and leaves the numeric final
input template unchanged.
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
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"

FINAL_INPUT_TEMPLATE = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
PREFLIGHT_REPORT = NOTE_DIR / "final_cross_section_preflight_report.csv"
PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"
RAW_YIELD_PROMOTION_GATE_SUMMARY = NOTE_DIR / "raw_yield_promotion_gate_summary.json"
RAW_YIELD_PROMOTION_GATE_AUDIT = NOTE_DIR / "raw_yield_promotion_gate_audit.csv"
RAW_YIELD_FIT_QUALITY_SUMMARY = NOTE_DIR / "raw_yield_fit_quality_summary.json"
VANDERBILT_CANONICAL_SUMMARY = NOTE_DIR / "vanderbilt_canonical_skim_latest_summary.json"
FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_summary.json"
FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT = NOTE_DIR / "final_roofit_raw_yield_package_audit.csv"
LOCAL_TOPOLOGY_RAW_YIELD_CSV = DERIVED_DIR / "local_d0_skim_topology_raw_yield_diagnostic.csv"
LOCAL_TOPOLOGY_RAW_YIELD_SUMMARY = (
    DERIVED_DIR / "local_d0_skim_topology_raw_yield_diagnostic_summary.json"
)
FINAL_ROOFIT_WORKSPACE_DIR = NOTE_DIR / "raw_yield_roofit_workspace_final_manifest_full"
FINAL_ROOFIT_WORKSPACE_CSV = FINAL_ROOFIT_WORKSPACE_DIR / "raw_yield_roofit_workspace_summary.csv"
FINAL_ROOFIT_WORKSPACE_SUMMARY = FINAL_ROOFIT_WORKSPACE_DIR / "raw_yield_roofit_workspace_summary.json"
LOCAL_ROOFIT_WORKSPACE_DIR = NOTE_DIR / "raw_yield_roofit_workspace_local_skim"
LOCAL_ROOFIT_WORKSPACE_CSV = LOCAL_ROOFIT_WORKSPACE_DIR / "raw_yield_roofit_workspace_summary.csv"
LOCAL_ROOFIT_WORKSPACE_SUMMARY = LOCAL_ROOFIT_WORKSPACE_DIR / "raw_yield_roofit_workspace_summary.json"

OUT_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_audit.csv"
OUT_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_summary.json"

PROMOTION_STATUS = "blocked_no_promotable_final_raw_yield_inputs"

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
    "raw_yield_fields_present_before",
    "promotion_state",
    "blocking_reason",
    "scaffold_raw_yield_status",
    "nearest_diagnostic_source",
    "nearest_diagnostic_promotion_status",
    "nearest_diagnostic_workspace_status",
    "nearest_diagnostic_swapped_template_status",
    "nearest_diagnostic_smoke_status",
    "nearest_diagnostic_fit_range_candidates",
    "nearest_diagnostic_signal_yield",
    "nearest_diagnostic_signal_yield_uncertainty",
    "nearest_diagnostic_relative_signal_uncertainty",
    "nearest_roofit_workspace_source",
    "nearest_roofit_workspace_status",
    "nearest_roofit_fit_status",
    "nearest_roofit_selected_candidates",
    "nearest_roofit_signal_yield",
    "nearest_roofit_signal_yield_stat_unc",
    "final_canonical_manifest_status",
    "final_roofit_package_status",
    "final_roofit_workspace_source",
    "final_roofit_workspace_status",
    "final_roofit_fit_status",
    "final_roofit_selected_candidates",
    "final_roofit_signal_yield",
    "final_roofit_signal_yield_stat_unc",
    "next_action",
]

RAW_YIELD_FIELDS = ["raw_yield", "raw_yield_stat_unc", "raw_yield_source", "raw_yield_sha256"]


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


def raw_yield_fields_present(row: dict[str, str]) -> bool:
    return all(row.get(field, "").strip() for field in RAW_YIELD_FIELDS)


def pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}"


def y_range(row: dict[str, str]) -> str:
    return f"[{float(row['y_min']):g},{float(row['y_max']):g}]"


def fmt(value: Any) -> str:
    try:
        number = float(value)
    except Exception:
        return ""
    if not math.isfinite(number):
        return ""
    return f"{number:.12g}"


def accepted_raw_yield_status(status: str) -> bool:
    return status == "converged" or status.startswith("sparse_sideband_counting")


def final_roofit_row_promotable(row: dict[str, str]) -> bool:
    if row.get("workspace_status") != "roofit_workspace_created":
        return False
    if not accepted_raw_yield_status(row.get("fit_status", "")):
        return False
    try:
        signal_yield = float(row.get("signal_yield", ""))
        signal_unc = float(row.get("signal_yield_stat_unc", ""))
    except Exception:
        return False
    return math.isfinite(signal_yield) and math.isfinite(signal_unc) and signal_yield >= 0.0 and signal_unc >= 0.0


def raw_yield_source_paths() -> list[Path]:
    paths = [
        FINAL_ROOFIT_WORKSPACE_CSV,
        FINAL_ROOFIT_WORKSPACE_SUMMARY,
        FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT,
        FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY,
        VANDERBILT_CANONICAL_SUMMARY,
        NOTE_DIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt",
        FINAL_ROOFIT_WORKSPACE_DIR / "raw_yield_merged_mass_histograms.root",
    ]
    return [path for path in paths if path.exists()]


def raw_yield_source_and_hash() -> tuple[str, str]:
    paths = raw_yield_source_paths()
    return "; ".join(rel(path) for path in paths), "; ".join(sha256(path) for path in paths)


def strip_raw_yield_from_next_action(text: str) -> str:
    replacements = [
        ("raw-yield workspace and systematics", "systematics"),
        ("raw-yield workspace, EM-pileup, and systematics", "EM-pileup and systematics"),
        ("final raw-yield workspace, ", ""),
        ("raw-yield, ", ""),
        ("raw-yield and ", ""),
    ]
    output = text
    for old, new in replacements:
        output = output.replace(old, new)
    return output


def main() -> int:
    template_sha_before = sha256(FINAL_INPUT_TEMPLATE)
    final_rows = read_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS)
    scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS)
    preflight_rows = read_csv(PREFLIGHT_REPORT)
    preflight_summary = read_json(PREFLIGHT_SUMMARY)
    gate_summary = read_json(RAW_YIELD_PROMOTION_GATE_SUMMARY)
    fit_quality_summary = read_json(RAW_YIELD_FIT_QUALITY_SUMMARY)
    canonical_summary = read_json(VANDERBILT_CANONICAL_SUMMARY)
    final_roofit_package_summary = (
        read_json(FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY)
        if FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY.exists()
        else {}
    )
    local_rows = read_csv(LOCAL_TOPOLOGY_RAW_YIELD_CSV)
    local_summary = read_json(LOCAL_TOPOLOGY_RAW_YIELD_SUMMARY)
    final_roofit_rows = read_csv(FINAL_ROOFIT_WORKSPACE_CSV) if FINAL_ROOFIT_WORKSPACE_CSV.exists() else []
    final_roofit_summary = (
        read_json(FINAL_ROOFIT_WORKSPACE_SUMMARY) if FINAL_ROOFIT_WORKSPACE_SUMMARY.exists() else {}
    )
    roofit_rows = read_csv(LOCAL_ROOFIT_WORKSPACE_CSV) if LOCAL_ROOFIT_WORKSPACE_CSV.exists() else []
    roofit_summary = (
        read_json(LOCAL_ROOFIT_WORKSPACE_SUMMARY) if LOCAL_ROOFIT_WORKSPACE_SUMMARY.exists() else {}
    )

    if len(final_rows) != 18:
        raise ValueError(f"expected 18 final rows, got {len(final_rows)}")
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}
    local_by_bin = {row["bin_id"]: row for row in local_rows}
    final_roofit_by_bin = {row["bin_id"]: row for row in final_roofit_rows}
    roofit_by_bin = {row["bin_id"]: row for row in roofit_rows}
    preflight_by_bin = {row["bin_id"]: row for row in preflight_rows}
    if set(scaffold_by_bin) != {row["bin_id"] for row in final_rows}:
        raise ValueError("final template and scaffold bins differ")

    gate_promoted = int(gate_summary.get("promoted_final_raw_yield_rows", -1))
    workspace_ready = int(gate_summary.get("workspace_ready_rows", -1))
    fit_promoted = int(fit_quality_summary.get("promoted_raw_yield_rows", -1))
    final_source_available = (
        gate_promoted == len(final_rows)
        and workspace_ready == len(final_rows)
        and fit_promoted == len(final_rows)
    )
    final_roofit_promotable = (
        final_roofit_package_summary.get("promotion_status") == "raw_yield_values_ready_for_strict_promotion"
        and len(final_roofit_rows) == len(final_rows)
        and all(final_roofit_row_promotable(row) for row in final_roofit_rows)
    )
    if final_source_available or final_roofit_promotable:
        source_files, source_hashes = raw_yield_source_and_hash()
        rows_with_ready_raw_yield_fields_before = sum(raw_yield_fields_present(row) for row in final_rows)
        audit_rows: list[dict[str, Any]] = []
        for row in final_rows:
            bin_id = row["bin_id"]
            scaffold = scaffold_by_bin[bin_id]
            preflight = preflight_by_bin[bin_id]
            diagnostic = local_by_bin.get(bin_id, {})
            final_roofit = final_roofit_by_bin[bin_id]
            roofit = roofit_by_bin.get(bin_id, {})
            signal_yield = float(final_roofit["signal_yield"])
            signal_yield_stat_unc = float(final_roofit["signal_yield_stat_unc"])
            before_present = raw_yield_fields_present(row)
            row["raw_yield"] = fmt(signal_yield)
            row["raw_yield_stat_unc"] = fmt(signal_yield_stat_unc)
            row["raw_yield_source"] = source_files
            row["raw_yield_sha256"] = source_hashes
            if "raw-yield" in row.get("notes", ""):
                row["notes"] = strip_raw_yield_from_next_action(row["notes"])

            scaffold["raw_yield_input"] = (
                f"promoted_final_raw_yield={fmt(signal_yield)}; "
                f"stat_unc={fmt(signal_yield_stat_unc)}; "
                f"fit_status={final_roofit.get('fit_status', '')}"
            )
            scaffold["raw_yield_status"] = "promoted_final_raw_yield_inputs_with_sparse_sideband_counting"
            scaffold["next_required_action"] = strip_raw_yield_from_next_action(scaffold["next_required_action"])

            audit_rows.append(
                {
                    "bin_id": bin_id,
                    "topology": row["topology"],
                    "photon_direction_label": row["photon_direction_label"],
                    "pt_range_GeV": pt_range(row),
                    "y_range": y_range(row),
                    "raw_yield_fields_present_before": str(before_present).lower(),
                    "promotion_state": "promoted_to_strict_raw_yield_fields",
                    "blocking_reason": "",
                    "scaffold_raw_yield_status": scaffold["raw_yield_status"],
                    "nearest_diagnostic_source": rel(LOCAL_TOPOLOGY_RAW_YIELD_CSV) if diagnostic else "",
                    "nearest_diagnostic_promotion_status": diagnostic.get("promotion_status", ""),
                    "nearest_diagnostic_workspace_status": diagnostic.get("workspace_status", ""),
                    "nearest_diagnostic_swapped_template_status": diagnostic.get("swapped_template_status", ""),
                    "nearest_diagnostic_smoke_status": diagnostic.get("smoke_status", ""),
                    "nearest_diagnostic_fit_range_candidates": diagnostic.get("fit_range_candidates", ""),
                    "nearest_diagnostic_signal_yield": diagnostic.get("signal_yield", ""),
                    "nearest_diagnostic_signal_yield_uncertainty": diagnostic.get(
                        "signal_yield_uncertainty", ""
                    ),
                    "nearest_diagnostic_relative_signal_uncertainty": diagnostic.get(
                        "relative_signal_uncertainty", ""
                    ),
                    "nearest_roofit_workspace_source": rel(LOCAL_ROOFIT_WORKSPACE_CSV) if roofit else "",
                    "nearest_roofit_workspace_status": roofit.get("workspace_status", ""),
                    "nearest_roofit_fit_status": roofit.get("fit_status", ""),
                    "nearest_roofit_selected_candidates": roofit.get("selected_candidates", ""),
                    "nearest_roofit_signal_yield": roofit.get("signal_yield", ""),
                    "nearest_roofit_signal_yield_stat_unc": roofit.get("signal_yield_stat_unc", ""),
                    "final_canonical_manifest_status": canonical_summary.get("status", ""),
                    "final_roofit_package_status": final_roofit_package_summary.get("status", ""),
                    "final_roofit_workspace_source": rel(FINAL_ROOFIT_WORKSPACE_CSV),
                    "final_roofit_workspace_status": final_roofit.get("workspace_status", ""),
                    "final_roofit_fit_status": final_roofit.get("fit_status", ""),
                    "final_roofit_selected_candidates": final_roofit.get("selected_candidates", ""),
                    "final_roofit_signal_yield": final_roofit.get("signal_yield", ""),
                    "final_roofit_signal_yield_stat_unc": final_roofit.get("signal_yield_stat_unc", ""),
                    "next_action": (
                        "Use the promoted raw-yield values in the correction stack; propagate "
                        "mass-window/background/model variations in the final systematics stage."
                    ),
                }
            )

        write_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS, final_rows)
        write_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS, scaffold_rows)
        write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)
        template_sha_after = sha256(FINAL_INPUT_TEMPLATE)
        rows_with_ready_raw_yield_fields_after = sum(raw_yield_fields_present(row) for row in final_rows)
        payload = {
            "accepted_scope_requested": (
                "Strict raw-yield final-input promotion from the final canonical RooFit/sparse "
                "sideband-counting workspace package."
            ),
            "promotion_status": "promoted_final_raw_yield_inputs_with_sparse_sideband_counting",
            "attempted_final_bins": len(final_rows),
            "promoted_rows": len(audit_rows),
            "template_modified": template_sha_after != template_sha_before,
            "raw_yield_fields_ready_before": rows_with_ready_raw_yield_fields_before,
            "raw_yield_fields_ready_after": rows_with_ready_raw_yield_fields_after,
            "raw_yield_missing_required_fields": (
                (len(final_rows) - rows_with_ready_raw_yield_fields_after) * len(RAW_YIELD_FIELDS)
            ),
            "strict_preflight_ready_rows": preflight_summary["ready_rows"],
            "strict_preflight_blocked_rows": preflight_summary["blocked_rows"],
            "gate_promoted_final_raw_yield_rows": gate_promoted,
            "gate_workspace_ready_rows": workspace_ready,
            "fit_quality_promoted_raw_yield_rows": fit_promoted,
            "canonical_manifest_status": canonical_summary.get("status", ""),
            "canonical_manifest_root_files": canonical_summary.get("observed_expected_root_files", 0),
            "canonical_manifest_coverage_fraction": canonical_summary.get("coverage_fraction", 0.0),
            "final_roofit_package_status": final_roofit_package_summary.get("status", ""),
            "final_roofit_package_promotion_status": final_roofit_package_summary.get("promotion_status", ""),
            "final_roofit_package_workspaces_created": final_roofit_package_summary.get(
                "workspaces_created", 0
            ),
            "final_roofit_package_fits_converged": final_roofit_package_summary.get(
                "fits_converged", 0
            ),
            "final_roofit_package_fits_sparse_sideband_counting": final_roofit_package_summary.get(
                "fits_sparse_sideband_counting", 0
            ),
            "final_roofit_package_fits_skipped_low_entries": final_roofit_package_summary.get(
                "fits_skipped_low_entries", 0
            ),
            "final_roofit_workspace_rows": len(final_roofit_rows),
            "final_roofit_workspaces_created": final_roofit_summary.get("workspaces_created", 0),
            "final_roofit_fits_converged": final_roofit_summary.get("fits_converged", 0),
            "final_roofit_fits_sparse_sideband_counting": final_roofit_summary.get(
                "fits_sparse_sideband_counting", 0
            ),
            "final_roofit_fits_skipped_low_entries": final_roofit_summary.get(
                "fits_skipped_low_entries", 0
            ),
            "sparse_bin_policy": final_roofit_summary.get("sparse_bin_policy", ""),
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
                "source_files": source_files,
                "source_sha256": source_hashes,
            },
        }
        write_json(OUT_SUMMARY, payload)
        return 0

    audit_rows: list[dict[str, Any]] = []
    raw_missing_fields_total = 0
    rows_with_diagnostic = 0
    rows_with_ready_raw_yield_fields = 0
    blocking_reasons: set[str] = set(gate_summary.get("remaining_blockers", []))
    if roofit_rows and "RooFit-compatible saved workspaces" in blocking_reasons:
        blocking_reasons.remove("RooFit-compatible saved workspaces")
        blocking_reasons.add("only diagnostic/local RooFit-compatible workspaces")
    if canonical_summary.get("status") == "complete_final_manifest_ready":
        blocking_reasons.discard("canonical full forest or accepted final skim")
    if final_roofit_package_summary.get("status") == "final_roofit_package_ready":
        blocking_reasons.discard("RooFit-compatible saved workspaces")

    for row in final_rows:
        bin_id = row["bin_id"]
        scaffold = scaffold_by_bin[bin_id]
        preflight = preflight_by_bin[bin_id]
        missing = set(filter(None, preflight["missing_or_invalid_fields"].split(";")))
        raw_missing_fields_total += sum(1 for field in RAW_YIELD_FIELDS if field in missing)
        rows_with_ready_raw_yield_fields += int(raw_yield_fields_present(row))
        diagnostic = local_by_bin.get(bin_id, {})
        final_roofit = final_roofit_by_bin.get(bin_id, {})
        roofit = roofit_by_bin.get(bin_id, {})
        rows_with_diagnostic += int(bool(diagnostic))

        blocking_reason_parts = ["no promoted final raw-yield rows"]
        if final_roofit_package_summary.get("status") == "final_roofit_package_ready":
            blocking_reason_parts.append(
                "final-canonical RooFit workspaces exist but are not yet promotion-complete"
            )
        else:
            blocking_reason_parts.append("final-canonical RooFit workspace package is missing")
        blocking_reason_parts.extend(
            [
                "final MC swapped-component template/constraint and validation are missing",
                "strict raw_yield value/stat/source/hash fields remain empty",
            ]
        )
        blocking_reason = "; ".join(blocking_reason_parts)
        audit_rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "raw_yield_fields_present_before": str(raw_yield_fields_present(row)).lower(),
                "promotion_state": PROMOTION_STATUS,
                "blocking_reason": blocking_reason,
                "scaffold_raw_yield_status": scaffold["raw_yield_status"],
                "nearest_diagnostic_source": rel(LOCAL_TOPOLOGY_RAW_YIELD_CSV) if diagnostic else "",
                "nearest_diagnostic_promotion_status": diagnostic.get("promotion_status", ""),
                "nearest_diagnostic_workspace_status": diagnostic.get("workspace_status", ""),
                "nearest_diagnostic_swapped_template_status": diagnostic.get("swapped_template_status", ""),
                "nearest_diagnostic_smoke_status": diagnostic.get("smoke_status", ""),
                "nearest_diagnostic_fit_range_candidates": diagnostic.get("fit_range_candidates", ""),
                "nearest_diagnostic_signal_yield": diagnostic.get("signal_yield", ""),
                "nearest_diagnostic_signal_yield_uncertainty": diagnostic.get("signal_yield_uncertainty", ""),
                "nearest_diagnostic_relative_signal_uncertainty": diagnostic.get(
                    "relative_signal_uncertainty", ""
                ),
                "nearest_roofit_workspace_source": rel(LOCAL_ROOFIT_WORKSPACE_CSV) if roofit else "",
                "nearest_roofit_workspace_status": roofit.get("workspace_status", ""),
                "nearest_roofit_fit_status": roofit.get("fit_status", ""),
                "nearest_roofit_selected_candidates": roofit.get("selected_candidates", ""),
                "nearest_roofit_signal_yield": roofit.get("signal_yield", ""),
                "nearest_roofit_signal_yield_stat_unc": roofit.get("signal_yield_stat_unc", ""),
                "final_canonical_manifest_status": canonical_summary.get("status", ""),
                "final_roofit_package_status": final_roofit_package_summary.get("status", ""),
                "final_roofit_workspace_source": rel(FINAL_ROOFIT_WORKSPACE_CSV) if final_roofit else "",
                "final_roofit_workspace_status": final_roofit.get("workspace_status", ""),
                "final_roofit_fit_status": final_roofit.get("fit_status", ""),
                "final_roofit_selected_candidates": final_roofit.get("selected_candidates", ""),
                "final_roofit_signal_yield": final_roofit.get("signal_yield", ""),
                "final_roofit_signal_yield_stat_unc": final_roofit.get("signal_yield_stat_unc", ""),
                "next_action": (
                    "Run final RooFit-compatible topology-binned fits on the accepted canonical input "
                    "with MC swapped templates, validation, and systematic refits."
                ),
            }
        )

    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)
    template_sha_after = sha256(FINAL_INPUT_TEMPLATE)
    if template_sha_after != template_sha_before:
        raise RuntimeError("final raw-yield promotion audit unexpectedly modified the input template")

    payload = {
        "accepted_scope_requested": (
            "Strict raw-yield final-input promotion attempt. Existing local/reduced-table "
            "diagnostics are preserved as evidence but not written into final cross-section "
            "inputs because they are not final promoted RooFit raw-yield products."
        ),
        "promotion_status": PROMOTION_STATUS,
        "attempted_final_bins": len(final_rows),
        "promoted_rows": 0,
        "template_modified": False,
        "raw_yield_fields_ready_before": rows_with_ready_raw_yield_fields,
        "raw_yield_fields_ready_after": rows_with_ready_raw_yield_fields,
        "raw_yield_missing_required_fields": raw_missing_fields_total,
        "strict_preflight_ready_rows": preflight_summary["ready_rows"],
        "strict_preflight_blocked_rows": preflight_summary["blocked_rows"],
        "gate_promoted_final_raw_yield_rows": gate_promoted,
        "gate_workspace_ready_rows": workspace_ready,
        "fit_quality_promoted_raw_yield_rows": fit_promoted,
        "canonical_manifest_status": canonical_summary.get("status", ""),
        "canonical_manifest_root_files": canonical_summary.get("observed_expected_root_files", 0),
        "canonical_manifest_coverage_fraction": canonical_summary.get("coverage_fraction", 0.0),
        "final_roofit_package_status": final_roofit_package_summary.get("status", ""),
        "final_roofit_package_promotion_status": final_roofit_package_summary.get("promotion_status", ""),
        "final_roofit_package_workspaces_created": final_roofit_package_summary.get(
            "workspaces_created", 0
        ),
        "final_roofit_package_fits_converged": final_roofit_package_summary.get(
            "fits_converged", 0
        ),
        "final_roofit_package_fits_skipped_low_entries": final_roofit_package_summary.get(
            "fits_skipped_low_entries", 0
        ),
        "final_roofit_workspace_rows": len(final_roofit_rows),
        "final_roofit_workspaces_created": final_roofit_summary.get("workspaces_created", 0),
        "final_roofit_fits_converged": final_roofit_summary.get("fits_converged", 0),
        "final_roofit_fits_skipped_low_entries": final_roofit_summary.get(
            "fits_skipped_low_entries", 0
        ),
        "diagnostic_candidate_rows": rows_with_diagnostic,
        "local_topology_raw_yield_converged_rows": local_summary["converged_rows"],
        "local_topology_raw_yield_statistics_limited_rows": local_summary["statistics_limited_rows"],
        "local_topology_raw_yield_too_sparse_fit_rows": local_summary["too_sparse_fit_rows"],
        "diagnostic_roofit_workspace_rows": len(roofit_rows),
        "diagnostic_roofit_workspaces_created": roofit_summary.get("workspaces_created", 0),
        "diagnostic_roofit_fits_converged": roofit_summary.get("fits_converged", 0),
        "diagnostic_roofit_fits_skipped_low_entries": roofit_summary.get("fits_skipped_low_entries", 0),
        "diagnostic_roofit_promotion_status": roofit_summary.get("promotion_status", ""),
        "blocking_reasons": sorted(blocking_reasons),
        "outputs": {
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": sha256(OUT_AUDIT),
            "summary_json": rel(OUT_SUMMARY),
            "final_correction_inputs_template": rel(FINAL_INPUT_TEMPLATE),
            "final_correction_inputs_template_sha256": template_sha_after,
        },
        "input_files": {
            "raw_yield_promotion_gate_summary": rel(RAW_YIELD_PROMOTION_GATE_SUMMARY),
            "raw_yield_promotion_gate_summary_sha256": sha256(RAW_YIELD_PROMOTION_GATE_SUMMARY),
            "raw_yield_promotion_gate_audit": rel(RAW_YIELD_PROMOTION_GATE_AUDIT),
            "raw_yield_promotion_gate_audit_sha256": sha256(RAW_YIELD_PROMOTION_GATE_AUDIT),
            "raw_yield_fit_quality_summary": rel(RAW_YIELD_FIT_QUALITY_SUMMARY),
            "raw_yield_fit_quality_summary_sha256": sha256(RAW_YIELD_FIT_QUALITY_SUMMARY),
            "vanderbilt_canonical_summary": rel(VANDERBILT_CANONICAL_SUMMARY),
            "vanderbilt_canonical_summary_sha256": sha256(VANDERBILT_CANONICAL_SUMMARY),
            "final_roofit_raw_yield_package_summary": rel(FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY)
            if FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY.exists()
            else "",
            "final_roofit_raw_yield_package_summary_sha256": (
                sha256(FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY)
                if FINAL_ROOFIT_RAW_YIELD_PACKAGE_SUMMARY.exists()
                else ""
            ),
            "final_roofit_raw_yield_package_audit": rel(FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT)
            if FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT.exists()
            else "",
            "final_roofit_raw_yield_package_audit_sha256": (
                sha256(FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT)
                if FINAL_ROOFIT_RAW_YIELD_PACKAGE_AUDIT.exists()
                else ""
            ),
            "final_roofit_workspace_csv": rel(FINAL_ROOFIT_WORKSPACE_CSV)
            if FINAL_ROOFIT_WORKSPACE_CSV.exists()
            else "",
            "final_roofit_workspace_csv_sha256": sha256(FINAL_ROOFIT_WORKSPACE_CSV)
            if FINAL_ROOFIT_WORKSPACE_CSV.exists()
            else "",
            "final_roofit_workspace_summary": rel(FINAL_ROOFIT_WORKSPACE_SUMMARY)
            if FINAL_ROOFIT_WORKSPACE_SUMMARY.exists()
            else "",
            "final_roofit_workspace_summary_sha256": sha256(FINAL_ROOFIT_WORKSPACE_SUMMARY)
            if FINAL_ROOFIT_WORKSPACE_SUMMARY.exists()
            else "",
            "local_topology_raw_yield_csv": rel(LOCAL_TOPOLOGY_RAW_YIELD_CSV),
            "local_topology_raw_yield_csv_sha256": sha256(LOCAL_TOPOLOGY_RAW_YIELD_CSV),
            "local_topology_raw_yield_summary": rel(LOCAL_TOPOLOGY_RAW_YIELD_SUMMARY),
            "local_topology_raw_yield_summary_sha256": sha256(LOCAL_TOPOLOGY_RAW_YIELD_SUMMARY),
            "local_roofit_workspace_csv": rel(LOCAL_ROOFIT_WORKSPACE_CSV)
            if LOCAL_ROOFIT_WORKSPACE_CSV.exists()
            else "",
            "local_roofit_workspace_csv_sha256": sha256(LOCAL_ROOFIT_WORKSPACE_CSV)
            if LOCAL_ROOFIT_WORKSPACE_CSV.exists()
            else "",
            "local_roofit_workspace_summary": rel(LOCAL_ROOFIT_WORKSPACE_SUMMARY)
            if LOCAL_ROOFIT_WORKSPACE_SUMMARY.exists()
            else "",
            "local_roofit_workspace_summary_sha256": sha256(LOCAL_ROOFIT_WORKSPACE_SUMMARY)
            if LOCAL_ROOFIT_WORKSPACE_SUMMARY.exists()
            else "",
        },
    }
    write_json(OUT_SUMMARY, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
