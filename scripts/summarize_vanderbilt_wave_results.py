#!/usr/bin/env python3
"""Aggregate Vanderbilt data-canonical wave chunk summaries."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-20_data_canonical_campaign"
DEFAULT_OUTPUT = RUN_DIR / "sidecars" / "wave_000_summary.json"
TOTAL_KEYS = [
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


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def add_counter(target: dict[str, int], source: dict[str, int]) -> None:
    for key, value in source.items():
        target[key] += int(value)


def summarize(wave_id: str, summary_paths: list[Path], expected_chunks: int) -> dict[str, Any]:
    summaries = [load_json(path) for path in summary_paths]
    status_counts = Counter(str(item.get("status", "")) for item in summaries)
    row_status_counts = Counter()
    gate_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    missing_required_counts: dict[str, int] = defaultdict(int)
    missing_optional_counts: dict[str, int] = defaultdict(int)
    contract_by_bin: dict[str, int] = defaultdict(int)
    recommended_by_bin: dict[str, int] = defaultdict(int)
    totals: dict[str, int | float] = {key: 0 for key in TOTAL_KEYS}
    totals["elapsed_seconds"] = 0.0

    for summary in summaries:
        row_status_counts.update(summary.get("status_counts", {}))
        for gate, counts in summary.get("gate_counts", {}).items():
            for status, count in counts.items():
                gate_counts[gate][status] += int(count)
        add_counter(missing_required_counts, summary.get("missing_required_branch_counts", {}))
        add_counter(missing_optional_counts, summary.get("missing_optional_branch_counts", {}))
        add_counter(contract_by_bin, summary.get("contract_pass_by_bin", {}))
        add_counter(recommended_by_bin, summary.get("recommended_pass_by_bin", {}))
        chunk_totals = summary.get("totals", {})
        for key in TOTAL_KEYS:
            totals[key] = int(totals[key]) + int(chunk_totals.get(key, 0))
        totals["elapsed_seconds"] = round(
            float(totals["elapsed_seconds"]) + float(chunk_totals.get("elapsed_seconds", 0.0)),
            3,
        )

    rows_observed = int(sum(row_status_counts.values()))
    all_clean = (
        len(summaries) == expected_chunks
        and all(summary.get("status") == "chunk_fullrun_succeeded_not_promoted" for summary in summaries)
        and row_status_counts == Counter({"succeeded": expected_chunks * 10})
        and totals["event_identity_mismatches"] == 0
        and totals["output_vector_size_mismatches"] == 0
        and not missing_required_counts
    )

    return {
        "wave_id": wave_id,
        "status": "wave_succeeded_not_promoted" if all_clean else "wave_requires_review",
        "chunks_expected": expected_chunks,
        "chunks_observed": len(summaries),
        "rows_expected": expected_chunks * 10,
        "rows_observed": rows_observed,
        "chunk_status_counts": dict(sorted(status_counts.items())),
        "row_status_counts": dict(sorted(row_status_counts.items())),
        "all_source_output_gates_passed": all_clean,
        "gate_counts": {
            gate: dict(sorted(counts.items())) for gate, counts in sorted(gate_counts.items())
        },
        "totals": totals,
        "contract_pass_by_bin": dict(sorted(contract_by_bin.items())),
        "recommended_pass_by_bin": dict(sorted(recommended_by_bin.items())),
        "missing_required_branch_counts": dict(sorted(missing_required_counts.items())),
        "missing_optional_branch_counts": dict(sorted(missing_optional_counts.items())),
        "chunk_summaries": [
            {
                "chunk_id": summary.get("chunk_id"),
                "status": summary.get("status"),
                "rows": summary.get("rows"),
                "summary_path": rel(path),
                "summary_sha256": sha256(path),
                "input_jsonl": summary.get("input_jsonl"),
                "input_jsonl_sha256": summary.get("input_jsonl_sha256"),
            }
            for path, summary in sorted(zip(summary_paths, summaries), key=lambda item: item[1].get("chunk_id", ""))
        ],
        "promotion_status": "not_promoted",
        "promotion_blockers": [
            "Full 25544-file campaign has not completed.",
            "Per-stream and all-data merge validation have not been run.",
            "Missing event-quality branch equivalences still require reviewer sign-off.",
        ],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wave-id", default="wave_000")
    parser.add_argument("--expected-chunks", type=int, default=20)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("summary_json", nargs="+", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = summarize(args.wave_id, args.summary_json, args.expected_chunks)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {rel(args.output_json)}")


if __name__ == "__main__":
    main()
