#!/usr/bin/env python3
"""Check offline ZDC 1n cut stability versus lumisection luminosity.

This diagnostic uses event-level offline ZDC sums and by-lumisection
luminosity. It estimates the side-specific 0n/1n valley position in quantile
bins of lumisection luminosity, then compares that proxy with the nominal
offline cuts.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from array import array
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
DERIVED_DIR = RUN_DIR / "derived_datasets"
DEFAULT_ROOT = (
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-16"
    / "produced_skims"
    / "zerobias_control_event_slim.root"
)
DEFAULT_LUMI = (
    RUN_DIR
    / "parallel_agents"
    / "remote_bril_good_zdc_lumi"
    / "good_zdc_lumi_hfet_raw_byls.csv"
)
DEFAULT_OUT_DIR = DERIVED_DIR / "zdc_cut_lumi_stability"
DEFAULT_PLOT_DIR = WORKDIR / "plots" / "figure_070_072"
DEFAULT_OUTPUT_STEM = "zdc_cut_lumi_stability"

SIDES = {
    "plus": {
        "branch": "ZDCsumPlus",
        "nominal_cut_gev": 1100.0,
        "valley_window_gev": (600.0, 1800.0),
        "color": "#3f73a8",
    },
    "minus": {
        "branch": "ZDCsumMinus",
        "nominal_cut_gev": 1000.0,
        "valley_window_gev": (500.0, 1700.0),
        "color": "#b64f65",
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root-input", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--lumi-csv", type=Path, default=DEFAULT_LUMI)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--plot-dir", type=Path, default=DEFAULT_PLOT_DIR)
    parser.add_argument("--output-stem", default=DEFAULT_OUTPUT_STEM)
    parser.add_argument(
        "--lumi-mode",
        choices=["bril_recorded", "oms_inst_avg", "oms_inst_init", "oms_inst_end"],
        default="bril_recorded",
        help="Column/source to use for the lumisection luminosity axis.",
    )
    parser.add_argument("--tree-name", default="Tree")
    parser.add_argument("--bin-width-gev", type=float, default=50.0)
    parser.add_argument("--hist-min-gev", type=float, default=-500.0)
    parser.add_argument("--hist-max-gev", type=float, default=5000.0)
    parser.add_argument(
        "--smooth-bins",
        type=int,
        default=5,
        help="Odd/even moving-average width, in histogram bins, for valley finding.",
    )
    parser.add_argument(
        "--n-lumi-bins",
        type=int,
        default=3,
        help="Number of equal-occupancy unique-lumisection luminosity bins.",
    )
    return parser.parse_args()


def read_lumi(path: Path, mode: str) -> dict[tuple[int, int], float]:
    out: dict[tuple[int, int], float] = {}
    with path.open(newline="") as handle:
        if mode == "bril_recorded":
            cleaned_lines = []
            for line in handle:
                if line.startswith("#run:"):
                    cleaned_lines.append(line[1:])
                elif line.startswith("#"):
                    continue
                else:
                    cleaned_lines.append(line)
            rows = csv.reader(cleaned_lines)
            header = next(rows, None)
            if not header:
                return out
            recorded_index = header.index("recorded(/nb)")
            for row in rows:
                if not row:
                    continue
                try:
                    run = int(row[0].split(":")[0])
                    lumi = int(row[1].split(":")[0])
                    value = float(row[recorded_index])
                except (IndexError, TypeError, ValueError):
                    continue
                out[(run, lumi)] = value
        else:
            column_by_mode = {
                "oms_inst_avg": "avg_inst_lumi_1e33_cm2_s",
                "oms_inst_init": "init_lumi_1e33_cm2_s",
                "oms_inst_end": "end_lumi_1e33_cm2_s",
            }
            column = column_by_mode[mode]
            rows = csv.DictReader(handle)
            for row in rows:
                try:
                    run = int(row["run"])
                    lumi = int(row["lumi"])
                    value = float(row[column])
                except (KeyError, TypeError, ValueError):
                    continue
                if math.isfinite(value):
                    out[(run, lumi)] = value
    return out


def lumi_axis_label(mode: str) -> str:
    if mode == "bril_recorded":
        return "median recorded lumi per LS [nb^-1]"
    if mode == "oms_inst_avg":
        return "median OMS avg inst lumi [10^33 cm^-2 s^-1]"
    if mode == "oms_inst_init":
        return "median OMS init inst lumi [10^33 cm^-2 s^-1]"
    return "median OMS end inst lumi [10^33 cm^-2 s^-1]"


def lumi_source_label(mode: str) -> str:
    if mode == "bril_recorded":
        return "HFET raw BRIL recorded(/nb), per lumisection"
    if mode == "oms_inst_avg":
        return "OMS lumisections, average of init_lumi and end_lumi"
    if mode == "oms_inst_init":
        return "OMS lumisections, init_lumi"
    return "OMS lumisections, end_lumi"


def get_branch_type(tree: ROOT.TTree, branch: str) -> str:
    obj = tree.GetBranch(branch)
    if not obj:
        return ""
    leaf = obj.GetLeaf(branch) or obj.GetListOfLeaves().At(0)
    return str(leaf.GetTypeName())


def read_events(root_input: Path, tree_name: str, lumi_by_ls: dict[tuple[int, int], float]) -> dict[str, object]:
    root_file = ROOT.TFile.Open(str(root_input))
    if not root_file or root_file.IsZombie():
        raise RuntimeError(f"Could not open ROOT input: {root_input}")
    tree = root_file.Get(tree_name)
    if not tree:
        root_file.Close()
        raise RuntimeError(f"Missing tree {tree_name} in {root_input}")

    required = ["Run", "Lumi", SIDES["plus"]["branch"], SIDES["minus"]["branch"]]
    missing = [name for name in required if not tree.GetBranch(name)]
    if missing:
        root_file.Close()
        raise RuntimeError(f"Missing required branches in {root_input}: {missing}")

    tree.SetBranchStatus("*", 0)
    for name in required:
        tree.SetBranchStatus(name, 1)

    run = array("i", [0])
    lumi = array("i", [0])
    plus = array("f", [0.0])
    minus = array("f", [0.0])
    tree.SetBranchAddress("Run", run)
    tree.SetBranchAddress("Lumi", lumi)
    tree.SetBranchAddress(SIDES["plus"]["branch"], plus)
    tree.SetBranchAddress(SIDES["minus"]["branch"], minus)

    recorded_lumi: list[float] = []
    zdc_plus: list[float] = []
    zdc_minus: list[float] = []
    ls_keys: list[tuple[int, int]] = []
    missing_lumi_rows = 0
    nonfinite_rows = 0
    entries = int(tree.GetEntries())
    for entry in range(entries):
        tree.GetEntry(entry)
        key = (int(run[0]), int(lumi[0]))
        recorded = lumi_by_ls.get(key)
        if recorded is None:
            missing_lumi_rows += 1
            continue
        plus_value = float(plus[0])
        minus_value = float(minus[0])
        if not (math.isfinite(plus_value) and math.isfinite(minus_value)):
            nonfinite_rows += 1
            continue
        recorded_lumi.append(recorded)
        zdc_plus.append(plus_value)
        zdc_minus.append(minus_value)
        ls_keys.append(key)

    root_file.Close()
    return {
        "entries": entries,
        "recorded_lumi": np.asarray(recorded_lumi, dtype=float),
        "zdc_plus": np.asarray(zdc_plus, dtype=float),
        "zdc_minus": np.asarray(zdc_minus, dtype=float),
        "ls_keys": ls_keys,
        "missing_lumi_rows": missing_lumi_rows,
        "nonfinite_rows": nonfinite_rows,
    }


def moving_average(values: np.ndarray, width: int) -> np.ndarray:
    width = max(1, int(width))
    if width == 1:
        return values.astype(float)
    left = width // 2
    right = width - 1 - left
    padded = np.pad(values.astype(float), (left, right), mode="edge")
    return np.convolve(padded, np.ones(width) / width, mode="valid")


def quantile(values: np.ndarray, fraction: float) -> float:
    if values.size == 0:
        return float("nan")
    return float(np.quantile(values, fraction, method="linear"))


def lumi_quantile_bins(
    ls_keys: list[tuple[int, int]],
    lumi_by_ls: dict[tuple[int, int], float],
    n_lumi_bins: int,
) -> list[dict[str, object]]:
    if n_lumi_bins < 2:
        raise RuntimeError("--n-lumi-bins must be at least 2")
    unique_keys = sorted(
        {key for key in ls_keys if key in lumi_by_ls},
        key=lambda key: (lumi_by_ls[key], key[0], key[1]),
    )
    if len(unique_keys) < n_lumi_bins:
        raise RuntimeError(
            f"Need at least {n_lumi_bins} lumisections with luminosity to build quantile bins"
        )

    index_chunks = np.array_split(np.arange(len(unique_keys)), n_lumi_bins)
    key_to_bin: dict[tuple[int, int], int] = {}
    labels: list[str] = []
    names: list[str] = []
    for index in range(n_lumi_bins):
        if n_lumi_bins == 3:
            name = ["low", "mid", "high"][index]
            label = ["Low lumi", "Middle lumi", "High lumi"][index]
        else:
            name = f"q{index + 1}"
            if index == 0:
                label = "Q1 lowest lumi"
            elif index == n_lumi_bins - 1:
                label = f"Q{index + 1} highest lumi"
            else:
                label = f"Q{index + 1} lumi"
        names.append(name)
        labels.append(label)

    out: list[dict[str, object]] = []
    for index, chunk in enumerate(index_chunks):
        chunk_keys = [unique_keys[int(position)] for position in chunk]
        for key in chunk_keys:
            key_to_bin[key] = index
        chunk_lumi = np.asarray([lumi_by_ls[key] for key in chunk_keys], dtype=float)
        mask = np.asarray([key_to_bin.get(key) == index for key in ls_keys], dtype=bool)
        out.append(
            {
                "name": names[index],
                "label": labels[index],
                "lo": float(np.min(chunk_lumi)),
                "hi": float(np.max(chunk_lumi)),
                "mask": mask,
                "lumisection_keys": set(chunk_keys),
            }
        )
    return out


def build_rows(
    events: dict[str, object],
    lumi_by_ls: dict[tuple[int, int], float],
    bins: np.ndarray,
    smooth_bins: int,
    n_lumi_bins: int,
) -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, dict[str, dict[str, np.ndarray]]]]:
    recorded_lumi = events["recorded_lumi"]
    assert isinstance(recorded_lumi, np.ndarray)
    side_values = {
        "plus": events["zdc_plus"],
        "minus": events["zdc_minus"],
    }
    ls_keys = events["ls_keys"]
    assert isinstance(ls_keys, list)
    lumi_bins = lumi_quantile_bins(ls_keys, lumi_by_ls, n_lumi_bins)
    centers = 0.5 * (bins[:-1] + bins[1:])

    summary_rows: list[dict[str, object]] = []
    hist_rows: list[dict[str, object]] = []
    plot_payload: dict[str, dict[str, dict[str, np.ndarray]]] = {}

    low_valley_by_side: dict[str, float] = {}
    for lumi_bin in lumi_bins:
        mask = lumi_bin["mask"]
        assert isinstance(mask, np.ndarray)
        ls_in_bin = {key for key, keep in zip(ls_keys, mask, strict=False) if keep}
        lumi_values = recorded_lumi[mask]
        for side, spec in SIDES.items():
            values = side_values[side]
            assert isinstance(values, np.ndarray)
            selected = values[mask]
            counts, edges = np.histogram(selected, bins=bins)
            smoothed = moving_average(counts, smooth_bins)
            window_lo, window_hi = spec["valley_window_gev"]
            window_mask = (centers >= window_lo) & (centers <= window_hi)
            if not np.any(window_mask):
                raise RuntimeError(f"No histogram bins in valley window for {side}")
            valley_index_local = int(np.argmin(smoothed[window_mask]))
            valley = float(centers[window_mask][valley_index_local])
            low_valley_by_side.setdefault(side, valley)
            nominal = float(spec["nominal_cut_gev"])
            above = int(np.count_nonzero(selected >= nominal))
            event_count = int(selected.size)
            fraction = above / event_count if event_count else float("nan")
            fraction_unc = math.sqrt(fraction * (1.0 - fraction) / event_count) if event_count else float("nan")

            summary_rows.append(
                {
                    "lumi_bin": lumi_bin["name"],
                    "lumi_bin_label": lumi_bin["label"],
                    "side": side,
                    "event_count": event_count,
                    "lumisection_count": len(ls_in_bin),
                    "lumi_axis_min": float(np.min(lumi_values)) if lumi_values.size else float("nan"),
                    "lumi_axis_median": float(np.median(lumi_values)) if lumi_values.size else float("nan"),
                    "lumi_axis_max": float(np.max(lumi_values)) if lumi_values.size else float("nan"),
                    "nominal_cut_gev": nominal,
                    "valley_proxy_gev": valley,
                    "delta_valley_minus_nominal_gev": valley - nominal,
                    "shift_vs_low_lumi_valley_gev": valley - low_valley_by_side[side],
                    "fraction_above_nominal": fraction,
                    "fraction_above_nominal_stat_unc": fraction_unc,
                    "q50_gev": quantile(selected, 0.50),
                    "q95_gev": quantile(selected, 0.95),
                    "q99_gev": quantile(selected, 0.99),
                    "valley_window_gev": f"{window_lo:g}-{window_hi:g}",
                    "histogram_bin_width_gev": float(edges[1] - edges[0]),
                    "smoothing_bins": int(smooth_bins),
                }
            )

            for lo, hi, count in zip(edges[:-1], edges[1:], counts, strict=True):
                hist_rows.append(
                    {
                        "lumi_bin": lumi_bin["name"],
                        "lumi_bin_label": lumi_bin["label"],
                        "side": side,
                        "bin_low_gev": float(lo),
                        "bin_high_gev": float(hi),
                        "count": int(count),
                    }
                )

            plot_payload.setdefault(side, {})[str(lumi_bin["name"])] = {
                "centers": centers,
                "counts": counts,
                "smoothed": smoothed,
                "selected": selected,
            }

    return summary_rows, hist_rows, plot_payload


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def make_plot(
    path: Path,
    summary_rows: list[dict[str, object]],
    plot_payload: dict[str, dict[str, dict[str, np.ndarray]]],
    x_axis_label: str,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lumi_bin_order: list[str] = []
    labels: dict[str, str] = {}
    for row in summary_rows:
        name = str(row["lumi_bin"])
        if name not in labels:
            lumi_bin_order.append(name)
            labels[name] = str(row.get("lumi_bin_label", name))
    palette = ["#315f56", "#4b9087", "#977c35", "#c98742", "#b64f65", "#7258a1", "#4f78b6"]
    colors = {
        name: palette[index % len(palette)]
        for index, name in enumerate(lumi_bin_order)
    }

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.0))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
        ax.grid(True, alpha=0.25)

    for side, ax in [("plus", axes[0, 0]), ("minus", axes[0, 1])]:
        nominal = SIDES[side]["nominal_cut_gev"]
        ax.axvline(nominal, color="#111111", linestyle="--", linewidth=1.2, label=f"nominal {nominal:g} GeV")
        for lumi_bin in lumi_bin_order:
            payload = plot_payload[side][lumi_bin]
            centers = payload["centers"]
            counts = payload["counts"].astype(float)
            smoothed = payload["smoothed"]
            area = counts.sum()
            scale = 1.0 / area if area else 1.0
            ax.step(centers, counts * scale, where="mid", color=colors[lumi_bin], alpha=0.25)
            ax.plot(centers, smoothed * scale, color=colors[lumi_bin], linewidth=1.9, label=labels[lumi_bin])
            row = next(row for row in summary_rows if row["side"] == side and row["lumi_bin"] == lumi_bin)
            valley = float(row["valley_proxy_gev"])
            valley_y = float(np.interp(valley, centers, smoothed * scale))
            ax.scatter([valley], [valley_y], color=colors[lumi_bin], s=28, zorder=4)
        ax.set_xlim(-200, 5000)
        ax.set_yscale("log")
        ax.set_ylim(bottom=1e-7)
        ax.set_title(f"ZDC {side}: spectra by LS-lumi quantile bin")
        ax.set_xlabel("offline ZDC sum [GeV]")
        ax.set_ylabel("events / bin, normalized")
        ax.legend(fontsize=8)

    ax = axes[1, 0]
    for side, marker in [("plus", "o"), ("minus", "s")]:
        rows = [row for row in summary_rows if row["side"] == side]
        x = [float(row["lumi_axis_median"]) for row in rows]
        y = [float(row["valley_proxy_gev"]) for row in rows]
        ax.plot(x, y, marker=marker, linewidth=2, label=f"{side} valley proxy")
        ax.axhline(SIDES[side]["nominal_cut_gev"], linestyle="--", linewidth=1, alpha=0.55)
    ax.set_title("Valley proxy versus LS luminosity")
    ax.set_xlabel(x_axis_label)
    ax.set_ylabel("valley proxy [GeV]")
    ax.legend(fontsize=8)

    ax = axes[1, 1]
    for side, marker in [("plus", "o"), ("minus", "s")]:
        rows = [row for row in summary_rows if row["side"] == side]
        x = [float(row["lumi_axis_median"]) for row in rows]
        y = [100.0 * float(row["fraction_above_nominal"]) for row in rows]
        yerr = [100.0 * float(row["fraction_above_nominal_stat_unc"]) for row in rows]
        ax.errorbar(x, y, yerr=yerr, marker=marker, linewidth=2, capsize=3, label=f"{side} above nominal")
    ax.set_title("Fraction above nominal 1n cut")
    ax.set_xlabel(x_axis_label)
    ax.set_ylabel("events above cut [%]")
    ax.legend(fontsize=8)

    fig.suptitle("Offline ZDC 1n Cut Stability vs Lumisection Luminosity", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(path, dpi=180, facecolor="white", edgecolor="white")
    plt.close(fig)
    with Image.open(path) as image:
        image.convert("RGB").save(path)


def main() -> int:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.plot_dir.mkdir(parents=True, exist_ok=True)

    lumi_by_ls = read_lumi(args.lumi_csv, args.lumi_mode)
    events = read_events(args.root_input, args.tree_name, lumi_by_ls)
    recorded_lumi = events["recorded_lumi"]
    assert isinstance(recorded_lumi, np.ndarray)
    if recorded_lumi.size == 0:
        raise RuntimeError("No ROOT events could be joined to lumisection luminosity")

    bins = np.arange(args.hist_min_gev, args.hist_max_gev + args.bin_width_gev, args.bin_width_gev)
    summary_rows, hist_rows, plot_payload = build_rows(
        events=events,
        lumi_by_ls=lumi_by_ls,
        bins=bins,
        smooth_bins=args.smooth_bins,
        n_lumi_bins=args.n_lumi_bins,
    )

    summary_csv = args.out_dir / f"{args.output_stem}_summary.csv"
    hist_csv = args.out_dir / f"{args.output_stem}_histograms.csv"
    summary_json = args.out_dir / f"{args.output_stem}_summary.json"
    plot_png = args.plot_dir / f"{args.output_stem}_dashboard.png"

    write_csv(summary_csv, summary_rows)
    write_csv(hist_csv, hist_rows)
    make_plot(plot_png, summary_rows, plot_payload, lumi_axis_label(args.lumi_mode))

    by_side = {
        side: [row for row in summary_rows if row["side"] == side]
        for side in SIDES
    }
    payload = {
        "inputs": {
            "root_input": str(args.root_input),
            "tree_name": args.tree_name,
            "lumi_csv": str(args.lumi_csv),
            "lumi_mode": args.lumi_mode,
            "lumi_source": lumi_source_label(args.lumi_mode),
        },
        "outputs": {
            "summary_csv": str(summary_csv),
            "histogram_csv": str(hist_csv),
            "plot_png": str(plot_png),
        },
        "method": {
            "lumi_binning": (
                f"{args.n_lumi_bins} equal-occupancy quantile bins of unique lumisections "
                "present in the ZeroBias control skim"
            ),
            "n_lumi_bins": args.n_lumi_bins,
            "lumi_bin_ranges": [
                {
                    "lumi_bin": row["lumi_bin"],
                    "lumi_bin_label": row["lumi_bin_label"],
                    "lumi_axis_min": row["lumi_axis_min"],
                    "lumi_axis_median": row["lumi_axis_median"],
                    "lumi_axis_max": row["lumi_axis_max"],
                    "lumisection_count": row["lumisection_count"],
                }
                for row in summary_rows
                if row["side"] == "plus"
            ],
            "lumi_axis_label": lumi_axis_label(args.lumi_mode),
            "histogram_range_gev": [args.hist_min_gev, args.hist_max_gev],
            "histogram_bin_width_gev": args.bin_width_gev,
            "smoothing": f"{args.smooth_bins}-bin moving average for valley finding",
            "plus_valley_window_gev": list(SIDES["plus"]["valley_window_gev"]),
            "minus_valley_window_gev": list(SIDES["minus"]["valley_window_gev"]),
            "nominal_cuts_gev": {
                side: SIDES[side]["nominal_cut_gev"]
                for side in SIDES
            },
        },
        "counts": {
            "root_entries": events["entries"],
            "events_joined_to_lumi_with_finite_zdc": int(recorded_lumi.size),
            "events_missing_lumi": events["missing_lumi_rows"],
            "events_nonfinite_zdc": events["nonfinite_rows"],
            "unique_lumisections_joined": len(set(events["ls_keys"])),
        },
        "result": {
            side: {
                "low_lumi_valley_proxy_gev": by_side[side][0]["valley_proxy_gev"],
                "high_lumi_valley_proxy_gev": by_side[side][-1]["valley_proxy_gev"],
                "high_minus_low_valley_shift_gev": by_side[side][-1]["shift_vs_low_lumi_valley_gev"],
                "low_lumi_fraction_above_nominal": by_side[side][0]["fraction_above_nominal"],
                "high_lumi_fraction_above_nominal": by_side[side][-1]["fraction_above_nominal"],
            }
            for side in SIDES
        },
        "caveats": [
            "This is an offline-ZDC-sum ZeroBias control diagnostic, not an online firmware-count threshold result.",
            "The valley proxy is a histogram minimum in a fixed side-specific cut window after light smoothing.",
            "For final analysis use, rerun the same calculation on the accepted full ZDC-trigger denominator sample.",
        ],
    }
    summary_json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")

    print(json.dumps(payload["result"], indent=2, sort_keys=True))
    print(f"wrote {summary_csv}")
    print(f"wrote {hist_csv}")
    print(f"wrote {summary_json}")
    print(f"wrote {plot_png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
