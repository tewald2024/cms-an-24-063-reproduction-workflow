#!/usr/bin/env python3
"""Build a selected-seed leading-track diagnostic for the Figure 005 blocker.

This uses the exact55 ReForest selected-seed event-value sidecar. It does not build a
trigger efficiency or denominator-level map; it only records that the event-level
leading high-purity-track pt/eta object can be read for the selected D0 seed events.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_005"

SEED_KINEMATICS = DERIVED_DIR / "figure017_018_data_d0_event_seed_with_lumi.csv"
EVENT_VALUES = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values.csv"
EVENT_VALUES_SUMMARY = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values_summary.json"

OUT_EVENTS = DERIVED_DIR / "figure005_seed_leading_track_event_diagnostic.csv"
OUT_BINS = DERIVED_DIR / "figure005_seed_leading_track_bin_summary.csv"
OUT_SUMMARY = DERIVED_DIR / "figure005_seed_leading_track_diagnostic_summary.json"
OUT_PLOT = PLOT_DIR / "figure005_seed_leading_track_diagnostic.png"

PROMOTION_STATUS = "selected_seed_leading_track_diagnostic_not_final_trigger_map"

EVENT_COLUMNS = [
    "run",
    "lumi",
    "event",
    "primary_dataset",
    "source_file",
    "d0_pt_min_GeV",
    "d0_pt_max_GeV",
    "d0_y_min",
    "d0_y_max",
    "d0_candidate_count_fig017",
    "d0_candidate_count_fig018",
    "d0_range_bin_label",
    "leading_selected_hp_track_pt_GeV",
    "leading_selected_hp_track_eta",
    "leading_selected_hp_track_pt_region",
    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
    "hlt_zdc1nor_lowpt",
    "hlt_singlejet8_zdc1nxor",
    "hlt_singlejet8_zdc1nasymxor",
    "l1_zdc1n_or_bptxand",
    "l1_zdc1n_xor_hf1_bptxand",
    "l1_zdc1n_asymxor_hf1_bptxand",
    "recorded_highpt_hlt_any",
    "recorded_highpt_l1_any",
    "same_entry_identity_status",
    "promotion_status",
    "caveat",
]

BIN_COLUMNS = [
    "d0_range_bin_label",
    "event_rows",
    "leading_track_values",
    "leading_pt_min_GeV",
    "leading_pt_median_GeV",
    "leading_pt_max_GeV",
    "leading_eta_min",
    "leading_eta_max",
    "events_leading_pt_ge_5",
    "events_leading_pt_ge_8",
    "events_leading_pt_ge_12",
    "hlt_zdc1nor_lowpt_fired",
    "hlt_singlejet8_zdc1nxor_fired",
    "hlt_singlejet8_zdc1nasymxor_fired",
    "recorded_highpt_hlt_any_fired",
    "l1_zdc1n_or_bptxand_fired",
    "l1_zdc1n_xor_hf1_bptxand_fired",
    "l1_zdc1n_asymxor_hf1_bptxand_fired",
    "recorded_highpt_l1_any_fired",
    "promotion_status",
    "caveat",
]


@dataclass(frozen=True)
class KinBin:
    label: str
    pt_low: float
    pt_high: float
    absy_low: float
    absy_high: float


KIN_BINS = [
    KinBin("pt2_5_absy0_1", 2.0, 5.0, 0.0, 1.0),
    KinBin("pt5_8_absy0_1", 5.0, 8.0, 0.0, 1.0),
    KinBin("pt8_12_absy0_1", 8.0, 12.0, 0.0, 1.0),
    KinBin("pt2_5_absy1_2", 2.0, 5.0, 1.0, 2.0),
    KinBin("pt5_8_absy1_2", 5.0, 8.0, 1.0, 2.0),
    KinBin("pt8_12_absy1_2", 8.0, 12.0, 1.0, 2.0),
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


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def fnum(value: str) -> float:
    if value == "":
        return math.nan
    return float(value)


def int_bool(value: str) -> int:
    return 1 if str(value).strip() == "1" else 0


def absy_range(y_min: float, y_max: float) -> tuple[float, float]:
    if y_min <= 0.0 <= y_max:
        return 0.0, max(abs(y_min), abs(y_max))
    return min(abs(y_min), abs(y_max)), max(abs(y_min), abs(y_max))


def classify_d0_range(pt_min: float, pt_max: float, y_min: float, y_max: float) -> str:
    abs_low, abs_high = absy_range(y_min, y_max)
    matches = [
        kin.label
        for kin in KIN_BINS
        if pt_min >= kin.pt_low
        and pt_max < kin.pt_high
        and abs_low >= kin.absy_low
        and abs_high < kin.absy_high
    ]
    if len(matches) == 1:
        return matches[0]
    if pt_min >= 5.0 and pt_max < 12.0 and abs_high < 2.0:
        return "high_pt_multi_or_crossing_final_bins"
    if pt_min >= 2.0 and pt_max < 5.0 and abs_high < 1.0:
        return "low_pt_multi_or_crossing_final_bins"
    return "outside_or_ambiguous_final_bins"


def track_pt_region(pt: float) -> str:
    if math.isnan(pt):
        return "missing"
    if pt < 2.0:
        return "lt2"
    if pt < 5.0:
        return "2_5"
    if pt < 8.0:
        return "5_8"
    if pt < 12.0:
        return "8_12"
    return "ge12"


def make_event_rows() -> list[dict[str, Any]]:
    seed_rows = {
        (row["run"], row["lumi"], row["event"]): row
        for row in read_csv(SEED_KINEMATICS)
    }
    rows: list[dict[str, Any]] = []
    for event_row in read_csv(EVENT_VALUES):
        key = (event_row["run"], event_row["lumi"], event_row["event"])
        if key not in seed_rows:
            continue
        seed = seed_rows[key]
        pt_min = fnum(seed["min_d0_pt"])
        pt_max = fnum(seed["max_d0_pt"])
        y_min = fnum(seed["min_d0_y"])
        y_max = fnum(seed["max_d0_y"])
        leading_pt = fnum(event_row["leading_selected_hp_track_pt_abs_eta_lt_2p4"])
        leading_eta = fnum(event_row["leading_selected_hp_track_eta_abs_eta_lt_2p4"])
        highpt_hlt = int_bool(event_row["hlt_singlejet8_zdc1nxor"]) or int_bool(
            event_row["hlt_singlejet8_zdc1nasymxor"]
        )
        highpt_l1 = int_bool(event_row["l1_zdc1n_xor_hf1_bptxand"]) or int_bool(
            event_row["l1_zdc1n_asymxor_hf1_bptxand"]
        )
        rows.append(
            {
                "run": event_row["run"],
                "lumi": event_row["lumi"],
                "event": event_row["event"],
                "primary_dataset": event_row["primary_dataset"],
                "source_file": event_row["source_file"],
                "d0_pt_min_GeV": f"{pt_min:.6g}",
                "d0_pt_max_GeV": f"{pt_max:.6g}",
                "d0_y_min": f"{y_min:.6g}",
                "d0_y_max": f"{y_max:.6g}",
                "d0_candidate_count_fig017": seed["figure_017_candidate_count"],
                "d0_candidate_count_fig018": seed["figure_018_candidate_count"],
                "d0_range_bin_label": classify_d0_range(pt_min, pt_max, y_min, y_max),
                "leading_selected_hp_track_pt_GeV": f"{leading_pt:.6g}" if not math.isnan(leading_pt) else "",
                "leading_selected_hp_track_eta": f"{leading_eta:.6g}" if not math.isnan(leading_eta) else "",
                "leading_selected_hp_track_pt_region": track_pt_region(leading_pt),
                "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4": event_row[
                    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4"
                ],
                "hlt_zdc1nor_lowpt": event_row["hlt_zdc1nor_lowpt"],
                "hlt_singlejet8_zdc1nxor": event_row["hlt_singlejet8_zdc1nxor"],
                "hlt_singlejet8_zdc1nasymxor": event_row["hlt_singlejet8_zdc1nasymxor"],
                "l1_zdc1n_or_bptxand": event_row["l1_zdc1n_or_bptxand"],
                "l1_zdc1n_xor_hf1_bptxand": event_row["l1_zdc1n_xor_hf1_bptxand"],
                "l1_zdc1n_asymxor_hf1_bptxand": event_row["l1_zdc1n_asymxor_hf1_bptxand"],
                "recorded_highpt_hlt_any": int(highpt_hlt),
                "recorded_highpt_l1_any": int(highpt_l1),
                "same_entry_identity_status": event_row["same_entry_identity_status"],
                "promotion_status": PROMOTION_STATUS,
                "caveat": (
                    "Selected Figure 017/018 seed-event diagnostic only; not an accepted "
                    "ZDCOR denominator or unbiased Figure 005 trigger map."
                ),
            }
        )
    return rows


def finite_values(rows: list[dict[str, Any]], column: str) -> list[float]:
    values = []
    for row in rows:
        text = str(row[column])
        if text:
            values.append(float(text))
    return values


def count_fired(rows: list[dict[str, Any]], column: str) -> int:
    return sum(int_bool(str(row[column])) for row in rows)


def make_bin_rows(event_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in event_rows:
        grouped[str(row["d0_range_bin_label"])].append(row)

    rows: list[dict[str, Any]] = []
    for label in sorted(grouped):
        group = grouped[label]
        pts = finite_values(group, "leading_selected_hp_track_pt_GeV")
        etas = finite_values(group, "leading_selected_hp_track_eta")
        rows.append(
            {
                "d0_range_bin_label": label,
                "event_rows": len(group),
                "leading_track_values": len(pts),
                "leading_pt_min_GeV": f"{min(pts):.6g}" if pts else "",
                "leading_pt_median_GeV": f"{median(pts):.6g}" if pts else "",
                "leading_pt_max_GeV": f"{max(pts):.6g}" if pts else "",
                "leading_eta_min": f"{min(etas):.6g}" if etas else "",
                "leading_eta_max": f"{max(etas):.6g}" if etas else "",
                "events_leading_pt_ge_5": sum(1 for pt in pts if pt >= 5.0),
                "events_leading_pt_ge_8": sum(1 for pt in pts if pt >= 8.0),
                "events_leading_pt_ge_12": sum(1 for pt in pts if pt >= 12.0),
                "hlt_zdc1nor_lowpt_fired": count_fired(group, "hlt_zdc1nor_lowpt"),
                "hlt_singlejet8_zdc1nxor_fired": count_fired(group, "hlt_singlejet8_zdc1nxor"),
                "hlt_singlejet8_zdc1nasymxor_fired": count_fired(group, "hlt_singlejet8_zdc1nasymxor"),
                "recorded_highpt_hlt_any_fired": count_fired(group, "recorded_highpt_hlt_any"),
                "l1_zdc1n_or_bptxand_fired": count_fired(group, "l1_zdc1n_or_bptxand"),
                "l1_zdc1n_xor_hf1_bptxand_fired": count_fired(group, "l1_zdc1n_xor_hf1_bptxand"),
                "l1_zdc1n_asymxor_hf1_bptxand_fired": count_fired(group, "l1_zdc1n_asymxor_hf1_bptxand"),
                "recorded_highpt_l1_any_fired": count_fired(group, "recorded_highpt_l1_any"),
                "promotion_status": PROMOTION_STATUS,
                "caveat": (
                    "Summarizes exact selected seed events only; denominator-level leading-track "
                    "spectra and independent/emulated numerator remain missing."
                ),
            }
        )
    return rows


def make_plot(event_rows: list[dict[str, Any]], bin_rows: list[dict[str, Any]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    pts = [float(row["leading_selected_hp_track_pt_GeV"]) for row in event_rows]
    etas = [float(row["leading_selected_hp_track_eta"]) for row in event_rows]
    hlt_any = [int(row["recorded_highpt_hlt_any"]) for row in event_rows]

    plt.rcParams.update({"font.size": 9, "axes.titlesize": 11, "figure.facecolor": "white"})
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.5))
    fig.suptitle("Figure 005 Selected-Seed Leading-Track Diagnostic", fontsize=14, fontweight="bold")

    ax = axes[0]
    colors = ["#c75a5a" if fired else "#4f8f6b" for fired in hlt_any]
    ax.scatter(etas, pts, c=colors, s=34, alpha=0.85, edgecolor="black", linewidth=0.25)
    ax.axhline(5.0, color="#6c6c6c", linewidth=1, linestyle="--")
    ax.axhline(8.0, color="#6c6c6c", linewidth=1, linestyle=":")
    ax.set_xlabel("leading selected HP-track eta")
    ax.set_ylabel("leading selected HP-track pt [GeV]")
    ax.set_title("Exact55 seed events")
    ax.set_yscale("log")
    ax.grid(alpha=0.25)

    ax = axes[1]
    bins = [0, 2, 5, 8, 12, max(max(pts) + 1, 20)]
    ax.hist(pts, bins=bins, color="#5c8db8", edgecolor="white")
    ax.set_xlabel("leading selected HP-track pt [GeV]")
    ax.set_ylabel("events")
    ax.set_title("Track-threshold coverage")

    ax = axes[2]
    labels = [row["d0_range_bin_label"].replace("_", "\n") for row in bin_rows]
    values = [int(row["event_rows"]) for row in bin_rows]
    highpt = [int(row["recorded_highpt_hlt_any_fired"]) for row in bin_rows]
    x = range(len(labels))
    ax.bar(x, values, color="#d8c27a", label="seed rows")
    ax.bar(x, highpt, color="#c75a5a", width=0.55, label="recorded high-pT HLT")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_ylabel("events")
    ax.set_title("D0-range grouping")
    ax.legend(fontsize=7)

    fig.text(
        0.01,
        0.01,
        "Diagnostic only: selected D0 seed events, not the accepted ZDCOR denominator or final trigger-efficiency map.",
        fontsize=8,
        color="#444444",
    )
    fig.tight_layout(rect=[0, 0.04, 1, 0.92])
    fig.savefig(OUT_PLOT, dpi=170)
    plt.close(fig)


def main() -> None:
    event_rows = make_event_rows()
    if len(event_rows) != 55:
        raise ValueError(f"Expected 55 joined exact seed events, found {len(event_rows)}")
    bin_rows = make_bin_rows(event_rows)

    write_csv(OUT_EVENTS, EVENT_COLUMNS, event_rows)
    write_csv(OUT_BINS, BIN_COLUMNS, bin_rows)
    make_plot(event_rows, bin_rows)

    pts = finite_values(event_rows, "leading_selected_hp_track_pt_GeV")
    etas = finite_values(event_rows, "leading_selected_hp_track_eta")
    source_summary = json.loads(EVENT_VALUES_SUMMARY.read_text())
    summary = {
        "accepted_scope_requested": (
            "Selected-seed event-level leading high-purity-track pt/eta diagnostic for "
            "the Figure 005 trigger-map blocker; not a final trigger efficiency or "
            "denominator-level map."
        ),
        "promotion_status": PROMOTION_STATUS,
        "source_seed_kinematics": rel(SEED_KINEMATICS),
        "source_seed_kinematics_sha256": sha256(SEED_KINEMATICS),
        "source_event_values": rel(EVENT_VALUES),
        "source_event_values_sha256": sha256(EVENT_VALUES),
        "source_event_values_summary": rel(EVENT_VALUES_SUMMARY),
        "source_event_values_summary_sha256": sha256(EVENT_VALUES_SUMMARY),
        "event_diagnostic_csv": rel(OUT_EVENTS),
        "event_diagnostic_csv_sha256": sha256(OUT_EVENTS),
        "bin_summary_csv": rel(OUT_BINS),
        "bin_summary_csv_sha256": sha256(OUT_BINS),
        "dashboard_png": rel(OUT_PLOT),
        "dashboard_png_sha256": sha256(OUT_PLOT),
        "seed_events": len(event_rows),
        "source_selected_seed_values": source_summary["counts"]["leading_selected_hp_track_values"],
        "leading_track_values": len(pts),
        "leading_pt_min_GeV": min(pts),
        "leading_pt_median_GeV": median(pts),
        "leading_pt_max_GeV": max(pts),
        "leading_eta_min": min(etas),
        "leading_eta_max": max(etas),
        "events_leading_pt_ge_5": sum(1 for pt in pts if pt >= 5.0),
        "events_leading_pt_ge_8": sum(1 for pt in pts if pt >= 8.0),
        "events_leading_pt_ge_12": sum(1 for pt in pts if pt >= 12.0),
        "recorded_highpt_hlt_any_fired": count_fired(event_rows, "recorded_highpt_hlt_any"),
        "recorded_highpt_l1_any_fired": count_fired(event_rows, "recorded_highpt_l1_any"),
        "d0_range_bin_summary_rows": len(bin_rows),
        "remaining_blockers": [
            "The 55 events are selected D0 seed events, not an accepted trigger denominator.",
            "No independent or emulated L1 Jet8 numerator is produced.",
            "Run/lumi/prescale-qualified ZDCOR denominator and luminosity audit remain missing.",
            "D0-binned trigger weights and final HFET scale remain missing.",
        ],
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
