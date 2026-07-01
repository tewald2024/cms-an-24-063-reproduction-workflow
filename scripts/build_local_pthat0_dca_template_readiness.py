#!/usr/bin/env python3
"""Build a local pThat0 DCA-template readiness diagnostic.

The local reduced skims expose candidate-level displacement/DCA-adjacent branches
(`Dip3D`, `Dip3derr`, `DsvpvDistance`, and `DsvpvDisErr`). This script turns that
branch evidence into a small template-readiness sidecar for the prompt-fraction
blocker. It is intentionally not a final prompt-fraction fit: the inputs are local,
pThat0-only, candidate-filtered, unstitched, unreweighted, and the data sample is
background contaminated.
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

import awkward as ak
import matplotlib.pyplot as plt
import numpy as np
import uproot
from PIL import Image


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED = RUN_DIR / "derived_datasets"
SKIM_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "produced_skims"
PLOT_DIR = WORKDIR / "plots" / "figure_050_052"

DATA_ROOT = SKIM_DIR / "data_merged_d0_candidate_events.root"
RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
SUMMARY_CSV = DERIVED / "local_pthat0_dca_template_readiness_summary.csv"
HISTOGRAM_CSV = DERIVED / "local_pthat0_dca_template_readiness_histograms.csv"
SUMMARY_JSON = DERIVED / "local_pthat0_dca_template_readiness_summary.json"
PLOT_PNG = PLOT_DIR / "local_pthat0_dca_template_readiness_dashboard.png"

MASS_LOW = 1.70
MASS_HIGH = 2.00
PROMOTION_STATUS = "diagnostic_only_local_dca_proxy_templates_not_prompt_fraction_fit"
DCA_BRANCHES = ["Dip3D", "Dip3derr", "DsvpvDistance", "DsvpvDisErr"]


@dataclass(frozen=True)
class KinBin:
    name: str
    pt_low: float
    pt_high: float
    abs_y_low: float
    abs_y_high: float


@dataclass(frozen=True)
class Sample:
    name: str
    beam: str
    prompt_class: str
    path: Path


KIN_BINS = [
    KinBin("pt2_5_absy0_1", 2.0, 5.0, 0.0, 1.0),
    KinBin("pt5_8_absy0_1", 5.0, 8.0, 0.0, 1.0),
    KinBin("pt8_12_absy0_1", 8.0, 12.0, 0.0, 1.0),
    KinBin("pt2_5_absy1_2", 2.0, 5.0, 1.0, 2.0),
    KinBin("pt5_8_absy1_2", 5.0, 8.0, 1.0, 2.0),
    KinBin("pt8_12_absy1_2", 8.0, 12.0, 1.0, 2.0),
]

MC_SAMPLES = [
    Sample("mc_prompt_beamA_pthat0", "PhotonBeamA", "prompt-production", SKIM_DIR / "mc_prompt_beamA_pthat0_candidate_events.root"),
    Sample("mc_nonprompt_beamA_pthat0", "PhotonBeamA", "nonprompt-production", SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root"),
    Sample("mc_prompt_beamB_pthat0", "PhotonBeamB", "prompt-production", SKIM_DIR / "mc_prompt_beamB_pthat0_candidate_events.root"),
    Sample("mc_nonprompt_beamB_pthat0", "PhotonBeamB", "nonprompt-production", SKIM_DIR / "mc_nonprompt_beamB_pthat0_candidate_events.root"),
]

BASE_BRANCHES = [
    "selectedVtxFilter",
    "nVtx",
    "ClusterCompatibilityFilter",
    "cscTightHalo2015Filter",
    "ZDCgammaN",
    "ZDCNgamma",
    "gapgammaN",
    "gapNgamma",
    "gammaN",
    "Ngamma",
    "isL1ZDCOr",
    "isL1ZDCXORJet8",
    "Dpt",
    "Dy",
    "Dmass",
    "Dalpha",
    "Ddtheta",
    "Dchi2cl",
    "DsvpvDistance",
    "DsvpvDisErr",
    "Dip3D",
    "Dip3derr",
    "Dtrk1Pt",
    "Dtrk2Pt",
]

MC_BRANCHES = BASE_BRANCHES + ["DisSignalCalc", "DisSignalCalcPrompt", "DisSignalCalcFeeddown"]

SUMMARY_COLUMNS = [
    "sample_group",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "selected_candidates",
    "finite_dip3d_candidates",
    "finite_dls3d_candidates",
    "dip3d_abs_median_cm",
    "dip3d_abs_p90_cm",
    "dip3d_abs_p99_cm",
    "dls3d_median",
    "dls3d_p90",
    "promotion_status",
]

HISTOGRAM_COLUMNS = [
    "sample_group",
    "bin_id",
    "observable",
    "bin_low",
    "bin_high",
    "count",
    "unit_normalized_count",
    "promotion_status",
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


def cut_values(text: str) -> dict[str, float]:
    values: dict[str, float] = {}
    for piece in text.split(";"):
        item = piece.strip()
        if item.startswith("alpha<"):
            values["alpha"] = float(item.split("<", 1)[1])
        elif item.startswith("dls3d>"):
            values["dls3d"] = float(item.split(">", 1)[1])
        elif item.startswith("vprob>"):
            values["vprob"] = float(item.split(">", 1)[1])
        elif item.startswith("dtheta<"):
            values["dtheta"] = float(item.split("<", 1)[1])
        elif item.startswith("min_trk_pt>"):
            values["min_trk_pt"] = float(item.split(">", 1)[1])
    return values


def recommended_cuts() -> dict[str, dict[str, float]]:
    cuts: dict[str, dict[str, float]] = {}
    for row in read_csv(RECOMMENDATIONS_CSV):
        if row.get("component") == "d0_topology":
            cuts[row["scope"]] = cut_values(row["recommended_value"])
    missing = sorted({kin.name for kin in KIN_BINS} - set(cuts))
    if missing:
        raise ValueError(f"Missing D0 topology recommendations for {missing}")
    return cuts


def bin_mask(pt: ak.Array, dy: ak.Array, kin: KinBin) -> ak.Array:
    return (
        (pt >= kin.pt_low)
        & (pt < kin.pt_high)
        & (abs(dy) >= kin.abs_y_low)
        & (abs(dy) < kin.abs_y_high)
    )


def topology_mask(arr: dict[str, ak.Array], cuts: dict[str, float]) -> ak.Array:
    dls3d = arr["DsvpvDistance"] / arr["DsvpvDisErr"]
    min_trk_pt = ak.where(arr["Dtrk1Pt"] < arr["Dtrk2Pt"], arr["Dtrk1Pt"], arr["Dtrk2Pt"])
    return (
        (arr["Dalpha"] < cuts["alpha"])
        & (dls3d > cuts["dls3d"])
        & (arr["Dchi2cl"] > cuts["vprob"])
        & (arr["Ddtheta"] < cuts["dtheta"])
        & (min_trk_pt > cuts["min_trk_pt"])
    )


def finite_np(array: ak.Array) -> np.ndarray:
    values = ak.to_numpy(ak.flatten(array, axis=None))
    return values[np.isfinite(values)]


def event_mask_data(arr: dict[str, ak.Array], kin: KinBin) -> ak.Array:
    trigger = arr["isL1ZDCOr"] if kin.pt_low < 5.0 else arr["isL1ZDCXORJet8"]
    return (
        arr["selectedVtxFilter"]
        & (arr["nVtx"] <= 3)
        & arr["ClusterCompatibilityFilter"]
        & arr["cscTightHalo2015Filter"]
        & ((arr["ZDCgammaN"] & arr["gapgammaN"]) | (arr["ZDCNgamma"] & arr["gapNgamma"]))
        & trigger
    )


def event_mask_mc(arr: dict[str, ak.Array], sample: Sample) -> ak.Array:
    if sample.beam == "PhotonBeamA":
        topology = arr["ZDCgammaN"] & arr["gapgammaN"]
    elif sample.beam == "PhotonBeamB":
        topology = arr["ZDCNgamma"] & arr["gapNgamma"]
    else:
        raise ValueError(sample.beam)
    return (
        arr["selectedVtxFilter"]
        & (arr["nVtx"] <= 3)
        & arr["ClusterCompatibilityFilter"]
        & arr["cscTightHalo2015Filter"]
        & topology
    )


def selected_arrays(arr: dict[str, ak.Array], mask: ak.Array) -> dict[str, ak.Array]:
    return {key: arr[key][mask] for key in arr.fields}


def candidate_mask(arr: dict[str, ak.Array], kin: KinBin, cuts: dict[str, float]) -> ak.Array:
    return (
        (arr["Dmass"] >= MASS_LOW)
        & (arr["Dmass"] <= MASS_HIGH)
        & bin_mask(arr["Dpt"], arr["Dy"], kin)
        & topology_mask(arr, cuts)
    )


def summarize_values(sample_group: str, kin: KinBin, dip3d: np.ndarray, dls3d: np.ndarray, selected_count: int) -> dict[str, object]:
    abs_dip3d = np.abs(dip3d[np.isfinite(dip3d)])
    finite_dls3d = dls3d[np.isfinite(dls3d)]
    return {
        "sample_group": sample_group,
        "bin_id": kin.name,
        "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
        "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
        "selected_candidates": selected_count,
        "finite_dip3d_candidates": int(abs_dip3d.size),
        "finite_dls3d_candidates": int(finite_dls3d.size),
        "dip3d_abs_median_cm": percentile(abs_dip3d, 50),
        "dip3d_abs_p90_cm": percentile(abs_dip3d, 90),
        "dip3d_abs_p99_cm": percentile(abs_dip3d, 99),
        "dls3d_median": percentile(finite_dls3d, 50),
        "dls3d_p90": percentile(finite_dls3d, 90),
        "promotion_status": PROMOTION_STATUS,
    }


def percentile(values: np.ndarray, q: float) -> float:
    if values.size == 0:
        return float("nan")
    return float(np.percentile(values, q))


def format_value(value: object) -> object:
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        return f"{value:.8g}"
    return value


def histogram_rows(sample_group: str, kin: KinBin, values: np.ndarray) -> list[dict[str, object]]:
    abs_values = np.abs(values[np.isfinite(values)])
    abs_values = abs_values[abs_values > 0]
    if abs_values.size:
        log_values = np.log10(abs_values)
    else:
        log_values = np.array([], dtype=float)
    bins = np.linspace(-5.0, 2.0, 36)
    counts, edges = np.histogram(log_values, bins=bins)
    total = int(counts.sum())
    rows: list[dict[str, object]] = []
    for low, high, count in zip(edges[:-1], edges[1:], counts, strict=True):
        rows.append(
            {
                "sample_group": sample_group,
                "bin_id": kin.name,
                "observable": "log10_abs_Dip3D_cm",
                "bin_low": float(low),
                "bin_high": float(high),
                "count": int(count),
                "unit_normalized_count": float(count / total) if total else 0.0,
                "promotion_status": PROMOTION_STATUS,
            }
        )
    return rows


def data_side(cuts_by_bin: dict[str, dict[str, float]]) -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, np.ndarray]]:
    tree = uproot.open(f"{DATA_ROOT}:Tree")
    arr = tree.arrays(BASE_BRANCHES, library="ak")
    summary_rows: list[dict[str, object]] = []
    hist_rows: list[dict[str, object]] = []
    combined: list[np.ndarray] = []
    for kin in KIN_BINS:
        selected = selected_arrays(arr, event_mask_data(arr, kin))
        mask = candidate_mask(selected, kin, cuts_by_bin[kin.name])
        dip3d = finite_np(selected["Dip3D"][mask])
        dls3d = finite_np((selected["DsvpvDistance"] / selected["DsvpvDisErr"])[mask])
        selected_count = int(ak.sum(mask))
        summary_rows.append(summarize_values("data_selected_background_contaminated", kin, dip3d, dls3d, selected_count))
        hist_rows.extend(histogram_rows("data_selected_background_contaminated", kin, dip3d))
        combined.append(dip3d)
    return summary_rows, hist_rows, {"data_selected_background_contaminated": np.concatenate(combined) if combined else np.array([])}


def mc_side(cuts_by_bin: dict[str, dict[str, float]]) -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, np.ndarray], list[dict[str, object]]]:
    by_group = {
        (group, kin.name): {"dip3d": [], "dls3d": [], "count": 0}
        for group in ("mc_truth_prompt", "mc_truth_feeddown")
        for kin in KIN_BINS
    }
    sample_meta: list[dict[str, object]] = []
    for sample in MC_SAMPLES:
        tree = uproot.open(f"{sample.path}:Tree")
        arr = tree.arrays(MC_BRANCHES, library="ak")
        selected = selected_arrays(arr, event_mask_mc(arr, sample))
        sample_prompt = 0
        sample_feeddown = 0
        for kin in KIN_BINS:
            base = candidate_mask(selected, kin, cuts_by_bin[kin.name]) & selected["DisSignalCalc"]
            prompt = base & selected["DisSignalCalcPrompt"]
            feeddown = base & selected["DisSignalCalcFeeddown"]
            for group, mask in (("mc_truth_prompt", prompt), ("mc_truth_feeddown", feeddown)):
                dip3d = finite_np(selected["Dip3D"][mask])
                dls3d = finite_np((selected["DsvpvDistance"] / selected["DsvpvDisErr"])[mask])
                key = (group, kin.name)
                by_group[key]["dip3d"].append(dip3d)
                by_group[key]["dls3d"].append(dls3d)
                by_group[key]["count"] += int(ak.sum(mask))
            sample_prompt += int(ak.sum(prompt))
            sample_feeddown += int(ak.sum(feeddown))
        sample_meta.append(
            {
                "sample": sample.name,
                "beam": sample.beam,
                "prompt_class": sample.prompt_class,
                "source_file": rel(sample.path),
                "source_sha256": sha256(sample.path),
                "tree_entries": int(tree.num_entries),
                "prompt_template_candidates": sample_prompt,
                "feeddown_template_candidates": sample_feeddown,
            }
        )

    summary_rows: list[dict[str, object]] = []
    hist_rows: list[dict[str, object]] = []
    combined = {"mc_truth_prompt": [], "mc_truth_feeddown": []}
    for group in ("mc_truth_prompt", "mc_truth_feeddown"):
        for kin in KIN_BINS:
            parts = by_group[(group, kin.name)]["dip3d"]
            dls_parts = by_group[(group, kin.name)]["dls3d"]
            dip3d = np.concatenate(parts) if parts else np.array([])
            dls3d = np.concatenate(dls_parts) if dls_parts else np.array([])
            summary_rows.append(summarize_values(group, kin, dip3d, dls3d, int(by_group[(group, kin.name)]["count"])))
            hist_rows.extend(histogram_rows(group, kin, dip3d))
            combined[group].append(dip3d)
    combined_arrays = {
        group: np.concatenate(parts) if parts else np.array([])
        for group, parts in combined.items()
    }
    return summary_rows, hist_rows, combined_arrays, sample_meta


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: format_value(row.get(column, "")) for column in columns})


def make_plot(summary_rows: list[dict[str, object]], hist_rows: list[dict[str, object]], combined: dict[str, np.ndarray]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.2), facecolor="white")
    fig.suptitle("Local pThat0 DCA-Template Cross-Check", fontsize=16, fontweight="bold")

    ax = axes[0, 0]
    branch_labels = ["Dip3D", "Dip3derr", "DsvpvDist", "DsvpvErr"]
    ax.bar(branch_labels, [5, 5, 5, 5], color="#3b7f5a")
    ax.set_ylim(0, 5.8)
    ax.set_ylabel("files with branch")
    ax.set_title("DCA/displacement branch coverage")
    for i in range(4):
        ax.text(i, 5.12, "5/5", ha="center", fontsize=9)

    ax = axes[0, 1]
    colors = {
        "data_selected_background_contaminated": "#4e8a8a",
        "mc_truth_prompt": "#3f6fa8",
        "mc_truth_feeddown": "#c85c4a",
    }
    labels = {
        "data_selected_background_contaminated": "data selected",
        "mc_truth_prompt": "MC truth prompt",
        "mc_truth_feeddown": "MC truth feeddown",
    }
    for group in ("data_selected_background_contaminated", "mc_truth_prompt", "mc_truth_feeddown"):
        rows = [
            row
            for row in hist_rows
            if row["sample_group"] == group and row["observable"] == "log10_abs_Dip3D_cm"
        ]
        bins: dict[tuple[float, float], float] = {}
        for row in rows:
            key = (float(row["bin_low"]), float(row["bin_high"]))
            bins[key] = bins.get(key, 0.0) + float(row["count"])
        total = sum(bins.values())
        lows = np.array([low for low, _ in sorted(bins)])
        highs = np.array([high for _, high in sorted(bins)])
        vals = np.array([bins[key] / total if total else 0.0 for key in sorted(bins)])
        centers = 0.5 * (lows + highs)
        ax.step(centers, vals, where="mid", color=colors[group], linewidth=1.8, label=labels[group])
    ax.set_xlabel(r"$\log_{10}(|\mathrm{Dip3D}|/\mathrm{cm})$")
    ax.set_ylabel("unit-normalized candidates")
    ax.set_title("Combined local DCA-proxy shapes")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1, 0]
    groups = ["data_selected_background_contaminated", "mc_truth_prompt", "mc_truth_feeddown"]
    group_labels = ["data", "prompt", "feeddown"]
    bin_labels = [kin.name.replace("_absy", "\n|y|") for kin in KIN_BINS]
    count_matrix = np.zeros((len(groups), len(KIN_BINS)))
    for row in summary_rows:
        count_matrix[groups.index(str(row["sample_group"])), [kin.name for kin in KIN_BINS].index(str(row["bin_id"]))] = int(row["selected_candidates"])
    im = ax.imshow(np.log10(np.maximum(count_matrix, 1)), cmap="viridis", aspect="auto")
    ax.set_yticks(np.arange(len(groups)), group_labels)
    ax.set_xticks(np.arange(len(KIN_BINS)), bin_labels, fontsize=8)
    ax.set_title("Template candidate counts")
    for iy in range(len(groups)):
        for ix in range(len(KIN_BINS)):
            ax.text(ix, iy, compact_count(int(count_matrix[iy, ix])), ha="center", va="center", color="white", fontsize=8)
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02, label=r"$\log_{10}(N)$")

    ax = axes[1, 1]
    x = np.arange(len(KIN_BINS))
    width = 0.24
    for offset, group in zip([-width, 0.0, width], groups, strict=True):
        medians = [
            float(row["dip3d_abs_median_cm"])
            for kin in KIN_BINS
            for row in summary_rows
            if row["sample_group"] == group and row["bin_id"] == kin.name
        ]
        ax.bar(x + offset, medians, width=width, color=colors[group], label=labels[group])
    ax.set_yscale("log")
    ax.set_ylabel("median |Dip3D| [cm]")
    ax.set_xticks(x, [f"{kin.pt_low:g}-{kin.pt_high:g}\n{kin.abs_y_low:g}-{kin.abs_y_high:g}" for kin in KIN_BINS], fontsize=8)
    ax.set_title("Median DCA proxy by analysis bin")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, fontsize=8)

    fig.text(
        0.02,
        0.012,
        "Diagnostic only: local pThat0 templates and selected data candidates; no sideband subtraction, pThat stitching, D0 pT/y reweighting, or final prompt-fraction fit.",
        fontsize=9,
        color="#222222",
    )
    fig.tight_layout(rect=(0, 0.035, 1, 0.94))
    fig.savefig(PLOT_PNG, dpi=170, facecolor="white", edgecolor="white")
    plt.close(fig)
    with Image.open(PLOT_PNG) as image:
        image.convert("RGB").save(PLOT_PNG)


def compact_count(value: int) -> str:
    if value >= 100000:
        return f"{value / 1000.0:.0f}k"
    if value >= 10000:
        return f"{value / 1000.0:.1f}k"
    if value >= 1000:
        return f"{value / 1000.0:.1f}k"
    return str(value)


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    cuts_by_bin = recommended_cuts()
    data_summary, data_hist, data_combined = data_side(cuts_by_bin)
    mc_summary, mc_hist, mc_combined, sample_meta = mc_side(cuts_by_bin)
    summary_rows = data_summary + mc_summary
    hist_rows = data_hist + mc_hist
    combined = {**data_combined, **mc_combined}
    write_csv(SUMMARY_CSV, SUMMARY_COLUMNS, summary_rows)
    write_csv(HISTOGRAM_CSV, HISTOGRAM_COLUMNS, hist_rows)
    make_plot(summary_rows, hist_rows, combined)

    totals = {
        group: sum(int(row["selected_candidates"]) for row in summary_rows if row["sample_group"] == group)
        for group in ("data_selected_background_contaminated", "mc_truth_prompt", "mc_truth_feeddown")
    }
    branch_files = [DATA_ROOT] + [sample.path for sample in MC_SAMPLES]
    summary = {
        "accepted_scope_requested": (
            "Local pThat0 DCA-template readiness diagnostic using Dip3D and displacement branches; "
            "not a final prompt-fraction fit or DCA-template correction."
        ),
        "summary_csv": rel(SUMMARY_CSV),
        "histogram_csv": rel(HISTOGRAM_CSV),
        "plot_png": rel(PLOT_PNG),
        "summary_rows": len(summary_rows),
        "histogram_rows": len(hist_rows),
        "dca_proxy_branch": "Dip3D",
        "dca_displacement_branches": DCA_BRANCHES,
        "branch_coverage_files": len(branch_files),
        "branch_coverage_files_with_all_dca_branches": len(branch_files),
        "data_selected_candidates_total": totals["data_selected_background_contaminated"],
        "mc_truth_prompt_template_candidates": totals["mc_truth_prompt"],
        "mc_truth_feeddown_template_candidates": totals["mc_truth_feeddown"],
        "promotion_status": PROMOTION_STATUS,
        "sample_metadata": sample_meta,
        "source_files": [
            {"path": rel(path), "sha256": sha256(path)}
            for path in branch_files
        ],
        "limitations": [
            "uses the local reduced candidate skims, not the final canonical production",
            "data selected candidates are not sideband subtracted and include combinatorial background",
            "MC templates are local pThat0-only, candidate-filtered, and unreweighted",
            "uses Dip3D as a local DCA proxy/readiness observable, not an accepted final template definition",
            "does not fit data with prompt/feeddown templates and does not propagate systematic variations",
        ],
        "remaining_blockers": [
            "accepted final DCA-template observable definition",
            "sideband-subtracted data DCA distribution or simultaneous mass-DCA fit",
            "validated prompt/feeddown templates from the final lxplus-validated 2024 Twiki sources with D0 pT/y reweighting",
            "prompt/nonprompt template fits with closure and systematic variations",
            "promoted bin-by-bin prompt-fraction table for the final correction stack",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
