#!/usr/bin/env python3
"""Build an HF threshold-scan coverage audit for Figures 011--012."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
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
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_011_012"

RAW_SCAN = DERIVED_DIR / "raw_yield_threshold_scan_summary.csv"
HF_METRICS = DERIVED_DIR / "algorithmic_hf_threshold_scan_metrics.csv"
RECOMMENDATIONS_JSON = DERIVED_DIR / "algorithmic_selection_cut_recommendations.json"
CANDIDATE_TABLE = DERIVED_DIR / "independent_d0_cut_candidate_table.csv"
NGAMMA_HFMINUS_SCAN = DERIVED_DIR / "ngamma_hfminus_raw_yield_threshold_scan_summary.csv"
NGAMMA_HFMINUS_METRICS = DERIVED_DIR / "ngamma_hfminus_threshold_scan_metrics.csv"
NGAMMA_HFMINUS_SUMMARY = DERIVED_DIR / "ngamma_hfminus_threshold_scan_summary.json"

OUT_AUDIT = NOTE_DIR / "hf_threshold_scan_coverage_audit.csv"
OUT_SUMMARY = NOTE_DIR / "hf_threshold_scan_coverage_summary.json"
OUT_DASHBOARD = PLOT_DIR / "hf_threshold_scan_coverage_dashboard.png"

FIELDNAMES = [
    "audit_item",
    "requirement",
    "current_evidence",
    "evidence_status",
    "value",
    "unit",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

PROMOTION_STATUS = "partial_plus_and_mirror_minus_raw_scans_not_corrected"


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


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def read_header(path: Path) -> list[str]:
    with path.open(newline="") as handle:
        reader = csv.reader(handle)
        return next(reader)


def as_float(value: str) -> float:
    if value.strip().lower() in {"", "nan"}:
        return math.nan
    return float(value)


def fit_ok(value: str) -> bool:
    return value.strip().lower() == "true"


def bin_label(row: dict[str, str]) -> str:
    pt_low = float(row["pt_low_GeV"])
    pt_high = float(row["pt_high_GeV"])
    y_low = float(row["y_low"])
    y_high = float(row["y_high"])
    return f"{pt_low:g}-{pt_high:g} GeV, y {y_low:g} to {y_high:g}"


def build_summary(
    raw_rows: list[dict[str, str]],
    metric_rows: list[dict[str, str]],
    mirror_raw_rows: list[dict[str, str]],
    mirror_metric_rows: list[dict[str, str]],
    mirror_summary: dict[str, object],
    candidate_header: list[str],
    recommendations: dict[str, object],
) -> dict[str, object]:
    thresholds = sorted({as_float(row["hf_threshold_GeV"]) for row in raw_rows})
    figure_ids = sorted({row["figure_id"] for row in raw_rows})
    topologies = sorted({row["topology"] for row in raw_rows})
    trigger_families = sorted({row["trigger_family"] for row in raw_rows})
    hf_plus_rows = [row for row in metric_rows if row["side"] == "plus"]
    hf_minus_rows = [row for row in mirror_metric_rows if row["side"] == "minus"]
    fit_ok_rows = [row for row in hf_plus_rows if fit_ok(row["fit_ok_for_decision"])]
    guardrail_rows = [row for row in fit_ok_rows if fit_ok(row["passes_plateau_and_noise_guardrail"])]
    hf_minus_fit_ok_rows = [row for row in hf_minus_rows if fit_ok(row["fit_ok_for_decision"])]
    hf_minus_guardrail_rows = [
        row for row in hf_minus_fit_ok_rows if fit_ok(row["passes_plateau_and_noise_guardrail"])
    ]

    bins = sorted({bin_label(row) for row in raw_rows})
    figure011_rows = [row for row in raw_rows if row["figure_id"] == "011"]
    figure012_rows = [row for row in raw_rows if row["figure_id"] == "012"]

    local_has_hf_plus = "hfemax_plus" in candidate_header
    local_has_hf_minus = "hfemax_minus" in candidate_header
    local_has_gamma_n = "zdc_gamma_n" in candidate_header
    local_has_n_gamma = "zdc_n_gamma" in candidate_header

    limitations = list(recommendations.get("limitations", []))
    missing_minus_limitation = any("HF-minus raw-yield threshold scan" in item for item in limitations)

    summary: dict[str, object] = {
        "accepted_scope_requested": (
            "HF threshold-scan coverage/readiness audit for Figures 011--012; "
            "not a corrected cross-section threshold scan or systematic refit."
        ),
        "audit_csv": rel(OUT_AUDIT),
        "dashboard_png": rel(OUT_DASHBOARD),
        "source_raw_scan_csv": rel(RAW_SCAN),
        "source_hf_metrics_csv": rel(HF_METRICS),
        "source_ngamma_hfminus_scan_csv": rel(NGAMMA_HFMINUS_SCAN),
        "source_ngamma_hfminus_metrics_csv": rel(NGAMMA_HFMINUS_METRICS),
        "source_ngamma_hfminus_summary_json": rel(NGAMMA_HFMINUS_SUMMARY),
        "source_recommendations_json": rel(RECOMMENDATIONS_JSON),
        "source_candidate_table": rel(CANDIDATE_TABLE),
        "raw_scan_rows": len(raw_rows),
        "ngamma_hfminus_raw_scan_rows": len(mirror_raw_rows),
        "metric_rows": len(metric_rows),
        "ngamma_hfminus_metric_rows": len(mirror_metric_rows),
        "figure_ids": figure_ids,
        "figure011_rows": len(figure011_rows),
        "figure012_rows": len(figure012_rows),
        "unique_thresholds": len(thresholds),
        "thresholds_GeV": thresholds,
        "hf_plus_metric_rows": len(hf_plus_rows),
        "hf_minus_metric_rows": len(hf_minus_rows),
        "hf_plus_fit_ok_rows": len(fit_ok_rows),
        "hf_minus_fit_ok_rows": len(hf_minus_fit_ok_rows),
        "hf_plus_guardrail_pass_rows": len(guardrail_rows),
        "hf_minus_guardrail_pass_rows": len(hf_minus_guardrail_rows),
        "hf_plus_scan_bins": len(bins),
        "hf_minus_scan_bins": len({bin_label(row) for row in mirror_raw_rows}),
        "topologies_in_raw_scan": topologies,
        "trigger_families_in_raw_scan": trigger_families,
        "local_candidate_table_has_hfemax_plus": local_has_hf_plus,
        "local_candidate_table_has_hfemax_minus": local_has_hf_minus,
        "local_candidate_table_has_zdc_gamma_n": local_has_gamma_n,
        "local_candidate_table_has_zdc_n_gamma": local_has_n_gamma,
        "source_root_supports_hfminus_ngamma_scan": bool(
            mirror_summary.get("scan_rows") == 81
            and mirror_summary.get("metric_rows") == 81
            and mirror_summary.get("promotion_status")
            == "candidate_raw_yield_sidecar_not_corrected_cross_section"
        ),
        "recommendations_json_flags_missing_hf_minus_scan": missing_minus_limitation,
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": [
            "final event and D0 efficiencies for threshold variants",
            "trigger and luminosity/prescale propagation",
            "prompt fraction, EMD pileup, and systematic refit propagation",
            "corrected cross-section stack for both HF-plus and HF-minus threshold points",
        ],
        "raw_scan_sha256": sha256(RAW_SCAN),
        "hf_metrics_sha256": sha256(HF_METRICS),
        "ngamma_hfminus_scan_sha256": sha256(NGAMMA_HFMINUS_SCAN),
        "ngamma_hfminus_metrics_sha256": sha256(NGAMMA_HFMINUS_METRICS),
        "ngamma_hfminus_summary_sha256": sha256(NGAMMA_HFMINUS_SUMMARY),
        "recommendations_json_sha256": sha256(RECOMMENDATIONS_JSON),
        "candidate_table_sha256": sha256(CANDIDATE_TABLE),
    }
    return summary


def build_audit_rows(summary: dict[str, object]) -> list[dict[str, str]]:
    blockers = "; ".join(summary["remaining_blockers"])
    return [
        {
            "audit_item": "hf_plus_gammaN_raw_yield_scan_rows",
            "requirement": "Candidate raw-yield threshold scan for gammaN/HF-plus",
            "current_evidence": rel(RAW_SCAN),
            "evidence_status": "present_raw_yield_sidecar",
            "value": str(summary["raw_scan_rows"]),
            "unit": "rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Sidecar is a candidate raw-yield scan, not a corrected threshold scan.",
            "next_action": "Propagate efficiencies, trigger/lumi, prompt fraction, EMD, and systematics for each threshold.",
        },
        {
            "audit_item": "hf_minus_Ngamma_raw_yield_scan_rows",
            "requirement": "Candidate raw-yield threshold scan for Ngamma/HF-minus",
            "current_evidence": rel(NGAMMA_HFMINUS_SCAN),
            "evidence_status": "present_mirror_raw_yield_sidecar",
            "value": str(summary["ngamma_hfminus_raw_scan_rows"]),
            "unit": "rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Sidecar is a candidate raw-yield scan, not a corrected threshold scan.",
            "next_action": "Propagate efficiencies, trigger/lumi, prompt fraction, EMD, and systematics for each threshold.",
        },
        {
            "audit_item": "threshold_points",
            "requirement": "Threshold points spanning low, nominal, and high HF choices",
            "current_evidence": rel(HF_METRICS),
            "evidence_status": "present_diagnostic_threshold_grid",
            "value": str(summary["unique_thresholds"]),
            "unit": "thresholds",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Threshold grid is not propagated through final correction stack.",
            "next_action": "Reuse the threshold grid only after final correction ingredients exist.",
        },
        {
            "audit_item": "hf_plus_guardrail_pass_rows",
            "requirement": "HF-plus plateau and EmptyBX noise guardrail decision rows",
            "current_evidence": rel(HF_METRICS),
            "evidence_status": "present_guardrail_diagnostic",
            "value": str(summary["hf_plus_guardrail_pass_rows"]),
            "unit": "metric rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Guardrail rows support review flags only, not final systematic assignments.",
            "next_action": "Repeat after final raw-yield and correction products are frozen.",
        },
        {
            "audit_item": "hf_minus_guardrail_pass_rows",
            "requirement": "HF-minus plateau and EmptyBX noise guardrail decision rows",
            "current_evidence": rel(NGAMMA_HFMINUS_METRICS),
            "evidence_status": "present_mirror_guardrail_diagnostic",
            "value": str(summary["hf_minus_guardrail_pass_rows"]),
            "unit": "metric rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Guardrail rows support review flags only, not final systematic assignments.",
            "next_action": "Repeat after final raw-yield and correction products are frozen.",
        },
        {
            "audit_item": "source_root_hfminus_ngamma_fields",
            "requirement": "Source ROOT contains HF-minus and Ngamma fields for mirror scan",
            "current_evidence": rel(NGAMMA_HFMINUS_SUMMARY),
            "evidence_status": "present_source_root_fields",
            "value": str(summary["source_root_supports_hfminus_ngamma_scan"]).lower(),
            "unit": "boolean",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "This closes the raw-sidecar input gap only; it does not supply corrected threshold points.",
            "next_action": "Keep source-root branch provenance with the mirror raw-yield sidecar.",
        },
        {
            "audit_item": "independent_candidate_table_mirror_fields",
            "requirement": "Independent candidate-table mirror fields for HF-minus/Ngamma",
            "current_evidence": rel(CANDIDATE_TABLE),
            "evidence_status": "partial_source_root_used_instead",
            "value": str(
                summary["local_candidate_table_has_hfemax_minus"]
                and summary["local_candidate_table_has_zdc_n_gamma"]
            ).lower(),
            "unit": "boolean",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "The independent CSV still lacks mirror fields; the new mirror scan is built from the ROOT skim instead.",
            "next_action": "Optionally regenerate the independent candidate table with both HF sides for simpler downstream scans.",
        },
        {
            "audit_item": "corrected_threshold_scan_inputs",
            "requirement": "Corrected cross-section propagation for threshold-scan points",
            "current_evidence": rel(OUT_SUMMARY),
            "evidence_status": "blocked_missing_corrections",
            "value": "0",
            "unit": "promoted rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": blockers,
            "next_action": "Build the final correction stack before any threshold-scan point is promoted to a physics plot.",
        },
    ]


def make_dashboard(
    raw_rows: list[dict[str, str]],
    metric_rows: list[dict[str, str]],
    audit_rows: list[dict[str, str]],
    summary: dict[str, object],
) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    figure011 = sorted(
        [row for row in raw_rows if row["figure_id"] == "011"],
        key=lambda row: as_float(row["hf_threshold_GeV"]),
    )
    grouped_metrics: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in metric_rows:
        if row["side"] != "plus":
            continue
        grouped_metrics[bin_label(row)].append(row)
    for rows in grouped_metrics.values():
        rows.sort(key=lambda row: as_float(row["hf_threshold_GeV"]))

    fig = plt.figure(figsize=(14, 9), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 0.95])
    ax_low = fig.add_subplot(gs[0, 0])
    ax_high = fig.add_subplot(gs[0, 1])
    ax_cov = fig.add_subplot(gs[1, 0])
    ax_text = fig.add_subplot(gs[1, 1])

    x_low = np.array([as_float(row["hf_threshold_GeV"]) for row in figure011])
    y_low = np.array([as_float(row["raw_yield_gaus"]) for row in figure011])
    e_low = np.array([as_float(row["raw_yield_gaus_unc_approx"]) for row in figure011])
    ax_low.errorbar(
        x_low,
        y_low,
        yerr=e_low,
        marker="o",
        color="#2767a3",
        ecolor="#8fb4d6",
        linewidth=2,
        capsize=3,
    )
    ax_low.axvline(9.2, color="#333333", linestyle="--", linewidth=1.1, label="nominal 9.2 GeV")
    ax_low.axvspan(5.5, 15.0, color="#e9c46a", alpha=0.16, label="stored systematic span")
    ax_low.set_title("Figure 011 gammaN/HF-plus raw-yield scan")
    ax_low.set_xlabel("HF-plus threshold [GeV]")
    ax_low.set_ylabel("diagnostic D0 yield")
    ax_low.grid(alpha=0.25)
    ax_low.legend(frameon=False, fontsize=8)

    color_cycle = plt.cm.tab10(np.linspace(0, 1, max(1, len(grouped_metrics))))
    for color, (label, rows) in zip(color_cycle, sorted(grouped_metrics.items())):
        if label.startswith("2-5"):
            continue
        xs = np.array([as_float(row["hf_threshold_GeV"]) for row in rows])
        ys = np.array([as_float(row["raw_yield_fraction_of_bin_max"]) for row in rows])
        mask = np.isfinite(ys)
        if not mask.any():
            continue
        ax_high.plot(xs[mask], ys[mask], marker="o", linewidth=1.6, markersize=4, label=label, color=color)
    ax_high.axhline(0.95, color="#333333", linestyle="--", linewidth=1.0, label="plateau guardrail")
    ax_high.axvline(9.2, color="#333333", linestyle=":", linewidth=1.1)
    ax_high.set_ylim(0.45, 1.08)
    ax_high.set_title("Figure 012 fitted-bin plateau diagnostic")
    ax_high.set_xlabel("HF-plus threshold [GeV]")
    ax_high.set_ylabel("raw yield / fitted-bin max")
    ax_high.grid(alpha=0.25)
    ax_high.legend(frameon=False, fontsize=7, ncol=1)

    coverage_labels = [
        "HF+\nscan",
        "HF-\nscan",
        "HF+\nguard",
        "HF-\nguard",
        "HF-\nsource",
        "CSV\nmirror",
        "corrected\nscan",
    ]
    coverage_values = [
        int(summary["hf_plus_metric_rows"]),
        int(summary["hf_minus_metric_rows"]),
        int(summary["hf_plus_guardrail_pass_rows"]),
        int(summary["hf_minus_guardrail_pass_rows"]),
        1 if summary["source_root_supports_hfminus_ngamma_scan"] else 0,
        1
        if summary["local_candidate_table_has_hfemax_minus"]
        and summary["local_candidate_table_has_zdc_n_gamma"]
        else 0,
        0,
    ]
    coverage_colors = [
        "#4c9f70",
        "#4c9f70",
        "#d6a23a",
        "#d6a23a",
        "#4c9f70",
        "#c75d5d",
        "#c75d5d",
    ]
    ax_cov.bar(np.arange(len(coverage_labels)), coverage_values, color=coverage_colors, edgecolor="#222222", linewidth=0.6)
    ax_cov.set_title("Coverage and schema gates")
    ax_cov.set_xticks(np.arange(len(coverage_labels)), coverage_labels, fontsize=8)
    ax_cov.set_ylabel("rows or boolean")
    ax_cov.set_yscale("symlog", linthresh=2)
    ax_cov.grid(axis="y", alpha=0.25)
    for index, value in enumerate(coverage_values):
        ax_cov.text(index, value + (4 if value > 2 else 0.08), str(value), ha="center", va="bottom", fontsize=8)

    ax_text.axis("off")
    present_rows = [row for row in audit_rows if row["evidence_status"].startswith("present")]
    missing_rows = [row for row in audit_rows if "missing" in row["evidence_status"] or "blocked" in row["evidence_status"]]
    lines = [
        "HF threshold-scan coverage audit",
        "",
        f"Raw scan rows: {summary['raw_scan_rows']}",
        f"Ngamma/HF-minus scan rows: {summary['ngamma_hfminus_raw_scan_rows']}",
        f"Figure 011 rows: {summary['figure011_rows']}",
        f"Figure 012 rows: {summary['figure012_rows']}",
        f"Threshold points: {summary['unique_thresholds']}",
        f"HF-plus fit-ok rows: {summary['hf_plus_fit_ok_rows']}",
        f"HF-minus fit-ok rows: {summary['hf_minus_fit_ok_rows']}",
        f"HF-plus guardrail-pass rows: {summary['hf_plus_guardrail_pass_rows']}",
        f"HF-minus guardrail-pass rows: {summary['hf_minus_guardrail_pass_rows']}",
        "",
        f"Present/readiness rows: {len(present_rows)}",
        f"Missing/blocked rows: {len(missing_rows)}",
        "",
        "Blockers:",
        "- corrected threshold-point propagation",
        "- trigger/lumi, efficiency, prompt, EMD, systematics",
        "",
        "Raw scans are coverage/readiness evidence only.",
    ]
    ax_text.text(
        0.02,
        0.98,
        "\n".join(lines),
        va="top",
        ha="left",
        fontsize=10,
        family="monospace",
        linespacing=1.25,
    )

    fig.suptitle("HF Threshold-Scan Coverage and Readiness", fontsize=18, fontweight="bold")
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def main() -> None:
    raw_rows = read_csv(RAW_SCAN)
    metric_rows = read_csv(HF_METRICS)
    mirror_raw_rows = read_csv(NGAMMA_HFMINUS_SCAN)
    mirror_metric_rows = read_csv(NGAMMA_HFMINUS_METRICS)
    mirror_summary = json.loads(NGAMMA_HFMINUS_SUMMARY.read_text())
    candidate_header = read_header(CANDIDATE_TABLE)
    recommendations = json.loads(RECOMMENDATIONS_JSON.read_text())

    summary = build_summary(
        raw_rows,
        metric_rows,
        mirror_raw_rows,
        mirror_metric_rows,
        mirror_summary,
        candidate_header,
        recommendations,
    )
    audit_rows = build_audit_rows(summary)
    write_csv(OUT_AUDIT, audit_rows)
    make_dashboard(raw_rows, metric_rows, audit_rows, summary)

    summary["audit_rows"] = len(audit_rows)
    summary["present_or_partial_readiness_rows"] = sum(
        row["evidence_status"].startswith("present") or row["evidence_status"].startswith("partial")
        for row in audit_rows
    )
    summary["missing_or_blocked_rows"] = sum(
        "missing" in row["evidence_status"] or "blocked" in row["evidence_status"]
        for row in audit_rows
    )
    summary["audit_csv_sha256"] = sha256(OUT_AUDIT)
    summary["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
