#!/usr/bin/env python3
"""Build the Figure 017/018 D0-bin event seed list from the real-data candidate table."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"

SOURCE = OUT_DIR / "independent_d0_cut_candidate_table.csv"
CSV_OUT = OUT_DIR / "figure017_018_data_d0_event_seed.csv"
JSON_OUT = OUT_DIR / "figure017_018_data_d0_event_seed_summary.json"

D0_PT_LOW = 5.0
D0_PT_HIGH = 8.0
D0_Y_LOW = -1.0
D0_Y_HIGH = 0.0
FIGURE_THRESHOLDS = {
    "figure_017": 9.2,
    "figure_018": 15.0,
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def truth(row: dict[str, str], name: str) -> bool:
    return int(float(row[name])) == 1


def candidate_passes_base(row: dict[str, str]) -> bool:
    pt = float(row["pt"])
    y = float(row["y"])
    return (
        D0_PT_LOW <= pt < D0_PT_HIGH
        and D0_Y_LOW < y < D0_Y_HIGH
        and int(float(row["nvtx"])) <= 3
        and truth(row, "selected_vtx_filter")
        and truth(row, "csc_halo_filter")
        and truth(row, "cluster_compatibility_filter")
        and truth(row, "zdc_gamma_n")
        and truth(row, "is_l1_zdc_xor_jet8")
        and truth(row, "dpass_cut_nominal")
    )


def update_event(target: dict[str, object], row: dict[str, str], figure_id: str) -> None:
    pt = float(row["pt"])
    y = float(row["y"])
    mass = float(row["mass"])
    hf = float(row["hfemax_plus"])
    target[f"{figure_id}_candidate_count"] += 1
    target[f"{figure_id}_candidate_indices"].append(int(float(row["cand_index"])))
    target["min_hfemax_plus"] = min(target["min_hfemax_plus"], hf)
    target["max_hfemax_plus"] = max(target["max_hfemax_plus"], hf)
    target["min_mass"] = min(target["min_mass"], mass)
    target["max_mass"] = max(target["max_mass"], mass)
    target["min_d0_pt"] = min(target["min_d0_pt"], pt)
    target["max_d0_pt"] = max(target["max_d0_pt"], pt)
    target["min_d0_y"] = min(target["min_d0_y"], y)
    target["max_d0_y"] = max(target["max_d0_y"], y)


def main() -> None:
    events: dict[tuple[int, int], dict[str, object]] = {}
    candidate_rows_seen = 0
    candidate_rows_base = 0
    per_figure_candidate_rows = defaultdict(int)

    with SOURCE.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            candidate_rows_seen += 1
            if not candidate_passes_base(row):
                continue
            candidate_rows_base += 1
            key = (int(float(row["run"])), int(float(row["event"])))
            event = events.setdefault(
                key,
                {
                    "run": key[0],
                    "event": key[1],
                    "figure_017_candidate_count": 0,
                    "figure_018_candidate_count": 0,
                    "figure_017_candidate_indices": [],
                    "figure_018_candidate_indices": [],
                    "min_hfemax_plus": float("inf"),
                    "max_hfemax_plus": float("-inf"),
                    "min_mass": float("inf"),
                    "max_mass": float("-inf"),
                    "min_d0_pt": float("inf"),
                    "max_d0_pt": float("-inf"),
                    "min_d0_y": float("inf"),
                    "max_d0_y": float("-inf"),
                },
            )
            hf = float(row["hfemax_plus"])
            for figure_id, threshold in FIGURE_THRESHOLDS.items():
                if hf < threshold:
                    per_figure_candidate_rows[figure_id] += 1
                    update_event(event, row, figure_id)

    rows = []
    for event in events.values():
        if event["figure_017_candidate_count"] == 0 and event["figure_018_candidate_count"] == 0:
            continue
        rows.append(
            {
                "run": event["run"],
                "event": event["event"],
                "passes_figure_017_hf9p2": int(event["figure_017_candidate_count"] > 0),
                "passes_figure_018_hf15": int(event["figure_018_candidate_count"] > 0),
                "figure_017_candidate_count": event["figure_017_candidate_count"],
                "figure_018_candidate_count": event["figure_018_candidate_count"],
                "figure_017_candidate_indices": ";".join(map(str, event["figure_017_candidate_indices"])),
                "figure_018_candidate_indices": ";".join(map(str, event["figure_018_candidate_indices"])),
                "min_hfemax_plus": event["min_hfemax_plus"],
                "max_hfemax_plus": event["max_hfemax_plus"],
                "min_mass": event["min_mass"],
                "max_mass": event["max_mass"],
                "min_d0_pt": event["min_d0_pt"],
                "max_d0_pt": event["max_d0_pt"],
                "min_d0_y": event["min_d0_y"],
                "max_d0_y": event["max_d0_y"],
            }
        )
    rows.sort(key=lambda item: (item["run"], item["event"]))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "run",
        "event",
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
    ]
    with CSV_OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "accepted_scope_requested": "Figure 017/018 real-data D0-bin event seed list for MINIAOD join preflight only",
        "source": str(SOURCE.relative_to(WORKDIR)),
        "source_sha256": sha256(SOURCE),
        "selection": {
            "d0_pt_GeV": [D0_PT_LOW, D0_PT_HIGH],
            "d0_y": [D0_Y_LOW, D0_Y_HIGH],
            "event_quality": [
                "selected_vtx_filter == 1",
                "csc_halo_filter == 1",
                "cluster_compatibility_filter == 1",
                "nvtx <= 3",
                "zdc_gamma_n == 1",
                "is_l1_zdc_xor_jet8 == 1",
            ],
            "candidate": ["dpass_cut_nominal == 1"],
            "figure_017": "hfemax_plus < 9.2",
            "figure_018": "hfemax_plus < 15.0",
        },
        "counts": {
            "candidate_rows_seen": candidate_rows_seen,
            "candidate_rows_after_base_selection": candidate_rows_base,
            "figure_017_candidate_rows": per_figure_candidate_rows["figure_017"],
            "figure_018_candidate_rows": per_figure_candidate_rows["figure_018"],
            "figure_017_unique_events": sum(1 for row in rows if row["passes_figure_017_hf9p2"]),
            "figure_018_unique_events": sum(1 for row in rows if row["passes_figure_018_hf15"]),
            "union_unique_events": len(rows),
        },
        "outputs": {
            "csv": str(CSV_OUT.relative_to(WORKDIR)),
        },
        "limitations": [
            "real-data event seed list only",
            "run/event join keys are not yet matched to MINIAOD lumi/source-file entries",
            "no charged-hadron pT/eta spectra are filled",
            "no MC sample, pThat stitching, D0 pT/y reweighting, normalization, or ratio uncertainty is included",
            "not a plot-ready Figure 017 or Figure 018 input",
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
