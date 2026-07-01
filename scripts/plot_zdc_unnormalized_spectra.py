#!/usr/bin/env python3
"""Plot unnormalized ZDC spectra in OMS luminosity bins."""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DEFAULT_DATA_DIR = RUN_DIR / "derived_datasets" / "zdc_cut_oms_inst_lumi_stability"
DEFAULT_SUMMARY = DEFAULT_DATA_DIR / "zdc_cut_oms_inst_lumi_stability_5bins_summary.csv"
DEFAULT_HIST = DEFAULT_DATA_DIR / "zdc_cut_oms_inst_lumi_stability_5bins_histograms.csv"
DEFAULT_OUT = WORKDIR / "plots" / "figure_070_072" / "zdc_unnormalized_spectra_5bins.png"

SIDES = {
    "plus": {"nominal_cut_gev": 1100.0},
    "minus": {"nominal_cut_gev": 1000.0},
}
PALETTE = ["#315f56", "#4b9087", "#977c35", "#c98742", "#b64f65"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary-csv", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--histogram-csv", type=Path, default=DEFAULT_HIST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


def read_summary(path: Path) -> dict[tuple[str, str], dict[str, object]]:
    out: dict[tuple[str, str], dict[str, object]] = {}
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            parsed = dict(row)
            for key in ["event_count", "lumisection_count", "lumi_axis_median"]:
                parsed[key] = float(parsed[key])
            out[(row["side"], row["lumi_bin"])] = parsed
    return out


def read_histograms(path: Path) -> dict[tuple[str, str], dict[str, np.ndarray]]:
    buckets: dict[tuple[str, str], dict[str, list[float]]] = {}
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row["side"], row["lumi_bin"])
            bucket = buckets.setdefault(key, {"center": [], "count": []})
            lo = float(row["bin_low_gev"])
            hi = float(row["bin_high_gev"])
            bucket["center"].append(0.5 * (lo + hi))
            bucket["count"].append(float(row["count"]))
    return {
        key: {name: np.asarray(values, dtype=float) for name, values in bucket.items()}
        for key, bucket in buckets.items()
    }


def make_plot(
    summary: dict[tuple[str, str], dict[str, object]],
    histograms: dict[tuple[str, str], dict[str, np.ndarray]],
    output: Path,
) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    lumi_bins = sorted(
        {key[1] for key in summary},
        key=lambda name: int(name[1:]) if name.startswith("q") else 99,
    )
    labels = {
        lumi_bin: str(summary[("plus", lumi_bin)]["lumi_bin_label"])
        for lumi_bin in lumi_bins
    }
    colors = {
        lumi_bin: PALETTE[index % len(PALETTE)]
        for index, lumi_bin in enumerate(lumi_bins)
    }

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.2), sharex=True)
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
        ax.grid(True, alpha=0.28)

    for col, side in enumerate(["plus", "minus"]):
        nominal = SIDES[side]["nominal_cut_gev"]
        for row_index, mode in enumerate(["raw", "per_ls"]):
            ax = axes[row_index, col]
            ax.axvline(nominal, color="#111111", linestyle="--", linewidth=1.2, label=f"nominal {nominal:g} GeV")
            for lumi_bin in lumi_bins:
                payload = histograms[(side, lumi_bin)]
                centers = payload["center"]
                counts = payload["count"]
                if mode == "per_ls":
                    ls_count = float(summary[(side, lumi_bin)]["lumisection_count"])
                    y = counts / ls_count
                else:
                    y = counts
                ax.step(
                    centers,
                    y,
                    where="mid",
                    color=colors[lumi_bin],
                    linewidth=1.8,
                    label=labels[lumi_bin],
                )
            ax.set_xlim(-200, 5000)
            ax.set_yscale("log")
            ax.set_ylim(bottom=0.08 if mode == "per_ls" else 5.0)
            ax.set_title(
                f"ZDC {side}: {'raw event counts' if mode == 'raw' else 'events per lumisection'}"
            )
            ax.set_ylabel("events / bin" if mode == "raw" else "events / bin / LS")
            if row_index == 1:
                ax.set_xlabel("offline ZDC sum [GeV]")
            if col == 1 and row_index == 0:
                ax.legend(fontsize=8)

    fig.suptitle(
        "Unnormalized ZDC Spectra by OMS Instantaneous-Luminosity Bin",
        fontsize=15,
        fontweight="bold",
    )
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output, dpi=180, facecolor="white", edgecolor="white")
    plt.close(fig)
    with Image.open(output) as image:
        image.convert("RGB").save(output)


def main() -> int:
    args = parse_args()
    summary = read_summary(args.summary_csv)
    histograms = read_histograms(args.histogram_csv)
    make_plot(summary, histograms, args.output)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
