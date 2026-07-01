#!/usr/bin/env python3
"""Build an 18-bin local topology DCA prompt-fraction fit diagnostic.

This sidecar fits local selected-data Dip3D proxy shapes with local pThat0 truth
prompt/feeddown templates in the final topology/photon-direction binning. It is
not a final prompt-fraction correction: data are not sideband subtracted, MC is
local pThat0-only/candidate-filtered proxy material rather than the final
lxplus-validated 2024 Twiki forced-D0 sources, MC trigger emulation is not applied, and no
systematic variations are propagated.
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
NOTE_DIR = WORKDIR / "output" / "analysis_note"
SKIM_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "produced_skims"
PLOT_DIR = WORKDIR / "plots" / "figure_050_052"

DATA_ROOT = SKIM_DIR / "data_merged_d0_candidate_events.root"
FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"

FIT_CSV = DERIVED / "local_d0_skim_topology_dca_prompt_fraction_fit_diagnostic.csv"
HISTOGRAM_CSV = DERIVED / "local_d0_skim_topology_dca_prompt_fraction_fit_histograms.csv"
SUMMARY_JSON = DERIVED / "local_d0_skim_topology_dca_prompt_fraction_fit_diagnostic_summary.json"
PLOT_PNG = PLOT_DIR / "local_d0_skim_topology_dca_prompt_fraction_fit_diagnostic.png"

MASS_LOW = 1.70
MASS_HIGH = 2.00
HF_PLUS_NOMINAL_GEV = 9.2
HF_MINUS_NOMINAL_GEV = 8.6
PROMOTION_STATUS = "diagnostic_only_local_d0_skim_topology_dca_prompt_fraction_not_final"
OBSERVABLE = "log10_abs_Dip3D_cm"
SPARSE_DATA_THRESHOLD = 100
SPARSE_TEMPLATE_THRESHOLD = 100
BOOTSTRAP_TOYS = 400
RNG_SEED = 24063
HIST_BINS = np.linspace(-5.0, 2.0, 36)


@dataclass(frozen=True)
class Sample:
    name: str
    beam: str
    prompt_class: str
    path: Path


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
    "HFEMaxPlus",
    "HFEMaxMinus",
    "isL1ZDCOr",
    "isL1ZDCXORJet8",
    "DpassCutNominal",
    "Dmass",
    "Dpt",
    "Dy",
    "Dip3D",
]
MC_BRANCHES = BASE_BRANCHES + ["DisSignalCalc", "DisSignalCalcPrompt", "DisSignalCalcFeeddown"]

FIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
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
    "next_action",
]

HISTOGRAM_COLUMNS = [
    "sample_group",
    "bin_id",
    "topology",
    "photon_direction_label",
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


def fmt(value: object) -> object:
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return f"{value:.8g}"
    return value


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: fmt(row.get(column, "")) for column in columns})


def final_bins() -> list[dict[str, object]]:
    bins: list[dict[str, object]] = []
    for row in read_csv(FINAL_STACK):
        topology = row["topology"]
        photon = row["photon_direction_label"]
        if topology == "Xn0n" and photon == "gammaN":
            beam = "PhotonBeamA"
            zdc_branch = "ZDCgammaN"
            gap_branch = "gapgammaN"
            hf_branch = "HFEMaxPlus"
            hf_threshold = HF_PLUS_NOMINAL_GEV
        elif topology == "0nXn" and photon == "Ngamma":
            beam = "PhotonBeamB"
            zdc_branch = "ZDCNgamma"
            gap_branch = "gapNgamma"
            hf_branch = "HFEMaxMinus"
            hf_threshold = HF_MINUS_NOMINAL_GEV
        else:
            raise ValueError(f"Unexpected topology/photon row: {topology}/{photon}")
        pt_low = float(row["pt_min_GeV"])
        trigger_branch = "isL1ZDCOr" if pt_low < 5.0 else "isL1ZDCXORJet8"
        bins.append(
            {
                "bin_id": row["bin_id"],
                "topology": topology,
                "photon_direction_label": photon,
                "beam": beam,
                "pt_low": pt_low,
                "pt_high": float(row["pt_max_GeV"]),
                "y_low": float(row["y_min"]),
                "y_high": float(row["y_max"]),
                "pt_range_GeV": f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}",
                "y_range": f"[{float(row['y_min']):g},{float(row['y_max']):g}]",
                "trigger_family": "low_pT_2_5" if pt_low < 5.0 else "high_pT_5_12",
                "trigger_branch": trigger_branch,
                "zdc_branch": zdc_branch,
                "gap_branch": gap_branch,
                "hf_branch": hf_branch,
                "hf_threshold_GeV": hf_threshold,
            }
        )
    if len(bins) != 18:
        raise ValueError(f"Expected 18 final bins, found {len(bins)}")
    return bins


def require_branches(path: Path, branches: list[str]) -> None:
    tree = uproot.open(path)["Tree"]
    missing = [branch for branch in branches if branch not in tree.keys()]
    if missing:
        raise ValueError(f"{rel(path)} missing branches {missing}")


def load_arrays(path: Path, branches: list[str]) -> tuple[dict[str, ak.Array], int]:
    tree = uproot.open(path)["Tree"]
    missing = [branch for branch in branches if branch not in tree.keys()]
    if missing:
        raise ValueError(f"{rel(path)} missing branches {missing}")
    return tree.arrays(branches, library="ak"), int(tree.num_entries)


def selected_arrays(arr: dict[str, ak.Array], event_mask: ak.Array) -> dict[str, ak.Array]:
    return {key: arr[key][event_mask] for key in arr.fields}


def event_base(arr: dict[str, ak.Array], config: dict[str, object], *, apply_trigger: bool) -> ak.Array:
    mask = (
        arr["selectedVtxFilter"]
        & (arr["nVtx"] <= 3)
        & arr["ClusterCompatibilityFilter"]
        & arr["cscTightHalo2015Filter"]
        & arr[str(config["zdc_branch"])]
        & arr[str(config["gap_branch"])]
        & (arr[str(config["hf_branch"])] < float(config["hf_threshold_GeV"]))
    )
    if apply_trigger:
        mask = mask & arr[str(config["trigger_branch"])]
    return mask


def candidate_mask(arr: dict[str, ak.Array], config: dict[str, object]) -> ak.Array:
    return (
        arr["DpassCutNominal"]
        & (arr["Dmass"] >= MASS_LOW)
        & (arr["Dmass"] <= MASS_HIGH)
        & (arr["Dpt"] >= float(config["pt_low"]))
        & (arr["Dpt"] < float(config["pt_high"]))
        & (arr["Dy"] >= float(config["y_low"]))
        & (arr["Dy"] < float(config["y_high"]))
    )


def finite_values(array: ak.Array) -> np.ndarray:
    values = ak.to_numpy(ak.flatten(array, axis=None))
    return values[np.isfinite(values)]


def log_abs_dip3d(values: np.ndarray) -> np.ndarray:
    values = np.abs(values[np.isfinite(values)])
    values = values[values > 0.0]
    return np.log10(values) if values.size else np.array([], dtype=float)


def hist_counts(values: np.ndarray) -> np.ndarray:
    counts, _ = np.histogram(log_abs_dip3d(values), bins=HIST_BINS)
    return counts.astype(float)


def histogram_rows(
    sample_group: str,
    config: dict[str, object],
    values: np.ndarray,
) -> list[dict[str, object]]:
    counts = hist_counts(values)
    total = int(np.sum(counts))
    rows: list[dict[str, object]] = []
    for low, high, count in zip(HIST_BINS[:-1], HIST_BINS[1:], counts, strict=True):
        rows.append(
            {
                "sample_group": sample_group,
                "bin_id": config["bin_id"],
                "topology": config["topology"],
                "photon_direction_label": config["photon_direction_label"],
                "observable": OBSERVABLE,
                "bin_low": float(low),
                "bin_high": float(high),
                "count": int(count),
                "unit_normalized_count": float(count / total) if total else 0.0,
                "promotion_status": PROMOTION_STATUS,
            }
        )
    return rows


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
    if min(data_total, prompt_total, feeddown_total) <= 0:
        return float("nan"), float("nan")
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
    if min(data_total, prompt_total, feeddown_total) <= 0:
        return "empty_template_or_data_diagnostic_fit"
    if data_total < SPARSE_DATA_THRESHOLD:
        return "sparse_data_diagnostic_fit"
    if min(prompt_total, feeddown_total) < SPARSE_TEMPLATE_THRESHOLD:
        return "sparse_template_diagnostic_fit"
    if chi2_per_ndf > 10.0:
        return "poor_shape_closure_diagnostic_fit"
    return "diagnostic_fit_available"


def collect_data(configs: list[dict[str, object]]) -> tuple[dict[str, np.ndarray], dict[str, int], int]:
    arrays, tree_entries = load_arrays(DATA_ROOT, BASE_BRANCHES)
    values_by_bin: dict[str, np.ndarray] = {}
    counts_by_bin: dict[str, int] = {}
    for config in configs:
        selected = selected_arrays(arrays, event_base(arrays, config, apply_trigger=True))
        mask = candidate_mask(selected, config)
        values = finite_values(selected["Dip3D"][mask])
        values_by_bin[str(config["bin_id"])] = values
        counts_by_bin[str(config["bin_id"])] = int(ak.sum(mask))
    return values_by_bin, counts_by_bin, tree_entries


def collect_mc(configs: list[dict[str, object]]) -> tuple[dict[tuple[str, str], np.ndarray], dict[tuple[str, str], int], list[dict[str, object]]]:
    values_by_group_bin: dict[tuple[str, str], list[np.ndarray]] = {}
    counts_by_group_bin: dict[tuple[str, str], int] = {}
    sample_metadata: list[dict[str, object]] = []
    for sample in MC_SAMPLES:
        arrays, tree_entries = load_arrays(sample.path, MC_BRANCHES)
        sample_prompt = 0
        sample_feeddown = 0
        for config in configs:
            if sample.beam != config["beam"]:
                continue
            selected = selected_arrays(arrays, event_base(arrays, config, apply_trigger=False))
            base = candidate_mask(selected, config) & selected["DisSignalCalc"]
            prompt = base & selected["DisSignalCalcPrompt"]
            feeddown = base & selected["DisSignalCalcFeeddown"]
            for group, mask in (("mc_truth_prompt", prompt), ("mc_truth_feeddown", feeddown)):
                key = (group, str(config["bin_id"]))
                values = finite_values(selected["Dip3D"][mask])
                values_by_group_bin.setdefault(key, []).append(values)
                count = int(ak.sum(mask))
                counts_by_group_bin[key] = counts_by_group_bin.get(key, 0) + count
                if group == "mc_truth_prompt":
                    sample_prompt += count
                else:
                    sample_feeddown += count
        sample_metadata.append(
            {
                "sample": sample.name,
                "beam": sample.beam,
                "prompt_class": sample.prompt_class,
                "source_file": rel(sample.path),
                "source_sha256": sha256(sample.path),
                "tree_entries": tree_entries,
                "prompt_template_candidates": sample_prompt,
                "feeddown_template_candidates": sample_feeddown,
            }
        )
    combined_values: dict[tuple[str, str], np.ndarray] = {}
    for key, parts in values_by_group_bin.items():
        combined_values[key] = np.concatenate(parts) if parts else np.array([], dtype=float)
    return combined_values, counts_by_group_bin, sample_metadata


def build_rows() -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, object]]:
    configs = final_bins()
    data_values, data_counts, data_tree_entries = collect_data(configs)
    mc_values, mc_counts, sample_metadata = collect_mc(configs)
    rng = np.random.default_rng(RNG_SEED)
    fit_rows: list[dict[str, object]] = []
    hist_rows: list[dict[str, object]] = []
    total_data = 0
    weighted_prompt = 0.0
    sparse_or_poor = 0
    empty_rows = 0
    for config in configs:
        bin_id = str(config["bin_id"])
        data = data_values.get(bin_id, np.array([], dtype=float))
        prompt = mc_values.get(("mc_truth_prompt", bin_id), np.array([], dtype=float))
        feeddown = mc_values.get(("mc_truth_feeddown", bin_id), np.array([], dtype=float))
        data_hist = hist_counts(data)
        prompt_hist = hist_counts(prompt)
        feeddown_hist = hist_counts(feeddown)
        data_total = int(data_counts.get(bin_id, 0))
        prompt_total = int(mc_counts.get(("mc_truth_prompt", bin_id), 0))
        feeddown_total = int(mc_counts.get(("mc_truth_feeddown", bin_id), 0))
        if min(data_total, prompt_total, feeddown_total) > 0:
            fitted_prompt, chi2, ndf, chi2_per_ndf = fit_prompt_fraction(data_hist, prompt_hist, feeddown_hist)
            unc_low, unc_high = bootstrap_uncertainty(rng, data_hist, prompt_hist, feeddown_hist)
            truth_prompt = prompt_total / (prompt_total + feeddown_total)
        else:
            fitted_prompt, chi2, ndf, chi2_per_ndf = float("nan"), float("nan"), 0, float("nan")
            unc_low, unc_high, truth_prompt = float("nan"), float("nan"), float("nan")
            empty_rows += 1
        quality = fit_quality(data_total, prompt_total, feeddown_total, chi2_per_ndf)
        if quality != "diagnostic_fit_available":
            sparse_or_poor += 1
        if math.isfinite(fitted_prompt):
            total_data += data_total
            weighted_prompt += data_total * fitted_prompt
        fit_rows.append(
            {
                "bin_id": bin_id,
                "topology": config["topology"],
                "photon_direction_label": config["photon_direction_label"],
                "pt_range_GeV": config["pt_range_GeV"],
                "y_range": config["y_range"],
                "trigger_family": config["trigger_family"],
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
                    "Local topology Dip3D proxy template fit only; data are not sideband "
                    "subtracted and templates use local pThat0 proxy material rather than "
                    "final lxplus-validated 2024 Twiki forced-D0 sources."
                ),
                "next_action": (
                    "Repeat with sideband or simultaneous mass-DCA data treatment, validated "
                    "final lxplus-validated 2024 Twiki forced-D0 templates, D0 pT/y reweighting, and systematic variations."
                ),
            }
        )
        hist_rows.extend(histogram_rows("data_selected_background_contaminated", config, data))
        hist_rows.extend(histogram_rows("mc_truth_prompt", config, prompt))
        hist_rows.extend(histogram_rows("mc_truth_feeddown", config, feeddown))

    finite_fits = [float(row["fitted_prompt_fraction"]) for row in fit_rows if math.isfinite(float(row["fitted_prompt_fraction"]))]
    finite_chi2 = [float(row["chi2_like_per_ndf"]) for row in fit_rows if math.isfinite(float(row["chi2_like_per_ndf"]))]
    summary = {
        "accepted_scope_requested": (
            "Local D0-skim topology-binned Dip3D proxy prompt-fraction template-fit diagnostic "
            "over the 18 final correction-stack bins; not a final prompt-fraction correction."
        ),
        "fit_csv": rel(FIT_CSV),
        "histogram_csv": rel(HISTOGRAM_CSV),
        "summary_json": rel(SUMMARY_JSON),
        "plot_png": rel(PLOT_PNG),
        "source_data_root": rel(DATA_ROOT),
        "source_final_stack": rel(FINAL_STACK),
        "source_data_root_sha256": sha256(DATA_ROOT),
        "source_final_stack_sha256": sha256(FINAL_STACK),
        "data_tree_entries": data_tree_entries,
        "sample_metadata": sample_metadata,
        "bin_rows": len(fit_rows),
        "gammaN_rows": sum(row["photon_direction_label"] == "gammaN" for row in fit_rows),
        "Ngamma_rows": sum(row["photon_direction_label"] == "Ngamma" for row in fit_rows),
        "fit_rows": len(fit_rows),
        "bins_with_fit": len(finite_fits),
        "empty_template_or_data_rows": empty_rows,
        "sparse_or_poor_fit_rows": sparse_or_poor,
        "diagnostic_fit_available_rows": sum(row["fit_quality_status"] == "diagnostic_fit_available" for row in fit_rows),
        "data_candidates_total": sum(int(row["data_candidates"]) for row in fit_rows),
        "prompt_template_candidates_total": sum(int(row["prompt_template_candidates"]) for row in fit_rows),
        "feeddown_template_candidates_total": sum(int(row["feeddown_template_candidates"]) for row in fit_rows),
        "weighted_fitted_prompt_fraction": weighted_prompt / total_data if total_data else None,
        "fitted_prompt_fraction_min": min(finite_fits) if finite_fits else None,
        "fitted_prompt_fraction_max": max(finite_fits) if finite_fits else None,
        "max_chi2_like_per_ndf": max(finite_chi2) if finite_chi2 else None,
        "bootstrap_toys": BOOTSTRAP_TOYS,
        "rng_seed": RNG_SEED,
        "promotion_status": PROMOTION_STATUS,
        "promoted_final_prompt_fraction_rows": 0,
        "limitations": [
            "local data D0 skim selected candidates are not sideband subtracted",
            "MC templates are local pThat0-only, candidate-filtered, not final-source validated, and unreweighted",
            "MC trigger emulation is not applied",
            "Dip3D is a proxy observable, not a frozen final DCA-template definition",
            "no closure, alternate-template, sideband, or systematic variations are propagated",
        ],
        "remaining_blockers": [
            "accepted final DCA-template observable and fit model",
            "sideband-subtracted or simultaneous mass-DCA data fit",
            "validated prompt/feeddown templates from the final lxplus-validated 2024 Twiki sources",
            "D0 pT/y template reweighting from final inputs",
            "prompt-fraction closure and systematic variations",
            "promoted bin-by-bin prompt-fraction table for the correction stack",
        ],
    }
    return fit_rows, hist_rows, summary


def draw_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    x = np.arange(len(rows))
    labels = [str(row["bin_id"]).replace("_", "\n", 2) for row in rows]
    colors = ["#3B7A75" if row["photon_direction_label"] == "gammaN" else "#B86B4B" for row in rows]
    data_counts = np.asarray([int(row["data_candidates"]) for row in rows])
    prompt_fraction = np.asarray([
        float(row["fitted_prompt_fraction"]) if str(row["fitted_prompt_fraction"]) != "nan" else np.nan
        for row in rows
    ])
    unc_low = np.asarray([
        float(row["bootstrap_uncertainty_low"]) if str(row["bootstrap_uncertainty_low"]) != "nan" else 0.0
        for row in rows
    ])
    unc_high = np.asarray([
        float(row["bootstrap_uncertainty_high"]) if str(row["bootstrap_uncertainty_high"]) != "nan" else 0.0
        for row in rows
    ])
    chi2 = np.asarray([
        float(row["chi2_like_per_ndf"]) if str(row["chi2_like_per_ndf"]) != "nan" else np.nan
        for row in rows
    ])

    fig = plt.figure(figsize=(16, 10), constrained_layout=True)
    gs = fig.add_gridspec(2, 2)
    ax_frac = fig.add_subplot(gs[0, 0])
    ax_counts = fig.add_subplot(gs[0, 1])
    ax_quality = fig.add_subplot(gs[1, 0])
    ax_text = fig.add_subplot(gs[1, 1])

    ax_frac.bar(
        x,
        np.nan_to_num(prompt_fraction, nan=0.0),
        yerr=np.vstack([unc_low, unc_high]),
        color=colors,
        edgecolor="#222222",
        linewidth=0.5,
        capsize=2,
    )
    ax_frac.set_ylim(0, 1.05)
    ax_frac.set_ylabel("diagnostic fitted prompt fraction")
    ax_frac.set_title("Local topology Dip3D proxy prompt-fraction fits")
    ax_frac.set_xticks(x, labels, rotation=75, ha="right", fontsize=7)
    ax_frac.grid(axis="y", alpha=0.25)

    width = 0.28
    prompt_counts = np.asarray([int(row["prompt_template_candidates"]) for row in rows])
    feeddown_counts = np.asarray([int(row["feeddown_template_candidates"]) for row in rows])
    ax_counts.bar(x - width, data_counts, width=width, label="data selected", color="#4E8A8A")
    ax_counts.bar(x, prompt_counts, width=width, label="prompt template", color="#3F6FA8")
    ax_counts.bar(x + width, feeddown_counts, width=width, label="feeddown template", color="#C85C4A")
    ax_counts.axhline(SPARSE_DATA_THRESHOLD, color="#333333", linestyle="--", linewidth=1)
    ax_counts.set_yscale("log")
    ax_counts.set_ylabel("candidates")
    ax_counts.set_title("Data/template populations")
    ax_counts.set_xticks(x, labels, rotation=75, ha="right", fontsize=7)
    ax_counts.grid(axis="y", alpha=0.25)
    ax_counts.legend(frameon=False, fontsize=8)

    ax_quality.bar(x, np.nan_to_num(chi2, nan=0.0), color=colors, edgecolor="#222222", linewidth=0.5)
    ax_quality.axhline(10.0, color="#333333", linestyle="--", linewidth=1)
    ax_quality.set_yscale("log")
    ax_quality.set_ylabel("chi2-like / ndf")
    ax_quality.set_title("Shape-closure diagnostic")
    ax_quality.set_xticks(x, labels, rotation=75, ha="right", fontsize=7)
    ax_quality.grid(axis="y", alpha=0.25)

    ax_text.axis("off")
    lines = [
        "Local topology DCA prompt-fraction diagnostic",
        "",
        f"Final-stack bins covered: {summary['bin_rows']}/18",
        f"Bins with finite fits: {summary['bins_with_fit']}",
        f"Diagnostic-fit-available rows: {summary['diagnostic_fit_available_rows']}",
        f"Sparse or poor rows: {summary['sparse_or_poor_fit_rows']}",
        f"Empty data/template rows: {summary['empty_template_or_data_rows']}",
        f"Data candidates: {summary['data_candidates_total']}",
        f"Prompt template candidates: {summary['prompt_template_candidates_total']}",
        f"Feeddown template candidates: {summary['feeddown_template_candidates_total']}",
        f"Weighted fitted prompt fraction: {float(summary['weighted_fitted_prompt_fraction']):.4f}"
        if summary["weighted_fitted_prompt_fraction"] is not None
        else "Weighted fitted prompt fraction: n/a",
        f"Promoted final rows: {summary['promoted_final_prompt_fraction_rows']}",
        "",
        "Interpretation:",
        "- 18-bin topology DCA fit plumbing exists.",
        "- Data are selected candidates, not sideband subtracted.",
        "- Templates are local pThat0 only.",
        "- Not a final prompt-fraction correction.",
        "",
        "Still needed:",
        "- sideband or simultaneous mass-DCA fit",
        "- stitched and reweighted final MC templates",
        "- closure/systematic variations",
        "- correction-stack promotion",
    ]
    ax_text.text(0.02, 0.98, "\n".join(lines), va="top", ha="left", fontsize=10, family="monospace")

    fig.suptitle("D0 Local-Skim Topology DCA Prompt-Fraction Diagnostic", fontsize=18, fontweight="bold")
    fig.savefig(PLOT_PNG, dpi=180)
    plt.close(fig)
    with Image.open(PLOT_PNG) as image:
        image.convert("RGB").save(PLOT_PNG)


def json_safe(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [json_safe(item) for item in value]
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def main() -> None:
    for path, branches in [(DATA_ROOT, BASE_BRANCHES), *[(sample.path, MC_BRANCHES) for sample in MC_SAMPLES]]:
        require_branches(path, branches)
    fit_rows, hist_rows, summary = build_rows()
    write_csv(FIT_CSV, FIT_COLUMNS, fit_rows)
    write_csv(HISTOGRAM_CSV, HISTOGRAM_COLUMNS, hist_rows)
    draw_dashboard(fit_rows, summary)
    summary["fit_csv_sha256"] = sha256(FIT_CSV)
    summary["histogram_csv_sha256"] = sha256(HISTOGRAM_CSV)
    summary["plot_png_sha256"] = sha256(PLOT_PNG)
    SUMMARY_JSON.write_text(json.dumps(json_safe(summary), indent=2, allow_nan=False, sort_keys=True) + "\n")
    print(json.dumps(json_safe(summary), indent=2, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
