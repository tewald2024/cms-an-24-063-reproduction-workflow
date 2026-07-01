#!/usr/bin/env python3
"""Audit generic pThat5/8 source leads against beam-labeled references.

The source-reconciliation probe found non-beam-labeled pThat5 and pThat8
datasets while broad BeamA searches returned no beam-labeled match. This audit
quantifies whether those generic leads are metadata-compatible with the same-
pThat BeamB references, while keeping the beam-identity decision blocked.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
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
SOURCE_DIR = RUN_DIR / "parallel_agents" / "mc_pthat_source_reconciliation"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_067_069"

SOURCE_SUMMARY = SOURCE_DIR / "mc_pthat_source_reconciliation_summary.json"
SOURCE_CANDIDATES = SOURCE_DIR / "mc_pthat_source_reconciliation_candidates.csv"
SOURCE_QUERIES = SOURCE_DIR / "mc_pthat_source_reconciliation_queries.csv"

OUT_CSV = DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_audit.csv"
OUT_SUMMARY = DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_summary.json"
OUT_DASHBOARD = PLOT_DIR / "mc_pthat_generic_candidate_compatibility_dashboard.png"

PROMOTION_STATUS = "generic_source_compatibility_only_not_final_mc_manifest"

COLUMNS = [
    "pthat_min_GeV",
    "missing_expected_beam",
    "missing_expected_dataset_status",
    "beam_labeled_zero_match_query_count",
    "generic_dataset",
    "generic_primary_dataset",
    "generic_processing_string",
    "generic_n_events",
    "generic_n_files",
    "generic_file_size_bytes",
    "generic_required_event_content_present_count",
    "generic_required_event_content_total",
    "generic_required_event_content_complete",
    "reference_dataset",
    "reference_beam",
    "reference_n_events",
    "reference_n_files",
    "reference_file_size_bytes",
    "event_count_ratio_generic_to_reference",
    "file_count_ratio_generic_to_reference",
    "size_ratio_generic_to_reference",
    "event_count_relative_delta",
    "same_processing_string_as_reference",
    "same_data_tier_as_reference",
    "generic_dataset_has_beam_label",
    "compatibility_status",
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


def as_int(row: dict[str, str], key: str) -> int:
    return int(float(row[key]))


def fmt(value: float) -> str:
    return f"{value:.10g}"


def has_beam_label(primary_dataset: str) -> bool:
    return "PhotonBeamA" in primary_dataset or "PhotonBeamB" in primary_dataset


def row_status(
    generic: dict[str, str],
    reference: dict[str, str],
    event_rel_delta: float,
) -> str:
    content_complete = generic["required_event_content_present_count"] == generic[
        "required_event_content_total"
    ]
    metadata_match = (
        generic["processing_string"] == reference["processing_string"]
        and generic["data_tier"] == reference["data_tier"]
        and event_rel_delta < 0.02
    )
    if metadata_match and content_complete and not has_beam_label(generic["primary_dataset"]):
        return "metadata_compatible_but_beam_identity_unresolved"
    return "not_compatible_or_insufficient_metadata"


def build_rows() -> tuple[list[dict[str, object]], dict[str, object]]:
    source_summary = json.loads(SOURCE_SUMMARY.read_text())
    candidates = read_csv(SOURCE_CANDIDATES)
    queries = read_csv(SOURCE_QUERIES)

    generic_by_pthat = {
        as_int(row, "pthat_min_GeV"): row
        for row in candidates
        if row["candidate_role"] == "generic_replacement_candidate"
    }
    reference_by_pthat = {
        as_int(row, "pthat_min_GeV"): row
        for row in candidates
        if row["candidate_role"] == "beam_labeled_reference" and row["beam"] == "PhotonBeamB"
    }
    zero_match_by_pthat = {
        pthat: sum(
            1
            for row in queries
            if row["role"] == "expected_beam_labeled_missing"
            and row["beam"] == "PhotonBeamA"
            and as_int(row, "pthat_min_GeV") == pthat
            and int(row["matched_dataset_count"]) == 0
        )
        for pthat in [5, 8]
    }

    rows: list[dict[str, object]] = []
    for pthat in [5, 8]:
        generic = generic_by_pthat[pthat]
        reference = reference_by_pthat[pthat]
        generic_events = as_int(generic, "n_events")
        reference_events = as_int(reference, "n_events")
        generic_files = as_int(generic, "n_files")
        reference_files = as_int(reference, "n_files")
        generic_size = as_int(generic, "file_size_bytes")
        reference_size = as_int(reference, "file_size_bytes")
        event_ratio = generic_events / reference_events
        file_ratio = generic_files / reference_files
        size_ratio = generic_size / reference_size
        event_rel_delta = abs(generic_events - reference_events) / reference_events
        content_complete = generic["required_event_content_present_count"] == generic[
            "required_event_content_total"
        ]
        status = row_status(generic, reference, event_rel_delta)

        rows.append(
            {
                "pthat_min_GeV": pthat,
                "missing_expected_beam": "PhotonBeamA",
                "missing_expected_dataset_status": "beam_labeled_das_zero_match",
                "beam_labeled_zero_match_query_count": zero_match_by_pthat[pthat],
                "generic_dataset": generic["dataset"],
                "generic_primary_dataset": generic["primary_dataset"],
                "generic_processing_string": generic["processing_string"],
                "generic_n_events": generic_events,
                "generic_n_files": generic_files,
                "generic_file_size_bytes": generic_size,
                "generic_required_event_content_present_count": generic[
                    "required_event_content_present_count"
                ],
                "generic_required_event_content_total": generic["required_event_content_total"],
                "generic_required_event_content_complete": str(content_complete).lower(),
                "reference_dataset": reference["dataset"],
                "reference_beam": reference["beam"],
                "reference_n_events": reference_events,
                "reference_n_files": reference_files,
                "reference_file_size_bytes": reference_size,
                "event_count_ratio_generic_to_reference": fmt(event_ratio),
                "file_count_ratio_generic_to_reference": fmt(file_ratio),
                "size_ratio_generic_to_reference": fmt(size_ratio),
                "event_count_relative_delta": fmt(event_rel_delta),
                "same_processing_string_as_reference": str(
                    generic["processing_string"] == reference["processing_string"]
                ).lower(),
                "same_data_tier_as_reference": str(
                    generic["data_tier"] == reference["data_tier"]
                ).lower(),
                "generic_dataset_has_beam_label": str(
                    has_beam_label(generic["primary_dataset"])
                ).lower(),
                "compatibility_status": status,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Generic source is metadata/content compatible with the BeamB reference, "
                    "but it has no PhotonBeamA/PhotonBeamB label and is not an approved "
                    "replacement for the missing PhotonBeamA dataset."
                ),
                "next_action": (
                    "Reviewer must decide whether the generic source can replace or be split "
                    "into the missing PhotonBeamA pThat row; if accepted, build the full "
                    "file manifest and generated-D0 denominator/selected-numerator products."
                ),
            }
        )

    summary = {
        "accepted_scope_requested": (
            "Generic pThat5/8 source-compatibility audit against BeamB references; "
            "not a final MC manifest or replacement approval."
        ),
        "source_reconciliation_summary": rel(SOURCE_SUMMARY),
        "source_reconciliation_summary_sha256": sha256(SOURCE_SUMMARY),
        "source_reconciliation_candidates_csv": rel(SOURCE_CANDIDATES),
        "source_reconciliation_candidates_csv_sha256": sha256(SOURCE_CANDIDATES),
        "source_reconciliation_queries_csv": rel(SOURCE_QUERIES),
        "source_reconciliation_queries_csv_sha256": sha256(SOURCE_QUERIES),
        "source_reconciliation_promotion_status": source_summary["promotion_status"],
        "audit_csv": rel(OUT_CSV),
        "dashboard_png": rel(OUT_DASHBOARD),
        "audit_rows": len(rows),
        "metadata_compatible_rows": sum(
            1
            for row in rows
            if row["compatibility_status"]
            == "metadata_compatible_but_beam_identity_unresolved"
        ),
        "complete_event_content_rows": sum(
            1 for row in rows if row["generic_required_event_content_complete"] == "true"
        ),
        "generic_replacement_candidate_rows": len(generic_by_pthat),
        "beamA_zero_match_query_rows": sum(zero_match_by_pthat.values()),
        "unapproved_replacement_rows": sum(
            1 for row in rows if row["generic_dataset_has_beam_label"] == "false"
        ),
        "max_event_count_relative_delta": max(
            float(row["event_count_relative_delta"]) for row in rows
        ),
        "max_file_count_relative_delta": max(
            abs(float(row["file_count_ratio_generic_to_reference"]) - 1.0)
            for row in rows
        ),
        "max_size_relative_delta": max(
            abs(float(row["size_ratio_generic_to_reference"]) - 1.0) for row in rows
        ),
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": [
            "Generic pThat5/8 datasets have no beam label and are not approved PhotonBeamA replacements.",
            "This is legacy Spring23 pThat-route reconciliation evidence, not the active 2024 Twiki source manifest.",
            "Generated-D0 denominators, selected numerators, D0 pT/y reweighting, and MC statistical uncertainties remain missing for the final 2024 Twiki route.",
        ],
    }
    return rows, summary


def build_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    labels = [f"pThat{row['pthat_min_GeV']}" for row in rows]
    generic_events = [float(row["generic_n_events"]) / 1e6 for row in rows]
    reference_events = [float(row["reference_n_events"]) / 1e6 for row in rows]
    rel_deltas = [100.0 * float(row["event_count_relative_delta"]) for row in rows]

    fig, axes = plt.subplots(2, 2, figsize=(14.5, 9.2))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
    fig.suptitle("Generic pThat5/8 Candidate Compatibility Audit", fontsize=16, fontweight="bold")

    ax = axes[0, 0]
    x = np.arange(len(labels))
    width = 0.34
    ax.bar(x - width / 2, generic_events, width, label="generic source", color="#4f8a8b")
    ax.bar(x + width / 2, reference_events, width, label="BeamB reference", color="#7c6bb0")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("DAS events (millions)")
    ax.set_title("Event-count compatibility")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(fontsize=8)
    for i, value in enumerate(rel_deltas):
        ax.text(i, max(generic_events[i], reference_events[i]) + 1.2, f"delta {value:.2f}%", ha="center", fontsize=8)

    ax = axes[0, 1]
    metrics = [
        ("same proc.", sum(row["same_processing_string_as_reference"] == "true" for row in rows)),
        ("same tier", sum(row["same_data_tier_as_reference"] == "true" for row in rows)),
        ("8/8 content", sum(row["generic_required_event_content_complete"] == "true" for row in rows)),
        ("beam label", sum(row["generic_dataset_has_beam_label"] == "true" for row in rows)),
    ]
    ax.bar([name for name, _ in metrics], [value for _, value in metrics], color=["#3b7f5a", "#3b7f5a", "#3b7f5a", "#c35d5d"])
    ax.set_ylim(0, len(rows) + 0.6)
    ax.set_ylabel("rows passing")
    ax.set_title("Metadata and content gates")
    ax.grid(True, axis="y", alpha=0.25)
    for i, (_, value) in enumerate(metrics):
        ax.text(i, value + 0.08, f"{value}/{len(rows)}", ha="center", fontsize=9)

    ax = axes[1, 0]
    gate_labels = [
        "BeamA zero-match",
        "generic found",
        "content ok",
        "metadata ok",
        "beam identity",
        "final manifest",
    ]
    gate_values = [
        summary["beamA_zero_match_query_rows"],
        summary["generic_replacement_candidate_rows"],
        summary["complete_event_content_rows"],
        summary["metadata_compatible_rows"],
        0,
        0,
    ]
    gate_colors = ["#c35d5d", "#3b7f5a", "#3b7f5a", "#3b7f5a", "#c35d5d", "#c35d5d"]
    ax.bar(gate_labels, gate_values, color=gate_colors)
    ax.set_ylim(0, max(gate_values) + 1)
    ax.set_title("Replacement-decision gate")
    ax.set_ylabel("rows or gate state")
    ax.tick_params(axis="x", labelrotation=25)
    ax.grid(True, axis="y", alpha=0.25)
    for i, value in enumerate(gate_values):
        label = str(value) if value else "blocked"
        ax.text(i, max(value, 0.25) + 0.12, label, ha="center", fontsize=8)

    ax = axes[1, 1]
    ax.axis("off")
    lines = [
        f"Audit rows: {summary['audit_rows']}",
        f"Metadata-compatible rows: {summary['metadata_compatible_rows']}",
        f"Complete event-content rows: {summary['complete_event_content_rows']}",
        f"Unapproved replacement rows: {summary['unapproved_replacement_rows']}",
        f"Max event-count delta vs BeamB: {summary['max_event_count_relative_delta']:.4f}",
        "",
        "Interpretation:",
        "The generic pThat5/8 datasets look metadata-compatible",
        "with same-pThat BeamB references, and the representative",
        "EDM-product checks are complete. They still lack a beam label",
        "and are not approved PhotonBeamA replacements.",
        "",
        "Status: compatibility evidence only; final MC efficiencies",
        "remain blocked on the accepted manifest and denominators.",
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
            "This audit narrows the missing BeamA pThat5/8 source question. "
            "It does not authorize generic samples as final replacements or compute MC weights."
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
