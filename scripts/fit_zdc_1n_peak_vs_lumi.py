#!/usr/bin/env python3
"""Fit the offline ZDC 1n peak versus OMS instantaneous luminosity.

This reuses the diagnostic 1n Gaussian fit setup from
plots/figure_006/make_figure_006.py:

- ZDCsumPlus:  fit range 1400-3400 GeV, initial mean 2500 GeV
- ZDCsumMinus: fit range 1400-3800 GeV, initial mean 2600 GeV

The fit is applied independently in each OMS luminosity quantile bin.
"""

from __future__ import annotations

import argparse
import csv
import json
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
import ROOT
from PIL import Image


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DEFAULT_DATA_DIR = RUN_DIR / "derived_datasets" / "zdc_cut_oms_inst_lumi_stability"
DEFAULT_SUMMARY = DEFAULT_DATA_DIR / "zdc_cut_oms_inst_lumi_stability_5bins_summary.csv"
DEFAULT_HIST = DEFAULT_DATA_DIR / "zdc_cut_oms_inst_lumi_stability_5bins_histograms.csv"
DEFAULT_OUT_DIR = DEFAULT_DATA_DIR
DEFAULT_PLOT_DIR = WORKDIR / "plots" / "figure_070_072"
DEFAULT_OUTPUT_STEM = "zdc_1n_peak_fit_oms_inst_lumi_5bins"

SIDES = {
    "plus": {
        "fit_range_gev": (1400.0, 3400.0),
        "mean0_gev": 2500.0,
        "nominal_cut_gev": 1100.0,
        "color": "#2f78b7",
        "marker": "o",
    },
    "minus": {
        "fit_range_gev": (1400.0, 3800.0),
        "mean0_gev": 2600.0,
        "nominal_cut_gev": 1000.0,
        "color": "#d9791f",
        "marker": "s",
    },
}

PALETTE = ["#315f56", "#4b9087", "#977c35", "#c98742", "#b64f65"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary-csv", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--histogram-csv", type=Path, default=DEFAULT_HIST)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--plot-dir", type=Path, default=DEFAULT_PLOT_DIR)
    parser.add_argument("--output-stem", default=DEFAULT_OUTPUT_STEM)
    return parser.parse_args()


def read_summary(path: Path) -> dict[tuple[str, str], dict[str, object]]:
    out: dict[tuple[str, str], dict[str, object]] = {}
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            parsed: dict[str, object] = dict(row)
            for key in [
                "event_count",
                "lumisection_count",
                "lumi_axis_min",
                "lumi_axis_median",
                "lumi_axis_max",
                "fraction_above_nominal",
            ]:
                parsed[key] = float(parsed[key])
            out[(str(row["side"]), str(row["lumi_bin"]))] = parsed
    return out


def read_histograms(path: Path) -> dict[tuple[str, str], dict[str, np.ndarray]]:
    buckets: dict[tuple[str, str], dict[str, list[float]]] = {}
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row["side"], row["lumi_bin"])
            bucket = buckets.setdefault(key, {"low": [], "high": [], "count": []})
            bucket["low"].append(float(row["bin_low_gev"]))
            bucket["high"].append(float(row["bin_high_gev"]))
            bucket["count"].append(float(row["count"]))
    return {
        key: {name: np.asarray(values, dtype=float) for name, values in bucket.items()}
        for key, bucket in buckets.items()
    }


def lumi_bin_order(summary: dict[tuple[str, str], dict[str, object]]) -> list[str]:
    names = {key[1] for key in summary}
    return sorted(names, key=lambda name: int(name[1:]) if name.startswith("q") else 999)


def make_root_hist(name: str, payload: dict[str, np.ndarray]):
    lows = payload["low"]
    highs = payload["high"]
    counts = payload["count"]
    if lows.size == 0:
        raise RuntimeError(f"No histogram bins for {name}")
    bin_edges = np.concatenate([lows, [highs[-1]]]).astype(float)
    hist = ROOT.TH1D(name, "", int(counts.size), bin_edges)
    for idx, value in enumerate(counts, start=1):
        hist.SetBinContent(idx, float(value))
        hist.SetBinError(idx, math.sqrt(value) if value > 0.0 else 1.0)
    return hist


def fit_1n_peak(hist, side: str, fit_name: str) -> dict[str, object]:
    spec = SIDES[side]
    lo, hi = spec["fit_range_gev"]
    amp0 = max(
        hist.GetBinContent(hist.FindBin(x))
        for x in range(int(lo), int(hi), max(1, int(hist.GetBinWidth(1))))
    )
    func = ROOT.TF1(fit_name, "gaus", lo, hi)
    func.SetParameters(max(amp0, 1.0), spec["mean0_gev"], 700.0)
    func.SetParLimits(0, 0.1, max(amp0 * 10.0, 1.0))
    func.SetParLimits(1, lo, hi)
    func.SetParLimits(2, 100.0, max(hi - lo, 100.0))
    status = int(hist.Fit(func, "QNRB", "", lo, hi))
    mean = float(func.GetParameter(1))
    sigma = abs(float(func.GetParameter(2)))
    sigma_upper = hi - lo
    touches_boundary = (
        (mean - lo) < 1.0
        or (hi - mean) < 1.0
        or (sigma - 100.0) < 1.0
        or (sigma_upper - sigma) < 1.0
    )
    valid = status == 0 and lo <= mean <= hi and 100.0 <= sigma <= sigma_upper and not touches_boundary
    return {
        "fit_range_gev": [lo, hi],
        "status": status,
        "diagnostic_status": "ok" if valid else "limited_or_not_converged",
        "valid_fit": bool(valid),
        "amplitude": float(func.GetParameter(0)),
        "amplitude_err": float(func.GetParError(0)),
        "mean_gev": mean,
        "mean_err_gev": float(func.GetParError(1)),
        "sigma_gev": sigma,
        "sigma_err_gev": float(func.GetParError(2)),
        "chi2": float(func.GetChisquare()),
        "ndf": int(func.GetNDF()),
        "chi2_ndf": float(func.GetChisquare() / func.GetNDF()) if func.GetNDF() > 0 else float("nan"),
        "function": func,
    }


def evaluate_func(func, x_values: np.ndarray) -> np.ndarray:
    return np.asarray([float(func.Eval(float(x))) for x in x_values], dtype=float)


def fit_all(
    summary: dict[tuple[str, str], dict[str, object]],
    histograms: dict[tuple[str, str], dict[str, np.ndarray]],
) -> tuple[list[dict[str, object]], dict[tuple[str, str], dict[str, np.ndarray]]]:
    ROOT.gROOT.SetBatch(True)
    rows: list[dict[str, object]] = []
    curves: dict[tuple[str, str], dict[str, np.ndarray]] = {}
    first_mean: dict[str, float] = {}

    for lumi_bin in lumi_bin_order(summary):
        for side in ["plus", "minus"]:
            info = summary[(side, lumi_bin)]
            hist = make_root_hist(f"h_1n_{side}_{lumi_bin}", histograms[(side, lumi_bin)])
            fit = fit_1n_peak(hist, side, f"fit_1n_{side}_{lumi_bin}")
            first_mean.setdefault(side, float(fit["mean_gev"]))
            lo, hi = fit["fit_range_gev"]
            x_fit = np.linspace(float(lo), float(hi), 240)
            curves[(side, lumi_bin)] = {
                "x": x_fit,
                "y": evaluate_func(fit["function"], x_fit),
            }
            row = {
                "lumi_bin": lumi_bin,
                "lumi_bin_label": info["lumi_bin_label"],
                "side": side,
                "event_count": int(float(info["event_count"])),
                "lumisection_count": int(float(info["lumisection_count"])),
                "lumi_axis_min": float(info["lumi_axis_min"]),
                "lumi_axis_median": float(info["lumi_axis_median"]),
                "lumi_axis_max": float(info["lumi_axis_max"]),
                "fit_range_gev": f"{float(lo):g}-{float(hi):g}",
                "status": fit["status"],
                "diagnostic_status": fit["diagnostic_status"],
                "valid_fit": fit["valid_fit"],
                "amplitude": fit["amplitude"],
                "amplitude_err": fit["amplitude_err"],
                "mean_gev": fit["mean_gev"],
                "mean_err_gev": fit["mean_err_gev"],
                "sigma_gev": fit["sigma_gev"],
                "sigma_err_gev": fit["sigma_err_gev"],
                "chi2": fit["chi2"],
                "ndf": fit["ndf"],
                "chi2_ndf": fit["chi2_ndf"],
                "mean_shift_vs_q1_gev": float(fit["mean_gev"]) - first_mean[side],
            }
            rows.append(row)
    return rows, curves


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def make_plot(
    path: Path,
    summary: dict[tuple[str, str], dict[str, object]],
    histograms: dict[tuple[str, str], dict[str, np.ndarray]],
    fit_rows: list[dict[str, object]],
    fit_curves: dict[tuple[str, str], dict[str, np.ndarray]],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lumi_bins = lumi_bin_order(summary)
    labels = {lumi_bin: str(summary[("plus", lumi_bin)]["lumi_bin_label"]) for lumi_bin in lumi_bins}
    colors = {lumi_bin: PALETTE[index % len(PALETTE)] for index, lumi_bin in enumerate(lumi_bins)}

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.2))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
        ax.grid(True, alpha=0.28)

    for side, ax in [("plus", axes[0, 0]), ("minus", axes[0, 1])]:
        nominal = SIDES[side]["nominal_cut_gev"]
        ax.axvline(nominal, color="#222222", linestyle=":", linewidth=1.1, label=f"nominal {nominal:g} GeV")
        fit_lo, fit_hi = SIDES[side]["fit_range_gev"]
        ax.axvspan(fit_lo, fit_hi, color="#999999", alpha=0.08, label="1n fit range")
        for lumi_bin in lumi_bins:
            payload = histograms[(side, lumi_bin)]
            centers = 0.5 * (payload["low"] + payload["high"])
            ls_count = float(summary[(side, lumi_bin)]["lumisection_count"])
            y = payload["count"] / ls_count
            curve = fit_curves[(side, lumi_bin)]
            ax.step(
                centers,
                y,
                where="mid",
                color=colors[lumi_bin],
                alpha=0.45,
                linewidth=1.25,
            )
            ax.plot(
                curve["x"],
                curve["y"] / ls_count,
                color=colors[lumi_bin],
                linewidth=2.2,
                label=labels[lumi_bin],
            )
        ax.set_title(f"ZDC {side}: 1n Gaussian fits by OMS lumi bin")
        ax.set_xlabel("offline ZDC sum [GeV]")
        ax.set_ylabel("events / bin / LS")
        ax.set_xlim(500, 4500)
        ax.set_yscale("log")
        ax.set_ylim(0.05, 20.0)
        ax.legend(fontsize=8)

    ax = axes[1, 0]
    for side, spec in SIDES.items():
        rows = [row for row in fit_rows if row["side"] == side]
        x = np.asarray([float(row["lumi_axis_median"]) for row in rows], dtype=float)
        y = np.asarray([float(row["mean_gev"]) for row in rows], dtype=float)
        yerr = np.asarray([float(row["mean_err_gev"]) for row in rows], dtype=float)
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
    ax.set_title("Fitted 1n peak mean versus OMS inst lumi")
    ax.set_xlabel("median OMS avg inst lumi [10^33 cm^-2 s^-1]")
    ax.set_ylabel("Gaussian mean [GeV]")
    ax.legend(fontsize=9)

    ax = axes[1, 1]
    for side, spec in SIDES.items():
        rows = [row for row in fit_rows if row["side"] == side]
        x = np.asarray([float(row["lumi_axis_median"]) for row in rows], dtype=float)
        y = np.asarray([float(row["sigma_gev"]) for row in rows], dtype=float)
        yerr = np.asarray([float(row["sigma_err_gev"]) for row in rows], dtype=float)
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
    ax.set_title("Fitted 1n peak width versus OMS inst lumi")
    ax.set_xlabel("median OMS avg inst lumi [10^33 cm^-2 s^-1]")
    ax.set_ylabel("Gaussian sigma [GeV]")
    ax.legend(fontsize=9)

    fig.suptitle("Offline ZDC 1n Peak Fit Stability vs OMS Instantaneous Luminosity", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(path, dpi=180, facecolor="white", edgecolor="white")
    plt.close(fig)
    with Image.open(path) as image:
        image.convert("RGB").save(path)


def main() -> int:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.plot_dir.mkdir(parents=True, exist_ok=True)

    summary = read_summary(args.summary_csv)
    histograms = read_histograms(args.histogram_csv)
    fit_rows, fit_curves = fit_all(summary, histograms)

    fit_csv = args.out_dir / f"{args.output_stem}_fits.csv"
    fit_json = args.out_dir / f"{args.output_stem}_summary.json"
    plot_png = args.plot_dir / f"{args.output_stem}_dashboard.png"

    write_csv(fit_csv, fit_rows)
    make_plot(plot_png, summary, histograms, fit_rows, fit_curves)

    by_side = {side: [row for row in fit_rows if row["side"] == side] for side in SIDES}
    payload = {
        "inputs": {
            "summary_csv": str(args.summary_csv),
            "histogram_csv": str(args.histogram_csv),
            "fit_source": "plots/figure_006/make_figure_006.py diagnostic 1n Gaussian fit windows",
        },
        "outputs": {
            "fit_csv": str(fit_csv),
            "plot_png": str(plot_png),
        },
        "method": {
            "model": "single Gaussian over the fixed 1n peak window",
            "fit_windows_gev": {
                side: list(SIDES[side]["fit_range_gev"])
                for side in SIDES
            },
            "initial_means_gev": {
                side: SIDES[side]["mean0_gev"]
                for side in SIDES
            },
            "valid_fit_rule": (
                "ROOT fit status 0, mean and sigma inside configured limits, "
                "and not touching fit-window or sigma boundaries"
            ),
        },
        "result": {
            side: {
                "q1_mean_gev": by_side[side][0]["mean_gev"],
                "q5_mean_gev": by_side[side][-1]["mean_gev"],
                "q5_minus_q1_mean_shift_gev": by_side[side][-1]["mean_shift_vs_q1_gev"],
                "q1_sigma_gev": by_side[side][0]["sigma_gev"],
                "q5_sigma_gev": by_side[side][-1]["sigma_gev"],
                "valid_fit_bins": sum(1 for row in by_side[side] if row["valid_fit"]),
                "total_fit_bins": len(by_side[side]),
            }
            for side in SIDES
        },
        "caveats": [
            "This is a diagnostic single-Gaussian fit to the offline ZDC 1n peak.",
            "The nominal offline threshold is below the fitted 1n peak; this checks peak stability, not a turn-on threshold.",
            "The fit windows and boundary criteria are inherited from the Figure 006 ZDC peak-fit diagnostic.",
        ],
    }
    fit_json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")

    print(json.dumps(payload["result"], indent=2, sort_keys=True))
    print(f"wrote {fit_csv}")
    print(f"wrote {fit_json}")
    print(f"wrote {plot_png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
