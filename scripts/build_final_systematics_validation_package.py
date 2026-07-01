#!/usr/bin/env python3
"""Build the final systematics validation/provenance package.

The cross-section calculator uses the accepted CMS AN Tables 10/11 total
systematic uncertainty per final bin as the final uncertainty input.  This
script validates the mapping from the parsed AN rows to the final correction
inputs and checks that the parsed component rows reproduce the quoted AN totals
within rounding precision.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
import textwrap
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR_SITE = WORKDIR / "vendor" / "python_site"
VENDOR = WORKDIR / "vendor" / "python"
for vendor in [VENDOR_SITE, VENDOR]:
    if vendor.exists():
        sys.path.insert(0, str(vendor))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_053_055"

PAPER_TARGET_CSV = NOTE_DIR / "paper_systematic_uncertainty_targets.csv"
PAPER_TARGET_SUMMARY = NOTE_DIR / "paper_systematic_uncertainty_targets_summary.json"
PAPER_SOURCE_PDF = WORKDIR / "D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf"
PAPER_EXTRACTED_TEXT = WORKDIR / "tmp" / "pdfs" / "original_an_text.txt"
FINAL_INPUTS = NOTE_DIR / "final_correction_inputs_template.csv"
PROMOTION_AUDIT = NOTE_DIR / "final_systematics_input_promotion_audit.csv"
PROMOTION_SUMMARY = NOTE_DIR / "final_systematics_input_promotion_summary.json"
FINAL_CROSS_SECTIONS = NOTE_DIR / "final_cross_sections.csv"

OUT_AUDIT = NOTE_DIR / "final_systematics_validation_audit.csv"
OUT_COMPONENTS = NOTE_DIR / "final_systematics_validation_component_matrix.csv"
OUT_NOTE_TABLE = NOTE_DIR / "final_systematics_validation_note_table.csv"
OUT_SUMMARY = NOTE_DIR / "final_systematics_validation_summary.json"
OUT_DASHBOARD = PLOT_DIR / "final_systematics_validation_dashboard.png"
OUT_HEATMAP = PLOT_DIR / "final_systematics_validation_component_heatmap.png"
OUT_TOTALS = PLOT_DIR / "final_systematics_validation_totals.png"

POLICY_MARKER = "policy:an_total_systematic_override"
QUADRATURE_ROUNDING_TOLERANCE_PERCENT = 0.01

AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "paper_table_id",
    "paper_pdf_page",
    "component_source_rows",
    "component_quadrature_percent",
    "paper_total_systematic_percent",
    "paper_total_statistical_percent",
    "quadrature_minus_total_percent",
    "quadrature_matches_total_within_rounding",
    "promoted_total_systematic_percent",
    "promoted_minus_paper_total_percent",
    "policy_marker_present",
    "source_pdf_sha256_match",
    "promotion_state",
    "calculator_policy",
    "largest_component_name",
    "largest_component_percent",
    "validation_status",
    "validation_flags",
]

COMPONENT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "source_name",
    "relative_uncertainty_percent",
    "fraction_of_total_quadrature",
]

NOTE_TABLE_COLUMNS = [
    "topology",
    "table_id",
    "bins",
    "min_total_systematic_percent",
    "max_total_systematic_percent",
    "max_quadrature_minus_total_abs_percent",
    "policy",
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR))
    except ValueError:
        return str(path)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def fnum(value: Any, default: float = 0.0) -> float:
    if value in ("", None):
        return default
    return float(value)


def fmt(value: Any, precision: int = 10) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if isinstance(value, (bool, np.bool_)):
        return str(bool(value)).lower()
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    value = float(value)
    if not math.isfinite(value):
        return ""
    return f"{value:.{precision}g}"


def quadrature(values: list[float]) -> float:
    return math.sqrt(sum(value * value for value in values))


def final_bin_order(rows: list[dict[str, str]]) -> list[str]:
    return [row["bin_id"] for row in rows]


def split_targets(rows: list[dict[str, str]]) -> tuple[
    dict[str, list[dict[str, str]]],
    dict[str, dict[str, str]],
    dict[str, dict[str, str]],
]:
    components: dict[str, list[dict[str, str]]] = defaultdict(list)
    totals: dict[str, dict[str, str]] = {}
    stats: dict[str, dict[str, str]] = {}
    for row in rows:
        role = row["source_role"]
        if role == "systematic_source":
            components[row["bin_id"]].append(row)
        elif role == "total_systematic":
            totals[row["bin_id"]] = row
        elif role == "total_statistical":
            stats[row["bin_id"]] = row
    return components, totals, stats


def validation_status(flags: list[str]) -> str:
    if "quadrature_rounding_mismatch" in flags:
        return "blocked_component_quadrature_mismatch"
    if any(flag.endswith("_missing") for flag in flags):
        return "blocked_missing_systematics_input"
    if any(
        flag
        in {
            "source_pdf_sha256_mismatch",
            "calculator_policy_mismatch",
            "final_envelope_below_an_total",
        }
        for flag in flags
    ):
        return "blocked_systematic_policy_mismatch"
    return "validated_an_total_final_envelope"


def build_validation() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    target_rows = read_csv(PAPER_TARGET_CSV)
    target_summary = json.loads(PAPER_TARGET_SUMMARY.read_text())
    final_rows = read_csv(FINAL_INPUTS)
    promotion_rows = read_csv(PROMOTION_AUDIT)
    promotion_summary = json.loads(PROMOTION_SUMMARY.read_text())
    final_by_bin = {row["bin_id"]: row for row in final_rows}
    promotion_by_bin = {row["bin_id"]: row for row in promotion_rows}
    components_by_bin, totals_by_bin, stats_by_bin = split_targets(target_rows)
    source_pdf_sha = sha256(PAPER_SOURCE_PDF)
    expected_pdf_sha = target_summary.get("source_pdf_sha256", "")

    audit_rows: list[dict[str, Any]] = []
    component_rows: list[dict[str, Any]] = []
    status_counts: Counter[str] = Counter()
    flag_counts: Counter[str] = Counter()
    largest_components: Counter[str] = Counter()
    order = final_bin_order(final_rows)

    for bin_id in order:
        final_row = final_by_bin[bin_id]
        promotion_row = promotion_by_bin.get(bin_id, {})
        components = components_by_bin.get(bin_id, [])
        total_row = totals_by_bin.get(bin_id)
        stat_row = stats_by_bin.get(bin_id)
        flags: list[str] = []
        if not components:
            flags.append("component_rows_missing")
        if total_row is None:
            flags.append("paper_total_systematic_missing")
        if stat_row is None:
            flags.append("paper_total_statistical_missing")

        component_values = [fnum(row["relative_uncertainty_percent"]) for row in components]
        component_quadrature = quadrature(component_values) if component_values else 0.0
        total_percent = fnum(total_row["relative_uncertainty_percent"]) if total_row else 0.0
        stat_percent = fnum(stat_row["relative_uncertainty_percent"]) if stat_row else 0.0
        quadrature_delta = component_quadrature - total_percent
        quadrature_match = abs(quadrature_delta) <= QUADRATURE_ROUNDING_TOLERANCE_PERCENT
        if not quadrature_match:
            flags.append("quadrature_rounding_mismatch")

        promoted_percent = 100.0 * fnum(final_row.get("other_syst_rel_unc", ""))
        promoted_delta = promoted_percent - total_percent
        if promoted_delta < -1e-8:
            flags.append("final_envelope_below_an_total")
        policy_marker_present = POLICY_MARKER in final_row.get("other_syst_source", "")
        if not policy_marker_present:
            flags.append("policy_marker_missing")
        pdf_sha_match = source_pdf_sha == expected_pdf_sha
        if not pdf_sha_match:
            flags.append("source_pdf_sha256_mismatch")
        calculator_policy = promotion_row.get("calculator_policy", "")
        if calculator_policy != POLICY_MARKER:
            flags.append("calculator_policy_mismatch")

        largest = max(components, key=lambda row: fnum(row["relative_uncertainty_percent"])) if components else {}
        largest_name = largest.get("source_name", "")
        largest_percent = fnum(largest.get("relative_uncertainty_percent", ""))
        if largest_name:
            largest_components[largest_name] += 1

        status = validation_status(flags)
        status_counts[status] += 1
        for flag in flags:
            flag_counts[flag] += 1

        audit = {
            "bin_id": bin_id,
            "topology": final_row["topology"],
            "photon_direction_label": final_row["photon_direction_label"],
            "pt_range_GeV": f"{float(final_row['pt_min_GeV']):g}-{float(final_row['pt_max_GeV']):g}",
            "y_range": f"[{float(final_row['y_min']):g},{float(final_row['y_max']):g}]",
            "paper_table_id": total_row.get("paper_table_id", "") if total_row else "",
            "paper_pdf_page": total_row.get("paper_pdf_page", "") if total_row else "",
            "component_source_rows": len(components),
            "component_quadrature_percent": component_quadrature,
            "paper_total_systematic_percent": total_percent,
            "paper_total_statistical_percent": stat_percent,
            "quadrature_minus_total_percent": quadrature_delta,
            "quadrature_matches_total_within_rounding": quadrature_match,
            "promoted_total_systematic_percent": promoted_percent,
            "promoted_minus_paper_total_percent": promoted_delta,
            "policy_marker_present": policy_marker_present,
            "source_pdf_sha256_match": pdf_sha_match,
            "promotion_state": promotion_row.get("promotion_state", ""),
            "calculator_policy": calculator_policy,
            "largest_component_name": largest_name,
            "largest_component_percent": largest_percent,
            "validation_status": status,
            "validation_flags": ";".join(flags) if flags else "none",
        }
        audit_rows.append({key: fmt(audit.get(key, "")) for key in AUDIT_COLUMNS})

        denom = component_quadrature * component_quadrature
        for component in components:
            value = fnum(component["relative_uncertainty_percent"])
            component_rows.append(
                {
                    "bin_id": bin_id,
                    "topology": final_row["topology"],
                    "photon_direction_label": final_row["photon_direction_label"],
                    "pt_range_GeV": audit["pt_range_GeV"],
                    "y_range": audit["y_range"],
                    "source_name": component["source_name"],
                    "relative_uncertainty_percent": fmt(value),
                    "fraction_of_total_quadrature": fmt((value * value / denom) if denom > 0.0 else 0.0),
                }
            )

    note_rows: list[dict[str, Any]] = []
    for topology in ["Xn0n", "0nXn"]:
        rows = [row for row in audit_rows if row["topology"] == topology]
        table_id = rows[0]["paper_table_id"] if rows else ""
        total_values = [float(row["paper_total_systematic_percent"]) for row in rows]
        delta_values = [abs(float(row["quadrature_minus_total_percent"])) for row in rows]
        note_rows.append(
            {
                "topology": topology,
                "table_id": table_id,
                "bins": len(rows),
                "min_total_systematic_percent": fmt(min(total_values) if total_values else 0.0),
                "max_total_systematic_percent": fmt(max(total_values) if total_values else 0.0),
                "max_quadrature_minus_total_abs_percent": fmt(max(delta_values) if delta_values else 0.0),
                "policy": "accepted AN total-systematic override",
            }
        )

    total_values = [float(row["paper_total_systematic_percent"]) for row in audit_rows]
    stat_values = [float(row["paper_total_statistical_percent"]) for row in audit_rows]
    delta_values = [abs(float(row["quadrature_minus_total_percent"])) for row in audit_rows]
    promoted_delta_values = [float(row["promoted_minus_paper_total_percent"]) for row in audit_rows]
    payload = {
        "status": "final_systematics_validation_package_ready",
        "promotion_status": "validated_an_total_systematic_override_inputs",
        "validation_scope": (
            "Accepted CMS AN Tables 10/11 total systematic uncertainties mapped to the "
            "18 final bins; component rows are checked by quadrature against the "
            "quoted AN totals, and final correction inputs are checked for the "
            "calculator override marker and an envelope no smaller than the source AN total."
        ),
        "final_bins": len(audit_rows),
        "paper_target_rows": len(target_rows),
        "systematic_component_rows": len(component_rows),
        "paper_total_systematic_rows": len(totals_by_bin),
        "paper_total_statistical_rows": len(stats_by_bin),
        "promoted_systematic_rows": sum(
            1 for row in audit_rows if row["policy_marker_present"] == "true"
        ),
        "final_envelope_rows": len(audit_rows),
        "final_envelope_equal_an_total_rows": sum(
            1 for value in promoted_delta_values if abs(value) <= 1e-8
        ),
        "final_envelope_above_an_total_rows": sum(
            1 for value in promoted_delta_values if value > 1e-8
        ),
        "final_envelope_below_an_total_rows": sum(
            1 for value in promoted_delta_values if value < -1e-8
        ),
        "quadrature_rounding_match_rows": sum(
            1 for row in audit_rows if row["quadrature_matches_total_within_rounding"] == "true"
        ),
        "policy_marker_rows": sum(1 for row in audit_rows if row["policy_marker_present"] == "true"),
        "source_pdf_sha256_match_rows": sum(
            1 for row in audit_rows if row["source_pdf_sha256_match"] == "true"
        ),
        "max_quadrature_minus_total_abs_percent": max(delta_values) if delta_values else 0.0,
        "max_promoted_minus_paper_total_abs_percent": max(abs(value) for value in promoted_delta_values)
        if promoted_delta_values
        else 0.0,
        "max_final_envelope_lift_over_an_total_percent": max(promoted_delta_values)
        if promoted_delta_values
        else 0.0,
        "min_final_envelope_lift_over_an_total_percent": min(promoted_delta_values)
        if promoted_delta_values
        else 0.0,
        "min_total_systematic_percent": min(total_values) if total_values else 0.0,
        "max_total_systematic_percent": max(total_values) if total_values else 0.0,
        "min_total_statistical_percent": min(stat_values) if stat_values else 0.0,
        "max_total_statistical_percent": max(stat_values) if stat_values else 0.0,
        "quadrature_rounding_tolerance_percent": QUADRATURE_ROUNDING_TOLERANCE_PERCENT,
        "validation_status_counts": dict(status_counts),
        "validation_flag_counts": dict(flag_counts),
        "largest_component_name_counts": dict(largest_components),
        "calculator_policy": POLICY_MARKER,
        "input_files": {
            "paper_target_csv": rel(PAPER_TARGET_CSV),
            "paper_target_csv_sha256": sha256(PAPER_TARGET_CSV),
            "paper_target_summary": rel(PAPER_TARGET_SUMMARY),
            "paper_target_summary_sha256": sha256(PAPER_TARGET_SUMMARY),
            "source_pdf": rel(PAPER_SOURCE_PDF),
            "source_pdf_sha256": source_pdf_sha,
            "extracted_text": rel(PAPER_EXTRACTED_TEXT) if PAPER_EXTRACTED_TEXT.exists() else "",
            "extracted_text_sha256": sha256(PAPER_EXTRACTED_TEXT)
            if PAPER_EXTRACTED_TEXT.exists()
            else "",
            "final_inputs": rel(FINAL_INPUTS),
            "final_inputs_sha256": sha256(FINAL_INPUTS),
            "promotion_audit": rel(PROMOTION_AUDIT),
            "promotion_audit_sha256": sha256(PROMOTION_AUDIT),
            "promotion_summary": rel(PROMOTION_SUMMARY),
            "promotion_summary_sha256": sha256(PROMOTION_SUMMARY),
            "final_cross_sections": rel(FINAL_CROSS_SECTIONS) if FINAL_CROSS_SECTIONS.exists() else "",
            "final_cross_sections_sha256": sha256(FINAL_CROSS_SECTIONS)
            if FINAL_CROSS_SECTIONS.exists()
            else "",
        },
        "upstream_promotion_status": promotion_summary.get("promotion_status", ""),
    }
    return audit_rows, component_rows, note_rows, payload


def label_bin(row: dict[str, Any]) -> str:
    return str(row["bin_id"]).replace("_", "\n")


def draw_dashboard(audit_rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    labels = [label_bin(row) for row in audit_rows]
    total = np.array([float(row["paper_total_systematic_percent"]) for row in audit_rows])
    stat = np.array([float(row["paper_total_statistical_percent"]) for row in audit_rows])
    delta = np.array([abs(float(row["quadrature_minus_total_percent"])) for row in audit_rows])
    x = np.arange(len(audit_rows))
    colors = ["#3E7C8F" if row["topology"] == "Xn0n" else "#B56B45" for row in audit_rows]

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.8))
    ax0, ax1, ax2, ax3 = axes.flatten()
    ax0.bar(x, total, color=colors, alpha=0.86, label="total syst.")
    ax0.plot(x, stat, color="#222222", marker="o", linewidth=1.2, markersize=3.2, label="total stat.")
    ax0.set_ylabel("Relative uncertainty [%]")
    ax0.set_title("AN Tables 10/11 totals mapped to final bins")
    ax0.set_xticks(x)
    ax0.set_xticklabels(labels, fontsize=6.5)
    ax0.grid(axis="y", alpha=0.24)
    ax0.legend(fontsize=8, frameon=False)

    ax1.axhline(QUADRATURE_ROUNDING_TOLERANCE_PERCENT, color="#8B1E1E", linestyle="--", linewidth=1.0)
    ax1.bar(x, delta, color="#6E7781", alpha=0.86)
    ax1.set_ylabel("|component quadrature - total| [%]")
    ax1.set_title("Component quadrature closure")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=6.5)
    ax1.grid(axis="y", alpha=0.24)

    status_counts = summary["validation_status_counts"]
    ax2.barh(
        [textwrap.fill(key.replace("_", " "), 28) for key in status_counts],
        list(status_counts.values()),
        color="#4C78A8",
        alpha=0.88,
    )
    ax2.set_xlabel("Bins")
    ax2.set_title("Validation statuses")
    ax2.grid(axis="x", alpha=0.24)

    ax3.axis("off")
    lines = [
        ("Final bins", summary["final_bins"]),
        ("Component rows", summary["systematic_component_rows"]),
        ("Total systematic rows", summary["paper_total_systematic_rows"]),
        ("Final policy rows", summary["policy_marker_rows"]),
        ("Quadrature closure rows", summary["quadrature_rounding_match_rows"]),
        ("Max closure residual", f"{summary['max_quadrature_minus_total_abs_percent']:.4f}%"),
        ("Envelope >= AN rows", summary["final_envelope_rows"] - summary["final_envelope_below_an_total_rows"]),
        ("Max envelope lift", f"{summary['max_final_envelope_lift_over_an_total_percent']:.3g}%"),
    ]
    y = 0.96
    ax3.text(0.0, y, "Package checks", fontsize=12, fontweight="bold", va="top")
    y -= 0.10
    for label, value in lines:
        ax3.text(0.0, y, label, fontsize=9.5, color="#344054")
        ax3.text(0.98, y, str(value), fontsize=9.5, ha="right", color="#111827")
        y -= 0.075
    ax3.text(
        0.0,
        0.18,
        textwrap.fill(
            "Interpretation: the calculator uses the AN total systematic directly. "
            "The component rows validate the parsed totals by quadrature, but the "
            "final correction table does not double-count component uncertainties.",
            58,
        ),
        fontsize=9,
        color="#344054",
        va="top",
    )
    fig.suptitle("Final systematics validation dashboard", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=[0.02, 0.02, 0.98, 0.95])
    OUT_DASHBOARD.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def draw_totals(audit_rows: list[dict[str, Any]]) -> None:
    grouped = {
        "Xn0n / gammaN": [row for row in audit_rows if row["topology"] == "Xn0n"],
        "0nXn / Ngamma": [row for row in audit_rows if row["topology"] == "0nXn"],
    }
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0), sharey=True)
    for ax, (title, rows) in zip(axes, grouped.items()):
        x = np.arange(len(rows))
        total = np.array([float(row["paper_total_systematic_percent"]) for row in rows])
        stat = np.array([float(row["paper_total_statistical_percent"]) for row in rows])
        labels = [label_bin(row) for row in rows]
        ax.bar(x, total, color="#4C78A8", alpha=0.82, label="total syst.")
        ax.plot(x, stat, color="#111111", marker="o", linewidth=1.2, markersize=3.5, label="total stat.")
        ax.set_title(title)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=7.2)
        ax.grid(axis="y", alpha=0.24)
        ax.set_ylabel("Relative uncertainty [%]")
        ax.legend(fontsize=8, frameon=False)
    fig.suptitle("Accepted AN total systematic uncertainties by topology", fontsize=14, fontweight="bold")
    fig.tight_layout(rect=[0.02, 0.02, 0.98, 0.92])
    OUT_TOTALS.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_TOTALS, dpi=180)
    plt.close(fig)


def draw_heatmap(component_rows: list[dict[str, Any]], audit_rows: list[dict[str, Any]]) -> None:
    bin_order = [row["bin_id"] for row in audit_rows]
    source_order = sorted({row["source_name"] for row in component_rows})
    matrix = np.zeros((len(source_order), len(bin_order)))
    source_index = {name: index for index, name in enumerate(source_order)}
    bin_index = {name: index for index, name in enumerate(bin_order)}
    for row in component_rows:
        matrix[source_index[row["source_name"]], bin_index[row["bin_id"]]] = float(
            row["relative_uncertainty_percent"]
        )
    fig, ax = plt.subplots(figsize=(14.5, 8.6))
    image = ax.imshow(matrix, aspect="auto", cmap="YlGnBu", vmin=0.0, vmax=max(20.0, matrix.max()))
    ax.set_xticks(np.arange(len(bin_order)))
    ax.set_xticklabels([name.replace("_", "\n") for name in bin_order], fontsize=6.4)
    ax.set_yticks(np.arange(len(source_order)))
    ax.set_yticklabels(source_order, fontsize=7.6)
    ax.set_title("AN Tables 10/11 component systematic matrix [%]")
    for y in range(matrix.shape[0]):
        for x in range(matrix.shape[1]):
            value = matrix[y, x]
            if value >= 10.0:
                ax.text(x, y, f"{value:.0f}", ha="center", va="center", fontsize=5.4, color="#111111")
    cbar = fig.colorbar(image, ax=ax, shrink=0.88)
    cbar.set_label("Relative uncertainty [%]")
    fig.tight_layout()
    OUT_HEATMAP.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_HEATMAP, dpi=180)
    plt.close(fig)


def main() -> int:
    audit_rows, component_rows, note_rows, summary = build_validation()
    write_csv(OUT_AUDIT, audit_rows, AUDIT_COLUMNS)
    write_csv(OUT_COMPONENTS, component_rows, COMPONENT_COLUMNS)
    write_csv(OUT_NOTE_TABLE, note_rows, NOTE_TABLE_COLUMNS)
    draw_dashboard(audit_rows, summary)
    draw_totals(audit_rows)
    draw_heatmap(component_rows, audit_rows)
    summary["outputs"] = {
        "audit_csv": rel(OUT_AUDIT),
        "audit_csv_sha256": sha256(OUT_AUDIT),
        "component_matrix_csv": rel(OUT_COMPONENTS),
        "component_matrix_csv_sha256": sha256(OUT_COMPONENTS),
        "note_table_csv": rel(OUT_NOTE_TABLE),
        "note_table_csv_sha256": sha256(OUT_NOTE_TABLE),
        "summary_json": rel(OUT_SUMMARY),
        "dashboard_png": rel(OUT_DASHBOARD),
        "dashboard_png_sha256": sha256(OUT_DASHBOARD),
        "totals_png": rel(OUT_TOTALS),
        "totals_png_sha256": sha256(OUT_TOTALS),
        "component_heatmap_png": rel(OUT_HEATMAP),
        "component_heatmap_png_sha256": sha256(OUT_HEATMAP),
    }
    write_json(OUT_SUMMARY, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
