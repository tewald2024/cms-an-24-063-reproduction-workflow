#!/usr/bin/env python3
"""Build a dashboard for exact55 ReForest seed-event trigger/ZDC values."""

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

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
EVENT_VALUES = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values.csv"
SUMMARY_JSON = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values_summary.json"
PLOT_DIR = WORKDIR / "plots" / "figure_070_072"
PLOT_PNG = PLOT_DIR / "figure070_072_reforest_zdc_l1_seed_event_values_dashboard.png"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def truthy(value: str) -> bool:
    return value in {"1", "true", "True"}


def floats(rows: list[dict[str, str]], column: str) -> list[float]:
    out: list[float] = []
    for row in rows:
        value = row.get(column, "")
        if value == "":
            continue
        out.append(float(value))
    return out


def main() -> None:
    rows = read_csv(EVENT_VALUES)
    summary = json.loads(SUMMARY_JSON.read_text())
    processed = [row for row in rows if row["processing_status"] == "processed"]
    if len(processed) != 55:
        raise SystemExit(f"Expected 55 processed seed events, found {len(processed)}")

    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 3, figsize=(15, 8.5))
    fig.patch.set_facecolor("white")
    fig.suptitle("Exact55 ReForest Seed Event-Value Diagnostic", fontsize=16, fontweight="bold")
    for ax in axes.ravel():
        ax.set_facecolor("white")

    ax = axes[0, 0]
    leading_pt = floats(processed, "leading_selected_hp_track_pt_abs_eta_lt_2p4")
    bins = [0, 2, 3, 4, 5, 8, 12, 20]
    ax.hist(leading_pt, bins=bins, color="#396a6f", edgecolor="white")
    ax.set_title("Leading selected HP-track pT")
    ax.set_xlabel("pT [GeV]")
    ax.set_ylabel("seed events")
    ax.grid(True, axis="y", alpha=0.25)

    ax = axes[0, 1]
    leading_eta = floats(processed, "leading_selected_hp_track_eta_abs_eta_lt_2p4")
    ax.hist(leading_eta, bins=np.linspace(-2.4, 2.4, 13), color="#5d7f3f", edgecolor="white")
    ax.set_title("Leading selected HP-track eta")
    ax.set_xlabel("eta")
    ax.set_ylabel("seed events")
    ax.grid(True, axis="y", alpha=0.25)

    ax = axes[0, 2]
    hlt_cols = [
        ("ZDC1nOR low-pT", "hlt_zdc1nor_lowpt"),
        ("ZDC1nOR minpixel", "hlt_zdc1nor_minpixel"),
        ("Jet8 ZDC1nXOR", "hlt_singlejet8_zdc1nxor"),
        ("Jet8 asymXOR", "hlt_singlejet8_zdc1nasymxor"),
    ]
    hlt_fired = [sum(1 for row in processed if truthy(row[col])) for _, col in hlt_cols]
    hlt_coverage = [summary["branch_value_coverage"][col] for _, col in hlt_cols]
    x = np.arange(len(hlt_cols))
    ax.bar(x, hlt_coverage, color="#d5d5d5", label="branch value present")
    ax.bar(x, hlt_fired, color="#b64f65", label="fired")
    ax.set_xticks(x)
    ax.set_xticklabels([label for label, _ in hlt_cols], rotation=25, ha="right")
    ax.set_ylim(0, 60)
    ax.set_title("Recorded HLT path values")
    ax.set_ylabel("seed events")
    ax.grid(True, axis="y", alpha=0.25)
    for i, (fired, covered) in enumerate(zip(hlt_fired, hlt_coverage)):
        ax.text(i, covered + 1, f"{fired}/{covered}", ha="center", fontsize=8)

    ax = axes[1, 0]
    l1_cols = [
        ("ZDC1n OR", "l1_zdc1n_or_bptxand"),
        ("ZDC1n XOR", "l1_zdc1n_xor_hf1_bptxand"),
        ("ZDC1n asymXOR", "l1_zdc1n_asymxor_hf1_bptxand"),
        ("ZDCP22", "l1_zdcp22"),
        ("ZDCM22", "l1_zdcm22"),
    ]
    l1_fired = [sum(1 for row in processed if truthy(row[col])) for _, col in l1_cols]
    l1_coverage = [summary["branch_value_coverage"][col] for _, col in l1_cols]
    x = np.arange(len(l1_cols))
    ax.bar(x, l1_coverage, color="#d5d5d5", label="branch value present")
    ax.bar(x, l1_fired, color="#3f73a8", label="fired")
    ax.set_xticks(x)
    ax.set_xticklabels([label for label, _ in l1_cols], rotation=25, ha="right")
    ax.set_ylim(0, 60)
    ax.set_title("Recorded L1 ZDC values")
    ax.set_ylabel("seed events")
    ax.grid(True, axis="y", alpha=0.25)
    for i, (fired, covered) in enumerate(zip(l1_fired, l1_coverage)):
        ax.text(i, covered + 1, f"{fired}/{covered}", ha="center", fontsize=8)

    ax = axes[1, 1]
    zdc_status = Counter(row["offline_zdc_value_status"] for row in processed)
    labels = ["plausible", "outlier"]
    values = [
        zdc_status.get("plausible_raw_range", 0),
        zdc_status.get("unvalidated_raw_outlier", 0),
    ]
    ax.bar(labels, values, color=["#4f8a8b", "#c76f51"])
    ax.set_ylim(0, 60)
    ax.set_title("Offline-ZDC raw-value sanity")
    ax.set_ylabel("seed events")
    ax.grid(True, axis="y", alpha=0.25)
    for i, value in enumerate(values):
        ax.text(i, value + 1, str(value), ha="center", fontsize=9)

    ax = axes[1, 2]
    topology = Counter(row["offline_zdc_topology"] for row in processed)
    topo_labels = ["0n0n", "Xn0n", "unclassified"]
    topo_values = [
        topology.get("0n0n", 0),
        topology.get("Xn0n", 0),
        topology.get("unclassified_unvalidated_zdc_value", 0),
    ]
    ax.bar(topo_labels, topo_values, color=["#607d45", "#9c6b3c", "#8d8d8d"])
    ax.set_ylim(0, 60)
    ax.set_title("Offline-ZDC diagnostic topology")
    ax.set_ylabel("seed events")
    ax.grid(True, axis="y", alpha=0.25)
    for i, value in enumerate(topo_values):
        ax.text(i, value + 1, str(value), ha="center", fontsize=9)

    counts = summary["counts"]
    fig.text(
        0.02,
        0.018,
        (
            f"Selected seed diagnostic only: {counts['processed_events']}/55 events processed, "
            f"{counts['same_entry_identity_matches']}/55 track-HLT-HiTree identity matches, "
            f"{counts['leading_selected_hp_track_values']}/55 leading selected HP-track values.\n"
            "Gray bars show available branch values; colored bars show fired/true decisions. "
            "Not a final trigger efficiency, luminosity, prescale, or online firmware-count product."
        ),
        fontsize=9,
        color="#222222",
    )
    fig.tight_layout(rect=(0, 0.055, 1, 0.94))
    fig.savefig(PLOT_PNG, dpi=180, facecolor="white", edgecolor="white", transparent=False)
    plt.close(fig)
    with Image.open(PLOT_PNG) as image:
        image.convert("RGB").save(PLOT_PNG)
    print(PLOT_PNG)


if __name__ == "__main__":
    main()
