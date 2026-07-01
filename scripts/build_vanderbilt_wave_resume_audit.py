#!/usr/bin/env python3
"""Build a local harvest/resume audit for a Vanderbilt Condor wave."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-20_data_canonical_campaign"
CHUNK_RE = re.compile(r"^chunk_(\d{5})$")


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


def chunk_sort_key(chunk_id: str) -> tuple[int, str]:
    match = CHUNK_RE.match(chunk_id)
    if match:
        return (int(match.group(1)), chunk_id)
    return (10**9, chunk_id)


def resolve_run_path(run_dir: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return run_dir / path


def read_queue(queue_file: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with queue_file.open(newline="") as handle:
        reader = csv.reader(handle)
        for row in reader:
            if not row:
                continue
            if len(row) != 2:
                raise ValueError(f"expected 2 columns in {queue_file}, found {len(row)}: {row!r}")
            rows.append({"chunk_id": row[0], "chunk_csv": row[1]})
    return rows


def load_summary(summary_json: Path) -> dict[str, Any]:
    return json.loads(summary_json.read_text())


def build_audit(
    *,
    wave_id: str,
    queue_file: Path,
    summary_json: Path,
    output_json: Path,
    output_csv: Path,
) -> dict[str, Any]:
    queue_rows = read_queue(queue_file)
    summary = load_summary(summary_json)
    chunk_summaries = summary.get("chunk_summaries", [])
    observed_counts = Counter(str(item.get("chunk_id", "")) for item in chunk_summaries)
    observed_counts.pop("", None)
    expected_ids = [row["chunk_id"] for row in queue_rows]
    expected_set = set(expected_ids)
    observed_set = set(observed_counts)
    missing_ids = sorted(expected_set - observed_set, key=chunk_sort_key)
    unexpected_ids = sorted(observed_set - expected_set, key=chunk_sort_key)
    duplicate_ids = sorted(
        (chunk_id for chunk_id, count in observed_counts.items() if count > 1),
        key=chunk_sort_key,
    )
    observed_by_chunk = {
        str(item.get("chunk_id")): item
        for item in chunk_summaries
        if str(item.get("chunk_id", "")) in expected_set
    }

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="") as handle:
        fieldnames = [
            "wave_id",
            "chunk_id",
            "chunk_csv",
            "harvest_status",
            "chunk_status",
            "rows",
            "result_jsonl",
            "result_jsonl_sha256",
            "summary_json",
            "summary_sha256",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in queue_rows:
            chunk_id = row["chunk_id"]
            observed = observed_by_chunk.get(chunk_id, {})
            writer.writerow(
                {
                    "wave_id": wave_id,
                    "chunk_id": chunk_id,
                    "chunk_csv": row["chunk_csv"],
                    "harvest_status": "harvested" if observed else "missing",
                    "chunk_status": observed.get("status", ""),
                    "rows": observed.get("rows", ""),
                    "result_jsonl": observed.get("input_jsonl", ""),
                    "result_jsonl_sha256": observed.get("input_jsonl_sha256", ""),
                    "summary_json": observed.get("summary_path", ""),
                    "summary_sha256": observed.get("summary_sha256", ""),
                }
            )

    clean_partial = (
        not unexpected_ids
        and not duplicate_ids
        and summary.get("row_status_counts") == {"succeeded": len(observed_set & expected_set) * 10}
        and int(summary.get("totals", {}).get("event_identity_mismatches", -1)) == 0
        and int(summary.get("totals", {}).get("output_vector_size_mismatches", -1)) == 0
    )
    status = (
        "harvest_complete_needs_merge_validation"
        if not missing_ids and clean_partial
        else "partial_harvest_clean_resume_required"
        if clean_partial
        else "harvest_requires_review"
    )
    audit = {
        "wave_id": wave_id,
        "summary_wave_id": summary.get("wave_id"),
        "status": status,
        "queue_file": rel(queue_file),
        "queue_sha256": sha256(queue_file),
        "partial_summary_file": rel(summary_json),
        "partial_summary_sha256": sha256(summary_json),
        "coverage_csv": rel(output_csv),
        "coverage_csv_sha256": sha256(output_csv),
        "expected_chunks": len(expected_ids),
        "harvested_expected_chunks": len(observed_set & expected_set),
        "missing_chunks": len(missing_ids),
        "unexpected_harvested_chunks": len(unexpected_ids),
        "duplicate_observed_chunks": len(duplicate_ids),
        "rows_observed": summary.get("rows_observed"),
        "chunk_status_counts": summary.get("chunk_status_counts", {}),
        "row_status_counts": summary.get("row_status_counts", {}),
        "totals": summary.get("totals", {}),
        "missing_chunk_ids": missing_ids,
        "unexpected_chunk_ids": unexpected_ids,
        "duplicate_chunk_ids": duplicate_ids,
        "promotion_status": "not_promoted",
        "promotion_blockers": [
            "Wave harvest is incomplete." if missing_ids else "Full wave harvest still needs merge validation.",
            "Per-stream and all-data merge validation have not been run.",
            "Reviewer promotion into the canonical data skim and final correction stack is still pending.",
        ],
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n")
    return audit


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--wave-id", default="wave_003")
    parser.add_argument("--queue-file", type=Path)
    parser.add_argument("--summary-json", type=Path)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-csv", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_dir = args.run_dir if args.run_dir.is_absolute() else WORKDIR / args.run_dir
    queue_file = resolve_run_path(
        run_dir,
        args.queue_file or Path("sidecars") / f"condor_{args.wave_id}_queue.txt",
    )
    summary_json = resolve_run_path(
        run_dir,
        args.summary_json or Path("sidecars") / f"{args.wave_id}_partial_summary.json",
    )
    output_json = resolve_run_path(
        run_dir,
        args.output_json or Path("sidecars") / f"{args.wave_id}_resume_audit.json",
    )
    output_csv = resolve_run_path(
        run_dir,
        args.output_csv or Path("sidecars") / f"{args.wave_id}_resume_audit.csv",
    )
    audit = build_audit(
        wave_id=args.wave_id,
        queue_file=queue_file,
        summary_json=summary_json,
        output_json=output_json,
        output_csv=output_csv,
    )
    print(json.dumps({k: audit[k] for k in (
        "wave_id",
        "status",
        "expected_chunks",
        "harvested_expected_chunks",
        "missing_chunks",
        "unexpected_harvested_chunks",
        "duplicate_observed_chunks",
        "partial_summary_sha256",
        "coverage_csv_sha256",
    )}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
