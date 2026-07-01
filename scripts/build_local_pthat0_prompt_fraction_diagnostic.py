#!/usr/bin/env python3
"""Build a local pThat0 truth prompt-composition diagnostic.

This is not the final DCA prompt-fraction product. The local skims are capped pThat0
candidate-filtered MC samples, and this truth-composition diagnostic does not build the
sideband-subtracted DCA template fit needed by the analysis-note prompt-fraction
extraction. A companion DCA-readiness sidecar records the local displacement/DCA-proxy
branch availability separately.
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

RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
SUMMARY_CSV = DERIVED / "local_pthat0_prompt_fraction_diagnostic_summary.csv"
SUMMARY_JSON = DERIVED / "local_pthat0_prompt_fraction_diagnostic_summary.json"
PLOT_PNG = PLOT_DIR / "local_pthat0_prompt_fraction_diagnostic.png"

MASS_LOW = 1.70
MASS_HIGH = 2.00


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

SAMPLES = [
    Sample("mc_prompt_beamA_pthat0", "PhotonBeamA", "prompt", SKIM_DIR / "mc_prompt_beamA_pthat0_candidate_events.root"),
    Sample(
        "mc_nonprompt_beamA_pthat0",
        "PhotonBeamA",
        "nonprompt",
        SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root",
    ),
    Sample("mc_prompt_beamB_pthat0", "PhotonBeamB", "prompt", SKIM_DIR / "mc_prompt_beamB_pthat0_candidate_events.root"),
    Sample(
        "mc_nonprompt_beamB_pthat0",
        "PhotonBeamB",
        "nonprompt",
        SKIM_DIR / "mc_nonprompt_beamB_pthat0_candidate_events.root",
    ),
]

BRANCHES = [
    "selectedVtxFilter",
    "nVtx",
    "ClusterCompatibilityFilter",
    "cscTightHalo2015Filter",
    "ZDCgammaN",
    "ZDCNgamma",
    "gapgammaN",
    "gapNgamma",
    "Dpt",
    "Dy",
    "Dmass",
    "Dalpha",
    "Ddtheta",
    "Dchi2cl",
    "DsvpvDistance",
    "DsvpvDisErr",
    "Dtrk1Pt",
    "Dtrk2Pt",
    "DisSignalCalc",
    "DisSignalCalcPrompt",
    "DisSignalCalcFeeddown",
]

COLUMNS = [
    "sample",
    "beam",
    "prompt_class",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "selected_signal_candidates",
    "prompt_signal_candidates",
    "feeddown_signal_candidates",
    "unclassified_signal_candidates",
    "prompt_fraction",
    "prompt_fraction_stat_uncertainty",
    "feeddown_fraction",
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


def efficiency(numerator: int, denominator: int) -> tuple[float, float]:
    if denominator <= 0:
        return 0.0, 0.0
    frac = numerator / denominator
    unc = math.sqrt(max(frac * (1.0 - frac), 0.0) / denominator)
    return frac, unc


def format_value(value: object) -> object:
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        return f"{value:.8g}"
    return value


def sample_rows(sample: Sample, cuts_by_bin: dict[str, dict[str, float]]) -> tuple[list[dict[str, object]], dict[str, object]]:
    tree = uproot.open(f"{sample.path}:Tree")
    arr = tree.arrays(BRANCHES, library="ak")
    if sample.beam == "PhotonBeamA":
        topology = arr["ZDCgammaN"] & arr["gapgammaN"]
    elif sample.beam == "PhotonBeamB":
        topology = arr["ZDCNgamma"] & arr["gapNgamma"]
    else:
        raise ValueError(sample.beam)
    event_mask = (
        arr["selectedVtxFilter"]
        & (arr["nVtx"] <= 3)
        & arr["ClusterCompatibilityFilter"]
        & arr["cscTightHalo2015Filter"]
        & topology
    )
    selected = {key: arr[key][event_mask] for key in arr.fields}
    mass_window = (selected["Dmass"] >= MASS_LOW) & (selected["Dmass"] <= MASS_HIGH)

    rows: list[dict[str, object]] = []
    sample_signal = 0
    sample_prompt = 0
    sample_feeddown = 0
    for kin in KIN_BINS:
        mask = mass_window & bin_mask(selected["Dpt"], selected["Dy"], kin) & topology_mask(selected, cuts_by_bin[kin.name])
        signal = mask & selected["DisSignalCalc"]
        prompt = signal & selected["DisSignalCalcPrompt"]
        feeddown = signal & selected["DisSignalCalcFeeddown"]
        selected_signal = int(ak.sum(signal))
        prompt_count = int(ak.sum(prompt))
        feeddown_count = int(ak.sum(feeddown))
        classified = prompt_count + feeddown_count
        unclassified = max(selected_signal - classified, 0)
        prompt_frac, prompt_unc = efficiency(prompt_count, classified)
        feeddown_frac, _ = efficiency(feeddown_count, classified)
        sample_signal += selected_signal
        sample_prompt += prompt_count
        sample_feeddown += feeddown_count
        rows.append(
            {
                "sample": sample.name,
                "beam": sample.beam,
                "prompt_class": sample.prompt_class,
                "bin_id": kin.name,
                "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
                "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
                "selected_signal_candidates": selected_signal,
                "prompt_signal_candidates": prompt_count,
                "feeddown_signal_candidates": feeddown_count,
                "unclassified_signal_candidates": unclassified,
                "prompt_fraction": prompt_frac,
                "prompt_fraction_stat_uncertainty": prompt_unc,
                "feeddown_fraction": feeddown_frac,
                "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0_no_dca",
            }
        )
    classified = sample_prompt + sample_feeddown
    prompt_frac, prompt_unc = efficiency(sample_prompt, classified)
    meta = {
        "sample": sample.name,
        "beam": sample.beam,
        "prompt_class": sample.prompt_class,
        "source_file": rel(sample.path),
        "source_sha256": sha256(sample.path),
        "tree_entries": int(tree.num_entries),
        "selected_signal_candidates": sample_signal,
        "prompt_signal_candidates": sample_prompt,
        "feeddown_signal_candidates": sample_feeddown,
        "prompt_fraction": prompt_frac,
        "prompt_fraction_stat_uncertainty": prompt_unc,
    }
    return rows, meta


def combine_rows(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    combined: list[dict[str, object]] = []
    for kin in KIN_BINS:
        bin_rows = [row for row in rows if row["bin_id"] == kin.name]
        selected_signal = sum(int(row["selected_signal_candidates"]) for row in bin_rows)
        prompt_count = sum(int(row["prompt_signal_candidates"]) for row in bin_rows)
        feeddown_count = sum(int(row["feeddown_signal_candidates"]) for row in bin_rows)
        unclassified = sum(int(row["unclassified_signal_candidates"]) for row in bin_rows)
        classified = prompt_count + feeddown_count
        prompt_frac, prompt_unc = efficiency(prompt_count, classified)
        feeddown_frac, _ = efficiency(feeddown_count, classified)
        combined.append(
            {
                "sample": "combined_unweighted_pthat0",
                "beam": "BeamA_plus_BeamB",
                "prompt_class": "prompt_plus_nonprompt",
                "bin_id": kin.name,
                "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
                "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
                "selected_signal_candidates": selected_signal,
                "prompt_signal_candidates": prompt_count,
                "feeddown_signal_candidates": feeddown_count,
                "unclassified_signal_candidates": unclassified,
                "prompt_fraction": prompt_frac,
                "prompt_fraction_stat_uncertainty": prompt_unc,
                "feeddown_fraction": feeddown_frac,
                "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0_no_dca",
            }
        )
    return combined


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: format_value(row.get(column, "")) for column in COLUMNS})


def compact_count(value: int) -> str:
    if value >= 100000:
        return f"{value / 1000.0:.0f}k"
    if value >= 10000:
        return f"{value / 1000.0:.1f}k"
    if value >= 1000:
        return f"{value / 1000.0:.1f}k"
    return str(value)


def make_plot(rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    combined = [row for row in rows if row["sample"] == "combined_unweighted_pthat0"]
    pt_labels = ["2-5", "5-8", "8-12"]
    y_labels = ["|y|<1", "1<|y|<2"]
    prompt_matrix = np.full((2, 3), np.nan)
    count_matrix = np.zeros((2, 3), dtype=int)
    prompt_counts = np.zeros((2, 3), dtype=int)
    feeddown_counts = np.zeros((2, 3), dtype=int)
    for row in combined:
        ix = {"2-5": 0, "5-8": 1, "8-12": 2}[row["pt_range_GeV"]]
        iy = {"0-1": 0, "1-2": 1}[row["abs_y_range"]]
        prompt_matrix[iy, ix] = float(row["prompt_fraction"])
        count_matrix[iy, ix] = int(row["prompt_signal_candidates"]) + int(row["feeddown_signal_candidates"])
        prompt_counts[iy, ix] = int(row["prompt_signal_candidates"])
        feeddown_counts[iy, ix] = int(row["feeddown_signal_candidates"])

    fig = plt.figure(figsize=(12.6, 4.8), facecolor="white")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.0, 1.48], wspace=0.58)

    ax_frac = fig.add_subplot(gs[0, 0])
    im_frac = ax_frac.imshow(prompt_matrix, vmin=0.0, vmax=1.0, cmap="cividis", aspect="auto")
    ax_frac.set_title("Unweighted prompt fraction", fontsize=12)
    ax_frac.set_xticks(np.arange(3), pt_labels)
    ax_frac.set_yticks(np.arange(2), y_labels)
    ax_frac.set_xlabel("D0 pT [GeV]")
    for iy in range(2):
        for ix in range(3):
            ax_frac.text(
                ix,
                iy,
                f"{prompt_matrix[iy, ix]:.3f}\nN={compact_count(count_matrix[iy, ix])}",
                ha="center",
                va="center",
                fontsize=9,
                color="#111827" if prompt_matrix[iy, ix] > 0.35 else "white",
            )
    fig.colorbar(im_frac, ax=ax_frac, fraction=0.046, pad=0.05, shrink=0.82)

    ax_count = fig.add_subplot(gs[0, 1])
    log_counts = np.log10(np.maximum(count_matrix, 1))
    im_count = ax_count.imshow(log_counts, cmap="magma", aspect="auto")
    ax_count.set_title("Classified signal candidates", fontsize=12)
    ax_count.set_xticks(np.arange(3), pt_labels)
    ax_count.set_yticks(np.arange(2), y_labels)
    ax_count.set_xlabel("D0 pT [GeV]")
    ax_count.tick_params(axis="y", left=False, labelleft=False)
    for iy in range(2):
        for ix in range(3):
            color = "white" if log_counts[iy, ix] < 3.5 else "#111827"
            ax_count.text(ix, iy, f"N={compact_count(count_matrix[iy, ix])}", ha="center", va="center", fontsize=9, color=color)
    fig.colorbar(im_count, ax=ax_count, fraction=0.046, pad=0.07, shrink=0.82)

    ax_stack = fig.add_subplot(gs[0, 2])
    labels = ["2-5\n0-1", "5-8\n0-1", "8-12\n0-1", "2-5\n1-2", "5-8\n1-2", "8-12\n1-2"]
    prompt_flat = prompt_counts.reshape(-1)
    feed_flat = feeddown_counts.reshape(-1)
    x = np.arange(len(labels))
    ax_stack.bar(x, prompt_flat, color="#3976a8", label="truth prompt")
    ax_stack.bar(x, feed_flat, bottom=prompt_flat, color="#c95558", label="truth feeddown")
    ax_stack.set_title("Selected local pThat0 signal composition", fontsize=12)
    ax_stack.set_ylabel("Classified signal candidates")
    ax_stack.set_xlabel("D0 pT [GeV] / |y| range")
    ax_stack.set_xticks(x)
    ax_stack.set_xticklabels(labels, fontsize=8)
    ax_stack.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_stack.set_axisbelow(True)
    ax_stack.legend(frameon=False, fontsize=9, loc="upper right")
    fig.suptitle("Local pThat0 Prompt-Composition Diagnostic", fontsize=15, fontweight="bold")
    fig.savefig(PLOT_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    image = Image.open(PLOT_PNG).convert("RGB")
    image.save(PLOT_PNG)


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    cuts_by_bin = recommended_cuts()
    rows: list[dict[str, object]] = []
    sample_meta: list[dict[str, object]] = []
    for sample in SAMPLES:
        sample_bin_rows, meta = sample_rows(sample, cuts_by_bin)
        rows.extend(sample_bin_rows)
        sample_meta.append(meta)
    combined = combine_rows(rows)
    rows.extend(combined)
    write_csv(SUMMARY_CSV, rows)
    make_plot(rows)

    combined_prompt = sum(int(row["prompt_signal_candidates"]) for row in combined)
    combined_feeddown = sum(int(row["feeddown_signal_candidates"]) for row in combined)
    combined_classified = combined_prompt + combined_feeddown
    prompt_fraction, prompt_unc = efficiency(combined_prompt, combined_classified)
    summary = {
        "accepted_scope_requested": "Local pThat0 truth prompt-composition diagnostic; not final DCA prompt-fraction input.",
        "summary_csv": rel(SUMMARY_CSV),
        "plot_png": rel(PLOT_PNG),
        "sample_rows": len(SAMPLES),
        "bin_rows": len(rows),
        "combined_classified_signal_candidates": combined_classified,
        "combined_prompt_signal_candidates": combined_prompt,
        "combined_feeddown_signal_candidates": combined_feeddown,
        "combined_prompt_fraction": prompt_fraction,
        "combined_prompt_fraction_stat_uncertainty": prompt_unc,
        "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0_no_dca",
        "sample_metadata": sample_meta,
        "limitations": [
            "uses only local pThat0 capped skims",
            "combined rows are unweighted prompt/nonprompt and BeamA/BeamB sums",
            "input skims are candidate-filtered and not final selected production",
            "not validated full-source or D0 pT/y-reweighted",
            "does not use DCA templates or sideband subtraction",
            "not a final prompt-fraction correction",
        ],
        "remaining_blockers": [
            "accepted final DCA-template observable definition",
            "prompt/nonprompt DCA template fits with sideband or simultaneous mass-DCA treatment",
            "validated prompt/nonprompt template inputs from the final lxplus-validated 2024 Twiki sources",
            "D0 pT/y reweighting",
            "systematic variations for prompt fraction",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
