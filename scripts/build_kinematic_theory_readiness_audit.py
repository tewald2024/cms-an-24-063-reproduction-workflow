#!/usr/bin/env python3
"""Build a local kinematic/theory readiness audit for Figures 073-075.

The local pThat0 skims contain generated and reconstructed D0 kinematics, but not
explicit Q2, Bjorken-x, photon-energy, W_gamma, or final theory-integration fields.
This audit records that boundary and makes a diagnostic D0-kinematic coverage plot.
It must not be used as a final kinematic-theory correlation or data/theory product.
"""

from __future__ import annotations

import csv
import hashlib
import json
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
PLOT_DIR = WORKDIR / "plots" / "figure_073_075"

DATA_ROOT = SKIM_DIR / "data_merged_d0_candidate_events.root"
SUMMARY_JSON = DERIVED / "figure073_075_kinematic_theory_readiness_summary.json"
SAMPLE_AUDIT_CSV = DERIVED / "figure073_075_kinematic_theory_sample_audit.csv"
BRANCH_AUDIT_CSV = DERIVED / "figure073_075_kinematic_theory_branch_audit.csv"
BIN_COVERAGE_CSV = DERIVED / "figure073_075_local_pthat0_d0_kinematic_bin_coverage.csv"
PLOT_PNG = PLOT_DIR / "figure073_075_kinematic_theory_readiness_dashboard.png"

PROMOTION_STATUS = "diagnostic_only_local_pthat0_d0_kinematics_no_q2_x_photon_energy"


@dataclass(frozen=True)
class KinBin:
    name: str
    pt_low: float
    pt_high: float
    abs_y_low: float
    abs_y_high: float

    @property
    def label(self) -> str:
        return f"{self.pt_low:g}-{self.pt_high:g}, |y| {self.abs_y_low:g}-{self.abs_y_high:g}"


@dataclass(frozen=True)
class Sample:
    name: str
    beam: str
    prompt_class: str
    path: Path
    gen_signal_flag: str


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

KIN_BINS = [
    KinBin("pt2_5_absy0_1", 2.0, 5.0, 0.0, 1.0),
    KinBin("pt5_8_absy0_1", 5.0, 8.0, 0.0, 1.0),
    KinBin("pt8_12_absy0_1", 8.0, 12.0, 0.0, 1.0),
    KinBin("pt2_5_absy1_2", 2.0, 5.0, 1.0, 2.0),
    KinBin("pt5_8_absy1_2", 5.0, 8.0, 1.0, 2.0),
    KinBin("pt8_12_absy1_2", 8.0, 12.0, 1.0, 2.0),
]

READ_BRANCHES = [
    "ProcessID",
    "Dpt",
    "Dy",
    "Gpt",
    "Gy",
    "Gsize",
    "GisSignalCalc",
    "GisSignalCalcPrompt",
    "GisSignalCalcFeeddown",
]

BRANCH_AUDIT_ROWS = [
    ("d0_reco_proxy", "Dpt", "reconstructed D0 pT side of kinematic correlation"),
    ("d0_reco_proxy", "Dy", "reconstructed D0 rapidity side of kinematic correlation"),
    ("d0_truth_proxy", "Gpt", "generated D0 pT side of kinematic correlation"),
    ("d0_truth_proxy", "Gy", "generated D0 rapidity side of kinematic correlation"),
    ("generator_process", "ProcessID", "direct/resolved generator taxonomy cross-check"),
    ("theory_kinematics", "Q2", "Figure 073 Q2 correlation"),
    ("theory_kinematics", "BjorkenX", "Figure 074 Bjorken-x correlation"),
    ("theory_kinematics", "photonEnergy", "Figure 075 photon-energy correlation"),
    ("theory_kinematics", "WgammaN", "photon-nucleus energy correlation and theory binning"),
    ("theory_weights", "pthat_weight", "stitched MC weighting for final correlations"),
    ("theory_weights", "fonll_weight", "FONLL/PDF/scale weight or frozen prediction link"),
    ("theory_weights", "emd_no_breakup_weight", "EMD no-breakup correction for data/theory comparison"),
]

DIRECT_IDS = {271, 272, 273, 274, 281, 282, 283, 284}
RESOLVED_IDS = {113}

SAMPLE_COLUMNS = [
    "sample",
    "beam",
    "prompt_class",
    "source_file",
    "source_sha256",
    "tree_entries",
    "branch_count",
    "leading_signal_events",
    "analysis_bin_events",
    "leading_signal_pt_min_GeV",
    "leading_signal_pt_max_GeV",
    "leading_signal_abs_y_max",
    "direct_process_events",
    "resolved_process_events",
    "other_process_events",
    "required_explicit_kinematic_branches_present",
    "required_explicit_kinematic_branches_missing",
    "promotion_status",
    "caveat",
]

BRANCH_COLUMNS = [
    "variable_group",
    "variable_name",
    "required_for",
    "data_present",
    "mc_present_samples",
    "mc_required_samples",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

BIN_COLUMNS = [
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "mc_prompt_beamA_pthat0",
    "mc_nonprompt_beamA_pthat0",
    "mc_prompt_beamB_pthat0",
    "mc_nonprompt_beamB_pthat0",
    "combined_local_pthat0_events",
    "promotion_status",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def tree_branches(path: Path) -> tuple[int, set[str]]:
    with uproot.open(path) as root:
        tree = root["Tree"]
        return int(tree.num_entries), set(tree.keys())


def leading_signal(arrays: ak.Array, flag: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mask = arrays[flag]
    fallback = arrays["GisSignalCalc"]
    pt = arrays["Gpt"][mask]
    y = arrays["Gy"][mask]
    empty = ak.num(pt, axis=1) == 0
    if bool(ak.any(empty)):
        pt = ak.where(empty, arrays["Gpt"][fallback], pt)
        y = ak.where(empty, arrays["Gy"][fallback], y)
    order = ak.argsort(pt, axis=1, ascending=False)
    lead_pt = ak.firsts(pt[order])
    lead_y = ak.firsts(y[order])
    has = ~ak.is_none(lead_pt)
    return (
        ak.to_numpy(ak.fill_none(lead_pt, np.nan)).astype(float),
        ak.to_numpy(ak.fill_none(lead_y, np.nan)).astype(float),
        ak.to_numpy(has).astype(bool),
    )


def bin_mask(pt: np.ndarray, y: np.ndarray, kin: KinBin) -> np.ndarray:
    abs_y = np.abs(y)
    return (
        (pt >= kin.pt_low)
        & (pt < kin.pt_high)
        & (abs_y >= kin.abs_y_low)
        & (abs_y < kin.abs_y_high)
    )


def process_categories(process_id: np.ndarray, selected: np.ndarray) -> tuple[int, int, int]:
    ids = process_id[selected].astype(int)
    direct = int(np.isin(ids, list(DIRECT_IDS)).sum())
    resolved = int(np.isin(ids, list(RESOLVED_IDS)).sum())
    other = int(len(ids) - direct - resolved)
    return direct, resolved, other


def build_audits() -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]], dict[str, object]]:
    data_entries, data_branches = tree_branches(DATA_ROOT)
    sample_rows: list[dict[str, object]] = []
    sample_bin_counts: dict[str, list[int]] = {}
    all_pt: list[np.ndarray] = []
    all_y: list[np.ndarray] = []
    all_process: list[np.ndarray] = []
    all_selected: list[np.ndarray] = []
    total_entries = 0
    total_signal_events = 0
    total_analysis_bin_events = 0

    for sample in SAMPLES:
        entries, branches = tree_branches(sample.path)
        total_entries += entries
        tree = uproot.open(sample.path)["Tree"]
        arrays = tree.arrays(READ_BRANCHES, library="ak")
        lead_pt, lead_y, has_signal = leading_signal(arrays, sample.gen_signal_flag)
        process_id = ak.to_numpy(arrays["ProcessID"]).astype(int)
        finite = has_signal & np.isfinite(lead_pt) & np.isfinite(lead_y)
        analysis = finite & (lead_pt >= 2.0) & (lead_pt < 12.0) & (np.abs(lead_y) < 2.0)
        bin_counts = [int(np.sum(analysis & bin_mask(lead_pt, lead_y, kin))) for kin in KIN_BINS]
        sample_bin_counts[sample.name] = bin_counts
        direct, resolved, other = process_categories(process_id, analysis)
        total_signal_events += int(np.sum(finite))
        total_analysis_bin_events += int(np.sum(analysis))
        all_pt.append(lead_pt[finite])
        all_y.append(lead_y[finite])
        all_process.append(process_id)
        all_selected.append(analysis)
        present_explicit = [
            name
            for name in ["Q2", "BjorkenX", "photonEnergy", "WgammaN"]
            if name in branches
        ]
        missing_explicit = [
            name
            for name in ["Q2", "BjorkenX", "photonEnergy", "WgammaN"]
            if name not in branches
        ]
        sample_rows.append(
            {
                "sample": sample.name,
                "beam": sample.beam,
                "prompt_class": sample.prompt_class,
                "source_file": rel(sample.path),
                "source_sha256": sha256(sample.path),
                "tree_entries": entries,
                "branch_count": len(branches),
                "leading_signal_events": int(np.sum(finite)),
                "analysis_bin_events": int(np.sum(analysis)),
                "leading_signal_pt_min_GeV": float(np.nanmin(lead_pt[finite])),
                "leading_signal_pt_max_GeV": float(np.nanmax(lead_pt[finite])),
                "leading_signal_abs_y_max": float(np.nanmax(np.abs(lead_y[finite]))),
                "direct_process_events": direct,
                "resolved_process_events": resolved,
                "other_process_events": other,
                "required_explicit_kinematic_branches_present": ";".join(present_explicit),
                "required_explicit_kinematic_branches_missing": ";".join(missing_explicit),
                "promotion_status": PROMOTION_STATUS,
                "caveat": "Local capped pThat0 D0 kinematics only; no explicit Q2/x/photon-energy theory variables.",
            }
        )

    bin_rows: list[dict[str, object]] = []
    for index, kin in enumerate(KIN_BINS):
        counts = {sample.name: sample_bin_counts[sample.name][index] for sample in SAMPLES}
        bin_rows.append(
            {
                "bin_id": kin.name,
                "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
                "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
                **counts,
                "combined_local_pthat0_events": sum(counts.values()),
                "promotion_status": PROMOTION_STATUS,
            }
        )

    mc_branch_sets = []
    for sample in SAMPLES:
        _, branches = tree_branches(sample.path)
        mc_branch_sets.append(branches)

    branch_rows: list[dict[str, object]] = []
    for group, name, required_for in BRANCH_AUDIT_ROWS:
        mc_present = sum(1 for branches in mc_branch_sets if name in branches)
        data_present = name in data_branches
        available = mc_present == len(SAMPLES)
        explicit_theory = group in {"theory_kinematics", "theory_weights"}
        promotion = (
            "local_d0_proxy_present_not_theory_variable"
            if available and not explicit_theory
            else "missing_required_theory_variable"
        )
        branch_rows.append(
            {
                "variable_group": group,
                "variable_name": name,
                "required_for": required_for,
                "data_present": int(data_present),
                "mc_present_samples": mc_present,
                "mc_required_samples": len(SAMPLES),
                "current_evidence": rel(DATA_ROOT) + "; " + "; ".join(rel(sample.path) for sample in SAMPLES),
                "promotion_status": promotion,
                "blocking_gap": (
                    "Branch exists locally as a D0/proxy variable but does not provide Q2/x/photon-energy theory correlations."
                    if available and not explicit_theory
                    else "Required explicit kinematic-theory variable or final-theory weight is absent from local skims."
                ),
                "next_action": (
                    "Use only as D0 kinematic coverage evidence until accepted theory-side kinematic sidecars exist."
                    if available and not explicit_theory
                    else "Produce accepted generator/theory sidecars with Q2, Bjorken-x, photon energy, W_gamma, FONLL/PDF settings, and EMD correction."
                ),
            }
        )

    all_pt_flat = np.concatenate(all_pt)
    all_y_flat = np.concatenate(all_y)
    process_ids = np.concatenate(all_process)
    selected_masks = np.concatenate(all_selected)
    direct_total, resolved_total, other_total = process_categories(process_ids, selected_masks)
    summary = {
        "accepted_scope_requested": (
            "Local pThat0 D0-kinematic readiness audit for Figures 073-075; "
            "not Q2, Bjorken-x, photon-energy, FONLL, EMD, or data/theory result."
        ),
        "sample_audit_rows": len(sample_rows),
        "branch_audit_rows": len(branch_rows),
        "bin_coverage_rows": len(bin_rows),
        "mc_sample_rows": len(SAMPLES),
        "local_mc_tree_entries": total_entries,
        "data_tree_entries": data_entries,
        "local_leading_signal_events": total_signal_events,
        "local_analysis_bin_events": total_analysis_bin_events,
        "local_direct_process_events_in_analysis_bins": direct_total,
        "local_resolved_process_events_in_analysis_bins": resolved_total,
        "local_other_process_events_in_analysis_bins": other_total,
        "explicit_theory_kinematic_variables_present": 0,
        "explicit_theory_kinematic_variables_required": 4,
        "theory_weight_variables_present": 0,
        "theory_weight_variables_required": 3,
        "leading_signal_pt_min_GeV": float(np.nanmin(all_pt_flat)),
        "leading_signal_pt_max_GeV": float(np.nanmax(all_pt_flat)),
        "leading_signal_y_min": float(np.nanmin(all_y_flat)),
        "leading_signal_y_max": float(np.nanmax(all_y_flat)),
        "promotion_status": PROMOTION_STATUS,
        "outputs": {
            "sample_audit_csv": rel(SAMPLE_AUDIT_CSV),
            "branch_audit_csv": rel(BRANCH_AUDIT_CSV),
            "bin_coverage_csv": rel(BIN_COVERAGE_CSV),
            "summary_json": rel(SUMMARY_JSON),
            "dashboard_png": rel(PLOT_PNG),
        },
        "remaining_blockers": [
            "Explicit Q2, Bjorken-x, photon-energy, and W_gamma variables are absent from local skims.",
            "No accepted FONLL/PDF/scale sidecar or frozen prediction table is available.",
            "No EMD no-breakup correction sidecar is available.",
            "Final corrected data rows now exist, but no frozen theory prediction table exists to fill the data/theory ratio slots.",
            "Local pThat0 skims are capped, candidate-filtered, unstitched, and unreweighted.",
        ],
    }
    return sample_rows, branch_rows, bin_rows, summary


def build_dashboard(
    sample_rows: list[dict[str, object]],
    branch_rows: list[dict[str, object]],
    bin_rows: list[dict[str, object]],
    summary: dict[str, object],
) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
    fig.suptitle("Figures 073-075 Kinematic/Theory Readiness", fontsize=17, fontweight="bold")

    ax = axes[0, 0]
    sample_labels = [
        row["sample"].replace("mc_", "").replace("_pthat0", "").replace("_", "\n")
        for row in sample_rows
    ]
    analysis_counts = [int(row["analysis_bin_events"]) for row in sample_rows]
    ax.bar(sample_labels, analysis_counts, color=["#4f8a8b", "#6b5aa6", "#4f8a8b", "#6b5aa6"])
    ax.set_title("Local pThat0 generated-D0 coverage")
    ax.set_ylabel("leading signal D0 events in 2 < pT < 12, |y| < 2")
    ax.tick_params(axis="x", labelsize=8)
    ax.grid(True, axis="y", alpha=0.25)
    for i, value in enumerate(analysis_counts):
        ax.text(i, value * 1.01, f"{value}", ha="center", va="bottom", fontsize=8)

    ax = axes[0, 1]
    labels = [row["bin_id"].replace("_", "\n") for row in bin_rows]
    values = [int(row["combined_local_pthat0_events"]) for row in bin_rows]
    ax.bar(labels, values, color="#3b7f5a")
    ax.set_title("Analysis-bin D0 kinematic proxy")
    ax.set_ylabel("combined local pThat0 events")
    ax.tick_params(axis="x", labelsize=8)
    ax.grid(True, axis="y", alpha=0.25)

    ax = axes[1, 0]
    groups = ["D0 reco", "D0 truth", "process ID", "Q2/x/k/W", "theory weights"]
    present = [
        sum(1 for row in branch_rows if row["variable_group"] == "d0_reco_proxy" and row["mc_present_samples"] == 4),
        sum(1 for row in branch_rows if row["variable_group"] == "d0_truth_proxy" and row["mc_present_samples"] == 4),
        sum(1 for row in branch_rows if row["variable_group"] == "generator_process" and row["mc_present_samples"] == 4),
        sum(1 for row in branch_rows if row["variable_group"] == "theory_kinematics" and row["mc_present_samples"] == 4),
        sum(1 for row in branch_rows if row["variable_group"] == "theory_weights" and row["mc_present_samples"] == 4),
    ]
    required = [2, 2, 1, 4, 3]
    x = np.arange(len(groups))
    ax.bar(x, required, color="#d8d8d8", label="required")
    ax.bar(x, present, color="#c35d5d", label="present")
    ax.set_xticks(x)
    ax.set_xticklabels(groups, rotation=25, ha="right")
    ax.set_title("Branch readiness for Figs. 073-075")
    ax.set_ylabel("variables")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(fontsize=8)
    for i, (p, r) in enumerate(zip(present, required)):
        ax.text(i, r + 0.08, f"{p}/{r}", ha="center", fontsize=8)

    ax = axes[1, 1]
    blocker_labels = ["Q2", "Bjorken x", "photon energy", "FONLL/PDF", "EMD theory"]
    ax.bar(blocker_labels, [0, 0, 0, 0, 0], color="#c35d5d")
    ax.set_ylim(0, 1)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["blocked", "ready"])
    ax.set_title("Promotion state")
    ax.tick_params(axis="x", labelrotation=25)
    for i in range(len(blocker_labels)):
        ax.text(i, 0.08, "blocked", ha="center", va="bottom", fontsize=9, color="#222222")

    fig.text(
        0.02,
        0.02,
        (
            f"{summary['local_analysis_bin_events']} local pThat0 generated-D0 proxy events. "
            "Explicit Q2, Bjorken-x, photon-energy, theory weights, and theory-side EMD correction remain absent; final data are promoted separately."
        ),
        fontsize=9,
        color="#222222",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(PLOT_PNG, dpi=180, facecolor="white", edgecolor="white", transparent=False)
    plt.close(fig)
    with Image.open(PLOT_PNG) as image:
        image.convert("RGB").save(PLOT_PNG)


def main() -> None:
    sample_rows, branch_rows, bin_rows, summary = build_audits()
    write_csv(SAMPLE_AUDIT_CSV, SAMPLE_COLUMNS, sample_rows)
    write_csv(BRANCH_AUDIT_CSV, BRANCH_COLUMNS, branch_rows)
    write_csv(BIN_COVERAGE_CSV, BIN_COLUMNS, bin_rows)
    build_dashboard(sample_rows, branch_rows, bin_rows, summary)
    with SUMMARY_JSON.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
