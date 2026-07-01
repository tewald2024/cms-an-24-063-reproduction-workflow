#!/usr/bin/env python3
"""Build a raw-yield fit-quality audit from the all-bin D0 smoke-test output."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
SUMMARY_CSV = DERIVED_DIR / "d0_final_style_raw_yield_all_bins_diagnostic_summary.csv"
FIT_OBJECTS_JSON = DERIVED_DIR / "d0_final_style_raw_yield_all_bins_diagnostic_fit_objects.json"
REVIEWER_REPORT = RUN_DIR / "reviewer" / "d0_final_style_raw_yield_all_bins_diagnostic_reviewer_report.md"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_032_036"

AUDIT_CSV = NOTE_DIR / "raw_yield_fit_quality_audit.csv"
SUMMARY_JSON = NOTE_DIR / "raw_yield_fit_quality_summary.json"
DASHBOARD = PLOT_DIR / "raw_yield_fit_quality_dashboard.png"

FIELDNAMES = [
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "fit_range_candidates",
    "signal_yield",
    "signal_yield_uncertainty",
    "relative_signal_uncertainty",
    "chi2_ndof",
    "p_value",
    "smoke_status",
    "statistics_limited",
    "parameter_cautions",
    "workspace_status",
    "swapped_template_status",
    "promotion_status",
    "next_action",
]

PROMOTION_STATUS = "diagnostic_only_reduced_table_not_final_raw_yield"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_bin_id(bin_id: str) -> tuple[str, str]:
    pt_part, absy_part = bin_id.split("_absy")
    pt_range = pt_part.replace("pt", "").replace("_", "-")
    y_range = absy_part.replace("_", "-")
    return pt_range, y_range


def read_rows() -> list[dict[str, str]]:
    with SUMMARY_CSV.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    expected = {
        "pt2_5_absy0_1",
        "pt5_8_absy0_1",
        "pt8_12_absy0_1",
        "pt2_5_absy1_2",
        "pt5_8_absy1_2",
        "pt8_12_absy1_2",
    }
    observed = {row["kinematic_bin"] for row in rows}
    if observed != expected:
        raise ValueError(f"Unexpected raw-yield bins: {sorted(observed)}")
    return rows


def build_audit_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    audit_rows: list[dict[str, str]] = []
    for row in rows:
        bin_id = row["kinematic_bin"]
        pt_range, abs_y_range = parse_bin_id(bin_id)
        signal_yield = float(row["signal_yield"])
        signal_uncertainty = float(row["signal_yield_uncertainty"])
        relative_uncertainty = signal_uncertainty / signal_yield if signal_yield > 0 else float("inf")
        statistics_limited = row["smoke_status"] == "converged_positive_yield_statistics_limited"
        next_action = (
            "run final RooFit-compatible fit on canonical skim with MC swapped template, "
            "pull/goodness plots, toys/bootstrap, and systematic refits"
        )
        audit_rows.append(
            {
                "bin_id": bin_id,
                "pt_range_GeV": pt_range,
                "abs_y_range": abs_y_range,
                "fit_range_candidates": row["fit_range_candidates"],
                "signal_yield": f"{signal_yield:.8g}",
                "signal_yield_uncertainty": f"{signal_uncertainty:.8g}",
                "relative_signal_uncertainty": f"{relative_uncertainty:.8g}",
                "chi2_ndof": f"{float(row['chi2_ndof']):.8g}",
                "p_value": f"{float(row['p_value']):.8g}",
                "smoke_status": row["smoke_status"],
                "statistics_limited": str(statistics_limited).lower(),
                "parameter_cautions": row["parameter_cautions"],
                "workspace_status": "blocked_no_roofit_workspace",
                "swapped_template_status": "fallback_not_final_mc_template",
                "promotion_status": PROMOTION_STATUS,
                "next_action": next_action,
            }
        )
    return audit_rows


def write_csv(rows: list[dict[str, str]]) -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    with AUDIT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def make_dashboard(rows: list[dict[str, str]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    labels = [
        row["bin_id"]
        .replace("pt", "pT ")
        .replace("_absy", "\n|y| ")
        .replace("_", "-")
        for row in rows
    ]
    yields = np.array([float(row["signal_yield"]) for row in rows])
    yield_unc = np.array([float(row["signal_yield_uncertainty"]) for row in rows])
    fit_entries = np.array([int(row["fit_range_candidates"]) for row in rows])
    chi2 = np.array([float(row["chi2_ndof"]) for row in rows])
    p_values = np.array([float(row["p_value"]) for row in rows])
    stat_limited = np.array([row["statistics_limited"] == "true" for row in rows])

    colors = np.where(stat_limited, "#c75d5d", "#55966f")
    x = np.arange(len(rows))

    fig = plt.figure(figsize=(14, 9), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 0.95])
    ax_yield = fig.add_subplot(gs[0, 0])
    ax_entries = fig.add_subplot(gs[0, 1])
    ax_quality = fig.add_subplot(gs[1, 0])
    ax_text = fig.add_subplot(gs[1, 1])

    ax_yield.bar(x, yields, yerr=yield_unc, color=colors, edgecolor="#2b2b2b", linewidth=0.7, capsize=4)
    ax_yield.set_title("Diagnostic signal yields")
    ax_yield.set_ylabel("yield counts")
    ax_yield.set_xticks(x, labels, rotation=40, ha="right", fontsize=8)
    ax_yield.grid(axis="y", alpha=0.25)

    ax_entries.bar(x, fit_entries, color=colors, edgecolor="#2b2b2b", linewidth=0.7)
    ax_entries.axhline(100, color="#333333", linestyle="--", linewidth=1.0, label="100-entry guardrail")
    ax_entries.set_title("Fit-range candidate counts")
    ax_entries.set_ylabel("candidates")
    ax_entries.set_yscale("log")
    ax_entries.set_xticks(x, labels, rotation=40, ha="right", fontsize=8)
    ax_entries.legend(frameon=False, fontsize=8)
    ax_entries.grid(axis="y", alpha=0.25)

    ax_quality.bar(x - 0.17, chi2, width=0.34, color="#7b68b8", label="chi2/ndof")
    ax_quality.bar(x + 0.17, p_values, width=0.34, color="#d8aa3d", label="p-value")
    ax_quality.axhline(1.0, color="#333333", linewidth=0.9, alpha=0.75)
    ax_quality.set_title("Fit-quality diagnostics")
    ax_quality.set_xticks(x, labels, rotation=40, ha="right", fontsize=8)
    ax_quality.set_ylim(0, max(1.6, float(np.nanmax(chi2)) * 1.15))
    ax_quality.grid(axis="y", alpha=0.25)
    ax_quality.legend(frameon=False, fontsize=8)

    ax_text.axis("off")
    lines = [
        "Final raw-yield extraction remains blocked.",
        "",
        f"Reduced-table bins audited: {summary['audit_rows']}",
        f"Converged diagnostic rows: {summary['converged_rows']}",
        f"Statistics-limited rows: {summary['statistics_limited_rows']}",
        f"Rows with final RooFit workspaces: {summary['workspace_ready_rows']}",
        f"Rows promoted to final raw yields: {summary['promoted_raw_yield_rows']}",
        "",
        "Missing for promotion:",
        "- canonical full forest or approved final skim",
        "- RooFit-compatible saved workspaces",
        "- MC-derived swapped template",
        "- pull/goodness and toy/bootstrap checks",
        "- systematic refits and correction-stack coupling",
        "",
        "Dashboard is fit-quality/readiness only.",
    ]
    ax_text.text(
        0.02,
        0.98,
        "\n".join(lines),
        va="top",
        ha="left",
        fontsize=10,
        family="monospace",
        linespacing=1.3,
    )

    fig.suptitle("D0 Raw-Yield Fit-Quality Readiness Audit", fontsize=18, fontweight="bold")
    fig.text(
        0.01,
        0.01,
        "Reduced-table final-style fit diagnostics are useful QA, but they are not final RooFit workspaces or corrected raw yields.",
        fontsize=8,
    )
    fig.savefig(DASHBOARD, dpi=180)
    plt.close(fig)


def build_summary(audit_rows: list[dict[str, str]]) -> dict[str, object]:
    statistics_limited_rows = [row for row in audit_rows if row["statistics_limited"] == "true"]
    converged_rows = [
        row for row in audit_rows if row["smoke_status"].startswith("converged_positive_yield")
    ]
    caution_rows = [row for row in audit_rows if row["parameter_cautions"].strip()]
    relative_uncertainties = [float(row["relative_signal_uncertainty"]) for row in audit_rows]
    summary: dict[str, object] = {
        "accepted_scope_requested": (
            "D0 all-bin reduced-table raw-yield fit-quality readiness audit; "
            "not final raw yields or RooFit workspaces."
        ),
        "audit_csv": str(AUDIT_CSV.relative_to(WORKDIR)),
        "dashboard_png": str(DASHBOARD.relative_to(WORKDIR)),
        "source_summary_csv": str(SUMMARY_CSV.relative_to(WORKDIR)),
        "source_summary_csv_sha256": sha256(SUMMARY_CSV),
        "source_fit_objects_json": str(FIT_OBJECTS_JSON.relative_to(WORKDIR)),
        "source_fit_objects_json_sha256": sha256(FIT_OBJECTS_JSON),
        "source_reviewer_report": str(REVIEWER_REPORT.relative_to(WORKDIR)),
        "source_reviewer_report_sha256": sha256(REVIEWER_REPORT),
        "audit_rows": len(audit_rows),
        "converged_rows": len(converged_rows),
        "statistics_limited_rows": len(statistics_limited_rows),
        "caution_rows": len(caution_rows),
        "workspace_ready_rows": 0,
        "promoted_raw_yield_rows": 0,
        "max_relative_signal_uncertainty": max(relative_uncertainties),
        "min_fit_range_candidates": min(int(row["fit_range_candidates"]) for row in audit_rows),
        "max_fit_range_candidates": max(int(row["fit_range_candidates"]) for row in audit_rows),
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": [
            "canonical full forest or approved final skim",
            "RooFit-compatible saved workspaces",
            "MC-derived swapped template",
            "pull/goodness summaries and toy/bootstrap validation",
            "alternate mass range/binning and systematic refits",
            "correction-stack coupling before cross-section use",
        ],
    }
    return summary


def main() -> None:
    rows = read_rows()
    audit_rows = build_audit_rows(rows)
    write_csv(audit_rows)
    summary = build_summary(audit_rows)
    make_dashboard(audit_rows, summary)
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
