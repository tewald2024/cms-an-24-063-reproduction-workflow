#!/usr/bin/env python3
"""Build a reproducible MC pThat stitching audit for the final note package."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
INPUT_AUDIT = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "pthat_stitching_inputs_audit.csv"
)
SOURCE_RECONCILIATION_DIR = RUN_DIR / "parallel_agents" / "mc_pthat_source_reconciliation"
SOURCE_RECONCILIATION_SUMMARY = (
    SOURCE_RECONCILIATION_DIR / "mc_pthat_source_reconciliation_summary.json"
)
SOURCE_RECONCILIATION_CANDIDATES = (
    SOURCE_RECONCILIATION_DIR / "mc_pthat_source_reconciliation_candidates.csv"
)
SOURCE_RECONCILIATION_QUERIES = (
    SOURCE_RECONCILIATION_DIR / "mc_pthat_source_reconciliation_queries.csv"
)
GENERIC_COMPATIBILITY_SUMMARY = (
    RUN_DIR / "derived_datasets" / "mc_pthat_generic_candidate_compatibility_summary.json"
)
GENERIC_COMPATIBILITY_CSV = (
    RUN_DIR / "derived_datasets" / "mc_pthat_generic_candidate_compatibility_audit.csv"
)
OUT_DATASET_AUDIT = WORKDIR / "output" / "analysis_note" / "final_mc_pthat_dataset_audit.csv"
OUT_INTERVAL_WEIGHTS = WORKDIR / "output" / "analysis_note" / "final_mc_pthat_interval_weights.csv"
OUT_SUMMARY = WORKDIR / "output" / "analysis_note" / "final_mc_pthat_stitching_audit_summary.json"

DATASET_COLUMNS = [
    "pthat_min_GeV",
    "beam",
    "das_dataset_status",
    "das_dataset",
    "das_events",
    "official_filtered_effective_xsec_pb",
    "official_filtered_events_after_filter",
    "official_filtered_inclusive_weight_pb_per_event",
    "large_D0_xsec_mb",
    "large_D0_events_each_note",
    "large_D0_inclusive_weight_mb_per_event",
    "input_audit_status",
    "promotion_status",
    "blocker",
]

INTERVAL_COLUMNS = [
    "scheme",
    "beam",
    "pthat_min_GeV",
    "pthat_max_GeV",
    "inclusive_xsec_at_min",
    "inclusive_xsec_at_next",
    "exclusive_interval_xsec",
    "xsec_unit",
    "events_denominator",
    "candidate_weight_per_event",
    "required_dataset_status",
    "promotion_status",
    "caveat",
]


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


def maybe_float(value: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    return float(value)


def fmt(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return ""
    return f"{value:.10g}"


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def load_source_reconciliation_summary() -> dict[str, object]:
    if not SOURCE_RECONCILIATION_SUMMARY.exists():
        return {}
    return json.loads(SOURCE_RECONCILIATION_SUMMARY.read_text())


def load_generic_compatibility_summary() -> dict[str, object]:
    if not GENERIC_COMPATIBILITY_SUMMARY.exists():
        return {}
    return json.loads(GENERIC_COMPATIBILITY_SUMMARY.read_text())


def effective_official_xsec_pb(row: dict[str, str]) -> float | None:
    xsec = maybe_float(row["contract_official_D0_filtered_xsec_pb"])
    eff = maybe_float(row["contract_official_D0_filtered_filter_efficiency"])
    if xsec is None or eff is None:
        return None
    return xsec * eff


def missing_beam_blocker(row: dict[str, str], source_reconciliation: dict[str, object]) -> str:
    if not source_reconciliation:
        return row["notes"]
    generic_count = source_reconciliation.get("generic_replacement_candidate_rows", 0)
    complete_count = source_reconciliation.get(
        "generic_candidates_with_complete_required_event_content", 0
    )
    zero_match_queries = source_reconciliation.get("beamA_missing_zero_match_query_rows", 0)
    return (
        f"{row['notes']} Source-reconciliation probe confirms {zero_match_queries} broad "
        "BeamA pThat5/8 DAS search patterns with zero matches and finds "
        f"{generic_count} generic pThat5/8 source leads with {complete_count} representative "
        "event-content checks; generic samples are not approved PhotonBeamA replacements."
    )


def enriched_dataset_rows(
    input_rows: list[dict[str, str]], source_reconciliation: dict[str, object]
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for row in input_rows:
        official_xsec = effective_official_xsec_pb(row)
        official_events = maybe_float(row["contract_official_D0_filtered_events_after_filter_note"])
        large_xsec = maybe_float(row["contract_large_D0_xsec_mb"])
        large_events = maybe_float(row["contract_large_D0_events_each_note"])
        audit_status = row["audit_status"]

        if row["das_dataset_status"] == "missing":
            promotion_status = "blocked_missing_beam_labeled_dataset"
            blocker = missing_beam_blocker(row, source_reconciliation)
        elif audit_status == "requires_reconciliation":
            promotion_status = "not_promoted_requires_production_identity_reconciliation"
            blocker = "DAS event count is large-production scale while official filtered table records a 1M-event denominator."
        elif audit_status == "large_D0_lead_only":
            promotion_status = "not_promoted_large_D0_lead_only"
            blocker = "Contract official D0-filtered table does not define pThat0."
        else:
            promotion_status = "not_promoted_unreviewed_status"
            blocker = row["notes"]

        rows.append(
            {
                "pthat_min_GeV": row["pthat_min_GeV"],
                "beam": row["beam"],
                "das_dataset_status": row["das_dataset_status"],
                "das_dataset": row["das_dataset"],
                "das_events": row["das_events"],
                "official_filtered_effective_xsec_pb": fmt(official_xsec),
                "official_filtered_events_after_filter": row[
                    "contract_official_D0_filtered_events_after_filter_note"
                ],
                "official_filtered_inclusive_weight_pb_per_event": fmt(
                    official_xsec / official_events if official_xsec is not None and official_events else None
                ),
                "large_D0_xsec_mb": row["contract_large_D0_xsec_mb"],
                "large_D0_events_each_note": row["contract_large_D0_events_each_note"],
                "large_D0_inclusive_weight_mb_per_event": fmt(
                    large_xsec / large_events if large_xsec is not None and large_events else None
                ),
                "input_audit_status": audit_status,
                "promotion_status": promotion_status,
                "blocker": blocker,
            }
        )
    return rows


def official_interval_rows(input_rows: list[dict[str, str]]) -> list[dict[str, object]]:
    by_pthat: dict[int, dict[str, str]] = {}
    for row in input_rows:
        pthat = int(float(row["pthat_min_GeV"]))
        if pthat in {2, 5, 8} and pthat not in by_pthat:
            by_pthat[pthat] = row

    rows: list[dict[str, object]] = []
    pthats = [2, 5, 8]
    for index, pthat in enumerate(pthats):
        current = by_pthat[pthat]
        next_pthat = pthats[index + 1] if index + 1 < len(pthats) else None
        xsec_current = effective_official_xsec_pb(current)
        xsec_next = effective_official_xsec_pb(by_pthat[next_pthat]) if next_pthat is not None else 0.0
        events = maybe_float(current["contract_official_D0_filtered_events_after_filter_note"])
        exclusive = xsec_current - xsec_next if xsec_current is not None and xsec_next is not None else None
        rows.append(
            {
                "scheme": "official_D0_filtered_contract",
                "beam": "not_beam_resolved",
                "pthat_min_GeV": pthat,
                "pthat_max_GeV": next_pthat if next_pthat is not None else "inf",
                "inclusive_xsec_at_min": fmt(xsec_current),
                "inclusive_xsec_at_next": fmt(xsec_next),
                "exclusive_interval_xsec": fmt(exclusive),
                "xsec_unit": "pb",
                "events_denominator": fmt(events),
                "candidate_weight_per_event": fmt(exclusive / events if exclusive is not None and events else None),
                "required_dataset_status": "contract_only_not_dataset_resolved",
                "promotion_status": "not_promoted_requires_sample_identity_and_beam_mapping",
                "caveat": (
                    "Uses contract official_D0_filtered inclusive cross section times filter efficiency. "
                    "The corresponding accepted file set and beam mapping are not resolved."
                ),
            }
        )
    return rows


def large_d0_interval_rows(input_rows: list[dict[str, str]]) -> list[dict[str, object]]:
    by_beam_pthat: dict[tuple[str, int], dict[str, str]] = {}
    for row in input_rows:
        by_beam_pthat[(row["beam"], int(float(row["pthat_min_GeV"])))] = row

    rows: list[dict[str, object]] = []
    for beam in ["PhotonBeamA", "PhotonBeamB"]:
        pthats = [0, 2, 5, 8]
        for index, pthat in enumerate(pthats):
            current = by_beam_pthat[(beam, pthat)]
            next_pthat = pthats[index + 1] if index + 1 < len(pthats) else None
            xsec_current = maybe_float(current["contract_large_D0_xsec_mb"])
            xsec_next = (
                maybe_float(by_beam_pthat[(beam, next_pthat)]["contract_large_D0_xsec_mb"])
                if next_pthat is not None
                else 0.0
            )
            events = maybe_float(current["contract_large_D0_events_each_note"])
            exclusive = xsec_current - xsec_next if xsec_current is not None and xsec_next is not None else None
            audit_status = current["audit_status"]
            if current["das_dataset_status"] == "missing":
                promotion_status = "blocked_missing_beam_labeled_dataset"
                caveat = current["notes"]
            else:
                promotion_status = "not_promoted_large_D0_or_requires_reconciliation"
                caveat = (
                    "Large-D0 contract metadata is useful for reconciliation, but final pThat stitching "
                    "requires accepted analysis sample identity, denominators, and D0 pT/y reweighting."
                )
            rows.append(
                {
                    "scheme": "large_D0_contract",
                    "beam": beam,
                    "pthat_min_GeV": pthat,
                    "pthat_max_GeV": next_pthat if next_pthat is not None else "inf",
                    "inclusive_xsec_at_min": fmt(xsec_current),
                    "inclusive_xsec_at_next": fmt(xsec_next),
                    "exclusive_interval_xsec": fmt(exclusive),
                    "xsec_unit": "mb",
                    "events_denominator": fmt(events),
                    "candidate_weight_per_event": fmt(exclusive / events if exclusive is not None and events else None),
                    "required_dataset_status": current["das_dataset_status"],
                    "promotion_status": promotion_status,
                    "caveat": caveat,
                }
            )
    return rows


def main() -> None:
    input_rows = read_csv(INPUT_AUDIT)
    source_hash = sha256(INPUT_AUDIT)
    source_reconciliation = load_source_reconciliation_summary()
    generic_compatibility = load_generic_compatibility_summary()
    dataset_rows = enriched_dataset_rows(input_rows, source_reconciliation)
    interval_rows = official_interval_rows(input_rows) + large_d0_interval_rows(input_rows)
    write_csv(OUT_DATASET_AUDIT, DATASET_COLUMNS, dataset_rows)
    write_csv(OUT_INTERVAL_WEIGHTS, INTERVAL_COLUMNS, interval_rows)

    missing_rows = [row for row in dataset_rows if row["das_dataset_status"] == "missing"]
    reconciliation_rows = [row for row in dataset_rows if row["input_audit_status"] == "requires_reconciliation"]
    summary = {
        "accepted_scope_requested": "MC pThat stitching audit from contract and DAS metadata; not final MC weights.",
        "input_audit": str(INPUT_AUDIT.relative_to(WORKDIR)),
        "input_audit_sha256": source_hash,
        "dataset_audit_csv": str(OUT_DATASET_AUDIT.relative_to(WORKDIR)),
        "interval_weights_csv": str(OUT_INTERVAL_WEIGHTS.relative_to(WORKDIR)),
        "dataset_rows": len(dataset_rows),
        "interval_rows": len(interval_rows),
        "official_filtered_interval_rows": 3,
        "large_D0_interval_rows": 8,
        "missing_beam_labeled_datasets": [f"{row['beam']}_pThat{row['pthat_min_GeV']}" for row in missing_rows],
        "requires_reconciliation_rows": [
            f"{row['beam']}_pThat{row['pthat_min_GeV']}" for row in reconciliation_rows
        ],
        "promotion_status": "blocked_not_final_weights",
        "remaining_blockers": [
            (
                "BeamA pThat5 and pThat8 beam-labeled datasets are absent in broad DAS "
                "source-reconciliation queries; generic pThat5/8 candidates exist but are not "
                "approved replacements. Generic-candidate compatibility evidence is positive "
                "where available, but beam identity remains unresolved."
            ),
            "DAS event counts are large-production scale while the official filtered table records 1M events after filter.",
            "This Spring23 pThat-route audit is legacy reconciliation evidence now that the 2024 Twiki forced-D0 rows are the final official source route.",
            "Generated-D0 denominators, selected numerators, D0 pT/y reweighting, and MC statistical uncertainties are still missing for the final 2024 Twiki route.",
        ],
    }
    if source_reconciliation:
        summary.update(
            {
                "source_reconciliation_summary": rel(SOURCE_RECONCILIATION_SUMMARY),
                "source_reconciliation_summary_sha256": sha256(SOURCE_RECONCILIATION_SUMMARY),
                "source_reconciliation_candidates_csv": rel(SOURCE_RECONCILIATION_CANDIDATES),
                "source_reconciliation_candidates_csv_sha256": sha256(
                    SOURCE_RECONCILIATION_CANDIDATES
                ),
                "source_reconciliation_queries_csv": rel(SOURCE_RECONCILIATION_QUERIES),
                "source_reconciliation_queries_csv_sha256": sha256(
                    SOURCE_RECONCILIATION_QUERIES
                ),
                "source_reconciliation_query_rows": source_reconciliation["query_rows"],
                "source_reconciliation_candidate_rows": source_reconciliation["candidate_rows"],
                "source_reconciliation_beamA_zero_match_queries": source_reconciliation[
                    "beamA_missing_zero_match_query_rows"
                ],
                "source_reconciliation_generic_candidate_rows": source_reconciliation[
                    "generic_replacement_candidate_rows"
                ],
                "source_reconciliation_generic_complete_event_content_rows": source_reconciliation[
                    "generic_candidates_with_complete_required_event_content"
                ],
                "source_reconciliation_promotion_status": source_reconciliation[
                    "promotion_status"
                ],
            }
        )
    if generic_compatibility:
        summary.update(
            {
                "generic_compatibility_summary": rel(GENERIC_COMPATIBILITY_SUMMARY),
                "generic_compatibility_summary_sha256": sha256(GENERIC_COMPATIBILITY_SUMMARY),
                "generic_compatibility_csv": rel(GENERIC_COMPATIBILITY_CSV),
                "generic_compatibility_csv_sha256": sha256(GENERIC_COMPATIBILITY_CSV),
                "generic_compatibility_audit_rows": generic_compatibility["audit_rows"],
                "generic_compatibility_metadata_rows": generic_compatibility[
                    "metadata_compatible_rows"
                ],
                "generic_compatibility_complete_event_content_rows": generic_compatibility[
                    "complete_event_content_rows"
                ],
                "generic_compatibility_unapproved_replacement_rows": generic_compatibility[
                    "unapproved_replacement_rows"
                ],
                "generic_compatibility_max_event_count_relative_delta": generic_compatibility[
                    "max_event_count_relative_delta"
                ],
                "generic_compatibility_promotion_status": generic_compatibility[
                    "promotion_status"
                ],
            }
        )
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
