#!/usr/bin/env python3
"""Plot Figure 017/018 data-side ReForest high-purity-track diagnostics."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[2]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DATA_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_017_018"
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIGDIR = WORKDIR / "tmp" / "matplotlib"
MPLCONFIGDIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIGDIR))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image


DEFAULT_HIST_CSV = DATA_DIR / "figure017_018_reforest_track_histograms_rescue_exact55.csv"
DEFAULT_SUMMARY_JSON = DATA_DIR / "figure017_018_reforest_track_histograms_summary_rescue_exact55.json"
DEFAULT_OUT_PNG = PLOT_DIR / "figure_017_018_reforest_track_diagnostic_rescue_exact55.png"
DEFAULT_OUT_JSON = PLOT_DIR / "figure_017_018_reforest_track_diagnostic_rescue_exact55.json"

COLORS = {
    "figure_017": "#1f77b4",
    "figure_018": "#d62728",
}

OBSERVABLE_LABELS = {
    "high_purity_track_pt_abs_eta_lt_2p4": r"High-purity track $p_T$ for $|\eta|<2.4$",
    "high_purity_track_eta_pt_gt_0p5": r"High-purity track $\eta$ for $p_T>0.5$ GeV",
    "selected_high_purity_track_count_pt_gt_0p5_abs_eta_lt_2p4": r"Selected high-purity-track multiplicity",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_histograms(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def values_for(rows: list[dict[str, str]], figure_id: str, observable: str) -> list[dict[str, float]]:
    selected = [
        row
        for row in rows
        if row["figure_id"] == figure_id and row["observable"] == observable
    ]
    output = []
    for row in selected:
        lo = float(row["bin_low"])
        hi = float(row["bin_high"])
        output.append(
            {
                "center": 0.5 * (lo + hi),
                "width": hi - lo,
                "value": float(row["unit_normalized_count"]),
                "raw_count": float(row["raw_count"]),
            }
        )
    return sorted(output, key=lambda item: item["center"])


def draw_panel(axis: plt.Axes, rows: list[dict[str, str]], observable: str) -> None:
    for figure_id, label, offset in [
        ("figure_017", "HF plus < 9.2 GeV", -0.015),
        ("figure_018", "HF plus < 15 GeV", 0.015),
    ]:
        points = values_for(rows, figure_id, observable)
        if not points:
            continue
        centers = [point["center"] + offset * point["width"] for point in points]
        widths = [point["width"] * 0.42 for point in points]
        values = [point["value"] for point in points]
        axis.bar(
            centers,
            values,
            width=widths,
            color=COLORS[figure_id],
            alpha=0.70,
            edgecolor="black",
            linewidth=0.35,
            label=label,
        )
    axis.set_title(OBSERVABLE_LABELS[observable], fontsize=10, weight="bold")
    axis.set_ylabel("Unit-normalized count")
    axis.grid(axis="y", alpha=0.22)
    axis.tick_params(labelsize=8)
    if observable == "high_purity_track_pt_abs_eta_lt_2p4":
        axis.set_xlabel(r"Track $p_T$ [GeV]")
        axis.set_xlim(0, 20)
    elif observable == "high_purity_track_eta_pt_gt_0p5":
        axis.set_xlabel(r"Track $\eta$")
        axis.set_xlim(-3, 3)
    else:
        axis.set_xlabel("Tracks per event")
        axis.set_xlim(0, 40)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hist-csv", type=Path, default=DEFAULT_HIST_CSV)
    parser.add_argument("--summary-json", type=Path, default=DEFAULT_SUMMARY_JSON)
    parser.add_argument("--out-png", type=Path, default=DEFAULT_OUT_PNG)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows = read_histograms(args.hist_csv)
    summary = json.loads(args.summary_json.read_text())
    missing = int(summary["counts"]["seed_events_without_unique_exact_match"])
    processed = int(summary["counts"]["processed_events"])
    title_prefix = "Complete" if missing == 0 and processed == 55 else "Partial"

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.9), facecolor="white")
    fig.subplots_adjust(left=0.06, right=0.99, top=0.80, bottom=0.25, wspace=0.18)
    observables = [
        "high_purity_track_pt_abs_eta_lt_2p4",
        "high_purity_track_eta_pt_gt_0p5",
        "selected_high_purity_track_count_pt_gt_0p5_abs_eta_lt_2p4",
    ]
    for axis, observable in zip(axes, observables, strict=True):
        draw_panel(axis, rows, observable)

    axes[0].legend(loc="upper right", fontsize=8, frameon=False)
    fig.suptitle(
        f"{title_prefix} Figure 017/018 data-side ReForest high-purity-track diagnostic",
        fontsize=13,
        weight="bold",
    )
    fig.text(
        0.5,
        0.01,
        (
            "Exact ReForest matches processed: "
            f"{summary['counts']['processed_events']}/55 seed events; "
            f"{summary['counts']['seed_events_without_unique_exact_match']} seed events unresolved.\n"
            "Diagnostic only: no MC comparison, pThat stitching, D0 pT/y reweighting, or ratio uncertainty."
        ),
        ha="center",
        fontsize=8,
    )
    args.out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out_png, dpi=200, facecolor="white", edgecolor="white", transparent=False)
    plt.close(fig)
    with Image.open(args.out_png) as image:
        if image.mode != "RGB":
            image.convert("RGB").save(args.out_png)

    meta = {
        "png": str(args.out_png.relative_to(WORKDIR)),
        "input_histograms": str(args.hist_csv.relative_to(WORKDIR)),
        "input_summary": str(args.summary_json.relative_to(WORKDIR)),
        "input_histograms_sha256": sha256(args.hist_csv),
        "input_summary_sha256": sha256(args.summary_json),
        "accepted_scope_requested": (
            "Complete data-side diagnostic plot only; not final Figure 017/018."
            if missing == 0 and processed == 55
            else "Partial data-side diagnostic plot only; not final Figure 017/018."
        ),
        "counts": summary["counts"],
        "limitations": summary["limitations"],
    }
    args.out_json.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
