#!/usr/bin/env python3
"""Build a local Figure 005 trigger-map readiness and occupancy audit.

This is deliberately not a trigger-efficiency correction. The local reduced skims contain
trigger bits and D0-candidate kinematics, but they do not contain the event-level leading
high-purity-track pt/eta objects or L1 Jet8 emulation state required for the real
Figure 005 trigger-efficiency map.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import awkward as ak
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import uproot


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_005"
SKIM_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "produced_skims"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"

DATA_ROOT = SKIM_DIR / "data_merged_d0_candidate_events.root"
EMPTYBX_ROOT = SKIM_DIR / "emptybx_control_event_slim.root"
ZEROBIAS_ROOT = SKIM_DIR / "zerobias_control_event_slim.root"
MISSING_INPUTS = PLOT_DIR / "figure_005_missing_inputs.md"
CORRECTION_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
REFOREST_BRANCH_AUDIT = DERIVED_DIR / "figure070_072_reforest_zdc_l1_schema_branch_audit.csv"
SEED_LEADING_TRACK_SUMMARY = DERIVED_DIR / "figure005_seed_leading_track_diagnostic_summary.json"

OUT_READINESS = NOTE_DIR / "figure005_trigger_map_readiness_audit.csv"
OUT_OCCUPANCY = NOTE_DIR / "figure005_trigger_bit_occupancy_by_bin.csv"
OUT_SUMMARY = NOTE_DIR / "figure005_trigger_map_readiness_summary.json"
OUT_PLOT = PLOT_DIR / "figure005_trigger_map_readiness_dashboard.png"

MASS_LOW = 1.70
MASS_HIGH = 2.00
HF_PLUS_GAP_GEV = 9.2
HF_MINUS_GAP_GEV = 8.6

READINESS_COLUMNS = [
    "requirement_group",
    "requirement",
    "current_evidence",
    "evidence_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

OCCUPANCY_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_range_GeV",
    "y_range",
    "candidate_rows_in_bin",
    "selected_candidates_without_trigger_requirement",
    "selected_unique_events_without_trigger_requirement",
    "zdc_or_candidates",
    "zdc_or_unique_events",
    "xorjet8_candidates",
    "xorjet8_unique_events",
    "xorjet8_given_zdcor_candidate_fraction",
    "xorjet8_given_zdcor_event_fraction",
    "promotion_status",
    "caveat",
]


@dataclass(frozen=True)
class FinalBin:
    topology: str
    photon_direction_label: str
    bin_id: str
    pt_min: float
    pt_max: float
    y_min: float
    y_max: float

    @property
    def pt_range(self) -> str:
        return f"{self.pt_min:g}-{self.pt_max:g}"

    @property
    def y_range(self) -> str:
        return f"{self.y_min:g},{self.y_max:g}"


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


def read_json_optional(path: Path) -> dict[str, object] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text())


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def root_branches(path: Path) -> set[str]:
    tree = uproot.open(path)["Tree"]
    return set(tree.keys())


def reforest_has_required(group: str) -> bool:
    if not REFOREST_BRANCH_AUDIT.exists():
        return False
    rows = read_csv(REFOREST_BRANCH_AUDIT)
    group_rows = [row for row in rows if row["audit_group"] == group]
    return bool(group_rows) and all(row["present_in_schema"] == "1" for row in group_rows)


def build_readiness_rows() -> list[dict[str, str]]:
    data_branches = root_branches(DATA_ROOT)
    emptybx_branches = root_branches(EMPTYBX_ROOT)
    zerobias_branches = root_branches(ZEROBIAS_ROOT)

    has_trigger_bits = {"isL1ZDCOr", "isL1ZDCXORJet8"}.issubset(data_branches)
    has_d0_bins = {"Dpt", "Dy", "Dmass", "DpassCutNominal"}.issubset(data_branches)
    has_event_selection = {
        "selectedVtxFilter",
        "ClusterCompatibilityFilter",
        "cscTightHalo2015Filter",
        "nVtx",
        "ZDCgammaN",
        "ZDCNgamma",
        "HFEMaxPlus",
        "HFEMaxMinus",
    }.issubset(data_branches)
    has_control_bits = {"isL1ZDCOr", "isL1ZDCXORJet8"}.issubset(emptybx_branches) and {
        "isL1ZDCOr",
        "isL1ZDCXORJet8",
    }.issubset(zerobias_branches)

    seed_track_summary = read_json_optional(SEED_LEADING_TRACK_SUMMARY)
    has_seed_track_values = False
    seed_track_evidence = (
        f"{rel(DATA_ROOT)} has nTrackInAcceptanceHP and D daughter track pt/eta, "
        "not event-level leading HP track pt/eta"
    )
    if seed_track_summary is not None:
        seed_events = int(seed_track_summary.get("seed_events", 0))
        leading_track_values = int(seed_track_summary.get("leading_track_values", 0))
        source_selected = int(seed_track_summary.get("source_selected_seed_values", 0))
        if seed_events > 0 and leading_track_values == seed_events == source_selected:
            has_seed_track_values = True
            event_csv = str(seed_track_summary.get("event_diagnostic_csv", ""))
            d0_rows = int(seed_track_summary.get("d0_range_bin_summary_rows", 0))
            seed_track_evidence = (
                f"{event_csv} records {leading_track_values}/{seed_events} selected-seed "
                f"leading HP-track pt/eta values; {d0_rows} D0-range seed grouping row"
            )

    return [
        {
            "requirement_group": "denominator",
            "requirement": "ZDCOR denominator trigger bit in selected data sample",
            "current_evidence": f"{rel(DATA_ROOT)} contains isL1ZDCOr; control skims contain the same bit",
            "evidence_status": "present_local_bit_only" if has_trigger_bits and has_control_bits else "missing",
            "promotion_status": "diagnostic_only_not_final_denominator",
            "blocking_gap": "No run/lumi/prescale-qualified ZDCOR denominator table is promoted.",
            "next_action": "Build the accepted denominator sample with run/lumi masks, prescales, and event selection.",
        },
        {
            "requirement_group": "numerator",
            "requirement": "L1 Jet8 numerator or emulated numerator decision",
            "current_evidence": f"{rel(DATA_ROOT)} contains recorded isL1ZDCXORJet8, but no emulated Jet8 decision",
            "evidence_status": "partial_recorded_bit_only" if has_trigger_bits else "missing",
            "promotion_status": "blocked_missing_l1_emulation",
            "blocking_gap": "Recorded trigger occupancy is circular for an efficiency map without an independent denominator/emulation.",
            "next_action": "Provide the emulated L1 Jet8 numerator or accepted trigger-object sidecar.",
        },
        {
            "requirement_group": "leading_track",
            "requirement": "Event-level leading high-purity-track pt",
            "current_evidence": seed_track_evidence,
            "evidence_status": (
                "partial_selected_seed_sidecar" if has_seed_track_values else "missing_required_object"
            ),
            "promotion_status": (
                "blocked_selected_seed_only_not_denominator_leading_track_pt"
                if has_seed_track_values
                else "blocked_missing_leading_track_pt"
            ),
            "blocking_gap": (
                "Selected D0 seed events are covered, but no accepted ZDCOR denominator-level "
                "leading-track pt map is promoted."
                if has_seed_track_values
                else "D daughter tracks are not an unbiased substitute for the event-leading HP track."
            ),
            "next_action": (
                "Extract denominator-level leading HP-track pt/eta over the accepted ZDCOR sample "
                "and attach independent/emulated Jet8 numerator."
            ),
        },
        {
            "requirement_group": "leading_track",
            "requirement": "Event-level leading high-purity-track eta",
            "current_evidence": seed_track_evidence,
            "evidence_status": (
                "partial_selected_seed_sidecar" if has_seed_track_values else "missing_required_object"
            ),
            "promotion_status": (
                "blocked_selected_seed_only_not_denominator_leading_track_eta"
                if has_seed_track_values
                else "blocked_missing_leading_track_eta"
            ),
            "blocking_gap": (
                "Selected D0 seed events are covered, but no accepted ZDCOR denominator-level "
                "leading-track eta map is promoted."
                if has_seed_track_values
                else "No event-level leading-track eta map can be formed from the local reduced skim."
            ),
            "next_action": (
                "Extract denominator-level leading HP-track pt/eta over the accepted ZDCOR sample "
                "and attach independent/emulated Jet8 numerator."
            ),
        },
        {
            "requirement_group": "d0_binning",
            "requirement": "D0 pt/y binning and candidate mass/topology state",
            "current_evidence": f"{rel(DATA_ROOT)} contains Dpt, Dy, Dmass, DpassCutNominal, ZDC/HF gap flags",
            "evidence_status": "present_local_diagnostic" if has_d0_bins and has_event_selection else "missing",
            "promotion_status": "diagnostic_only_candidate_occupancy",
            "blocking_gap": "This supports occupancy checks but not trigger weights.",
            "next_action": "Use only as a diagnostic until the leading-track efficiency map exists.",
        },
        {
            "requirement_group": "hlt_l1_schema",
            "requirement": "HLT/L1 path and prescale branches in ReForest schema",
            "current_evidence": f"{rel(REFOREST_BRANCH_AUDIT)} records HLT path, HLT prescale, L1 ZDC, and L1 prescale branch availability",
            "evidence_status": "schema_present" if reforest_has_required("hlt_path") and reforest_has_required("hlt_prescale") else "missing",
            "promotion_status": "schema_only_not_event_values",
            "blocking_gap": "Event-level HLT/L1 values and prescales are not extracted into a final trigger table.",
            "next_action": "Run the approved event-level extraction over the accepted trigger-denominator sample.",
        },
        {
            "requirement_group": "control_samples",
            "requirement": "ZeroBias/EmptyBX trigger-bit controls",
            "current_evidence": f"{rel(EMPTYBX_ROOT)} and {rel(ZEROBIAS_ROOT)} contain trigger bits but no D0 candidates or leading HP-track list",
            "evidence_status": "partial_control_bits_only" if has_control_bits else "missing",
            "promotion_status": "diagnostic_only_control_bits",
            "blocking_gap": "Control skims cannot form the D0-binned trigger correction without leading-track objects and D0 bin weights.",
            "next_action": "Use controls only for trigger-bit sanity checks unless the missing objects are added.",
        },
        {
            "requirement_group": "final_map",
            "requirement": "D0-binned trigger efficiency/correction table",
            "current_evidence": rel(MISSING_INPUTS),
            "evidence_status": "missing_final_product",
            "promotion_status": "blocked_missing_final_correction",
            "blocking_gap": "No accepted leading-track map, per-bin weights, prescale, or HFET scale exists.",
            "next_action": "Produce the final Figure 005 map and D0-binned correction only after the upstream inputs are accepted.",
        },
    ]


def final_bins() -> list[FinalBin]:
    bins: list[FinalBin] = []
    for row in read_csv(CORRECTION_STACK):
        bins.append(
            FinalBin(
                topology=row["topology"],
                photon_direction_label=row["photon_direction_label"],
                bin_id=row["bin_id"],
                pt_min=float(row["pt_min_GeV"]),
                pt_max=float(row["pt_max_GeV"]),
                y_min=float(row["y_min"]),
                y_max=float(row["y_max"]),
            )
        )
    return bins


def flatten_candidate_arrays() -> dict[str, np.ndarray]:
    branches = [
        "Run",
        "Event",
        "selectedVtxFilter",
        "ClusterCompatibilityFilter",
        "cscTightHalo2015Filter",
        "nVtx",
        "isL1ZDCOr",
        "isL1ZDCXORJet8",
        "ZDCgammaN",
        "ZDCNgamma",
        "HFEMaxPlus",
        "HFEMaxMinus",
        "Dpt",
        "Dy",
        "Dmass",
        "DpassCutNominal",
    ]
    arrays = uproot.open(f"{DATA_ROOT}:Tree").arrays(branches, library="ak")
    jagged_ref = arrays["Dpt"]
    flat: dict[str, np.ndarray] = {}
    for branch in branches:
        values = arrays[branch]
        if branch.startswith("D"):
            flat[branch] = ak.to_numpy(ak.flatten(values))
        else:
            broadcast = ak.broadcast_arrays(values, jagged_ref)[0]
            flat[branch] = ak.to_numpy(ak.flatten(broadcast))
    return flat


def unique_events(run: np.ndarray, event: np.ndarray, mask: np.ndarray) -> int:
    if not np.any(mask):
        return 0
    return len({(int(r), int(e)) for r, e in zip(run[mask], event[mask], strict=False)})


def safe_fraction(num: int, den: int) -> str:
    if den <= 0:
        return ""
    return f"{num / den:.6g}"


def topology_mask(data: dict[str, np.ndarray], bin_def: FinalBin) -> np.ndarray:
    if bin_def.photon_direction_label == "gammaN":
        return (data["ZDCgammaN"].astype(bool)) & (data["HFEMaxPlus"] < HF_PLUS_GAP_GEV)
    return (data["ZDCNgamma"].astype(bool)) & (data["HFEMaxMinus"] < HF_MINUS_GAP_GEV)


def build_occupancy_rows(bins: list[FinalBin]) -> list[dict[str, object]]:
    data = flatten_candidate_arrays()
    event_selection = (
        data["selectedVtxFilter"].astype(bool)
        & data["ClusterCompatibilityFilter"].astype(bool)
        & data["cscTightHalo2015Filter"].astype(bool)
        & (data["nVtx"] <= 3)
    )
    mass_and_topology = (
        (data["Dmass"] >= MASS_LOW)
        & (data["Dmass"] <= MASS_HIGH)
        & data["DpassCutNominal"].astype(bool)
    )
    rows: list[dict[str, object]] = []
    for bin_def in bins:
        kin = (
            (data["Dpt"] >= bin_def.pt_min)
            & (data["Dpt"] < bin_def.pt_max)
            & (data["Dy"] >= bin_def.y_min)
            & (data["Dy"] < bin_def.y_max)
        )
        in_bin = kin
        selected_no_trigger = kin & event_selection & topology_mask(data, bin_def) & mass_and_topology
        zdc_or = selected_no_trigger & data["isL1ZDCOr"].astype(bool)
        xorjet8 = zdc_or & data["isL1ZDCXORJet8"].astype(bool)
        rows.append(
            {
                "topology": bin_def.topology,
                "photon_direction_label": bin_def.photon_direction_label,
                "bin_id": bin_def.bin_id,
                "pt_range_GeV": bin_def.pt_range,
                "y_range": bin_def.y_range,
                "candidate_rows_in_bin": int(np.count_nonzero(in_bin)),
                "selected_candidates_without_trigger_requirement": int(
                    np.count_nonzero(selected_no_trigger)
                ),
                "selected_unique_events_without_trigger_requirement": unique_events(
                    data["Run"], data["Event"], selected_no_trigger
                ),
                "zdc_or_candidates": int(np.count_nonzero(zdc_or)),
                "zdc_or_unique_events": unique_events(data["Run"], data["Event"], zdc_or),
                "xorjet8_candidates": int(np.count_nonzero(xorjet8)),
                "xorjet8_unique_events": unique_events(data["Run"], data["Event"], xorjet8),
                "xorjet8_given_zdcor_candidate_fraction": safe_fraction(
                    int(np.count_nonzero(xorjet8)), int(np.count_nonzero(zdc_or))
                ),
                "xorjet8_given_zdcor_event_fraction": safe_fraction(
                    unique_events(data["Run"], data["Event"], xorjet8),
                    unique_events(data["Run"], data["Event"], zdc_or),
                ),
                "promotion_status": "diagnostic_only_trigger_bit_occupancy_not_efficiency",
                "caveat": (
                    "Uses recorded trigger bits and selected D0 candidates in the local reduced skim; "
                    "not an unbiased ZDCOR denominator, L1 Jet8 emulation, or final correction."
                ),
            }
        )
    return rows


def make_dashboard(readiness_rows: list[dict[str, object]], occupancy_rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.titlesize": 11,
            "axes.labelsize": 9,
            "xtick.labelsize": 7,
            "ytick.labelsize": 8,
            "figure.facecolor": "white",
        }
    )
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.5))
    fig.suptitle("Figure 005 Trigger-Map Readiness Audit", fontsize=15, fontweight="bold")

    status_order = [
        "present_local_bit_only",
        "present_local_diagnostic",
        "schema_present",
        "partial_selected_seed_sidecar",
        "partial_recorded_bit_only",
        "partial_control_bits_only",
        "missing_required_object",
        "missing_final_product",
    ]
    status_counts: dict[str, int] = {}
    for row in readiness_rows:
        status_counts[str(row["evidence_status"])] = status_counts.get(str(row["evidence_status"]), 0) + 1
    labels = [status for status in status_order if status in status_counts]
    values = [status_counts[label] for label in labels]
    colors = [
        "#4f8f6b" if "present" in label or "schema" in label else "#d6a33a" if "partial" in label else "#c75a5a"
        for label in labels
    ]
    ax = axes[0, 0]
    ax.barh(range(len(labels)), values, color=colors)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels([label.replace("_", " ") for label in labels])
    ax.invert_yaxis()
    ax.set_xlabel("requirement rows")
    ax.set_title("Readiness requirements")
    for idx, value in enumerate(values):
        ax.text(value + 0.04, idx, str(value), va="center", fontsize=8)
    ax.set_xlim(0, max(values + [1]) + 0.8)

    def short_bin_label(row: dict[str, object]) -> str:
        photon = "gN" if row["photon_direction_label"] == "gammaN" else "Ng"
        return f"{photon} {row['pt_range_GeV']}\n[{row['y_range']}]"

    labels = [short_bin_label(row) for row in occupancy_rows]
    selected = np.asarray([int(row["selected_candidates_without_trigger_requirement"]) for row in occupancy_rows])
    zdc = np.asarray([int(row["zdc_or_candidates"]) for row in occupancy_rows])
    xor = np.asarray([int(row["xorjet8_candidates"]) for row in occupancy_rows])
    x = np.arange(len(occupancy_rows))
    ax = axes[0, 1]
    ax.bar(x, selected, width=0.82, color="#d8c27a", label="selected before trigger")
    ax.bar(x, zdc, width=0.58, color="#5c8db8", label="ZDCOR bit")
    ax.bar(x, xor, width=0.34, color="#c75a5a", label="XORJet8 bit")
    ax.set_yscale("symlog", linthresh=1)
    ax.set_ylabel("candidate rows")
    ax.set_title("Recorded trigger-bit occupancy by final bin")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=55, ha="right")
    ax.legend(fontsize=7, loc="upper right")

    fractions = []
    for row in occupancy_rows:
        value = row["xorjet8_given_zdcor_candidate_fraction"]
        fractions.append(float(value) if value != "" else math.nan)
    ax = axes[1, 0]
    bar_colors = ["#8267b7" if row["photon_direction_label"] == "gammaN" else "#4d9992" for row in occupancy_rows]
    ax.bar(x, np.nan_to_num(fractions, nan=0.0), color=bar_colors)
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("XORJet8 / ZDCOR recorded-bit fraction")
    ax.set_title("Diagnostic fraction, not an efficiency")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=55, ha="right")
    for idx, frac in enumerate(fractions):
        if math.isnan(frac):
            ax.text(idx, 0.03, "n/a", ha="center", va="bottom", fontsize=6, rotation=90)

    ax = axes[1, 1]
    ax.axis("off")
    text_lines = [
        "Final Figure 005 remains blocked.",
        "",
        "Local evidence:",
        "- recorded isL1ZDCOr and isL1ZDCXORJet8 bits",
        "- D0 candidate pt/y/mass/topology state",
        "- ReForest schema has HLT/L1/prescale branches",
        "- exact55 selected-seed leading HP-track pt/eta",
        "",
        "Missing for promotion:",
        "- denominator-level leading HP-track pt/eta",
        "- independent/emulated L1 Jet8 numerator",
        "- run/lumi/prescale-qualified ZDCOR denominator",
        "- D0-binned trigger weights and HFET scale",
        "",
        "Dashboard is readiness/occupancy only.",
    ]
    ax.text(0.02, 0.96, "\n".join(text_lines), ha="left", va="top", family="monospace", fontsize=9)

    fig.text(
        0.01,
        0.01,
        "Recorded trigger-bit occupancy is useful QA but is circular for an efficiency map without the missing denominator/emulation objects.",
        fontsize=8,
        color="#4a4a4a",
    )
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(OUT_PLOT, dpi=170)
    plt.close(fig)


def main() -> None:
    readiness_rows = build_readiness_rows()
    occupancy_rows = build_occupancy_rows(final_bins())
    write_csv(OUT_READINESS, READINESS_COLUMNS, readiness_rows)
    write_csv(OUT_OCCUPANCY, OCCUPANCY_COLUMNS, occupancy_rows)
    make_dashboard(readiness_rows, occupancy_rows)
    seed_track_summary = read_json_optional(SEED_LEADING_TRACK_SUMMARY)

    tree = uproot.open(f"{DATA_ROOT}:Tree")
    blocked_rows = [
        row for row in readiness_rows if str(row["promotion_status"]).startswith("blocked")
    ]
    diagnostic_rows = [
        row
        for row in occupancy_rows
        if int(row["selected_candidates_without_trigger_requirement"]) > 0
    ]
    zdc_rows = [row for row in occupancy_rows if int(row["zdc_or_candidates"]) > 0]
    xor_rows = [row for row in occupancy_rows if int(row["xorjet8_candidates"]) > 0]
    summary = {
        "accepted_scope_requested": (
            "Figure 005 trigger-map readiness and recorded-bit occupancy audit; not a final "
            "trigger efficiency, trigger correction, prescale, or HFET scale."
        ),
        "data_root": rel(DATA_ROOT),
        "data_root_sha256": sha256(DATA_ROOT),
        "data_tree_entries": int(tree.num_entries),
        "emptybx_root": rel(EMPTYBX_ROOT),
        "emptybx_root_sha256": sha256(EMPTYBX_ROOT),
        "zerobias_root": rel(ZEROBIAS_ROOT),
        "zerobias_root_sha256": sha256(ZEROBIAS_ROOT),
        "source_missing_inputs": rel(MISSING_INPUTS),
        "source_missing_inputs_sha256": sha256(MISSING_INPUTS),
        "readiness_audit_csv": rel(OUT_READINESS),
        "trigger_bit_occupancy_csv": rel(OUT_OCCUPANCY),
        "dashboard_png": rel(OUT_PLOT),
        "readiness_rows": len(readiness_rows),
        "blocked_requirement_rows": len(blocked_rows),
        "occupancy_rows": len(occupancy_rows),
        "occupancy_rows_with_selected_candidates": len(diagnostic_rows),
        "occupancy_rows_with_zdcor_candidates": len(zdc_rows),
        "occupancy_rows_with_xorjet8_candidates": len(xor_rows),
        "promotion_status": "readiness_and_occupancy_only_no_trigger_efficiency",
        "remaining_blockers": [
            "denominator-level leading high-purity-track pt",
            "denominator-level leading high-purity-track eta",
            "independent or emulated L1 Jet8 numerator",
            "run/lumi/prescale-qualified ZDCOR denominator",
            "D0-binned trigger weights and final HFET scale",
        ],
    }
    if seed_track_summary is not None:
        summary.update(
            {
                "seed_leading_track_summary": rel(SEED_LEADING_TRACK_SUMMARY),
                "seed_leading_track_summary_sha256": sha256(SEED_LEADING_TRACK_SUMMARY),
                "seed_leading_track_event_diagnostic_csv": seed_track_summary.get(
                    "event_diagnostic_csv", ""
                ),
                "seed_leading_track_event_diagnostic_csv_sha256": seed_track_summary.get(
                    "event_diagnostic_csv_sha256", ""
                ),
                "seed_leading_track_bin_summary_csv": seed_track_summary.get("bin_summary_csv", ""),
                "seed_leading_track_bin_summary_csv_sha256": seed_track_summary.get(
                    "bin_summary_csv_sha256", ""
                ),
                "seed_leading_track_seed_events": seed_track_summary.get("seed_events", 0),
                "seed_leading_track_values": seed_track_summary.get("leading_track_values", 0),
                "seed_leading_track_events_pt_ge_5": seed_track_summary.get(
                    "events_leading_pt_ge_5", 0
                ),
                "seed_leading_track_events_pt_ge_8": seed_track_summary.get(
                    "events_leading_pt_ge_8", 0
                ),
                "seed_leading_track_events_pt_ge_12": seed_track_summary.get(
                    "events_leading_pt_ge_12", 0
                ),
                "seed_leading_track_recorded_highpt_hlt_any_fired": seed_track_summary.get(
                    "recorded_highpt_hlt_any_fired", 0
                ),
                "seed_leading_track_recorded_highpt_l1_any_fired": seed_track_summary.get(
                    "recorded_highpt_l1_any_fired", 0
                ),
            }
        )
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
