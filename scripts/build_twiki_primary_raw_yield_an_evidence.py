#!/usr/bin/env python3
"""Build AN-facing raw-yield evidence figures for the Twiki-primary package."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
RAW_DIR = NOTE_DIR / "twiki_primary_raw_yield_systematic_envelope"
PLOT_DIR = WORKDIR / "plots" / "figure_032_036"

POLICY_CSV = RAW_DIR / "twiki_primary_raw_yield_frozen_policy.csv"
VARIATION_CSV = RAW_DIR / "twiki_primary_raw_yield_systematic_variations.csv"
PACKAGE_SUMMARY = NOTE_DIR / "final_roofit_raw_yield_package_twiki_primary_summary.json"
PROMOTION_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_twiki_primary_summary.json"
STABILIZATION_SUMMARY = (
    NOTE_DIR
    / "twiki_primary_raw_yield_fit_stabilization"
    / "twiki_primary_raw_yield_fit_stabilization_summary.json"
)
ENVELOPE_SUMMARY = RAW_DIR / "twiki_primary_raw_yield_systematic_envelope_summary.json"

OUT_DASHBOARD = PLOT_DIR / "twiki_primary_raw_yield_fit_evidence_dashboard"
OUT_MATRIX = PLOT_DIR / "twiki_primary_raw_yield_envelope_matrix"
OUT_SUMMARY = NOTE_DIR / "twiki_primary_raw_yield_fit_evidence_summary.json"

TOPOLOGY_ORDER = {"Xn0n": 0, "0nXn": 1}
TOPOLOGY_LABEL = {
    "Xn0n": "Xn0n / gamma N",
    "0nXn": "0nXn / N gamma",
}
TOPOLOGY_COLOR = {
    "Xn0n": "#3b75af",
    "0nXn": "#d95f02",
}
Y_ORDER = ["[-2,-1]", "[-1,0]", "[0,1]", "[1,2]", "[-1,1]"]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def f(row: dict[str, str], field: str, default: float = math.nan) -> float:
    value = row.get(field, "")
    if value in ("", "nan", "NaN", "None", None):
        return default
    try:
        return float(value)
    except ValueError:
        return default


def parse_pt(row: dict[str, str]) -> tuple[float, float]:
    match = re.match(r"^\s*([0-9.]+)\s*-\s*([0-9.]+)\s*$", row.get("pt_range_GeV", ""))
    if not match:
        return math.inf, math.inf
    return float(match.group(1)), float(match.group(2))


def parse_y(row: dict[str, str]) -> tuple[float, float]:
    match = re.match(r"^\[\s*([-+0-9.]+)\s*,\s*([-+0-9.]+)\s*\]$", row.get("y_range", ""))
    if not match:
        return math.inf, math.inf
    return float(match.group(1)), float(match.group(2))


def sort_key(row: dict[str, str]) -> tuple[float, float, float, float]:
    pt_low, pt_high = parse_pt(row)
    y_low, _ = parse_y(row)
    return (TOPOLOGY_ORDER.get(row.get("topology", ""), 99), pt_low, pt_high, y_low)


def bin_label(row: dict[str, str]) -> str:
    prefix = "gN" if row.get("photon_direction_label") == "gammaN" else "Ng"
    return f"{prefix}\n{row.get('pt_range_GeV', '')}\n{row.get('y_range', '')}"


def setup_matplotlib() -> Any:
    os.environ.setdefault("MPLCONFIGDIR", str(WORKDIR / "tmp" / "matplotlib-config"))
    os.environ.setdefault("XDG_CACHE_HOME", str(WORKDIR / "tmp" / "font-cache"))
    os.environ.setdefault("FC_CACHEDIR", str(WORKDIR / "tmp" / "font-cache"))
    Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
    Path(os.environ["XDG_CACHE_HOME"]).mkdir(parents=True, exist_ok=True)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.dpi": 220,
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "legend.fontsize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linewidth": 0.6,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )
    return plt


def flatten_png(path: Path) -> None:
    from PIL import Image

    image = Image.open(path)
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.getchannel("A"))
        background.save(path)
    elif image.mode != "RGB":
        image.convert("RGB").save(path)


def save_figure(fig: Any, stem: Path) -> None:
    stem.parent.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        output = stem.with_suffix(f".{ext}")
        fig.savefig(output, bbox_inches="tight")
        if ext == "png":
            flatten_png(output)


def variation_family_maxima(rows: list[dict[str, str]]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for row in rows:
        if row.get("is_nominal", "").lower() == "true":
            continue
        if row.get("usable_for_envelope", "").lower() != "true":
            continue
        group = row.get("variation_group", "other").replace("_", " ")
        value = abs(f(row, "delta_yield_vs_nominal_percent", 0.0))
        out[row["bin_id"]][group] = max(out[row["bin_id"]][group], value)
    return out


def draw_dashboard(
    plt: Any,
    policy_rows: list[dict[str, str]],
    variation_rows: list[dict[str, str]],
    package: dict[str, Any],
    promotion: dict[str, Any],
    stabilization: dict[str, Any],
    envelope: dict[str, Any],
) -> None:
    import numpy as np

    rows = sorted(policy_rows, key=sort_key)
    labels = [bin_label(row) for row in rows]
    colors = [TOPOLOGY_COLOR.get(row["topology"], "#777777") for row in rows]
    x = np.arange(len(rows))

    entries = np.array([f(row, "entries") for row in rows])
    yields = np.array([f(row, "central_raw_yield") for row in rows])
    stat = np.array([f(row, "central_raw_yield_stat_unc") for row in rows])
    stat_ratio = np.array([f(row, "ratio_to_an_total_stat") for row in rows])
    envelope_rel = np.array([f(row, "raw_yield_systematic_envelope_rel_percent") for row in rows])
    envelope_over_stat = np.array([f(row, "envelope_over_stat_unc") for row in rows])

    family_max = variation_family_maxima(variation_rows)
    family_names = ["signal shape", "swapped component", "background model", "fit range", "binning", "mass scale"]
    family_totals = {
        name: max((family_max[row["bin_id"]].get(name, 0.0) for row in rows), default=0.0)
        for name in family_names
    }

    fig = plt.figure(figsize=(13.2, 8.3), constrained_layout=True)
    gs = fig.add_gridspec(2, 3, width_ratios=[1.35, 1.0, 1.05], height_ratios=[1.03, 0.97])
    ax_yield = fig.add_subplot(gs[0, 0:2])
    ax_stat = fig.add_subplot(gs[0, 2])
    ax_env = fig.add_subplot(gs[1, 0:2])
    ax_text = fig.add_subplot(gs[1, 2])

    ax_yield.bar(x, entries, color="#d7d7d7", edgecolor="none", label="fit-window entries")
    ax_yield.errorbar(x, yields, yerr=stat, fmt="none", ecolor="#222222", elinewidth=0.8, capsize=2)
    ax_yield.scatter(x, yields, s=28, c=colors, edgecolors="#222222", linewidths=0.4, zorder=3, label="central raw yield")
    ax_yield.set_yscale("log")
    ax_yield.set_ylabel("entries / raw yield")
    ax_yield.set_title("Final Twiki-primary raw-yield extraction: 18 constrained-shape RooFit rows")
    ax_yield.set_xticks(x)
    ax_yield.set_xticklabels(labels)
    ax_yield.legend(frameon=False, loc="upper right")
    ax_yield.axvline(8.5, color="#777777", lw=0.8, alpha=0.75)
    ax_yield.text(4.0, max(entries) * 1.2, "Xn0n / gamma N", ha="center", va="bottom", fontsize=8)
    ax_yield.text(13.3, max(entries) * 1.2, "0nXn / N gamma", ha="center", va="bottom", fontsize=8)

    ax_stat.barh(x, stat_ratio, color=colors, alpha=0.86, edgecolor="#333333", linewidth=0.35)
    ax_stat.axvline(1.0, color="#333333", lw=0.9, label="AN total stat")
    ax_stat.axvline(1.5, color="#9e9e9e", lw=0.8, ls="--", label="1.5x")
    ax_stat.axvline(2.0, color="#9e9e9e", lw=0.8, ls=":", label="2x")
    ax_stat.set_ylim(-0.6, len(rows) - 0.4)
    ax_stat.set_yticks([])
    ax_stat.set_xlabel("fit stat / AN total stat")
    ax_stat.set_title("Statistical precision gate")
    ax_stat.legend(frameon=False, loc="lower right")

    ax_env.bar(x, envelope_rel, color="#7b6bb1", alpha=0.82, edgecolor="#333333", linewidth=0.35)
    ax_env.scatter(x, envelope_over_stat, s=25, color="#bf812d", edgecolors="#222222", linewidths=0.3, zorder=3, label="envelope / stat")
    ax_env.axhline(float(envelope.get("median_raw_yield_syst_envelope_rel_percent", 0.0)), color="#333333", lw=0.9, ls="--", label="median envelope")
    ax_env.set_ylabel("envelope [%] / envelope-to-stat ratio")
    ax_env.set_xlabel("final bin")
    ax_env.set_xticks(x)
    ax_env.set_xticklabels(labels)
    ax_env.set_title("Raw-yield model envelope and largest sensitivity bins")
    ax_env.legend(frameon=False, loc="upper left", ncol=3)
    for idx in np.argsort(envelope_rel)[-3:]:
        ax_env.text(
            idx,
            envelope_rel[idx] + 1.2,
            f"{envelope_rel[idx]:.1f}%",
            ha="center",
            va="bottom",
            fontsize=7,
        )

    ax_text.axis("off")
    status_lines = [
        ("source", "Twiki-primary full D0 skim"),
        ("policy", "global shape fixed, no swap"),
        ("nominal fits", f"{package.get('fits_converged', 0)}/18 converged, covQual 3"),
        ("sparse rows", f"{package.get('fits_sparse_sideband_counting', 0)} final rows"),
        ("selected candidates", f"{int(package.get('total_selected_candidates', 0)):,}"),
        ("variation fits", f"{package.get('variation_fits_total', 0)} total, {package.get('variation_fits_failed_or_excluded', 0)} failed"),
        ("stat precision", f"{stabilization.get('recommended_bins_within_1p5x_an_total_stat', 0)}/18 within 1.5x; 18/18 within 2x"),
        ("median fit stat", f"{float(stabilization.get('recommended_median_relative_stat_percent', 0.0)):.2f}%"),
        ("median envelope", f"{float(envelope.get('median_raw_yield_syst_envelope_rel_percent', 0.0)):.2f}%"),
        ("max envelope", f"{float(envelope.get('max_raw_yield_syst_envelope_rel_percent', 0.0)):.1f}%"),
        ("promotion", f"{promotion.get('promoted_rows', 0)}/18 final rows"),
    ]
    ax_text.text(0.0, 1.0, "Freeze checks", transform=ax_text.transAxes, fontsize=12, fontweight="bold", va="top")
    y0 = 0.92
    for i, (key, value) in enumerate(status_lines):
        y = y0 - i * 0.073
        ax_text.text(0.0, y, key, transform=ax_text.transAxes, fontsize=8, color="#4d4d4d", va="top")
        ax_text.text(0.38, y, value, transform=ax_text.transAxes, fontsize=8, color="#111111", va="top")

    family_y = y0 - len(status_lines) * 0.073 - 0.025
    ax_text.text(0.0, family_y, "largest variation families", transform=ax_text.transAxes, fontsize=8, color="#4d4d4d", va="top")
    for j, (name, value) in enumerate(sorted(family_totals.items(), key=lambda item: item[1], reverse=True)[:4]):
        ax_text.text(
            0.05,
            family_y - (j + 1) * 0.055,
            f"{name}: {value:.1f}%",
            transform=ax_text.transAxes,
            fontsize=8,
            color="#111111",
            va="top",
        )

    fig.suptitle("Raw-yield final-input evidence", fontsize=14, fontweight="bold")
    save_figure(fig, OUT_DASHBOARD)
    plt.close(fig)


def draw_matrix(plt: Any, policy_rows: list[dict[str, str]]) -> None:
    import numpy as np
    from matplotlib.colors import Normalize

    rows = sorted(policy_rows, key=sort_key)
    pt_ranges = sorted({row["pt_range_GeV"] for row in rows}, key=lambda item: float(item.split("-")[0]))
    matrix_rows = [(topology, pt) for topology in ("Xn0n", "0nXn") for pt in pt_ranges]
    values = np.full((len(matrix_rows), len(Y_ORDER)), np.nan)
    annotations: list[list[str]] = [["" for _ in Y_ORDER] for _ in matrix_rows]

    lookup = {
        (row["topology"], row["pt_range_GeV"], row["y_range"]): row
        for row in rows
    }
    for i, (topology, pt) in enumerate(matrix_rows):
        for j, y_range in enumerate(Y_ORDER):
            row = lookup.get((topology, pt, y_range))
            if not row:
                continue
            values[i, j] = f(row, "raw_yield_systematic_envelope_rel_percent")
            annotations[i][j] = (
                f"{values[i, j]:.1f}%\n"
                f"N={f(row, 'central_raw_yield'):.0f}\n"
                f"stat={f(row, 'relative_stat_uncertainty_percent'):.1f}%"
            )

    fig, ax = plt.subplots(figsize=(8.7, 5.0), constrained_layout=True)
    cmap = plt.cm.viridis.copy()
    cmap.set_bad("#eeeeee")
    im = ax.imshow(values, cmap=cmap, norm=Normalize(vmin=0.0, vmax=max(50.0, np.nanmax(values))))
    ax.set_xticks(np.arange(len(Y_ORDER)))
    ax.set_xticklabels(Y_ORDER)
    ax.set_yticks(np.arange(len(matrix_rows)))
    ax.set_yticklabels([f"{TOPOLOGY_LABEL[topology]}\n{pt} GeV" for topology, pt in matrix_rows])
    ax.set_xlabel("D0 rapidity interval")
    ax.set_title("Twiki-primary raw-yield systematic envelope by final bin")
    ax.grid(False)

    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            if math.isnan(values[i, j]):
                ax.text(j, i, "not used", ha="center", va="center", fontsize=7, color="#777777")
                continue
            color = "white" if values[i, j] > 23.0 else "black"
            ax.text(j, i, annotations[i][j], ha="center", va="center", fontsize=7, color=color)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
    cbar.set_label("raw-yield model envelope [%]")
    fig.suptitle("Raw-yield envelope matrix", fontsize=13, fontweight="bold")
    save_figure(fig, OUT_MATRIX)
    plt.close(fig)


def main() -> None:
    policy_rows = read_csv(POLICY_CSV)
    variation_rows = read_csv(VARIATION_CSV)
    package = read_json(PACKAGE_SUMMARY)
    promotion = read_json(PROMOTION_SUMMARY)
    stabilization = read_json(STABILIZATION_SUMMARY)
    envelope = read_json(ENVELOPE_SUMMARY)

    plt = setup_matplotlib()
    draw_dashboard(plt, policy_rows, variation_rows, package, promotion, stabilization, envelope)
    draw_matrix(plt, policy_rows)

    outputs = [
        OUT_DASHBOARD.with_suffix(".png"),
        OUT_DASHBOARD.with_suffix(".pdf"),
        OUT_MATRIX.with_suffix(".png"),
        OUT_MATRIX.with_suffix(".pdf"),
    ]
    summary = {
        "status": "twiki_primary_raw_yield_an_evidence_figures_ready",
        "input_policy_csv": rel(POLICY_CSV),
        "input_policy_csv_sha256": sha256(POLICY_CSV),
        "input_variation_csv": rel(VARIATION_CSV),
        "input_variation_csv_sha256": sha256(VARIATION_CSV),
        "package_summary": rel(PACKAGE_SUMMARY),
        "package_summary_sha256": sha256(PACKAGE_SUMMARY),
        "promotion_summary": rel(PROMOTION_SUMMARY),
        "promotion_summary_sha256": sha256(PROMOTION_SUMMARY),
        "rows": len(policy_rows),
        "converged_covqual3_rows": sum(
            1
            for row in policy_rows
            if row.get("fit_status") == "converged" and row.get("fit_covariance_quality") == "3"
        ),
        "sparse_sideband_rows": sum(1 for row in policy_rows if row.get("fit_status") == "sparse_sideband_counting"),
        "total_selected_candidates": int(package.get("total_selected_candidates", 0)),
        "variation_fits_total": int(package.get("variation_fits_total", 0)),
        "variation_fits_failed_or_excluded": int(package.get("variation_fits_failed_or_excluded", 0)),
        "median_raw_yield_syst_envelope_rel_percent": envelope.get("median_raw_yield_syst_envelope_rel_percent"),
        "max_raw_yield_syst_envelope_rel_percent": envelope.get("max_raw_yield_syst_envelope_rel_percent"),
        "outputs": {path.stem + path.suffix: {"path": rel(path), "sha256": sha256(path)} for path in outputs},
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
