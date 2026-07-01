#!/usr/bin/env python3
"""Build official-MC event-efficiency appendix figures for AN Figures 20-22 coverage."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from pathlib import Path

WORKDIR = Path(__file__).resolve().parents[1]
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

SOURCE_CSV = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "twiki_2024_mc_efficiency"
    / "twiki_2024_mc_efficiency_prompt_final_bins_full_hf_gap_20260623.csv"
)
OUT_DIR = WORKDIR / "plots" / "figure_020"
STAGE_MATRIX_PNG = OUT_DIR / "figure020_022_official_event_efficiency_stage_matrix.png"
PROJECTION_PNG = OUT_DIR / "figure020_022_official_event_efficiency_projections.png"
SUMMARY_JSON = OUT_DIR / "figure020_022_official_event_efficiency_appendix_summary.json"

PT_ORDER = ["2-5", "5-8", "8-12"]
Y_ORDER = ["0-1", "1-2"]
TOPO_ORDER = ["Xn0n", "0nXn"]

STAGES = [
    ("primary_cluster_filter_event_efficiency", "Primary cluster"),
    ("hf_gap_event_efficiency", "HF gap"),
    ("primary_cluster_hf_gap_event_efficiency", "Cluster+HF"),
    ("reco_truth_same_genbin_event_efficiency", "Reco truth"),
    ("mass_window_same_genbin_event_efficiency", "Mass window"),
    ("track_quality_same_genbin_event_efficiency", "Track quality"),
    ("recommended_selected_same_genbin_event_efficiency", "D0 topology"),
    ("primary_cluster_hf_gap_recommended_selected_same_genbin_event_efficiency", "Final event+D0"),
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_rows() -> list[dict[str, str]]:
    with SOURCE_CSV.open() as handle:
        rows = list(csv.DictReader(handle))
    rows = [row for row in rows if row["efficiency_role"] == "nominal_prompt_final_bin"]
    rows.sort(
        key=lambda row: (
            TOPO_ORDER.index(row["topology"]),
            Y_ORDER.index(row["abs_y_range"]),
            PT_ORDER.index(row["pt_range_GeV"]),
        )
    )
    return rows


def row_label(row: dict[str, str]) -> str:
    return f"{row['pt_range_GeV']}\n|y| {row['abs_y_range']}"


def compact_bin_label(row: dict[str, str]) -> str:
    return f"{row['pt_range_GeV']}\n{row['abs_y_range']}"


def compact_count(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 10_000:
        return f"{value / 1000:.0f}k"
    if value >= 1000:
        return f"{value / 1000:.1f}k"
    return str(value)


def flatten_png(path: Path) -> None:
    image = Image.open(path).convert("RGBA")
    background = Image.new("RGBA", image.size, (255, 255, 255, 255))
    background.alpha_composite(image)
    background.convert("RGB").save(path)


def make_stage_matrix(rows: list[dict[str, str]]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    values = np.array([[float(row[field]) for row in rows] for field, _ in STAGES])
    denom = np.array([int(row["denominator_generated_leading_signal_event_count"]) for row in rows])

    fig = plt.figure(figsize=(13.2, 7.45), facecolor="white")
    gs = fig.add_gridspec(2, 1, height_ratios=[8.8, 1.0], hspace=0.18)

    ax = fig.add_subplot(gs[0, 0])
    image = ax.imshow(values, vmin=0.0, vmax=1.0, cmap="viridis", aspect="auto")
    ax.set_yticks(np.arange(len(STAGES)), [label for _, label in STAGES])
    ax.set_xticks(np.arange(len(rows)), [row_label(row) for row in rows], rotation=45, ha="right")
    ax.set_title("Official 2024 MC generated-D0 event-efficiency stage matrix", fontsize=15, fontweight="bold")
    ax.set_ylabel("Selection stage")
    for iy in range(values.shape[0]):
        for ix in range(values.shape[1]):
            value = values[iy, ix]
            text_color = "white" if value < 0.42 else "#111827"
            label = f"{100.0 * value:.1f}%"
            ax.text(ix, iy, label, ha="center", va="center", fontsize=7.3, color=text_color)
    ax.axvline(5.5, color="white", linewidth=2.0)
    cbar = fig.colorbar(image, ax=ax, fraction=0.022, pad=0.014)
    cbar.set_label("Efficiency", rotation=270, labelpad=13)

    ax_den = fig.add_subplot(gs[1, 0])
    den_image = ax_den.imshow(np.log10(np.maximum(denom[None, :], 1)), cmap="magma", aspect="auto")
    ax_den.set_yticks([])
    ax_den.set_ylabel("Generated leading D0", rotation=0, labelpad=62, va="center")
    ax_den.set_xticks(np.arange(len(rows)), [""] * len(rows))
    for ix, count in enumerate(denom):
        ax_den.text(ix, 0, compact_count(count), ha="center", va="center", fontsize=8, color="white")
    fig.colorbar(den_image, ax=ax_den, fraction=0.022, pad=0.014, label=r"$\log_{10}(N)$")
    fig.text(
        0.01,
        0.01,
        "Source: Twiki 2024 official prompt MC, full HF-gap efficiency table. Final stage is primary_cluster_hf_gap_recommended_selected_same_genbin_event.",
        fontsize=8.5,
        color="#374151",
    )
    fig.subplots_adjust(top=0.90, bottom=0.18)
    fig.savefig(STAGE_MATRIX_PNG, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    flatten_png(STAGE_MATRIX_PNG)


def average_projection(rows: list[dict[str, str]], group_key: str, group_value: str, x_key: str) -> tuple[list[str], list[float], list[float], list[int]]:
    labels = PT_ORDER if x_key == "pt_range_GeV" else Y_ORDER
    y_values: list[float] = []
    y_unc: list[float] = []
    counts: list[int] = []
    for label in labels:
        selected = [row for row in rows if row[group_key] == group_value and row[x_key] == label]
        den = sum(int(row["denominator_generated_leading_signal_event_count"]) for row in selected)
        num = sum(int(row["nominal_selected_event_count"]) for row in selected)
        eff = num / den if den else float("nan")
        unc = math.sqrt(max(eff * (1.0 - eff), 0.0) / den) if den else float("nan")
        y_values.append(eff)
        y_unc.append(unc)
        counts.append(den)
    return labels, y_values, y_unc, counts


def make_projection_plot(rows: list[dict[str, str]]) -> None:
    fig = plt.figure(figsize=(12.8, 8.0), facecolor="white")
    gs = fig.add_gridspec(2, 2, wspace=0.28, hspace=0.34)
    colors = {"Xn0n": "#277da1", "0nXn": "#b56576"}

    ax_pt = fig.add_subplot(gs[0, 0])
    for topo in TOPO_ORDER:
        labels, eff, unc, _ = average_projection(rows, "topology", topo, "pt_range_GeV")
        x = np.arange(len(labels))
        ax_pt.errorbar(x, eff, yerr=unc, marker="o", linewidth=1.8, capsize=3, color=colors[topo], label=topo)
    ax_pt.set_xticks(np.arange(len(PT_ORDER)), PT_ORDER)
    ax_pt.set_xlabel("Generated D0 pT [GeV]")
    ax_pt.set_ylabel("Final event+D0 efficiency")
    ax_pt.set_title("pT projection")
    ax_pt.grid(axis="y", color="#d1d5db", linewidth=0.6)
    ax_pt.legend(frameon=False)

    ax_y = fig.add_subplot(gs[0, 1])
    for topo in TOPO_ORDER:
        labels, eff, unc, _ = average_projection(rows, "topology", topo, "abs_y_range")
        x = np.arange(len(labels))
        ax_y.errorbar(x, eff, yerr=unc, marker="o", linewidth=1.8, capsize=3, color=colors[topo], label=topo)
    ax_y.set_xticks(np.arange(len(Y_ORDER)), ["|y| 0-1", "|y| 1-2"])
    ax_y.set_xlabel("Generated D0 |y|")
    ax_y.set_ylabel("Final event+D0 efficiency")
    ax_y.set_title("|y| projection")
    ax_y.grid(axis="y", color="#d1d5db", linewidth=0.6)

    ax_den = fig.add_subplot(gs[1, 0])
    width = 0.36
    x = np.arange(len(PT_ORDER))
    for offset, topo in [(-width / 2, "Xn0n"), (width / 2, "0nXn")]:
        labels, _, _, counts = average_projection(rows, "topology", topo, "pt_range_GeV")
        ax_den.bar(x + offset, counts, width=width, color=colors[topo], label=topo, alpha=0.85)
    ax_den.set_yscale("log")
    ax_den.set_xticks(x, PT_ORDER)
    ax_den.set_xlabel("Generated D0 pT [GeV]")
    ax_den.set_ylabel("Generated leading-D0 denominator")
    ax_den.set_title("Denominator population")
    ax_den.grid(axis="y", color="#d1d5db", linewidth=0.6)

    ax_contract = fig.add_subplot(gs[1, 1])
    contract_values = []
    labels = []
    bar_colors = []
    for row in rows:
        contract_values.append(100.0 * float(row["contract_minus_nominal_relative"]))
        labels.append(compact_bin_label(row))
        bar_colors.append(colors[row["topology"]])
    x = np.arange(len(labels))
    ax_contract.bar(x, contract_values, color=bar_colors, alpha=0.88)
    ax_contract.axhline(0.0, color="#111827", linewidth=0.9)
    ax_contract.set_xticks(x, labels, rotation=0, ha="center", fontsize=7)
    ax_contract.set_ylabel("Contract - nominal [%]")
    ax_contract.set_title("Contract-cut alternate shift")
    ax_contract.grid(axis="y", color="#d1d5db", linewidth=0.6)
    ax_contract.axvline(5.5, color="#9ca3af", linewidth=1.0)
    ax_contract.text(2.5, 0.94, "Xn0n", transform=ax_contract.get_xaxis_transform(), ha="center", va="top", fontsize=9)
    ax_contract.text(8.5, 0.94, "0nXn", transform=ax_contract.get_xaxis_transform(), ha="center", va="top", fontsize=9)

    fig.suptitle("Official 2024 MC event-efficiency projections and closure handles", fontsize=15, fontweight="bold")
    fig.text(
        0.01,
        0.018,
        "Efficiencies are computed from official prompt-MC generated leading-D0 denominators. Projections combine bins by summed selected/generated counts.",
        fontsize=8.5,
        color="#374151",
    )
    fig.subplots_adjust(top=0.90, bottom=0.16)
    fig.savefig(PROJECTION_PNG, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    flatten_png(PROJECTION_PNG)


def main() -> None:
    rows = read_rows()
    if len(rows) != 12:
        raise RuntimeError(f"Expected 12 nominal prompt rows, found {len(rows)}")
    make_stage_matrix(rows)
    make_projection_plot(rows)
    summary = {
        "source_csv": rel(SOURCE_CSV),
        "source_sha256": sha256(SOURCE_CSV),
        "stage_matrix_png": rel(STAGE_MATRIX_PNG),
        "stage_matrix_sha256": sha256(STAGE_MATRIX_PNG),
        "projection_png": rel(PROJECTION_PNG),
        "projection_sha256": sha256(PROJECTION_PNG),
        "rows_used": len(rows),
        "scope": "Official Twiki 2024 prompt-MC event-efficiency appendix figures for original Figures 20-22 coverage.",
        "nominal_stage": "primary_cluster_hf_gap_recommended_selected_same_genbin_event",
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
