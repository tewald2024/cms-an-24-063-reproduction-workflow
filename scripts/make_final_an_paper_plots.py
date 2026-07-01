#!/usr/bin/env python3
"""Build paper-style figures for the rebuilt CMS AN-24-063 analysis note.

The figures in plots/final_an_paper are drawn from machine-readable analysis
sidecars rather than from the earlier dashboard PNGs.
"""

from __future__ import annotations

import csv
import json
import math
import os
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path("tmp/matplotlib-cache").resolve()))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import numpy as np
from matplotlib.colors import LogNorm, Normalize
from matplotlib.patches import Circle, Rectangle


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "plots" / "final_an_paper"


FILES = {
    "xsec": ROOT / "output/analysis_note/final_cross_sections.csv",
    "inputs": ROOT / "output/analysis_note/final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv",
    "raw": ROOT / "output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv",
    "raw_variations": ROOT / "output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_variations.csv",
    "prompt": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_results.csv",
    "prompt_strict": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_audit.csv",
    "prompt_overlay": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_overlay_histograms.csv",
    "prompt_an_style": ROOT / "output/analysis_note/twiki_primary_dls3d_an_style_validation.csv",
    "systematics": ROOT / "output/analysis_note/final_systematics_validation_component_matrix.csv",
    "hf_scan": ROOT / "output/analysis_note/final_hf_threshold_systematic_scan.csv",
    "mc_eff": ROOT / "output/analysis_note/final_mc_efficiency_systematic_sidecar.csv",
    "theory": ROOT / "output/analysis_note/final_theory_comparison_slots.csv",
    "symmetry": ROOT / "output/analysis_note/final_symmetry_ratio_diagnostic.csv",
    "cert": ROOT / "output/analysis_note/final_run_period_certification_json_summary.csv",
    "emd": ROOT / "output/analysis_note/final_emd_pileup_input_promotion_audit.csv",
    "hydjet": ROOT / "output/analysis_note/final_hydjet_contamination_promotion_audit.csv",
    "trigger_lumi": ROOT / "output/analysis_note/final_trigger_lumi_prescale_input_promotion_audit.csv",
    "lumi_prescale_summary": ROOT / "master_agent/real_cern_derivation_run_2026-06-15/derived_datasets/lumi_prescale_promotion/lumi_prescale_official_convention_20260623_summary.json",
    "systematics_correlation_matrix": ROOT / "output/analysis_note/final_systematics_correlation_matrix.csv",
    "systematics_covariance_summary": ROOT / "output/analysis_note/final_systematics_covariance_model_summary.json",
}


TOPOLOGY_LABEL = {
    "Xn0n": r"$Xn0n\ /\ \gamma N$",
    "0nXn": r"$0nXn\ /\ N\gamma$",
}
TOPOLOGY_ORDER = {"Xn0n": 0, "0nXn": 1}
PT_COLORS = {
    "2-5": "#3b75af",
    "5-8": "#d95f02",
    "8-12": "#1b9e77",
}
FIT_MARKERS = {
    "converged": "o",
    "sparse_sideband_counting": "s",
}
FIT_COLORS = {
    "converged": "#2c7fb8",
    "sparse_sideband_counting": "#f03b20",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict:
    with path.open() as handle:
        return json.load(handle)


def f(row: dict[str, str], key: str, default: float = math.nan) -> float:
    value = row.get(key, "")
    if value in ("", "nan", "NaN", "None", None):
        return default
    try:
        return float(value)
    except ValueError:
        return default


def pct(value: float) -> float:
    return 100.0 * value


def pt_label(row: dict[str, str]) -> str:
    if "pt_range_GeV" in row and row["pt_range_GeV"]:
        return row["pt_range_GeV"].replace(".0", "")
    return f"{f(row, 'pt_min_GeV'):g}-{f(row, 'pt_max_GeV'):g}"


def y_label(row: dict[str, str]) -> str:
    if row.get("y_range"):
        return row["y_range"].replace(".0", "")
    return f"[{f(row, 'y_min'):g},{f(row, 'y_max'):g}]"


def y_center(row: dict[str, str]) -> float:
    return 0.5 * (f(row, "y_min") + f(row, "y_max"))


def y_half_width(row: dict[str, str]) -> float:
    return 0.5 * (f(row, "y_max") - f(row, "y_min"))


def sort_key(row: dict[str, str]) -> tuple:
    return (TOPOLOGY_ORDER.get(row.get("topology", ""), 99), f(row, "pt_min_GeV"), f(row, "y_min"))


def bin_label(row: dict[str, str], compact: bool = True) -> str:
    label = f"{pt_label(row)} {y_label(row)}"
    if compact:
        return label.replace(" ", "\n")
    return label


def setup_style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.dpi": 220,
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "legend.fontsize": 8,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linewidth": 0.6,
            "figure.constrained_layout.use": True,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def save(fig: plt.Figure, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{name}.{ext}", bbox_inches="tight")
    plt.close(fig)


def rows_by_topology(rows: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in sorted(rows, key=sort_key):
        grouped[row["topology"]].append(row)
    return grouped


def plot_topology_schematic() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.1), sharex=True, sharey=True)
    panels = [
        (r"$Xn0n\ /\ \gamma N$", "left", "#d95f02"),
        (r"$0nXn\ /\ N\gamma$", "right", "#3b75af"),
    ]
    for ax, (title, neutron_side, color) in zip(axes, panels):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.set_title(title, fontweight="bold", loc="left")

        left = Circle((0.17, 0.52), 0.105, facecolor="#d9ecf7", edgecolor="#386cb0", lw=1.1)
        right = Circle((0.83, 0.52), 0.105, facecolor="#fee0b6", edgecolor="#bf812d", lw=1.1)
        ax.add_patch(left)
        ax.add_patch(right)
        ax.text(0.17, 0.52, "Pb", ha="center", va="center", fontweight="bold")
        ax.text(0.83, 0.52, "Pb", ha="center", va="center", fontweight="bold")

        if neutron_side == "left":
            gamma_start, gamma_end = (0.25, 0.58), (0.72, 0.58)
            neutron_x, gap_x = 0.05, 0.95
            gap_label_x = 0.89
        else:
            gamma_start, gamma_end = (0.75, 0.58), (0.28, 0.58)
            neutron_x, gap_x = 0.95, 0.05
            gap_label_x = 0.11

        wave_x = np.linspace(gamma_start[0], gamma_end[0], 140)
        wave_y = np.linspace(gamma_start[1], gamma_end[1], 140) + 0.018 * np.sin(np.linspace(0, 8 * np.pi, 140))
        ax.plot(wave_x, wave_y, color="#6a3d9a", lw=1.5)
        ax.annotate("", xy=gamma_end, xytext=gamma_start, arrowprops=dict(arrowstyle="->", lw=1.2, color="#6a3d9a"))
        ax.text(0.50, 0.66, r"quasi-real $\gamma$", ha="center", color="#6a3d9a")

        ax.annotate("", xy=(neutron_x, 0.78), xytext=(0.17 if neutron_side == "left" else 0.83, 0.61), arrowprops=dict(arrowstyle="->", lw=1.2, color=color))
        ax.text(neutron_x, 0.84, "ZDC Xn", ha="center", color=color, fontweight="bold")
        ax.text(gap_label_x, 0.20, "0n side\nHF gap", ha="center", va="center", color="#238b45", fontweight="bold")
        ax.plot([gap_x, gap_x], [0.28, 0.72], color="#238b45", lw=2.0, alpha=0.9)

        ax.add_patch(Rectangle((0.43, 0.36), 0.14, 0.09, facecolor="#f7f7f7", edgecolor="#4d4d4d", lw=0.9))
        ax.text(0.50, 0.405, r"$D^{0}+\overline{D}^{0}$", ha="center", va="center")
        ax.annotate("", xy=(0.50, 0.45), xytext=(0.50, 0.55), arrowprops=dict(arrowstyle="->", lw=1.0, color="#4d4d4d"))

    fig.suptitle("Single-sided neutron tag and opposite-side rapidity gap topology", fontweight="bold")
    save(fig, "figure_00_topology_schematic")


def plot_measurement_flow(xsec_rows: list[dict[str, str]]) -> None:
    fig, ax = plt.subplots(figsize=(8.2, 2.05))
    ax.axis("off")

    boxes = [
        ("Certified PbPb UPC data\nGood-ZDC JSON\n62 runs, 25748 LS", 0.105, 0.67, "#e8f1fa"),
        ("Topology and trigger\nsingle-sided ZDC\nopposite HF gap", 0.315, 0.67, "#e8f6ef"),
        ("$D^{0}\\to K\\pi$ candidates\nfinal pT-y bins\nmass fits", 0.525, 0.67, "#fff4df"),
        ("Correction table\nlumi, trigger,\nefficiency, prompt", 0.735, 0.67, "#f4ecf7"),
        (r"$d^{2}\sigma/dp_{\mathrm{T}}dy$" + "\nfinal table\n18/18 bins", 0.525, 0.20, "#f2f2f2"),
    ]

    for text, x, y, color in boxes:
        ax.text(
            x,
            y,
            text,
            ha="center",
            va="center",
            transform=ax.transAxes,
            fontsize=9.8,
            bbox=dict(boxstyle="round,pad=0.42", facecolor=color, edgecolor="#4d4d4d", linewidth=0.8),
        )
    for x0, x1 in [(0.20, 0.255), (0.41, 0.465), (0.62, 0.675)]:
        ax.annotate("", xy=(x1, 0.66), xytext=(x0, 0.66), xycoords=ax.transAxes, arrowprops=dict(arrowstyle="->", lw=1.3))
    ax.annotate("", xy=(0.55, 0.33), xytext=(0.735, 0.53), xycoords=ax.transAxes, arrowprops=dict(arrowstyle="->", lw=1.3))
    ax.annotate("", xy=(0.525, 0.34), xytext=(0.525, 0.52), xycoords=ax.transAxes, arrowprops=dict(arrowstyle="->", lw=1.3))
    nrows = len(xsec_rows)
    ax.text(0.99, 0.05, f"Final result table: {nrows}/18 bins populated", ha="right", transform=ax.transAxes, color="#444444", fontsize=9.5)
    save(fig, "figure_01_measurement_flow")


def plot_run_certification(cert_rows: list[dict[str, str]]) -> None:
    rows = sorted(cert_rows, key=lambda r: f(r, "run_min"))
    fig, axes = plt.subplots(2, 1, figsize=(7.4, 4.0), gridspec_kw={"height_ratios": [1.4, 1.0]})
    ax = axes[0]
    contract_min, contract_max = 374804, 375746
    ax.axvspan(contract_min, contract_max, color="#e6f5d0", alpha=0.65, label="analysis run window")
    labels = []
    colors = ["#80b1d3", "#1b9e77"]
    for i, row in enumerate(rows):
        start = f(row, "run_min")
        end = f(row, "run_max")
        width = end - start
        label = row["json_name"].replace("Cert_Collisions2023HI_374288_375823_", "").replace("_Golden", "")
        labels.append(label)
        ax.barh(i, width, left=start, height=0.45, color=colors[i % len(colors)], edgecolor="#333333", linewidth=0.5)
        ax.text(end + 18, i, f"{int(f(row, 'certified_runs'))} runs, {int(f(row, 'certified_lumisections'))} LS", va="center", fontsize=8)
    ax.set_yticks(range(len(rows)), labels)
    ax.set_xlabel("run number")
    ax.set_title("Certification JSON coverage and selected run window", fontweight="bold")
    ax.legend(frameon=False, loc="lower right")
    ax.set_xlim(min(f(r, "run_min") for r in rows) - 35, max(f(r, "run_max") for r in rows) + 250)

    ax2 = axes[1]
    x = np.arange(len(rows))
    certified_runs = np.array([f(r, "certified_runs") for r in rows])
    certified_ls = np.array([f(r, "certified_lumisections") for r in rows])
    ax2.bar(x - 0.17, certified_runs, width=0.34, color="#80b1d3", label="certified runs")
    ax2.set_ylabel("runs")
    ax2.set_xticks(x, labels, rotation=15, ha="right")
    ax2b = ax2.twinx()
    ax2b.bar(x + 0.17, certified_ls, width=0.34, color="#1b9e77", alpha=0.85, label="certified LS")
    ax2b.set_ylabel("lumisections")
    handles, lab = ax2.get_legend_handles_labels()
    handles2, lab2 = ax2b.get_legend_handles_labels()
    ax2.legend(handles + handles2, lab + lab2, frameon=False, loc="upper right")
    save(fig, "figure_02_run_certification_coverage")


def plot_final_binning_map(rows: list[dict[str, str]]) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.6), sharex=True, sharey=True)
    for ax, topology in zip(axes, ("Xn0n", "0nXn")):
        sub = sorted([r for r in rows if r["topology"] == topology], key=lambda r: (f(r, "pt_min_GeV"), f(r, "y_min")))
        for row in sub:
            y0, y1 = f(row, "y_min"), f(row, "y_max")
            pt0, pt1 = f(row, "pt_min_GeV"), f(row, "pt_max_GeV")
            color = PT_COLORS.get(pt_label(row), "#bdbdbd")
            ax.add_patch(Rectangle((y0, pt0), y1 - y0, pt1 - pt0, facecolor=color, alpha=0.22, edgecolor=color, linewidth=1.5))
            ax.text(0.5 * (y0 + y1), 0.5 * (pt0 + pt1), y_label(row), ha="center", va="center", fontsize=8)
        ax.set_title(TOPOLOGY_LABEL[topology])
        ax.set_xlabel(r"$D^{0}$ rapidity")
        ax.set_xlim(-2.05, 2.05)
        ax.set_ylim(2, 12)
        ax.set_xticks([-2, -1, 0, 1, 2])
        ax.set_yticks([2, 5, 8, 12])
        ax.axvline(0, color="#999999", lw=0.8, ls=":")
    axes[0].set_ylabel(r"$p_{\mathrm{T}}^{D^{0}}$ [GeV]")
    fig.suptitle("Final pT-y binning used for the measurement", fontweight="bold")
    save(fig, "figure_04_final_binning_map")


def plot_cross_sections(rows: list[dict[str, str]]) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.9), sharey=True)
    for ax, topology in zip(axes, ("Xn0n", "0nXn")):
        sub = [r for r in rows if r["topology"] == topology]
        for pt in ("2-5", "5-8", "8-12"):
            group = [r for r in sub if pt_label(r) == pt]
            if not group:
                continue
            group = sorted(group, key=lambda r: f(r, "y_min"))
            x = np.array([y_center(r) for r in group])
            xerr = np.array([y_half_width(r) for r in group])
            y = np.array([f(r, "d2sigma_dpTdy_nb_per_GeV") for r in group])
            stat = np.array([f(r, "stat_unc_nb_per_GeV") for r in group])
            total = np.array([f(r, "total_unc_nb_per_GeV") for r in group])
            color = PT_COLORS[pt]
            ax.errorbar(x, y, yerr=total, xerr=xerr, fmt="o", color=color, ecolor=color, elinewidth=1.3, capsize=2.2, label=rf"${pt}$ GeV total")
            ax.errorbar(x, y, yerr=stat, fmt="none", ecolor="black", elinewidth=0.7, capsize=1.5)
        ax.set_yscale("log")
        ax.set_xlabel(r"$D^{0}$ rapidity bin center")
        ax.set_title(TOPOLOGY_LABEL[topology])
        ax.axvline(0, color="#bbbbbb", lw=0.7)
        ax.set_xlim(-2.15, 2.15)
    axes[0].set_ylabel(r"$d^{2}\sigma/(dp_{\mathrm{T}}dy)$ [nb/GeV]")
    axes[1].legend(loc="lower left", frameon=False)
    fig.suptitle(
        "Corrected cross sections from the final result table\n"
        r"PbPb UPC $\sqrt{s_{\mathrm{NN}}}=5.36$ TeV, $L=1.34~\mathrm{nb}^{-1}$",
        fontweight="bold",
        fontsize=10.5,
    )
    save(fig, "figure_02_final_cross_sections")


def plot_correction_maps(rows: list[dict[str, str]]) -> None:
    rows = sorted(rows, key=sort_key)
    bins = [bin_label(r) for r in rows if r["topology"] == "Xn0n"]
    factors = [
        ("event_efficiency", r"$\epsilon_{\mathrm{evt}}$", Normalize(0.985, 1.0), "viridis"),
        ("d0_efficiency", r"$(A\epsilon)_{D^{0}}$", Normalize(0.02, 0.35), "magma"),
        ("prompt_fraction", r"$f_{\mathrm{prompt}}$", Normalize(0.0, 1.0), "cividis"),
        ("trigger_efficiency", r"$\epsilon_{\mathrm{trig}}$", LogNorm(1e-3, 1.0), "plasma"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(8.0, 5.8))
    for ax, (key, title, norm, cmap) in zip(axes.ravel(), factors):
        matrix = []
        for topology in ("Xn0n", "0nXn"):
            matrix.append([f(r, key) for r in rows if r["topology"] == topology])
        arr = np.array(matrix, dtype=float)
        im = ax.imshow(arr, aspect="auto", norm=norm, cmap=cmap)
        ax.set_yticks([0, 1], [r"$Xn0n$", r"$0nXn$"])
        ax.set_xticks(range(len(bins)), bins, rotation=45, ha="right")
        ax.set_title(title)
        for i in range(arr.shape[0]):
            for j in range(arr.shape[1]):
                value = arr[i, j]
                if key == "trigger_efficiency" and value < 0.01:
                    continue
                label = f"{value:.3g}" if key == "trigger_efficiency" else f"{value:.2f}"
                ax.text(j, i, label, ha="center", va="center", fontsize=6.5, color="white" if norm(value) > 0.55 else "black")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
    fig.suptitle("Correction factors used in the cross-section calculation", fontweight="bold")
    save(fig, "figure_03_correction_factor_maps")


def plot_raw_yields(raw_rows: list[dict[str, str]]) -> None:
    raw_rows = sorted(raw_rows, key=sort_key)
    fig, axes = plt.subplots(2, 1, figsize=(7.4, 5.0), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    x = np.arange(len(raw_rows))
    labels = [bin_label(r) for r in raw_rows]
    entries = np.array([f(r, "entries") for r in raw_rows])
    yields = np.array([f(r, "central_raw_yield") for r in raw_rows])
    stat = np.array([f(r, "central_raw_yield_stat_unc") for r in raw_rows])
    env = np.array([f(r, "raw_yield_systematic_envelope_abs") for r in raw_rows])
    colors = [FIT_COLORS.get(r["fit_status"], "#777777") for r in raw_rows]
    markers = [FIT_MARKERS.get(r["fit_status"], "o") for r in raw_rows]
    axes[0].bar(x, entries, color="#d9d9d9", edgecolor="none", label="Fit-window entries")
    for i, (yy, ee, mm, cc) in enumerate(zip(yields, stat, markers, colors)):
        axes[0].errorbar(i, yy, yerr=ee, fmt=mm, color=cc, ecolor=cc, capsize=2)
    axes[0].set_yscale("log")
    axes[0].set_ylabel("entries / raw yield")
    axes[0].set_title("Raw-yield extraction summary")
    axes[0].legend(frameon=False, loc="upper right")
    axes[1].bar(x, 100 * env / np.maximum(yields, 1e-12), color="#8da0cb", edgecolor="#4d4d4d", linewidth=0.4)
    axes[1].set_ylabel("model env. [%]")
    axes[1].set_xticks(x, labels, rotation=45, ha="right")
    axes[1].set_xlabel("final bin")
    for boundary in [9]:
        axes[0].axvline(boundary - 0.5, color="#999999", lw=0.8)
        axes[1].axvline(boundary - 0.5, color="#999999", lw=0.8)
    custom = [
        plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=FIT_COLORS["converged"], label="converged", markersize=7),
        plt.Line2D([0], [0], marker="s", color="w", markerfacecolor=FIT_COLORS["sparse_sideband_counting"], label="sparse policy", markersize=7),
    ]
    axes[0].legend(handles=custom, frameon=False, loc="upper right")
    save(fig, "figure_04_raw_yield_summary")


def plot_raw_yield_variations(var_rows: list[dict[str, str]]) -> None:
    rows = [r for r in var_rows if r.get("usable_for_envelope", "").lower() == "true" and r.get("is_nominal", "").lower() != "true"]
    groups: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    meta: dict[str, dict[str, str]] = {}
    for row in rows:
        bid = row["bin_id"]
        meta[bid] = row
        group = row.get("variation_group", "other")
        delta = abs(f(row, "delta_yield_vs_nominal_percent"))
        groups[bid][group] = max(groups[bid][group], delta)
    ordered = sorted(meta, key=lambda bid: sort_key(meta[bid]))
    variation_groups = ["mass_scale", "signal_shape", "swapped_component", "background_model", "fit_range", "binning"]
    colors = ["#66c2a5", "#fc8d62", "#8da0cb", "#e78ac3", "#a6d854", "#ffd92f"]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    bottom = np.zeros(len(ordered))
    for group, color in zip(variation_groups, colors):
        vals = np.array([groups[bid].get(group, 0.0) for bid in ordered])
        ax.bar(np.arange(len(ordered)), vals, bottom=bottom, color=color, edgecolor="white", linewidth=0.3, label=group.replace("_", " "))
        bottom += vals
    ax.set_xticks(np.arange(len(ordered)), [bin_label(meta[bid]) for bid in ordered], rotation=45, ha="right")
    ax.set_ylabel("max absolute raw-yield shift [%]\n(stacked by variation family)")
    ax.set_title("Raw-yield systematic variation envelope")
    ax.legend(ncol=3, frameon=False, loc="upper left")
    save(fig, "figure_05_raw_yield_variations")


def plot_prompt(
    rows_inputs: list[dict[str, str]],
    prompt_rows: list[dict[str, str]],
    an_style_rows: list[dict[str, str]],
) -> None:
    inputs = sorted(rows_inputs, key=sort_key)
    logfit = {r["bin_id"]: r for r in prompt_rows if r.get("observable") == "log10_dls3d"}
    x = np.arange(len(inputs))
    y = np.array([f(r, "prompt_fraction") for r in inputs])
    rel = np.array([f(r, "prompt_fraction_rel_unc") for r in inputs])
    err = np.minimum(y * rel, 1.0)
    entries = np.array([f(logfit.get(r["bin_id"], {}), "data_signal_entries", 0.0) for r in inputs])
    colors = ["#3b75af" if r["topology"] == "Xn0n" else "#d95f02" for r in inputs]
    pt_order = {"2-5": 0, "5-8": 1, "8-12": 2}
    y_order = {"[-1,1]": 0, "[-2,-1]": 1, "[-1,0]": 2, "[0,1]": 3, "[1,2]": 4, "[-2,2]": 5}
    an_rows = sorted(an_style_rows, key=lambda r: (pt_order.get(r.get("pt_range_GeV", ""), 99), y_order.get(r.get("y_range", ""), 99)))
    an_x = np.arange(len(an_rows))
    nominal = np.array([f(r, "nominal_signal_entries") for r in an_rows])
    pre_dls3d = np.array([f(r, "pre_dls3d_signal_entries") for r in an_rows])
    loose = np.array([f(r, "loose_signal_entries") for r in an_rows])
    an_labels = [r["pt_range_GeV"] + "\n" + r["y_range"].replace(",", ", ") for r in an_rows]

    fig, axes = plt.subplots(3, 1, figsize=(7.8, 6.8), gridspec_kw={"height_ratios": [1.35, 1.7, 1.0]})
    width = 0.25
    axes[0].bar(an_x - width, nominal, width=width, color="#6baed6", edgecolor="#333333", linewidth=0.35, label="nominal")
    axes[0].bar(an_x, pre_dls3d, width=width, color="#31a354", edgecolor="#333333", linewidth=0.35, label="pre-DLS3D")
    axes[0].bar(an_x + width, loose, width=width, color="none", edgecolor="#636363", linewidth=0.9, hatch="///", label="loose diagnostic")
    axes[0].set_ylabel("signal-window\nentries")
    axes[0].set_title("AN-style merged DLS3D validation and final-bin prompt-fraction propagation")
    axes[0].set_xticks(an_x, an_labels)
    axes[0].legend(frameon=False, ncol=3, loc="upper left")

    axes[1].bar(x, y, color=colors, alpha=0.85, edgecolor="#333333", linewidth=0.4)
    axes[1].errorbar(x, y, yerr=err, fmt="none", ecolor="black", elinewidth=0.7, capsize=2)
    axes[1].set_ylim(0, 1.12)
    axes[1].set_ylabel(r"final-bin $f_{\mathrm{prompt}}$")
    axes[1].set_xticks([])

    axes[2].bar(x, entries, color="#bdbdbd", edgecolor="#666666", linewidth=0.4)
    axes[2].set_yscale("symlog", linthresh=1)
    axes[2].set_ylabel("final-bin\nentries")
    axes[2].set_xticks(x, [bin_label(r) for r in inputs], rotation=45, ha="right")
    for boundary in [9]:
        axes[1].axvline(boundary - 0.5, color="#999999", lw=0.8)
        axes[2].axvline(boundary - 0.5, color="#999999", lw=0.8)
    save(fig, "figure_06_prompt_fraction_summary")


def plot_prompt_assumption_stress(xsec_rows: list[dict[str, str]], prompt_rows: list[dict[str, str]]) -> None:
    rows = sorted(xsec_rows, key=sort_key)
    prompt_by_id = {r["bin_id"]: r for r in prompt_rows}
    x = np.arange(len(rows))
    labels = [bin_label(r) for r in rows]
    inclusive = np.array([f(r, "raw_yield") / f(r, "denominator") for r in rows])
    factors = {
        "nominal rebuilt": np.array([f(r, "prompt_fraction") for r in rows]),
        r"$f_{\mathrm{prompt}}=1$": np.ones(len(rows)),
        r"$p_{\mathrm{T}}$-merged": np.array([f(prompt_by_id[r["bin_id"]], "pt_merged_prompt_fraction") for r in rows]),
        "source-AN high prompt": np.array([f(prompt_by_id[r["bin_id"]], "old_prompt_fraction") for r in rows]),
    }
    values = {name: inclusive * factor for name, factor in factors.items()}
    style = {
        "nominal rebuilt": ("#202124", "o", -0.27),
        r"$f_{\mathrm{prompt}}=1$": ("#3b75af", "s", -0.09),
        r"$p_{\mathrm{T}}$-merged": ("#1b9e77", "^", 0.09),
        "source-AN high prompt": ("#d95f02", "D", 0.27),
    }
    low_mask = factors["nominal rebuilt"] < 0.5

    fig, axes = plt.subplots(2, 1, figsize=(8.2, 6.2), sharex=True, gridspec_kw={"height_ratios": [1.45, 1.0]})
    for name, yvals in values.items():
        color, marker, offset = style[name]
        axes[0].scatter(x + offset, yvals, s=28, marker=marker, color=color, edgecolor="white", linewidth=0.3, label=name, zorder=3)
    axes[0].set_yscale("symlog", linthresh=5.0e4)
    axes[0].set_ylabel(r"$d^2\sigma/dp_{\mathrm{T}}dy$ [nb/GeV]")
    axes[0].set_title("Prompt-fraction stress test: final cross sections under alternate assumptions")
    axes[0].legend(frameon=False, ncol=2, loc="upper right")

    for name, yvals in factors.items():
        color, marker, offset = style[name]
        axes[1].scatter(x + offset, yvals, s=28, marker=marker, color=color, edgecolor="white", linewidth=0.3, zorder=3)
    for xpos in x[low_mask]:
        axes[0].axvspan(xpos - 0.5, xpos + 0.5, color="#f4cccc", alpha=0.35, lw=0)
        axes[1].axvspan(xpos - 0.5, xpos + 0.5, color="#f4cccc", alpha=0.35, lw=0)
    for ax in axes:
        ax.axvline(8.5, color="#777777", lw=0.8, ls=":")
    axes[1].text(0.24, 1.03, r"$Xn0n/\gamma N$", transform=axes[1].transAxes, ha="center", va="bottom", fontsize=8)
    axes[1].text(0.74, 1.03, r"$0nXn/N\gamma$", transform=axes[1].transAxes, ha="center", va="bottom", fontsize=8)
    axes[1].axhline(1.0, color="#555555", lw=0.8, ls="--")
    axes[1].set_ylim(-0.04, 1.14)
    axes[1].set_ylabel("prompt factor\nrelative to inclusive")
    axes[1].set_xticks(x, labels, rotation=45, ha="right")
    axes[1].text(
        0.01,
        0.05,
        r"shaded bins: nominal adopted $f_{\mathrm{prompt}} < 0.5$",
        transform=axes[1].transAxes,
        ha="left",
        va="bottom",
        fontsize=8,
        color="#8a1f11",
    )
    save(fig, "figure_13_prompt_fraction_stress_test")


def plot_prompt_uncertainty_accounting(
    xsec_rows: list[dict[str, str]],
    prompt_rows: list[dict[str, str]],
    sys_rows: list[dict[str, str]],
) -> None:
    rows = sorted(xsec_rows, key=sort_key)
    prompt_by_id = {r["bin_id"]: r for r in prompt_rows}
    source_prompt = {
        r["bin_id"]: f(r, "relative_uncertainty_percent") for r in sys_rows if r.get("source_name") == "Prompt"
    }
    x = np.arange(len(rows))
    labels = [bin_label(r) for r in rows]
    accepted = np.array([pct(f(r, "syst_rel_unc")) for r in rows])
    source = np.array([source_prompt.get(r["bin_id"], 0.0) for r in rows])
    excl_prompt = np.sqrt(np.maximum(accepted * accepted - source * source, 0.0))
    profile_down = []
    profile_up = []
    profile_total_down = []
    profile_total_up = []
    for row in rows:
        prompt = prompt_by_id[row["bin_id"]]
        central = f(row, "d2sigma_dpTdy_nb_per_GeV")
        inclusive = f(row, "raw_yield") / f(row, "denominator")
        low = inclusive * f(prompt, "envelope_low")
        high = inclusive * f(prompt, "envelope_high")
        down_abs = max(central - low, 0.0)
        up_abs = max(high - central, 0.0)
        down = pct(down_abs / central) if central > 0 else 0.0
        up = pct(up_abs / central) if central > 0 else 0.0
        stat = pct(f(row, "stat_unc_nb_per_GeV") / central) if central > 0 else 0.0
        exp_excl = math.sqrt(max(pct(f(row, "syst_rel_unc")) ** 2 - source_prompt.get(row["bin_id"], 0.0) ** 2, 0.0))
        profile_down.append(down)
        profile_up.append(up)
        profile_total_down.append(math.sqrt(stat * stat + exp_excl * exp_excl + down * down))
        profile_total_up.append(math.sqrt(stat * stat + exp_excl * exp_excl + up * up))
    profile_down = np.array(profile_down)
    profile_up = np.array(profile_up)
    profile_total_down = np.array(profile_total_down)
    profile_total_up = np.array(profile_total_up)
    colors = ["#3b75af" if r["topology"] == "Xn0n" else "#d95f02" for r in rows]

    fig, axes = plt.subplots(2, 1, figsize=(8.4, 5.6), sharex=True, gridspec_kw={"height_ratios": [1.0, 1.35]})
    width = 0.32
    axes[0].bar(x - width / 2, accepted, width=width, color="#636363", label="printed AN-total syst.")
    axes[0].bar(x + width / 2, excl_prompt, width=width, color="#9ecae1", edgecolor="#333333", linewidth=0.25, label="AN syst. excluding source Prompt")
    axes[0].scatter(x, source, marker="_", s=90, color="#d95f02", label="source-AN Prompt component")
    axes[0].set_ylabel("relative [%]")
    axes[0].set_title("Prompt-fraction uncertainty accounting")
    axes[0].legend(frameon=False, ncol=3, loc="upper left")

    for i, color in enumerate(colors):
        axes[1].errorbar(
            i,
            0.0,
            yerr=np.array([[profile_down[i]], [profile_up[i]]]),
            fmt="o",
            color=color,
            ecolor=color,
            elinewidth=1.2,
            capsize=2.0,
            markersize=3.6,
            zorder=3,
        )
    axes[1].scatter(x, accepted, marker="^", s=22, color="#4d4d4d", label="printed syst.")
    axes[1].scatter(x, profile_total_up, marker="v", s=18, color="#756bb1", label="total if profile promoted (+)")
    axes[1].scatter(x, -profile_total_down, marker="^", s=18, color="#756bb1", label="total if profile promoted (-)")
    axes[1].axhline(0, color="#333333", lw=0.8)
    axes[1].axhline(5, color="#d95f02", lw=0.8, ls=":", label="5% source Prompt")
    axes[1].set_ylabel("relative shift from nominal [%]")
    axes[1].set_ylim(-115, max(120.0, float(np.nanmax(profile_up)) * 1.08))
    axes[1].legend(frameon=False, ncol=2, loc="upper left")
    axes[1].set_xticks(x, labels, rotation=45, ha="right")
    for ax in axes:
        ax.axvline(8.5, color="#777777", lw=0.8, ls=":")
    axes[1].text(0.24, 1.02, r"$Xn0n/\gamma N$", transform=axes[1].transAxes, ha="center", va="bottom", fontsize=8)
    axes[1].text(0.74, 1.02, r"$0nXn/N\gamma$", transform=axes[1].transAxes, ha="center", va="bottom", fontsize=8)
    save(fig, "figure_14_prompt_uncertainty_accounting")


def plot_systematics(xsec_rows: list[dict[str, str]], sys_rows: list[dict[str, str]]) -> None:
    xsec_rows = sorted(xsec_rows, key=sort_key)
    ordered_ids = [r["bin_id"] for r in xsec_rows]
    labels = [bin_label(r) for r in xsec_rows]
    total = np.array([pct(f(r, "syst_rel_unc")) for r in xsec_rows])
    groups = {
        "normalization": {"Lumi", "Trig", "Trk", "BR", "EMPU", "EMDDataReweight"},
        "gap/event": {"EvtSel", "HFEMinForGap"},
        "D0 selection": {"D0EffDirectOrResolved", "D0SelDalpha", "D0SelDchi2cl", "D0SelDsvpv", "D0SelDtrkPt"},
        "raw yield": {"D0YieldFixMean", "D0YieldFixSignalWidth", "D0YieldKKpipi", "D0YieldPoly"},
        "MC reweight": {"MCD0PtReweight", "MCMultReweight"},
        "prompt": {"Prompt"},
    }
    by_bin = defaultdict(lambda: defaultdict(float))
    for row in sys_rows:
        bid = row["bin_id"]
        src = row["source_name"]
        val = f(row, "relative_uncertainty_percent", 0.0)
        for group, sources in groups.items():
            if src in sources:
                by_bin[bid][group] += val * val
                break
    matrix = np.array([[math.sqrt(by_bin[bid].get(g, 0.0)) for bid in ordered_ids] for g in groups])
    fig, axes = plt.subplots(2, 1, figsize=(7.8, 5.4), sharex=True, gridspec_kw={"height_ratios": [1.1, 2]})
    x = np.arange(len(xsec_rows))
    colors = ["#3b75af" if r["topology"] == "Xn0n" else "#d95f02" for r in xsec_rows]
    axes[0].bar(x, total, color=colors, edgecolor="#444444", linewidth=0.4)
    axes[0].set_ylabel("total syst. [%]")
    axes[0].set_title("Systematic uncertainty summary")
    im = axes[1].imshow(matrix, aspect="auto", cmap="YlGnBu", vmin=0, vmax=max(1, np.nanmax(matrix)))
    axes[1].set_yticks(np.arange(len(groups)), list(groups.keys()))
    axes[1].set_xticks(x, labels, rotation=45, ha="right")
    axes[1].set_ylabel("quadrature group")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            if matrix[i, j] >= 0.5:
                axes[1].text(j, i, f"{matrix[i,j]:.0f}", ha="center", va="center", fontsize=6)
    fig.colorbar(im, ax=axes[1], label="group uncertainty [%]", fraction=0.025, pad=0.02)
    save(fig, "figure_07_systematics_breakdown")


def plot_systematics_correlation_matrix(
    xsec_rows: list[dict[str, str]],
    corr_rows: list[dict[str, str]],
    covariance_summary: dict,
) -> None:
    xsec_rows = sorted(xsec_rows, key=sort_key)
    bin_ids = [row["bin_id"] for row in xsec_rows]
    corr_by_bin = {row["bin_id"]: row for row in corr_rows}
    matrix = np.array([[f(corr_by_bin[bid], other_bid) for other_bid in bin_ids] for bid in bin_ids])
    labels = [bin_label(row) for row in xsec_rows]

    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    im = ax.imshow(matrix, vmin=0.0, vmax=1.0, cmap="viridis")
    ax.set_xticks(np.arange(len(labels)), labels, rotation=50, ha="right", fontsize=6.5)
    ax.set_yticks(np.arange(len(labels)), labels, fontsize=6.5)
    ax.set_title("Approximate systematic correlation matrix")
    for boundary in [8.5]:
        ax.axhline(boundary, color="white", lw=0.8)
        ax.axvline(boundary, color="white", lw=0.8)
    for i in range(len(labels)):
        for j in range(len(labels)):
            if i == j:
                continue
            value = matrix[i, j]
            if value >= 0.55:
                ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=5.5, color="white")
    ax.text(
        0.02,
        0.98,
        rf"diag. closure max $\Delta$={covariance_summary['diagonal_matches_printed_final_syst_max_abs_rel']:.1e}; "
        rf"max off-diag. $\rho$={covariance_summary['max_abs_offdiagonal_correlation']:.2f}",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8,
        color="white",
        bbox={"boxstyle": "round,pad=0.25", "facecolor": "black", "edgecolor": "none", "alpha": 0.55},
    )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03, label="correlation coefficient")
    save(fig, "figure_16_systematics_correlation_matrix")


def plot_hf_threshold(rows: list[dict[str, str]], xsec_rows: list[dict[str, str]]) -> None:
    by_bin: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_bin[row["bin_id"]].append(row)
    ordered = sorted(by_bin, key=lambda bid: sort_key(by_bin[bid][0]))
    envelope = np.array([max(abs(f(r, "relative_delta_vs_nominal_threshold", 0.0)) for r in by_bin[bid]) * 100 for bid in ordered])
    labels = [bin_label(by_bin[bid][0]) for bid in ordered]
    colors = ["#3b75af" if by_bin[bid][0]["topology"] == "Xn0n" else "#d95f02" for bid in ordered]
    # Choose the largest response in each topology for the line panels.
    reps = []
    for topology in ("Xn0n", "0nXn"):
        candidates = [bid for bid in ordered if by_bin[bid][0]["topology"] == topology]
        if candidates:
            reps.append(max(candidates, key=lambda bid: max(abs(f(r, "relative_delta_vs_nominal_threshold", 0.0)) for r in by_bin[bid])))
    fig, axes = plt.subplots(2, 1, figsize=(7.6, 5.2), gridspec_kw={"height_ratios": [1.1, 1.4]})
    axes[0].bar(np.arange(len(ordered)), envelope, color=colors, edgecolor="#333333", linewidth=0.35)
    axes[0].set_ylabel("max shift [%]")
    axes[0].set_title("HF-threshold response propagated to the corrected yield")
    axes[0].set_xticks(np.arange(len(ordered)), labels, rotation=45, ha="right")
    for bid in reps:
        scan = sorted(by_bin[bid], key=lambda r: f(r, "hf_threshold_GeV"))
        x = np.array([f(r, "hf_threshold_GeV") for r in scan])
        y = np.array([pct(f(r, "relative_delta_vs_nominal_threshold")) for r in scan])
        axes[1].plot(x, y, marker="o", label=f"{TOPOLOGY_LABEL[scan[0]['topology']]} {pt_label(scan[0])} {y_label(scan[0])}")
        nominal = f(scan[0], "nominal_hf_threshold_GeV")
        axes[1].axvline(nominal, color="#888888", ls="--", lw=0.8)
    axes[1].axhline(0, color="#444444", lw=0.8)
    axes[1].set_xlabel("HF threshold [GeV]")
    axes[1].set_ylabel("relative shift [%]")
    axes[1].legend(frameon=False)
    save(fig, "figure_08_hf_threshold_response")


def plot_mc_efficiency(rows: list[dict[str, str]]) -> None:
    rows = sorted(rows, key=sort_key)
    x = np.arange(len(rows))
    labels = [bin_label(r) for r in rows]
    nom = np.array([f(r, "nominal_mc_efficiency") for r in rows])
    alt = np.array([f(r, "contract_alt_efficiency") for r in rows])
    closure = np.array([abs(f(r, "contract_minus_nominal_relative")) * 100 for r in rows])
    baseline = np.array([f(r, "baseline_systematic_rel_unc") * 100 for r in rows])
    promoted = np.array([f(r, "promoted_systematic_rel_unc") * 100 for r in rows])
    fig, axes = plt.subplots(2, 1, figsize=(7.6, 5.1), sharex=True)
    axes[0].plot(x, nom, "o-", color="#3b75af", label="official nominal")
    axes[0].plot(x, alt, "s--", color="#d95f02", label="alternative selection")
    axes[0].set_yscale("log")
    axes[0].set_ylabel(r"MC efficiency")
    axes[0].set_title("Official MC efficiency closure")
    axes[0].legend(frameon=False)
    axes[1].bar(x - 0.22, closure, width=0.22, color="#fc8d62", label="closure shift")
    axes[1].bar(x, baseline, width=0.22, color="#8da0cb", label="baseline syst.")
    axes[1].bar(x + 0.22, promoted, width=0.22, color="#66c2a5", label="assigned syst.")
    axes[1].set_ylabel("relative [%]")
    axes[1].set_xticks(x, labels, rotation=45, ha="right")
    axes[1].legend(ncol=3, frameon=False)
    save(fig, "figure_09_mc_efficiency_closure")


def plot_mass_fit_examples(raw_rows: list[dict[str, str]]) -> None:
    plot_dir = ROOT / "output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots"
    suffix = ".frozen_policy_nominal.png"
    meta = {r["bin_id"]: r for r in raw_rows}
    preferred = [
        "gammaN_pt2_5_yneg1_pos1",
        "gammaN_pt8_12_yneg1_0",
        "Ngamma_pt5_8_y0_pos1",
        "Ngamma_pt8_12_ypos1_pos2",
    ]
    selected = [bid for bid in preferred if (plot_dir / f"{bid}{suffix}").exists()]
    if len(selected) < 4:
        for path in sorted(plot_dir.glob(f"*{suffix}")):
            bid = path.name.removesuffix(suffix)
            if bid not in selected:
                selected.append(bid)
            if len(selected) >= 4:
                break

    fig, axes = plt.subplots(2, 2, figsize=(8.0, 5.7))
    for ax, bid in zip(axes.ravel(), selected[:4]):
        image = mpimg.imread(plot_dir / f"{bid}{suffix}")
        ax.imshow(image)
        ax.axis("off")
        row = meta.get(bid, {})
        title = f"{TOPOLOGY_LABEL.get(row.get('topology', ''), bid)}  {pt_label(row)} GeV, y {y_label(row)}" if row else bid
        ax.set_title(title, fontsize=8.5, loc="left")
    for ax in axes.ravel()[len(selected[:4]):]:
        ax.axis("off")
    fig.suptitle("Representative D0 invariant-mass fits from the final raw-yield policy", fontweight="bold")
    save(fig, "figure_09_mass_fit_examples")


def plot_dls3d_examples(overlay_rows: list[dict[str, str]], prompt_rows: list[dict[str, str]]) -> None:
    meta = {r["bin_id"]: r for r in prompt_rows if r.get("observable") == "log10_dls3d" or r.get("primary_observable") == "1"}
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in overlay_rows:
        if row.get("observable") == "log10_dls3d":
            grouped[row["bin_id"]].append(row)

    preferred = [
        "Ngamma_pt5_8_y0_pos1",
        "gammaN_pt8_12_yneg1_0",
        "gammaN_pt5_8_yneg1_0",
        "gammaN_pt5_8_yneg2_neg1",
    ]
    selected = [bid for bid in preferred if bid in grouped]
    if len(selected) < 4:
        totals = sorted(((bid, sum(f(r, "data_signal") for r in rows)) for bid, rows in grouped.items()), key=lambda item: -item[1])
        for bid, _ in totals:
            if bid not in selected:
                selected.append(bid)
            if len(selected) >= 4:
                break

    fig, axes = plt.subplots(2, 2, figsize=(8.0, 6.0), sharex=True, constrained_layout=False)
    for ax, bid in zip(axes.ravel(), selected[:4]):
        rows = sorted(grouped[bid], key=lambda r: f(r, "x_low"))
        edges = np.array([f(r, "x_low") for r in rows] + [f(rows[-1], "x_high")])
        centers = 0.5 * (edges[:-1] + edges[1:])
        width = np.diff(edges)
        data = np.array([f(r, "data_signal") for r in rows])
        bkg = np.array([f(r, "sideband_scaled_background") for r in rows])
        total = np.array([f(r, "fitted_total") for r in rows])
        prompt = np.array([f(r, "fitted_prompt_component") for r in rows])
        feeddown = np.array([f(r, "fitted_feeddown_component") for r in rows])

        ax.bar(centers, data, width=width, color="#d9d9d9", edgecolor="#555555", linewidth=0.35, label="signal window")
        ax.errorbar(centers, data, yerr=np.sqrt(np.maximum(data, 0)), fmt="none", ecolor="#333333", elinewidth=0.6, capsize=1.5)
        ax.step(edges, np.r_[total, total[-1]], where="post", color="#d95f02", lw=1.4, label="fit total")
        ax.step(edges, np.r_[prompt, prompt[-1]], where="post", color="#1b9e77", lw=1.1, ls="--", label="prompt")
        ax.step(edges, np.r_[feeddown, feeddown[-1]], where="post", color="#7570b3", lw=1.1, ls=":", label="feeddown")
        ax.step(edges, np.r_[bkg, bkg[-1]], where="post", color="#636363", lw=0.9, alpha=0.8, label="sideband bkg.")
        ax.set_xlim(edges[0], edges[-1])
        ax.set_ylim(0, max(1.0, np.nanmax(data) * 1.28, np.nanmax(total) * 1.15))

        row = meta.get(bid, {})
        title = f"{TOPOLOGY_LABEL.get(row.get('topology', ''), bid)}  {row.get('pt_range_GeV', '')} GeV, y {row.get('y_range', '')}"
        ax.set_title(title, fontsize=8.5, loc="left")
        if row:
            pf = f(row, "prompt_fraction")
            lo = f(row, "prompt_fraction_interval_low")
            hi = f(row, "prompt_fraction_interval_high")
            status = row.get("fit_status", "").replace("_", " ")
            ax.text(0.02, 0.94, rf"$f_{{prompt}}={pf:.3g}$ [{lo:.3g},{hi:.3g}]" + "\n" + status, transform=ax.transAxes, va="top", fontsize=7.0)
    axes[-1, 0].set_xlabel(r"$\log_{10}$(DLS3D)")
    axes[-1, 1].set_xlabel(r"$\log_{10}$(DLS3D)")
    axes[0, 0].set_ylabel("entries")
    axes[1, 0].set_ylabel("entries")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    axes[0, 0].legend(handles[:5], labels[:5], loc="lower left", frameon=False, fontsize=7.5)
    fig.suptitle("Representative DLS3D prompt-fraction fits from the final-source templates", fontweight="bold")
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.09, top=0.89, hspace=0.34, wspace=0.22)
    save(fig, "figure_11_dls3d_fit_examples")


def plot_small_corrections_policy(emd_rows: list[dict[str, str]], hydjet_rows: list[dict[str, str]], trigger_rows: list[dict[str, str]]) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(8.2, 3.25))

    emd = emd_rows[0]
    axes[0].bar([0, 1], [f(emd, "nominal_f_EMDPU"), f(emd, "variation_f_EMDPU")], color=["#66c2a5", "#fc8d62"], edgecolor="#333333", linewidth=0.5)
    axes[0].set_xticks([0, 1], ["nominal", "variation"])
    axes[0].set_ylim(0.88, 1.0)
    axes[0].set_ylabel(r"$f_{\mathrm{EMDPU}}$")
    axes[0].set_title("EMD pileup")
    axes[0].text(0.5, 0.895, f"multiplier {f(emd, 'nominal_cross_section_multiplier'):.3f}", ha="center", fontsize=8)

    hydjet = sorted(hydjet_rows, key=sort_key)
    x = np.arange(len(hydjet))
    upper = np.array([pct(f(r, "upper_bound_over_raw_yield_stat_unc")) for r in hydjet])
    colors = ["#3b75af" if r["topology"] == "Xn0n" else "#d95f02" for r in hydjet]
    axes[1].bar(x, upper, color=colors, edgecolor="#333333", linewidth=0.3)
    axes[1].set_xticks([])
    axes[1].set_ylabel("upper bound / stat. unc. [%]")
    axes[1].set_title("HYDJET contamination")
    axes[1].text(0.02, 0.93, "zero central subtraction", transform=axes[1].transAxes, va="top", fontsize=8)

    trigger = sorted(trigger_rows, key=lambda r: (r["trigger_family"], r["bin_id"]))
    families = ["low_pT_2_5", "high_pT_5_12"]
    means = []
    highs = []
    for fam in families:
        vals = [pct(f(r, "trigger_rel_unc")) for r in trigger if r["trigger_family"] == fam]
        means.append(float(np.mean(vals)) if vals else 0.0)
        highs.append(float(np.max(vals)) if vals else 0.0)
    xx = np.arange(len(families))
    axes[2].bar(xx - 0.15, means, width=0.3, color="#80b1d3", label="mean")
    axes[2].bar(xx + 0.15, highs, width=0.3, color="#fdb462", label="max")
    axes[2].set_xticks(xx, ["2-5", "5-12"])
    axes[2].set_ylabel("trigger rel. unc. [%]")
    axes[2].set_title("Trigger correction")
    axes[2].legend(frameon=False)

    fig.suptitle("Small-correction policies used in the result and uncertainty model", fontweight="bold")
    save(fig, "figure_12_small_corrections_policy")


def plot_theory(rows: list[dict[str, str]]) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.6), sharey=True)
    for ax, topology in zip(axes, ("Xn0n", "0nXn")):
        sub = sorted([r for r in rows if r["topology"] == topology], key=lambda r: (float(r["pt_range_GeV"].split("-")[0]), float(r["y_range"].strip("[]").split(",")[0])))
        for pt in ("2.0-5.0", "5.0-8.0", "8.0-12.0"):
            group = [r for r in sub if r["pt_range_GeV"] == pt]
            if not group:
                continue
            x = []
            for r in group:
                lo, hi = [float(v) for v in r["y_range"].strip("[]").split(",")]
                x.append(0.5 * (lo + hi))
            y = np.array([f(r, "data_over_theory") for r in group])
            err = np.array([f(r, "data_over_theory_total_unc") for r in group])
            ax.errorbar(x, y, yerr=err, fmt="o-", capsize=2, color=PT_COLORS[pt.replace(".0", "")], label=pt.replace(".0", "") + " GeV")
        ax.axhline(1.0, color="#444444", lw=0.8, ls="--")
        ax.set_yscale("log")
        ax.set_xlabel("rapidity bin center")
        ax.set_title(TOPOLOGY_LABEL[topology])
    axes[0].set_ylabel("data / digitized EPPS21")
    axes[1].legend(frameon=False, loc="lower left")
    fig.suptitle("Diagnostic theory comparison using digitized reference", fontweight="bold")
    save(fig, "figure_10_theory_ratio_diagnostic")


def plot_symmetry(rows: list[dict[str, str]]) -> None:
    rows = sorted(rows, key=lambda r: (f(r, "pt_min_GeV"), f(r, "gammaN_y_min")))
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    for pt in sorted(set(f"{f(r, 'pt_min_GeV'):g}-{f(r, 'pt_max_GeV'):g}" for r in rows)):
        group = [r for r in rows if f"{f(r, 'pt_min_GeV'):g}-{f(r, 'pt_max_GeV'):g}" == pt]
        x = np.array([0.5 * (f(r, "gammaN_y_min") + f(r, "gammaN_y_max")) for r in group])
        y = np.array([f(r, "ratio_Ngamma_reflected_over_gammaN") for r in group])
        err = np.array([f(r, "ratio_total_unc") for r in group])
        ax.errorbar(x, y, yerr=err, fmt="o-", capsize=2, color=PT_COLORS.get(pt, "#555555"), label=pt + " GeV")
    ax.axhline(1.0, color="#444444", lw=0.8, ls="--")
    ax.set_yscale("log")
    ax.set_xlabel(r"$\gamma N$ rapidity-bin center")
    ax.set_ylabel(r"$0nXn$ reflected / $Xn0n$")
    ax.set_title("Reflected-topology diagnostic ratios")
    ax.legend(frameon=False, ncol=3)
    save(fig, "figure_11_reflected_topology_ratios")


def plot_normalization(rows: list[dict[str, str]]) -> None:
    rows = sorted(rows, key=sort_key)
    x = np.arange(len(rows))
    labels = [bin_label(r) for r in rows]
    lumi = np.array([f(r, "luminosity_nb_inv") for r in rows])
    trig = np.array([f(r, "trigger_efficiency") for r in rows])
    denominator = np.array([f(r, "denominator") for r in rows])
    fig, axes = plt.subplots(3, 1, figsize=(7.6, 5.9), sharex=True)
    axes[0].bar(x, lumi, color="#80b1d3", edgecolor="#333333", linewidth=0.3)
    axes[0].set_yscale("log")
    axes[0].set_ylabel(r"$L$ [nb$^{-1}$]")
    axes[0].set_title("Normalization and denominator factors")
    axes[1].bar(x, trig, color="#fdb462", edgecolor="#333333", linewidth=0.3)
    axes[1].set_yscale("log")
    axes[1].set_ylabel(r"$\epsilon_{\mathrm{trig}}$")
    axes[2].bar(x, denominator, color="#b3de69", edgecolor="#333333", linewidth=0.3)
    axes[2].set_yscale("log")
    axes[2].set_ylabel("denominator")
    axes[2].set_xticks(x, labels, rotation=45, ha="right")
    save(fig, "figure_12_normalization_summary")


def plot_trigger_lumi_algebra_closure(rows: list[dict[str, str]], lumi_summary: dict) -> None:
    def key(row: dict[str, str]) -> tuple:
        bid = row["bin_id"]
        topology = 0 if bid.startswith("gammaN_") else 1
        pt = 2 if "_pt2_5_" in bid else 5 if "_pt5_8_" in bid else 8
        if "yneg2_neg1" in bid:
            y_idx = 0
        elif "yneg1_0" in bid or "yneg1_pos1" in bid:
            y_idx = 1
        elif "y0_pos1" in bid:
            y_idx = 2
        else:
            y_idx = 3
        return (topology, pt, y_idx, bid)

    def label(row: dict[str, str]) -> str:
        bid = row["bin_id"]
        topology = "Xn0n" if bid.startswith("gammaN_") else "0nXn"
        pt = "2-5" if "_pt2_5_" in bid else "5-8" if "_pt5_8_" in bid else "8-12"
        if "yneg2_neg1" in bid:
            y = "[-2,-1]"
        elif "yneg1_0" in bid:
            y = "[-1,0]"
        elif "yneg1_pos1" in bid:
            y = "[-1,1]"
        elif "y0_pos1" in bid:
            y = "[0,1]"
        else:
            y = "[1,2]"
        return f"{topology}\n{pt}\n{y}"

    rows = sorted(rows, key=key)
    high_pre_hfet = float(lumi_summary["promoted_highpt_pre_hfet_lumi_nb_inv"])
    high_final = float(lumi_summary["promoted_highpt_lumi_nb_inv"])
    high_hfet_scale = float(lumi_summary["derived_highpt_hfet_scale_factor"])
    low_lumi = float(lumi_summary["promoted_lowpt_effective_lumi_nb_inv"])

    labels = [label(r) for r in rows]
    ratios = []
    inverse = []
    colors = []
    for row in rows:
        prescale = f(row, "prescale")
        eps = f(row, "trigger_efficiency")
        if row["trigger_family"] == "high_pT_5_12":
            source_norm = high_pre_hfet * high_hfet_scale * eps * prescale
            colors.append("#d95f02")
        else:
            source_norm = low_lumi * eps * prescale
            colors.append("#3b75af")
        rebuilt_norm = f(row, "luminosity_nb_inv") * eps * prescale
        ratios.append(source_norm / rebuilt_norm)
        inverse.append(f(row, "trigger_correction"))

    fig, axes = plt.subplots(2, 1, figsize=(7.8, 5.2), gridspec_kw={"height_ratios": [1.0, 1.35]})

    x0 = np.arange(3)
    axes[0].bar(x0, [low_lumi, high_pre_hfet, high_final], color=["#3b75af", "#fdb462", "#d95f02"], edgecolor="#333333", linewidth=0.4)
    axes[0].set_xticks(x0, ["low-pT\neffective", "high-pT\npre-HFET", "high-pT\nrebuilt"])
    axes[0].set_yscale("log")
    axes[0].set_ylabel(r"luminosity [nb$^{-1}$]")
    axes[0].set_title("Luminosity bookkeeping")
    axes[0].text(1.0, high_pre_hfet * 1.25, rf"$1.230180259\times {high_hfet_scale:.6f}=1.34$", ha="center", fontsize=8)

    x = np.arange(len(rows))
    deviations = (np.array(ratios) - 1.0) * 1.0e12
    y_span = max(0.2, float(np.nanmax(np.abs(deviations))) * 1.35)
    axes[1].bar(x, deviations, color=colors, edgecolor="#333333", linewidth=0.25)
    axes[1].axhline(0.0, color="#222222", lw=0.9, ls="--")
    axes[1].set_ylim(-y_span, y_span)
    axes[1].set_ylabel(r"source/rebuilt $-1$ [$10^{-12}$]")
    axes[1].set_xticks(x, labels, rotation=45, ha="right")
    axes[1].set_title("Closure deviation of trigger-luminosity denominator factor")
    finite_inverse = [value for value in inverse if math.isfinite(value) and value > 1.0]
    axes[1].text(
        0.02,
        0.93,
        rf"max $|\Delta|$={max(abs(value - 1.0) for value in ratios):.2e}; "
        rf"high-$p_T$ inverse trigger correction range: {min(finite_inverse):.1f}-{max(finite_inverse):.1f}",
        transform=axes[1].transAxes,
        va="top",
        fontsize=8,
    )

    fig.suptitle("Trigger/luminosity algebra: large inverse factor is bookkeeping", fontweight="bold")
    save(fig, "figure_15_trigger_lumi_algebra_closure")


def main() -> None:
    setup_style()
    xsec = read_csv(FILES["xsec"])
    inputs = read_csv(FILES["inputs"])
    raw = read_csv(FILES["raw"])
    raw_variations = read_csv(FILES["raw_variations"])
    prompt = read_csv(FILES["prompt"])
    prompt_strict = read_csv(FILES["prompt_strict"])
    prompt_overlay = read_csv(FILES["prompt_overlay"])
    prompt_an_style = read_csv(FILES["prompt_an_style"])
    systematics = read_csv(FILES["systematics"])
    hf_scan = read_csv(FILES["hf_scan"])
    mc_eff = read_csv(FILES["mc_eff"])
    theory = read_csv(FILES["theory"])
    symmetry = read_csv(FILES["symmetry"])
    cert = read_csv(FILES["cert"])
    emd = read_csv(FILES["emd"])
    hydjet = read_csv(FILES["hydjet"])
    trigger_lumi = read_csv(FILES["trigger_lumi"])
    lumi_prescale_summary = read_json(FILES["lumi_prescale_summary"])
    systematics_correlation_matrix = read_csv(FILES["systematics_correlation_matrix"])
    systematics_covariance_summary = read_json(FILES["systematics_covariance_summary"])

    plot_topology_schematic()
    plot_measurement_flow(xsec)
    plot_run_certification(cert)
    plot_cross_sections(xsec)
    plot_correction_maps(xsec)
    plot_final_binning_map(xsec)
    plot_raw_yields(raw)
    plot_raw_yield_variations(raw_variations)
    plot_mass_fit_examples(raw)
    plot_prompt(inputs, prompt, prompt_an_style)
    plot_prompt_assumption_stress(xsec, prompt_strict)
    plot_prompt_uncertainty_accounting(xsec, prompt_strict, systematics)
    plot_dls3d_examples(prompt_overlay, prompt)
    plot_systematics(xsec, systematics)
    plot_systematics_correlation_matrix(xsec, systematics_correlation_matrix, systematics_covariance_summary)
    plot_hf_threshold(hf_scan, xsec)
    plot_mc_efficiency(mc_eff)
    plot_small_corrections_policy(emd, hydjet, trigger_lumi)
    plot_theory(theory)
    plot_symmetry(symmetry)
    plot_normalization(xsec)
    plot_trigger_lumi_algebra_closure(trigger_lumi, lumi_prescale_summary)

    print(f"Wrote paper-style figures to {OUT}")


if __name__ == "__main__":
    main()
