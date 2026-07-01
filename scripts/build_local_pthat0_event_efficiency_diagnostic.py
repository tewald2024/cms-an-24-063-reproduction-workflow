#!/usr/bin/env python3
"""Build a local pThat0 generated-D0 event-efficiency diagnostic.

This is not the final Figure 020/021/022 efficiency product. The local skims are capped,
candidate-filtered pThat0 samples, so the output is a reproducible stage-efficiency
diagnostic only.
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

BIN_SUMMARY_CSV = DERIVED / "local_pthat0_event_efficiency_bin_summary.csv"
STAGE_SUMMARY_CSV = DERIVED / "local_pthat0_event_efficiency_stage_summary.csv"
SUMMARY_JSON = DERIVED / "local_pthat0_event_efficiency_diagnostic_summary.json"
PLOT_PNG = PLOT_DIR / "local_pthat0_event_efficiency_diagnostic.png"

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
]


@dataclass(frozen=True)
class KinBin:
    name: str
    pt_low: float
    pt_high: float
    abs_y_low: float
    abs_y_high: float

    @property
    def label(self) -> str:
        return f"{self.pt_low:g}-{self.pt_high:g} GeV, |y| {self.abs_y_low:g}-{self.abs_y_high:g}"


@dataclass(frozen=True)
class Sample:
    name: str
    beam: str
    prompt_class: str
    path: Path
    gen_flag: str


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
    ),
    Sample(
        "mc_nonprompt_beamA_pthat0",
        "PhotonBeamA",
        "nonprompt",
        SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root",
        "GisSignalCalcFeeddown",
    ),
    Sample(
        "mc_prompt_beamB_pthat0",
        "PhotonBeamB",
        "prompt",
        SKIM_DIR / "mc_prompt_beamB_pthat0_candidate_events.root",
        "GisSignalCalcPrompt",
    ),
    Sample(
        "mc_nonprompt_beamB_pthat0",
        "PhotonBeamB",
        "nonprompt",
        SKIM_DIR / "mc_nonprompt_beamB_pthat0_candidate_events.root",
        "GisSignalCalcFeeddown",
    ),
]

STAGES = [
    "vertex",
    "vertex_nVtx_le3",
    "cluster_compatibility",
    "halo_filter",
    "matched_topology_zdc_gap",
    "gammaN_zdc_gap",
    "Ngamma_zdc_gap",
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def efficiency(num: int, den: int) -> tuple[float, float]:
    if den <= 0:
        return float("nan"), float("nan")
    eff = num / den
    unc = math.sqrt(max(eff * (1.0 - eff), 0.0) / den)
    return eff, unc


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
    pt = ak.to_numpy(ak.fill_none(lead_pt, -999.0))
    abs_y = ak.to_numpy(ak.fill_none(lead_abs_y, -999.0))
    has = ak.to_numpy(has_lead)
    return pt.astype(float), abs_y.astype(float), has.astype(bool)


def stage_masks(arrays: ak.Array) -> dict[str, np.ndarray]:
    selected_vtx = ak.to_numpy(arrays["selectedVtxFilter"]).astype(bool)
    n_vtx = ak.to_numpy(arrays["nVtx"]).astype(int)
    cluster = ak.to_numpy(arrays["ClusterCompatibilityFilter"]).astype(bool)
    halo = ak.to_numpy(arrays["cscTightHalo2015Filter"]).astype(bool)
    zdc_gamman = ak.to_numpy(arrays["ZDCgammaN"]).astype(bool)
    zdc_ngamma = ak.to_numpy(arrays["ZDCNgamma"]).astype(bool)
    gap_gamman = ak.to_numpy(arrays["gapgammaN"]).astype(bool)
    gap_ngamma = ak.to_numpy(arrays["gapNgamma"]).astype(bool)
    vertex = selected_vtx
    vertex_n_vtx = vertex & (n_vtx <= 3)
    cluster_stage = vertex_n_vtx & cluster
    halo_stage = cluster_stage & halo
    return {
        "vertex": vertex,
        "vertex_nVtx_le3": vertex_n_vtx,
        "cluster_compatibility": cluster_stage,
        "halo_filter": halo_stage,
        "gammaN_zdc_gap": halo_stage & zdc_gamman & gap_gamman,
        "Ngamma_zdc_gap": halo_stage & zdc_ngamma & gap_ngamma,
    }


def bin_mask(pt: np.ndarray, abs_y: np.ndarray, kin: KinBin) -> np.ndarray:
    return (pt >= kin.pt_low) & (pt < kin.pt_high) & (abs_y >= kin.abs_y_low) & (abs_y < kin.abs_y_high)


def sample_rows(sample: Sample) -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, object]]:
    if not sample.path.exists():
        raise FileNotFoundError(sample.path)
    tree = uproot.open(sample.path)["Tree"]
    arrays = tree.arrays(BRANCHES, library="ak")
    lead_pt, lead_abs_y, has_signal = leading_generated_signal(arrays, sample.gen_flag)
    stages = stage_masks(arrays)
    stages["matched_topology_zdc_gap"] = (
        stages["gammaN_zdc_gap"] if sample.beam == "PhotonBeamA" else stages["Ngamma_zdc_gap"]
    )
    sample_bin_rows: list[dict[str, object]] = []
    sample_stage_rows: list[dict[str, object]] = []
    in_analysis_bins = np.zeros_like(has_signal, dtype=bool)
    for kin in KIN_BINS:
        in_analysis_bins |= has_signal & bin_mask(lead_pt, lead_abs_y, kin)
    for stage in STAGES:
        numerator = int(np.count_nonzero(in_analysis_bins & stages[stage]))
        denominator = int(np.count_nonzero(in_analysis_bins))
        eff, unc = efficiency(numerator, denominator)
        sample_stage_rows.append(
            {
                "sample": sample.name,
                "beam": sample.beam,
                "prompt_class": sample.prompt_class,
                "stage": stage,
                "denominator_events": denominator,
                "numerator_events": numerator,
                "efficiency": eff,
                "stat_uncertainty": unc,
                "promotion_status": "diagnostic_only_candidate_filtered_pthat0",
            }
        )
    for kin in KIN_BINS:
        denominator_mask = has_signal & bin_mask(lead_pt, lead_abs_y, kin)
        denominator = int(np.count_nonzero(denominator_mask))
        row: dict[str, object] = {
            "sample": sample.name,
            "beam": sample.beam,
            "prompt_class": sample.prompt_class,
            "bin_id": kin.name,
            "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
            "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
            "denominator_events": denominator,
            "promotion_status": "diagnostic_only_candidate_filtered_pthat0",
        }
        for stage in STAGES:
            numerator = int(np.count_nonzero(denominator_mask & stages[stage]))
            eff, unc = efficiency(numerator, denominator)
            row[f"{stage}_numerator"] = numerator
            row[f"{stage}_efficiency"] = eff
            row[f"{stage}_stat_uncertainty"] = unc
        sample_bin_rows.append(row)
    meta = {
        "sample": sample.name,
        "beam": sample.beam,
        "prompt_class": sample.prompt_class,
        "source_file": rel(sample.path),
        "source_sha256": sha256(sample.path),
        "tree_entries": int(tree.num_entries),
        "events_with_signal_generated_D0": int(np.count_nonzero(has_signal)),
        "events_with_leading_signal_D0_in_analysis_bins": int(np.count_nonzero(in_analysis_bins)),
    }
    return sample_bin_rows, sample_stage_rows, meta


def combine_rows(bin_rows: list[dict[str, object]], stage_rows: list[dict[str, object]]) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    combined_bins: list[dict[str, object]] = []
    for kin in KIN_BINS:
        rows = [row for row in bin_rows if row["bin_id"] == kin.name]
        denominator = sum(int(row["denominator_events"]) for row in rows)
        combined: dict[str, object] = {
            "sample": "combined_unweighted_pthat0",
            "beam": "BeamA_plus_BeamB",
            "prompt_class": "prompt_plus_nonprompt",
            "bin_id": kin.name,
            "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
            "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
            "denominator_events": denominator,
            "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0",
        }
        for stage in STAGES:
            numerator = sum(int(row[f"{stage}_numerator"]) for row in rows)
            eff, unc = efficiency(numerator, denominator)
            combined[f"{stage}_numerator"] = numerator
            combined[f"{stage}_efficiency"] = eff
            combined[f"{stage}_stat_uncertainty"] = unc
        combined_bins.append(combined)

    combined_stages: list[dict[str, object]] = []
    for stage in STAGES:
        rows = [row for row in stage_rows if row["stage"] == stage]
        denominator = sum(int(row["denominator_events"]) for row in rows)
        numerator = sum(int(row["numerator_events"]) for row in rows)
        eff, unc = efficiency(numerator, denominator)
        combined_stages.append(
            {
                "sample": "combined_unweighted_pthat0",
                "beam": "BeamA_plus_BeamB",
                "prompt_class": "prompt_plus_nonprompt",
                "stage": stage,
                "denominator_events": denominator,
                "numerator_events": numerator,
                "efficiency": eff,
                "stat_uncertainty": unc,
                "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0",
            }
        )
    return combined_bins, combined_stages


def fmt(value: object) -> object:
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        return f"{value:.8g}"
    return value


def write_csv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: fmt(row.get(field, "")) for field in fields})


def compact_count(value: int) -> str:
    if value >= 100000:
        return f"{value / 1000.0:.0f}k"
    if value >= 10000:
        return f"{value / 1000.0:.1f}k"
    if value >= 1000:
        return f"{value / 1000.0:.1f}k"
    return str(value)


def make_plot(bin_rows: list[dict[str, object]], stage_rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    combined_stage = [row for row in stage_rows if row["sample"] == "combined_unweighted_pthat0"]
    combined_bins = [row for row in bin_rows if row["sample"] == "combined_unweighted_pthat0"]
    fig = plt.figure(figsize=(11.2, 4.7), facecolor="white")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 1.0, 1.0], wspace=0.46)

    ax_bar = fig.add_subplot(gs[0, 0])
    bar_stages = ["vertex", "vertex_nVtx_le3", "cluster_compatibility", "halo_filter", "matched_topology_zdc_gap"]
    stage_by_name = {row["stage"]: row for row in combined_stage}
    stage_labels = ["vertex", "nVtx<=3", "cluster", "halo", "matched gap"]
    effs = [float(stage_by_name[stage]["efficiency"]) for stage in bar_stages]
    uncs = [float(stage_by_name[stage]["stat_uncertainty"]) for stage in bar_stages]
    colors = ["#2f6f73", "#558b6e", "#8cb369", "#d9b44a", "#5f6f9f"]
    ax_bar.bar(np.arange(len(effs)), effs, yerr=uncs, color=colors, edgecolor="#202b35", linewidth=0.8)
    ax_bar.set_ylim(0.0, 1.05)
    ax_bar.set_ylabel("Efficiency")
    ax_bar.set_title("Combined unweighted pThat0 stages", fontsize=12)
    ax_bar.set_xticks(np.arange(len(stage_labels)), stage_labels, rotation=35, ha="right")
    ax_bar.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_bar.set_axisbelow(True)

    pt_labels = ["2-5", "5-8", "8-12"]
    y_labels = ["|y|<1", "1<|y|<2"]
    for idx, stage in enumerate(["matched_topology_zdc_gap", "denominator_events"]):
        ax = fig.add_subplot(gs[0, idx + 1])
        matrix = np.full((2, 3), np.nan)
        denom = np.zeros((2, 3), dtype=int)
        for row in combined_bins:
            pt_index = {"2-5": 0, "5-8": 1, "8-12": 2}[row["pt_range_GeV"]]
            y_index = {"0-1": 0, "1-2": 1}[row["abs_y_range"]]
            denom[y_index, pt_index] = int(row["denominator_events"])
            if stage == "denominator_events":
                matrix[y_index, pt_index] = math.log10(max(int(row["denominator_events"]), 1))
            else:
                matrix[y_index, pt_index] = float(row[f"{stage}_efficiency"])
        if stage == "denominator_events":
            image = ax.imshow(matrix, cmap="magma", aspect="auto")
            title = "Denominator population"
        else:
            image = ax.imshow(matrix, vmin=0.0, vmax=1.0, cmap="viridis", aspect="auto")
            title = "Matched topology ZDC+gap"
        ax.set_title(title, fontsize=12)
        ax.set_xticks(np.arange(3), pt_labels)
        ax.set_yticks(np.arange(2), y_labels)
        if idx == 1:
            ax.tick_params(axis="y", left=False, labelleft=False)
        ax.set_xlabel("Generated D0 pT [GeV]")
        for iy in range(2):
            for ix in range(3):
                if stage == "denominator_events":
                    label = f"N={compact_count(int(denom[iy, ix]))}"
                    color = "white" if matrix[iy, ix] < 4.65 else "#111827"
                else:
                    label = f"{matrix[iy, ix]:.3f}\nN={compact_count(int(denom[iy, ix]))}"
                    color = "white" if matrix[iy, ix] < 0.75 else "#111827"
                ax.text(ix, iy, label, ha="center", va="center", color=color, fontsize=9)
        cbar = fig.colorbar(image, ax=ax, fraction=0.044, pad=0.055, shrink=0.82)
        if stage == "denominator_events":
            cbar.set_label(r"$\log_{10}(N)$", rotation=270, labelpad=12, fontsize=9)
    fig.suptitle("Local pThat0 Generated-D0 Event-Efficiency Diagnostic", fontsize=15, fontweight="bold")
    fig.savefig(PLOT_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    image = Image.open(PLOT_PNG).convert("RGB")
    image.save(PLOT_PNG)


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    all_bin_rows: list[dict[str, object]] = []
    all_stage_rows: list[dict[str, object]] = []
    sample_meta: list[dict[str, object]] = []
    for sample in SAMPLES:
        bin_rows, stage_rows, meta = sample_rows(sample)
        all_bin_rows.extend(bin_rows)
        all_stage_rows.extend(stage_rows)
        sample_meta.append(meta)
    combined_bins, combined_stages = combine_rows(all_bin_rows, all_stage_rows)
    all_bin_rows.extend(combined_bins)
    all_stage_rows.extend(combined_stages)

    bin_fields = [
        "sample",
        "beam",
        "prompt_class",
        "bin_id",
        "pt_range_GeV",
        "abs_y_range",
        "denominator_events",
    ]
    for stage in STAGES:
        bin_fields.extend([f"{stage}_numerator", f"{stage}_efficiency", f"{stage}_stat_uncertainty"])
    bin_fields.append("promotion_status")
    stage_fields = [
        "sample",
        "beam",
        "prompt_class",
        "stage",
        "denominator_events",
        "numerator_events",
        "efficiency",
        "stat_uncertainty",
        "promotion_status",
    ]
    write_csv(BIN_SUMMARY_CSV, all_bin_rows, bin_fields)
    write_csv(STAGE_SUMMARY_CSV, all_stage_rows, stage_fields)
    make_plot(all_bin_rows, all_stage_rows)

    combined_stage = {row["stage"]: row for row in combined_stages}
    summary = {
        "accepted_scope_requested": "Local pThat0 generated-D0 event-efficiency diagnostic; not final efficiency input.",
        "bin_summary_csv": rel(BIN_SUMMARY_CSV),
        "stage_summary_csv": rel(STAGE_SUMMARY_CSV),
        "plot_png": rel(PLOT_PNG),
        "sample_rows": len(SAMPLES),
        "bin_rows": len(all_bin_rows),
        "stage_rows": len(all_stage_rows),
        "combined_denominator_events_in_analysis_bins": int(combined_stages[0]["denominator_events"]),
        "combined_matched_topology_zdc_gap_efficiency": combined_stage["matched_topology_zdc_gap"]["efficiency"],
        "combined_gammaN_zdc_gap_efficiency": combined_stage["gammaN_zdc_gap"]["efficiency"],
        "combined_Ngamma_zdc_gap_efficiency": combined_stage["Ngamma_zdc_gap"]["efficiency"],
        "promotion_status": "diagnostic_only_unweighted_candidate_filtered_pthat0",
        "sample_metadata": sample_meta,
        "limitations": [
            "uses only local pThat0 capped skims",
            "input skims are candidate-filtered with Dsize > 0 and therefore do not preserve the full generated-D0 event denominator",
            "combined rows are unweighted local-skim sums, not final-source or D0 pT/y-reweighted efficiencies",
            "not separated into direct/resolved process categories",
            "not a final event-efficiency map for Figures 020-022",
        ],
        "remaining_blockers": [
            "final lxplus-validated 2024 Twiki forced-D0 source forests",
            "full generated-D0 denominators from the final sources before candidate filtering",
            "selected-event numerator production from the final sources",
            "D0 pT/y reweighting factors",
            "MC statistical and systematic uncertainty propagation",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
