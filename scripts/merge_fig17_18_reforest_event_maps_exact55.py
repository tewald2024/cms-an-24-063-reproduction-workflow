#!/usr/bin/env python3
"""Merge the accepted Figure 017/018 ReForest exact39 map with the missing16 rescue."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"
RESCUE_DIR = RUN_DIR / "parallel_agents" / "reforest_rescue"

SEED_CSV = OUT_DIR / "figure017_018_data_d0_event_seed_with_lumi.csv"
EXACT39_CSV = RESCUE_DIR / "figure017_018_primary_reforest_event_file_map_rescue.csv"
MISSING16_CSV = RESCUE_DIR / "figure017_018_primary_reforest_event_file_map_missing16_route_hifwd4_8_20260619.csv"
MISSING16_SUMMARY_JSON = RESCUE_DIR / "figure017_018_primary_reforest_event_file_map_summary_missing16_route_hifwd4_8_20260619.json"
OUT_CSV = OUT_DIR / "figure017_018_primary_reforest_event_file_map_rescue_exact55.csv"
OUT_JSON = OUT_DIR / "figure017_018_primary_reforest_event_file_map_rescue_exact55_summary.json"


FIELDNAMES = [
    "run",
    "lumi",
    "event",
    "primary_dataset",
    "source_file",
    "xrootd_url",
    "track_tree",
    "track_entry",
    "dfinder_tree",
    "dfinder_same_entry_status",
    "dfinder_dsize",
    "matched_branch_names",
    "match_status",
    "duplicate_status",
    "source_entry",
    "lumi_lookup_status",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "figure_017_candidate_count",
    "figure_018_candidate_count",
    "figure_017_candidate_indices",
    "figure_018_candidate_indices",
    "min_hfemax_plus",
    "max_hfemax_plus",
    "min_mass",
    "max_mass",
    "min_d0_pt",
    "max_d0_pt",
    "min_d0_y",
    "max_d0_y",
    "event_map_component",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def event_key(row: dict[str, str]) -> tuple[int, int, int]:
    return int(row["run"]), int(row["lumi"]), int(row["event"])


def exact_rows(path: Path, component: str) -> list[dict[str, str]]:
    rows = []
    for row in read_csv(path):
        if row.get("match_status") != "exact_run_lumi_event_found":
            continue
        if row.get("duplicate_status") != "unique_exact_match":
            continue
        out = dict(row)
        out["event_map_component"] = component
        rows.append(out)
    return rows


def relpath(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def main() -> None:
    seeds = read_csv(SEED_CSV)
    seed_keys = {event_key(row) for row in seeds}
    rows = exact_rows(EXACT39_CSV, "accepted_exact39_rescue")
    rows.extend(exact_rows(MISSING16_CSV, "route_map_missing16_20260619"))
    rows = sorted(rows, key=lambda row: event_key(row))

    keys = [event_key(row) for row in rows]
    duplicate_keys = sorted(key for key, count in Counter(keys).items() if count > 1)
    missing_keys = sorted(seed_keys.difference(keys))
    extra_keys = sorted(set(keys).difference(seed_keys))
    bad_dfinder = [
        event_key(row)
        for row in rows
        if row.get("dfinder_tree") != "Dfinder/ntDkpi"
        or row.get("dfinder_same_entry_status") != "same_entry_event_id_agrees"
    ]
    if duplicate_keys or missing_keys or extra_keys or bad_dfinder or len(rows) != 55:
        raise SystemExit(
            json.dumps(
                {
                    "duplicate_keys": duplicate_keys,
                    "missing_keys": missing_keys,
                    "extra_keys": extra_keys,
                    "bad_dfinder_keys": bad_dfinder,
                    "row_count": len(rows),
                },
                indent=2,
            )
        )

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    with MISSING16_SUMMARY_JSON.open() as handle:
        missing16_summary = json.load(handle)
    component_counts = Counter(row["event_map_component"] for row in rows)
    primary_dataset_counts = Counter(row["primary_dataset"] for row in rows)
    summary = {
        "accepted_scope_requested": (
            "Merged 55-event exact ReForest event-file truth map for the Figure 017/018 "
            "real-data high-purity-track sidecar."
        ),
        "source_seed": relpath(SEED_CSV),
        "source_seed_sha256": sha256(SEED_CSV),
        "source_exact39_map": relpath(EXACT39_CSV),
        "source_exact39_map_sha256": sha256(EXACT39_CSV),
        "source_missing16_map": relpath(MISSING16_CSV),
        "source_missing16_map_sha256": sha256(MISSING16_CSV),
        "source_missing16_summary": relpath(MISSING16_SUMMARY_JSON),
        "source_missing16_summary_sha256": sha256(MISSING16_SUMMARY_JSON),
        "counts": {
            "seed_events": len(seed_keys),
            "event_map_rows": len(rows),
            "unique_exact_seed_events": len(set(keys)),
            "duplicate_exact_seed_events": len(duplicate_keys),
            "missing_seed_events": len(missing_keys),
            "extra_seed_events": len(extra_keys),
            "dfinder_same_entry_agreement_rows": len(rows) - len(bad_dfinder),
            "component_rows": dict(sorted(component_counts.items())),
            "primary_dataset_rows": dict(sorted(primary_dataset_counts.items())),
            "missing16_route_files_opened": missing16_summary["counts"]["files_opened"],
            "missing16_route_files_with_track_tree": missing16_summary["counts"]["files_with_track_tree"],
        },
        "required_branch_names": {
            "event_identity": ["nRun", "nLumi", "nEv"],
            "track_tree": "PbPbTracks/trackTree",
            "dfinder_cross_check": ["RunNo", "LumiNo", "EvtNo"],
        },
        "outputs": {
            "event_file_map_csv": relpath(OUT_CSV),
            "summary_json": relpath(OUT_JSON),
        },
        "limitations": [
            "This is an event-file truth map, not by itself a final Figure 017/018 data/MC comparison.",
            "Final plot readiness still requires matched MC histograms, pThat stitching, D0 pT/y reweighting, normalization, ratio uncertainties, and systematic uncertainties.",
        ],
    }
    with OUT_JSON.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
