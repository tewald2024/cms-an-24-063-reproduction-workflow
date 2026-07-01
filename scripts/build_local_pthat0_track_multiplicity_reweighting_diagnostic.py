#!/usr/bin/env python3
"""Build a local track-multiplicity reweighting diagnostic.

This sidecar addresses the track-multiplicity reweighting closure blocker at a
readiness level only. It compares the candidate-weighted `nTrackInAcceptanceHP`
shape in the local reduced data skim against local pThat0 truth-signal MC in the
18 final correction-stack bins. The data side is background contaminated, and the
MC side is capped, pThat0-only, unstitched, unreweighted, and not trigger-emulated.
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
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_037_043"

DATA_ROOT = SKIM_DIR / "data_merged_d0_candidate_events.root"
RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
FINAL_CORRECTION_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"

SUMMARY_CSV = DERIVED / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.csv"
HISTOGRAM_CSV = DERIVED / "local_pthat0_track_multiplicity_reweighting_diagnostic_histograms.csv"
SUMMARY_JSON = DERIVED / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.json"
PLOT_PNG = PLOT_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic.png"

MASS_LOW = 1.70
MASS_HIGH = 2.00
PROMOTION_STATUS = "diagnostic_only_local_pthat0_track_multiplicity_not_final_reweighting"
SPARSE_DATA_CANDIDATE_WARNING = 20
HIGH_MULTIPLICITY_THRESHOLD = 20
NTRACK_BINS = list(range(0, 21)) + [25, 30, 40, 60, 100, 150, 200]


@dataclass(frozen=True)
class FinalBin:
    topology: str
    photon_direction_label: str
    bin_id: str
    pt_min: float
    pt_max: float
    y_min: float
    y_max: float


@dataclass(frozen=True)
class Sample:
    name: str
    beam: str
    prompt_class: str
    path: Path


MC_SAMPLES = [
    Sample("mc_prompt_beamA_pthat0", "PhotonBeamA", "prompt", SKIM_DIR / "mc_prompt_beamA_pthat0_candidate_events.root"),
    Sample("mc_nonprompt_beamA_pthat0", "PhotonBeamA", "nonprompt", SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root"),
    Sample("mc_prompt_beamB_pthat0", "PhotonBeamB", "prompt", SKIM_DIR / "mc_prompt_beamB_pthat0_candidate_events.root"),
    Sample("mc_nonprompt_beamB_pthat0", "PhotonBeamB", "nonprompt", SKIM_DIR / "mc_nonprompt_beamB_pthat0_candidate_events.root"),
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
    "Dtrk1Pt",
    "Dtrk2Pt",
    "nTrackInAcceptanceHP",
]
MC_BRANCHES = BASE_BRANCHES + ["DisSignalCalc"]

SUMMARY_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "data_selected_candidates",
    "mc_signal_candidates",
    "data_ntrack_mean",
    "mc_ntrack_mean",
    "mean_shift_data_minus_mc",
    "data_ntrack_median",
    "mc_ntrack_median",
    "finite_weight_bins",
    "diagnostic_weight_min",
    "diagnostic_weight_max",
    "total_variation_distance",
    "high_multiplicity_fraction_data",
    "high_multiplicity_fraction_mc",
    "high_multiplicity_fraction_shift",
    "sparse_data_warning",
    "promotion_status",
    "blocking_gap",
]

HISTOGRAM_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "ntrack_low",
    "ntrack_high",
    "data_selected_candidates",
    "mc_signal_candidates",
    "data_fraction",
    "data_fraction_stat_uncertainty",
    "mc_fraction",
    "mc_fraction_stat_uncertainty",
    "diagnostic_weight",
    "diagnostic_weight_stat_uncertainty",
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


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: format_value(row.get(column, "")) for column in columns})


def format_value(value: object) -> object:
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        return f"{value:.10g}"
    return value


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
    expected = {
        "pt2_5_absy0_1",
        "pt5_8_absy0_1",
        "pt5_8_absy1_2",
        "pt8_12_absy0_1",
        "pt8_12_absy1_2",
    }
    missing = sorted(expected - set(cuts))
    if missing:
        raise ValueError(f"Missing D0 topology recommendations for {missing}")
    return cuts


def final_bins() -> list[FinalBin]:
    rows = read_csv(FINAL_CORRECTION_STACK)
    bins = [
        FinalBin(
            topology=row["topology"],
            photon_direction_label=row["photon_direction_label"],
            bin_id=row["bin_id"],
            pt_min=float(row["pt_min_GeV"]),
            pt_max=float(row["pt_max_GeV"]),
            y_min=float(row["y_min"]),
            y_max=float(row["y_max"]),
        )
        for row in rows
    ]
    if len(bins) != 18:
        raise ValueError("Expected 18 final correction-stack bins")
    return bins


def cut_scope(final_bin: FinalBin) -> str:
    abs_y_high = max(abs(final_bin.y_min), abs(final_bin.y_max))
    abs_y_label = "absy0_1" if abs_y_high <= 1.0 else "absy1_2"
    return f"pt{final_bin.pt_min:g}_{final_bin.pt_max:g}_{abs_y_label}"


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


def event_mask(arr: dict[str, ak.Array], final_bin: FinalBin, *, data: bool) -> ak.Array:
    if final_bin.photon_direction_label == "gammaN":
        topology = arr["ZDCgammaN"] & arr["gapgammaN"]
    elif final_bin.photon_direction_label == "Ngamma":
        topology = arr["ZDCNgamma"] & arr["gapNgamma"]
    else:
        raise ValueError(final_bin.photon_direction_label)

    base = (
        arr["selectedVtxFilter"]
        & (arr["nVtx"] <= 3)
        & arr["ClusterCompatibilityFilter"]
        & arr["cscTightHalo2015Filter"]
        & topology
    )
    if not data:
        return base
    trigger = arr["isL1ZDCOr"] if final_bin.pt_min < 5.0 else arr["isL1ZDCXORJet8"]
    return base & trigger


def candidate_mask(arr: dict[str, ak.Array], final_bin: FinalBin, cuts_by_scope: dict[str, dict[str, float]]) -> ak.Array:
    cuts = cuts_by_scope[cut_scope(final_bin)]
    return (
        (arr["Dmass"] >= MASS_LOW)
        & (arr["Dmass"] <= MASS_HIGH)
        & (arr["Dpt"] >= final_bin.pt_min)
        & (arr["Dpt"] < final_bin.pt_max)
        & (arr["Dy"] >= final_bin.y_min)
        & (arr["Dy"] < final_bin.y_max)
        & topology_mask(arr, cuts)
    )


def selected_arrays(arr: dict[str, ak.Array], mask: ak.Array) -> dict[str, ak.Array]:
    return {key: arr[key][mask] for key in arr.fields}


def finite_int_values(array: ak.Array) -> np.ndarray:
    values = ak.to_numpy(ak.flatten(array, axis=None))
    values = values[np.isfinite(values)]
    return values.astype(int, copy=False)


def candidate_weighted_ntrack(arr: dict[str, ak.Array], mask: ak.Array) -> np.ndarray:
    broadcast_ntrack, _ = ak.broadcast_arrays(arr["nTrackInAcceptanceHP"], mask)
    return finite_int_values(broadcast_ntrack[mask])


def selected_data_ntracks(
    arr: dict[str, ak.Array],
    final_bin: FinalBin,
    cuts_by_scope: dict[str, dict[str, float]],
) -> np.ndarray:
    selected = selected_arrays(arr, event_mask(arr, final_bin, data=True))
    mask = candidate_mask(selected, final_bin, cuts_by_scope)
    return candidate_weighted_ntrack(selected, mask)


def selected_mc_ntracks(
    arrays_by_sample: dict[str, dict[str, ak.Array]],
    final_bin: FinalBin,
    cuts_by_scope: dict[str, dict[str, float]],
) -> tuple[np.ndarray, list[str]]:
    selected_samples: list[np.ndarray] = []
    source_names: list[str] = []
    required_beam = "PhotonBeamA" if final_bin.photon_direction_label == "gammaN" else "PhotonBeamB"
    for sample in MC_SAMPLES:
        if sample.beam != required_beam:
            continue
        arr = arrays_by_sample[sample.name]
        selected = selected_arrays(arr, event_mask(arr, final_bin, data=False))
        mask = candidate_mask(selected, final_bin, cuts_by_scope) & selected["DisSignalCalc"]
        selected_samples.append(candidate_weighted_ntrack(selected, mask))
        source_names.append(sample.name)
    if not selected_samples:
        return np.array([], dtype=int), source_names
    return np.concatenate(selected_samples), source_names


def histogram_counts(values: np.ndarray) -> np.ndarray:
    counts, _ = np.histogram(values, bins=np.asarray(NTRACK_BINS, dtype=float))
    return counts.astype(int)


def fraction_uncertainty(count: int, total: int) -> float:
    if total <= 0:
        return math.nan
    frac = count / total
    return math.sqrt(max(frac * (1.0 - frac), 0.0) / total)


def ratio_uncertainty(ratio: float, numerator: float, numerator_unc: float, denominator: float, denominator_unc: float) -> float:
    if ratio <= 0.0 or numerator <= 0.0 or denominator <= 0.0:
        return math.nan
    return ratio * math.sqrt((numerator_unc / numerator) ** 2 + (denominator_unc / denominator) ** 2)


def percentile(values: np.ndarray, q: float) -> float:
    if values.size == 0:
        return math.nan
    return float(np.percentile(values, q))


def mean_value(values: np.ndarray) -> float:
    if values.size == 0:
        return math.nan
    return float(np.mean(values))


def high_fraction(values: np.ndarray) -> float:
    if values.size == 0:
        return math.nan
    return float(np.sum(values >= HIGH_MULTIPLICITY_THRESHOLD) / values.size)


def build_rows() -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, object]]:
    bins = final_bins()
    cuts_by_scope = recommended_cuts()
    data_tree = uproot.open(f"{DATA_ROOT}:Tree")
    data_arr = data_tree.arrays(BASE_BRANCHES, library="ak")

    arrays_by_sample: dict[str, dict[str, ak.Array]] = {}
    sample_meta: list[dict[str, object]] = []
    for sample in MC_SAMPLES:
        tree = uproot.open(f"{sample.path}:Tree")
        arrays_by_sample[sample.name] = tree.arrays(MC_BRANCHES, library="ak")
        sample_meta.append(
            {
                "sample": sample.name,
                "beam": sample.beam,
                "prompt_class": sample.prompt_class,
                "source_file": rel(sample.path),
                "source_sha256": sha256(sample.path),
                "tree_entries": int(tree.num_entries),
            }
        )

    summary_rows: list[dict[str, object]] = []
    hist_rows: list[dict[str, object]] = []
    combined_data: list[np.ndarray] = []
    combined_mc: list[np.ndarray] = []
    all_weight_values: list[float] = []
    source_sample_names: set[str] = set()

    for final_bin in bins:
        data_values = selected_data_ntracks(data_arr, final_bin, cuts_by_scope)
        mc_values, sample_names = selected_mc_ntracks(arrays_by_sample, final_bin, cuts_by_scope)
        source_sample_names.update(sample_names)
        combined_data.append(data_values)
        combined_mc.append(mc_values)

        data_counts = histogram_counts(data_values)
        mc_counts = histogram_counts(mc_values)
        data_total = int(data_counts.sum())
        mc_total = int(mc_counts.sum())
        data_frac = data_counts / data_total if data_total else np.zeros_like(data_counts, dtype=float)
        mc_frac = mc_counts / mc_total if mc_total else np.zeros_like(mc_counts, dtype=float)
        finite_weights: list[float] = []

        for low, high, d_count, m_count, d_frac, m_frac in zip(
            NTRACK_BINS[:-1],
            NTRACK_BINS[1:],
            data_counts,
            mc_counts,
            data_frac,
            mc_frac,
            strict=True,
        ):
            d_unc = fraction_uncertainty(int(d_count), data_total)
            m_unc = fraction_uncertainty(int(m_count), mc_total)
            weight = float(d_frac / m_frac) if m_frac > 0.0 else math.nan
            weight_unc = ratio_uncertainty(weight, float(d_frac), d_unc, float(m_frac), m_unc)
            if math.isfinite(weight):
                finite_weights.append(weight)
                all_weight_values.append(weight)
            hist_rows.append(
                {
                    "bin_id": final_bin.bin_id,
                    "topology": final_bin.topology,
                    "photon_direction_label": final_bin.photon_direction_label,
                    "pt_range_GeV": f"{final_bin.pt_min:g}-{final_bin.pt_max:g}",
                    "y_range": f"[{final_bin.y_min:g},{final_bin.y_max:g}]",
                    "ntrack_low": low,
                    "ntrack_high": high,
                    "data_selected_candidates": int(d_count),
                    "mc_signal_candidates": int(m_count),
                    "data_fraction": float(d_frac),
                    "data_fraction_stat_uncertainty": d_unc,
                    "mc_fraction": float(m_frac),
                    "mc_fraction_stat_uncertainty": m_unc,
                    "diagnostic_weight": weight,
                    "diagnostic_weight_stat_uncertainty": weight_unc,
                    "promotion_status": PROMOTION_STATUS,
                }
            )

        tvd = 0.5 * float(np.sum(np.abs(data_frac - mc_frac))) if data_total and mc_total else math.nan
        data_high = high_fraction(data_values)
        mc_high = high_fraction(mc_values)
        summary_rows.append(
            {
                "bin_id": final_bin.bin_id,
                "topology": final_bin.topology,
                "photon_direction_label": final_bin.photon_direction_label,
                "pt_range_GeV": f"{final_bin.pt_min:g}-{final_bin.pt_max:g}",
                "y_range": f"[{final_bin.y_min:g},{final_bin.y_max:g}]",
                "trigger_family": "low_pT_2_5" if final_bin.pt_min < 5.0 else "high_pT_5_12",
                "data_selected_candidates": int(data_values.size),
                "mc_signal_candidates": int(mc_values.size),
                "data_ntrack_mean": mean_value(data_values),
                "mc_ntrack_mean": mean_value(mc_values),
                "mean_shift_data_minus_mc": mean_value(data_values) - mean_value(mc_values),
                "data_ntrack_median": percentile(data_values, 50),
                "mc_ntrack_median": percentile(mc_values, 50),
                "finite_weight_bins": len(finite_weights),
                "diagnostic_weight_min": min(finite_weights) if finite_weights else math.nan,
                "diagnostic_weight_max": max(finite_weights) if finite_weights else math.nan,
                "total_variation_distance": tvd,
                "high_multiplicity_fraction_data": data_high,
                "high_multiplicity_fraction_mc": mc_high,
                "high_multiplicity_fraction_shift": data_high - mc_high if math.isfinite(data_high) and math.isfinite(mc_high) else math.nan,
                "sparse_data_warning": "sparse_data_bin" if data_values.size < SPARSE_DATA_CANDIDATE_WARNING else "",
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Local candidate-weighted nTrack sidecar only; final background-subtracted "
                    "data shape, pThat stitching, efficiency propagation, and systematic "
                    "alternate weights remain missing."
                ),
            }
        )

    branch_coverage_files = 1 + len(MC_SAMPLES)
    branch_coverage_with_ntrack = 0
    for path in [DATA_ROOT] + [sample.path for sample in MC_SAMPLES]:
        keys = uproot.open(f"{path}:Tree").keys()
        if "nTrackInAcceptanceHP" in keys:
            branch_coverage_with_ntrack += 1

    data_total = int(sum(int(row["data_selected_candidates"]) for row in summary_rows))
    mc_total = int(sum(int(row["mc_signal_candidates"]) for row in summary_rows))
    combined_data_values = np.concatenate(combined_data) if combined_data else np.array([], dtype=int)
    combined_mc_values = np.concatenate(combined_mc) if combined_mc else np.array([], dtype=int)
    summary = {
        "accepted_scope_requested": (
            "Local final-bin track-multiplicity data/MC reweighting diagnostic; not final "
            "track-multiplicity reweighting or systematic propagation."
        ),
        "summary_csv": rel(SUMMARY_CSV),
        "histogram_csv": rel(HISTOGRAM_CSV),
        "plot_png": rel(PLOT_PNG),
        "bin_rows": len(summary_rows),
        "histogram_rows": len(hist_rows),
        "ntrack_histogram_bins": len(NTRACK_BINS) - 1,
        "data_selected_candidates_total": data_total,
        "mc_signal_candidates_total": mc_total,
        "branch_coverage_files": branch_coverage_files,
        "branch_coverage_files_with_ntrack": branch_coverage_with_ntrack,
        "finite_weight_bins_total": sum(int(row["finite_weight_bins"]) for row in summary_rows),
        "diagnostic_weight_min": min(all_weight_values) if all_weight_values else None,
        "diagnostic_weight_max": max(all_weight_values) if all_weight_values else None,
        "max_total_variation_distance": max(float(row["total_variation_distance"]) for row in summary_rows),
        "max_abs_mean_shift_data_minus_mc": max(abs(float(row["mean_shift_data_minus_mc"])) for row in summary_rows),
        "sparse_data_bin_rows": sum(row["sparse_data_warning"] == "sparse_data_bin" for row in summary_rows),
        "combined_data_ntrack_mean": mean_value(combined_data_values),
        "combined_mc_ntrack_mean": mean_value(combined_mc_values),
        "promotion_status": PROMOTION_STATUS,
        "data_metadata": {
            "source_file": rel(DATA_ROOT),
            "source_sha256": sha256(DATA_ROOT),
            "tree_entries": int(data_tree.num_entries),
        },
        "mc_metadata": sample_meta,
        "mc_samples_used": sorted(source_sample_names),
        "limitations": [
            "data side uses selected candidates and includes combinatorial/background contributions",
            "MC side uses only local prompt/nonprompt pThat0 truth-signal candidates",
            "MC inputs are capped, candidate-filtered, local-skim only, and unreweighted",
            "MC trigger emulation and trigger correction are not applied",
            "candidate-weighted nTrack shapes are not final event-efficiency response maps",
            "diagnostic weights are not propagated into D0 efficiencies or cross sections",
        ],
        "remaining_blockers": [
            "background-subtracted final data signal shape",
            "final lxplus-validated 2024 Twiki forced-D0 source forest inventory",
            "D0 pT/y reweighting and trigger-corrected MC comparison",
            "track-multiplicity alternate-weight propagation through efficiencies",
            "systematic variation assignment and bin-level quadrature",
        ],
    }
    return summary_rows, hist_rows, summary


def compact_label(bin_id: str) -> str:
    label = bin_id.replace("gammaN_", "gN_").replace("Ngamma_", "Ng_")
    label = label.replace("_yneg", "\ny-").replace("_ypos", "\ny+").replace("_y0_pos1", "\ny0:1")
    return label.replace("_", " ")


def make_plot(summary_rows: list[dict[str, object]], hist_rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    labels = [compact_label(str(row["bin_id"])) for row in summary_rows]
    x = np.arange(len(summary_rows))
    data_counts = np.asarray([int(row["data_selected_candidates"]) for row in summary_rows], dtype=float)
    mc_counts = np.asarray([int(row["mc_signal_candidates"]) for row in summary_rows], dtype=float)
    data_mean = np.asarray([float(row["data_ntrack_mean"]) for row in summary_rows], dtype=float)
    mc_mean = np.asarray([float(row["mc_ntrack_mean"]) for row in summary_rows], dtype=float)
    tvd = np.asarray([float(row["total_variation_distance"]) for row in summary_rows], dtype=float)

    data_combined = np.zeros(len(NTRACK_BINS) - 1, dtype=float)
    mc_combined = np.zeros(len(NTRACK_BINS) - 1, dtype=float)
    for row in hist_rows:
        index = NTRACK_BINS[:-1].index(int(row["ntrack_low"]))
        data_combined[index] += int(row["data_selected_candidates"])
        mc_combined[index] += int(row["mc_signal_candidates"])
    if data_combined.sum() > 0:
        data_combined /= data_combined.sum()
    if mc_combined.sum() > 0:
        mc_combined /= mc_combined.sum()
    centers = 0.5 * (np.asarray(NTRACK_BINS[:-1]) + np.asarray(NTRACK_BINS[1:]))
    widths = 0.84 * (np.asarray(NTRACK_BINS[1:]) - np.asarray(NTRACK_BINS[:-1]))

    fig = plt.figure(figsize=(13.6, 8.2), facecolor="white")
    gs = fig.add_gridspec(2, 2, hspace=0.56, wspace=0.32)

    ax_counts = fig.add_subplot(gs[0, 0])
    width = 0.38
    ax_counts.bar(x - width / 2, data_counts, width=width, color="#2f6f9f", label="data candidates")
    ax_counts.bar(x + width / 2, mc_counts, width=width, color="#c8584d", label="pThat0 signal MC")
    ax_counts.set_yscale("log")
    ax_counts.set_title("Selected candidates by final bin")
    ax_counts.set_ylabel("candidate rows")
    ax_counts.set_xticks(x)
    ax_counts.set_xticklabels(labels, rotation=70, ha="right", fontsize=7)
    ax_counts.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_counts.set_axisbelow(True)
    ax_counts.legend(frameon=False, fontsize=8)

    ax_mean = fig.add_subplot(gs[0, 1])
    ax_mean.scatter(mc_mean, data_mean, s=52, c=tvd, cmap="viridis", edgecolor="white", linewidth=0.6)
    lo = math.floor(min(np.nanmin(data_mean), np.nanmin(mc_mean))) - 1
    hi = math.ceil(max(np.nanmax(data_mean), np.nanmax(mc_mean))) + 1
    ax_mean.plot([lo, hi], [lo, hi], color="#111827", linewidth=1.0)
    ax_mean.set_xlim(lo, hi)
    ax_mean.set_ylim(lo, hi)
    ax_mean.set_xlabel("MC mean nTrackInAcceptanceHP")
    ax_mean.set_ylabel("data mean nTrackInAcceptanceHP")
    ax_mean.set_title("Mean multiplicity closure proxy")
    ax_mean.grid(color="#d8dee6", linewidth=0.6)

    ax_shape = fig.add_subplot(gs[1, 0])
    ax_shape.bar(centers - widths * 0.18, data_combined, width=widths * 0.36, color="#2f6f9f", alpha=0.82, label="data")
    ax_shape.bar(centers + widths * 0.18, mc_combined, width=widths * 0.36, color="#c8584d", alpha=0.82, label="MC")
    ax_shape.set_title("Combined candidate-weighted nTrack shape")
    ax_shape.set_xlabel("nTrackInAcceptanceHP")
    ax_shape.set_ylabel("unit-normalized count")
    ax_shape.set_xlim(0, 80)
    ax_shape.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_shape.set_axisbelow(True)
    ax_shape.legend(frameon=False, fontsize=8)

    ax_tvd = fig.add_subplot(gs[1, 1])
    colors = ["#2f6f9f" if row["photon_direction_label"] == "gammaN" else "#7a59a8" for row in summary_rows]
    ax_tvd.bar(x, tvd, color=colors)
    ax_tvd.set_title("Per-bin shape distance")
    ax_tvd.set_ylabel("total variation distance")
    ax_tvd.set_xticks(x)
    ax_tvd.set_xticklabels(labels, rotation=70, ha="right", fontsize=7)
    ax_tvd.set_ylim(0, max(0.6, float(np.nanmax(tvd)) * 1.15))
    ax_tvd.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_tvd.set_axisbelow(True)

    fig.suptitle("Local pThat0 Track-Multiplicity Reweighting Diagnostic", fontsize=15, fontweight="bold")
    fig.subplots_adjust(top=0.9, bottom=0.16)
    fig.text(
        0.5,
        0.045,
        (
            "Readiness only: data candidates are background contaminated; MC is local pThat0, "
            "unstitched, unreweighted, and not trigger-emulated."
        ),
        ha="center",
        fontsize=9,
        color="#4b5563",
    )
    fig.text(
        0.985,
        0.015,
        (
            f"18 bins, {summary['data_selected_candidates_total']} data candidates, "
            f"{summary['mc_signal_candidates_total']} MC signal candidates; "
            f"{summary['sparse_data_bin_rows']} sparse data bins"
        ),
        ha="right",
        fontsize=8,
        color="#4b5563",
    )
    fig.savefig(PLOT_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    image = Image.open(PLOT_PNG).convert("RGB")
    image.save(PLOT_PNG)


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    summary_rows, hist_rows, summary = build_rows()
    write_csv(SUMMARY_CSV, SUMMARY_COLUMNS, summary_rows)
    write_csv(HISTOGRAM_CSV, HISTOGRAM_COLUMNS, hist_rows)
    make_plot(summary_rows, hist_rows, summary)
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
