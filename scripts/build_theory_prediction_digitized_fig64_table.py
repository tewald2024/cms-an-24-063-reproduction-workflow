#!/usr/bin/env python3
"""Digitize source-AN Fig. 64 theory/data ratios into final-bin theory slots.

This is a source-AN plot digitization, not an independent FONLL/CGC run.  The
source figure shows nine reflected/symmetrized bins:

    Xn0n + (y -> -y) 0nXn

For the local 18-bin table, Xn0n bins are mapped directly and 0nXn bins use the
reflected rapidity interval.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
for vendor in (WORKDIR / "vendor" / "python_site", WORKDIR / "vendor" / "python"):
    if vendor.exists():
        sys.path.insert(0, str(vendor))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib"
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


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_058_064"
SOURCE_PDF = WORKDIR / "D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf"
SOURCE_TEXT = WORKDIR / "D0_analysis_note_extracted.txt"
SOURCE_RENDER = WORKDIR / "tmp" / "pdfs" / "source_theory" / "source_an_fig64_page-71.png"
SOURCE_CROP = WORKDIR / "tmp" / "pdfs" / "source_theory" / "figure64_digitization" / "source_an_fig64_crop.png"
FINAL_CROSS_SECTIONS = NOTE_DIR / "final_cross_sections.csv"

SYMMETRIZED_CSV = NOTE_DIR / "theory_prediction_digitized_fig64_symmetrized_bins.csv"
FINAL_MAP_CSV = NOTE_DIR / "theory_prediction_digitized_fig64_final_bin_map.csv"
NOTE_TABLE_CSV = NOTE_DIR / "theory_prediction_digitized_fig64_note_table.csv"
SUMMARY_JSON = NOTE_DIR / "theory_prediction_digitized_fig64_summary.json"
DASHBOARD_PNG = PLOT_DIR / "theory_prediction_digitized_fig64_dashboard.png"

SOURCE_FIGURE = "Figure 64"
SOURCE_PAGE_LABEL = "68"
POLICY = "source_an_fig64_plot_digitization_not_independent_fonll_run"
NOMINAL_MODEL = "GgammaA_FONLL_EPPS21"
MB_TO_NB = 1_000_000.0

SYMMETRIZED_COLUMNS = [
    "source_bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "source_y_min",
    "source_y_max",
    "source_data_mb_per_GeV",
    "source_data_nb_per_GeV",
    "source_data_digitization_unc_nb_per_GeV",
    "model_key",
    "source_ratio_central",
    "source_ratio_low",
    "source_ratio_high",
    "ratio_digitization_unc",
    "theory_central_nb_per_GeV",
    "theory_lower_nb_per_GeV",
    "theory_upper_nb_per_GeV",
    "digitization_status",
    "source_scope",
]

FINAL_MAP_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "source_fig64_y_min",
    "source_fig64_y_max",
    "source_fig64_symmetrized_bin_id",
    "model_key",
    "source_ratio_central",
    "source_ratio_low",
    "source_ratio_high",
    "theory_central_nb_per_GeV",
    "theory_lower_nb_per_GeV",
    "theory_upper_nb_per_GeV",
    "theory_unc_low_nb_per_GeV",
    "theory_unc_high_nb_per_GeV",
    "mapping_policy",
    "digitization_status",
    "caveat",
]

NOTE_TABLE_COLUMNS = [
    "item",
    "value",
    "meaning",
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
        writer.writerows(rows)


def source_bin_id(pt_min: float, pt_max: float, y_min: float, y_max: float) -> str:
    def fmt(value: float) -> str:
        text = str(int(abs(value)))
        if value < 0:
            return f"neg{text}"
        if value > 0:
            return f"pos{text}"
        return "0"

    return f"pt{int(pt_min)}_{int(pt_max)}_y{fmt(y_min)}_{fmt(y_max)}"


def value_or_blank(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return ""
    return f"{value:.12g}"


def crop_source_figure() -> Image.Image:
    if not SOURCE_RENDER.exists():
        raise FileNotFoundError(
            f"Missing rendered source AN page: {SOURCE_RENDER}. Render Fig. 64 page before digitizing."
        )
    SOURCE_CROP.parent.mkdir(parents=True, exist_ok=True)
    image = Image.open(SOURCE_RENDER).convert("RGB")
    crop = image.crop((240, 270, 1390, 775))
    crop.save(SOURCE_CROP)
    return crop


def component_marker_y(mask: np.ndarray, x_center: float, x_window: int = 22, min_component_x: float | None = None) -> float:
    """Return the y centroid of the compact black marker near x_center."""

    x0 = max(0, int(round(x_center - x_window)))
    x1 = min(mask.shape[1] - 1, int(round(x_center + x_window)))
    sub = mask[:, x0 : x1 + 1].copy()
    height, width = sub.shape
    seen = np.zeros_like(sub, dtype=bool)
    candidates: list[tuple[float, float, int, int, int]] = []

    for yy in range(height):
        for xx in range(width):
            if not sub[yy, xx] or seen[yy, xx]:
                continue
            stack = [(yy, xx)]
            seen[yy, xx] = True
            points: list[tuple[int, int]] = []
            while stack:
                cy, cx = stack.pop()
                points.append((cy, cx))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dy == 0 and dx == 0:
                            continue
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < height and 0 <= nx < width and sub[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
            if len(points) < 20:
                continue
            arr = np.asarray(points)
            y_min, x_min = arr.min(axis=0)
            y_max, x_max = arr.max(axis=0)
            comp_width = int(x_max - x_min + 1)
            comp_height = int(y_max - y_min + 1)
            centroid_x = float(arr[:, 1].mean() + x0)
            centroid_y = float(arr[:, 0].mean())
            if min_component_x is not None and centroid_x < min_component_x:
                continue
            distance = abs(centroid_x - x_center)

            compact = 6 <= comp_width <= 18 and 6 <= comp_height <= 20 and 45 <= len(points) <= 150
            merged_low_marker = comp_width <= 70 and comp_height <= 14 and 120 <= len(points) <= 320
            if compact or merged_low_marker:
                candidates.append((distance, centroid_y, len(points), comp_width, comp_height))

    if not candidates:
        raise RuntimeError(f"No marker component found near x={x_center:.1f}")
    candidates.sort(key=lambda item: (item[0], -item[2]))
    return candidates[0][1]


class Digitizer:
    def __init__(self, image: Image.Image):
        self.image = np.asarray(image.convert("RGB"))
        r, g, b = self.image[:, :, 0], self.image[:, :, 1], self.image[:, :, 2]
        self.black = (r < 70) & (g < 70) & (b < 70)
        self.pink_fill = (r > 220) & (g > 150) & (g < 230) & (b > 150) & (b < 230) & (r > g + 20) & (r > b + 20)
        self.red_line = (r > 150) & (g < 140) & (b < 160) & (r > g + 45) & (r > b + 45)
        self.blue_fill = (b > 220) & (r > 150) & (r < 230) & (g > 170) & (g < 240) & (b > r + 20) & (b > g + 5)
        self.blue_line = (b > 140) & (r < 120) & (g < 170) & (b > r + 50) & (b > g + 25)
        self.purple_line = (r > 110) & (r < 180) & (g > 60) & (g < 140) & (b > 170) & (b < 240) & (b > r + 20) & (b > g + 60)

        self.abs_top = 25
        self.abs_bottom = 210
        self.epps_top = 210
        self.epps_bottom = 318
        self.ct18_top = 318
        self.ct18_bottom = 427
        self.ratio_axis_max = 3.5
        self.panels = [
            {
                "pt_min": 2.0,
                "pt_max": 5.0,
                "x_min": 14,
                "x_max": 308,
                "abs_axis_max": 4.0,
                "bins": [(-1.0, 1.0)],
            },
            {
                "pt_min": 5.0,
                "pt_max": 8.0,
                "x_min": 383,
                "x_max": 677,
                "abs_axis_max": 0.35,
                "bins": [(-2.0, -1.0), (-1.0, 0.0), (0.0, 1.0), (1.0, 2.0)],
            },
            {
                "pt_min": 8.0,
                "pt_max": 12.0,
                "x_min": 753,
                "x_max": 1047,
                "abs_axis_max": 0.05,
                "bins": [(-2.0, -1.0), (-1.0, 0.0), (0.0, 1.0), (1.0, 2.0)],
            },
        ]

    def x_pixel(self, panel: dict[str, object], y_value: float) -> float:
        return float(panel["x_min"]) + (y_value + 2.0) / 4.0 * (float(panel["x_max"]) - float(panel["x_min"]))

    def absolute_value_mb(self, panel: dict[str, object], y_pixel: float) -> float:
        return float(panel["abs_axis_max"]) * (self.abs_bottom - y_pixel) / (self.abs_bottom - self.abs_top)

    def ratio_value(self, y_pixel: float, model_key: str) -> float:
        if model_key in {"GgammaA_FONLL_EPPS21", "CGC_reference"}:
            return self.ratio_axis_max * (self.epps_bottom - y_pixel) / (self.epps_bottom - self.epps_top)
        return self.ratio_axis_max * (self.ct18_bottom - y_pixel) / (self.ct18_bottom - self.ct18_top)

    def ratio_pixel_unc(self, model_key: str) -> float:
        if model_key in {"GgammaA_FONLL_EPPS21", "CGC_reference"}:
            return self.ratio_axis_max / (self.epps_bottom - self.epps_top)
        return self.ratio_axis_max / (self.ct18_bottom - self.ct18_top)

    def extract_band(
        self,
        mask: np.ndarray,
        x_a: int,
        x_b: int,
        y_a: int,
        y_b: int,
        model_key: str,
        min_y: int | None = None,
    ) -> tuple[float, float] | None:
        y_idx, _ = np.where(mask[y_a : y_b + 1, x_a : x_b + 1])
        if len(y_idx) == 0:
            return None
        ys = y_idx + y_a
        if min_y is not None:
            ys = ys[ys >= min_y]
        if len(ys) == 0:
            return None
        high = self.ratio_value(float(np.min(ys)), model_key)
        low = self.ratio_value(float(np.max(ys)), model_key)
        return low, high

    def extract_line_peak(
        self,
        mask: np.ndarray,
        x_a: int,
        x_b: int,
        y_a: int,
        y_b: int,
        model_key: str,
        min_y: int | None = None,
    ) -> float | None:
        y_idx, _ = np.where(mask[y_a : y_b + 1, x_a : x_b + 1])
        if len(y_idx) == 0:
            return None
        ys = y_idx + y_a
        if min_y is not None:
            ys = ys[ys >= min_y]
        if len(ys) == 0:
            return None
        counts = Counter(int(y) for y in ys)
        max_count = max(counts.values())
        peak_rows = [row for row, count in counts.items() if count == max_count]
        return self.ratio_value(float(np.median(peak_rows)), model_key)

    def digitize(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for panel in self.panels:
            panel_black = self.black[self.abs_top : self.abs_bottom + 1, int(panel["x_min"]) : int(panel["x_max"]) + 1]
            for y_min, y_max in panel["bins"]:
                x_a = int(round(self.x_pixel(panel, y_min))) + 2
                x_b = int(round(self.x_pixel(panel, y_max))) - 2
                x_center = 0.5 * (self.x_pixel(panel, y_min) + self.x_pixel(panel, y_max))
                min_component_x = 35.0 if y_min <= -2.0 else None
                marker_y_local = component_marker_y(panel_black, x_center - int(panel["x_min"]), min_component_x=min_component_x)
                marker_y = marker_y_local + self.abs_top
                data_mb = self.absolute_value_mb(panel, marker_y)
                source_id = source_bin_id(float(panel["pt_min"]), float(panel["pt_max"]), y_min, y_max)
                is_first_or_legend_overlap = y_min <= -1.0

                extracted = [
                    (
                        "GgammaA_FONLL_EPPS21",
                        self.pink_fill,
                        self.red_line,
                        self.epps_top,
                        self.epps_bottom,
                        250 if is_first_or_legend_overlap else None,
                    ),
                    (
                        "GgammaA_FONLL_CT18",
                        self.blue_fill,
                        self.blue_line,
                        self.ct18_top,
                        self.ct18_bottom,
                        350 if is_first_or_legend_overlap else None,
                    ),
                    (
                        "CGC_reference",
                        None,
                        self.purple_line,
                        self.epps_top,
                        self.epps_bottom,
                        250 if y_min <= -2.0 else None,
                    ),
                ]

                for model_key, fill_mask, line_mask, y_a, y_b, min_y in extracted:
                    if fill_mask is not None:
                        band = self.extract_band(fill_mask, x_a, x_b, y_a, y_b, model_key, min_y=min_y)
                    else:
                        band = None
                    central = self.extract_line_peak(line_mask, x_a, x_b, y_a, y_b, model_key, min_y=min_y)
                    if central is None:
                        raise RuntimeError(f"Could not digitize {model_key} central value for {source_id}")
                    if band is None:
                        ratio_low = None
                        ratio_high = None
                        theory_low = None
                        theory_high = None
                    else:
                        ratio_low, ratio_high = band
                        theory_low = data_mb * MB_TO_NB * ratio_low
                        theory_high = data_mb * MB_TO_NB * ratio_high
                    theory_central = data_mb * MB_TO_NB * central
                    rows.append(
                        {
                            "source_bin_id": source_id,
                            "pt_min_GeV": panel["pt_min"],
                            "pt_max_GeV": panel["pt_max"],
                            "source_y_min": y_min,
                            "source_y_max": y_max,
                            "source_data_mb_per_GeV": data_mb,
                            "source_data_nb_per_GeV": data_mb * MB_TO_NB,
                            "source_data_digitization_unc_nb_per_GeV": float(panel["abs_axis_max"]) / (self.abs_bottom - self.abs_top) * MB_TO_NB,
                            "model_key": model_key,
                            "source_ratio_central": central,
                            "source_ratio_low": ratio_low,
                            "source_ratio_high": ratio_high,
                            "ratio_digitization_unc": self.ratio_pixel_unc(model_key),
                            "theory_central_nb_per_GeV": theory_central,
                            "theory_lower_nb_per_GeV": theory_low,
                            "theory_upper_nb_per_GeV": theory_high,
                            "digitization_status": "ready_source_an_fig64_digitized",
                            "source_scope": "Source AN Fig. 64 plotted theory/data ratios and plotted source data points; not an independent FONLL/CGC run.",
                        }
                    )
        return rows


def final_bin_source_interval(row: dict[str, str]) -> tuple[float, float, str]:
    y_min = float(row["y_min"])
    y_max = float(row["y_max"])
    if row["topology"] == "0nXn":
        return -y_max, -y_min, "source_an_fig64_reflect_0nXn_y_to_match_y_to_minus_y_convention"
    return y_min, y_max, "source_an_fig64_direct_Xn0n_y_mapping"


def build_final_map(sym_rows: list[dict[str, object]]) -> list[dict[str, object]]:
    by_key = {
        (
            float(row["pt_min_GeV"]),
            float(row["pt_max_GeV"]),
            float(row["source_y_min"]),
            float(row["source_y_max"]),
            str(row["model_key"]),
        ): row
        for row in sym_rows
    }
    output: list[dict[str, object]] = []
    for final_row in read_csv(FINAL_CROSS_SECTIONS):
        pt_min = float(final_row["pt_min_GeV"])
        pt_max = float(final_row["pt_max_GeV"])
        source_y_min, source_y_max, mapping_policy = final_bin_source_interval(final_row)
        for model_key in ["GgammaA_FONLL_EPPS21", "GgammaA_FONLL_CT18", "CGC_reference"]:
            source_row = by_key[(pt_min, pt_max, source_y_min, source_y_max, model_key)]
            central = float(source_row["theory_central_nb_per_GeV"])
            lower = source_row["theory_lower_nb_per_GeV"]
            upper = source_row["theory_upper_nb_per_GeV"]
            if lower is None or upper is None:
                unc_low = None
                unc_high = None
            else:
                lower_f = float(lower)
                upper_f = float(upper)
                unc_low = max(0.0, central - lower_f)
                unc_high = max(0.0, upper_f - central)
            output.append(
                {
                    "bin_id": final_row["bin_id"],
                    "topology": final_row["topology"],
                    "photon_direction_label": final_row["photon_direction_label"],
                    "pt_min_GeV": pt_min,
                    "pt_max_GeV": pt_max,
                    "y_min": final_row["y_min"],
                    "y_max": final_row["y_max"],
                    "source_fig64_y_min": source_y_min,
                    "source_fig64_y_max": source_y_max,
                    "source_fig64_symmetrized_bin_id": source_row["source_bin_id"],
                    "model_key": model_key,
                    "source_ratio_central": source_row["source_ratio_central"],
                    "source_ratio_low": value_or_blank(source_row["source_ratio_low"]),
                    "source_ratio_high": value_or_blank(source_row["source_ratio_high"]),
                    "theory_central_nb_per_GeV": source_row["theory_central_nb_per_GeV"],
                    "theory_lower_nb_per_GeV": value_or_blank(lower),
                    "theory_upper_nb_per_GeV": value_or_blank(upper),
                    "theory_unc_low_nb_per_GeV": value_or_blank(unc_low),
                    "theory_unc_high_nb_per_GeV": value_or_blank(unc_high),
                    "mapping_policy": mapping_policy,
                    "digitization_status": "ready_source_an_fig64_digitized_reference",
                    "caveat": "Figure 64 is a reflected/symmetrized source-AN comparison. This row maps that digitized reference prediction onto the local topology bin; it is not an independent FONLL/CGC rerun.",
                }
            )
    return output


def build_note_table(sym_rows: list[dict[str, object]], final_rows: list[dict[str, object]]) -> list[dict[str, object]]:
    models = sorted({row["model_key"] for row in sym_rows})
    final_models = sorted({row["model_key"] for row in final_rows})
    epps_rows = [row for row in final_rows if row["model_key"] == NOMINAL_MODEL]
    central_values = [float(row["theory_central_nb_per_GeV"]) for row in epps_rows]
    return [
        {"item": "Source figure", "value": SOURCE_FIGURE, "meaning": "Final AN comparison plot digitized from source page label 68."},
        {"item": "Reflected source bins", "value": len({row["source_bin_id"] for row in sym_rows}), "meaning": "Nine bins in Xn0n plus y-reflected 0nXn convention."},
        {"item": "Digitized model rows", "value": len(sym_rows), "meaning": f"Models: {', '.join(models)}."},
        {"item": "Final-bin mapped model rows", "value": len(final_rows), "meaning": f"18 final bins times {len(final_models)} digitized source models."},
        {"item": "Nominal filled final bins", "value": len(epps_rows), "meaning": f"{NOMINAL_MODEL} is used as the nominal slot in final_theory_comparison_slots.csv."},
        {
            "item": "Nominal prediction range [nb/GeV]",
            "value": f"{min(central_values):.4g}-{max(central_values):.4g}",
            "meaning": "Range after converting source plotted mb/GeV values to nb/GeV.",
        },
        {"item": "Policy", "value": POLICY, "meaning": "Digitized source-AN reference, not a direct theory recalculation."},
    ]


def make_dashboard(sym_rows: list[dict[str, object]], final_rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    bins = []
    for row in sym_rows:
        sid = str(row["source_bin_id"])
        if sid not in bins:
            bins.append(sid)
    x = np.arange(len(bins))
    color_map = {
        "GgammaA_FONLL_EPPS21": "#c65b55",
        "GgammaA_FONLL_CT18": "#4c78a8",
        "CGC_reference": "#8e63d5",
    }
    label_map = {
        "GgammaA_FONLL_EPPS21": "FONLL+EPPS21",
        "GgammaA_FONLL_CT18": "FONLL+CT18",
        "CGC_reference": "CGC",
    }

    fig = plt.figure(figsize=(13.8, 8.2), facecolor="white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.2, 1.0], width_ratios=[1.35, 1.0], hspace=0.48, wspace=0.32)

    ax_ratio = fig.add_subplot(gs[0, 0])
    for model_key in ["GgammaA_FONLL_EPPS21", "GgammaA_FONLL_CT18", "CGC_reference"]:
        model_rows = [row for row in sym_rows if row["model_key"] == model_key]
        centers = np.asarray([float(row["source_ratio_central"]) for row in model_rows])
        offset = {"GgammaA_FONLL_EPPS21": -0.16, "GgammaA_FONLL_CT18": 0.0, "CGC_reference": 0.16}[model_key]
        low = [row["source_ratio_low"] for row in model_rows]
        high = [row["source_ratio_high"] for row in model_rows]
        if all(value is not None and math.isfinite(float(value)) for value in low + high):
            yerr = np.vstack(
                [
                    centers - np.asarray([float(value) for value in low]),
                    np.asarray([float(value) for value in high]) - centers,
                ]
            )
            ax_ratio.errorbar(x + offset, centers, yerr=yerr, fmt="o", capsize=3, color=color_map[model_key], label=label_map[model_key], markersize=4.6)
        else:
            ax_ratio.plot(x + offset, centers, "o", color=color_map[model_key], label=label_map[model_key], markersize=4.8)
    ax_ratio.axhline(1.0, color="#6b7280", linestyle=":", linewidth=1.0)
    ax_ratio.set_xticks(x, [label.replace("pt", "pt ").replace("_y", "\ny") for label in bins], rotation=45, ha="right", fontsize=8)
    ax_ratio.set_ylabel("digitized theory/data ratio")
    ax_ratio.set_title("Source AN Fig. 64 digitized theory/data ratios")
    ax_ratio.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_ratio.set_axisbelow(True)
    ax_ratio.legend(frameon=False, ncol=3, fontsize=8)

    ax_counts = fig.add_subplot(gs[0, 1])
    labels = ["source bins", "models", "final rows", "nominal slots"]
    counts = [
        len(bins),
        len({row["model_key"] for row in sym_rows}),
        len(final_rows),
        len([row for row in final_rows if row["model_key"] == NOMINAL_MODEL]),
    ]
    ax_counts.bar(np.arange(len(labels)), counts, color=["#4f8f6f", "#d7b84d", "#6aaed6", "#c65b55"])
    ax_counts.set_xticks(np.arange(len(labels)), labels, rotation=25, ha="right")
    ax_counts.set_ylabel("rows / slots")
    ax_counts.set_title("Digitized table coverage")
    ax_counts.grid(axis="y", color="#d8dee6", linewidth=0.6)
    for index, count in enumerate(counts):
        ax_counts.text(index, count + 0.7, str(count), ha="center", fontsize=10)

    ax_nominal = fig.add_subplot(gs[1, 0])
    nominal = [row for row in final_rows if row["model_key"] == NOMINAL_MODEL]
    bin_order: list[tuple[str, str, str]] = []
    for row in nominal:
        key = (str(row["pt_min_GeV"]), str(row["pt_max_GeV"]), f"{row['y_min']}..{row['y_max']}")
        if key not in bin_order:
            bin_order.append(key)
    matrix = np.full((2, len(bin_order)), np.nan)
    topology_index = {"Xn0n": 0, "0nXn": 1}
    for row in nominal:
        key = (str(row["pt_min_GeV"]), str(row["pt_max_GeV"]), f"{row['y_min']}..{row['y_max']}")
        ix = bin_order.index(key)
        iy = topology_index[str(row["topology"])]
        matrix[iy, ix] = math.log10(float(row["theory_central_nb_per_GeV"]))
    im = ax_nominal.imshow(matrix, cmap="magma", aspect="auto")
    ax_nominal.set_title("Nominal digitized EPPS21 theory mapped to 18 final bins")
    ax_nominal.set_xticks(
        np.arange(len(bin_order)),
        [f"{float(pt0):.0f}-{float(pt1):.0f}\n{yr}" for pt0, pt1, yr in bin_order],
        rotation=45,
        ha="right",
        fontsize=8,
    )
    ax_nominal.set_yticks([0, 1], ["Xn0n", "0nXn"])
    for iy in range(matrix.shape[0]):
        for ix in range(matrix.shape[1]):
            text_color = "black" if matrix[iy, ix] > np.nanpercentile(matrix, 72) else "white"
            ax_nominal.text(ix, iy, f"{10 ** matrix[iy, ix]:.2g}", ha="center", va="center", color=text_color, fontsize=8, fontweight="bold")
    fig.colorbar(im, ax=ax_nominal, fraction=0.046, pad=0.04, label=r"$\log_{10}$ nb/GeV")

    ax_text = fig.add_subplot(gs[1, 1])
    ax_text.axis("off")
    ax_text.set_title("Provenance", loc="left")
    ax_text.text(
        0,
        0.95,
        "Source: AN Fig. 64, page label 68.\n"
        "Extraction: plotted data points + theory/data bands.\n"
        "Mapping: Xn0n direct; 0nXn reflected in y.\n"
        "Nominal slot: FONLL+EPPS21.\n"
        "Caveat: digitized reference, not a FONLL/CGC rerun.",
        va="top",
        fontsize=10,
        family="monospace",
    )

    fig.suptitle("Digitized Source-AN Figure 64 Theory Prediction Table", fontsize=15, fontweight="bold")
    fig.savefig(DASHBOARD_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    Image.open(DASHBOARD_PNG).convert("RGB").save(DASHBOARD_PNG)


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    image = crop_source_figure()
    digitizer = Digitizer(image)
    sym_rows = digitizer.digitize()
    final_rows = build_final_map(sym_rows)
    note_rows = build_note_table(sym_rows, final_rows)
    write_csv(SYMMETRIZED_CSV, SYMMETRIZED_COLUMNS, sym_rows)
    write_csv(FINAL_MAP_CSV, FINAL_MAP_COLUMNS, final_rows)
    write_csv(NOTE_TABLE_CSV, NOTE_TABLE_COLUMNS, note_rows)
    make_dashboard(sym_rows, final_rows)

    nominal_rows = [row for row in final_rows if row["model_key"] == NOMINAL_MODEL]
    nominal_values = [float(row["theory_central_nb_per_GeV"]) for row in nominal_rows]
    summary = {
        "status": "source_an_fig64_digitized_theory_prediction_table_written",
        "promotion_status": "source_an_fig64_digitized_reference_promoted_for_current_draft",
        "policy_marker": POLICY,
        "source_figure": SOURCE_FIGURE,
        "source_page_label": SOURCE_PAGE_LABEL,
        "source_pdf": rel(SOURCE_PDF),
        "source_pdf_sha256": sha256(SOURCE_PDF) if SOURCE_PDF.exists() else "",
        "source_text": rel(SOURCE_TEXT),
        "source_text_sha256": sha256(SOURCE_TEXT) if SOURCE_TEXT.exists() else "",
        "source_render": rel(SOURCE_RENDER),
        "source_render_sha256": sha256(SOURCE_RENDER),
        "source_crop": rel(SOURCE_CROP),
        "source_crop_sha256": sha256(SOURCE_CROP),
        "source_scope": "Digitized plotted Fig. 64 data points and theory/data ratios; not an independent FONLL/CGC calculation.",
        "reflected_source_bins": len({row["source_bin_id"] for row in sym_rows}),
        "digitized_model_rows": len(sym_rows),
        "digitized_models": sorted({row["model_key"] for row in sym_rows}),
        "final_bin_model_rows": len(final_rows),
        "nominal_model": NOMINAL_MODEL,
        "nominal_final_bins": len(nominal_rows),
        "nominal_theory_min_nb_per_GeV": min(nominal_values),
        "nominal_theory_max_nb_per_GeV": max(nominal_values),
        "ratio_axis_pixel_uncertainty_ep_epps21_or_cgc": 3.5 / (318 - 210),
        "ratio_axis_pixel_uncertainty_ct18": 3.5 / (427 - 318),
        "outputs": {
            "symmetrized_csv": rel(SYMMETRIZED_CSV),
            "symmetrized_csv_sha256": sha256(SYMMETRIZED_CSV),
            "final_bin_csv": rel(FINAL_MAP_CSV),
            "final_bin_csv_sha256": sha256(FINAL_MAP_CSV),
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
