#!/usr/bin/env python3
"""Merge sharded trigger-denominator sidecar aggregate outputs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]

COUNT_FIELDS = [
    "events",
    "hltValid",
    "anyHltAccept",
    "zeroBiasAccept",
    "zdcAccept",
    "jetAccept",
    "upcAccept",
    "lowPtAccept",
    "highPtAccept",
    "zdc1nOrAccept",
    "zdc1nXorAccept",
    "zdc1nAsymXorAccept",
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
    if not path.exists():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def i(row: dict[str, str], field: str) -> int:
    return int(float(row.get(field, "0") or 0))


def b(row: dict[str, str], field: str) -> bool:
    return str(row.get(field, "")).strip().lower() in {"1", "true", "yes"}


def add_counts(target: dict[str, int], row: dict[str, str]) -> None:
    for field in COUNT_FIELDS:
        target[field] += i(row, field)


def counter_row(source_id: str, counts: dict[str, int], extra: dict[str, Any] | None = None) -> dict[str, Any]:
    row = {"source_id": source_id, **(extra or {})}
    for field in COUNT_FIELDS:
        row[field] = counts.get(field, 0)
    return row


def merge(partial_dirs: list[Path]) -> dict[str, Any]:
    source_counts: dict[str, defaultdict[str, int]] = defaultdict(lambda: defaultdict(int))
    lumi_counts: dict[tuple[str, int, int], defaultdict[str, int]] = defaultdict(lambda: defaultdict(int))
    bin_counts: dict[tuple[str, int, int, float, float, float, float], defaultdict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    path_counts: dict[tuple[str, str], dict[str, Any]] = {}
    failed_rows: list[dict[str, str]] = []
    status_counts: Counter[str] = Counter()

    for partial_dir in partial_dirs:
        summary_path = partial_dir / "trigger_denominator_sidecar_aggregation_summary.json"
        if summary_path.exists():
            summary = json.loads(summary_path.read_text())
            status_counts.update({key: int(value) for key, value in summary.get("status_counts", {}).items()})

        for row in read_csv(partial_dir / "trigger_denominator_sidecar_source_summary.csv"):
            source_id = row["source_id"]
            source_counts[source_id]["files"] += i(row, "files")
            add_counts(source_counts[source_id], row)

        for row in read_csv(partial_dir / "trigger_denominator_sidecar_lumi_summary.csv"):
            key = (row["source_id"], i(row, "run"), i(row, "lumi"))
            add_counts(lumi_counts[key], row)

        for row in read_csv(partial_dir / "trigger_denominator_sidecar_leading_track_bins.csv"):
            key = (
                row["source_id"],
                i(row, "ptBin"),
                i(row, "etaBin"),
                float(row["ptLow"]),
                float(row["ptHigh"]),
                float(row["etaLow"]),
                float(row["etaHigh"]),
            )
            add_counts(bin_counts[key], row)

        for row in read_csv(partial_dir / "trigger_denominator_sidecar_trigger_path_counts.csv"):
            key = (row["source_id"], row["pathName"])
            target = path_counts.setdefault(
                key,
                {
                    "source_id": row["source_id"],
                    "pathName": row["pathName"],
                    "eventsSeen": 0,
                    "eventsAccepted": 0,
                    "containsZeroBias": False,
                    "containsZdc": False,
                    "containsJet": False,
                    "containsUpc": False,
                    "containsLowPt": False,
                    "containsHighPt": False,
                },
            )
            target["eventsSeen"] += i(row, "eventsSeen")
            target["eventsAccepted"] += i(row, "eventsAccepted")
            for flag in [
                "containsZeroBias",
                "containsZdc",
                "containsJet",
                "containsUpc",
                "containsLowPt",
                "containsHighPt",
            ]:
                target[flag] = target[flag] or b(row, flag)

        failed_rows.extend(read_csv(partial_dir / "trigger_denominator_sidecar_aggregation_failures.csv"))

    source_rows = [
        counter_row(source_id, counts, {"files": counts.get("files", 0)})
        for source_id, counts in sorted(source_counts.items())
    ]
    lumi_rows = [
        counter_row(source_id, counts, {"run": run, "lumi": lumi})
        for (source_id, run, lumi), counts in sorted(lumi_counts.items())
    ]
    bin_rows = [
        counter_row(
            source_id,
            counts,
            {
                "ptBin": pt_bin,
                "etaBin": eta_bin,
                "ptLow": pt_low,
                "ptHigh": pt_high,
                "etaLow": eta_low,
                "etaHigh": eta_high,
            },
        )
        for (source_id, pt_bin, eta_bin, pt_low, pt_high, eta_low, eta_high), counts in sorted(
            bin_counts.items()
        )
    ]
    path_rows = [dict(row) for _, row in sorted(path_counts.items())]
    return {
        "source_rows": source_rows,
        "lumi_rows": lumi_rows,
        "bin_rows": bin_rows,
        "path_rows": path_rows,
        "failed_rows": failed_rows,
        "status_counts": dict(sorted(status_counts.items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partials-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--manifest-csv", type=Path, default=None)
    args = parser.parse_args()

    partial_dirs = sorted(path for path in args.partials_dir.glob("shard_*") if path.is_dir())
    result = merge(partial_dirs)

    source_csv = args.out_dir / "trigger_denominator_sidecar_source_summary.csv"
    lumi_csv = args.out_dir / "trigger_denominator_sidecar_lumi_summary.csv"
    bins_csv = args.out_dir / "trigger_denominator_sidecar_leading_track_bins.csv"
    paths_csv = args.out_dir / "trigger_denominator_sidecar_trigger_path_counts.csv"
    failures_csv = args.out_dir / "trigger_denominator_sidecar_aggregation_failures.csv"

    write_csv(source_csv, result["source_rows"], ["source_id", "files", *COUNT_FIELDS])
    write_csv(lumi_csv, result["lumi_rows"], ["source_id", "run", "lumi", *COUNT_FIELDS])
    write_csv(
        bins_csv,
        result["bin_rows"],
        ["source_id", "ptBin", "etaBin", "ptLow", "ptHigh", "etaLow", "etaHigh", *COUNT_FIELDS],
    )
    write_csv(
        paths_csv,
        result["path_rows"],
        [
            "source_id",
            "pathName",
            "eventsSeen",
            "eventsAccepted",
            "containsZeroBias",
            "containsZdc",
            "containsJet",
            "containsUpc",
            "containsLowPt",
            "containsHighPt",
        ],
    )
    write_csv(failures_csv, result["failed_rows"], ["source_id", "output_index", "output_url", "error"])

    summary = {
        "accepted_scope_requested": "Merged sharded trigger-denominator sidecar aggregate maps.",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "promotion_status": (
            "trigger_denominator_sidecar_aggregated"
            if not result["failed_rows"]
            else "trigger_denominator_sidecar_aggregation_with_failures"
        ),
        "aggregation_mode": "sharded_then_merged",
        "partials_dir": rel(args.partials_dir),
        "partial_shards": len(partial_dirs),
        "manifest_csv": rel(args.manifest_csv) if args.manifest_csv else "",
        "manifest_csv_sha256": sha256(args.manifest_csv) if args.manifest_csv and args.manifest_csv.exists() else "",
        "input_rows_after_validation_filter": int(result["status_counts"].get("attempted", 0)),
        "limit": None,
        "status_counts": result["status_counts"],
        "source_rows": len(result["source_rows"]),
        "lumi_rows": len(result["lumi_rows"]),
        "leading_track_bin_rows": len(result["bin_rows"]),
        "trigger_path_rows": len(result["path_rows"]),
        "failed_rows": len(result["failed_rows"]),
        "outputs": {
            "source_summary_csv": rel(source_csv),
            "source_summary_csv_sha256": sha256(source_csv),
            "lumi_summary_csv": rel(lumi_csv),
            "lumi_summary_csv_sha256": sha256(lumi_csv),
            "leading_track_bins_csv": rel(bins_csv),
            "leading_track_bins_csv_sha256": sha256(bins_csv),
            "trigger_path_counts_csv": rel(paths_csv),
            "trigger_path_counts_csv_sha256": sha256(paths_csv),
            "failures_csv": rel(failures_csv),
            "failures_csv_sha256": sha256(failures_csv),
        },
        "next_action": (
            "Use the merged lumiSummary and leadingTrackBins maps to build the D0-binned "
            "trigger correction once luminosity, prescale, and accepted numerator convention are frozen."
        ),
    }
    summary_json = args.out_dir / "trigger_denominator_sidecar_aggregation_summary.json"
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
