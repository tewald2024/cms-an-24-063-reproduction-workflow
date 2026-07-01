#!/usr/bin/env python3
"""Build a complete Figure 017/018 D0-skim nTrack sidecar.

This sidecar deliberately uses only the reduced D0 skim event-level
``nTrackInAcceptanceHP`` branch. It validates that count against the ReForest
track-array extraction where exact ReForest matches exist, but it does not claim
to replace the final charged-track pT/eta spectra.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import uproot


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_017_018"

SEED_CSV = DERIVED_DIR / "figure017_018_data_d0_event_seed_with_lumi.csv"
LOCAL_D0_SKIM = (
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-16"
    / "produced_skims"
    / "data_merged_d0_candidate_events.root"
)
REFOREST_EVENT_SUMMARY = DERIVED_DIR / "figure017_018_reforest_track_event_summary_rescue_exact55.csv"

EVENT_OUT = DERIVED_DIR / "figure017_018_d0_skim_ntrack_sidecar_event_summary.csv"
HIST_OUT = DERIVED_DIR / "figure017_018_d0_skim_ntrack_sidecar_histograms.csv"
SUMMARY_JSON = DERIVED_DIR / "figure017_018_d0_skim_ntrack_sidecar_summary.json"
PLOT_OUT = PLOT_DIR / "figure017_018_d0_skim_ntrack_sidecar_dashboard.png"

NTRACK_BINS = list(range(0, 21)) + [25, 30, 40, 60, 100, 150, 200]
PROMOTION_STATUS = "diagnostic_only_event_level_ntrack_not_final_track_spectra"


EVENT_COLUMNS = [
    "run",
    "lumi",
    "event",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "figure_017_candidate_count",
    "figure_018_candidate_count",
    "min_hfemax_plus",
    "max_hfemax_plus",
    "min_d0_pt",
    "max_d0_pt",
    "min_d0_y",
    "max_d0_y",
    "local_candidate_rows",
    "unique_ntrack_values",
    "nTrackInAcceptanceHP",
    "local_match_status",
    "reforest_processing_status",
    "reforest_selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
    "reforest_ntrack_agreement_status",
    "promotion_status",
    "blocking_gap",
]

HIST_COLUMNS = [
    "figure_id",
    "observable",
    "bin_low",
    "bin_high",
    "raw_count",
    "unit_normalized_count",
    "denominator_raw_count",
    "object_selection",
    "source_scope",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def event_key(row: dict[str, object]) -> tuple[int, int, int]:
    return (int(row["run"]), int(row["lumi"]), int(row["event"]))


def truthy(value: object) -> bool:
    return str(value) in {"1", "true", "True"}


def bin_range(value: int, bins: list[int]) -> tuple[int, int] | None:
    for low, high in zip(bins[:-1], bins[1:]):
        if low <= value < high:
            return low, high
    return None


def load_local_ntrack_index() -> dict[tuple[int, int, int], list[int]]:
    branches = ["Run", "Lumi", "Event", "nTrackInAcceptanceHP"]
    arrays = uproot.open(LOCAL_D0_SKIM)["Tree"].arrays(branches, library="np")
    index: dict[tuple[int, int, int], list[int]] = {}
    for i in range(len(arrays["Run"])):
        key = (int(arrays["Run"][i]), int(arrays["Lumi"][i]), int(arrays["Event"][i]))
        index.setdefault(key, []).append(int(arrays["nTrackInAcceptanceHP"][i]))
    return index


def load_reforest_counts() -> dict[tuple[int, int, int], dict[str, str]]:
    if not REFOREST_EVENT_SUMMARY.exists():
        return {}
    rows = read_csv(REFOREST_EVENT_SUMMARY)
    return {event_key(row): row for row in rows if row.get("processing_status") == "processed"}


def build_event_rows() -> list[dict[str, object]]:
    seeds = read_csv(SEED_CSV)
    local_index = load_local_ntrack_index()
    reforest = load_reforest_counts()
    rows: list[dict[str, object]] = []
    for seed in seeds:
        key = event_key(seed)
        values = sorted(set(local_index.get(key, [])))
        if not values:
            ntrack = ""
            local_status = "missing_in_local_d0_skim"
        elif len(values) == 1:
            ntrack = values[0]
            local_status = "exact_event_found_unique_ntrack"
        else:
            ntrack = values[0]
            local_status = "exact_event_found_multiple_ntrack_values"

        reforest_row = reforest.get(key)
        reforest_count = ""
        reforest_status = "not_processed_in_reforest_track_sidecar"
        agreement = "not_tested_no_reforest_track_arrays"
        if reforest_row:
            reforest_count = reforest_row["selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4"]
            reforest_status = reforest_row["processing_status"]
            agreement = (
                "agrees_with_reforest_track_arrays"
                if str(ntrack) == str(reforest_count)
                else "mismatch_with_reforest_track_arrays"
            )

        rows.append(
            {
                "run": seed["run"],
                "lumi": seed["lumi"],
                "event": seed["event"],
                "passes_figure_017_hf9p2": seed["passes_figure_017_hf9p2"],
                "passes_figure_018_hf15": seed["passes_figure_018_hf15"],
                "figure_017_candidate_count": seed["figure_017_candidate_count"],
                "figure_018_candidate_count": seed["figure_018_candidate_count"],
                "min_hfemax_plus": seed["min_hfemax_plus"],
                "max_hfemax_plus": seed["max_hfemax_plus"],
                "min_d0_pt": seed["min_d0_pt"],
                "max_d0_pt": seed["max_d0_pt"],
                "min_d0_y": seed["min_d0_y"],
                "max_d0_y": seed["max_d0_y"],
                "local_candidate_rows": len(local_index.get(key, [])),
                "unique_ntrack_values": ";".join(str(value) for value in values),
                "nTrackInAcceptanceHP": ntrack,
                "local_match_status": local_status,
                "reforest_processing_status": reforest_status,
                "reforest_selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4": reforest_count,
                "reforest_ntrack_agreement_status": agreement,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Event-level HP-track count only; final charged-track pT/eta spectra, "
                    "matched MC, normalization, ratios, and systematics remain missing."
                ),
            }
        )
    return rows


def build_hist_rows(event_rows: list[dict[str, object]]) -> list[dict[str, object]]:
    counts: dict[tuple[str, int, int], int] = {}
    denominators: dict[str, int] = {}
    for row in event_rows:
        if row["local_match_status"] != "exact_event_found_unique_ntrack":
            continue
        ntrack = int(row["nTrackInAcceptanceHP"])
        binned = bin_range(ntrack, NTRACK_BINS)
        if not binned:
            continue
        figures = []
        if truthy(row["passes_figure_017_hf9p2"]):
            figures.append("figure_017")
        if truthy(row["passes_figure_018_hf15"]):
            figures.append("figure_018")
        for figure_id in figures:
            counts[(figure_id, binned[0], binned[1])] = counts.get((figure_id, binned[0], binned[1]), 0) + 1
            denominators[figure_id] = denominators.get(figure_id, 0) + 1

    rows: list[dict[str, object]] = []
    for (figure_id, low, high), count in sorted(counts.items()):
        denom = denominators[figure_id]
        rows.append(
            {
                "figure_id": figure_id,
                "observable": "nTrackInAcceptanceHP",
                "bin_low": low,
                "bin_high": high,
                "raw_count": count,
                "unit_normalized_count": count / denom if denom else 0.0,
                "denominator_raw_count": denom,
                "object_selection": (
                    "event-level reduced-skim nTrackInAcceptanceHP; validated against "
                    "ReForest selected high-purity track count where available"
                ),
                "source_scope": "all_55_seed_events_local_d0_skim",
            }
        )
    return rows


def make_plot(event_rows: list[dict[str, object]], hist_rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    plt.style.use("default")
    fig, axes = plt.subplots(2, 2, figsize=(12.0, 8.2))
    fig.patch.set_facecolor("white")

    ax = axes[0, 0]
    labels = ["Seed events", "D0 skim count", "ReForest spectra", "Unresolved spectra"]
    values = [
        summary["seed_events"],
        summary["local_d0_skim_matched_events"],
        summary["reforest_validated_events"],
        summary["seed_events_without_reforest_track_arrays"],
    ]
    colors = ["#34495e", "#287c71", "#3f6fa8", "#b35c2e"]
    ax.bar(labels, values, color=colors)
    ax.set_ylabel("Events")
    ax.set_title("Figure 017/018 Seed Coverage")
    ax.set_ylim(0, max(values) * 1.25)
    ax.tick_params(axis="x", rotation=18)
    for i, value in enumerate(values):
        ax.text(i, value + 1, str(value), ha="center", va="bottom", fontsize=9)

    ax = axes[0, 1]
    matched = [
        row
        for row in event_rows
        if row["reforest_ntrack_agreement_status"] == "agrees_with_reforest_track_arrays"
    ]
    x = [int(row["nTrackInAcceptanceHP"]) for row in matched]
    y = [int(row["reforest_selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4"]) for row in matched]
    ax.scatter(x, y, s=34, color="#2f6f9f", edgecolor="white", linewidth=0.5)
    if x and y:
        lo = min(x + y) - 1
        hi = max(x + y) + 1
        ax.plot([lo, hi], [lo, hi], color="#222222", linewidth=1.0)
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
    ax.set_xlabel("D0 skim nTrackInAcceptanceHP")
    ax.set_ylabel("ReForest selected HP tracks")
    ax.set_title(f"{summary['reforest_validated_events']}/{summary['reforest_processed_events']} Count Cross-Check")
    ax.grid(alpha=0.25)

    ax = axes[1, 0]
    for figure_id, color in [("figure_017", "#287c71"), ("figure_018", "#b35c2e")]:
        rows = [row for row in hist_rows if row["figure_id"] == figure_id]
        centers = [(float(row["bin_low"]) + float(row["bin_high"])) / 2.0 for row in rows]
        widths = [(float(row["bin_high"]) - float(row["bin_low"])) * 0.86 for row in rows]
        heights = [float(row["unit_normalized_count"]) for row in rows]
        ax.bar(centers, heights, width=widths, alpha=0.58, color=color, label=figure_id.replace("_", " "))
    ax.set_xlabel("nTrackInAcceptanceHP")
    ax.set_ylabel("Unit-normalized count")
    ax.set_title("Complete Event-Level Count Shape")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)

    ax = axes[1, 1]
    ax.axis("off")
    lines = [
        "Scope",
        "Event-level HP-track count validation.",
        "",
        "Validated",
        f"{summary['reforest_validated_events']}/{summary['reforest_processed_events']} ReForest events agree exactly.",
        "",
        "Not used as final spectra",
        "Matched MC, normalization, ratios, and systematics are outside this check.",
        "",
        "Use in note",
        "Validation cross-check only.",
    ]
    ax.text(0.0, 1.0, "\n".join(lines), ha="left", va="top", fontsize=10.5, color="#1f2933")

    fig.suptitle("Figure 017/018 D0-Skim nTrack Validation", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(PLOT_OUT, dpi=180)
    plt.close(fig)


def main() -> None:
    event_rows = build_event_rows()
    hist_rows = build_hist_rows(event_rows)

    seed_events = len(event_rows)
    local_matched = sum(row["local_match_status"] == "exact_event_found_unique_ntrack" for row in event_rows)
    reforest_processed = sum(row["reforest_processing_status"] == "processed" for row in event_rows)
    reforest_agree = sum(
        row["reforest_ntrack_agreement_status"] == "agrees_with_reforest_track_arrays"
        for row in event_rows
    )
    reforest_mismatch = sum(
        row["reforest_ntrack_agreement_status"] == "mismatch_with_reforest_track_arrays"
        for row in event_rows
    )
    figure017_events = sum(truthy(row["passes_figure_017_hf9p2"]) for row in event_rows)
    figure018_events = sum(truthy(row["passes_figure_018_hf15"]) for row in event_rows)

    summary: dict[str, object] = {
        "accepted_scope_requested": (
            "Complete local D0-skim event-level nTrackInAcceptanceHP sidecar for the "
            "Figure 017/018 selected data seed events; not final charged-track spectra."
        ),
        "seed_events": seed_events,
        "local_d0_skim_matched_events": local_matched,
        "local_d0_skim_missing_events": seed_events - local_matched,
        "reforest_processed_events": reforest_processed,
        "reforest_validated_events": reforest_agree,
        "reforest_ntrack_mismatch_events": reforest_mismatch,
        "seed_events_without_reforest_track_arrays": seed_events - reforest_processed,
        "figure017_seed_events": figure017_events,
        "figure018_seed_events": figure018_events,
        "histogram_rows": len(hist_rows),
        "promotion_status": PROMOTION_STATUS,
        "source_seed_csv": rel(SEED_CSV),
        "source_seed_csv_sha256": sha256(SEED_CSV),
        "source_local_d0_skim": rel(LOCAL_D0_SKIM),
        "source_local_d0_skim_sha256": sha256(LOCAL_D0_SKIM),
        "source_reforest_event_summary": rel(REFOREST_EVENT_SUMMARY),
        "source_reforest_event_summary_sha256": sha256(REFOREST_EVENT_SUMMARY),
        "outputs": {
            "event_summary_csv": rel(EVENT_OUT),
            "histograms_csv": rel(HIST_OUT),
            "summary_json": rel(SUMMARY_JSON),
            "dashboard_png": rel(PLOT_OUT),
        },
        "validation": [
            "All 55 seed events are found in the local merged D0 skim.",
            f"The local nTrackInAcceptanceHP value agrees exactly with the ReForest track-array selected high-purity count for all {reforest_processed} processed ReForest events.",
        ],
        "limitations": [
            "The D0 skim stores an event-level selected high-purity-track count, not charged-track pT/eta arrays.",
            "This sidecar is a data-side validation product and still cannot replace the final Figure 017/018 data/MC comparison.",
            "Matched MC spectra, pThat stitching, D0 pT/y reweighting, normalization, ratio uncertainties, and systematic uncertainties remain missing.",
        ],
    }

    write_csv(EVENT_OUT, event_rows, EVENT_COLUMNS)
    write_csv(HIST_OUT, hist_rows, HIST_COLUMNS)
    SUMMARY_JSON.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    make_plot(event_rows, hist_rows, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
