#!/usr/bin/env python3
"""Build a local data/MC D0 pT/|y| reweighting diagnostic.

This is not the final D0 pT/y reweighting product. It compares selected real-data
candidates in a gammaN-side reduced selection with local BeamA pThat0 truth-signal
candidates. The data side is background contaminated and the MC side is capped,
candidate-filtered, pThat0-only, unstitched, and not trigger-emulated.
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
PLOT_DIR = WORKDIR / "plots" / "figure_037_043"

DATA_ROOT = SKIM_DIR / "data_merged_d0_candidate_events.root"
MC_ROOTS = [
    SKIM_DIR / "mc_prompt_beamA_pthat0_candidate_events.root",
    SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root",
]
RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
SUMMARY_CSV = DERIVED / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.csv"
SUMMARY_JSON = DERIVED / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.json"
PLOT_PNG = PLOT_DIR / "local_pthat0_d0_pt_y_reweighting_diagnostic.png"

MASS_LOW = 1.70
MASS_HIGH = 2.00
PROMOTION_STATUS = "diagnostic_only_data_side_background_contaminated_beamA_pthat0_no_trigger_emulation"


@dataclass(frozen=True)
class KinBin:
    name: str
    pt_low: float
    pt_high: float
    abs_y_low: float
    abs_y_high: float


KIN_BINS = [
    KinBin("pt2_5_absy0_1", 2.0, 5.0, 0.0, 1.0),
    KinBin("pt5_8_absy0_1", 5.0, 8.0, 0.0, 1.0),
    KinBin("pt8_12_absy0_1", 8.0, 12.0, 0.0, 1.0),
    KinBin("pt2_5_absy1_2", 2.0, 5.0, 1.0, 2.0),
    KinBin("pt5_8_absy1_2", 5.0, 8.0, 1.0, 2.0),
    KinBin("pt8_12_absy1_2", 8.0, 12.0, 1.0, 2.0),
]

BRANCHES_DATA = [
    "selectedVtxFilter",
    "nVtx",
    "ClusterCompatibilityFilter",
    "cscTightHalo2015Filter",
    "ZDCgammaN",
    "gapgammaN",
    "isL1ZDCOr",
    "isL1ZDCXORJet8",
    "HFEMaxPlus",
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
]

BRANCHES_MC = BRANCHES_DATA + [
    "DisSignalCalc",
]

COLUMNS = [
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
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


def data_event_mask(arr: dict[str, ak.Array], kin: KinBin) -> ak.Array:
    trigger = arr["isL1ZDCOr"] if kin.pt_low < 5.0 else arr["isL1ZDCXORJet8"]
    return (
        arr["selectedVtxFilter"]
        & (arr["nVtx"] <= 3)
        & arr["ClusterCompatibilityFilter"]
        & arr["cscTightHalo2015Filter"]
        & arr["ZDCgammaN"]
        & arr["gapgammaN"]
        & trigger
        & (arr["HFEMaxPlus"] < 9.2)
    )


def mc_event_mask(arr: dict[str, ak.Array]) -> ak.Array:
    return (
        arr["selectedVtxFilter"]
        & (arr["nVtx"] <= 3)
        & arr["ClusterCompatibilityFilter"]
        & arr["cscTightHalo2015Filter"]
        & arr["ZDCgammaN"]
        & arr["gapgammaN"]
        & (arr["HFEMaxPlus"] < 9.2)
    )


def selected_count(arr: dict[str, ak.Array], kin: KinBin, cuts: dict[str, float]) -> int:
    mask = (
        (arr["Dmass"] >= MASS_LOW)
        & (arr["Dmass"] <= MASS_HIGH)
        & bin_mask(arr["Dpt"], arr["Dy"], kin)
        & topology_mask(arr, cuts)
    )
    return int(ak.sum(mask))


def data_counts(cuts_by_bin: dict[str, dict[str, float]]) -> tuple[list[int], dict[str, object]]:
    tree = uproot.open(f"{DATA_ROOT}:Tree")
    arr = tree.arrays(BRANCHES_DATA, library="ak")
    counts: list[int] = []
    low_trigger_events = 0
    high_trigger_events = 0
    for kin in KIN_BINS:
        event_mask = data_event_mask(arr, kin)
        if kin.pt_low < 5.0:
            low_trigger_events += int(ak.sum(event_mask))
        else:
            high_trigger_events += int(ak.sum(event_mask))
        selected = {key: arr[key][event_mask] for key in arr.fields}
        counts.append(selected_count(selected, kin, cuts_by_bin[kin.name]))
    meta = {
        "source_file": rel(DATA_ROOT),
        "source_sha256": sha256(DATA_ROOT),
        "tree_entries": int(tree.num_entries),
        "low_pt_trigger_selected_events": low_trigger_events,
        "high_pt_trigger_selected_events": high_trigger_events,
    }
    return counts, meta


def mc_counts(cuts_by_bin: dict[str, dict[str, float]]) -> tuple[list[int], list[dict[str, object]]]:
    counts = [0 for _ in KIN_BINS]
    metadata: list[dict[str, object]] = []
    for path in MC_ROOTS:
        tree = uproot.open(f"{path}:Tree")
        arr = tree.arrays(BRANCHES_MC, library="ak")
        event_mask = mc_event_mask(arr)
        selected = {key: arr[key][event_mask] for key in arr.fields}
        sample_counts = []
        for index, kin in enumerate(KIN_BINS):
            base_mask = (
                (selected["Dmass"] >= MASS_LOW)
                & (selected["Dmass"] <= MASS_HIGH)
                & bin_mask(selected["Dpt"], selected["Dy"], kin)
                & topology_mask(selected, cuts_by_bin[kin.name])
                & selected["DisSignalCalc"]
            )
            count = int(ak.sum(base_mask))
            counts[index] += count
            sample_counts.append({"bin_id": kin.name, "mc_signal_candidates": count})
        metadata.append(
            {
                "source_file": rel(path),
                "source_sha256": sha256(path),
                "tree_entries": int(tree.num_entries),
                "selected_events_no_trigger_emulation": int(ak.sum(event_mask)),
                "bin_counts": sample_counts,
            }
        )
    return counts, metadata


def fraction_uncertainty(count: int, total: int) -> float:
    if total <= 0:
        return math.nan
    frac = count / total
    return math.sqrt(max(frac * (1.0 - frac), 0.0) / total)


def ratio_uncertainty(ratio: float, numerator: float, numerator_unc: float, denominator: float, denominator_unc: float) -> float:
    if ratio <= 0.0 or numerator <= 0.0 or denominator <= 0.0:
        return math.nan
    return ratio * math.sqrt((numerator_unc / numerator) ** 2 + (denominator_unc / denominator) ** 2)


def format_value(value: object) -> object:
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        return f"{value:.8g}"
    return value


def build_rows(data: list[int], mc: list[int]) -> list[dict[str, object]]:
    data_total = sum(data)
    mc_total = sum(mc)
    rows: list[dict[str, object]] = []
    for index, kin in enumerate(KIN_BINS):
        data_fraction = data[index] / data_total if data_total > 0 else math.nan
        mc_fraction = mc[index] / mc_total if mc_total > 0 else math.nan
        data_unc = fraction_uncertainty(data[index], data_total)
        mc_unc = fraction_uncertainty(mc[index], mc_total)
        weight = data_fraction / mc_fraction if mc_fraction > 0.0 else math.nan
        weight_unc = ratio_uncertainty(weight, data_fraction, data_unc, mc_fraction, mc_unc)
        rows.append(
            {
                "bin_id": kin.name,
                "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
                "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
                "data_selected_candidates": data[index],
                "mc_signal_candidates": mc[index],
                "data_fraction": data_fraction,
                "data_fraction_stat_uncertainty": data_unc,
                "mc_fraction": mc_fraction,
                "mc_fraction_stat_uncertainty": mc_unc,
                "diagnostic_weight": weight,
                "diagnostic_weight_stat_uncertainty": weight_unc,
                "promotion_status": PROMOTION_STATUS,
            }
        )
    return rows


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


def row_to_matrices(rows: list[dict[str, object]]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    data_fraction = np.full((2, 3), np.nan)
    mc_fraction = np.full((2, 3), np.nan)
    weight = np.full((2, 3), np.nan)
    counts = np.zeros((2, 3, 2), dtype=int)
    for row in rows:
        ix = {"2-5": 0, "5-8": 1, "8-12": 2}[row["pt_range_GeV"]]
        iy = {"0-1": 0, "1-2": 1}[row["abs_y_range"]]
        data_fraction[iy, ix] = float(row["data_fraction"])
        mc_fraction[iy, ix] = float(row["mc_fraction"])
        weight[iy, ix] = float(row["diagnostic_weight"])
        counts[iy, ix, 0] = int(row["data_selected_candidates"])
        counts[iy, ix, 1] = int(row["mc_signal_candidates"])
    return data_fraction, mc_fraction, weight, counts


def make_plot(rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    data_fraction, mc_fraction, weight, counts = row_to_matrices(rows)

    labels = ["2-5\n|y|<1", "5-8\n|y|<1", "8-12\n|y|<1", "2-5\n1<|y|<2", "5-8\n1<|y|<2", "8-12\n1<|y|<2"]
    data_flat = data_fraction.reshape(-1)
    mc_flat = mc_fraction.reshape(-1)
    weights_flat = weight.reshape(-1)
    x = np.arange(len(labels))

    fig = plt.figure(figsize=(13.2, 5.3), facecolor="white")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.35, 1.0, 1.0], wspace=0.48)

    ax_frac = fig.add_subplot(gs[0, 0])
    width = 0.36
    ax_frac.bar(x - width / 2, data_flat, width=width, color="#2f6f9f", label="data candidates")
    ax_frac.bar(x + width / 2, mc_flat, width=width, color="#c8584d", label="BeamA pThat0 signal MC")
    ax_frac.set_title("Normalized selected-candidate shape", fontsize=12)
    ax_frac.set_ylabel("Fraction of six-bin total")
    ax_frac.set_xlabel("D0 pT / |y| bin")
    ax_frac.set_xticks(x)
    ax_frac.set_xticklabels(labels, fontsize=8)
    ax_frac.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_frac.set_axisbelow(True)
    ax_frac.legend(frameon=False, fontsize=9)

    ax_weight = fig.add_subplot(gs[0, 1])
    vmax = max(2.0, float(np.nanmax(weights_flat)) * 1.04)
    im_weight = ax_weight.imshow(weight, vmin=0.0, vmax=vmax, cmap="cividis", aspect="auto")
    ax_weight.set_title("Diagnostic data/MC weight", fontsize=12)
    ax_weight.set_xticks(np.arange(3), ["2-5", "5-8", "8-12"])
    ax_weight.set_yticks(np.arange(2), ["|y|<1", "1<|y|<2"])
    ax_weight.set_xlabel("D0 pT [GeV]")
    for iy in range(2):
        for ix in range(3):
            color = "#111827" if weight[iy, ix] > 0.7 else "white"
            ax_weight.text(ix, iy, f"{weight[iy, ix]:.2f}", ha="center", va="center", fontsize=10, color=color)
    fig.colorbar(im_weight, ax=ax_weight, fraction=0.046, pad=0.05, shrink=0.82)

    ax_counts = fig.add_subplot(gs[0, 2])
    count_ratio = counts[:, :, 0] / np.maximum(counts[:, :, 1], 1)
    log_count_ratio = np.log10(np.maximum(count_ratio, 1.0e-4))
    im_counts = ax_counts.imshow(log_count_ratio, cmap="magma", aspect="auto")
    ax_counts.set_title("Candidate-count ratio", fontsize=12)
    ax_counts.set_xticks(np.arange(3), ["2-5", "5-8", "8-12"])
    ax_counts.set_yticks(np.arange(2), ["|y|<1", "1<|y|<2"])
    ax_counts.tick_params(axis="y", left=False, labelleft=False)
    ax_counts.set_xlabel("D0 pT [GeV]")
    for iy in range(2):
        for ix in range(3):
            label_color = "#111827" if log_count_ratio[iy, ix] > -1.0 else "white"
            ax_counts.text(
                ix,
                iy,
                f"D={compact_count(int(counts[iy, ix, 0]))}\nMC={compact_count(int(counts[iy, ix, 1]))}",
                ha="center",
                va="center",
                fontsize=8,
                color=label_color,
            )
    fig.colorbar(im_counts, ax=ax_counts, fraction=0.046, pad=0.05, shrink=0.82, label="log10(data/MC)")

    fig.suptitle("Local pThat0 D0 pT/|y| Reweighting Diagnostic", fontsize=15, fontweight="bold")
    fig.subplots_adjust(bottom=0.2, top=0.82)
    fig.text(
        0.5,
        0.055,
        "Data uses gammaN-side reduced trigger selection; local BeamA MC is truth-signal pThat0 without trigger emulation. Diagnostic only.",
        ha="center",
        fontsize=9,
        color="#4b5563",
    )
    fig.savefig(PLOT_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    image = Image.open(PLOT_PNG).convert("RGB")
    image.save(PLOT_PNG)


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    cuts_by_bin = recommended_cuts()
    data, data_meta = data_counts(cuts_by_bin)
    mc, mc_meta = mc_counts(cuts_by_bin)
    rows = build_rows(data, mc)
    write_csv(SUMMARY_CSV, rows)
    make_plot(rows)

    finite_weights = [float(row["diagnostic_weight"]) for row in rows if not math.isnan(float(row["diagnostic_weight"]))]
    summary = {
        "accepted_scope_requested": "Local data/MC D0 pT/|y| shape and reweighting diagnostic; not final D0 pT/y reweighting.",
        "summary_csv": rel(SUMMARY_CSV),
        "plot_png": rel(PLOT_PNG),
        "bin_rows": len(rows),
        "data_selected_candidates_total": sum(data),
        "mc_signal_candidates_total": sum(mc),
        "finite_weight_rows": len(finite_weights),
        "diagnostic_weight_min": min(finite_weights) if finite_weights else None,
        "diagnostic_weight_max": max(finite_weights) if finite_weights else None,
        "promotion_status": PROMOTION_STATUS,
        "data_metadata": data_meta,
        "mc_metadata": mc_meta,
        "limitations": [
            "data side uses selected candidates and therefore includes combinatorial/background contributions",
            "MC side uses only local BeamA prompt/nonprompt pThat0 truth-signal candidates",
            "local MC trigger flags are zero, so no trigger emulation is applied to the MC side",
            "MC inputs are capped, candidate-filtered, local-skim only, and unreweighted",
            "not separated into final direct/resolved composition",
            "not propagated into efficiency maps or final cross sections",
        ],
        "remaining_blockers": [
            "final lxplus-validated 2024 Twiki forced-D0 source forest inventory",
            "generated-D0 denominators from the final sources",
            "background-subtracted data signal yields for D0 pT/y shape",
            "trigger-emulated or trigger-corrected MC comparison",
            "reweighting closure and systematic variations",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
