#!/usr/bin/env python3
"""Build a ReForest-primary targeted MINIAOD map for Figure 017/018.

For the historical exact39 selected seed-event set, the ReForest source records
the HIForward primary dataset that contains the event. This script joins that
primary-dataset label to the exhaustive MINIAOD run-lumi DAS map, yielding a much
smaller exact-event scan target than the full 834-file candidate surface.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"

EXHAUSTIVE_MAP = DERIVED_DIR / "figure017_018_data_miniaod_file_map_exhaustive.csv"
REFOREST_EVENTS = DERIVED_DIR / "figure017_018_reforest_track_event_summary_rescue_exact39.csv"
CSV_OUT = DERIVED_DIR / "figure017_018_data_miniaod_file_map_reforest_primary_exact39.csv"
JSON_OUT = DERIVED_DIR / "figure017_018_data_miniaod_file_map_reforest_primary_exact39_summary.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def event_key(row: dict[str, str]) -> tuple[str, str, str]:
    return (row["run"], row["lumi"], row["event"])


def main() -> None:
    exhaustive_rows = read_csv(EXHAUSTIVE_MAP)
    reforest_rows = [
        row for row in read_csv(REFOREST_EVENTS) if row["processing_status"] == "processed"
    ]
    by_key_dataset: dict[tuple[str, str, str, str], list[dict[str, str]]] = {}
    for row in exhaustive_rows:
        key = (row["run"], row["lumi"], row["event"], row["dataset"].split("/")[1])
        by_key_dataset.setdefault(key, []).append(row)

    rows: list[dict[str, str]] = []
    missing: list[dict[str, str]] = []
    for event in reforest_rows:
        key = event_key(event)
        primary_dataset = event["primary_dataset"]
        candidates = by_key_dataset.get((*key, primary_dataset), [])
        if not candidates:
            missing.append(event)
            continue
        for candidate in candidates:
            rows.append(candidate)

    fieldnames = [
        "run",
        "lumi",
        "event",
        "passes_figure_017_hf9p2",
        "passes_figure_018_hf15",
        "dataset",
        "file",
        "query_status",
        "query_returncode",
        "query_stderr",
    ]
    with CSV_OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    unique_seed_keys = {event_key(row) for row in rows}
    unique_files = sorted({row["file"] for row in rows})
    dataset_counts = Counter(row["dataset"] for row in rows)
    summary = {
        "accepted_scope_requested": (
            "Historical exact39 ReForest-primary targeted MINIAOD run-lumi map; "
            "preflight for exact-event packed-candidate rescue scan only"
        ),
        "source_exhaustive_map": str(EXHAUSTIVE_MAP.relative_to(WORKDIR)),
        "source_exhaustive_map_sha256": sha256(EXHAUSTIVE_MAP),
        "source_reforest_events": str(REFOREST_EVENTS.relative_to(WORKDIR)),
        "source_reforest_events_sha256": sha256(REFOREST_EVENTS),
        "join_rule": "match seed run/lumi/event and ReForest primary_dataset to exhaustive DAS dataset",
        "counts": {
            "reforest_processed_seed_events": len(reforest_rows),
            "targeted_output_rows": len(rows),
            "targeted_seed_events": len(unique_seed_keys),
            "targeted_unique_miniaod_files": len(unique_files),
            "missing_reforest_primary_dataset_rows": len(missing),
            "datasets_with_targets": len(dataset_counts),
        },
        "dataset_output_rows": dict(sorted(dataset_counts.items())),
        "missing_reforest_primary_dataset_events": [
            {"run": row["run"], "lumi": row["lumi"], "event": row["event"], "primary_dataset": row["primary_dataset"]}
            for row in missing
        ],
        "unique_miniaod_files": unique_files,
        "outputs": {"csv": str(CSV_OUT.relative_to(WORKDIR))},
        "limitations": [
            "covers only the historical exact39 seed events used by the packed-candidate rescue",
            "DAS map remains run-lumi based until FWLite exact-event scan succeeds",
            "superseded for track-array coverage by the exact55 ReForest route-map rescue",
            "not a final charged-track data/MC comparison",
        ],
    }
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    summary["outputs"]["json"] = str(JSON_OUT.relative_to(WORKDIR))
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
