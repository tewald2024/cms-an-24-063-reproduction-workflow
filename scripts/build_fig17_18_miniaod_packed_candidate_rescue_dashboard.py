#!/usr/bin/env python3
"""Build the corrected Figure 017/018 MINIAOD rescue-scan dashboard."""

from __future__ import annotations

import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIGDIR = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIGDIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIGDIR))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_017_018"

OLD_SUMMARY_JSON = DERIVED_DIR / "figure017_018_data_packed_candidate_summary.json"
EXHAUSTIVE_MAP_SUMMARY_JSON = DERIVED_DIR / "figure017_018_data_miniaod_file_map_exhaustive_summary.json"
TARGET_MAP_SUMMARY_JSON = DERIVED_DIR / "figure017_018_data_miniaod_file_map_reforest_primary_exact39_summary.json"
RESCUE_SUMMARY_JSON = DERIVED_DIR / "figure017_018_data_packed_candidate_summary_reforest_primary_exact39.json"
RESCUE_EVENT_SUMMARY = DERIVED_DIR / "figure017_018_data_packed_candidate_event_summary_reforest_primary_exact39.csv"
RESCUE_FILE_SUMMARY = DERIVED_DIR / "figure017_018_data_packed_candidate_file_summary_reforest_primary_exact39.csv"
RESCUE_HISTOGRAMS = DERIVED_DIR / "figure017_018_data_packed_candidate_histograms_reforest_primary_exact39.csv"
PLOT_OUT = PLOT_DIR / "figure017_018_miniaod_packed_candidate_reforest_primary_exact39_dashboard.png"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def draw_histogram(
    ax: plt.Axes,
    rows: list[dict[str, str]],
    observable: str,
    title: str,
    xlabel: str,
) -> None:
    colors = {"figure_017": "#176D75", "figure_018": "#B85C38"}
    for figure_id in ("figure_017", "figure_018"):
        selected = [
            row
            for row in rows
            if row["figure_id"] == figure_id and row["observable"] == observable
        ]
        selected.sort(key=lambda row: float(row["bin_low"]))
        if not selected:
            continue
        lows = [float(row["bin_low"]) for row in selected]
        widths = [float(row["bin_high"]) - float(row["bin_low"]) for row in selected]
        values = [float(row["unit_normalized_count"]) for row in selected]
        label = "Fig. 017" if figure_id == "figure_017" else "Fig. 018"
        ax.bar(
            lows,
            values,
            width=widths,
            align="edge",
            alpha=0.58,
            edgecolor=colors[figure_id],
            linewidth=1.0,
            color=colors[figure_id],
            label=label,
        )
    ax.set_title(title, fontsize=11, weight="bold")
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel("unit-normalized count", fontsize=9)
    ax.grid(axis="y", color="#D8DEE6", linewidth=0.8)
    ax.legend(frameon=False, fontsize=8)


def main() -> None:
    old_summary = json.loads(OLD_SUMMARY_JSON.read_text())
    exhaustive_summary = json.loads(EXHAUSTIVE_MAP_SUMMARY_JSON.read_text())
    target_summary = json.loads(TARGET_MAP_SUMMARY_JSON.read_text())
    rescue_summary = json.loads(RESCUE_SUMMARY_JSON.read_text())

    old_counts = old_summary["counts"]
    exhaustive_counts = exhaustive_summary["counts"]
    target_counts = target_summary["counts"]
    rescue_counts = rescue_summary["counts"]

    event_rows = read_csv(RESCUE_EVENT_SUMMARY)
    file_rows = read_csv(RESCUE_FILE_SUMMARY)
    hist_rows = read_csv(RESCUE_HISTOGRAMS)

    matched_rows = [
        row for row in event_rows if row["match_status"] == "event_found_product_valid"
    ]
    status_counts = Counter(row["match_status"] for row in event_rows)
    product_counts = Counter(row["product_status"] for row in file_rows)

    if rescue_counts["seed_events"] != len(event_rows):
        raise ValueError("summary/event row seed counts disagree")
    if rescue_counts["mapped_miniaod_files"] != len(file_rows):
        raise ValueError("summary/file row counts disagree")
    if rescue_counts["matched_seed_events"] != len(matched_rows):
        raise ValueError("summary/matched event counts disagree")
    if rescue_counts["files_with_errors"] != 0:
        raise ValueError("rescue scan has file errors")

    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#52606D",
            "axes.linewidth": 0.8,
            "xtick.color": "#25313D",
            "ytick.color": "#25313D",
            "axes.labelcolor": "#25313D",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )

    fig, axes = plt.subplots(2, 3, figsize=(16.2, 9.4), constrained_layout=False)
    fig.subplots_adjust(top=0.84, bottom=0.15, left=0.09, right=0.985, wspace=0.34, hspace=0.48)
    fig.suptitle(
        "Figure 017/018 MINIAOD exact-event rescue scan",
        fontsize=17,
        weight="bold",
        x=0.09,
        ha="left",
    )
    fig.text(
        0.09,
        0.902,
        (
            "Corrected ReForest-primary targeting: 39/55 selected data seeds verified in "
            "37 MINIAOD files with valid packedPFCandidates,,RECO. This exact39 packed-"
            "candidate audit is superseded for track arrays by the exact55 ReForest rescue."
        ),
        fontsize=10,
        color="#3B4652",
        ha="left",
    )

    ax = axes[0, 0]
    labels = ["HIForward0-biased\npreflight", "ReForest-primary\nrescue"]
    matched = [old_counts["matched_seed_events"], rescue_counts["matched_seed_events"]]
    remainder = [old_counts["unmatched_seed_events"], rescue_counts["unmatched_seed_events"]]
    x_positions = range(len(labels))
    ax.bar(x_positions, matched, color="#176D75", label="exact events verified")
    ax.bar(x_positions, remainder, bottom=matched, color="#D99A3A", label="not verified by this scan")
    ax.set_title("Exact-event coverage", fontsize=11, weight="bold")
    ax.set_ylabel("selected data seed events", fontsize=9)
    ax.set_xticks(list(x_positions), labels, fontsize=9)
    ax.set_ylim(0, rescue_counts["seed_events"] + 4)
    ax.grid(axis="y", color="#D8DEE6", linewidth=0.8)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    for index, value in enumerate(matched):
        ax.text(index, value / 2, str(value), ha="center", va="center", fontsize=12, weight="bold", color="white")
        ax.text(index, rescue_counts["seed_events"] + 1.2, f"{value}/55", ha="center", fontsize=9, color="#25313D")

    ax = axes[0, 1]
    target_dataset_rows = target_summary["dataset_output_rows"]
    ordered = sorted(target_dataset_rows.items(), key=lambda item: int(item[0].split("HIForward")[1].split("/")[0]))
    dataset_labels = [dataset.split("/")[1].replace("HIForward", "HF") for dataset, _ in ordered]
    dataset_values = [count for _, count in ordered]
    ax.bar(dataset_labels, dataset_values, color="#53616F")
    ax.set_title("ReForest-primary target map", fontsize=11, weight="bold")
    ax.set_ylabel("targeted seed events", fontsize=9)
    ax.tick_params(axis="x", labelrotation=35, labelsize=8)
    ax.grid(axis="y", color="#D8DEE6", linewidth=0.8)
    ax.text(
        0.02,
        0.96,
        (
            f"exhaustive DAS rows: {exhaustive_counts['output_rows']}\n"
            f"unique MINIAOD files: {exhaustive_counts['unique_miniaod_files']}\n"
            f"target files: {target_counts['targeted_unique_miniaod_files']}\n"
            f"target streams: {target_counts['datasets_with_targets']}"
        ),
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8.5,
        color="#25313D",
        bbox={"facecolor": "white", "edgecolor": "#CAD2DC", "boxstyle": "round,pad=0.3", "alpha": 0.92},
    )

    ax = axes[0, 2]
    sorted_files = sorted(file_rows, key=lambda row: int(row["events_scanned"]))
    scanned = [int(row["events_scanned"]) for row in sorted_files]
    matched_per_file = [int(row["seeds_matched_in_file"]) for row in sorted_files]
    ax.plot(range(1, len(scanned) + 1), scanned, marker="o", markersize=3.2, color="#176D75", linewidth=1.25)
    ax.scatter(
        [index + 1 for index, count in enumerate(matched_per_file) if count > 1],
        [value for value, count in zip(scanned, matched_per_file) if count > 1],
        s=72,
        color="#B85C38",
        zorder=4,
        label="two target events",
    )
    ax.set_title("Opened-file scan depth", fontsize=11, weight="bold")
    ax.set_xlabel("opened MINIAOD files, sorted by scanned events", fontsize=9)
    ax.set_ylabel("events scanned", fontsize=9)
    ax.grid(color="#D8DEE6", linewidth=0.8)
    ax.legend(frameon=False, fontsize=8)

    draw_histogram(
        axes[1, 0],
        hist_rows,
        "charged_candidate_multiplicity_pt_gt_0p5_abs_eta_lt_2p4",
        "Charged packed-candidate multiplicity",
        r"per-event count, $p_T>0.5$ and $|\eta|<2.4$",
    )
    draw_histogram(
        axes[1, 1],
        hist_rows,
        "charged_pt_abs_eta_lt_2p4",
        r"Charged packed-candidate $p_T$",
        r"$p_T$ [GeV], $|\eta|<2.4$",
    )
    draw_histogram(
        axes[1, 2],
        hist_rows,
        "charged_eta_pt_gt_0p5",
        r"Charged packed-candidate $\eta$",
        r"$\eta$, $p_T>0.5$ GeV",
    )

    fig.text(
        0.09,
        0.036,
        (
            "Sources: exhaustive HIForward0-19 DAS map, ReForest-primary exact39 target map, "
            "and FWLite packed-candidate rescue scan. "
            f"Match statuses: {dict(status_counts)}; file product statuses: {dict(product_counts)}. "
            "Diagnostic data-side sidecar only: no MC, pThat stitching, D0 pT/y reweighting, "
            "normalization, ratios, or systematics are included."
        ),
        fontsize=8,
        color="#3B4652",
        ha="left",
        va="bottom",
        wrap=True,
    )

    fig.savefig(PLOT_OUT, dpi=180)
    print(
        json.dumps(
            {
                "plot": rel(PLOT_OUT),
                "matched_seed_events": rescue_counts["matched_seed_events"],
                "files_opened": rescue_counts["files_opened"],
                "files_with_errors": rescue_counts["files_with_errors"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
