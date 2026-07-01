#!/usr/bin/env python3
"""Harvest the chunked final raw-yield RooFit Condor campaign.

The Condor jobs write one JSON sidecar and one small ROOT histogram file per
chunk.  This script is the deterministic post-step: it audits which chunks are
ready, writes an exact missing/failed-chunk queue, and, once complete, can merge
the chunk histograms and build the final 18 RooFit workspaces.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
WORKDIR = SCRIPT_DIR.parent if SCRIPT_DIR.name == "scripts" else SCRIPT_DIR
NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "raw_yield_roofit_condor_2026-06-25"

DEFAULT_CHUNK_MANIFEST = (
    WORKDIR / "sidecars" / "chunk_manifest.csv"
    if (WORKDIR / "sidecars" / "chunk_manifest.csv").exists()
    else RUN_DIR / "sidecars" / "chunk_manifest.csv"
)
DEFAULT_FINAL_MANIFEST = (
    WORKDIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt"
    if (WORKDIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt").exists()
    else NOTE_DIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt"
)
DEFAULT_FINAL_STACK = (
    WORKDIR / "final_correction_stack_scaffold.csv"
    if (WORKDIR / "final_correction_stack_scaffold.csv").exists()
    else NOTE_DIR / "final_correction_stack_scaffold.csv"
)
DEFAULT_RESULTS_DIR = Path("/eos/user/t/tewaldjr/d0_upc_2023/raw_yield_roofit_20260625/results")
DEFAULT_HIST_DIR = Path("/eos/user/t/tewaldjr/d0_upc_2023/raw_yield_roofit_20260625/histograms")
DEFAULT_OUTPUT_DIR = (
    WORKDIR / "raw_yield_roofit_workspace_final_manifest_full"
    if (WORKDIR / "sidecars" / "chunk_manifest.csv").exists()
    else NOTE_DIR / "raw_yield_roofit_workspace_final_manifest_full"
)
DEFAULT_AUDIT_CSV = NOTE_DIR / "raw_yield_roofit_condor_harvest_audit.csv"
DEFAULT_AUDIT_JSON = NOTE_DIR / "raw_yield_roofit_condor_harvest_summary.json"
DEFAULT_MISSING_CSV = NOTE_DIR / "raw_yield_roofit_condor_missing_chunks.csv"
DEFAULT_MISSING_QUEUE = DEFAULT_CHUNK_MANIFEST.parent / "condor_missing_queue_from_harvest.txt"

EXPECTED_DATASET_LABEL = "vanderbilt_canonical_final_full_manifest"
EXPECTED_INPUT_STATUS = "accepted_final_canonical_manifest"
EXPECTED_FINAL_BINS = 18

AUDIT_COLUMNS = [
    "chunk_id",
    "chunk_index",
    "chunk_csv",
    "files_expected",
    "json_path",
    "json_exists",
    "json_valid",
    "json_status",
    "root_path",
    "root_exists",
    "root_sha256_expected",
    "root_sha256_actual",
    "root_sha256_match",
    "source_files_opened",
    "events_seen",
    "events_passing_base",
    "selected_candidates",
    "audit_status",
    "blocking_reason",
]

MISSING_COLUMNS = [
    "chunk_id",
    "chunk_index",
    "chunk_csv",
    "files_expected",
    "output_json",
    "output_root",
    "blocking_reason",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR))
    except ValueError:
        return str(path)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def manifest_lines(path: Path) -> list[str]:
    with path.open() as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def list_sha(lines: list[str]) -> str:
    digest = hashlib.sha256()
    for line in lines:
        digest.update(line.encode())
        digest.update(b"\n")
    return digest.hexdigest()


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def chunk_output_path(row: dict[str, str], override_dir: Path | None, suffix: str, manifest_key: str) -> Path:
    chunk_id = row["chunk_id"]
    if override_dir is not None:
        return override_dir / f"{chunk_id}{suffix}"
    return Path(row[manifest_key])


def load_json(path: Path) -> tuple[dict[str, Any] | None, str]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text()), ""
    except Exception as exc:
        return None, repr(exc)


def audit_chunks(
    *,
    chunk_manifest: Path,
    results_dir: Path | None,
    hist_dir: Path | None,
    audit_csv: Path,
    audit_json: Path,
    missing_csv: Path,
    missing_queue: Path,
    final_manifest: Path,
    compute_root_hashes: bool,
) -> dict[str, Any]:
    chunk_rows = read_csv(chunk_manifest)
    final_inputs = manifest_lines(final_manifest)
    audit_rows: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []
    status_counts: Counter[str] = Counter()
    selected_by_bin: dict[str, int] = defaultdict(int)
    collection_file_status: list[dict[str, Any]] = []
    missing_required_branches: dict[str, Any] = {}
    selection_branches: Counter[str] = Counter()
    source_files_opened_total = 0
    events_seen_total = 0
    events_passing_base_total = 0
    selected_total = 0
    root_hash_matches = 0
    root_hash_mismatches = 0

    for row in chunk_rows:
        chunk_id = row["chunk_id"]
        json_path = chunk_output_path(row, results_dir, ".json", "output_json")
        root_path = chunk_output_path(row, hist_dir, ".raw_yield_hist.root", "output_root")
        payload, json_error = load_json(json_path)
        json_exists = json_path.exists()
        root_exists = root_path.exists()
        json_valid = payload is not None
        json_status = str(payload.get("status", "")) if payload else ("invalid" if json_exists else "missing")
        reasons: list[str] = []
        if not json_exists:
            reasons.append("JSON sidecar is missing")
        elif not json_valid:
            reasons.append(f"JSON sidecar is not valid: {json_error}")
        elif json_status != "succeeded":
            reasons.append(f"JSON status is {json_status}")
        if not root_exists:
            reasons.append("ROOT histogram file is missing")

        root_expected = str(payload.get("output_root_sha256", "")) if payload else ""
        root_actual = ""
        root_match = ""
        if root_exists and compute_root_hashes:
            root_actual = sha256(root_path)
            root_match = str(bool(root_expected and root_actual == root_expected)).lower()
            if root_expected and root_actual == root_expected:
                root_hash_matches += 1
            elif root_expected:
                root_hash_mismatches += 1
                reasons.append("ROOT histogram SHA256 does not match JSON sidecar")
        elif root_exists and root_expected:
            root_match = "not_checked"

        collection = payload.get("collection_summary", {}) if payload else {}
        source_files_opened = as_int(collection.get("source_files_opened", 0))
        events_seen = as_int(collection.get("events_seen", 0))
        events_passing_base = as_int(collection.get("events_passing_base", 0))
        selected_candidates = as_int(payload.get("selected_candidates", 0)) if payload else 0
        source_files_opened_total += source_files_opened
        events_seen_total += events_seen
        events_passing_base_total += events_passing_base
        selected_total += selected_candidates
        if payload:
            for bin_id, count in dict(payload.get("selected_candidates_by_bin", {})).items():
                selected_by_bin[str(bin_id)] += as_int(count)
            for branch, count in dict(collection.get("selection_branches", {})).items():
                selection_branches[str(branch)] += as_int(count)
            if collection.get("missing_required_branches"):
                missing_required_branches[chunk_id] = collection.get("missing_required_branches")
        if json_valid and json_status == "succeeded" and root_exists:
            collection_file_status.append(
                {
                    "chunk_id": chunk_id,
                    "chunk_index": as_int(row.get("chunk_index", 0)),
                    "files": as_int(row.get("files", 0)),
                    "status": "opened",
                    "events": events_seen,
                    "base_events": events_passing_base,
                }
            )

        audit_status = "ready" if not reasons else "blocked"
        status_counts[audit_status] += 1
        audit_rows.append(
            {
                "chunk_id": chunk_id,
                "chunk_index": row.get("chunk_index", ""),
                "chunk_csv": row.get("chunk_csv", ""),
                "files_expected": row.get("files", ""),
                "json_path": str(json_path),
                "json_exists": str(json_exists).lower(),
                "json_valid": str(json_valid).lower(),
                "json_status": json_status,
                "root_path": str(root_path),
                "root_exists": str(root_exists).lower(),
                "root_sha256_expected": root_expected,
                "root_sha256_actual": root_actual,
                "root_sha256_match": root_match,
                "source_files_opened": source_files_opened,
                "events_seen": events_seen,
                "events_passing_base": events_passing_base,
                "selected_candidates": selected_candidates,
                "audit_status": audit_status,
                "blocking_reason": "; ".join(reasons),
            }
        )
        if reasons:
            missing_rows.append(
                {
                    "chunk_id": chunk_id,
                    "chunk_index": row.get("chunk_index", ""),
                    "chunk_csv": row.get("chunk_csv", ""),
                    "files_expected": row.get("files", ""),
                    "output_json": str(json_path),
                    "output_root": str(root_path),
                    "blocking_reason": "; ".join(reasons),
                }
            )

    write_csv(audit_csv, audit_rows, AUDIT_COLUMNS)
    write_csv(missing_csv, missing_rows, MISSING_COLUMNS)
    missing_queue.parent.mkdir(parents=True, exist_ok=True)
    missing_queue.write_text("".join(f"{row['chunk_id']},{row['chunk_csv']}\n" for row in missing_rows))

    expected_input_files = sum(as_int(row.get("files", 0)) for row in chunk_rows)
    ready = not missing_rows
    payload = {
        "status": "chunk_harvest_complete_ready_to_merge" if ready else "chunk_harvest_incomplete",
        "chunk_manifest": rel(chunk_manifest),
        "chunk_manifest_sha256": sha256(chunk_manifest),
        "final_manifest": rel(final_manifest),
        "final_manifest_sha256": sha256(final_manifest),
        "final_manifest_root_files": len(final_inputs),
        "final_manifest_root_file_list_sha256": list_sha(final_inputs),
        "expected_chunks": len(chunk_rows),
        "ready_chunks": status_counts["ready"],
        "blocked_chunks": status_counts["blocked"],
        "missing_or_failed_chunks": len(missing_rows),
        "expected_input_files_from_chunks": expected_input_files,
        "source_files_opened_from_chunks": source_files_opened_total,
        "events_seen_from_chunks": events_seen_total,
        "events_passing_base_from_chunks": events_passing_base_total,
        "total_selected_candidates_from_chunks": selected_total,
        "selected_candidates_by_bin": dict(sorted(selected_by_bin.items())),
        "selection_branches": dict(sorted(selection_branches.items())),
        "root_hashes_checked": compute_root_hashes,
        "root_hash_matches": root_hash_matches,
        "root_hash_mismatches": root_hash_mismatches,
        "outputs": {
            "audit_csv": rel(audit_csv),
            "audit_csv_sha256": sha256(audit_csv),
            "summary_json": rel(audit_json),
            "missing_csv": rel(missing_csv),
            "missing_csv_sha256": sha256(missing_csv),
            "missing_queue": rel(missing_queue),
            "missing_queue_sha256": sha256(missing_queue),
        },
        "collection_summary_for_workspace_package": {
            "source_files_seen": expected_input_files,
            "source_files_opened": source_files_opened_total,
            "events_seen": events_seen_total,
            "events_passing_base": events_passing_base_total,
            "candidate_after_d0_selection": selected_total,
            "candidate_after_mass_window": selected_total,
            "selection_branches": dict(sorted(selection_branches.items())),
            "missing_required_branches": missing_required_branches,
            "file_status": collection_file_status,
            "chunk_size": max((as_int(row.get("files", 0)) for row in chunk_rows), default=0),
            "chunks_total": len(chunk_rows),
            "chunks_completed": status_counts["ready"],
            "collection_engine": "ROOT.RDataFrame chunked HTCondor histogram merge",
        },
    }
    write_json(audit_json, payload)
    return payload


def import_roofit_helpers(script_dir: Path) -> tuple[Any, Any]:
    if str(script_dir) not in sys.path:
        sys.path.insert(0, str(script_dir))
    import ROOT  # type: ignore
    import run_d0_roofit_raw_yield_workspaces_rdf as rdf  # type: ignore

    ROOT.gROOT.SetBatch(True)
    return ROOT, rdf


def package_relative_rel(output_dir: Path):
    def _rel(path: Path) -> str:
        resolved = path.resolve()
        try:
            return str(resolved.relative_to(output_dir.resolve()))
        except ValueError:
            return rel(resolved)

    return _rel


def merge_histograms(
    *,
    audit_rows: list[dict[str, str]],
    final_stack: Path,
    output_dir: Path,
    script_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    ROOT, rdf = import_roofit_helpers(script_dir)
    bins = rdf.load_final_bins(final_stack)
    merged: dict[str, Any] = {}
    merge_rows: list[dict[str, Any]] = []
    merged_root = output_dir / "raw_yield_merged_mass_histograms.root"
    metadata: dict[str, Any] = {
        "source_chunk_roots": [],
        "histograms_merged": 0,
        "missing_histogram_rows": [],
    }
    for audit in audit_rows:
        if audit.get("audit_status") != "ready":
            continue
        root_path = Path(audit["root_path"])
        metadata["source_chunk_roots"].append(str(root_path))
        root_file = ROOT.TFile.Open(str(root_path))
        if not root_file or root_file.IsZombie():
            metadata["missing_histogram_rows"].append({"chunk_id": audit["chunk_id"], "reason": "failed to open ROOT"})
            continue
        for row in bins:
            bin_id = row["bin_id"]
            hist = root_file.Get(bin_id)
            if not hist:
                metadata["missing_histogram_rows"].append(
                    {"chunk_id": audit["chunk_id"], "bin_id": bin_id, "reason": "missing histogram"}
                )
                continue
            if bin_id not in merged:
                clone = hist.Clone(f"h_mass_{bin_id}_merged")
                clone.SetDirectory(0)
                merged[bin_id] = clone
            else:
                merged[bin_id].Add(hist)
            metadata["histograms_merged"] += 1
        root_file.Close()

    output_dir.mkdir(parents=True, exist_ok=True)
    out_file = ROOT.TFile(str(merged_root), "RECREATE")
    for row in bins:
        bin_id = row["bin_id"]
        hist = merged.get(bin_id)
        entries = int(hist.Integral()) if hist else 0
        merge_rows.append({"bin_id": bin_id, "selected_candidates": entries, "histogram_present": bool(hist)})
        if hist:
            hist.Write(bin_id)
    ROOT.TNamed("metadata_json", json.dumps(metadata, sort_keys=True)).Write("metadata_json")
    out_file.Close()
    metadata["merged_root"] = rel(merged_root)
    metadata["merged_root_sha256"] = sha256(merged_root)
    return merged, metadata, merge_rows


def build_workspace_package(
    *,
    merged_histograms: dict[str, Any],
    harvest_summary: dict[str, Any],
    merge_metadata: dict[str, Any],
    final_stack: Path,
    final_manifest: Path,
    output_dir: Path,
    script_dir: Path,
    min_fit_entries: int,
    selection: str,
) -> dict[str, Any]:
    _, rdf = import_roofit_helpers(script_dir)
    rdf.rel = package_relative_rel(output_dir)
    bins = rdf.load_final_bins(final_stack)
    final_inputs = manifest_lines(final_manifest)
    selection_branch = {
        "recommended": "DpassCutRecommendedDerived",
        "contract": "DpassCutContractDerived",
    }[selection]
    collection = harvest_summary["collection_summary_for_workspace_package"]
    rows: list[dict[str, Any]] = []
    for row in bins:
        bin_id = row["bin_id"]
        workspace_info = rdf.create_workspace_from_hist(
            row,
            merged_histograms[bin_id],
            output_dir,
            min_fit_entries,
        )
        rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "selection_branch": selection_branch,
                "source_files_seen": collection["source_files_seen"],
                "events_seen": collection["events_seen"],
                "events_passing_base": collection["events_passing_base"],
                **workspace_info,
                "promotion_status": "not_promoted_missing_final_swapped_template_validation",
                "blocking_gap": (
                    "RooFit workspace exists from the final canonical skim, but strict raw-yield "
                    "promotion still needs accepted MC swapped-component templates, pull/toy "
                    "validation, and systematic refits."
                ),
            }
        )

    summary_csv = output_dir / "raw_yield_roofit_workspace_summary.csv"
    summary_json = output_dir / "raw_yield_roofit_workspace_summary.json"
    rdf.write_csv(summary_csv, rows)
    payload = {
        "status": "roofit_workspace_attempt_complete_not_promoted",
        "dataset_label": EXPECTED_DATASET_LABEL,
        "input_status": EXPECTED_INPUT_STATUS,
        "selection": selection,
        "selection_branch": selection_branch,
        "final_bins": len(bins),
        "workspaces_created": sum(1 for row in rows if row["workspace_status"] == "roofit_workspace_created"),
        "fits_converged": sum(1 for row in rows if row["fit_status"] == "converged"),
        "fits_skipped_low_entries": sum(1 for row in rows if row["fit_status"] == "skipped_low_entries"),
        "fits_sparse_sideband_counting": sum(
            1 for row in rows if str(row["fit_status"]).startswith("sparse_sideband_counting")
        ),
        "bins_with_selected_candidates": sum(1 for row in rows if int(row["selected_candidates"]) > 0),
        "total_selected_candidates": sum(int(row["selected_candidates"]) for row in rows),
        "promotion_status": "not_promoted_missing_final_swapped_template_validation",
        "why_not_promoted": [
            "This run does not supply accepted final MC swapped-component constraints/templates.",
            "This run does not include pull/toy validation or systematic refit envelopes.",
            "The strict final correction template should only receive raw-yield values after the above gates pass.",
        ],
        "outputs": {
            "summary_csv": package_relative_rel(output_dir)(summary_csv),
            "summary_csv_sha256": sha256(summary_csv),
            "summary_json": package_relative_rel(output_dir)(summary_json),
            "workspace_dir": "workspaces",
            "plot_dir": "plots",
            "merged_histogram_root": package_relative_rel(output_dir)(output_dir / "raw_yield_merged_mass_histograms.root"),
            "merged_histogram_root_sha256": merge_metadata.get("merged_root_sha256", ""),
        },
        "inputs": {
            "final_stack": rel(final_stack),
            "final_stack_sha256": sha256(final_stack),
            "root_files": final_inputs,
            "root_file_list_sha256": list_sha(final_inputs),
        },
        "collection_summary": collection,
        "harvest_summary": {
            "summary_json": rel(Path(harvest_summary["outputs"]["summary_json"])),
            "expected_chunks": harvest_summary["expected_chunks"],
            "ready_chunks": harvest_summary["ready_chunks"],
            "missing_or_failed_chunks": harvest_summary["missing_or_failed_chunks"],
        },
    }
    write_json(summary_json, payload)
    return payload


def resolve(path: Path) -> Path:
    return path if path.is_absolute() else WORKDIR / path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-manifest", type=Path, default=DEFAULT_CHUNK_MANIFEST)
    parser.add_argument("--final-manifest", type=Path, default=DEFAULT_FINAL_MANIFEST)
    parser.add_argument("--final-stack", type=Path, default=DEFAULT_FINAL_STACK)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--hist-dir", type=Path, default=DEFAULT_HIST_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--audit-csv", type=Path, default=DEFAULT_AUDIT_CSV)
    parser.add_argument("--audit-json", type=Path, default=DEFAULT_AUDIT_JSON)
    parser.add_argument("--missing-csv", type=Path, default=DEFAULT_MISSING_CSV)
    parser.add_argument("--missing-queue", type=Path, default=DEFAULT_MISSING_QUEUE)
    parser.add_argument("--script-dir", type=Path, default=SCRIPT_DIR)
    parser.add_argument("--selection", choices=["recommended", "contract"], default="recommended")
    parser.add_argument("--min-fit-entries", type=int, default=25)
    parser.add_argument("--check-root-hashes", action="store_true")
    parser.add_argument("--merge-histograms", action="store_true")
    parser.add_argument("--build-workspaces", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    chunk_manifest = resolve(args.chunk_manifest)
    final_manifest = resolve(args.final_manifest)
    final_stack = resolve(args.final_stack)
    output_dir = resolve(args.output_dir)
    audit_csv = resolve(args.audit_csv)
    audit_json = resolve(args.audit_json)
    missing_csv = resolve(args.missing_csv)
    missing_queue = resolve(args.missing_queue)
    script_dir = resolve(args.script_dir)
    harvest = audit_chunks(
        chunk_manifest=chunk_manifest,
        results_dir=args.results_dir,
        hist_dir=args.hist_dir,
        audit_csv=audit_csv,
        audit_json=audit_json,
        missing_csv=missing_csv,
        missing_queue=missing_queue,
        final_manifest=final_manifest,
        compute_root_hashes=args.check_root_hashes,
    )
    if harvest["status"] != "chunk_harvest_complete_ready_to_merge":
        print(json.dumps(harvest, indent=2, sort_keys=True))
        if args.require_complete or args.merge_histograms or args.build_workspaces:
            return 2
        return 0

    if not args.merge_histograms and not args.build_workspaces:
        print(json.dumps(harvest, indent=2, sort_keys=True))
        return 0

    audit_rows = read_csv(audit_csv)
    merged, merge_metadata, merge_rows = merge_histograms(
        audit_rows=audit_rows,
        final_stack=final_stack,
        output_dir=output_dir,
        script_dir=script_dir,
    )
    merge_csv = output_dir / "raw_yield_merged_mass_histogram_summary.csv"
    write_csv(merge_csv, merge_rows, ["bin_id", "selected_candidates", "histogram_present"])
    harvest["outputs"]["merged_histogram_summary_csv"] = rel(merge_csv)
    harvest["outputs"]["merged_histogram_summary_csv_sha256"] = sha256(merge_csv)
    harvest["merge_metadata"] = merge_metadata
    write_json(audit_json, harvest)

    if args.build_workspaces:
        workspace_summary = build_workspace_package(
            merged_histograms=merged,
            harvest_summary=harvest,
            merge_metadata=merge_metadata,
            final_stack=final_stack,
            final_manifest=final_manifest,
            output_dir=output_dir,
            script_dir=script_dir,
            min_fit_entries=args.min_fit_entries,
            selection=args.selection,
        )
        harvest["workspace_package"] = {
            "summary_json": workspace_summary["outputs"]["summary_json"],
            "summary_csv": workspace_summary["outputs"]["summary_csv"],
            "workspaces_created": workspace_summary["workspaces_created"],
            "fits_converged": workspace_summary["fits_converged"],
            "fits_sparse_sideband_counting": workspace_summary.get("fits_sparse_sideband_counting", 0),
            "total_selected_candidates": workspace_summary["total_selected_candidates"],
        }
        write_json(audit_json, harvest)
        print(json.dumps(workspace_summary, indent=2, sort_keys=True))
        return 0

    print(json.dumps(harvest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
