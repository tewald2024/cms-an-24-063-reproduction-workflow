#!/usr/bin/env python3
"""Plot ZDC tail-yield variation versus OMS instantaneous luminosity."""

from __future__ import annotations

import argparse
import csv
import math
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
DEFAULT_OUT = WORKDIR / "plots" / "figure_070_072" / "zdc_lumi_variation_followup_5bins.png"

SIDES = {
    "plus": {"nominal_cut_gev": 1100.0, "color": "#2f78b7", "marker": "o"},
    "minus": {"nominal_cut_gev": 1000.0, "color": "#d9791f", "marker": "s"},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary-csv", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--histogram-csv", type=Path, default=DEFAULT_HIST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--ratio-denominator-min",
        type=float,
        default=20.0,
        help="Minimum Q1 raw bin count required before plotting a Q5/Q1 ratio point.",
    )
    return parser.parse_args()


def read_summary(path: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            parsed = dict(row)
            for key in [
                "event_count",
                "lumisection_count",
                "lumi_axis_median",
                "nominal_cut_gev",
                "valley_proxy_gev",
                "fraction_above_nominal",
                "fraction_above_nominal_stat_unc",
            ]:
                parsed[key] = float(parsed[key])
            parsed["above_count"] = parsed["event_count"] * parsed["fraction_above_nominal"]
            parsed["above_count_per_ls"] = parsed["above_count"] / parsed["lumisection_count"]
            rows.append(parsed)
    return rows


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


def rows_for_side(summary_rows: list[dict[str, object]], side: str) -> list[dict[str, object]]:
    return [row for row in summary_rows if row["side"] == side]


def moving_average(values: np.ndarray, width: int = 5) -> np.ndarray:
    if width <= 1:
        return values.astype(float)
    valid = np.isfinite(values)
    numerator = np.convolve(np.where(valid, values, 0.0), np.ones(width), mode="same")
    denominator = np.convolve(valid.astype(float), np.ones(width), mode="same")
    return np.divide(numerator, denominator, out=np.full_like(values, np.nan), where=denominator > 0.0)


def make_plot(
    summary_rows: list[dict[str, object]],
    histograms: dict[tuple[str, str], dict[str, np.ndarray]],
    output: Path,
    ratio_denominator_min: float,
) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.2))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
        ax.grid(True, alpha=0.28)

    ax = axes[0, 0]
    for side, spec in SIDES.items():
        rows = rows_for_side(summary_rows, side)
        x = np.asarray([row["lumi_axis_median"] for row in rows], dtype=float)
        y = 100.0 * np.asarray([row["fraction_above_nominal"] for row in rows], dtype=float)
        yerr = 100.0 * np.asarray([row["fraction_above_nominal_stat_unc"] for row in rows], dtype=float)
        ax.errorbar(
            x,
            y,
            yerr=yerr,
            marker=spec["marker"],
            color=spec["color"],
            linewidth=2.2,
            capsize=3,
            label=f"ZDC {side}",
        )
    ax.set_title("Above-nominal fraction grows with OMS inst lumi")
    ax.set_xlabel("median OMS avg inst lumi [10^33 cm^-2 s^-1]")
    ax.set_ylabel("events above nominal cut [%]")
    ax.legend(fontsize=9)

    ax = axes[0, 1]
    for side, spec in SIDES.items():
        rows = rows_for_side(summary_rows, side)
        x = np.asarray([row["lumi_axis_median"] for row in rows], dtype=float)
        y = np.asarray([row["above_count_per_ls"] for row in rows], dtype=float)
        ax.plot(
            x,
            y,
            marker=spec["marker"],
            color=spec["color"],
            linewidth=2.2,
            label=f"ZDC {side}",
        )
        ratio = y[-1] / y[0] if y[0] else float("nan")
        if math.isfinite(ratio):
            ax.annotate(
                f"Q5/Q1 = {ratio:.2f}x",
                xy=(x[-1], y[-1]),
                xytext=(-86, 14 if side == "plus" else -24),
                textcoords="offset points",
                color=spec["color"],
                fontsize=9,
                arrowprops={"arrowstyle": "->", "color": spec["color"], "lw": 1.0},
            )
    ax.set_title("Absolute tail yield per lumisection")
    ax.set_xlabel("median OMS avg inst lumi [10^33 cm^-2 s^-1]")
    ax.set_ylabel("above-cut events / LS")
    ax.legend(fontsize=9)

    for side, ax in [("plus", axes[1, 0]), ("minus", axes[1, 1])]:
        q1 = histograms[(side, "q1")]
        q5 = histograms[(side, "q5")]
        rows = rows_for_side(summary_rows, side)
        q1_ls = next(row["lumisection_count"] for row in rows if row["lumi_bin"] == "q1")
        q5_ls = next(row["lumisection_count"] for row in rows if row["lumi_bin"] == "q5")
        centers = q1["center"]
        q1_rate = q1["count"] / float(q1_ls)
        q5_rate = q5["count"] / float(q5_ls)
        valid = (q1["count"] >= ratio_denominator_min) & (centers >= -100.0) & (centers <= 5000.0)
        ratio = np.divide(q5_rate, q1_rate, out=np.full_like(q5_rate, np.nan), where=q1_rate > 0.0)
        smoothed_ratio = moving_average(np.where(valid, ratio, np.nan), width=5)
        ax.plot(centers[valid], ratio[valid], color=SIDES[side]["color"], linewidth=1.0, alpha=0.25)
        ax.plot(
            centers[valid],
            smoothed_ratio[valid],
            color=SIDES[side]["color"],
            linewidth=2.4,
            label="5-bin smoothed ratio",
        )
        ax.axhline(1.0, color="#222222", linestyle="--", linewidth=1.0)
        ax.axvline(SIDES[side]["nominal_cut_gev"], color="#222222", linestyle=":", linewidth=1.3)
        ax.text(
            SIDES[side]["nominal_cut_gev"] + 60.0,
            0.55,
            f"nominal {SIDES[side]['nominal_cut_gev']:.0f} GeV",
            fontsize=8,
            color="#333333",
        )
        ax.set_title(f"Q5/Q1 spectrum ratio: ZDC {side}")
        ax.set_xlabel("offline ZDC sum [GeV]")
        ax.set_ylabel("Q5 / Q1 counts per LS")
        ax.set_xlim(-100, 5000)
        ax.set_ylim(0.3, 6.0)
        ax.legend(fontsize=8, loc="upper right")

    fig.suptitle(
        "ZDC Tail-Yield Dependence on OMS Instantaneous Luminosity",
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
    summary_rows = read_summary(args.summary_csv)
    histograms = read_histograms(args.histogram_csv)
    make_plot(summary_rows, histograms, args.output, args.ratio_denominator_min)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
