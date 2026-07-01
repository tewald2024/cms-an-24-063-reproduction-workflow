#!/usr/bin/env python3
"""Harvest HYDJET hadronic-contamination Condor outputs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
WORKDIR = SCRIPT_DIR if (SCRIPT_DIR / "sidecars" / "chunk_manifest.csv").exists() else SCRIPT_DIR.parent
REPO_ROOT = WORKDIR if (WORKDIR / "scripts").exists() else WORKDIR.parents[1]
RUN_DIR = REPO_ROOT / "master_agent" / "hydjet_contamination_condor_2026-06-25"
NOTE_DIR = REPO_ROOT / "output" / "analysis_note"
DEFAULT_CHUNK_MANIFEST = RUN_DIR / "sidecars" / "chunk_manifest.csv"
DEFAULT_RESULTS_DIR = RUN_DIR / "results"
DEFAULT_AUDIT_CSV = NOTE_DIR / "hydjet_contamination_event_loop_harvest_audit.csv"
DEFAULT_SUMMARY_JSON = NOTE_DIR / "hydjet_contamination_event_loop_harvest_summary.json"
DEFAULT_MISSING_QUEUE = RUN_DIR / "sidecars" / "condor_missing_queue_from_harvest.txt"

AUDIT_COLUMNS = [
    "chunk_id",
    "chunk_index",
    "chunk_csv",
    "expected_files",
    "result_json",
    "harvest_status",
    "worker_status",
    "events_seen",
    "genhi_valid_events",
    "file_errors",
    "promotion_status",
]


def repo_rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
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


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def add_counts(target: Counter[str], source: dict[str, Any]) -> None:
    for key, value in source.items():
        target[str(key)] += int(value)


def resolve_result(row: dict[str, str], results_dir: Path, suffix: str) -> Path:
    direct = Path(row.get("output_json", ""))
    if direct.exists():
        return direct
    return results_dir / f"{row['chunk_id']}{suffix}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-manifest", type=Path, default=DEFAULT_CHUNK_MANIFEST)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--result-suffix", default=".json")
    parser.add_argument("--audit-csv", type=Path, default=DEFAULT_AUDIT_CSV)
    parser.add_argument("--summary-json", type=Path, default=DEFAULT_SUMMARY_JSON)
    parser.add_argument("--missing-queue", type=Path, default=DEFAULT_MISSING_QUEUE)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()

    chunk_rows = read_csv(args.chunk_manifest)
    audit_rows: list[dict[str, Any]] = []
    missing_rows: list[dict[str, str]] = []
    worker_status_counts: Counter[str] = Counter()
    ncoll_counts: Counter[str] = Counter()
    b_counts: Counter[str] = Counter()
    single_gap_counts: Counter[str] = Counter()
    double_gap_counts: Counter[str] = Counter()
    vertex_counts: Counter[str] = Counter()
    events_seen = 0
    genhi_valid = 0
    file_errors = 0

    for row in chunk_rows:
        result_path = resolve_result(row, args.results_dir, args.result_suffix)
        if not result_path.exists():
            audit_rows.append(
                {
                    "chunk_id": row["chunk_id"],
                    "chunk_index": row.get("chunk_index", ""),
                    "chunk_csv": row.get("chunk_csv", ""),
                    "expected_files": row.get("files", ""),
                    "result_json": repo_rel(result_path),
                    "harvest_status": "missing",
                    "worker_status": "",
                    "events_seen": 0,
                    "genhi_valid_events": 0,
                    "file_errors": "",
                    "promotion_status": "missing_chunk",
                }
            )
            missing_rows.append(row)
            continue

        payload = read_json(result_path)
        aggregate = payload.get("aggregate", {})
        counts = aggregate.get("counts", {})
        status = str(payload.get("status", "unknown"))
        worker_status_counts[status] += 1
        chunk_events = int(aggregate.get("events_seen", 0))
        chunk_genhi = int(aggregate.get("genhi_valid_events", 0))
        chunk_file_errors = sum(1 for item in payload.get("file_summaries", []) if item.get("error"))
        events_seen += chunk_events
        genhi_valid += chunk_genhi
        file_errors += chunk_file_errors
        add_counts(ncoll_counts, counts.get("ncoll_bin", {}))
        add_counts(b_counts, counts.get("b_bin", {}))
        add_counts(single_gap_counts, counts.get("single_gap_proxy_by_ncoll_bin", {}))
        add_counts(double_gap_counts, counts.get("double_gap_proxy_by_ncoll_bin", {}))
        add_counts(vertex_counts, counts.get("vertex_pass_by_ncoll_bin", {}))
        audit_rows.append(
            {
                "chunk_id": row["chunk_id"],
                "chunk_index": row.get("chunk_index", ""),
                "chunk_csv": row.get("chunk_csv", ""),
                "expected_files": row.get("files", ""),
                "result_json": repo_rel(result_path),
                "harvest_status": "ready",
                "worker_status": status,
                "events_seen": chunk_events,
                "genhi_valid_events": chunk_genhi,
                "file_errors": chunk_file_errors,
                "promotion_status": payload.get(
                    "promotion_status",
                    "hydjet_event_loop_proxy_inputs_not_final_contamination_correction",
                ),
            }
        )

    write_csv(args.audit_csv, audit_rows, AUDIT_COLUMNS)
    args.missing_queue.parent.mkdir(parents=True, exist_ok=True)
    args.missing_queue.write_text("".join(f"{row['chunk_id']},{row['chunk_csv']}\n" for row in missing_rows))

    complete = len(missing_rows) == 0 and file_errors == 0 and events_seen > 0
    summary = {
        "status": (
            "full_hydjet_event_loop_ready_needs_normalization_model"
            if complete
            else "hydjet_event_loop_harvest_incomplete"
        ),
        "chunk_manifest": repo_rel(args.chunk_manifest),
        "chunk_manifest_sha256": sha256(args.chunk_manifest),
        "expected_chunks": len(chunk_rows),
        "ready_chunks": sum(1 for row in audit_rows if row["harvest_status"] == "ready"),
        "missing_chunks": len(missing_rows),
        "worker_status_counts": dict(sorted(worker_status_counts.items())),
        "events_seen": events_seen,
        "genhi_valid_events": genhi_valid,
        "file_errors": file_errors,
        "ncoll_bin_counts": dict(sorted(ncoll_counts.items())),
        "b_bin_counts": dict(sorted(b_counts.items())),
        "single_gap_proxy_by_ncoll_bin": dict(sorted(single_gap_counts.items())),
        "double_gap_proxy_by_ncoll_bin": dict(sorted(double_gap_counts.items())),
        "vertex_pass_by_ncoll_bin": dict(sorted(vertex_counts.items())),
        "audit_csv": repo_rel(args.audit_csv),
        "audit_csv_sha256": sha256(args.audit_csv),
        "missing_queue": repo_rel(args.missing_queue),
        "missing_queue_sha256": sha256(args.missing_queue),
        "promotion_status": (
            "proxy_cutflow_ready_not_final_d0_yield_contamination_correction"
            if complete
            else "awaiting_complete_hydjet_event_loop"
        ),
        "remaining_promotion_gates": [
            "validate exact UPC event-selection mapping on HYDJET MINIAODSIM",
            "derive hadronic-contamination normalization/bias treatment",
            "assign uncertainty and correction-vs-upper-bound convention",
            "attach final hadronic-contamination row to strict correction inputs",
        ],
    }
    args.summary_json.parent.mkdir(parents=True, exist_ok=True)
    args.summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    if args.require_complete and not complete:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
