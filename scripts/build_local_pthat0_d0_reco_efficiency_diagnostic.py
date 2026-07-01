#!/usr/bin/env python3
"""Build a local pThat0 D0 reconstruction/topology efficiency diagnostic.

This is not the final D0-efficiency map. The local signal-MC skims are capped,
candidate-filtered pThat0 samples and are not pThat stitched or D0 pT/y reweighted.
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
PLOT_DIR = WORKDIR / "plots" / "figure_020"

RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
SUMMARY_CSV = DERIVED / "local_pthat0_d0_reco_efficiency_diagnostic_summary.csv"
SUMMARY_JSON = DERIVED / "local_pthat0_d0_reco_efficiency_diagnostic_summary.json"
PLOT_PNG = PLOT_DIR / "local_pthat0_d0_reco_efficiency_diagnostic.png"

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
    gen_flag: str
    reco_flag: str


KIN_BINS = [
    KinBin("pt2_5_absy0_1", 2.0, 5.0, 0.0, 1.0),
    KinBin("pt5_8_absy0_1", 5.0, 8.0, 0.0, 1.0),
    KinBin("pt8_12_absy0_1", 8.0, 12.0, 0.0, 1.0),
    KinBin("pt2_5_absy1_2", 2.0, 5.0, 1.0, 2.0),
    KinBin("pt5_8_absy1_2", 5.0, 8.0, 1.0, 2.0),
    KinBin("pt8_12_absy1_2", 8.0, 12.0, 1.0, 2.0),
]

SAMPLES = [
    Sample(
        "mc_prompt_beamA_pthat0",
        "PhotonBeamA",
        "prompt",
        SKIM_DIR / "mc_prompt_beamA_pthat0_candidate_events.root",
        "GisSignalCalcPrompt",
        "DisSignalCalcPrompt",
    ),
    Sample(
        "mc_nonprompt_beamA_pthat0",
        "PhotonBeamA",
        "nonprompt",
        SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root",
        "GisSignalCalcFeeddown",
        "DisSignalCalcFeeddown",
    ),
    Sample(
        "mc_prompt_beamB_pthat0",
        "PhotonBeamB",
        "prompt",
        SKIM_DIR / "mc_prompt_beamB_pthat0_candidate_events.root",
        "GisSignalCalcPrompt",
        "DisSignalCalcPrompt",
    ),
    Sample(
        "mc_nonprompt_beamB_pthat0",
        "PhotonBeamB",
        "nonprompt",
        SKIM_DIR / "mc_nonprompt_beamB_pthat0_candidate_events.root",
        "GisSignalCalcFeeddown",
        "DisSignalCalcFeeddown",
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
    "Gpt",
    "Gy",
    "GisSignalCalc",
    "GisSignalCalcPrompt",
    "GisSignalCalcFeeddown",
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

STAGES = [
    "matched_topology",
    "reco_signal_candidate",
    "mass_window_candidate",
    "topology_selected_candidate",
]

COLUMNS = [
    "sample",
    "beam",
    "prompt_class",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "generated_denominator_events",
]
for _stage in STAGES:
    COLUMNS.extend([f"{_stage}_events", f"{_stage}_efficiency", f"{_stage}_stat_uncertainty"])
COLUMNS.append("promotion_status")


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


def efficiency(numerator: int, denominator: int) -> tuple[float, float]:
    if denominator <= 0:
        return 0.0, 0.0
    eff = numerator / denominator
    return eff, math.sqrt(max(eff * (1.0 - eff), 0.0) / denominator)


def leading_generated_signal(arrays: ak.Array, flag: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mask = arrays[flag]
    fallback_mask = arrays["GisSignalCalc"]
    masked_pt = arrays["Gpt"][mask]
    masked_y = arrays["Gy"][mask]
    empty = ak.num(masked_pt, axis=1) == 0
    if bool(ak.any(empty)):
        masked_pt = ak.where(empty, arrays["Gpt"][fallback_mask], masked_pt)
        masked_y = ak.where(empty, arrays["Gy"][fallback_mask], masked_y)
    order = ak.argsort(masked_pt, axis=1, ascending=False)
    lead_pt = ak.firsts(masked_pt[order])
    lead_abs_y = abs(ak.firsts(masked_y[order]))
    has_lead = ~ak.is_none(lead_pt)
    return (
        ak.to_numpy(ak.fill_none(lead_pt, -999.0)).astype(float),
        ak.to_numpy(ak.fill_none(lead_abs_y, -999.0)).astype(float),
        ak.to_numpy(has_lead).astype(bool),
    )


def gen_bin_mask(pt: np.ndarray, abs_y: np.ndarray, kin: KinBin) -> np.ndarray:
    return (pt >= kin.pt_low) & (pt < kin.pt_high) & (abs_y >= kin.abs_y_low) & (abs_y < kin.abs_y_high)


def cand_bin_mask(arrays: ak.Array, kin: KinBin) -> ak.Array:
    return (
        (arrays["Dpt"] >= kin.pt_low)
        & (arrays["Dpt"] < kin.pt_high)
        & (abs(arrays["Dy"]) >= kin.abs_y_low)
        & (abs(arrays["Dy"]) < kin.abs_y_high)
    )


def topology_mask(arrays: ak.Array, cuts: dict[str, float]) -> ak.Array:
    dls3d = arrays["DsvpvDistance"] / arrays["DsvpvDisErr"]
    min_trk_pt = ak.where(arrays["Dtrk1Pt"] < arrays["Dtrk2Pt"], arrays["Dtrk1Pt"], arrays["Dtrk2Pt"])
    return (
        (arrays["Dalpha"] < cuts["alpha"])
        & (dls3d > cuts["dls3d"])
        & (arrays["Dchi2cl"] > cuts["vprob"])
        & (arrays["Ddtheta"] < cuts["dtheta"])
        & (min_trk_pt > cuts["min_trk_pt"])
    )


def event_stage_masks(arrays: ak.Array, sample: Sample) -> np.ndarray:
    base = (
        ak.to_numpy(arrays["selectedVtxFilter"]).astype(bool)
        & (ak.to_numpy(arrays["nVtx"]).astype(int) <= 3)
        & ak.to_numpy(arrays["ClusterCompatibilityFilter"]).astype(bool)
        & ak.to_numpy(arrays["cscTightHalo2015Filter"]).astype(bool)
    )
    if sample.beam == "PhotonBeamA":
        return base & ak.to_numpy(arrays["ZDCgammaN"]).astype(bool) & ak.to_numpy(arrays["gapgammaN"]).astype(bool)
    if sample.beam == "PhotonBeamB":
        return base & ak.to_numpy(arrays["ZDCNgamma"]).astype(bool) & ak.to_numpy(arrays["gapNgamma"]).astype(bool)
    raise ValueError(sample.beam)


def event_any(mask: ak.Array) -> np.ndarray:
    return ak.to_numpy(ak.any(mask, axis=1)).astype(bool)


def fmt(value: object) -> object:
    if isinstance(value, float):
        return f"{value:.8g}"
    return value


def sample_rows(sample: Sample, cuts_by_bin: dict[str, dict[str, float]]) -> tuple[list[dict[str, object]], dict[str, object]]:
    if not sample.path.exists():
        raise FileNotFoundError(sample.path)
    tree = uproot.open(sample.path)["Tree"]
    arrays = tree.arrays(BRANCHES, library="ak")
    lead_pt, lead_abs_y, has_signal = leading_generated_signal(arrays, sample.gen_flag)
    matched_topology = event_stage_masks(arrays, sample)
    rows: list[dict[str, object]] = []
    sample_den = 0
    sample_topology_selected = 0
    for kin in KIN_BINS:
        denominator_mask = has_signal & gen_bin_mask(lead_pt, lead_abs_y, kin)
        denominator = int(np.count_nonzero(denominator_mask))
        signal_cand = arrays[sample.reco_flag] & cand_bin_mask(arrays, kin)
        reco_signal = denominator_mask & matched_topology & event_any(signal_cand)
        mass_window = denominator_mask & matched_topology & event_any(
            signal_cand & (arrays["Dmass"] >= MASS_LOW) & (arrays["Dmass"] <= MASS_HIGH)
        )
        topology_selected = denominator_mask & matched_topology & event_any(
            signal_cand
            & (arrays["Dmass"] >= MASS_LOW)
            & (arrays["Dmass"] <= MASS_HIGH)
            & topology_mask(arrays, cuts_by_bin[kin.name])
        )
        stage_counts = {
            "matched_topology": int(np.count_nonzero(denominator_mask & matched_topology)),
            "reco_signal_candidate": int(np.count_nonzero(reco_signal)),
            "mass_window_candidate": int(np.count_nonzero(mass_window)),
            "topology_selected_candidate": int(np.count_nonzero(topology_selected)),
        }
        row: dict[str, object] = {
            "sample": sample.name,
            "beam": sample.beam,
            "prompt_class": sample.prompt_class,
            "bin_id": kin.name,
            "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
            "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
            "generated_denominator_events": denominator,
            "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0",
        }
        for stage in STAGES:
            eff, unc = efficiency(stage_counts[stage], denominator)
            row[f"{stage}_events"] = stage_counts[stage]
            row[f"{stage}_efficiency"] = eff
            row[f"{stage}_stat_uncertainty"] = unc
        rows.append(row)
        sample_den += denominator
        sample_topology_selected += stage_counts["topology_selected_candidate"]
    selected_eff, selected_unc = efficiency(sample_topology_selected, sample_den)
    meta = {
        "sample": sample.name,
        "beam": sample.beam,
        "prompt_class": sample.prompt_class,
        "source_file": rel(sample.path),
        "source_sha256": sha256(sample.path),
        "tree_entries": int(tree.num_entries),
        "generated_denominator_events": sample_den,
        "topology_selected_signal_events": sample_topology_selected,
        "topology_selected_efficiency": selected_eff,
        "topology_selected_stat_uncertainty": selected_unc,
    }
    return rows, meta


def combine_rows(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    combined: list[dict[str, object]] = []
    for kin in KIN_BINS:
        bin_rows = [row for row in rows if row["bin_id"] == kin.name]
        denominator = sum(int(row["generated_denominator_events"]) for row in bin_rows)
        combined_row: dict[str, object] = {
            "sample": "combined_unweighted_pthat0",
            "beam": "BeamA_plus_BeamB",
            "prompt_class": "prompt_plus_nonprompt",
            "bin_id": kin.name,
            "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
            "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
            "generated_denominator_events": denominator,
            "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0",
        }
        for stage in STAGES:
            count = sum(int(row[f"{stage}_events"]) for row in bin_rows)
            eff, unc = efficiency(count, denominator)
            combined_row[f"{stage}_events"] = count
            combined_row[f"{stage}_efficiency"] = eff
            combined_row[f"{stage}_stat_uncertainty"] = unc
        combined.append(combined_row)
    return combined


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: fmt(row.get(column, "")) for column in COLUMNS})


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
    stage_labels = ["ZDC+gap", "truth\ncand.", "mass\nwin.", "topology"]
    denominators = sum(int(row["generated_denominator_events"]) for row in combined)
    stage_counts = [
        sum(int(row[f"{stage}_events"]) for row in combined)
        for stage in STAGES
    ]
    stage_effs = [count / denominators if denominators else 0.0 for count in stage_counts]

    pt_labels = ["2-5", "5-8", "8-12"]
    y_labels = ["|y|<1", "1<|y|<2"]
    selected_matrix = np.full((2, 3), np.nan)
    reco_matrix = np.full((2, 3), np.nan)
    denominator_matrix = np.zeros((2, 3), dtype=int)
    for row in combined:
        ix = {"2-5": 0, "5-8": 1, "8-12": 2}[row["pt_range_GeV"]]
        iy = {"0-1": 0, "1-2": 1}[row["abs_y_range"]]
        selected_matrix[iy, ix] = float(row["topology_selected_candidate_efficiency"])
        reco_matrix[iy, ix] = float(row["reco_signal_candidate_efficiency"])
        denominator_matrix[iy, ix] = int(row["generated_denominator_events"])

    fig = plt.figure(figsize=(12.2, 4.7), facecolor="white")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.05, 1.0, 1.0], wspace=0.50)

    ax_bar = fig.add_subplot(gs[0, 0])
    colors = ["#5b7f95", "#4b9a88", "#c9a646", "#b55b6a"]
    ax_bar.bar(np.arange(len(STAGES)), stage_effs, color=colors, edgecolor="#202b35", linewidth=0.8)
    ax_bar.set_ylim(0.0, 1.05)
    ax_bar.set_ylabel("Efficiency vs generated denominator")
    ax_bar.set_title("Combined local pThat0 stages", fontsize=12)
    ax_bar.set_xticks(np.arange(len(STAGES)), stage_labels, fontsize=9)
    ax_bar.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_bar.set_axisbelow(True)

    for index, (matrix, title) in enumerate(
        [
            (reco_matrix, "Reco truth candidate"),
            (selected_matrix, "Mass + topology selected"),
        ]
    ):
        ax = fig.add_subplot(gs[0, index + 1])
        image = ax.imshow(matrix, vmin=0.0, vmax=1.0, cmap="viridis", aspect="auto")
        ax.set_title(title, fontsize=12)
        ax.set_xticks(np.arange(3), pt_labels)
        ax.set_yticks(np.arange(2), y_labels)
        if index == 1:
            ax.tick_params(axis="y", left=False, labelleft=False)
        ax.set_xlabel("Generated D0 pT [GeV]")
        for iy in range(2):
            for ix in range(3):
                label = f"{matrix[iy, ix]:.3f}\nN={compact_count(denominator_matrix[iy, ix])}"
                ax.text(ix, iy, label, ha="center", va="center", fontsize=9, color="#111827")
        fig.colorbar(image, ax=ax, fraction=0.046, pad=0.05, shrink=0.82)

    fig.suptitle("Local pThat0 D0 Reconstruction/Topology Diagnostic", fontsize=15, fontweight="bold")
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
    combined_rows = combine_rows(rows)
    rows.extend(combined_rows)
    write_csv(SUMMARY_CSV, rows)
    make_plot(rows)

    combined_denominator = sum(int(row["generated_denominator_events"]) for row in combined_rows)
    combined_selected = sum(int(row["topology_selected_candidate_events"]) for row in combined_rows)
    combined_reco = sum(int(row["reco_signal_candidate_events"]) for row in combined_rows)
    selected_eff, selected_unc = efficiency(combined_selected, combined_denominator)
    reco_eff, reco_unc = efficiency(combined_reco, combined_denominator)
    summary = {
        "accepted_scope_requested": "Local pThat0 D0 reconstruction/topology diagnostic; not final D0 efficiency input.",
        "summary_csv": rel(SUMMARY_CSV),
        "plot_png": rel(PLOT_PNG),
        "sample_rows": len(SAMPLES),
        "bin_rows": len(rows),
        "combined_generated_denominator_events": combined_denominator,
        "combined_reco_signal_candidate_events": combined_reco,
        "combined_reco_signal_candidate_efficiency": reco_eff,
        "combined_reco_signal_candidate_stat_uncertainty": reco_unc,
        "combined_topology_selected_signal_events": combined_selected,
        "combined_topology_selected_efficiency": selected_eff,
        "combined_topology_selected_stat_uncertainty": selected_unc,
        "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0",
        "sample_metadata": sample_meta,
        "limitations": [
            "uses only local pThat0 capped skims",
            "input skims are candidate-filtered and do not preserve a final inclusive generated-D0 denominator",
            "combined rows are unweighted local-skim sums, not final-source or D0 pT/y-reweighted efficiencies",
            "does not split final direct/resolved composition",
            "does not propagate MC statistical or systematic uncertainties beyond binomial diagnostics",
            "not a final D0 reconstruction-efficiency map",
        ],
        "remaining_blockers": [
            "final lxplus-validated 2024 Twiki forced-D0 source forests",
            "full generated-D0 denominators from the final sources before candidate filtering",
            "selected-event and selected-candidate numerators from final-source production",
            "D0 pT/y reweighting factors and closure",
            "MC statistical and systematic uncertainty propagation",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
