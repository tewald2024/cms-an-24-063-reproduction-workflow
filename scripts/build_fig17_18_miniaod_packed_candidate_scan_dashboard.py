#!/usr/bin/env python3
"""Build a Figure 017/018 MINIAOD packed-candidate scan dashboard.

The underlying scan is intentionally not rerun here. This script visualizes the
existing exact-event FWLite scan outputs and keeps the product labeled as a
diagnostic data-side sidecar rather than a final charged-track comparison.
"""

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

SUMMARY_JSON = DERIVED_DIR / "figure017_018_data_packed_candidate_summary.json"
EVENT_SUMMARY = DERIVED_DIR / "figure017_018_data_packed_candidate_event_summary.csv"
FILE_SUMMARY = DERIVED_DIR / "figure017_018_data_packed_candidate_file_summary.csv"
HISTOGRAMS = DERIVED_DIR / "figure017_018_data_packed_candidate_histograms.csv"
PLOT_OUT = PLOT_DIR / "figure017_018_miniaod_packed_candidate_scan_dashboard.png"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def center_label(row: dict[str, str]) -> str:
    low = float(row["bin_low"])
    high = float(row["bin_high"])
    if high - low == 1:
        return f"{low:g}"
    return f"{low:g}-{high:g}"


def draw_histogram(
    ax: plt.Axes,
    rows: list[dict[str, str]],
    observable: str,
    title: str,
    xlabel: str,
) -> None:
    colors = {"figure_017": "#146C94", "figure_018": "#B85C38"}
    for figure_id in ["figure_017", "figure_018"]:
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
            alpha=0.55,
            edgecolor=colors[figure_id],
            linewidth=1.1,
            color=colors[figure_id],
            label=label,
        )
    ax.set_title(title, fontsize=11, weight="bold")
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel("unit-normalized count", fontsize=9)
    ax.grid(axis="y", color="#D7DEE8", linewidth=0.8)
    ax.legend(frameon=False, fontsize=8)


def main() -> None:
    summary = json.loads(SUMMARY_JSON.read_text())
    counts = summary["counts"]
    event_rows = read_csv(EVENT_SUMMARY)
    file_rows = read_csv(FILE_SUMMARY)
    hist_rows = read_csv(HISTOGRAMS)

    matched_rows = [
        row for row in event_rows if row["match_status"] == "event_found_product_valid"
    ]
    status_counts = Counter(row["match_status"] for row in event_rows)
    file_open_counts = Counter(row["open_status"] for row in file_rows)

    if counts["seed_events"] != len(event_rows):
        raise ValueError("summary/event row seed counts disagree")
    if counts["mapped_miniaod_files"] != len(file_rows):
        raise ValueError("summary/file row counts disagree")
    if counts["matched_seed_events"] != len(matched_rows):
        raise ValueError("summary/matched event counts disagree")

    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#53616F",
            "axes.linewidth": 0.8,
            "xtick.color": "#29323D",
            "ytick.color": "#29323D",
            "axes.labelcolor": "#29323D",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )

    fig, axes = plt.subplots(2, 3, figsize=(15.8, 9.2), constrained_layout=False)
    fig.subplots_adjust(top=0.86, bottom=0.15, left=0.11, right=0.985, wspace=0.36, hspace=0.48)
    fig.suptitle(
        "Figure 017/018 MINIAOD packed-candidate exact-event scan",
        fontsize=17,
        weight="bold",
        x=0.11,
        ha="left",
    )
    fig.text(
        0.11,
        0.905,
        (
            "Diagnostic data-side sidecar only: 40/40 mapped MINIAOD files opened, "
            "4/55 seed events found with valid packedPFCandidates,,RECO, 51 seeds not found."
        ),
        fontsize=10,
        color="#3B4652",
        ha="left",
    )

    ax = axes[0, 0]
    coverage_labels = ["Files opened", "File errors", "Seed matches", "Seeds not found"]
    coverage_values = [
        counts["files_opened"],
        counts["files_with_errors"],
        counts["matched_seed_events"],
        counts["unmatched_seed_events"],
    ]
    coverage_colors = ["#2E7D61", "#C94848", "#146C94", "#D28A2E"]
    ax.barh(coverage_labels, coverage_values, color=coverage_colors)
    ax.set_title("Scan coverage", fontsize=11, weight="bold")
    ax.set_xlabel("count", fontsize=9)
    ax.grid(axis="x", color="#D7DEE8", linewidth=0.8)
    for index, value in enumerate(coverage_values):
        ax.text(value + 0.8, index, str(value), va="center", fontsize=9)
    ax.set_xlim(0, max(coverage_values) + 8)

    ax = axes[0, 1]
    labels = [f"{row['run']}:{row['lumi']}" for row in matched_rows]
    totals = [int(row["total_packed_candidates"]) for row in matched_rows]
    charged = [int(row["charged_candidates"]) for row in matched_rows]
    selected = [int(row["charged_pt_gt_0p5_abs_eta_lt_2p4"]) for row in matched_rows]
    x_positions = list(range(len(labels)))
    width = 0.24
    ax.bar([x - width for x in x_positions], totals, width=width, color="#53616F", label="all packed")
    ax.bar(x_positions, charged, width=width, color="#7C4D79", label="charged")
    ax.bar([x + width for x in x_positions], selected, width=width, color="#2E7D61", label=r"charged, $p_T>0.5$, $|\eta|<2.4$")
    ax.set_title("Matched-event candidate counts", fontsize=11, weight="bold")
    ax.set_xticks(x_positions, labels, rotation=28, ha="right", fontsize=8)
    ax.set_ylabel("candidates", fontsize=9)
    ax.grid(axis="y", color="#D7DEE8", linewidth=0.8)
    ax.legend(frameon=False, fontsize=7)

    ax = axes[0, 2]
    scanned = sorted(int(row["events_scanned"]) for row in file_rows)
    ax.plot(range(1, len(scanned) + 1), scanned, marker="o", markersize=3, color="#146C94", linewidth=1.2)
    matched_file_indices = [
        i + 1
        for i, row in enumerate(sorted(file_rows, key=lambda row: int(row["events_scanned"])))
        if int(row["seeds_matched_in_file"]) > 0
    ]
    matched_scanned = [
        int(row["events_scanned"])
        for row in sorted(file_rows, key=lambda row: int(row["events_scanned"]))
        if int(row["seeds_matched_in_file"]) > 0
    ]
    ax.scatter(matched_file_indices, matched_scanned, s=42, color="#D28A2E", zorder=4, label="files with matches")
    ax.set_title("Opened-file event scan depth", fontsize=11, weight="bold")
    ax.set_xlabel("opened MINIAOD files, sorted by scanned events", fontsize=9)
    ax.set_ylabel("events scanned", fontsize=9)
    ax.grid(color="#D7DEE8", linewidth=0.8)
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
        0.11,
        0.035,
        (
            "Sources: figure017_018_data_packed_candidate_summary/event/file/histograms. "
            f"Match statuses: {dict(status_counts)}; file open statuses: {dict(file_open_counts)}. "
            "Not promoted to final Figure 017/018: no matched MC, pThat stitching, D0 pT/y reweighting, "
            "normalization, ratios, or systematic uncertainties."
        ),
        fontsize=8,
        color="#3B4652",
        ha="left",
        va="bottom",
        wrap=True,
    )

    fig.savefig(PLOT_OUT, dpi=180)
    print(json.dumps({"plot": rel(PLOT_OUT), "matched_seed_events": counts["matched_seed_events"]}, indent=2))


if __name__ == "__main__":
    main()
