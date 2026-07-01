#!/usr/bin/env python3
"""Quantify the signal-MC production-identity mismatch.

The pThat and manifest-decision audits show a key ambiguity: the DAS candidates
look like large 100M-event productions, while the official D0-filtered contract
table carries 1M-event denominators for pThat2/5/8.  This script makes that
mismatch explicit.  It does not approve any production or compute final weights.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_067_069"

MANIFEST_DECISION_CSV = DERIVED_DIR / "signal_mc_manifest_decision_audit.csv"
MANIFEST_DECISION_SUMMARY = DERIVED_DIR / "signal_mc_manifest_decision_summary.json"
PTHAT_DATASET_AUDIT = NOTE_DIR / "final_mc_pthat_dataset_audit.csv"
PTHAT_STITCHING_SUMMARY = NOTE_DIR / "final_mc_pthat_stitching_audit_summary.json"

OUT_CSV = DERIVED_DIR / "signal_mc_production_identity_reconciliation_audit.csv"
OUT_SUMMARY = DERIVED_DIR / "signal_mc_production_identity_reconciliation_summary.json"
OUT_DASHBOARD = PLOT_DIR / "signal_mc_production_identity_reconciliation_dashboard.png"

PROMOTION_STATUS = "production_identity_reconciliation_only_not_final_mc_manifest"

COLUMNS = [
    "manifest_slot_id",
    "required_beam",
    "pthat_min_GeV",
    "candidate_dataset_role",
    "candidate_dataset",
    "manifest_decision_status",
    "candidate_n_events",
    "large_D0_contract_events",
    "candidate_to_large_D0_event_ratio",
    "candidate_large_D0_event_delta_fraction",
    "official_filtered_events_after_filter",
    "candidate_to_official_filtered_event_ratio",
    "large_D0_xsec_mb",
    "large_D0_xsec_pb",
    "official_filtered_effective_xsec_pb",
    "official_to_large_D0_xsec_ratio",
    "large_D0_inclusive_weight_pb_per_event",
    "official_filtered_inclusive_weight_pb_per_event",
    "weight_scale_ratio_official_to_large_D0",
    "event_scale_status",
    "xsec_scale_status",
    "production_identity_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def as_float(value: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    return float(value)


def fmt(value: float | None, digits: int = 12) -> str:
    if value is None:
        return ""
    return f"{value:.{digits}g}"


def fmt_int(value: float | None) -> str:
    if value is None:
        return ""
    return str(int(round(value)))


def status_for(
    row: dict[str, str],
    official_events: float | None,
    candidate_to_large: float | None,
) -> tuple[str, str, str, str, str]:
    pthat = row["pthat_min_GeV"]
    role = row["candidate_dataset_role"]
    if pthat == "0":
        return (
            "large_production_like_candidate",
            "no_official_filtered_pthat0_reference",
            "blocked_no_official_filtered_reference_for_pthat0",
            "pThat0 has a 100M-scale large-D0 candidate but no official D0-filtered pThat0 contract row.",
            "Reviewer must define whether and how pThat0 enters the final generated-denominator scheme.",
        )
    if official_events is None:
        return (
            "large_production_like_candidate",
            "missing_official_filtered_reference",
            "blocked_missing_official_filtered_reference",
            "No official filtered denominator row is available for this nonzero pThat slot.",
            "Locate the accepted contract row or remove the slot from the final manifest decision.",
        )
    event_status = (
        "large_production_like_candidate"
        if candidate_to_large is not None and 0.98 <= candidate_to_large <= 1.02
        else "not_large_production_like_candidate"
    )
    xsec_status = "official_effective_xsec_smaller_than_large_D0_xsec"
    if role == "generic_dataset_substitution_candidate":
        return (
            event_status,
            xsec_status,
            "blocked_generic_substitution_plus_production_identity_unresolved",
            (
                "The generic candidate is 100M-scale and metadata-compatible, but it is not "
                "approved as a beam replacement and still must be reconciled to the 1M official "
                "filtered denominator."
            ),
            "Approve/reject/split the generic source, then derive generated denominators and stitching from the accepted production.",
        )
    return (
        event_status,
        xsec_status,
        "blocked_large_production_vs_official_filtered_1M_mismatch",
        (
            "The beam-labeled candidate is 100M-scale while the official filtered contract "
            "table records a 1M-event denominator and a smaller effective cross section."
        ),
        "Reconcile the beam-labeled production with the official filtered table before using it for efficiencies or pThat weights.",
    )


def build_rows() -> tuple[list[dict[str, object]], dict[str, object]]:
    manifest_rows = read_csv(MANIFEST_DECISION_CSV)
    pthat_rows = {
        (row["beam"], row["pthat_min_GeV"]): row
        for row in read_csv(PTHAT_DATASET_AUDIT)
    }
    manifest_summary = json.loads(MANIFEST_DECISION_SUMMARY.read_text())
    pthat_summary = json.loads(PTHAT_STITCHING_SUMMARY.read_text())

    rows: list[dict[str, object]] = []
    for manifest_row in manifest_rows:
        key = (manifest_row["required_beam"], manifest_row["pthat_min_GeV"])
        pthat_row = pthat_rows[key]
        candidate_events = as_float(manifest_row["candidate_n_events"])
        large_events = as_float(manifest_row["contract_large_D0_events_each_note"])
        official_events = as_float(manifest_row["official_filtered_events_after_filter"])
        large_xsec_mb = as_float(manifest_row["contract_large_D0_xsec_mb"])
        official_xsec_pb = as_float(manifest_row["official_filtered_effective_xsec_pb"])
        large_xsec_pb = large_xsec_mb * 1e9 if large_xsec_mb is not None else None

        candidate_to_large = (
            candidate_events / large_events
            if candidate_events is not None and large_events
            else None
        )
        large_delta = (
            abs(candidate_events - large_events) / large_events
            if candidate_events is not None and large_events
            else None
        )
        candidate_to_official = (
            candidate_events / official_events
            if candidate_events is not None and official_events
            else None
        )
        official_to_large_xsec = (
            official_xsec_pb / large_xsec_pb
            if official_xsec_pb is not None and large_xsec_pb
            else None
        )
        large_weight_pb = (
            large_xsec_pb / large_events
            if large_xsec_pb is not None and large_events
            else None
        )
        official_weight_pb = (
            official_xsec_pb / official_events
            if official_xsec_pb is not None and official_events
            else None
        )
        weight_scale_ratio = (
            official_weight_pb / large_weight_pb
            if official_weight_pb is not None and large_weight_pb
            else None
        )
        event_status, xsec_status, production_status, blocking_gap, next_action = status_for(
            manifest_row, official_events, candidate_to_large
        )

        rows.append(
            {
                "manifest_slot_id": manifest_row["manifest_slot_id"],
                "required_beam": manifest_row["required_beam"],
                "pthat_min_GeV": manifest_row["pthat_min_GeV"],
                "candidate_dataset_role": manifest_row["candidate_dataset_role"],
                "candidate_dataset": manifest_row["candidate_dataset"],
                "manifest_decision_status": manifest_row["manifest_decision_status"],
                "candidate_n_events": fmt_int(candidate_events),
                "large_D0_contract_events": fmt_int(large_events),
                "candidate_to_large_D0_event_ratio": fmt(candidate_to_large),
                "candidate_large_D0_event_delta_fraction": fmt(large_delta),
                "official_filtered_events_after_filter": fmt_int(official_events),
                "candidate_to_official_filtered_event_ratio": fmt(candidate_to_official),
                "large_D0_xsec_mb": fmt(large_xsec_mb),
                "large_D0_xsec_pb": fmt(large_xsec_pb),
                "official_filtered_effective_xsec_pb": fmt(official_xsec_pb),
                "official_to_large_D0_xsec_ratio": fmt(official_to_large_xsec),
                "large_D0_inclusive_weight_pb_per_event": fmt(large_weight_pb),
                "official_filtered_inclusive_weight_pb_per_event": fmt(official_weight_pb),
                "weight_scale_ratio_official_to_large_D0": fmt(weight_scale_ratio),
                "event_scale_status": event_status,
                "xsec_scale_status": xsec_status,
                "production_identity_status": production_status,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": blocking_gap,
                "next_action": next_action,
            }
        )

    status_counts = Counter(row["production_identity_status"] for row in rows)
    official_rows = [
        row for row in rows if row["official_filtered_events_after_filter"] != ""
    ]
    large_like_rows = [
        row for row in rows if row["event_scale_status"] == "large_production_like_candidate"
    ]
    official_to_large = [
        float(row["official_to_large_D0_xsec_ratio"])
        for row in official_rows
        if row["official_to_large_D0_xsec_ratio"] != ""
    ]
    candidate_to_official = [
        float(row["candidate_to_official_filtered_event_ratio"])
        for row in official_rows
        if row["candidate_to_official_filtered_event_ratio"] != ""
    ]
    candidate_large_delta = [
        float(row["candidate_large_D0_event_delta_fraction"])
        for row in rows
        if row["candidate_large_D0_event_delta_fraction"] != ""
    ]

    summary = {
        "accepted_scope_requested": (
            "Signal-MC production-identity reconciliation audit; not a final accepted "
            "manifest, generated denominator table, pThat weight table, or efficiency input."
        ),
        "audit_csv": rel(OUT_CSV),
        "dashboard_png": rel(OUT_DASHBOARD),
        "audit_rows": len(rows),
        "official_filtered_reference_rows": len(official_rows),
        "large_production_like_candidate_rows": len(large_like_rows),
        "pthat0_no_official_reference_rows": status_counts[
            "blocked_no_official_filtered_reference_for_pthat0"
        ],
        "large_vs_official_mismatch_rows": status_counts[
            "blocked_large_production_vs_official_filtered_1M_mismatch"
        ],
        "generic_plus_production_identity_rows": status_counts[
            "blocked_generic_substitution_plus_production_identity_unresolved"
        ],
        "min_official_to_large_D0_xsec_ratio": min(official_to_large),
        "max_official_to_large_D0_xsec_ratio": max(official_to_large),
        "min_candidate_to_official_filtered_event_ratio": min(candidate_to_official),
        "max_candidate_to_official_filtered_event_ratio": max(candidate_to_official),
        "max_candidate_large_D0_event_delta_fraction": max(candidate_large_delta),
        "promotion_status": PROMOTION_STATUS,
        "source_manifest_decision_csv": rel(MANIFEST_DECISION_CSV),
        "source_manifest_decision_csv_sha256": sha256(MANIFEST_DECISION_CSV),
        "source_manifest_decision_summary": rel(MANIFEST_DECISION_SUMMARY),
        "source_manifest_decision_summary_sha256": sha256(MANIFEST_DECISION_SUMMARY),
        "source_pthat_dataset_audit": rel(PTHAT_DATASET_AUDIT),
        "source_pthat_dataset_audit_sha256": sha256(PTHAT_DATASET_AUDIT),
        "source_pthat_stitching_summary": rel(PTHAT_STITCHING_SUMMARY),
        "source_pthat_stitching_summary_sha256": sha256(PTHAT_STITCHING_SUMMARY),
        "source_manifest_required_slots": manifest_summary["required_manifest_slots"],
        "source_manifest_approved_slots": manifest_summary["approved_final_manifest_slots"],
        "source_pthat_requires_reconciliation_rows": pthat_summary[
            "requires_reconciliation_rows"
        ],
        "remaining_blockers": [
            "This production-identity audit is legacy Spring23 pThat-route reconciliation evidence.",
            "The 2024 Twiki forced-D0 source manifest is the final official source route.",
            "BeamA pThat5/8 generic substitutions remain unapproved only for the legacy route.",
            "Generated-D0 denominators, selected numerators, D0 pT/y reweighting, and MC statistical uncertainties are still missing for the final 2024 Twiki route.",
        ],
    }
    return rows, summary


def build_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.5))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
    fig.suptitle(
        "Signal-MC Production-Identity Reconciliation Audit",
        fontsize=16,
        fontweight="bold",
    )

    labels = [str(row["manifest_slot_id"]).replace("Photon", "") for row in rows]
    x = np.arange(len(labels))
    candidate_to_large = [
        float(row["candidate_to_large_D0_event_ratio"])
        if row["candidate_to_large_D0_event_ratio"]
        else np.nan
        for row in rows
    ]
    candidate_to_official = [
        float(row["candidate_to_official_filtered_event_ratio"])
        if row["candidate_to_official_filtered_event_ratio"]
        else np.nan
        for row in rows
    ]

    ax = axes[0, 0]
    ax.bar(x - 0.18, candidate_to_large, width=0.35, color="#4f8a8b", label="candidate / 100M large-D0")
    ax.bar(x + 0.18, candidate_to_official, width=0.35, color="#c98243", label="candidate / 1M official")
    ax.axhline(1.0, color="#333333", linewidth=0.9, alpha=0.7)
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("event-count ratio, log scale")
    ax.set_title("Candidate event scale")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(fontsize=8)

    ax = axes[0, 1]
    official_rows = [row for row in rows if row["official_to_large_D0_xsec_ratio"]]
    official_labels = [
        str(row["manifest_slot_id"]).replace("Photon", "") for row in official_rows
    ]
    official_values = [
        float(row["official_to_large_D0_xsec_ratio"]) for row in official_rows
    ]
    colors = [
        "#7c6bb0"
        if row["candidate_dataset_role"] == "generic_dataset_substitution_candidate"
        else "#4f8a8b"
        for row in official_rows
    ]
    ax.bar(np.arange(len(official_rows)), official_values, color=colors)
    ax.set_xticks(np.arange(len(official_rows)))
    ax.set_xticklabels(official_labels, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("official effective xsec / large-D0 xsec")
    ax.set_title("Cross-section scale mismatch")
    ax.grid(True, axis="y", alpha=0.25)
    for index, value in enumerate(official_values):
        ax.text(index, value + 0.008, f"{value:.3f}", ha="center", fontsize=8)

    ax = axes[1, 0]
    status_order = [
        "blocked_no_official_filtered_reference_for_pthat0",
        "blocked_large_production_vs_official_filtered_1M_mismatch",
        "blocked_generic_substitution_plus_production_identity_unresolved",
    ]
    status_colors = {
        "blocked_no_official_filtered_reference_for_pthat0": "#d6a23a",
        "blocked_large_production_vs_official_filtered_1M_mismatch": "#c98243",
        "blocked_generic_substitution_plus_production_identity_unresolved": "#c35d5d",
    }
    status_labels = {
        "blocked_no_official_filtered_reference_for_pthat0": "pThat0 no official ref",
        "blocked_large_production_vs_official_filtered_1M_mismatch": "100M vs 1M mismatch",
        "blocked_generic_substitution_plus_production_identity_unresolved": "generic + identity",
    }
    counts = Counter(row["production_identity_status"] for row in rows)
    bar_labels = [status_labels[status] for status in status_order]
    values = [counts[status] for status in status_order]
    ax.bar(bar_labels, values, color=[status_colors[status] for status in status_order])
    ax.set_ylabel("manifest slots")
    ax.set_title("Production-identity blockers")
    ax.tick_params(axis="x", labelrotation=20)
    ax.grid(True, axis="y", alpha=0.25)
    for index, value in enumerate(values):
        ax.text(index, value + 0.08, str(value), ha="center", fontsize=9)

    ax = axes[1, 1]
    ax.axis("off")
    lines = [
        f"Audit rows: {summary['audit_rows']}",
        f"Official filtered refs: {summary['official_filtered_reference_rows']}",
        f"Large-production-like candidates: {summary['large_production_like_candidate_rows']}",
        f"pThat0 no official refs: {summary['pthat0_no_official_reference_rows']}",
        f"100M vs 1M mismatch rows: {summary['large_vs_official_mismatch_rows']}",
        f"Generic + identity rows: {summary['generic_plus_production_identity_rows']}",
        "",
        "Numerical scale:",
        (
            "official/large xsec ratio: "
            f"{summary['min_official_to_large_D0_xsec_ratio']:.3f}-"
            f"{summary['max_official_to_large_D0_xsec_ratio']:.3f}"
        ),
        (
            "candidate/official events: "
            f"{summary['min_candidate_to_official_filtered_event_ratio']:.1f}-"
            f"{summary['max_candidate_to_official_filtered_event_ratio']:.1f}"
        ),
        (
            "max candidate-vs-100M delta: "
            f"{100.0 * summary['max_candidate_large_D0_event_delta_fraction']:.2f}%"
        ),
        "",
        "Interpretation:",
        "The candidates match the 100M production scale,",
        "not the official 1M filtered denominator scale.",
        "This blocks final efficiencies until the accepted",
        "production identity and generated denominators are fixed.",
    ]
    ax.text(
        0.02,
        0.98,
        "\n".join(lines),
        va="top",
        fontsize=10,
        family="monospace",
        bbox={"facecolor": "#f6f6f6", "edgecolor": "#dddddd", "boxstyle": "round,pad=0.45"},
    )

    fig.text(
        0.02,
        0.02,
        (
            "This is a scale-reconciliation audit only. It does not select final files, "
            "compute pThat weights, or produce generated denominators."
        ),
        fontsize=9,
        color="#222222",
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.94))
    fig.savefig(OUT_DASHBOARD, dpi=180, facecolor="white", edgecolor="white", transparent=False)
    plt.close(fig)
    with Image.open(OUT_DASHBOARD) as image:
        image.convert("RGB").save(OUT_DASHBOARD)


def main() -> None:
    rows, summary = build_rows()
    write_csv(OUT_CSV, rows)
    build_dashboard(rows, summary)
    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
