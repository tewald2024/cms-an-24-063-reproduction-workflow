#!/usr/bin/env python3
"""Build a non-promoted decision audit for the signal-MC manifest.

The final event/D0 efficiency stack needs an accepted file manifest.  This
script turns the current DAS, pThat, and generic-compatibility evidence into an
eight-slot decision matrix for the BeamA/B pThat0/2/5/8 signal-MC inputs.  It
does not approve substitutions, compute pThat weights, or produce efficiencies.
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
PLOT_DIR = WORKDIR / "plots" / "figure_067_069"
NOTE_DIR = WORKDIR / "output" / "analysis_note"

DAS_MANIFEST = RUN_DIR / "das_manifests" / "real_das_dataset_manifest.csv"
PTHAT_DATASET_AUDIT = NOTE_DIR / "final_mc_pthat_dataset_audit.csv"
PTHAT_STITCHING_SUMMARY = NOTE_DIR / "final_mc_pthat_stitching_audit_summary.json"
GENERIC_COMPATIBILITY_CSV = DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_audit.csv"
GENERIC_COMPATIBILITY_SUMMARY = DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_summary.json"
SOURCE_RECONCILIATION_SUMMARY = (
    RUN_DIR
    / "parallel_agents"
    / "mc_pthat_source_reconciliation"
    / "mc_pthat_source_reconciliation_summary.json"
)

OUT_CSV = DERIVED_DIR / "signal_mc_manifest_decision_audit.csv"
OUT_SUMMARY = DERIVED_DIR / "signal_mc_manifest_decision_summary.json"
OUT_DASHBOARD = PLOT_DIR / "signal_mc_manifest_decision_dashboard.png"

PROMOTION_STATUS = "signal_mc_manifest_decision_only_not_final_efficiency_input"

COLUMNS = [
    "manifest_slot_id",
    "required_beam",
    "pthat_min_GeV",
    "required_analysis_role",
    "contract_large_D0_xsec_mb",
    "contract_large_D0_events_each_note",
    "official_filtered_effective_xsec_pb",
    "official_filtered_events_after_filter",
    "beam_labeled_dataset_status",
    "beam_labeled_dataset",
    "candidate_dataset_role",
    "candidate_dataset",
    "candidate_primary_dataset",
    "candidate_processing_string",
    "candidate_data_tier",
    "candidate_n_files",
    "candidate_n_events",
    "candidate_file_size_bytes",
    "candidate_site_locations",
    "candidate_xrootd_first_file_status",
    "candidate_event_content_status",
    "generic_compatibility_status",
    "generic_event_count_relative_delta_vs_BeamB",
    "manifest_decision_status",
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


def as_int(value: str) -> int:
    if not value:
        return 0
    return int(float(value))


def fmt_float(value: str) -> str:
    return value if value else ""


def candidate_role_for(slot: dict[str, str], generic_candidate: dict[str, str] | None) -> str:
    if slot["das_dataset_status"] != "missing":
        return "beam_labeled_dataset_candidate"
    if generic_candidate:
        return "generic_dataset_substitution_candidate"
    return "no_candidate_dataset"


def event_content_status(slot: dict[str, str], generic_candidate: dict[str, str] | None) -> str:
    if generic_candidate:
        return (
            f"complete_{generic_candidate['generic_required_event_content_present_count']}_of_"
            f"{generic_candidate['generic_required_event_content_total']}"
        )
    if slot["pthat_min_GeV"] == "2" and slot["beam"] == "PhotonBeamA":
        return "representative_branch_probe_exists"
    return "not_checked_for_this_manifest_slot"


def decision_for(slot: dict[str, str], generic_candidate: dict[str, str] | None) -> tuple[str, str, str]:
    pthat = int(float(slot["pthat_min_GeV"]))
    if pthat == 0:
        return (
            "blocked_contract_role_large_D0_lead_only",
            "pThat0 appears only in the large-D0 contract metadata; the official D0-filtered table has no pThat0 row.",
            "Reviewer must decide how pThat0 large-D0 production participates in the final manifest and denominator definitions.",
        )
    if slot["das_dataset_status"] == "missing" and generic_candidate:
        return (
            "blocked_generic_substitution_requires_reviewer_decision",
            "The beam-labeled PhotonBeamA dataset is absent, and the generic candidate is not approved as a beam replacement.",
            "Reviewer must approve, reject, or split the generic source before full file-manifest and denominator production.",
        )
    if slot["das_dataset_status"] == "missing":
        return (
            "blocked_missing_beam_labeled_dataset",
            "No beam-labeled dataset and no generic substitution candidate are available for this slot.",
            "Locate an accepted dataset or update the contract manifest before efficiency production.",
        )
    if slot["input_audit_status"] == "requires_reconciliation":
        return (
            "blocked_production_identity_reconciliation_required",
            "DAS event count is large-production scale while the official filtered contract table records a 1M-event denominator.",
            "Reconcile the selected production with contract cross sections, filter efficiencies, and generated-D0 denominator definitions.",
        )
    return (
        "blocked_unreviewed_manifest_slot",
        "The candidate exists but has not been reviewed as part of an accepted final signal-MC manifest.",
        "Review the slot together with cross sections, filter efficiencies, generated denominators, and selection numerators.",
    )


def build_rows() -> tuple[list[dict[str, object]], dict[str, object]]:
    slots = read_csv(PTHAT_DATASET_AUDIT)
    das_rows = {row["dataset"]: row for row in read_csv(DAS_MANIFEST)}
    generic_rows = {
        (row["missing_expected_beam"], row["pthat_min_GeV"]): row
        for row in read_csv(GENERIC_COMPATIBILITY_CSV)
    }
    pthat_summary = json.loads(PTHAT_STITCHING_SUMMARY.read_text())
    generic_summary = json.loads(GENERIC_COMPATIBILITY_SUMMARY.read_text())
    source_reconciliation = json.loads(SOURCE_RECONCILIATION_SUMMARY.read_text())

    rows: list[dict[str, object]] = []
    for slot in slots:
        beam = slot["beam"]
        pthat = slot["pthat_min_GeV"]
        generic_candidate = generic_rows.get((beam, pthat))
        role = candidate_role_for(slot, generic_candidate)
        candidate_dataset = (
            generic_candidate["generic_dataset"]
            if generic_candidate
            else slot["das_dataset"]
        )
        candidate_manifest = das_rows.get(candidate_dataset, {})
        decision_status, blocking_gap, next_action = decision_for(slot, generic_candidate)
        candidate_primary = (
            generic_candidate["generic_primary_dataset"]
            if generic_candidate
            else candidate_manifest.get("primary_dataset", "")
        )
        candidate_processing = (
            generic_candidate["generic_processing_string"]
            if generic_candidate
            else candidate_manifest.get("processing_string", "")
        )
        candidate_data_tier = candidate_manifest.get("data_tier", "")
        if generic_candidate and not candidate_data_tier:
            candidate_data_tier = "MINIAODSIM"

        rows.append(
            {
                "manifest_slot_id": f"{beam}_pThat{pthat}",
                "required_beam": beam,
                "pthat_min_GeV": pthat,
                "required_analysis_role": "large_D0_signal_MC_manifest_slot",
                "contract_large_D0_xsec_mb": fmt_float(slot["large_D0_xsec_mb"]),
                "contract_large_D0_events_each_note": fmt_float(
                    slot["large_D0_events_each_note"]
                ),
                "official_filtered_effective_xsec_pb": fmt_float(
                    slot["official_filtered_effective_xsec_pb"]
                ),
                "official_filtered_events_after_filter": fmt_float(
                    slot["official_filtered_events_after_filter"]
                ),
                "beam_labeled_dataset_status": slot["das_dataset_status"],
                "beam_labeled_dataset": slot["das_dataset"],
                "candidate_dataset_role": role,
                "candidate_dataset": candidate_dataset,
                "candidate_primary_dataset": candidate_primary,
                "candidate_processing_string": candidate_processing,
                "candidate_data_tier": candidate_data_tier,
                "candidate_n_files": (
                    generic_candidate["generic_n_files"]
                    if generic_candidate
                    else candidate_manifest.get("n_files", "")
                ),
                "candidate_n_events": (
                    generic_candidate["generic_n_events"]
                    if generic_candidate
                    else candidate_manifest.get("n_events", "")
                ),
                "candidate_file_size_bytes": (
                    generic_candidate["generic_file_size_bytes"]
                    if generic_candidate
                    else candidate_manifest.get("file_size", "")
                ),
                "candidate_site_locations": candidate_manifest.get("site_locations", ""),
                "candidate_xrootd_first_file_status": candidate_manifest.get(
                    "xrootd_stat_first_file", ""
                ),
                "candidate_event_content_status": event_content_status(
                    slot, generic_candidate
                ),
                "generic_compatibility_status": (
                    generic_candidate["compatibility_status"] if generic_candidate else ""
                ),
                "generic_event_count_relative_delta_vs_BeamB": (
                    generic_candidate["event_count_relative_delta"]
                    if generic_candidate
                    else ""
                ),
                "manifest_decision_status": decision_status,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": blocking_gap,
                "next_action": next_action,
            }
        )

    status_counts = Counter(row["manifest_decision_status"] for row in rows)
    role_counts = Counter(row["candidate_dataset_role"] for row in rows)
    xrootd_ok_slots = sum(
        1 for row in rows if row["candidate_xrootd_first_file_status"] == "ok"
    )
    summary = {
        "accepted_scope_requested": (
            "Signal-MC manifest decision audit from DAS, pThat stitching, and generic "
            "compatibility evidence; not a final accepted manifest, denominator table, "
            "or efficiency input."
        ),
        "audit_csv": rel(OUT_CSV),
        "dashboard_png": rel(OUT_DASHBOARD),
        "required_manifest_slots": len(rows),
        "approved_final_manifest_slots": 0,
        "beam_labeled_candidate_slots": role_counts["beam_labeled_dataset_candidate"],
        "generic_substitution_candidate_slots": role_counts[
            "generic_dataset_substitution_candidate"
        ],
        "no_candidate_slots": role_counts["no_candidate_dataset"],
        "contract_role_blocked_slots": status_counts[
            "blocked_contract_role_large_D0_lead_only"
        ],
        "production_identity_blocked_slots": status_counts[
            "blocked_production_identity_reconciliation_required"
        ],
        "generic_substitution_blocked_slots": status_counts[
            "blocked_generic_substitution_requires_reviewer_decision"
        ],
        "xrootd_first_file_ok_slots": xrootd_ok_slots,
        "representative_event_content_complete_generic_slots": sum(
            1
            for row in rows
            if str(row["candidate_event_content_status"]).startswith("complete_")
        ),
        "promotion_status": PROMOTION_STATUS,
        "source_das_manifest": rel(DAS_MANIFEST),
        "source_das_manifest_sha256": sha256(DAS_MANIFEST),
        "source_pthat_dataset_audit": rel(PTHAT_DATASET_AUDIT),
        "source_pthat_dataset_audit_sha256": sha256(PTHAT_DATASET_AUDIT),
        "source_pthat_stitching_summary": rel(PTHAT_STITCHING_SUMMARY),
        "source_pthat_stitching_summary_sha256": sha256(PTHAT_STITCHING_SUMMARY),
        "source_generic_compatibility_summary": rel(GENERIC_COMPATIBILITY_SUMMARY),
        "source_generic_compatibility_summary_sha256": sha256(
            GENERIC_COMPATIBILITY_SUMMARY
        ),
        "source_reconciliation_summary": rel(SOURCE_RECONCILIATION_SUMMARY),
        "source_reconciliation_summary_sha256": sha256(SOURCE_RECONCILIATION_SUMMARY),
        "source_reconciliation_beamA_zero_match_queries": source_reconciliation[
            "beamA_missing_zero_match_query_rows"
        ],
        "source_reconciliation_generic_candidate_rows": source_reconciliation[
            "generic_replacement_candidate_rows"
        ],
        "source_generic_compatibility_metadata_rows": generic_summary[
            "metadata_compatible_rows"
        ],
        "source_pthat_missing_beam_labeled_datasets": pthat_summary[
            "missing_beam_labeled_datasets"
        ],
        "remaining_blockers": [
            "This legacy Spring23 pThat-route decision audit has zero approved final-efficiency slots.",
            "The 2024 Twiki forced-D0 source manifest is the final official source route.",
            "BeamA pThat5/8 generic replacement and beam-splitting questions remain legacy-route reconciliation items.",
            "Full generated-D0 denominators, selected numerators, D0 pT/y reweighting, and MC statistical uncertainties are still missing for the final 2024 Twiki route.",
        ],
    }
    return rows, summary


def build_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.5))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
    fig.suptitle("Signal-MC Manifest Decision Audit", fontsize=16, fontweight="bold")

    status_order = [
        "blocked_contract_role_large_D0_lead_only",
        "blocked_production_identity_reconciliation_required",
        "blocked_generic_substitution_requires_reviewer_decision",
        "blocked_missing_beam_labeled_dataset",
        "blocked_unreviewed_manifest_slot",
    ]
    status_colors = {
        "blocked_contract_role_large_D0_lead_only": "#d6a23a",
        "blocked_production_identity_reconciliation_required": "#c98243",
        "blocked_generic_substitution_requires_reviewer_decision": "#c35d5d",
        "blocked_missing_beam_labeled_dataset": "#8f3f4c",
        "blocked_unreviewed_manifest_slot": "#8a8a8a",
    }
    status_labels = {
        "blocked_contract_role_large_D0_lead_only": "pThat0 role",
        "blocked_production_identity_reconciliation_required": "prod. identity",
        "blocked_generic_substitution_requires_reviewer_decision": "generic decision",
        "blocked_missing_beam_labeled_dataset": "missing",
        "blocked_unreviewed_manifest_slot": "unreviewed",
    }

    ax = axes[0, 0]
    pthats = ["0", "2", "5", "8"]
    beams = ["PhotonBeamA", "PhotonBeamB"]
    status_to_value = {status: index for index, status in enumerate(status_order)}
    grid = np.zeros((len(beams), len(pthats)))
    for row in rows:
        y = beams.index(str(row["required_beam"]))
        x = pthats.index(str(row["pthat_min_GeV"]))
        grid[y, x] = status_to_value[str(row["manifest_decision_status"])]
    cmap = plt.matplotlib.colors.ListedColormap(
        [status_colors[status] for status in status_order]
    )
    norm = plt.matplotlib.colors.BoundaryNorm(
        np.arange(-0.5, len(status_order) + 0.5), cmap.N
    )
    ax.imshow(grid, cmap=cmap, norm=norm, aspect="auto")
    ax.set_xticks(np.arange(len(pthats)))
    ax.set_xticklabels([f"pThat{p}" for p in pthats])
    ax.set_yticks(np.arange(len(beams)))
    ax.set_yticklabels(beams)
    ax.set_title("Required manifest slots")
    ax.tick_params(length=0)
    for row in rows:
        y = beams.index(str(row["required_beam"]))
        x = pthats.index(str(row["pthat_min_GeV"]))
        label = status_labels[str(row["manifest_decision_status"])]
        ax.text(x, y, label, ha="center", va="center", fontsize=8, color="white")

    ax = axes[0, 1]
    counts = Counter(row["manifest_decision_status"] for row in rows)
    labels = [status_labels[status] for status in status_order if counts[status]]
    values = [counts[status] for status in status_order if counts[status]]
    colors = [status_colors[status] for status in status_order if counts[status]]
    ax.bar(labels, values, color=colors)
    ax.set_ylim(0, max(values) + 1)
    ax.set_ylabel("manifest slots")
    ax.set_title("Blocked decision categories")
    ax.tick_params(axis="x", labelrotation=20)
    ax.grid(True, axis="y", alpha=0.25)
    for i, value in enumerate(values):
        ax.text(i, value + 0.08, str(value), ha="center", fontsize=9)

    ax = axes[1, 0]
    labels = [str(row["manifest_slot_id"]).replace("Photon", "") for row in rows]
    events = [
        float(row["candidate_n_events"]) / 1e6 if row["candidate_n_events"] else 0.0
        for row in rows
    ]
    colors = [
        "#4f8a8b"
        if row["candidate_dataset_role"] == "beam_labeled_dataset_candidate"
        else "#7c6bb0"
        for row in rows
    ]
    ax.bar(np.arange(len(labels)), events, color=colors)
    ax.set_xticks(np.arange(len(labels)))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("candidate DAS events (millions)")
    ax.set_title("Candidate event counts by required slot")
    ax.grid(True, axis="y", alpha=0.25)
    ax.text(
        0.02,
        0.95,
        "teal: beam-labeled candidate\npurple: generic substitution candidate",
        transform=ax.transAxes,
        va="top",
        fontsize=8,
        bbox={"facecolor": "white", "edgecolor": "#dddddd", "alpha": 0.85},
    )

    ax = axes[1, 1]
    ax.axis("off")
    lines = [
        f"Required slots: {summary['required_manifest_slots']}",
        f"Approved final slots: {summary['approved_final_manifest_slots']}",
        f"Beam-labeled candidate slots: {summary['beam_labeled_candidate_slots']}",
        f"Generic substitution slots: {summary['generic_substitution_candidate_slots']}",
        f"First-file XRootD ok slots: {summary['xrootd_first_file_ok_slots']}",
        "",
        "Interpretation:",
        "The eight pThat/beam slots can now be reviewed",
        "as a manifest decision matrix. None are promoted.",
        "The generic pThat5/8 candidates reduce the search",
        "ambiguity, but they do not settle beam identity.",
        "",
        "Still missing:",
        "accepted file manifest, generated-D0 denominators,",
        "selected numerators, stitching weights, reweighting,",
        "and MC statistical uncertainties.",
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
            "This is a reviewer decision audit only. It does not authorize any dataset, "
            "compute pThat weights, or produce efficiency inputs."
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
