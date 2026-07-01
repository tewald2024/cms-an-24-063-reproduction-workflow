#!/usr/bin/env python3
"""Summarize Vanderbilt data-canonical chunk JSONL results."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = (
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-20_data_canonical_campaign"
    / "sidecars"
    / "chunk_00000_fullrun.jsonl"
)
DEFAULT_OUTPUT = DEFAULT_INPUT.with_name("chunk_00000_fullrun_summary.json")

GATE_FIELDS = [
    "open_status",
    "entry_consistency_gate",
    "event_identity_gate",
    "output_open_status",
    "output_entry_gate",
    "output_candidate_gate",
    "output_vector_size_gate",
]
PASS_GATE_VALUES = {
    "open_status": "opened",
    "entry_consistency_gate": "passed",
    "event_identity_gate": "passed",
    "output_open_status": "opened",
    "output_entry_gate": "passed",
    "output_candidate_gate": "passed",
    "output_vector_size_gate": "passed",
}
TOTAL_FIELDS = [
    "input_entries",
    "output_tree_entries",
    "input_candidate_sum",
    "output_candidate_sum",
    "mass_window_candidate_sum",
    "derived_track_quality_sum",
    "derived_contract_pass_sum",
    "derived_recommended_pass_sum",
    "output_bytes",
    "event_identity_mismatches",
    "output_vector_size_mismatches",
]
FLOAT_TOTAL_FIELDS = ["elapsed_seconds"]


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


def read_rows(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open() as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_number}: invalid JSONL row: {exc}") from exc
    return rows


def sum_nested(rows: list[dict[str, Any]], field: str) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for row in rows:
        for key, value in row.get(field, {}).items():
            totals[key] += int(value)
    return dict(sorted(totals.items()))


def summarize(input_path: Path, chunk_id: str, expected_rows: int) -> dict[str, Any]:
    rows = read_rows(input_path)
    status_counts = Counter(str(row.get("status", "")) for row in rows)
    gate_counts = {
        field: dict(sorted(Counter(str(row.get(field, "")) for row in rows).items()))
        for field in GATE_FIELDS
    }
    all_gates_passed = all(
        row.get("status") == "succeeded"
        and all(row.get(field) == expected for field, expected in PASS_GATE_VALUES.items())
        and int(row.get("event_identity_mismatches", 0)) == 0
        and int(row.get("output_vector_size_mismatches", 0)) == 0
        and not row.get("missing_required_branches")
        for row in rows
    )

    missing_required = Counter()
    missing_optional = Counter()
    for row in rows:
        missing_required.update(row.get("missing_required_branches", []))
        missing_optional.update(row.get("missing_optional_branches", []))

    totals: dict[str, int | float] = {
        field: sum(int(row.get(field, 0)) for row in rows) for field in TOTAL_FIELDS
    }
    for field in FLOAT_TOTAL_FIELDS:
        totals[field] = round(sum(float(row.get(field, 0.0)) for row in rows), 3)

    global_indices = [
        int(row["global_index"]) for row in rows if row.get("global_index") is not None
    ]
    output_hashes = [
        {
            "job_id": row.get("job_id"),
            "output_path": row.get("output_path"),
            "output_sha256": row.get("output_sha256"),
            "output_bytes": row.get("output_bytes"),
        }
        for row in rows
    ]

    if expected_rows > 0 and len(rows) < expected_rows:
        status = "chunk_fullrun_incomplete"
    elif all_gates_passed:
        status = "chunk_fullrun_succeeded_not_promoted"
    else:
        status = "chunk_fullrun_requires_review"

    return {
        "chunk_id": chunk_id,
        "status": status,
        "input_jsonl": rel(input_path),
        "input_jsonl_sha256": sha256(input_path),
        "rows": len(rows),
        "expected_rows": expected_rows if expected_rows > 0 else None,
        "status_counts": dict(sorted(status_counts.items())),
        "all_source_output_gates_passed": all_gates_passed,
        "gate_counts": gate_counts,
        "global_index_range": {
            "min": min(global_indices) if global_indices else None,
            "max": max(global_indices) if global_indices else None,
        },
        "hi_forward_counts": dict(
            sorted(Counter(str(row.get("hi_forward", "")) for row in rows).items())
        ),
        "totals": totals,
        "contract_pass_by_bin": sum_nested(rows, "contract_pass_by_bin"),
        "recommended_pass_by_bin": sum_nested(rows, "recommended_pass_by_bin"),
        "missing_required_branch_counts": dict(sorted(missing_required.items())),
        "missing_optional_branch_counts": dict(sorted(missing_optional.items())),
        "output_hashes": output_hashes,
        "promotion_status": "not_promoted",
        "promotion_blockers": [
            "Full 25544-file campaign has not been submitted or completed.",
            "Per-stream and all-data merge validation have not been run.",
            "Missing event-quality branch equivalences still require reviewer sign-off.",
        ],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-jsonl", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--chunk-id", default="chunk_00000")
    parser.add_argument("--expected-rows", type=int, default=0)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = summarize(args.input_jsonl, args.chunk_id, args.expected_rows)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {rel(args.output_json)}")


if __name__ == "__main__":
    main()
