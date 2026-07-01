#!/usr/bin/env python3
"""Audit Vanderbilt data-canonical skim completion against the planned manifest."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-20_data_canonical_campaign"
DEFAULT_EXISTING_ROOTS = WORKDIR / "output" / "analysis_note" / "vanderbilt_canonical_existing_roots_20260624.txt"
DEFAULT_OUTPUT_DIR = WORKDIR / "output" / "analysis_note"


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


def read_csv_dicts(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_existing_roots(path: Path) -> tuple[list[str], Counter[str]]:
    roots: list[str] = []
    with path.open() as handle:
        for line in handle:
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                roots.append(stripped)
    return roots, Counter(roots)


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def chunk_id_from_result_jsonl(result_jsonl: str) -> str:
    return Path(result_jsonl).stem


def build_audit(
    *,
    run_dir: Path,
    existing_roots_path: Path,
    output_dir: Path,
    tag: str,
) -> dict[str, Any]:
    per_file_manifest = run_dir / "per_file_job_manifest.csv"
    chunk_manifest = run_dir / "sidecars" / "chunk_manifest.csv"
    expected_rows = read_csv_dicts(per_file_manifest)
    chunk_rows = read_csv_dicts(chunk_manifest)
    existing_roots, existing_counts = read_existing_roots(existing_roots_path)

    expected_paths = [row["output_path"] for row in expected_rows]
    expected_path_set = set(expected_paths)
    existing_path_set = set(existing_roots)
    observed_expected = expected_path_set & existing_path_set
    unexpected_paths = sorted(existing_path_set - expected_path_set)
    duplicate_paths = sorted(path for path, count in existing_counts.items() if count > 1)

    chunk_lookup = {row["chunk_id"]: row for row in chunk_rows}
    expected_by_chunk: dict[str, int] = {}
    for row in chunk_rows:
        expected_by_chunk[row["chunk_id"]] = int(row["jobs"])

    completion_rows: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []
    stream_counts: dict[str, Counter[str]] = defaultdict(Counter)
    chunk_counts: dict[str, Counter[str]] = defaultdict(Counter)

    for row in expected_rows:
        output_path = row["output_path"]
        observed = output_path in observed_expected
        status = "observed" if observed else "missing"
        chunk_id = chunk_id_from_result_jsonl(row["result_jsonl"])
        chunk_row = chunk_lookup.get(chunk_id, {})
        audit_row = {
            "global_index": row["global_index"],
            "job_id": row["job_id"],
            "hi_forward": row["hi_forward"],
            "hi_forward_file_index": row["hi_forward_file_index"],
            "chunk_id": chunk_id,
            "chunk_index": chunk_row.get("chunk_index", ""),
            "output_status": status,
            "output_path": output_path,
            "source_path": row["source_path"],
            "result_jsonl": row["result_jsonl"],
        }
        completion_rows.append(audit_row)
        stream_counts[row["hi_forward"]]["expected"] += 1
        stream_counts[row["hi_forward"]][status] += 1
        chunk_counts[chunk_id]["expected"] += 1
        chunk_counts[chunk_id][status] += 1
        if not observed:
            missing_rows.append(audit_row)

    chunk_audit_rows: list[dict[str, Any]] = []
    missing_chunk_rows: list[dict[str, Any]] = []
    for row in chunk_rows:
        chunk_id = row["chunk_id"]
        counts = chunk_counts[chunk_id]
        observed = counts["observed"]
        missing = counts["missing"]
        expected = int(row["jobs"])
        status = "complete" if missing == 0 and observed == expected else "incomplete"
        chunk_audit_row = {
            "chunk_id": chunk_id,
            "chunk_index": row["chunk_index"],
            "chunk_csv": row["chunk_csv"],
            "first_global_index": row["first_global_index"],
            "last_global_index": row["last_global_index"],
            "expected_outputs": expected,
            "observed_outputs": observed,
            "missing_outputs": missing,
            "chunk_status": status,
            "result_jsonl": row["result_jsonl"],
        }
        chunk_audit_rows.append(chunk_audit_row)
        if status != "complete":
            missing_chunk_rows.append(chunk_audit_row)

    stream_audit_rows: list[dict[str, Any]] = []
    for stream in sorted(stream_counts, key=lambda item: int(item.removeprefix("HIForward"))):
        counts = stream_counts[stream]
        expected = counts["expected"]
        observed = counts["observed"]
        missing = counts["missing"]
        stream_audit_rows.append(
            {
                "hi_forward": stream,
                "expected_outputs": expected,
                "observed_outputs": observed,
                "missing_outputs": missing,
                "coverage_fraction": observed / expected if expected else 0.0,
            }
        )

    prefix = output_dir / f"vanderbilt_canonical_skim_{tag}"
    completion_csv = prefix.with_name(prefix.name + "_completion_audit.csv")
    missing_outputs_csv = prefix.with_name(prefix.name + "_missing_outputs.csv")
    chunk_audit_csv = prefix.with_name(prefix.name + "_chunk_audit.csv")
    stream_audit_csv = prefix.with_name(prefix.name + "_stream_audit.csv")
    missing_chunks_txt = prefix.with_name(prefix.name + "_missing_chunks.txt")
    missing_condor_queue = prefix.with_name(prefix.name + "_missing_condor_queue.txt")
    final_manifest = prefix.with_name(prefix.name + "_final_root_manifest.txt")
    summary_json = prefix.with_name(prefix.name + "_summary.json")

    write_csv(
        completion_csv,
        completion_rows,
        [
            "global_index",
            "job_id",
            "hi_forward",
            "hi_forward_file_index",
            "chunk_id",
            "chunk_index",
            "output_status",
            "output_path",
            "source_path",
            "result_jsonl",
        ],
    )
    write_csv(
        missing_outputs_csv,
        missing_rows,
        [
            "global_index",
            "job_id",
            "hi_forward",
            "hi_forward_file_index",
            "chunk_id",
            "chunk_index",
            "output_status",
            "output_path",
            "source_path",
            "result_jsonl",
        ],
    )
    write_csv(
        chunk_audit_csv,
        chunk_audit_rows,
        [
            "chunk_id",
            "chunk_index",
            "chunk_csv",
            "first_global_index",
            "last_global_index",
            "expected_outputs",
            "observed_outputs",
            "missing_outputs",
            "chunk_status",
            "result_jsonl",
        ],
    )
    write_csv(
        stream_audit_csv,
        stream_audit_rows,
        ["hi_forward", "expected_outputs", "observed_outputs", "missing_outputs", "coverage_fraction"],
    )
    missing_chunks_txt.write_text(
        "".join(f"{row['chunk_id']}\n" for row in missing_chunk_rows)
    )
    missing_condor_queue.write_text(
        "".join(f"{row['chunk_id']},{row['chunk_csv']}\n" for row in missing_chunk_rows)
    )

    missing_outputs = len(missing_rows)
    missing_chunks = len(missing_chunk_rows)
    complete = missing_outputs == 0
    review_needed = bool(unexpected_paths or duplicate_paths)
    if complete and not review_needed:
        status = "complete_final_manifest_ready"
        final_manifest.write_text("".join(f"{path}\n" for path in expected_paths))
        final_manifest_info: dict[str, Any] = {
            "path": rel(final_manifest),
            "sha256": sha256(final_manifest),
            "root_files": len(expected_paths),
        }
    elif complete:
        status = "complete_with_manifest_review_needed"
        final_manifest_info = {
            "path": None,
            "reason_not_written": "duplicate_or_unexpected_existing_root_paths",
        }
    else:
        status = "partial_resume_required"
        final_manifest_info = {
            "path": None,
            "reason_not_written": "missing_expected_root_outputs",
        }

    summary = {
        "status": status,
        "promotion_status": "promotable_to_final_manifest" if status == "complete_final_manifest_ready" else "not_promoted",
        "run_dir": rel(run_dir),
        "per_file_manifest": rel(per_file_manifest),
        "per_file_manifest_sha256": sha256(per_file_manifest),
        "chunk_manifest": rel(chunk_manifest),
        "chunk_manifest_sha256": sha256(chunk_manifest),
        "existing_roots_manifest": rel(existing_roots_path),
        "existing_roots_manifest_sha256": sha256(existing_roots_path),
        "expected_root_files": len(expected_paths),
        "existing_root_lines": len(existing_roots),
        "observed_expected_root_files": len(observed_expected),
        "missing_root_files": missing_outputs,
        "expected_chunks": len(chunk_rows),
        "complete_chunks": len(chunk_rows) - missing_chunks,
        "missing_or_partial_chunks": missing_chunks,
        "unexpected_root_paths": len(unexpected_paths),
        "duplicate_root_paths": len(duplicate_paths),
        "coverage_fraction": len(observed_expected) / len(expected_paths) if expected_paths else 0.0,
        "outputs": {
            "completion_csv": rel(completion_csv),
            "completion_csv_sha256": sha256(completion_csv),
            "missing_outputs_csv": rel(missing_outputs_csv),
            "missing_outputs_csv_sha256": sha256(missing_outputs_csv),
            "chunk_audit_csv": rel(chunk_audit_csv),
            "chunk_audit_csv_sha256": sha256(chunk_audit_csv),
            "stream_audit_csv": rel(stream_audit_csv),
            "stream_audit_csv_sha256": sha256(stream_audit_csv),
            "missing_chunks_txt": rel(missing_chunks_txt),
            "missing_chunks_txt_sha256": sha256(missing_chunks_txt),
            "missing_condor_queue": rel(missing_condor_queue),
            "missing_condor_queue_sha256": sha256(missing_condor_queue),
            "final_root_manifest": final_manifest_info,
        },
        "by_stream": stream_audit_rows,
        "first_missing_outputs": [
            {
                "global_index": row["global_index"],
                "job_id": row["job_id"],
                "hi_forward": row["hi_forward"],
                "chunk_id": row["chunk_id"],
                "output_path": row["output_path"],
            }
            for row in missing_rows[:20]
        ],
        "first_missing_chunks": [
            {
                "chunk_id": row["chunk_id"],
                "chunk_index": row["chunk_index"],
                "missing_outputs": row["missing_outputs"],
            }
            for row in missing_chunk_rows[:20]
        ],
        "first_unexpected_root_paths": unexpected_paths[:20],
        "duplicate_root_paths": duplicate_paths[:20],
        "promotion_blockers": []
        if status == "complete_final_manifest_ready"
        else [
            "Missing expected skim ROOT outputs." if missing_outputs else "No expected skim outputs are missing.",
            "Unexpected ROOT paths found in existing manifest." if unexpected_paths else "No unexpected ROOT paths found.",
            "Duplicate ROOT paths found in existing manifest." if duplicate_paths else "No duplicate ROOT paths found.",
            "Final canonical ROOT manifest is only written after the exact expected output set is complete and clean.",
        ],
    }

    summary["outputs"]["summary_json"] = rel(summary_json)
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--existing-roots", type=Path, default=DEFAULT_EXISTING_ROOTS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--tag", default="20260624")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_dir = args.run_dir if args.run_dir.is_absolute() else WORKDIR / args.run_dir
    existing_roots = args.existing_roots if args.existing_roots.is_absolute() else WORKDIR / args.existing_roots
    output_dir = args.output_dir if args.output_dir.is_absolute() else WORKDIR / args.output_dir
    summary = build_audit(
        run_dir=run_dir,
        existing_roots_path=existing_roots,
        output_dir=output_dir,
        tag=args.tag,
    )
    print(
        json.dumps(
            {
                "status": summary["status"],
                "expected_root_files": summary["expected_root_files"],
                "observed_expected_root_files": summary["observed_expected_root_files"],
                "missing_root_files": summary["missing_root_files"],
                "missing_or_partial_chunks": summary["missing_or_partial_chunks"],
                "coverage_fraction": summary["coverage_fraction"],
                "summary_json": summary["outputs"]["summary_json"],
                "missing_condor_queue": summary["outputs"]["missing_condor_queue"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
