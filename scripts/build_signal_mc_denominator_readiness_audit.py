#!/usr/bin/env python3
"""Build a signal-MC denominator production-readiness audit.

The final event- and D0-efficiency maps need accepted generated-D0 denominator
and selected-numerator sidecars.  The existing manifest audits identify source
and production-identity blockers; this script turns those blockers into an
operational per-manifest-slot readiness table.  It does not approve any MC
source, compute efficiencies, or promote final correction-stack inputs.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import textwrap
from collections import Counter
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
BRANCH_PROBE_DIR = RUN_DIR / "branch_probes"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_067_069"

MANIFEST_DECISION_CSV = DERIVED_DIR / "signal_mc_manifest_decision_audit.csv"
MANIFEST_DECISION_SUMMARY = DERIVED_DIR / "signal_mc_manifest_decision_summary.json"
PRODUCTION_IDENTITY_CSV = DERIVED_DIR / "signal_mc_production_identity_reconciliation_audit.csv"
PRODUCTION_IDENTITY_SUMMARY = DERIVED_DIR / "signal_mc_production_identity_reconciliation_summary.json"
PTHAT_DATASET_AUDIT = NOTE_DIR / "final_mc_pthat_dataset_audit.csv"
PTHAT_STITCHING_SUMMARY = NOTE_DIR / "final_mc_pthat_stitching_audit_summary.json"
GENERIC_COMPATIBILITY_CSV = DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_audit.csv"
GENERIC_COMPATIBILITY_SUMMARY = DERIVED_DIR / "mc_pthat_generic_candidate_compatibility_summary.json"
EDM_CONTENT_SUMMARY = BRANCH_PROBE_DIR / "edm_content_probe_summary.json"
LOCAL_EVENT_EFF_SUMMARY = DERIVED_DIR / "local_pthat0_event_efficiency_diagnostic_summary.json"
LOCAL_D0_RECO_SUMMARY = DERIVED_DIR / "local_pthat0_d0_reco_efficiency_diagnostic_summary.json"

OUT_CSV = DERIVED_DIR / "signal_mc_denominator_readiness_audit.csv"
OUT_SUMMARY = DERIVED_DIR / "signal_mc_denominator_readiness_summary.json"
OUT_DASHBOARD = PLOT_DIR / "signal_mc_denominator_readiness_dashboard.png"

PROMOTION_STATUS = "signal_mc_denominator_readiness_only_not_final_efficiency_input"

COLUMNS = [
    "manifest_slot_id",
    "required_beam",
    "pthat_min_GeV",
    "candidate_dataset_role",
    "candidate_dataset",
    "candidate_xrootd_first_file_status",
    "manifest_decision_status",
    "production_identity_status",
    "candidate_to_large_D0_event_ratio",
    "candidate_to_official_filtered_event_ratio",
    "official_to_large_D0_xsec_ratio",
    "edm_content_evidence_status",
    "required_signal_content_present",
    "required_signal_content_total",
    "has_gen_particles",
    "has_packed_pf_candidates",
    "has_lost_tracks",
    "has_trigger_results",
    "has_heavyion",
    "denominator_production_state",
    "selected_numerator_state",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

REQUIRED_CONTENT_KEYS = [
    "contains_genparticles",
    "contains_packedpfcandidates",
    "contains_losttracks",
    "contains_triggerresults",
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


def read_json(path: Path) -> object:
    return json.loads(path.read_text())


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def as_float(value: str | None) -> float | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    return float(value)


def fmt(value: float | None, digits: int = 12) -> str:
    if value is None:
        return ""
    return f"{value:.{digits}g}"


def bool_text(value: bool) -> str:
    return str(bool(value)).lower()


def edm_by_dataset() -> dict[str, dict[str, object]]:
    rows = read_json(EDM_CONTENT_SUMMARY)
    if not isinstance(rows, list):
        raise ValueError("edm_content_probe_summary.json must contain a list")
    out: dict[str, dict[str, object]] = {}
    for row in rows:
        if isinstance(row, dict) and row.get("dataset"):
            out[str(row["dataset"])] = row
    return out


def generic_content_by_dataset() -> dict[str, dict[str, str]]:
    return {row["generic_dataset"]: row for row in read_csv(GENERIC_COMPATIBILITY_CSV)}


def content_evidence(
    manifest_row: dict[str, str],
    edm_rows: dict[str, dict[str, object]],
    generic_rows: dict[str, dict[str, str]],
) -> tuple[str, dict[str, bool], int]:
    dataset = manifest_row["candidate_dataset"]
    edm_row = edm_rows.get(dataset)
    if edm_row and edm_row.get("status") == "ok":
        checks_raw = edm_row.get("checks", {})
        if not isinstance(checks_raw, dict):
            checks_raw = {}
        checks = {key: bool(checks_raw.get(key, False)) for key in REQUIRED_CONTENT_KEYS}
        checks["contains_heavyion"] = bool(checks_raw.get("contains_heavyion", False))
        present = sum(checks[key] for key in REQUIRED_CONTENT_KEYS)
        return "edm_content_probe_ok", checks, present

    generic_row = generic_rows.get(dataset)
    if generic_row and generic_row.get("generic_required_event_content_complete") == "true":
        checks = {key: True for key in REQUIRED_CONTENT_KEYS}
        checks["contains_heavyion"] = False
        return "generic_compatibility_content_complete", checks, len(REQUIRED_CONTENT_KEYS)

    checks = {key: False for key in REQUIRED_CONTENT_KEYS}
    checks["contains_heavyion"] = False
    return "not_checked_for_manifest_slot", checks, 0


def states_for(
    manifest_row: dict[str, str],
    identity_row: dict[str, str],
    content_status: str,
    present_content: int,
) -> tuple[str, str, str, str]:
    decision = manifest_row["manifest_decision_status"]
    identity = identity_row["production_identity_status"]
    role = manifest_row["candidate_dataset_role"]
    pthat = manifest_row["pthat_min_GeV"]

    if pthat == "0":
        return (
            "blocked_pthat0_contract_role_undefined",
            "blocked_pthat0_contract_role_undefined",
            "pThat0 has a large-D0 source candidate but no official filtered denominator row or accepted final role.",
            "Decide whether pThat0 participates in the final denominator scheme before producing sidecars.",
        )
    if role == "generic_dataset_substitution_candidate":
        return (
            "blocked_generic_beam_substitution_unapproved",
            "blocked_generic_beam_substitution_unapproved",
            "The generic pThat source has useful content evidence but is not approved as a PhotonBeamA replacement.",
            "Approve, reject, or split the generic source before running denominator and numerator production.",
        )
    if "large_production_vs_official" in identity:
        return (
            "blocked_large_production_identity_unresolved",
            "blocked_large_production_identity_unresolved",
            "The candidate dataset is 100M-scale while the official filtered table records a 1M-event denominator.",
            "Reconcile the production identity and denominator scale before final efficiency production.",
        )
    if present_content == len(REQUIRED_CONTENT_KEYS) and content_status != "not_checked_for_manifest_slot":
        return (
            "partial_content_ready_manifest_unapproved",
            "partial_content_ready_manifest_unapproved",
            "Required signal-MC content is visible, but the manifest slot is not reviewer-approved.",
            "Freeze the manifest slot and then produce denominator/numerator sidecars with provenance.",
        )
    if "blocked" in decision:
        return (
            "blocked_manifest_decision_unresolved",
            "blocked_manifest_decision_unresolved",
            "The manifest decision audit still blocks this slot.",
            "Resolve the manifest decision before final denominator or numerator production.",
        )
    return (
        "blocked_no_content_probe_for_slot",
        "blocked_no_content_probe_for_slot",
        "No required-content probe exists for this manifest slot.",
        "Run an EDM/content probe on an accepted representative file for this slot.",
    )


def build_rows() -> list[dict[str, object]]:
    manifest_rows = read_csv(MANIFEST_DECISION_CSV)
    identity_rows = {row["manifest_slot_id"]: row for row in read_csv(PRODUCTION_IDENTITY_CSV)}
    edm_rows = edm_by_dataset()
    generic_rows = generic_content_by_dataset()
    rows: list[dict[str, object]] = []
    for manifest_row in manifest_rows:
        slot_id = manifest_row["manifest_slot_id"]
        identity_row = identity_rows[slot_id]
        content_status, checks, present_content = content_evidence(manifest_row, edm_rows, generic_rows)
        denominator_state, numerator_state, gap, action = states_for(
            manifest_row,
            identity_row,
            content_status,
            present_content,
        )
        rows.append(
            {
                "manifest_slot_id": slot_id,
                "required_beam": manifest_row["required_beam"],
                "pthat_min_GeV": manifest_row["pthat_min_GeV"],
                "candidate_dataset_role": manifest_row["candidate_dataset_role"],
                "candidate_dataset": manifest_row["candidate_dataset"],
                "candidate_xrootd_first_file_status": manifest_row["candidate_xrootd_first_file_status"],
                "manifest_decision_status": manifest_row["manifest_decision_status"],
                "production_identity_status": identity_row["production_identity_status"],
                "candidate_to_large_D0_event_ratio": identity_row["candidate_to_large_D0_event_ratio"],
                "candidate_to_official_filtered_event_ratio": identity_row[
                    "candidate_to_official_filtered_event_ratio"
                ],
                "official_to_large_D0_xsec_ratio": identity_row["official_to_large_D0_xsec_ratio"],
                "edm_content_evidence_status": content_status,
                "required_signal_content_present": present_content,
                "required_signal_content_total": len(REQUIRED_CONTENT_KEYS),
                "has_gen_particles": bool_text(checks["contains_genparticles"]),
                "has_packed_pf_candidates": bool_text(checks["contains_packedpfcandidates"]),
                "has_lost_tracks": bool_text(checks["contains_losttracks"]),
                "has_trigger_results": bool_text(checks["contains_triggerresults"]),
                "has_heavyion": bool_text(checks["contains_heavyion"]),
                "denominator_production_state": denominator_state,
                "selected_numerator_state": numerator_state,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": gap,
                "next_action": action,
            }
        )
    return rows


def source_class(state: str) -> str:
    if state.startswith("partial"):
        return "partial content"
    if "generic" in state:
        return "generic blocked"
    if "pthat0" in state:
        return "pThat0 role"
    if "identity" in state:
        return "identity blocked"
    return "other blocked"


def draw_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    OUT_DASHBOARD.parent.mkdir(parents=True, exist_ok=True)
    labels = [str(row["manifest_slot_id"]).replace("PhotonBeam", "B") for row in rows]
    x = np.arange(len(rows))
    content = np.asarray([int(row["required_signal_content_present"]) for row in rows])
    xrootd_ok = np.asarray([1 if row["candidate_xrootd_first_file_status"] == "ok" else 0 for row in rows])
    classes = Counter(source_class(str(row["denominator_production_state"])) for row in rows)

    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.titlesize": 11,
            "axes.labelsize": 9,
            "figure.facecolor": "white",
            "axes.facecolor": "#fbfbf8",
            "axes.edgecolor": "#6f6f6f",
            "savefig.dpi": 180,
        }
    )
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.2), constrained_layout=True)
    fig.suptitle("Signal-MC denominator production-readiness audit", fontsize=15, fontweight="bold")

    ax = axes[0, 0]
    ax.bar(x, content, color="#3d7fa6", edgecolor="#202b35")
    ax.axhline(len(REQUIRED_CONTENT_KEYS), color="#333333", linestyle="--", linewidth=0.9)
    ax.set_xticks(x, labels, rotation=35, ha="right")
    ax.set_ylim(0, len(REQUIRED_CONTENT_KEYS) + 0.8)
    ax.set_ylabel("required content products")
    ax.set_title("Signal content evidence")
    ax.grid(axis="y", color="#dddddd", linewidth=0.6)

    ax = axes[0, 1]
    ax.bar(x, xrootd_ok, color=np.where(xrootd_ok == 1, "#3c9278", "#b94545"), edgecolor="#202b35")
    ax.set_xticks(x, labels, rotation=35, ha="right")
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 1], ["not ok/timeout", "ok"])
    ax.set_title("First-file XRootD status")
    ax.grid(axis="y", color="#dddddd", linewidth=0.6)

    ax = axes[1, 0]
    order = ["partial content", "identity blocked", "generic blocked", "pThat0 role", "other blocked"]
    values = [classes[label] for label in order]
    bars = ax.barh(np.arange(len(order)), values, color=["#3c9278", "#c08b2d", "#b66a50", "#8a6fb1", "#808080"], edgecolor="#202b35")
    ax.set_yticks(np.arange(len(order)), [textwrap.fill(label, 16) for label in order])
    ax.set_xlabel("manifest slots")
    ax.set_title("Dominant readiness blocker")
    ax.set_xlim(0, max(values) + 1)
    ax.grid(axis="x", color="#dddddd", linewidth=0.6)
    for bar, value in zip(bars, values, strict=True):
        ax.text(value + 0.05, bar.get_y() + bar.get_height() / 2, str(value), va="center")

    ax = axes[1, 1]
    ax.axis("off")
    text = [
        "Readiness conclusion:",
        f"  {summary['manifest_slot_rows']} manifest slots audited.",
        f"  {summary['slots_with_candidate_dataset']} slots have candidate datasets.",
        f"  {summary['slots_with_required_content_evidence']} slots have required-content evidence.",
        f"  {summary['slots_ready_for_final_denominator_production']} slots are final-ready.",
        "",
        "Blocking structure:",
        f"  pThat0 role undefined: {summary['pthat0_role_blocked_slots']}",
        f"  production identity unresolved: {summary['production_identity_blocked_slots']}",
        f"  generic substitution unapproved: {summary['generic_substitution_blocked_slots']}",
        "",
        "No event/D0 efficiency input is promoted.",
    ]
    ax.text(
        0.02,
        0.98,
        "\n".join(text),
        va="top",
        ha="left",
        linespacing=1.25,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#ffffff", "edgecolor": "#b8c0cc"},
    )
    fig.savefig(OUT_DASHBOARD, bbox_inches="tight")
    plt.close(fig)


def build_summary(rows: list[dict[str, object]]) -> dict[str, object]:
    manifest_summary = read_json(MANIFEST_DECISION_SUMMARY)
    production_summary = read_json(PRODUCTION_IDENTITY_SUMMARY)
    pthat_summary = read_json(PTHAT_STITCHING_SUMMARY)
    generic_summary = read_json(GENERIC_COMPATIBILITY_SUMMARY)
    event_eff = read_json(LOCAL_EVENT_EFF_SUMMARY)
    d0_reco = read_json(LOCAL_D0_RECO_SUMMARY)
    sources = {
        "manifest_decision_csv": MANIFEST_DECISION_CSV,
        "manifest_decision_summary": MANIFEST_DECISION_SUMMARY,
        "production_identity_csv": PRODUCTION_IDENTITY_CSV,
        "production_identity_summary": PRODUCTION_IDENTITY_SUMMARY,
        "pthat_dataset_audit": PTHAT_DATASET_AUDIT,
        "pthat_stitching_summary": PTHAT_STITCHING_SUMMARY,
        "generic_compatibility_csv": GENERIC_COMPATIBILITY_CSV,
        "generic_compatibility_summary": GENERIC_COMPATIBILITY_SUMMARY,
        "edm_content_probe_summary": EDM_CONTENT_SUMMARY,
        "local_event_efficiency_summary": LOCAL_EVENT_EFF_SUMMARY,
        "local_d0_reco_summary": LOCAL_D0_RECO_SUMMARY,
    }
    states = Counter(str(row["denominator_production_state"]) for row in rows)
    content_evidence_rows = [
        row for row in rows if int(row["required_signal_content_present"]) == int(row["required_signal_content_total"])
    ]
    return {
        "accepted_scope_requested": (
            "Signal-MC denominator production-readiness audit from manifest, production-identity, "
            "source-content, and local-efficiency diagnostics; not a final denominator table or efficiency input."
        ),
        "promotion_status": PROMOTION_STATUS,
        "manifest_slot_rows": len(rows),
        "slots_with_candidate_dataset": sum(bool(str(row["candidate_dataset"]).strip()) for row in rows),
        "slots_with_xrootd_first_file_ok": sum(row["candidate_xrootd_first_file_status"] == "ok" for row in rows),
        "slots_with_xrootd_first_file_timeout": sum("timeout" in str(row["candidate_xrootd_first_file_status"]) for row in rows),
        "slots_with_required_content_evidence": len(content_evidence_rows),
        "slots_ready_for_final_denominator_production": 0,
        "slots_ready_for_final_selected_numerator_production": 0,
        "pthat0_role_blocked_slots": sum("pthat0" in str(row["denominator_production_state"]) for row in rows),
        "production_identity_blocked_slots": sum("identity" in str(row["denominator_production_state"]) for row in rows),
        "generic_substitution_blocked_slots": sum("generic" in str(row["denominator_production_state"]) for row in rows),
        "content_evidence_slot_ids": [str(row["manifest_slot_id"]) for row in content_evidence_rows],
        "denominator_production_state_counts": dict(sorted(states.items())),
        "approved_final_manifest_slots": manifest_summary["approved_final_manifest_slots"],
        "required_manifest_slots": manifest_summary["required_manifest_slots"],
        "production_identity_large_like_rows": production_summary["large_production_like_candidate_rows"],
        "production_identity_large_vs_official_mismatch_rows": production_summary[
            "large_vs_official_mismatch_rows"
        ],
        "pthat_missing_beam_labeled_datasets": pthat_summary["missing_beam_labeled_datasets"],
        "generic_complete_event_content_rows": generic_summary["complete_event_content_rows"],
        "local_event_efficiency_denominator_events": event_eff["combined_denominator_events_in_analysis_bins"],
        "local_d0_reco_denominator_events": d0_reco["combined_generated_denominator_events"],
        "outputs": {
            "audit_csv": rel(OUT_CSV),
            "summary_json": rel(OUT_SUMMARY),
            "dashboard_png": rel(OUT_DASHBOARD),
        },
        "source_links": {name: rel(path) for name, path in sources.items()},
        "source_sha256": {name: sha256(path) for name, path in sources.items()},
        "remaining_blockers": [
            "reviewer-approved final signal-MC manifest",
            "pThat0 role in the denominator scheme",
            "BeamA pThat5/8 generic-substitution decision",
            "large-production versus official filtered-denominator reconciliation",
            "full generated-D0 denominator sidecars from accepted files",
            "selected-event and selected-D0 numerator sidecars from accepted files",
        ],
    }


def main() -> None:
    for path in [
        MANIFEST_DECISION_CSV,
        MANIFEST_DECISION_SUMMARY,
        PRODUCTION_IDENTITY_CSV,
        PRODUCTION_IDENTITY_SUMMARY,
        PTHAT_DATASET_AUDIT,
        PTHAT_STITCHING_SUMMARY,
        GENERIC_COMPATIBILITY_CSV,
        GENERIC_COMPATIBILITY_SUMMARY,
        EDM_CONTENT_SUMMARY,
        LOCAL_EVENT_EFF_SUMMARY,
        LOCAL_D0_RECO_SUMMARY,
    ]:
        if not path.exists():
            raise FileNotFoundError(path)
    rows = build_rows()
    write_csv(OUT_CSV, rows)
    summary = build_summary(rows)
    draw_dashboard(rows, summary)
    summary["outputs"]["audit_csv_sha256"] = sha256(OUT_CSV)
    summary["outputs"]["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
