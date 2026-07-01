#!/usr/bin/env python3
"""Promote raw yields from the accepted Twiki reduced D0 skim package.

The previous strict raw-yield fields were populated from the rebuilt
Vanderbilt-source forest package.  That package had the wrong ZDC/HF topology
input for this analysis and only retained 160 candidates.  This script promotes
the accepted Twiki/EOS reduced D0 skim package instead, preserving the existing
strict-template shape and writing canonical audit files for downstream note
builders.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
SCRIPT_DIR = WORKDIR / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_final_roofit_raw_yield_package import AUDIT_COLUMNS as PACKAGE_AUDIT_COLUMNS
from promote_raw_yields_to_final_inputs import (  # noqa: E402
    AUDIT_COLUMNS as PROMOTION_AUDIT_COLUMNS,
    RAW_YIELD_FIELDS,
    fmt,
    pt_range,
    strip_raw_yield_from_next_action,
    y_range,
)


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PACKAGE_DIR = NOTE_DIR / "raw_yield_roofit_workspace_twiki_reduced_skim_final_policy"
PACKAGE_CSV = PACKAGE_DIR / "raw_yield_roofit_workspace_summary.csv"
PACKAGE_JSON = PACKAGE_DIR / "raw_yield_roofit_workspace_summary.json"
PACKAGE_MERGED_ROOT = PACKAGE_DIR / "raw_yield_merged_mass_histograms.root"

FINAL_INPUT_TEMPLATE = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"

CANONICAL_PACKAGE_AUDIT = NOTE_DIR / "final_roofit_raw_yield_package_audit.csv"
CANONICAL_PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_summary.json"
TWIKI_PACKAGE_AUDIT = NOTE_DIR / "final_roofit_raw_yield_package_twiki_reduced_skim_audit.csv"
TWIKI_PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_twiki_reduced_skim_summary.json"

CANONICAL_PROMOTION_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_audit.csv"
CANONICAL_PROMOTION_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_summary.json"
TWIKI_PROMOTION_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_twiki_reduced_skim_audit.csv"
TWIKI_PROMOTION_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_twiki_reduced_skim_summary.json"

SOURCE_TRACE_CSV = NOTE_DIR / "raw_yield_roofit_workspace_reduced_eos_microt_trace" / (
    "raw_yield_roofit_workspace_summary.csv"
)
SOURCE_TRACE_JSON = NOTE_DIR / "raw_yield_roofit_workspace_reduced_eos_microt_trace" / (
    "raw_yield_roofit_workspace_summary.json"
)


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR))
    except ValueError:
        return str(path)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{rel(path)} is missing a CSV header")
        return list(reader.fieldnames), list(reader)


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def finite_float(value: Any) -> float | None:
    try:
        number = float(value)
    except Exception:
        return None
    return number if math.isfinite(number) else None


def raw_yield_fields_present(row: dict[str, str]) -> bool:
    return all(row.get(field, "").strip() for field in RAW_YIELD_FIELDS)


def accepted_fit_status(status: str) -> bool:
    return status == "converged" or status.startswith("sparse_sideband_counting")


def resolve_package_path(reported: str) -> Path | None:
    if not reported:
        return None
    path = Path(reported)
    if path.is_absolute():
        return path
    return PACKAGE_DIR / path


def package_row_promotable(row: dict[str, str]) -> bool:
    signal_yield = finite_float(row.get("signal_yield", ""))
    stat_unc = finite_float(row.get("signal_yield_stat_unc", ""))
    return (
        row.get("workspace_status") == "roofit_workspace_created"
        and accepted_fit_status(row.get("fit_status", ""))
        and signal_yield is not None
        and stat_unc is not None
        and signal_yield >= 0.0
        and stat_unc >= 0.0
    )


def source_and_hashes(upstream_source: str) -> tuple[str, str]:
    paths = [
        PACKAGE_CSV,
        PACKAGE_JSON,
        CANONICAL_PACKAGE_AUDIT,
        CANONICAL_PACKAGE_SUMMARY,
        PACKAGE_MERGED_ROOT,
        SOURCE_TRACE_CSV,
        SOURCE_TRACE_JSON,
    ]
    existing = [path for path in paths if path.exists()]
    sources = [rel(path) for path in existing]
    hashes = [sha256(path) for path in existing]
    if upstream_source:
        sources.append(upstream_source)
        hashes.append("n/a")
    return "; ".join(sources), "; ".join(hashes)


def write_package_audit(
    package_rows: list[dict[str, str]],
    package_summary: dict[str, Any],
) -> dict[str, Any]:
    audit_rows: list[dict[str, Any]] = []
    blockers: list[str] = []
    missing_workspaces = 0
    hash_mismatches = 0
    missing_plots = 0
    missing_yield_rows = 0
    status_warnings = 0
    total_selected = 0

    for row in package_rows:
        reasons: list[str] = []
        workspace_path = resolve_package_path(row.get("workspace_path", ""))
        plot_path = resolve_package_path(row.get("plot_path", ""))
        workspace_exists = bool(workspace_path and workspace_path.exists())
        plot_exists = bool(plot_path and plot_path.exists())
        expected_hash = row.get("workspace_sha256", "")
        actual_hash = sha256(workspace_path) if workspace_exists and workspace_path else ""
        hash_match = bool(expected_hash and actual_hash == expected_hash)
        selected = int(float(row.get("selected_candidates", "0") or 0))
        total_selected += selected

        if not workspace_exists:
            missing_workspaces += 1
            reasons.append("workspace file missing")
        if workspace_exists and not hash_match:
            hash_mismatches += 1
            reasons.append("workspace hash mismatch")
        if not plot_exists:
            missing_plots += 1
            reasons.append("fit plot missing")
        if not package_row_promotable(row):
            missing_yield_rows += 1
            reasons.append("row is not promotable")
        if str(row.get("fit_status", "")).startswith("fit_status_"):
            status_warnings += 1
            reasons.append("RooFit status warning")

        audit_rows.append(
            {
                "bin_id": row.get("bin_id", ""),
                "workspace_status": row.get("workspace_status", ""),
                "fit_status": row.get("fit_status", ""),
                "selected_candidates": row.get("selected_candidates", ""),
                "signal_yield": row.get("signal_yield", ""),
                "signal_yield_stat_unc": row.get("signal_yield_stat_unc", ""),
                "workspace_path": rel(workspace_path) if workspace_path else "",
                "workspace_exists": str(workspace_exists).lower(),
                "workspace_sha256_expected": expected_hash,
                "workspace_sha256_actual": actual_hash,
                "workspace_sha256_match": str(hash_match).lower(),
                "plot_path": rel(plot_path) if plot_path else "",
                "plot_exists": str(plot_exists).lower(),
                "bin_audit_status": "ready" if not reasons else "blocked",
                "blocking_reason": "; ".join(reasons),
            }
        )

    if len(package_rows) != 18:
        blockers.append(f"expected 18 final-bin rows, got {len(package_rows)}")
    if missing_workspaces:
        blockers.append("one or more RooFit workspace files are missing")
    if hash_mismatches:
        blockers.append("one or more workspace hashes do not match the CSV")
    if missing_plots:
        blockers.append("one or more fit plots are missing")
    if missing_yield_rows:
        blockers.append("one or more bins is missing a promotable raw-yield value")
    if status_warnings:
        blockers.append("one or more rows still has a RooFit fit_status_N warning")
    if total_selected <= 0:
        blockers.append("total selected candidates is zero")

    ready = not blockers
    for path in [CANONICAL_PACKAGE_AUDIT, TWIKI_PACKAGE_AUDIT]:
        write_csv(path, PACKAGE_AUDIT_COLUMNS, audit_rows)

    outputs = {
        "audit_csv": rel(CANONICAL_PACKAGE_AUDIT),
        "audit_csv_sha256": sha256(CANONICAL_PACKAGE_AUDIT),
        "twiki_audit_csv": rel(TWIKI_PACKAGE_AUDIT),
        "twiki_audit_csv_sha256": sha256(TWIKI_PACKAGE_AUDIT),
        "summary_json": rel(CANONICAL_PACKAGE_SUMMARY),
        "twiki_summary_json": rel(TWIKI_PACKAGE_SUMMARY),
    }
    payload = {
        "status": "final_roofit_package_ready" if ready else "blocked_final_roofit_package_audit",
        "promotion_status": "raw_yield_values_ready_for_strict_promotion" if ready else "not_promoted",
        "accepted_source_kind": "twiki_reduced_eos_microt_d0_skim",
        "accepted_source_decision": (
            "User accepted the Twiki/EOS reduced D0 skim as the official data skim for "
            "this raw-yield promotion."
        ),
        "package_dir": rel(PACKAGE_DIR),
        "package_summary_json": rel(PACKAGE_JSON),
        "package_summary_json_sha256": sha256(PACKAGE_JSON),
        "package_summary_csv": rel(PACKAGE_CSV),
        "package_summary_csv_sha256": sha256(PACKAGE_CSV),
        "merged_histogram_root": rel(PACKAGE_MERGED_ROOT),
        "merged_histogram_root_sha256": sha256(PACKAGE_MERGED_ROOT),
        "final_bins_expected": 18,
        "final_bins_in_csv": len(package_rows),
        "workspaces_created": int(package_summary.get("workspaces_created", 0)),
        "source_files_seen": package_summary.get("collection_summary", {}).get("source_files_seen", 0),
        "source_files_opened": package_summary.get("collection_summary", {}).get("source_files_opened", 0),
        "workspace_files_missing": missing_workspaces,
        "workspace_hash_mismatches": hash_mismatches,
        "plots_missing": missing_plots,
        "fits_converged": int(package_summary.get("fits_converged", 0)),
        "fits_status_warning": int(package_summary.get("fits_status_warning", 0)),
        "fits_skipped_low_entries": int(package_summary.get("fits_skipped_low_entries", 0)),
        "fits_sparse_sideband_counting": int(package_summary.get("fits_sparse_sideband_counting", 0)),
        "missing_yield_rows": missing_yield_rows,
        "total_selected_candidates_from_rows": total_selected,
        "total_selected_candidates_from_summary": int(package_summary.get("total_selected_candidates", 0)),
        "blocking_reasons": blockers,
        "remaining_for_raw_yield_promotion": [
            "strict raw-yield promotion into final correction inputs",
        ],
        "upstream_twiki_eos_source": package_summary.get("inputs", {}).get("upstream_twiki_eos_source", ""),
        "source_reduced_skim_package_csv": package_summary.get("inputs", {}).get(
            "source_reduced_skim_package_csv", ""
        ),
        "source_reduced_skim_package_json": package_summary.get("inputs", {}).get(
            "source_reduced_skim_package_json", ""
        ),
        "outputs": outputs,
    }
    for path in [CANONICAL_PACKAGE_SUMMARY, TWIKI_PACKAGE_SUMMARY]:
        write_json(path, payload)
    payload["outputs"]["summary_json_sha256"] = sha256(CANONICAL_PACKAGE_SUMMARY)
    payload["outputs"]["twiki_summary_json_sha256"] = sha256(TWIKI_PACKAGE_SUMMARY)
    for path in [CANONICAL_PACKAGE_SUMMARY, TWIKI_PACKAGE_SUMMARY]:
        write_json(path, payload)
    return payload


def append_note(text: str, sentence: str) -> str:
    text = text.strip()
    if sentence in text:
        return text
    if not text:
        return sentence
    return f"{text} {sentence}"


def main() -> int:
    template_sha_before = sha256(FINAL_INPUT_TEMPLATE)
    stack_sha_before = sha256(FINAL_STACK_SCAFFOLD)
    input_columns, final_rows = read_csv(FINAL_INPUT_TEMPLATE)
    scaffold_columns, scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD)
    package_columns, package_rows = read_csv(PACKAGE_CSV)
    package_summary = read_json(PACKAGE_JSON)
    preflight_summary = read_json(PREFLIGHT_SUMMARY) if PREFLIGHT_SUMMARY.exists() else {}

    if len(final_rows) != 18:
        raise ValueError(f"expected 18 final input rows, got {len(final_rows)}")
    if len(package_rows) != 18:
        raise ValueError(f"expected 18 Twiki package rows, got {len(package_rows)}")
    if "bin_id" not in package_columns:
        raise ValueError(f"{rel(PACKAGE_CSV)} is missing bin_id")

    final_bins = {row["bin_id"] for row in final_rows}
    package_by_bin = {row["bin_id"]: row for row in package_rows}
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}
    if set(package_by_bin) != final_bins:
        raise ValueError("Twiki package bins do not match final correction input bins")
    if set(scaffold_by_bin) != final_bins:
        raise ValueError("scaffold bins do not match final correction input bins")
    bad_rows = [row["bin_id"] for row in package_rows if not package_row_promotable(row)]
    if bad_rows:
        raise ValueError(f"Twiki package rows are not promotable: {bad_rows}")

    package_audit_summary = write_package_audit(package_rows, package_summary)
    if package_audit_summary["status"] != "final_roofit_package_ready":
        raise RuntimeError("Twiki package audit did not pass")

    upstream_source = str(package_summary.get("inputs", {}).get("upstream_twiki_eos_source", ""))
    source_files, source_hashes = source_and_hashes(upstream_source)
    rows_ready_before = sum(raw_yield_fields_present(row) for row in final_rows)

    audit_rows: list[dict[str, Any]] = []
    total_promoted_yield = 0.0
    total_selected = 0
    for row in final_rows:
        bin_id = row["bin_id"]
        source = package_by_bin[bin_id]
        scaffold = scaffold_by_bin[bin_id]
        signal_yield = float(source["signal_yield"])
        signal_unc = float(source["signal_yield_stat_unc"])
        total_promoted_yield += signal_yield
        total_selected += int(float(source["selected_candidates"] or 0))
        before_present = raw_yield_fields_present(row)

        row["raw_yield"] = fmt(signal_yield)
        row["raw_yield_stat_unc"] = fmt(signal_unc)
        row["raw_yield_source"] = source_files
        row["raw_yield_sha256"] = source_hashes
        row["notes"] = append_note(
            row.get("notes", ""),
            "Raw yields promoted from accepted Twiki reduced D0 skim.",
        )

        scaffold["raw_yield_input"] = (
            f"promoted_twiki_reduced_skim_raw_yield={fmt(signal_yield)}; "
            f"stat_unc={fmt(signal_unc)}; fit_status={source.get('fit_status', '')}"
        )
        scaffold["raw_yield_status"] = (
            "promoted_twiki_reduced_skim_raw_yield_inputs_with_sparse_sideband_counting"
        )
        scaffold["next_required_action"] = strip_raw_yield_from_next_action(
            scaffold.get("next_required_action", "")
        )

        rel_unc = signal_unc / signal_yield if signal_yield > 0.0 else math.inf
        audit_rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "raw_yield_fields_present_before": str(before_present).lower(),
                "promotion_state": "promoted_to_strict_raw_yield_fields_from_twiki_reduced_skim",
                "blocking_reason": "",
                "scaffold_raw_yield_status": scaffold["raw_yield_status"],
                "nearest_diagnostic_source": rel(SOURCE_TRACE_CSV) if SOURCE_TRACE_CSV.exists() else "",
                "nearest_diagnostic_promotion_status": package_summary.get("input_status", ""),
                "nearest_diagnostic_workspace_status": source.get("workspace_status", ""),
                "nearest_diagnostic_swapped_template_status": "accepted_sparse_sideband_policy",
                "nearest_diagnostic_smoke_status": "twiki_reduced_skim_trace_rebuilt",
                "nearest_diagnostic_fit_range_candidates": source.get("selected_candidates", ""),
                "nearest_diagnostic_signal_yield": source.get("signal_yield", ""),
                "nearest_diagnostic_signal_yield_uncertainty": source.get("signal_yield_stat_unc", ""),
                "nearest_diagnostic_relative_signal_uncertainty": fmt(rel_unc)
                if math.isfinite(rel_unc)
                else "",
                "nearest_roofit_workspace_source": rel(PACKAGE_CSV),
                "nearest_roofit_workspace_status": source.get("workspace_status", ""),
                "nearest_roofit_fit_status": source.get("fit_status", ""),
                "nearest_roofit_selected_candidates": source.get("selected_candidates", ""),
                "nearest_roofit_signal_yield": source.get("signal_yield", ""),
                "nearest_roofit_signal_yield_stat_unc": source.get("signal_yield_stat_unc", ""),
                "final_canonical_manifest_status": "superseded_by_accepted_twiki_reduced_skim",
                "final_roofit_package_status": package_audit_summary["status"],
                "final_roofit_workspace_source": rel(PACKAGE_CSV),
                "final_roofit_workspace_status": source.get("workspace_status", ""),
                "final_roofit_fit_status": source.get("fit_status", ""),
                "final_roofit_selected_candidates": source.get("selected_candidates", ""),
                "final_roofit_signal_yield": source.get("signal_yield", ""),
                "final_roofit_signal_yield_stat_unc": source.get("signal_yield_stat_unc", ""),
                "next_action": "Use the promoted Twiki-skim raw-yield values in the strict calculator.",
            }
        )

    write_csv(FINAL_INPUT_TEMPLATE, input_columns, final_rows)
    write_csv(FINAL_STACK_SCAFFOLD, scaffold_columns, scaffold_rows)
    for path in [CANONICAL_PROMOTION_AUDIT, TWIKI_PROMOTION_AUDIT]:
        write_csv(path, PROMOTION_AUDIT_COLUMNS, audit_rows)

    template_sha_after = sha256(FINAL_INPUT_TEMPLATE)
    stack_sha_after = sha256(FINAL_STACK_SCAFFOLD)
    rows_ready_after = sum(raw_yield_fields_present(row) for row in final_rows)
    payload = {
        "accepted_scope_requested": (
            "Strict raw-yield final-input promotion from the accepted Twiki/EOS reduced D0 "
            "skim. This supersedes the low-statistics rebuilt Vanderbilt-source package for "
            "the raw-yield step; no reforest is required for this promotion."
        ),
        "promotion_status": "promoted_twiki_reduced_skim_raw_yield_inputs_with_sparse_sideband_counting",
        "attempted_final_bins": len(final_rows),
        "promoted_rows": len(audit_rows),
        "template_modified": template_sha_after != template_sha_before,
        "scaffold_modified": stack_sha_after != stack_sha_before,
        "raw_yield_fields_ready_before": rows_ready_before,
        "raw_yield_fields_ready_after": rows_ready_after,
        "raw_yield_missing_required_fields": (
            (len(final_rows) - rows_ready_after) * len(RAW_YIELD_FIELDS)
        ),
        "strict_preflight_ready_rows": preflight_summary.get("ready_rows", ""),
        "strict_preflight_blocked_rows": preflight_summary.get("blocked_rows", ""),
        "source_decision": "accepted_twiki_reduced_d0_skim",
        "upstream_twiki_eos_source": upstream_source,
        "source_package_status": package_summary.get("status", ""),
        "source_package_promotion_status": package_summary.get("promotion_status", ""),
        "final_roofit_package_status": package_audit_summary["status"],
        "final_roofit_package_promotion_status": package_audit_summary["promotion_status"],
        "final_roofit_package_workspaces_created": package_audit_summary["workspaces_created"],
        "final_roofit_package_fits_converged": package_audit_summary["fits_converged"],
        "final_roofit_package_fits_sparse_sideband_counting": package_audit_summary[
            "fits_sparse_sideband_counting"
        ],
        "final_roofit_package_fits_skipped_low_entries": package_audit_summary[
            "fits_skipped_low_entries"
        ],
        "final_roofit_package_fits_status_warning": package_audit_summary["fits_status_warning"],
        "final_roofit_workspace_rows": len(package_rows),
        "final_roofit_workspaces_created": package_summary.get("workspaces_created", 0),
        "final_roofit_fits_converged": package_summary.get("fits_converged", 0),
        "final_roofit_fits_sparse_sideband_counting": package_summary.get(
            "fits_sparse_sideband_counting", 0
        ),
        "final_roofit_fits_skipped_low_entries": package_summary.get("fits_skipped_low_entries", 0),
        "total_selected_candidates": total_selected,
        "total_promoted_signal_yield": total_promoted_yield,
        "sparse_bin_policy": package_summary.get("sparse_bin_policy", ""),
        "outputs": {
            "audit_csv": rel(CANONICAL_PROMOTION_AUDIT),
            "audit_csv_sha256": sha256(CANONICAL_PROMOTION_AUDIT),
            "twiki_audit_csv": rel(TWIKI_PROMOTION_AUDIT),
            "twiki_audit_csv_sha256": sha256(TWIKI_PROMOTION_AUDIT),
            "summary_json": rel(CANONICAL_PROMOTION_SUMMARY),
            "twiki_summary_json": rel(TWIKI_PROMOTION_SUMMARY),
            "final_correction_inputs_template": rel(FINAL_INPUT_TEMPLATE),
            "final_correction_inputs_template_sha256": template_sha_after,
            "final_correction_stack_scaffold": rel(FINAL_STACK_SCAFFOLD),
            "final_correction_stack_scaffold_sha256": stack_sha_after,
        },
        "input_files": {
            "source_files": source_files,
            "source_sha256": source_hashes,
        },
    }
    for path in [CANONICAL_PROMOTION_SUMMARY, TWIKI_PROMOTION_SUMMARY]:
        write_json(path, payload)
    payload["outputs"]["summary_json_sha256"] = sha256(CANONICAL_PROMOTION_SUMMARY)
    payload["outputs"]["twiki_summary_json_sha256"] = sha256(TWIKI_PROMOTION_SUMMARY)
    for path in [CANONICAL_PROMOTION_SUMMARY, TWIKI_PROMOTION_SUMMARY]:
        write_json(path, payload)

    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
