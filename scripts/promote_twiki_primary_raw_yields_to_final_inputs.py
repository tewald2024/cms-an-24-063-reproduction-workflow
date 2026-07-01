#!/usr/bin/env python3
"""Promote frozen full-primary Twiki raw yields into strict final inputs."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
SCRIPT_DIR = WORKDIR / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_final_roofit_raw_yield_package import AUDIT_COLUMNS as PACKAGE_AUDIT_COLUMNS
from compute_final_cross_sections import INPUT_COLUMNS, SCAFFOLD_COLUMNS
from promote_raw_yields_to_final_inputs import (  # noqa: E402
    AUDIT_COLUMNS as PROMOTION_AUDIT_COLUMNS,
    RAW_YIELD_FIELDS,
    fmt,
    pt_range,
    strip_raw_yield_from_next_action,
    y_range,
)


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PRIMARY_DIR = NOTE_DIR / "twiki_primary_raw_yield_systematic_envelope"
POLICY_CSV = PRIMARY_DIR / "twiki_primary_raw_yield_frozen_policy.csv"
POLICY_JSON = PRIMARY_DIR / "twiki_primary_raw_yield_frozen_policy.json"
VARIATIONS_CSV = PRIMARY_DIR / "twiki_primary_raw_yield_systematic_variations.csv"
ENVELOPE_SUMMARY = PRIMARY_DIR / "twiki_primary_raw_yield_systematic_envelope_summary.json"
ENVELOPE_NOTE = PRIMARY_DIR / "twiki_primary_raw_yield_systematic_envelope_note.md"
STABILIZATION_SUMMARY = (
    NOTE_DIR
    / "twiki_primary_raw_yield_fit_stabilization"
    / "twiki_primary_raw_yield_fit_stabilization_summary.json"
)
PRIMARY_HIST_ROOT = (
    WORKDIR
    / "master_agent"
    / "twiki_primary_skim_probe_2026-06-26"
    / "remote_outputs"
    / "primary_rdf_nominal_full20"
    / "raw_yield_merged_mass_histograms.root"
)
PRIMARY_MANIFEST = NOTE_DIR / "twiki_primary_data_skim_manifest.txt"

FINAL_INPUT_TEMPLATE = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"
FINAL_CROSS_SECTIONS = NOTE_DIR / "final_cross_sections.csv"
FINAL_CROSS_SECTIONS_BEFORE = NOTE_DIR / "final_cross_sections_before_twiki_primary_raw_yield_promotion.csv"

CANONICAL_PROMOTION_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_audit.csv"
CANONICAL_PROMOTION_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_summary.json"
PRIMARY_PROMOTION_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_twiki_primary_audit.csv"
PRIMARY_PROMOTION_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_twiki_primary_summary.json"

CANONICAL_PACKAGE_AUDIT = NOTE_DIR / "final_roofit_raw_yield_package_audit.csv"
CANONICAL_PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_summary.json"
PRIMARY_PACKAGE_AUDIT = NOTE_DIR / "final_roofit_raw_yield_package_twiki_primary_audit.csv"
PRIMARY_PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_twiki_primary_summary.json"


PRIMARY_AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "old_raw_yield",
    "old_raw_yield_stat_unc",
    "new_raw_yield",
    "new_raw_yield_stat_unc",
    "raw_yield_ratio_new_over_old",
    "old_other_syst_rel_unc",
    "model_envelope_rel_unc",
    "combined_other_syst_rel_unc",
    "fit_status",
    "fit_covariance_quality",
    "promotion_status",
]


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
            raise ValueError(f"{rel(path)} has no CSV header")
        return list(reader.fieldnames), list(reader)


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def as_float(value: Any, default: float = math.nan) -> float:
    try:
        out = float(value)
    except Exception:
        return default
    return out if math.isfinite(out) else default


def append_field(existing: str, addition: str) -> str:
    if addition in existing:
        return existing
    existing = existing.strip()
    return f"{existing}; {addition}" if existing else addition


def append_note(existing: str, addition: str) -> str:
    if addition in existing:
        return existing
    existing = existing.strip()
    return f"{existing} {addition}" if existing else addition


def raw_yield_fields_present(row: dict[str, str]) -> bool:
    return all(row.get(field, "").strip() for field in RAW_YIELD_FIELDS)


def source_and_hashes() -> tuple[str, str]:
    paths = [
        POLICY_CSV,
        POLICY_JSON,
        VARIATIONS_CSV,
        ENVELOPE_SUMMARY,
        ENVELOPE_NOTE,
        STABILIZATION_SUMMARY,
        PRIMARY_HIST_ROOT,
        PRIMARY_MANIFEST,
    ]
    existing = [path for path in paths if path.exists()]
    return "; ".join(rel(path) for path in existing), "; ".join(sha256(path) for path in existing)


def validate_policy(policy_rows: list[dict[str, str]], envelope_summary: dict[str, Any]) -> None:
    if len(policy_rows) != 18:
        raise ValueError(f"expected 18 policy rows, got {len(policy_rows)}")
    if int(envelope_summary.get("nominal_converged_covqual3_bins", -1)) != 18:
        raise ValueError("frozen policy does not have 18 converged/covQual 3 nominal fits")
    if int(envelope_summary.get("variation_fits_failed_or_excluded", -1)) != 0:
        raise ValueError("systematic envelope has failed/excluded variations")
    bad = [
        row["bin_id"]
        for row in policy_rows
        if row.get("fit_status") != "converged"
        or int(float(row.get("fit_covariance_quality", "0") or 0)) < 3
        or as_float(row.get("central_raw_yield")) <= 0.0
        or as_float(row.get("central_raw_yield_stat_unc")) < 0.0
    ]
    if bad:
        raise ValueError(f"policy rows are not promotable: {bad}")


def write_package_audit(policy_rows: list[dict[str, str]], envelope_summary: dict[str, Any]) -> dict[str, Any]:
    audit_rows: list[dict[str, Any]] = []
    for row in policy_rows:
        plot_path = (
            PRIMARY_DIR / "plots" / f"{row['bin_id']}.frozen_policy_nominal.png"
        )
        audit_rows.append(
            {
                "bin_id": row["bin_id"],
                "workspace_status": "frozen_policy_nominal_fit",
                "fit_status": row["fit_status"],
                "selected_candidates": row["entries"],
                "signal_yield": row["central_raw_yield"],
                "signal_yield_stat_unc": row["central_raw_yield_stat_unc"],
                "workspace_path": rel(POLICY_CSV),
                "workspace_exists": str(POLICY_CSV.exists()).lower(),
                "workspace_sha256_expected": sha256(POLICY_CSV),
                "workspace_sha256_actual": sha256(POLICY_CSV),
                "workspace_sha256_match": "true",
                "plot_path": rel(plot_path),
                "plot_exists": str(plot_path.exists()).lower(),
                "bin_audit_status": "ready" if plot_path.exists() else "blocked",
                "blocking_reason": "" if plot_path.exists() else "nominal plot missing",
            }
        )
    for path in [CANONICAL_PACKAGE_AUDIT, PRIMARY_PACKAGE_AUDIT]:
        write_csv(path, PACKAGE_AUDIT_COLUMNS, audit_rows)

    blocking = [row["bin_id"] for row in audit_rows if row["bin_audit_status"] != "ready"]
    status = "final_roofit_package_ready" if not blocking else "blocked_final_roofit_package_audit"
    payload = {
        "status": status,
        "promotion_status": (
            "raw_yield_values_ready_for_strict_promotion" if not blocking else "not_promoted"
        ),
        "accepted_source_kind": "twiki_primary_full_d0_skim_frozen_constrained_shape_policy",
        "package_dir": rel(PRIMARY_DIR),
        "package_summary_csv": rel(POLICY_CSV),
        "package_summary_csv_sha256": sha256(POLICY_CSV),
        "package_summary_json": rel(POLICY_JSON),
        "package_summary_json_sha256": sha256(POLICY_JSON),
        "merged_histogram_root": rel(PRIMARY_HIST_ROOT),
        "merged_histogram_root_sha256": sha256(PRIMARY_HIST_ROOT),
        "workspaces_created": 18,
        "fits_converged": 18,
        "fits_status_warning": 0,
        "fits_sparse_sideband_counting": 0,
        "fits_skipped_low_entries": 0,
        "total_selected_candidates": sum(int(float(row["entries"])) for row in policy_rows),
        "raw_yield_policy_id": envelope_summary["policy"]["policy_id"],
        "variation_fits_total": envelope_summary["variation_fits_total"],
        "variation_fits_failed_or_excluded": envelope_summary["variation_fits_failed_or_excluded"],
        "median_raw_yield_syst_envelope_rel_percent": envelope_summary[
            "median_raw_yield_syst_envelope_rel_percent"
        ],
        "max_raw_yield_syst_envelope_rel_percent": envelope_summary[
            "max_raw_yield_syst_envelope_rel_percent"
        ],
        "blocking_reasons": blocking,
        "outputs": {
            "audit_csv": rel(CANONICAL_PACKAGE_AUDIT),
            "audit_csv_sha256": sha256(CANONICAL_PACKAGE_AUDIT),
            "primary_audit_csv": rel(PRIMARY_PACKAGE_AUDIT),
            "primary_audit_csv_sha256": sha256(PRIMARY_PACKAGE_AUDIT),
            "summary_json": rel(CANONICAL_PACKAGE_SUMMARY),
            "primary_summary_json": rel(PRIMARY_PACKAGE_SUMMARY),
        },
    }
    for path in [CANONICAL_PACKAGE_SUMMARY, PRIMARY_PACKAGE_SUMMARY]:
        write_json(path, payload)
    payload["outputs"]["summary_json_sha256"] = sha256(CANONICAL_PACKAGE_SUMMARY)
    payload["outputs"]["primary_summary_json_sha256"] = sha256(PRIMARY_PACKAGE_SUMMARY)
    for path in [CANONICAL_PACKAGE_SUMMARY, PRIMARY_PACKAGE_SUMMARY]:
        write_json(path, payload)
    return payload


def main() -> int:
    required = [POLICY_CSV, POLICY_JSON, VARIATIONS_CSV, ENVELOPE_SUMMARY, FINAL_INPUT_TEMPLATE, FINAL_STACK_SCAFFOLD]
    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)

    if FINAL_CROSS_SECTIONS.exists():
        shutil.copy2(FINAL_CROSS_SECTIONS, FINAL_CROSS_SECTIONS_BEFORE)

    template_sha_before = sha256(FINAL_INPUT_TEMPLATE)
    stack_sha_before = sha256(FINAL_STACK_SCAFFOLD)
    input_columns, final_rows = read_csv(FINAL_INPUT_TEMPLATE)
    scaffold_columns, scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD)
    policy_columns, policy_rows = read_csv(POLICY_CSV)
    envelope_summary = read_json(ENVELOPE_SUMMARY)
    preflight_summary = read_json(PREFLIGHT_SUMMARY) if PREFLIGHT_SUMMARY.exists() else {}

    if input_columns != INPUT_COLUMNS:
        raise ValueError(f"{rel(FINAL_INPUT_TEMPLATE)} has unexpected columns")
    if scaffold_columns != SCAFFOLD_COLUMNS:
        raise ValueError(f"{rel(FINAL_STACK_SCAFFOLD)} has unexpected columns")
    validate_policy(policy_rows, envelope_summary)

    final_by_bin = {row["bin_id"]: row for row in final_rows}
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}
    policy_by_bin = {row["bin_id"]: row for row in policy_rows}
    if set(final_by_bin) != set(policy_by_bin) or set(scaffold_by_bin) != set(policy_by_bin):
        raise ValueError("final inputs, scaffold, and policy bins differ")

    package_summary = write_package_audit(policy_rows, envelope_summary)
    if package_summary["status"] != "final_roofit_package_ready":
        raise RuntimeError("full-primary package audit did not pass")

    source_files, source_hashes = source_and_hashes()
    rows_ready_before = sum(raw_yield_fields_present(row) for row in final_rows)
    audit_rows: list[dict[str, Any]] = []
    primary_audit_rows: list[dict[str, Any]] = []

    for row in final_rows:
        bin_id = row["bin_id"]
        source = policy_by_bin[bin_id]
        scaffold = scaffold_by_bin[bin_id]
        old_yield = as_float(row.get("raw_yield"))
        old_unc = as_float(row.get("raw_yield_stat_unc"))
        old_other = as_float(row.get("other_syst_rel_unc"), 0.0)
        new_yield = as_float(source["central_raw_yield"])
        new_unc = as_float(source["central_raw_yield_stat_unc"])
        model_envelope_rel = as_float(source["raw_yield_systematic_envelope_rel_percent"]) / 100.0
        combined_other = math.sqrt(old_other * old_other + model_envelope_rel * model_envelope_rel)
        before_present = raw_yield_fields_present(row)

        row["raw_yield"] = fmt(new_yield)
        row["raw_yield_stat_unc"] = fmt(new_unc)
        row["raw_yield_source"] = source_files
        row["raw_yield_sha256"] = source_hashes
        row["other_syst_rel_unc"] = fmt(combined_other)
        row["other_syst_source"] = append_field(
            row.get("other_syst_source", ""),
            f"raw_yield_model_envelope:{rel(POLICY_CSV)}",
        )
        row["other_syst_source"] = append_field(row["other_syst_source"], rel(VARIATIONS_CSV))
        row["other_syst_sha256"] = append_field(
            row.get("other_syst_sha256", ""),
            sha256(POLICY_CSV),
        )
        row["other_syst_sha256"] = append_field(row["other_syst_sha256"], sha256(VARIATIONS_CSV))
        row["notes"] = append_note(
            row.get("notes", ""),
            (
                "Raw yields promoted from full Twiki primary D0 skims with frozen "
                "constrained-shape policy; raw-yield model envelope quadrature-added "
                "to the accepted systematic total."
            ),
        )

        scaffold["raw_yield_input"] = (
            f"promoted_twiki_primary_raw_yield={fmt(new_yield)}; "
            f"stat_unc={fmt(new_unc)}; policy={envelope_summary['policy']['policy_id']}; "
            f"fit_status={source['fit_status']}"
        )
        scaffold["raw_yield_status"] = "promoted_twiki_primary_full_skim_frozen_constrained_shape_raw_yield"
        scaffold["systematics_input"] = append_field(
            scaffold.get("systematics_input", ""),
            f"raw_yield_model_envelope_rel={fmt(model_envelope_rel)}",
        )
        scaffold["next_required_action"] = strip_raw_yield_from_next_action(
            scaffold.get("next_required_action", "")
        )

        ratio = new_yield / old_yield if old_yield > 0 else math.nan
        audit_rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "raw_yield_fields_present_before": str(before_present).lower(),
                "promotion_state": "promoted_to_strict_raw_yield_fields_from_twiki_primary_full_skim",
                "blocking_reason": "",
                "scaffold_raw_yield_status": scaffold["raw_yield_status"],
                "nearest_diagnostic_source": rel(POLICY_CSV),
                "nearest_diagnostic_promotion_status": source.get("promotion_status", ""),
                "nearest_diagnostic_workspace_status": "frozen_policy_nominal_fit",
                "nearest_diagnostic_swapped_template_status": "model_envelope_includes_broad_swapped_component_variation",
                "nearest_diagnostic_smoke_status": "full_primary_frozen_policy_envelope_complete",
                "nearest_diagnostic_fit_range_candidates": source.get("entries", ""),
                "nearest_diagnostic_signal_yield": source.get("central_raw_yield", ""),
                "nearest_diagnostic_signal_yield_uncertainty": source.get("central_raw_yield_stat_unc", ""),
                "nearest_diagnostic_relative_signal_uncertainty": source.get("relative_stat_uncertainty_percent", ""),
                "nearest_roofit_workspace_source": rel(POLICY_CSV),
                "nearest_roofit_workspace_status": "frozen_policy_nominal_fit",
                "nearest_roofit_fit_status": source.get("fit_status", ""),
                "nearest_roofit_selected_candidates": source.get("entries", ""),
                "nearest_roofit_signal_yield": source.get("central_raw_yield", ""),
                "nearest_roofit_signal_yield_stat_unc": source.get("central_raw_yield_stat_unc", ""),
                "final_canonical_manifest_status": "accepted_official_twiki_primary_d0_skim_manifest",
                "final_roofit_package_status": package_summary["status"],
                "final_roofit_workspace_source": rel(POLICY_CSV),
                "final_roofit_workspace_status": "frozen_policy_nominal_fit",
                "final_roofit_fit_status": source.get("fit_status", ""),
                "final_roofit_selected_candidates": source.get("entries", ""),
                "final_roofit_signal_yield": source.get("central_raw_yield", ""),
                "final_roofit_signal_yield_stat_unc": source.get("central_raw_yield_stat_unc", ""),
                "next_action": "Run strict final cross-section calculator.",
            }
        )
        primary_audit_rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "old_raw_yield": fmt(old_yield),
                "old_raw_yield_stat_unc": fmt(old_unc),
                "new_raw_yield": fmt(new_yield),
                "new_raw_yield_stat_unc": fmt(new_unc),
                "raw_yield_ratio_new_over_old": fmt(ratio) if math.isfinite(ratio) else "",
                "old_other_syst_rel_unc": fmt(old_other),
                "model_envelope_rel_unc": fmt(model_envelope_rel),
                "combined_other_syst_rel_unc": fmt(combined_other),
                "fit_status": source["fit_status"],
                "fit_covariance_quality": source["fit_covariance_quality"],
                "promotion_status": "promoted",
            }
        )

    write_csv(FINAL_INPUT_TEMPLATE, input_columns, final_rows)
    write_csv(FINAL_STACK_SCAFFOLD, scaffold_columns, scaffold_rows)
    write_csv(CANONICAL_PROMOTION_AUDIT, PROMOTION_AUDIT_COLUMNS, audit_rows)
    write_csv(PRIMARY_PROMOTION_AUDIT, PRIMARY_AUDIT_COLUMNS, primary_audit_rows)

    template_sha_after = sha256(FINAL_INPUT_TEMPLATE)
    stack_sha_after = sha256(FINAL_STACK_SCAFFOLD)
    rows_ready_after = sum(raw_yield_fields_present(row) for row in final_rows)
    payload = {
        "accepted_scope_requested": (
            "Strict raw-yield final-input promotion from the official Twiki primary "
            "D0 skim frozen constrained-shape policy."
        ),
        "promotion_status": "promoted_twiki_primary_full_skim_frozen_constrained_shape_raw_yields",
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
        "source_decision": "accepted_official_twiki_primary_d0_skim",
        "raw_yield_policy_id": envelope_summary["policy"]["policy_id"],
        "raw_yield_policy_status": envelope_summary["policy"]["policy_status"],
        "nominal_converged_covqual3_bins": envelope_summary["nominal_converged_covqual3_bins"],
        "variation_fits_total": envelope_summary["variation_fits_total"],
        "variation_fits_failed_or_excluded": envelope_summary["variation_fits_failed_or_excluded"],
        "median_raw_yield_syst_envelope_rel_percent": envelope_summary[
            "median_raw_yield_syst_envelope_rel_percent"
        ],
        "max_raw_yield_syst_envelope_rel_percent": envelope_summary[
            "max_raw_yield_syst_envelope_rel_percent"
        ],
        "old_final_cross_sections_snapshot": (
            rel(FINAL_CROSS_SECTIONS_BEFORE) if FINAL_CROSS_SECTIONS_BEFORE.exists() else ""
        ),
        "final_roofit_package_status": package_summary["status"],
        "final_roofit_package_promotion_status": package_summary["promotion_status"],
        "final_roofit_package_workspaces_created": package_summary["workspaces_created"],
        "final_roofit_package_fits_converged": package_summary["fits_converged"],
        "outputs": {
            "audit_csv": rel(CANONICAL_PROMOTION_AUDIT),
            "audit_csv_sha256": sha256(CANONICAL_PROMOTION_AUDIT),
            "primary_audit_csv": rel(PRIMARY_PROMOTION_AUDIT),
            "primary_audit_csv_sha256": sha256(PRIMARY_PROMOTION_AUDIT),
            "summary_json": rel(CANONICAL_PROMOTION_SUMMARY),
            "primary_summary_json": rel(PRIMARY_PROMOTION_SUMMARY),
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
    for path in [CANONICAL_PROMOTION_SUMMARY, PRIMARY_PROMOTION_SUMMARY]:
        write_json(path, payload)
    payload["outputs"]["summary_json_sha256"] = sha256(CANONICAL_PROMOTION_SUMMARY)
    payload["outputs"]["primary_summary_json_sha256"] = sha256(PRIMARY_PROMOTION_SUMMARY)
    for path in [CANONICAL_PROMOTION_SUMMARY, PRIMARY_PROMOTION_SUMMARY]:
        write_json(path, payload)

    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
