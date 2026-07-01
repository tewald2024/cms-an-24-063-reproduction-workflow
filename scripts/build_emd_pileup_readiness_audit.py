#!/usr/bin/env python3
"""Build an EMD pileup correction readiness sidecar.

This sidecar records the contracted f_EMDPU nominal and variation values in the exact
18-bin correction-stack shape. It is intentionally not a final local EMD derivation:
the values come from the contract/normalization constants, and the event-level EMD
pileup estimate, no-breakup theory table, and systematic propagation remain blocked.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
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

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


DERIVED = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15" / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_053_055"
NORMALIZATION_CONSTANTS = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "normalization_constants.csv"
)
FINAL_SCAFFOLD = WORKDIR / "output" / "analysis_note" / "final_correction_stack_scaffold.csv"
FINAL_NORMALIZATION_AUDIT = WORKDIR / "output" / "analysis_note" / "final_normalization_audit.csv"
FINAL_SYSTEMATIC_SOURCE = WORKDIR / "output" / "analysis_note" / "final_systematic_source_scaffold.csv"
FINAL_THEORY_COMPONENT = WORKDIR / "output" / "analysis_note" / "final_theory_component_scaffold.csv"

BIN_SUMMARY_CSV = DERIVED / "emd_pileup_correction_readiness_bin_summary.csv"
SUMMARY_JSON = DERIVED / "emd_pileup_correction_readiness_summary.json"
PLOT_PNG = PLOT_DIR / "emd_pileup_correction_readiness_dashboard.png"

PROMOTION_STATUS = "contract_variation_sidecar_not_final_emd_derivation"
BIN_STATUS = "contract_value_available_not_final"

BIN_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "nominal_f_EMDPU",
    "variation_f_EMDPU",
    "nominal_cross_section_multiplier",
    "variation_cross_section_multiplier",
    "contract_relative_efficiency_variation",
    "relative_cross_section_shift_if_variation",
    "promotion_status",
    "blocking_gap",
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
            writer.writerow({key: format_value(row.get(key, "")) for key in columns})


def format_value(value: object) -> object:
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        return f"{value:.10g}"
    return value


def constants_by_key() -> dict[str, dict[str, str]]:
    return {row["key"]: row for row in read_csv(NORMALIZATION_CONSTANTS)}


def trigger_family(row: dict[str, str]) -> str:
    pt_min = float(row["pt_min_GeV"])
    pt_max = float(row["pt_max_GeV"])
    if pt_min == 2.0 and pt_max == 5.0:
        return "low_pT_2_5"
    if pt_min >= 5.0 and pt_max <= 12.0:
        return "high_pT_5_12"
    return "unmapped"


def pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):.0f}-{float(row['pt_max_GeV']):.0f}"


def y_range(row: dict[str, str]) -> str:
    return f"[{float(row['y_min']):.0f},{float(row['y_max']):.0f}]"


def make_rows() -> tuple[list[dict[str, object]], dict[str, float]]:
    constants = constants_by_key()
    nominal = float(constants["emd_pileup_efficiency_nominal"]["value"])
    variation = float(constants["emd_pileup_efficiency_variation"]["value"])
    rel_eff_variation = abs(nominal - variation) / nominal
    nominal_multiplier = 1.0 / nominal
    variation_multiplier = 1.0 / variation
    rel_xsec_shift = variation_multiplier / nominal_multiplier - 1.0

    rows: list[dict[str, object]] = []
    for scaffold in read_csv(FINAL_SCAFFOLD):
        rows.append(
            {
                "bin_id": scaffold["bin_id"],
                "topology": scaffold["topology"],
                "photon_direction_label": scaffold["photon_direction_label"],
                "pt_range_GeV": pt_range(scaffold),
                "y_range": y_range(scaffold),
                "trigger_family": trigger_family(scaffold),
                "nominal_f_EMDPU": nominal,
                "variation_f_EMDPU": variation,
                "nominal_cross_section_multiplier": nominal_multiplier,
                "variation_cross_section_multiplier": variation_multiplier,
                "contract_relative_efficiency_variation": rel_eff_variation,
                "relative_cross_section_shift_if_variation": rel_xsec_shift,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Contract values are mapped to final bins, but the local event-level "
                    "EMD pileup derivation, no-breakup theory correction, and systematic "
                    "propagation are still missing."
                ),
            }
        )

    summary_numbers = {
        "nominal_f_EMDPU": nominal,
        "variation_f_EMDPU": variation,
        "contract_relative_efficiency_variation": rel_eff_variation,
        "nominal_cross_section_multiplier": nominal_multiplier,
        "variation_cross_section_multiplier": variation_multiplier,
        "relative_cross_section_shift_if_variation": rel_xsec_shift,
    }
    return rows, summary_numbers


def make_plot(rows: list[dict[str, object]], numbers: dict[str, float]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(13.5, 8.2), constrained_layout=True)
    gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 1.05, 1.25], height_ratios=[1.0, 1.0])
    fig.suptitle("EMD Pileup Correction Readiness", fontsize=17, fontweight="bold")

    ax = fig.add_subplot(gs[0, 0])
    x = np.arange(2)
    eff_values = [numbers["nominal_f_EMDPU"], numbers["variation_f_EMDPU"]]
    mult_values = [
        numbers["nominal_cross_section_multiplier"],
        numbers["variation_cross_section_multiplier"],
    ]
    width = 0.35
    ax.bar(x - width / 2, eff_values, width=width, label="f_EMDPU", color="#3B7A75")
    ax.bar(x + width / 2, mult_values, width=width, label="1/f_EMDPU", color="#C85D54")
    ax.set_xticks(x, ["nominal", "variation"])
    ax.set_ylim(0.85, 1.15)
    ax.set_title("Contract values and correction multipliers")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, fontsize=8)
    for xpos, value in zip(x - width / 2, eff_values):
        ax.text(xpos, value + 0.008, f"{value:.2f}", ha="center", fontsize=8)
    for xpos, value in zip(x + width / 2, mult_values):
        ax.text(xpos, value + 0.008, f"{value:.4f}", ha="center", fontsize=8)

    ax = fig.add_subplot(gs[0, 1])
    counts = {
        "Xn0n": sum(1 for row in rows if row["topology"] == "Xn0n"),
        "0nXn": sum(1 for row in rows if row["topology"] == "0nXn"),
        "low pT": sum(1 for row in rows if row["trigger_family"] == "low_pT_2_5"),
        "high pT": sum(1 for row in rows if row["trigger_family"] == "high_pT_5_12"),
    }
    ax.bar(counts.keys(), counts.values(), color=["#5073A8", "#7F5DA8", "#D8B340", "#5C9A72"])
    ax.set_ylim(0, max(counts.values()) + 2)
    ax.set_ylabel("final-bin rows")
    ax.set_title("18-bin correction-stack coverage")
    ax.grid(axis="y", alpha=0.25)
    for idx, value in enumerate(counts.values()):
        ax.text(idx, value + 0.25, str(value), ha="center", fontsize=9)

    ax = fig.add_subplot(gs[0, 2])
    status_labels = ["contract f", "18-bin map", "local EMD derivation", "systematic prop.", "theory no-breakup"]
    status_values = np.array([[1, 1, 0, 0, 0]])
    cmap = plt.matplotlib.colors.ListedColormap(["#C85D54", "#5C9A72"])
    ax.imshow(status_values, aspect="auto", cmap=cmap, vmin=0, vmax=1)
    ax.set_xticks(np.arange(len(status_labels)), status_labels, rotation=25, ha="right")
    ax.set_yticks([0], ["readiness gate"])
    ax.set_title("Promotion gate state")
    for col, val in enumerate(status_values[0]):
        ax.text(col, 0, "present" if val else "blocked", ha="center", va="center", fontsize=8, color="white")

    ax = fig.add_subplot(gs[1, 0:2])
    ordered = rows
    labels = [
        f"{row['photon_direction_label']} {row['pt_range_GeV']} {row['y_range']}"
        for row in ordered
    ]
    values = np.array([float(row["relative_cross_section_shift_if_variation"]) for row in ordered]) * 100.0
    colors = ["#5073A8" if row["topology"] == "Xn0n" else "#7F5DA8" for row in ordered]
    ypos = np.arange(len(values))
    ax.barh(ypos, values, color=colors)
    ax.set_yticks(ypos, labels, fontsize=7)
    ax.invert_yaxis()
    ax.set_xlabel("relative shift [%]")
    ax.set_title("Cross-section shift if f_EMDPU=0.92 is used instead of 0.96")
    ax.grid(axis="y", alpha=0.25)
    ax.set_xlim(0, max(values) * 1.25)
    ax.text(
        0.98,
        0.06,
        f"uniform contract-side shift: {numbers['relative_cross_section_shift_if_variation'] * 100:.2f}%",
        transform=ax.transAxes,
        ha="right",
        fontsize=9,
        bbox={"facecolor": "white", "edgecolor": "#D8DEE8", "alpha": 0.9},
    )

    ax = fig.add_subplot(gs[1, 2])
    ax.axis("off")
    lines = [
        "Readiness only, not final correction",
        "",
        f"Bin rows: {len(rows)}",
        f"Nominal f_EMDPU: {numbers['nominal_f_EMDPU']:.2f}",
        f"Variation f_EMDPU: {numbers['variation_f_EMDPU']:.2f}",
        f"Contract rel. efficiency variation: {numbers['contract_relative_efficiency_variation'] * 100:.2f}%",
        "",
        "Still missing:",
        "- event-level EMD pileup derivation",
        "- no-breakup theory table",
        "- bin-by-bin systematic propagation",
        "- reviewer promotion into final stack",
    ]
    ax.text(0.0, 1.0, "\n".join(lines), va="top", family="monospace", fontsize=9)

    fig.savefig(PLOT_PNG, dpi=180)
    plt.close(fig)
    with Image.open(PLOT_PNG) as image:
        image.save(PLOT_PNG, optimize=True)


def main() -> None:
    rows, numbers = make_rows()
    write_csv(BIN_SUMMARY_CSV, BIN_COLUMNS, rows)
    make_plot(rows, numbers)

    topology_counts = {
        topology: sum(1 for row in rows if row["topology"] == topology)
        for topology in sorted({str(row["topology"]) for row in rows})
    }
    trigger_counts = {
        trigger: sum(1 for row in rows if row["trigger_family"] == trigger)
        for trigger in sorted({str(row["trigger_family"]) for row in rows})
    }
    summary = {
        "accepted_scope_requested": (
            "Contract-side EMD pileup correction readiness sidecar in the final 18-bin "
            "shape; not a final local EMD derivation or no-breakup theory correction."
        ),
        "bin_summary_csv": rel(BIN_SUMMARY_CSV),
        "plot_png": rel(PLOT_PNG),
        "bin_rows": len(rows),
        "topology_counts": topology_counts,
        "trigger_family_counts": trigger_counts,
        "blocked_final_derivation_rows": len(rows),
        "promotion_status": PROMOTION_STATUS,
        "nominal_f_EMDPU": numbers["nominal_f_EMDPU"],
        "variation_f_EMDPU": numbers["variation_f_EMDPU"],
        "contract_relative_efficiency_variation": numbers["contract_relative_efficiency_variation"],
        "nominal_cross_section_multiplier": numbers["nominal_cross_section_multiplier"],
        "variation_cross_section_multiplier": numbers["variation_cross_section_multiplier"],
        "relative_cross_section_shift_if_variation": numbers[
            "relative_cross_section_shift_if_variation"
        ],
        "source_normalization_constants": rel(NORMALIZATION_CONSTANTS),
        "source_normalization_constants_sha256": sha256(NORMALIZATION_CONSTANTS),
        "source_final_scaffold": rel(FINAL_SCAFFOLD),
        "source_final_scaffold_sha256": sha256(FINAL_SCAFFOLD),
        "source_final_normalization_audit": rel(FINAL_NORMALIZATION_AUDIT),
        "source_final_normalization_audit_sha256": sha256(FINAL_NORMALIZATION_AUDIT),
        "source_final_systematic_source_scaffold": rel(FINAL_SYSTEMATIC_SOURCE),
        "source_final_systematic_source_scaffold_sha256": sha256(FINAL_SYSTEMATIC_SOURCE),
        "source_final_theory_component_scaffold": rel(FINAL_THEORY_COMPONENT),
        "source_final_theory_component_scaffold_sha256": sha256(FINAL_THEORY_COMPONENT),
        "remaining_blockers": [
            "local event-level EMD pileup derivation",
            "bin-by-bin EMD pileup systematic propagation",
            "EMD no-breakup probability table for theory comparisons",
            "reviewer promotion into the final correction stack",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
