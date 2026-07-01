#!/usr/bin/env python3
"""Build a local DCA-template prompt-fraction fit diagnostic.

This fits the selected-data Dip3D proxy shape with local pThat0 truth prompt and
feeddown templates. It is intentionally not a final prompt-fraction product: the
data are not sideband subtracted, templates are local pThat0-only, and no pThat
stitching, D0 pT/y reweighting, or systematic variations are applied.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from dataclasses import dataclass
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
DERIVED = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_050_052"

READINESS_SUMMARY_JSON = DERIVED / "local_pthat0_dca_template_readiness_summary.json"
READINESS_SUMMARY_CSV = DERIVED / "local_pthat0_dca_template_readiness_summary.csv"
READINESS_HISTOGRAM_CSV = DERIVED / "local_pthat0_dca_template_readiness_histograms.csv"

FIT_CSV = DERIVED / "local_pthat0_dca_prompt_fraction_fit_diagnostic.csv"
FIT_SUMMARY_JSON = DERIVED / "local_pthat0_dca_prompt_fraction_fit_diagnostic_summary.json"
FIT_PLOT = PLOT_DIR / "local_pthat0_dca_prompt_fraction_fit_diagnostic.png"

DATA_GROUP = "data_selected_background_contaminated"
PROMPT_GROUP = "mc_truth_prompt"
FEEDDOWN_GROUP = "mc_truth_feeddown"
OBSERVABLE = "log10_abs_Dip3D_cm"
PROMOTION_STATUS = "diagnostic_only_local_dca_template_fit_not_final_prompt_fraction"
SPARSE_DATA_THRESHOLD = 100
BOOTSTRAP_TOYS = 400
RNG_SEED = 24063


@dataclass(frozen=True)
class TemplateBin:
    bin_id: str
    pt_range_GeV: str
    abs_y_range: str


FIT_COLUMNS = [
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "data_candidates",
    "prompt_template_candidates",
    "feeddown_template_candidates",
    "fitted_prompt_fraction",
    "bootstrap_uncertainty_low",
    "bootstrap_uncertainty_high",
    "truth_template_prompt_fraction",
    "pearson_chi2_like",
    "ndf",
    "chi2_like_per_ndf",
    "fit_quality_status",
    "promotion_status",
    "caveat",
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def format_value(value: object) -> object:
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        return f"{value:.8g}"
    return value


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: format_value(row.get(column, "")) for column in columns})


def readiness_bins() -> list[TemplateBin]:
    rows = read_csv(READINESS_SUMMARY_CSV)
    bins: list[TemplateBin] = []
    seen: set[str] = set()
    for row in rows:
        if row["sample_group"] != DATA_GROUP:
            continue
        bin_id = row["bin_id"]
        if bin_id in seen:
            continue
        seen.add(bin_id)
        bins.append(
            TemplateBin(
                bin_id=bin_id,
                pt_range_GeV=row["pt_range_GeV"],
                abs_y_range=row["abs_y_range"],
            )
        )
    if len(bins) != 6:
        raise ValueError(f"Expected 6 DCA fit bins, found {len(bins)}")
    return bins


def histogram_counts(rows: list[dict[str, str]], sample_group: str, bin_id: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    selected = [
        row
        for row in rows
        if row["sample_group"] == sample_group
        and row["bin_id"] == bin_id
        and row["observable"] == OBSERVABLE
    ]
    if len(selected) != 35:
        raise ValueError(f"Expected 35 {sample_group} histogram bins for {bin_id}, found {len(selected)}")
    selected.sort(key=lambda row: float(row["bin_low"]))
    lows = np.asarray([float(row["bin_low"]) for row in selected], dtype=float)
    highs = np.asarray([float(row["bin_high"]) for row in selected], dtype=float)
    counts = np.asarray([float(row["count"]) for row in selected], dtype=float)
    return lows, highs, counts


def normalize(counts: np.ndarray) -> np.ndarray:
    total = float(np.sum(counts))
    if total <= 0.0:
        raise ValueError("Cannot normalize an empty template")
    probs = counts.astype(float) / total
    probs = np.maximum(probs, 0.0)
    return probs / float(np.sum(probs))


def fit_prompt_fraction(
    data_counts: np.ndarray,
    prompt_counts: np.ndarray,
    feeddown_counts: np.ndarray,
) -> tuple[float, float, int, float]:
    data_total = float(np.sum(data_counts))
    prompt_prob = normalize(prompt_counts)
    feeddown_prob = normalize(feeddown_counts)
    grid = np.linspace(0.0, 1.0, 2001)
    model = grid[:, None] * prompt_prob[None, :] + (1.0 - grid[:, None]) * feeddown_prob[None, :]
    expected = data_total * np.maximum(model, 1.0e-12)
    chi2 = np.sum((data_counts[None, :] - expected) ** 2 / (expected + 1.0), axis=1)
    best_index = int(np.argmin(chi2))
    best_fraction = float(grid[best_index])
    ndf = max(int(np.count_nonzero(data_counts + prompt_counts + feeddown_counts) - 1), 1)
    best_chi2 = float(chi2[best_index])
    return best_fraction, best_chi2, ndf, best_chi2 / ndf


def bootstrap_uncertainty(
    rng: np.random.Generator,
    data_counts: np.ndarray,
    prompt_counts: np.ndarray,
    feeddown_counts: np.ndarray,
) -> tuple[float, float]:
    data_total = int(np.sum(data_counts))
    prompt_total = int(np.sum(prompt_counts))
    feeddown_total = int(np.sum(feeddown_counts))
    data_prob = normalize(data_counts)
    prompt_prob = normalize(prompt_counts)
    feeddown_prob = normalize(feeddown_counts)
    toys: list[float] = []
    for _ in range(BOOTSTRAP_TOYS):
        data_toy = rng.multinomial(data_total, data_prob)
        prompt_toy = rng.multinomial(prompt_total, prompt_prob)
        feeddown_toy = rng.multinomial(feeddown_total, feeddown_prob)
        fit, _, _, _ = fit_prompt_fraction(data_toy, prompt_toy, feeddown_toy)
        toys.append(fit)
    values = np.asarray(toys, dtype=float)
    low, high = np.percentile(values, [16.0, 84.0])
    median = float(np.median(values))
    return max(median - float(low), 0.0), max(float(high) - median, 0.0)


def fit_quality(data_total: int, prompt_total: int, feeddown_total: int, chi2_per_ndf: float) -> str:
    if data_total < SPARSE_DATA_THRESHOLD:
        return "sparse_data_diagnostic_fit"
    if min(prompt_total, feeddown_total) < SPARSE_DATA_THRESHOLD:
        return "sparse_template_diagnostic_fit"
    if chi2_per_ndf > 10.0:
        return "poor_shape_closure_diagnostic_fit"
    return "diagnostic_fit_available"


def build_rows() -> tuple[list[dict[str, object]], dict[str, object]]:
    readiness_summary = json.loads(READINESS_SUMMARY_JSON.read_text())
    hist_rows = read_csv(READINESS_HISTOGRAM_CSV)
    rng = np.random.default_rng(RNG_SEED)
    rows: list[dict[str, object]] = []
    total_data = 0
    weighted_prompt = 0.0
    sparse_rows = 0
    for template_bin in readiness_bins():
        _, _, data_counts = histogram_counts(hist_rows, DATA_GROUP, template_bin.bin_id)
        _, _, prompt_counts = histogram_counts(hist_rows, PROMPT_GROUP, template_bin.bin_id)
        _, _, feeddown_counts = histogram_counts(hist_rows, FEEDDOWN_GROUP, template_bin.bin_id)
        data_total = int(np.sum(data_counts))
        prompt_total = int(np.sum(prompt_counts))
        feeddown_total = int(np.sum(feeddown_counts))
        fitted_prompt, chi2, ndf, chi2_per_ndf = fit_prompt_fraction(
            data_counts,
            prompt_counts,
            feeddown_counts,
        )
        unc_low, unc_high = bootstrap_uncertainty(rng, data_counts, prompt_counts, feeddown_counts)
        truth_prompt = prompt_total / (prompt_total + feeddown_total) if (prompt_total + feeddown_total) else 0.0
        quality = fit_quality(data_total, prompt_total, feeddown_total, chi2_per_ndf)
        if quality != "diagnostic_fit_available":
            sparse_rows += 1
        total_data += data_total
        weighted_prompt += data_total * fitted_prompt
        rows.append(
            {
                "bin_id": template_bin.bin_id,
                "pt_range_GeV": template_bin.pt_range_GeV,
                "abs_y_range": template_bin.abs_y_range,
                "data_candidates": data_total,
                "prompt_template_candidates": prompt_total,
                "feeddown_template_candidates": feeddown_total,
                "fitted_prompt_fraction": fitted_prompt,
                "bootstrap_uncertainty_low": unc_low,
                "bootstrap_uncertainty_high": unc_high,
                "truth_template_prompt_fraction": truth_prompt,
                "pearson_chi2_like": chi2,
                "ndf": ndf,
                "chi2_like_per_ndf": chi2_per_ndf,
                "fit_quality_status": quality,
                "promotion_status": PROMOTION_STATUS,
                "caveat": (
                    "Local pThat0 Dip3D proxy template fit only; data are not sideband subtracted "
                    "and templates use local pThat0 proxy material rather than final lxplus-validated "
                    "2024 Twiki forced-D0 sources."
                ),
            }
        )
    weighted_fit = weighted_prompt / total_data if total_data else 0.0
    prompt_values = [float(row["fitted_prompt_fraction"]) for row in rows]
    chi2_values = [float(row["chi2_like_per_ndf"]) for row in rows]
    summary = {
        "accepted_scope_requested": (
            "Local pThat0 Dip3D proxy prompt-fraction template-fit diagnostic; not a final "
            "prompt-fraction correction or DCA-template result."
        ),
        "fit_csv": rel(FIT_CSV),
        "fit_rows": len(rows),
        "bins_with_fit": sum(1 for row in rows if row["fit_quality_status"] != "failed"),
        "sparse_or_poor_fit_rows": sparse_rows,
        "data_candidates_total": total_data,
        "prompt_template_candidates_total": int(readiness_summary["mc_truth_prompt_template_candidates"]),
        "feeddown_template_candidates_total": int(readiness_summary["mc_truth_feeddown_template_candidates"]),
        "weighted_fitted_prompt_fraction": weighted_fit,
        "fitted_prompt_fraction_min": min(prompt_values),
        "fitted_prompt_fraction_max": max(prompt_values),
        "max_chi2_like_per_ndf": max(chi2_values),
        "bootstrap_toys": BOOTSTRAP_TOYS,
        "rng_seed": RNG_SEED,
        "source_readiness_summary": rel(READINESS_SUMMARY_JSON),
        "source_readiness_summary_sha256": sha256(READINESS_SUMMARY_JSON),
        "source_readiness_csv": rel(READINESS_SUMMARY_CSV),
        "source_readiness_csv_sha256": sha256(READINESS_SUMMARY_CSV),
        "source_readiness_histograms": rel(READINESS_HISTOGRAM_CSV),
        "source_readiness_histograms_sha256": sha256(READINESS_HISTOGRAM_CSV),
        "plot_png": rel(FIT_PLOT),
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": [
            "sideband-subtracted or simultaneous mass-DCA data fit",
            "accepted final DCA observable and fit model",
            "validated prompt/feeddown templates from the final lxplus-validated 2024 Twiki sources",
            "D0 pT/y reweighting of prompt/feeddown templates",
            "systematic variations and bin-level propagation",
        ],
    }
    return rows, summary


def make_plot(rows: list[dict[str, object]]) -> None:
    hist_rows = read_csv(READINESS_HISTOGRAM_CSV)
    bins = readiness_bins()
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 3, figsize=(15, 8.8), facecolor="white", sharex=True)
    fig.suptitle("Local DCA-Template Prompt-Fraction Fit Diagnostic", fontsize=16, fontweight="bold")
    row_by_bin = {str(row["bin_id"]): row for row in rows}
    for ax, template_bin in zip(axes.ravel(), bins, strict=True):
        lows, highs, data_counts = histogram_counts(hist_rows, DATA_GROUP, template_bin.bin_id)
        _, _, prompt_counts = histogram_counts(hist_rows, PROMPT_GROUP, template_bin.bin_id)
        _, _, feeddown_counts = histogram_counts(hist_rows, FEEDDOWN_GROUP, template_bin.bin_id)
        centers = 0.5 * (lows + highs)
        data_prob = normalize(data_counts)
        prompt_prob = normalize(prompt_counts)
        feeddown_prob = normalize(feeddown_counts)
        fit = float(row_by_bin[template_bin.bin_id]["fitted_prompt_fraction"])
        model_prob = fit * prompt_prob + (1.0 - fit) * feeddown_prob
        ax.step(centers, data_prob, where="mid", color="#222222", linewidth=1.9, label="data")
        ax.step(centers, model_prob, where="mid", color="#3b7f5a", linewidth=1.8, label="fit")
        ax.step(centers, prompt_prob, where="mid", color="#3f6fa8", linewidth=1.1, alpha=0.85, label="prompt")
        ax.step(centers, feeddown_prob, where="mid", color="#c85c4a", linewidth=1.1, alpha=0.85, label="feeddown")
        ax.set_title(
            f"{template_bin.pt_range_GeV} GeV, |y| {template_bin.abs_y_range}\n"
            f"f_prompt={fit:.3f}, Ndata={int(row_by_bin[template_bin.bin_id]['data_candidates'])}",
            fontsize=10,
        )
        ax.grid(axis="y", alpha=0.25)
        ax.set_ylim(bottom=0.0)
        ax.text(
            0.02,
            0.95,
            str(row_by_bin[template_bin.bin_id]["fit_quality_status"]).replace("_", " "),
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=7,
            color="#444444",
        )
    for ax in axes[-1, :]:
        ax.set_xlabel("log10(|Dip3D| / cm)")
    for ax in axes[:, 0]:
        ax.set_ylabel("unit-normalized candidates")
    axes[0, 0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.text(
        0.02,
        0.01,
        "Diagnostic only: selected data are background contaminated; templates use local pThat0 proxy material, not final lxplus-validated 2024 Twiki forced-D0 sources.",
        fontsize=9,
        color="#222222",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.93))
    fig.savefig(FIT_PLOT, dpi=170, facecolor="white", edgecolor="white")
    plt.close(fig)
    with Image.open(FIT_PLOT) as image:
        image.convert("RGB").save(FIT_PLOT)


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    rows, summary = build_rows()
    write_csv(FIT_CSV, FIT_COLUMNS, rows)
    make_plot(rows)
    summary["fit_csv_sha256"] = sha256(FIT_CSV)
    summary["plot_png_sha256"] = sha256(FIT_PLOT)
    FIT_SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
