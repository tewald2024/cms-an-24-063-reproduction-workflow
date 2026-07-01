#!/usr/bin/env python3
"""Build a per-bin envelope from the local topology raw-yield variation scan.

This is a diagnostic sidecar only. It condenses the local systematic-refit scan
into one row per final correction-stack bin, preserving convergence and
statistics caveats so the result cannot be mistaken for a promoted uncertainty.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
import textwrap
from collections import Counter, OrderedDict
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


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_032_036"

SCAN_CSV = DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_scan.csv"
SCAN_SUMMARY = DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_scan_summary.json"
SCAN_DASHBOARD = PLOT_DIR / "local_d0_skim_topology_raw_yield_systematic_scan.png"

OUT_CSV = DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_envelope.csv"
OUT_SUMMARY = DERIVED_DIR / "local_d0_skim_topology_raw_yield_systematic_envelope_summary.json"
OUT_DASHBOARD = PLOT_DIR / "local_d0_skim_topology_raw_yield_systematic_envelope.png"

PROMOTION_STATUS = "diagnostic_only_local_topology_raw_yield_systematic_envelope_not_final"

CSV_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "nominal_fit_status",
    "nominal_signal_yield",
    "nominal_signal_yield_uncertainty",
    "non_nominal_variations",
    "converged_non_nominal_variations",
    "failed_non_nominal_variations",
    "statistics_limited_variations",
    "stable_variations",
    "large_relative_shift_variations",
    "shift_gt_two_stat_unc_variations",
    "max_abs_delta_yield",
    "max_abs_relative_delta",
    "max_abs_delta_over_nominal_stat_uncertainty",
    "envelope_variation_id",
    "envelope_variation_group",
    "envelope_fit_status",
    "diagnostic_raw_yield_syst_uncertainty",
    "diagnostic_raw_yield_syst_relative",
    "envelope_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def finite_float(value: object) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return math.nan
    return parsed if math.isfinite(parsed) else math.nan


def fmt(value: object, digits: int = 8) -> object:
    parsed = finite_float(value)
    if math.isfinite(parsed):
        return f"{parsed:.{digits}g}"
    return ""


def envelope_status(
    *,
    nominal_fit_status: str,
    failed_non_nominal: int,
    max_abs_delta: float,
    max_abs_relative_delta: float,
    max_abs_delta_over_stat: float,
    statistics_limited: int,
) -> str:
    if nominal_fit_status != "converged":
        return "nominal_fit_not_converged_envelope_diagnostic_only"
    if failed_non_nominal:
        return "incomplete_variation_envelope_not_final"
    if not math.isfinite(max_abs_delta):
        return "no_finite_variation_envelope_not_final"
    if math.isfinite(max_abs_delta_over_stat) and max_abs_delta_over_stat > 2.0:
        return "shift_gt_two_stat_unc_envelope_not_final"
    if math.isfinite(max_abs_relative_delta) and max_abs_relative_delta > 0.50:
        return "large_relative_envelope_not_final"
    if statistics_limited:
        return "statistics_limited_envelope_not_final"
    return "stable_envelope_not_final"


def build_rows(scan_rows: list[dict[str, str]]) -> list[dict[str, object]]:
    grouped: OrderedDict[str, list[dict[str, str]]] = OrderedDict()
    for row in scan_rows:
        grouped.setdefault(row["bin_id"], []).append(row)

    rows: list[dict[str, object]] = []
    for bin_id, bin_rows in grouped.items():
        nominal_rows = [row for row in bin_rows if row["variation_group"] == "nominal_reference"]
        if len(nominal_rows) != 1:
            raise ValueError(f"{bin_id} has {len(nominal_rows)} nominal rows")
        nominal = nominal_rows[0]
        non_nominal = [row for row in bin_rows if row["variation_group"] != "nominal_reference"]
        status_counts = Counter(row["scan_status"] for row in non_nominal)
        failed_non_nominal = sum(row["fit_status"] != "converged" for row in non_nominal)

        envelope_candidates: list[tuple[float, dict[str, str]]] = []
        delta_over_stats: list[float] = []
        for row in non_nominal:
            if row["fit_status"] != "converged":
                continue
            abs_delta = abs(finite_float(row["delta_yield_vs_nominal"]))
            if math.isfinite(abs_delta):
                envelope_candidates.append((abs_delta, row))
            delta_over_stat = abs(finite_float(row["delta_over_nominal_stat_uncertainty"]))
            if math.isfinite(delta_over_stat):
                delta_over_stats.append(delta_over_stat)

        if envelope_candidates:
            max_abs_delta, envelope_row = max(envelope_candidates, key=lambda item: item[0])
            max_abs_relative_delta = finite_float(envelope_row["abs_relative_delta_vs_nominal"])
            envelope_variation_id = envelope_row["variation_id"]
            envelope_variation_group = envelope_row["variation_group"]
            envelope_fit_status = envelope_row["fit_status"]
        else:
            max_abs_delta = math.nan
            max_abs_relative_delta = math.nan
            envelope_variation_id = ""
            envelope_variation_group = ""
            envelope_fit_status = ""

        max_abs_delta_over_stat = max(delta_over_stats) if delta_over_stats else math.nan
        statistics_limited = status_counts["statistics_limited_variation_not_final"]
        status = envelope_status(
            nominal_fit_status=nominal["fit_status"],
            failed_non_nominal=failed_non_nominal,
            max_abs_delta=max_abs_delta,
            max_abs_relative_delta=max_abs_relative_delta,
            max_abs_delta_over_stat=max_abs_delta_over_stat,
            statistics_limited=statistics_limited,
        )

        rows.append(
            {
                "bin_id": bin_id,
                "topology": nominal["topology"],
                "photon_direction_label": nominal["photon_direction_label"],
                "pt_range_GeV": nominal["pt_range_GeV"],
                "y_range": nominal["y_range"],
                "nominal_fit_status": nominal["fit_status"],
                "nominal_signal_yield": nominal["nominal_signal_yield"],
                "nominal_signal_yield_uncertainty": nominal["nominal_signal_yield_uncertainty"],
                "non_nominal_variations": len(non_nominal),
                "converged_non_nominal_variations": len(non_nominal) - failed_non_nominal,
                "failed_non_nominal_variations": failed_non_nominal,
                "statistics_limited_variations": statistics_limited,
                "stable_variations": status_counts["diagnostic_variation_stable_not_final"],
                "large_relative_shift_variations": status_counts["large_relative_shift_not_final"],
                "shift_gt_two_stat_unc_variations": status_counts["shift_gt_two_stat_unc_not_final"],
                "max_abs_delta_yield": fmt(max_abs_delta),
                "max_abs_relative_delta": fmt(max_abs_relative_delta),
                "max_abs_delta_over_nominal_stat_uncertainty": fmt(max_abs_delta_over_stat),
                "envelope_variation_id": envelope_variation_id,
                "envelope_variation_group": envelope_variation_group,
                "envelope_fit_status": envelope_fit_status,
                "diagnostic_raw_yield_syst_uncertainty": fmt(max_abs_delta),
                "diagnostic_raw_yield_syst_relative": fmt(max_abs_relative_delta),
                "envelope_status": status,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Envelope is derived from local D0-skim SciPy/fallback-template variations; "
                    "it is not a promoted raw-yield systematic uncertainty."
                ),
                "next_action": (
                    "Regenerate this envelope from accepted canonical RooFit systematic refits "
                    "with final MC swapped templates and validation artifacts."
                ),
            }
        )
    return rows


def build_summary(scan_summary: dict[str, object], rows: list[dict[str, object]]) -> dict[str, object]:
    rel_values = [finite_float(row["max_abs_relative_delta"]) for row in rows]
    rel_values = [value for value in rel_values if math.isfinite(value)]
    delta_values = [finite_float(row["max_abs_delta_yield"]) for row in rows]
    delta_values = [value for value in delta_values if math.isfinite(value)]
    delta_over_stats = [
        finite_float(row["max_abs_delta_over_nominal_stat_uncertainty"]) for row in rows
    ]
    delta_over_stats = [value for value in delta_over_stats if math.isfinite(value)]
    status_counts = Counter(row["envelope_status"] for row in rows)

    return {
        "accepted_scope_requested": (
            "Per-bin envelope of the local D0-skim topology-binned raw-yield systematic-refit "
            "diagnostic; not a final raw-yield systematic uncertainty table."
        ),
        "csv": rel(OUT_CSV),
        "summary_json": rel(OUT_SUMMARY),
        "dashboard_png": rel(OUT_DASHBOARD),
        "source_scan_csv": rel(SCAN_CSV),
        "source_scan_summary": rel(SCAN_SUMMARY),
        "source_scan_dashboard": rel(SCAN_DASHBOARD),
        "source_scan_csv_sha256": sha256(SCAN_CSV),
        "source_scan_summary_sha256": sha256(SCAN_SUMMARY),
        "source_scan_dashboard_sha256": sha256(SCAN_DASHBOARD),
        "source_scan_variation_rows": scan_summary["variation_rows"],
        "source_scan_converged_variation_rows": scan_summary["converged_variation_rows"],
        "source_scan_failed_variation_rows": scan_summary["failed_variation_rows"],
        "bin_rows": len(rows),
        "bins_with_nominal_converged": sum(row["nominal_fit_status"] == "converged" for row in rows),
        "bins_with_all_non_nominal_variations_converged": sum(
            int(row["failed_non_nominal_variations"]) == 0 for row in rows
        ),
        "bins_with_finite_envelope": len(delta_values),
        "stable_envelope_rows": status_counts["stable_envelope_not_final"],
        "statistics_limited_envelope_rows": status_counts["statistics_limited_envelope_not_final"],
        "large_relative_envelope_rows": status_counts["large_relative_envelope_not_final"],
        "nominal_fit_not_converged_envelope_rows": status_counts[
            "nominal_fit_not_converged_envelope_diagnostic_only"
        ],
        "shift_gt_two_stat_unc_envelope_rows": status_counts[
            "shift_gt_two_stat_unc_envelope_not_final"
        ],
        "max_abs_delta_yield": max(delta_values) if delta_values else None,
        "median_abs_delta_yield": float(np.median(delta_values)) if delta_values else None,
        "max_abs_relative_delta": max(rel_values) if rel_values else None,
        "median_abs_relative_delta": float(np.median(rel_values)) if rel_values else None,
        "max_abs_delta_over_nominal_stat_uncertainty": (
            max(delta_over_stats) if delta_over_stats else None
        ),
        "rows_abs_relative_shift_gt_50pct": sum(value > 0.50 for value in rel_values),
        "rows_shift_gt_nominal_stat_unc": sum(value > 1.0 for value in delta_over_stats),
        "rows_shift_gt_two_nominal_stat_unc": sum(value > 2.0 for value in delta_over_stats),
        "promoted_final_systematic_rows": 0,
        "promotion_status": PROMOTION_STATUS,
        "envelope_status_counts": dict(sorted(status_counts.items())),
        "remaining_blockers": [
            "accepted canonical full forest or final skim for raw-yield extraction",
            "RooFit-compatible saved workspaces and fit snapshots",
            "accepted MC-derived swapped-component templates",
            "approved systematic-refit grid on canonical inputs",
            "reviewer-promoted bin-by-bin raw-yield systematic uncertainty table",
        ],
    }


def make_dashboard(summary: dict[str, object], rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    labels = [str(row["bin_id"]).replace("_", "\n", 2) for row in rows]
    rel_values = [finite_float(row["max_abs_relative_delta"]) for row in rows]
    stat_values = [finite_float(row["max_abs_delta_over_nominal_stat_uncertainty"]) for row in rows]
    color_map = {
        "stable_envelope_not_final": "#347c72",
        "statistics_limited_envelope_not_final": "#c5912b",
        "large_relative_envelope_not_final": "#b94743",
        "nominal_fit_not_converged_envelope_diagnostic_only": "#7d629b",
        "shift_gt_two_stat_unc_envelope_not_final": "#8f2f43",
        "incomplete_variation_envelope_not_final": "#6f6f6f",
        "no_finite_variation_envelope_not_final": "#444444",
    }
    colors = [color_map.get(str(row["envelope_status"]), "#666666") for row in rows]

    fig = plt.figure(figsize=(15, 9), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.45, 1.0])
    ax_rel = fig.add_subplot(gs[:, 0])
    ax_stat = fig.add_subplot(gs[0, 1])
    ax_text = fig.add_subplot(gs[1, 1])

    y = np.arange(len(rows))
    shown_rel = [0.0 if not math.isfinite(value) else value for value in rel_values]
    ax_rel.barh(y, shown_rel, color=colors, edgecolor="#222222", linewidth=0.5)
    ax_rel.set_yticks(y, labels, fontsize=7)
    ax_rel.invert_yaxis()
    ax_rel.set_xlabel("max |yield variation - nominal| / nominal yield")
    ax_rel.set_title("Per-bin diagnostic systematic envelope")
    ax_rel.grid(axis="x", alpha=0.25)
    ax_rel.axvline(0.5, color="#444444", linestyle="--", linewidth=1.0, alpha=0.7)
    for i, value in enumerate(shown_rel):
        ax_rel.text(value + 0.02, i, f"{value:.2f}", va="center", fontsize=7)

    shown_stat = [0.0 if not math.isfinite(value) else value for value in stat_values]
    ax_stat.barh(y, shown_stat, color="#4f7b9f", edgecolor="#222222", linewidth=0.5)
    ax_stat.set_yticks(y, [])
    ax_stat.invert_yaxis()
    ax_stat.set_xlabel("max |delta| / nominal stat unc")
    ax_stat.set_title("Largest variation in stat units")
    ax_stat.grid(axis="x", alpha=0.25)
    ax_stat.axvline(2.0, color="#444444", linestyle="--", linewidth=1.0, alpha=0.7)

    ax_text.axis("off")
    status_lines = [
        f"{key.replace('_', ' ')}: {value}"
        for key, value in summary["envelope_status_counts"].items()
    ]
    text = [
        "Local raw-yield systematic envelope",
        "",
        f"Bins: {summary['bin_rows']}",
        f"Nominal converged: {summary['bins_with_nominal_converged']}",
        f"All non-nominal converged: {summary['bins_with_all_non_nominal_variations_converged']}",
        f"Max relative envelope: {float(summary['max_abs_relative_delta']):.3g}",
        f"Median relative envelope: {float(summary['median_abs_relative_delta']):.3g}",
        f"Rows >50% relative: {summary['rows_abs_relative_shift_gt_50pct']}",
        f"Rows >2 stat shifts: {summary['rows_shift_gt_two_nominal_stat_unc']}",
        "",
        "Status counts:",
        *textwrap.wrap("; ".join(status_lines), width=52),
        "",
        "Diagnostic only:",
        "requires canonical inputs, RooFit workspaces,",
        "final swapped templates, and reviewer promotion.",
    ]
    ax_text.text(0.02, 0.98, "\n".join(text), va="top", ha="left", fontsize=10, family="monospace")
    fig.suptitle("D0 Local-Skim Raw-Yield Systematic Envelope Diagnostic", fontsize=17, fontweight="bold")
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def main() -> None:
    if not SCAN_CSV.exists() or not SCAN_SUMMARY.exists():
        raise FileNotFoundError("Run build_local_d0_skim_topology_raw_yield_systematic_scan.py first")
    scan_rows = read_csv(SCAN_CSV)
    scan_summary = json.loads(SCAN_SUMMARY.read_text())
    rows = build_rows(scan_rows)
    summary = build_summary(scan_summary, rows)
    write_csv(OUT_CSV, rows)
    summary["csv_sha256"] = sha256(OUT_CSV)
    make_dashboard(summary, rows)
    summary["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                key: summary[key]
                for key in [
                    "promotion_status",
                    "bin_rows",
                    "bins_with_nominal_converged",
                    "bins_with_all_non_nominal_variations_converged",
                    "stable_envelope_rows",
                    "statistics_limited_envelope_rows",
                    "large_relative_envelope_rows",
                    "nominal_fit_not_converged_envelope_rows",
                    "rows_abs_relative_shift_gt_50pct",
                    "rows_shift_gt_two_nominal_stat_unc",
                    "max_abs_relative_delta",
                    "csv_sha256",
                    "dashboard_png_sha256",
                ]
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
