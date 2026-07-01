#!/usr/bin/env python3
"""Build the source-AN Fig. 63 theory-side EMD no-breakup table.

The source AN prints numeric no-breakup probabilities in Fig. 63. This script
transcribes those printed values into a machine-readable grid and maps them onto
the final 18 analysis bins. It is source-AN-derived theory-side EMD evidence, not
an independent Starlight/photon-flux recalculation.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
for vendor in (WORKDIR / "vendor" / "python_site", WORKDIR / "vendor" / "python"):
    if vendor.exists():
        sys.path.insert(0, str(vendor))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_058_064"
SOURCE_PDF = WORKDIR / "D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf"
SOURCE_TEXT = WORKDIR / "D0_analysis_note_extracted.txt"
SOURCE_RENDER = WORKDIR / "tmp" / "pdfs" / "source_theory" / "source_an_fig64_page-70.png"
FINAL_CROSS_SECTIONS = NOTE_DIR / "final_cross_sections.csv"

GRID_CSV = NOTE_DIR / "theory_emd_no_breakup_source_fig63_grid.csv"
FINAL_BIN_CSV = NOTE_DIR / "theory_emd_no_breakup_probability_final_bin_map.csv"
NOTE_TABLE_CSV = NOTE_DIR / "theory_emd_no_breakup_probability_note_table.csv"
SUMMARY_JSON = NOTE_DIR / "theory_emd_no_breakup_probability_summary.json"
DASHBOARD_PNG = PLOT_DIR / "theory_emd_no_breakup_source_fig63_dashboard.png"

GRID_COLUMNS = [
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "no_breakup_probability",
    "source",
    "source_page_label",
    "source_figure",
    "extraction_method",
    "promotion_status",
]

FINAL_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "theory_emd_no_breakup_probability",
    "source_grid_cells",
    "mapping_policy",
    "promotion_status",
    "caveat",
]

NOTE_COLUMNS = [
    "topology",
    "bins",
    "exact_source_cell_bins",
    "averaged_source_cell_bins",
    "probability_range",
    "status",
]

PROMOTION_STATUS = "source_an_fig63_theory_emd_no_breakup_probability_promoted"
LOW_PT_AVERAGE_POLICY = "unweighted_average_of_source_fig63_yneg1_0_and_y0_pos1_cells"

# Source AN Fig. 63 values, read from the printed heatmap in the source PDF.
FIG63_GRID = [
    (2.0, 5.0, -2.0, -1.0, 0.767447),
    (2.0, 5.0, -1.0, 0.0, 0.712159),
    (2.0, 5.0, 0.0, 1.0, 0.642572),
    (2.0, 5.0, 1.0, 2.0, 0.540725),
    (5.0, 8.0, -2.0, -1.0, 0.687048),
    (5.0, 8.0, -1.0, 0.0, 0.659940),
    (5.0, 8.0, 0.0, 1.0, 0.574808),
    (5.0, 8.0, 1.0, 2.0, 0.487518),
    (8.0, 12.0, -2.0, -1.0, 0.686800),
    (8.0, 12.0, -1.0, 0.0, 0.596705),
    (8.0, 12.0, 0.0, 1.0, 0.482234),
    (8.0, 12.0, 1.0, 2.0, 0.397074),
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


def as_float(row: dict[str, str], key: str) -> float:
    return float(row[key])


def grid_key(pt_min: float, pt_max: float, y_min: float, y_max: float) -> tuple[float, float, float, float]:
    return (pt_min, pt_max, y_min, y_max)


def build_grid_rows() -> list[dict[str, Any]]:
    return [
        {
            "pt_min_GeV": pt_min,
            "pt_max_GeV": pt_max,
            "y_min": y_min,
            "y_max": y_max,
            "no_breakup_probability": prob,
            "source": rel(SOURCE_PDF),
            "source_page_label": "67",
            "source_figure": "Figure 63",
            "extraction_method": "manual_transcription_from_printed_source_an_heatmap_values",
            "promotion_status": PROMOTION_STATUS,
        }
        for pt_min, pt_max, y_min, y_max, prob in FIG63_GRID
    ]


def probability_for_final_bin(row: dict[str, str], grid: dict[tuple[float, float, float, float], float]) -> tuple[float, str, str]:
    pt_min = as_float(row, "pt_min_GeV")
    pt_max = as_float(row, "pt_max_GeV")
    y_min = as_float(row, "y_min")
    y_max = as_float(row, "y_max")
    exact = grid.get(grid_key(pt_min, pt_max, y_min, y_max))
    if exact is not None:
        return exact, f"pt{pt_min:g}_{pt_max:g}_y{y_min:g}_{y_max:g}", "exact_source_fig63_cell"

    if pt_min == 2.0 and pt_max == 5.0 and y_min == -1.0 and y_max == 1.0:
        cells = [
            grid_key(2.0, 5.0, -1.0, 0.0),
            grid_key(2.0, 5.0, 0.0, 1.0),
        ]
        values = [grid[cell] for cell in cells]
        return (
            sum(values) / len(values),
            "pt2_5_y-1_0;pt2_5_y0_1",
            LOW_PT_AVERAGE_POLICY,
        )

    return math.nan, "", "blocked_no_matching_source_fig63_cell"


def build_final_rows(grid_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grid = {
        grid_key(
            float(row["pt_min_GeV"]),
            float(row["pt_max_GeV"]),
            float(row["y_min"]),
            float(row["y_max"]),
        ): float(row["no_breakup_probability"])
        for row in grid_rows
    }
    out: list[dict[str, Any]] = []
    for row in read_csv(FINAL_CROSS_SECTIONS):
        prob, cells, policy = probability_for_final_bin(row, grid)
        caveat = (
            "Source-AN Fig. 63 value mapped directly to this final bin."
            if policy == "exact_source_fig63_cell"
            else "The final 2<pT<5, -1<y<1 bin is wider than the source heatmap cells; an unweighted average is recorded."
            if policy == LOW_PT_AVERAGE_POLICY
            else "No matching source heatmap cell."
        )
        out.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_min_GeV": row["pt_min_GeV"],
                "pt_max_GeV": row["pt_max_GeV"],
                "y_min": row["y_min"],
                "y_max": row["y_max"],
                "theory_emd_no_breakup_probability": "" if math.isnan(prob) else f"{prob:.9g}",
                "source_grid_cells": cells,
                "mapping_policy": policy,
                "promotion_status": PROMOTION_STATUS if not math.isnan(prob) else "blocked_no_source_cell",
                "caveat": caveat,
            }
        )
    return out


def build_note_rows(final_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for topology in ["Xn0n", "0nXn"]:
        rows = [row for row in final_rows if row["topology"] == topology]
        values = [float(row["theory_emd_no_breakup_probability"]) for row in rows if row["theory_emd_no_breakup_probability"] != ""]
        out.append(
            {
                "topology": topology,
                "bins": len(rows),
                "exact_source_cell_bins": sum(row["mapping_policy"] == "exact_source_fig63_cell" for row in rows),
                "averaged_source_cell_bins": sum(row["mapping_policy"] == LOW_PT_AVERAGE_POLICY for row in rows),
                "probability_range": f"{min(values):.3f}-{max(values):.3f}" if values else "",
                "status": PROMOTION_STATUS,
            }
        )
    return out


def make_dashboard(grid_rows: list[dict[str, Any]], final_rows: list[dict[str, Any]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    pt_bins = [(2.0, 5.0), (5.0, 8.0), (8.0, 12.0)]
    y_bins = [(-2.0, -1.0), (-1.0, 0.0), (0.0, 1.0), (1.0, 2.0)]
    grid_map = {
        grid_key(row["pt_min_GeV"], row["pt_max_GeV"], row["y_min"], row["y_max"]): row["no_breakup_probability"]
        for row in grid_rows
    }
    matrix = np.asarray(
        [
            [grid_map[grid_key(pt_min, pt_max, y_min, y_max)] for pt_min, pt_max in pt_bins]
            for y_min, y_max in y_bins
        ],
        dtype=float,
    )

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.4), gridspec_kw={"width_ratios": [1.0, 1.15]})
    fig.patch.set_facecolor("white")

    ax = axes[0]
    im = ax.imshow(matrix, vmin=0.38, vmax=0.78, cmap="viridis", aspect="auto")
    ax.set_xticks(range(len(pt_bins)), [f"{lo:g}-{hi:g}" for lo, hi in pt_bins])
    ax.set_yticks(range(len(y_bins)), [f"{lo:g}..{hi:g}" for lo, hi in y_bins])
    ax.set_xlabel(r"$p_T$ [GeV]")
    ax.set_ylabel(r"$D^0$ rapidity")
    ax.set_title("Source AN Fig. 63 no-breakup grid")
    for iy in range(matrix.shape[0]):
        for ix in range(matrix.shape[1]):
            ax.text(ix, iy, f"{matrix[iy, ix]:.3f}", ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="probability")

    ax = axes[1]
    ordered_bins = []
    for row in final_rows:
        key = (
            row["pt_min_GeV"],
            row["pt_max_GeV"],
            row["y_min"],
            row["y_max"],
        )
        if key not in ordered_bins:
            ordered_bins.append(key)
    topology_rows = []
    for topology in ["Xn0n", "0nXn"]:
        selected = [row for row in final_rows if row["topology"] == topology]
        by_key = {
            (row["pt_min_GeV"], row["pt_max_GeV"], row["y_min"], row["y_max"]): float(row["theory_emd_no_breakup_probability"])
            for row in selected
        }
        topology_rows.append([by_key[key] for key in ordered_bins])
    final_matrix = np.asarray(topology_rows, dtype=float)
    im2 = ax.imshow(final_matrix, vmin=0.38, vmax=0.78, cmap="viridis", aspect="auto")
    labels = [
        f"{pt_min.replace('.0', '')}-{pt_max.replace('.0', '')}\n{y_min.replace('.0', '')}..{y_max.replace('.0', '')}"
        for pt_min, pt_max, y_min, y_max in ordered_bins
    ]
    ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right", fontsize=8)
    ax.set_yticks([0, 1], ["Xn0n", "0nXn"])
    ax.set_title("Mapped onto 18 final bins")
    for iy in range(final_matrix.shape[0]):
        for ix in range(final_matrix.shape[1]):
            ax.text(ix, iy, f"{final_matrix[iy, ix]:.3f}", ha="center", va="center", color="white", fontsize=8, fontweight="bold")
    fig.colorbar(im2, ax=ax, fraction=0.046, pad=0.04, label="mapped probability")
    ax.text(
        0.01,
        -0.34,
        "Low-pT |y|<1 final bins use an unweighted average of two source y cells.",
        transform=ax.transAxes,
        fontsize=8.5,
        va="top",
    )

    fig.suptitle("Theory-Side EMD No-Breakup Probability from Source AN Fig. 63", fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(DASHBOARD_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    Image.open(DASHBOARD_PNG).convert("RGB").save(DASHBOARD_PNG)


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    grid_rows = build_grid_rows()
    final_rows = build_final_rows(grid_rows)
    note_rows = build_note_rows(final_rows)
    write_csv(GRID_CSV, GRID_COLUMNS, grid_rows)
    write_csv(FINAL_BIN_CSV, FINAL_COLUMNS, final_rows)
    write_csv(NOTE_TABLE_CSV, NOTE_COLUMNS, note_rows)
    make_dashboard(grid_rows, final_rows)

    values = [float(row["theory_emd_no_breakup_probability"]) for row in final_rows if row["theory_emd_no_breakup_probability"] != ""]
    exact = sum(row["mapping_policy"] == "exact_source_fig63_cell" for row in final_rows)
    averaged = sum(row["mapping_policy"] == LOW_PT_AVERAGE_POLICY for row in final_rows)
    summary = {
        "status": "source_an_fig63_theory_emd_no_breakup_probability_table_written",
        "promotion_status": PROMOTION_STATUS,
        "source_scope": "Source-AN Fig. 63 printed no-breakup probabilities; not an independent Starlight/photon-flux recalculation.",
        "source_pdf": rel(SOURCE_PDF),
        "source_pdf_sha256": sha256(SOURCE_PDF),
        "source_text": rel(SOURCE_TEXT),
        "source_text_sha256": sha256(SOURCE_TEXT),
        "source_render": rel(SOURCE_RENDER) if SOURCE_RENDER.exists() else "",
        "source_render_sha256": sha256(SOURCE_RENDER) if SOURCE_RENDER.exists() else "",
        "source_figure": "Figure 63",
        "source_page_label": "67",
        "source_grid_rows": len(grid_rows),
        "final_bin_rows": len(final_rows),
        "final_bin_rows_with_probability": len(values),
        "exact_source_cell_bins": exact,
        "averaged_source_cell_bins": averaged,
        "probability_min": min(values) if values else None,
        "probability_max": max(values) if values else None,
        "low_pt_average_policy": LOW_PT_AVERAGE_POLICY,
        "outputs": {
            "grid_csv": rel(GRID_CSV),
            "grid_csv_sha256": sha256(GRID_CSV),
            "final_bin_csv": rel(FINAL_BIN_CSV),
            "final_bin_csv_sha256": sha256(FINAL_BIN_CSV),
            "note_table_csv": rel(NOTE_TABLE_CSV),
            "note_table_csv_sha256": sha256(NOTE_TABLE_CSV),
            "dashboard_png": rel(DASHBOARD_PNG),
            "dashboard_png_sha256": sha256(DASHBOARD_PNG),
            "summary_json": rel(SUMMARY_JSON),
        },
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
