#!/usr/bin/env python3
"""Split a trigger-denominator sidecar manifest into aggregation shards."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]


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


def read_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def write_rows(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-csv", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--rows-per-shard", type=int, default=500)
    args = parser.parse_args()

    if args.rows_per_shard <= 0:
        raise ValueError("--rows-per-shard must be positive")

    fieldnames, rows = read_rows(args.manifest_csv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    shard_paths: list[Path] = []
    shard_count = math.ceil(len(rows) / args.rows_per_shard) if rows else 0
    for shard_index in range(shard_count):
        start = shard_index * args.rows_per_shard
        stop = min(start + args.rows_per_shard, len(rows))
        shard_path = args.out_dir / f"trigger_denominator_sidecar_manifest_shard_{shard_index:04d}.csv"
        write_rows(shard_path, fieldnames, rows[start:stop])
        shard_paths.append(shard_path)

    summary = {
        "accepted_scope_requested": "Trigger-denominator sidecar manifest split for parallel aggregation.",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_csv": rel(args.manifest_csv),
        "manifest_csv_sha256": sha256(args.manifest_csv),
        "out_dir": rel(args.out_dir),
        "rows": len(rows),
        "rows_per_shard": args.rows_per_shard,
        "shards": len(shard_paths),
        "shard_csvs": [rel(path) for path in shard_paths],
    }
    summary_path = args.out_dir / "trigger_denominator_sidecar_manifest_shards_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
