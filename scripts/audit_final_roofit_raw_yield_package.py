#!/usr/bin/env python3
"""Audit a final-canonical RooFit raw-yield workspace package."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
DEFAULT_PACKAGE_DIR = NOTE_DIR / "raw_yield_roofit_workspace_final_manifest_full"
DEFAULT_MANIFEST = NOTE_DIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt"
DEFAULT_CANONICAL_SUMMARY = NOTE_DIR / "vanderbilt_canonical_skim_latest_summary.json"
DEFAULT_OUT_CSV = NOTE_DIR / "final_roofit_raw_yield_package_audit.csv"
DEFAULT_OUT_JSON = NOTE_DIR / "final_roofit_raw_yield_package_summary.json"

EXPECTED_DATASET_LABEL = "vanderbilt_canonical_final_full_manifest"
EXPECTED_INPUT_STATUS = "accepted_final_canonical_manifest"
EXPECTED_FINAL_BINS = 18

AUDIT_COLUMNS = [
    "bin_id",
    "workspace_status",
    "fit_status",
    "selected_candidates",
    "signal_yield",
    "signal_yield_stat_unc",
    "workspace_path",
    "workspace_exists",
    "workspace_sha256_expected",
    "workspace_sha256_actual",
    "workspace_sha256_match",
    "plot_path",
    "plot_exists",
    "bin_audit_status",
    "blocking_reason",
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


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=AUDIT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def resolve_reported_path(package_dir: Path, reported: str) -> Path | None:
    if not reported:
        return None
    path = Path(reported)
    candidates = []
    if path.is_absolute():
        candidates.append(path)
    else:
        candidates.append(WORKDIR / path)
        candidates.append(package_dir / path)
        candidates.append(package_dir / path.name)
        if "workspaces" in path.parts:
            candidates.append(package_dir / "workspaces" / path.name)
        if "plots" in path.parts:
            candidates.append(package_dir / "plots" / path.name)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0] if candidates else None


def manifest_lines(path: Path) -> list[str]:
    with path.open() as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def list_sha(lines: list[str]) -> str:
    digest = hashlib.sha256()
    for line in lines:
        digest.update(line.encode())
        digest.update(b"\n")
    return digest.hexdigest()


def audit_package(
    *,
    package_dir: Path,
    final_manifest: Path,
    canonical_summary: Path,
    out_csv: Path,
    out_json: Path,
) -> dict[str, Any]:
    summary_path = package_dir / "raw_yield_roofit_workspace_summary.json"
    csv_path = package_dir / "raw_yield_roofit_workspace_summary.csv"
    blockers: list[str] = []
    if not package_dir.exists():
        blockers.append("package directory is missing")
    if not summary_path.exists():
        blockers.append("RooFit summary JSON is missing")
    if not csv_path.exists():
        blockers.append("RooFit summary CSV is missing")

    if blockers:
        payload = {
            "status": "blocked_missing_final_roofit_package",
            "promotion_status": "not_promoted",
            "package_dir": rel(package_dir),
            "summary_json": rel(summary_path),
            "summary_csv": rel(csv_path),
            "blocking_reasons": blockers,
        }
        write_csv(out_csv, [])
        payload["outputs"] = {
            "audit_csv": rel(out_csv),
            "audit_csv_sha256": sha256(out_csv),
            "summary_json": rel(out_json),
        }
        write_json(out_json, payload)
        print(json.dumps(payload, indent=2, sort_keys=True))
        return payload

    summary = json.loads(summary_path.read_text())
    rows = read_csv(csv_path)
    final_manifest_values = manifest_lines(final_manifest)
    canonical = json.loads(canonical_summary.read_text()) if canonical_summary.exists() else {}
    summary_inputs = [str(item) for item in summary.get("inputs", {}).get("root_files", [])]
    collection = summary.get("collection_summary", {})
    file_status = collection.get("file_status", []) if isinstance(collection, dict) else []
    non_opened_files = [
        item for item in file_status if isinstance(item, dict) and item.get("status") != "opened"
    ]

    expected_root_files = len(final_manifest_values)
    manifest_match = summary_inputs == final_manifest_values
    if not manifest_match:
        blockers.append("summary input ROOT file list does not exactly match the final canonical manifest")
    if summary.get("dataset_label") != EXPECTED_DATASET_LABEL:
        blockers.append("dataset_label is not the expected final-canonical label")
    if summary.get("input_status") != EXPECTED_INPUT_STATUS:
        blockers.append("input_status is not accepted_final_canonical_manifest")
    if int(summary.get("final_bins", -1)) != EXPECTED_FINAL_BINS:
        blockers.append("summary final_bins is not 18")
    if len(rows) != EXPECTED_FINAL_BINS:
        blockers.append("summary CSV does not contain 18 bin rows")
    if canonical.get("status") != "complete_final_manifest_ready":
        blockers.append("canonical skim completion summary is not final-ready")
    if isinstance(collection, dict):
        if int(collection.get("source_files_seen", -1)) != expected_root_files:
            blockers.append("collection did not see every final-manifest ROOT file")
        if int(collection.get("source_files_opened", -1)) != expected_root_files:
            blockers.append("collection did not open every final-manifest ROOT file")
        if non_opened_files:
            blockers.append("one or more final-manifest ROOT files did not open cleanly")
        if collection.get("missing_required_branches"):
            blockers.append("one or more opened ROOT files was missing required D0 branches")
    else:
        blockers.append("RooFit summary is missing collection_summary provenance")

    audit_rows: list[dict[str, Any]] = []
    missing_workspaces = 0
    workspace_hash_mismatches = 0
    missing_plots = 0
    converged = 0
    skipped_low_entries = 0
    sparse_sideband_counting = 0
    missing_yield_rows = 0
    total_selected_candidates = 0

    for row in rows:
        workspace_reported = row.get("workspace_path", "")
        plot_reported = row.get("plot_path", "")
        workspace_path = resolve_reported_path(package_dir, workspace_reported)
        plot_path = resolve_reported_path(package_dir, plot_reported)
        workspace_exists = bool(workspace_path and workspace_path.exists())
        plot_exists = bool(plot_path and plot_path.exists()) if plot_reported else True
        expected_hash = row.get("workspace_sha256", "")
        actual_hash = sha256(workspace_path) if workspace_exists else ""
        hash_match = bool(expected_hash and actual_hash == expected_hash)
        reasons: list[str] = []
        if row.get("workspace_status") != "roofit_workspace_created":
            reasons.append("workspace_status is not roofit_workspace_created")
        if not workspace_exists:
            missing_workspaces += 1
            reasons.append("workspace file is missing")
        if workspace_exists and not hash_match:
            workspace_hash_mismatches += 1
            reasons.append("workspace SHA256 mismatch")
        if not plot_exists:
            missing_plots += 1
            reasons.append("fit plot is missing")
        fit_status = row.get("fit_status", "")
        if fit_status == "converged":
            converged += 1
        elif fit_status == "skipped_low_entries":
            skipped_low_entries += 1
            reasons.append("fit was skipped for low entries and no raw yield is available")
        elif fit_status.startswith("sparse_sideband_counting"):
            sparse_sideband_counting += 1
        else:
            reasons.append("fit_status is neither converged nor an accepted sparse-bin fallback")
        try:
            signal_yield = float(row.get("signal_yield", ""))
            signal_yield_stat_unc = float(row.get("signal_yield_stat_unc", ""))
            if signal_yield < 0.0 or signal_yield_stat_unc < 0.0:
                raise ValueError
        except Exception:
            missing_yield_rows += 1
            reasons.append("signal_yield or signal_yield_stat_unc is missing/invalid")
        try:
            total_selected_candidates += int(row.get("selected_candidates", "0") or 0)
        except ValueError:
            reasons.append("selected_candidates is not an integer")
        audit_rows.append(
            {
                "bin_id": row.get("bin_id", ""),
                "workspace_status": row.get("workspace_status", ""),
                "fit_status": fit_status,
                "selected_candidates": row.get("selected_candidates", ""),
                "signal_yield": row.get("signal_yield", ""),
                "signal_yield_stat_unc": row.get("signal_yield_stat_unc", ""),
                "workspace_path": rel(workspace_path) if workspace_path else workspace_reported,
                "workspace_exists": str(workspace_exists).lower(),
                "workspace_sha256_expected": expected_hash,
                "workspace_sha256_actual": actual_hash,
                "workspace_sha256_match": str(hash_match).lower(),
                "plot_path": rel(plot_path) if plot_path else plot_reported,
                "plot_exists": str(plot_exists).lower(),
                "bin_audit_status": "ready" if not reasons else "blocked",
                "blocking_reason": "; ".join(reasons),
            }
        )

    if missing_workspaces:
        blockers.append("one or more RooFit workspace files are missing")
    if workspace_hash_mismatches:
        blockers.append("one or more workspace hashes do not match the CSV")
    if missing_plots:
        blockers.append("one or more fit plots are missing")
    if skipped_low_entries:
        blockers.append("one or more bins still skipped the raw-yield extraction")
    if missing_yield_rows:
        blockers.append("one or more bins is missing a finite raw-yield value or statistical uncertainty")
    if total_selected_candidates <= 0:
        blockers.append("total selected candidates is zero")

    package_ready = not blockers
    write_csv(out_csv, audit_rows)
    payload = {
        "status": "final_roofit_package_ready" if package_ready else "blocked_final_roofit_package_audit",
        "promotion_status": "raw_yield_values_ready_for_strict_promotion" if package_ready else "not_promoted",
        "package_dir": rel(package_dir),
        "package_summary_json": rel(summary_path),
        "package_summary_json_sha256": sha256(summary_path),
        "package_summary_csv": rel(csv_path),
        "package_summary_csv_sha256": sha256(csv_path),
        "final_manifest": rel(final_manifest),
        "final_manifest_sha256": sha256(final_manifest),
        "canonical_summary": rel(canonical_summary),
        "canonical_summary_sha256": sha256(canonical_summary) if canonical_summary.exists() else "",
        "expected_root_files": expected_root_files,
        "summary_root_files": len(summary_inputs),
        "summary_root_file_list_sha256": list_sha(summary_inputs),
        "manifest_root_file_list_sha256": list_sha(final_manifest_values),
        "manifest_exact_match": manifest_match,
        "final_bins_expected": EXPECTED_FINAL_BINS,
        "final_bins_in_csv": len(rows),
        "workspaces_created": int(summary.get("workspaces_created", 0)),
        "source_files_seen": int(collection.get("source_files_seen", -1)) if isinstance(collection, dict) else -1,
        "source_files_opened": int(collection.get("source_files_opened", -1)) if isinstance(collection, dict) else -1,
        "non_opened_file_status_rows": len(non_opened_files),
        "missing_required_branch_file_rows": (
            len(collection.get("missing_required_branches", {})) if isinstance(collection, dict) else -1
        ),
        "workspace_files_missing": missing_workspaces,
        "workspace_hash_mismatches": workspace_hash_mismatches,
        "plots_missing": missing_plots,
        "fits_converged": converged,
        "fits_skipped_low_entries": skipped_low_entries,
        "fits_sparse_sideband_counting": sparse_sideband_counting,
        "missing_yield_rows": missing_yield_rows,
        "total_selected_candidates_from_rows": total_selected_candidates,
        "total_selected_candidates_from_summary": int(summary.get("total_selected_candidates", 0)),
        "blocking_reasons": blockers,
        "remaining_for_raw_yield_promotion": [
            "strict raw-yield promotion into final correction inputs",
        ],
        "outputs": {
            "audit_csv": rel(out_csv),
            "audit_csv_sha256": sha256(out_csv),
            "summary_json": rel(out_json),
        },
    }
    write_json(out_json, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-dir", type=Path, default=DEFAULT_PACKAGE_DIR)
    parser.add_argument("--final-manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--canonical-summary", type=Path, default=DEFAULT_CANONICAL_SUMMARY)
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    package_dir = args.package_dir if args.package_dir.is_absolute() else WORKDIR / args.package_dir
    final_manifest = args.final_manifest if args.final_manifest.is_absolute() else WORKDIR / args.final_manifest
    canonical_summary = (
        args.canonical_summary if args.canonical_summary.is_absolute() else WORKDIR / args.canonical_summary
    )
    out_csv = args.out_csv if args.out_csv.is_absolute() else WORKDIR / args.out_csv
    out_json = args.out_json if args.out_json.is_absolute() else WORKDIR / args.out_json
    audit_package(
        package_dir=package_dir,
        final_manifest=final_manifest,
        canonical_summary=canonical_summary,
        out_csv=out_csv,
        out_json=out_json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
