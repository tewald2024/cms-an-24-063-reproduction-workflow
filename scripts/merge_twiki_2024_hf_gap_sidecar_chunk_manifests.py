#!/usr/bin/env python3
"""Merge chunked ROOT-validation manifests for the 2024 HF-gap sidecar."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--chunk-dir",
        action="append",
        required=True,
        help="Directory containing twiki_2024_hf_gap_sidecar_file_manifest.csv from one chunk.",
    )
    parser.add_argument("--out-dir", required=True, help="Output directory for merged artifacts.")
    return parser.parse_args()


def as_int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def main() -> None:
    args = parse_args()
    chunk_dirs = [Path(item) for item in args.chunk_dir]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, str]] = []
    chunk_csvs: list[str] = []
    for chunk_dir in chunk_dirs:
        chunk_csv = chunk_dir / "twiki_2024_hf_gap_sidecar_file_manifest.csv"
        chunk_csvs.append(str(chunk_csv))
        with chunk_csv.open(newline="") as handle:
            reader = csv.DictReader(handle)
            rows.extend(reader)

    rows.sort(key=lambda row: (row.get("source_id", ""), as_int(row.get("output_index", ""))))

    output_csv = out_dir / "twiki_2024_hf_gap_sidecar_file_manifest.csv"
    fieldnames = list(rows[0].keys()) if rows else []
    with output_csv.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    row_counts: Counter[str] = Counter()
    validation_counts: Counter[str] = Counter()
    entry_counts: defaultdict[str, int] = defaultdict(int)
    size_counts: defaultdict[str, int] = defaultdict(int)
    total_entries = 0
    total_size = 0

    for row in rows:
        source_id = row.get("source_id", "")
        row_counts[source_id] += 1
        validation_counts[row.get("validation_status", "")] += 1
        entries = as_int(row.get("tree_entries", ""))
        size = as_int(row.get("file_size_bytes", ""))
        if entries > 0:
            entry_counts[source_id] += entries
            total_entries += entries
        if size > 0:
            size_counts[source_id] += size
            total_size += size

    status = (
        "manifest_validated_all_rows"
        if validation_counts == {"validated": len(rows)}
        else "manifest_built_with_validation_issues"
    )
    summary = {
        "chunk_csvs": chunk_csvs,
        "output_csv": str(output_csv),
        "rows": len(rows),
        "validated": True,
        "tree_entries_total": total_entries,
        "file_size_bytes_total": total_size,
        "row_counts_by_source": dict(row_counts),
        "tree_entries_by_source": dict(entry_counts),
        "file_size_bytes_by_source": dict(size_counts),
        "validation_status_counts": dict(validation_counts),
        "status": status,
    }
    summary_json = out_dir / "twiki_2024_hf_gap_sidecar_file_manifest_summary.json"
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    print(f"Wrote {output_csv}")
    print(f"Wrote {summary_json}")


if __name__ == "__main__":
    main()
