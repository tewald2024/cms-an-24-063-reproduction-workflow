#!/usr/bin/env python3
"""Build a D0-binned high-pT trigger-correction scaffold from sidecar aggregates."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
CAMPAIGN_DIR = DERIVED_DIR / "trigger_denominator_sidecar" / "crab_20260623_mit"

DEFAULT_AGGREGATE_DIR = CAMPAIGN_DIR / "aggregated_20260623_finished_partial_sample20"
DEFAULT_OUT_DIR = DERIVED_DIR / "highpt_trigger_correction_scaffold"
FINAL_TRIGGER_LUMI_BIN_AUDIT = NOTE_DIR / "final_trigger_lumi_bin_audit.csv"
FINAL_TRIGGER_LUMI_FAMILY_AUDIT = NOTE_DIR / "final_trigger_lumi_family_audit.csv"
SIDECAR_STATUS = CAMPAIGN_DIR / "trigger_denominator_sidecar_crab_submission_status_20260623.json"

COUNT_FIELDS = [
    "events",
    "hltValid",
    "anyHltAccept",
    "zeroBiasAccept",
    "zdcAccept",
    "jetAccept",
    "upcAccept",
    "lowPtAccept",
    "highPtAccept",
    "zdc1nOrAccept",
    "zdc1nXorAccept",
    "zdc1nAsymXorAccept",
]

TARGET_HIGHPT_PATHS = [
    "HLT_HIUPC_SingleJet8_ZDC1nXOR_MaxPixelCluster50000_v2",
    "HLT_HIUPC_SingleJet8_ZDC1nAsymXOR_MaxPixelCluster50000_v1",
]

OUTPUT_COLUMNS = [
    "campaign_tag",
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "trigger_family",
    "mapping_mode",
    "numerator_convention",
    "denominator_count_field",
    "numerator_count_field",
    "matched_sidecar_rows",
    "matched_sources",
    "denominator_events",
    "numerator_events",
    "trigger_efficiency",
    "trigger_efficiency_stat_unc_abs",
    "trigger_efficiency_stat_unc_rel",
    "trigger_correction",
    "trigger_correction_stat_unc_abs",
    "trigger_correction_stat_unc_rel",
    "sidecar_events",
    "sidecar_hlt_valid",
    "sidecar_zdc_accept",
    "sidecar_jet_accept",
    "sidecar_highpt_accept",
    "sidecar_zdc1nxor_accept",
    "sidecar_zdc1nasymxor_accept",
    "target_hlt_paths",
    "target_hlt_events_seen",
    "target_hlt_events_accepted",
    "target_hlt_accept_fraction_of_seen",
    "is_final_promoted",
    "candidate_state",
    "blocking_gap",
    "next_action",
    "aggregate_source_summary_csv",
    "aggregate_source_summary_sha256",
    "aggregate_lumi_summary_csv",
    "aggregate_lumi_summary_sha256",
    "aggregate_leading_track_bins_csv",
    "aggregate_leading_track_bins_sha256",
    "aggregate_trigger_path_counts_csv",
    "aggregate_trigger_path_counts_sha256",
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


def read_json_if_exists(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_range(value: str) -> tuple[float, float]:
    cleaned = value.strip().strip("[]()")
    left, right = cleaned.split(",", 1)
    return float(left), float(right)


def parse_pt_range(value: str) -> tuple[float, float]:
    left, right = value.split("-", 1)
    return float(left), float(right)


def f(row: dict[str, str], field: str) -> float:
    return float(row[field])


def i(row: dict[str, str], field: str) -> int:
    return int(float(row[field]))


def overlaps(low_a: float, high_a: float, low_b: float, high_b: float) -> bool:
    return low_a < high_b and high_a > low_b


def is_finite_sidecar_bin(row: dict[str, str]) -> bool:
    pt_low = f(row, "ptLow")
    pt_high = f(row, "ptHigh")
    eta_low = f(row, "etaLow")
    eta_high = f(row, "etaHigh")
    return (
        math.isfinite(pt_low)
        and math.isfinite(pt_high)
        and math.isfinite(eta_low)
        and math.isfinite(eta_high)
        and pt_low >= 0.0
        and eta_low > -100.0
        and eta_high < 100.0
    )


def matched_bins(
    rows: list[dict[str, str]],
    pt_min: float,
    pt_max: float,
    y_min: float,
    y_max: float,
    mapping_mode: str,
) -> list[dict[str, str]]:
    selected: list[dict[str, str]] = []
    for row in rows:
        if not is_finite_sidecar_bin(row):
            continue
        eta_low = f(row, "etaLow")
        eta_high = f(row, "etaHigh")
        if not overlaps(eta_low, eta_high, y_min, y_max):
            continue
        if mapping_mode == "leading_track_pt_y_overlap":
            pt_low = f(row, "ptLow")
            pt_high = f(row, "ptHigh")
            if not overlaps(pt_low, pt_high, pt_min, pt_max):
                continue
        selected.append(row)
    return selected


def numerator_field_for(convention: str) -> str:
    if convention == "recorded_hlt_highpt":
        return "highPtAccept"
    if convention == "recorded_hlt_jet_any":
        return "jetAccept"
    if convention == "recorded_zdc1n_xor_or_asym":
        return "zdc1nXorAccept+zdc1nAsymXorAccept"
    raise ValueError(f"unsupported numerator convention: {convention}")


def numerator_count(rows: list[dict[str, str]], convention: str) -> int:
    if convention == "recorded_zdc1n_xor_or_asym":
        return sum(i(row, "zdc1nXorAccept") + i(row, "zdc1nAsymXorAccept") for row in rows)
    field = numerator_field_for(convention)
    return sum(i(row, field) for row in rows)


def stat_values(numerator: int, denominator: int) -> dict[str, str]:
    if denominator <= 0 or numerator < 0:
        return {
            "efficiency": "",
            "eff_unc": "",
            "eff_rel_unc": "",
            "correction": "",
            "corr_unc": "",
            "corr_rel_unc": "",
        }
    efficiency = numerator / denominator
    if efficiency <= 0.0:
        return {
            "efficiency": "0",
            "eff_unc": "0",
            "eff_rel_unc": "",
            "correction": "",
            "corr_unc": "",
            "corr_rel_unc": "",
        }
    eff_unc = math.sqrt(max(efficiency * (1.0 - efficiency), 0.0) / denominator)
    correction = 1.0 / efficiency
    corr_unc = eff_unc / (efficiency * efficiency)
    rel_unc = eff_unc / efficiency if efficiency > 0.0 else float("nan")
    return {
        "efficiency": f"{efficiency:.12g}",
        "eff_unc": f"{eff_unc:.12g}",
        "eff_rel_unc": f"{rel_unc:.12g}",
        "correction": f"{correction:.12g}",
        "corr_unc": f"{corr_unc:.12g}",
        "corr_rel_unc": f"{rel_unc:.12g}",
    }


def target_path_counts(path_rows: list[dict[str, str]], target_paths: list[str]) -> tuple[int, int]:
    seen = 0
    accepted = 0
    target = set(target_paths)
    for row in path_rows:
        if row["pathName"] in target:
            seen += i(row, "eventsSeen")
            accepted += i(row, "eventsAccepted")
    return seen, accepted


def sum_fields(rows: list[dict[str, str]]) -> dict[str, int]:
    return {field: sum(i(row, field) for row in rows) for field in COUNT_FIELDS}


def build_rows(
    final_bins: list[dict[str, str]],
    family_rows: list[dict[str, str]],
    leading_rows: list[dict[str, str]],
    path_rows: list[dict[str, str]],
    aggregate_dir: Path,
    mapping_mode: str,
    numerator_convention: str,
    tag: str,
    allow_promote: bool,
) -> list[dict[str, Any]]:
    family_by_name = {row["trigger_family"]: row for row in family_rows}
    target_paths = family_by_name.get("high_pT_5_12", {}).get("hlt_paths", ";".join(TARGET_HIGHPT_PATHS))
    target_path_list = [path for path in target_paths.split(";") if path]
    path_seen, path_accepted = target_path_counts(path_rows, target_path_list)
    path_fraction = path_accepted / path_seen if path_seen else None

    source_csv = aggregate_dir / "trigger_denominator_sidecar_source_summary.csv"
    lumi_csv = aggregate_dir / "trigger_denominator_sidecar_lumi_summary.csv"
    bins_csv = aggregate_dir / "trigger_denominator_sidecar_leading_track_bins.csv"
    paths_csv = aggregate_dir / "trigger_denominator_sidecar_trigger_path_counts.csv"

    rows: list[dict[str, Any]] = []
    for final_bin in final_bins:
        if final_bin["trigger_family"] != "high_pT_5_12":
            continue
        pt_min, pt_max = parse_pt_range(final_bin["pt_range_GeV"])
        y_min, y_max = parse_range(final_bin["y_range"])
        matched = matched_bins(leading_rows, pt_min, pt_max, y_min, y_max, mapping_mode)
        counts = sum_fields(matched)
        denominator = counts["zdcAccept"]
        numerator = numerator_count(matched, numerator_convention)
        stats = stat_values(numerator, denominator)
        matched_sources = ";".join(sorted({row["source_id"] for row in matched}))

        if denominator <= 0:
            candidate_state = "blocked_no_matching_denominator_sidecar_rows"
            blocking_gap = "No matching sidecar denominator rows under the selected mapping mode."
        elif numerator <= 0:
            candidate_state = "scaffold_numerator_zero_partial_sidecar_or_convention_pending"
            blocking_gap = "Numerator is zero under the selected convention; check full sidecar statistics and numerator acceptance."
        elif allow_promote:
            candidate_state = "promoted_by_explicit_override"
            blocking_gap = ""
        else:
            candidate_state = "scaffold_only_not_final_promoted"
            blocking_gap = (
                "This is a reproducible scaffold from the available sidecar aggregate.  Final promotion "
                "still requires QA review and explicit numerator-convention acceptance."
            )

        rows.append(
            {
                "campaign_tag": tag,
                "bin_id": final_bin["bin_id"],
                "topology": final_bin["topology"],
                "photon_direction_label": final_bin["photon_direction_label"],
                "pt_range_GeV": final_bin["pt_range_GeV"],
                "y_range": final_bin["y_range"],
                "pt_min_GeV": f"{pt_min:g}",
                "pt_max_GeV": f"{pt_max:g}",
                "y_min": f"{y_min:g}",
                "y_max": f"{y_max:g}",
                "trigger_family": final_bin["trigger_family"],
                "mapping_mode": mapping_mode,
                "numerator_convention": numerator_convention,
                "denominator_count_field": "zdcAccept",
                "numerator_count_field": numerator_field_for(numerator_convention),
                "matched_sidecar_rows": len(matched),
                "matched_sources": matched_sources,
                "denominator_events": denominator,
                "numerator_events": numerator,
                "trigger_efficiency": stats["efficiency"],
                "trigger_efficiency_stat_unc_abs": stats["eff_unc"],
                "trigger_efficiency_stat_unc_rel": stats["eff_rel_unc"],
                "trigger_correction": stats["correction"],
                "trigger_correction_stat_unc_abs": stats["corr_unc"],
                "trigger_correction_stat_unc_rel": stats["corr_rel_unc"],
                "sidecar_events": counts["events"],
                "sidecar_hlt_valid": counts["hltValid"],
                "sidecar_zdc_accept": counts["zdcAccept"],
                "sidecar_jet_accept": counts["jetAccept"],
                "sidecar_highpt_accept": counts["highPtAccept"],
                "sidecar_zdc1nxor_accept": counts["zdc1nXorAccept"],
                "sidecar_zdc1nasymxor_accept": counts["zdc1nAsymXorAccept"],
                "target_hlt_paths": ";".join(target_path_list),
                "target_hlt_events_seen": path_seen,
                "target_hlt_events_accepted": path_accepted,
                "target_hlt_accept_fraction_of_seen": (
                    f"{path_fraction:.12g}" if path_fraction is not None else ""
                ),
                "is_final_promoted": "1" if allow_promote and denominator > 0 and numerator > 0 else "0",
                "candidate_state": candidate_state,
                "blocking_gap": blocking_gap,
                "next_action": (
                    "Use this promoted high-pT trigger-correction row in the correction stack "
                    "with the sidecar QA table/dashboard as provenance."
                    if allow_promote and denominator > 0 and numerator > 0
                    else "Review the full-sidecar QA, then accept or replace the recorded HLT high-pT "
                    "numerator convention."
                ),
                "aggregate_source_summary_csv": rel(source_csv),
                "aggregate_source_summary_sha256": sha256(source_csv) if source_csv.exists() else "",
                "aggregate_lumi_summary_csv": rel(lumi_csv),
                "aggregate_lumi_summary_sha256": sha256(lumi_csv) if lumi_csv.exists() else "",
                "aggregate_leading_track_bins_csv": rel(bins_csv),
                "aggregate_leading_track_bins_sha256": sha256(bins_csv) if bins_csv.exists() else "",
                "aggregate_trigger_path_counts_csv": rel(paths_csv),
                "aggregate_trigger_path_counts_sha256": sha256(paths_csv) if paths_csv.exists() else "",
            }
        )
    return rows


def build_summary(
    output_csv: Path,
    rows: list[dict[str, Any]],
    aggregate_dir: Path,
    aggregate_summary: dict[str, Any],
    sidecar_status: dict[str, Any],
    args: argparse.Namespace,
) -> dict[str, Any]:
    state_counts = Counter(str(row["candidate_state"]) for row in rows)
    promoted_rows = sum(1 for row in rows if str(row["is_final_promoted"]) == "1")
    rows_with_denominator = sum(1 for row in rows if int(row["denominator_events"]) > 0)
    rows_with_numerator = sum(1 for row in rows if int(row["numerator_events"]) > 0)
    return {
        "accepted_scope_requested": (
            "D0-binned high-pT trigger-correction scaffold from trigger-denominator sidecar "
            "aggregates.  This is not promoted as final unless explicitly overridden."
        ),
        "campaign_tag": args.tag,
        "promotion_status": (
            "highpt_trigger_correction_promoted_by_explicit_override"
            if promoted_rows == len(rows) and rows
            else "highpt_trigger_correction_scaffold_built_not_final"
        ),
        "aggregate_dir": rel(aggregate_dir),
        "mapping_mode": args.mapping_mode,
        "numerator_convention": args.numerator_convention,
        "denominator_count_field": "zdcAccept",
        "numerator_count_field": numerator_field_for(args.numerator_convention),
        "bin_rows": len(rows),
        "rows_with_denominator": rows_with_denominator,
        "rows_with_numerator": rows_with_numerator,
        "final_promoted_rows": promoted_rows,
        "candidate_state_counts": dict(sorted(state_counts.items())),
        "aggregate_summary_status": aggregate_summary.get("promotion_status", ""),
        "aggregate_input_rows_after_validation_filter": aggregate_summary.get(
            "input_rows_after_validation_filter", ""
        ),
        "aggregate_failed_rows": aggregate_summary.get("failed_rows", ""),
        "denominator_sidecar_status": sidecar_status.get("promotion_status", ""),
        "denominator_sidecar_totals_by_state": sidecar_status.get("latest_status_snapshot", {}).get(
            "totals_by_state", {}
        ),
        "output_csv": rel(output_csv),
        "output_csv_sha256": sha256(output_csv),
        "next_action": (
            "Use the promoted high-pT trigger-correction table in the correction stack with the "
            "full sidecar QA table/dashboard as provenance."
            if promoted_rows == len(rows) and rows
            else "Review the sidecar QA dashboard and decide whether recorded_hlt_highpt is accepted "
            "as the final Jet8 numerator convention or replaced with an independent/emulated L1 numerator. "
            "Rerun with --promote only after that acceptance."
        ),
        "input_files": {
            "final_trigger_lumi_bin_audit": rel(FINAL_TRIGGER_LUMI_BIN_AUDIT),
            "final_trigger_lumi_bin_audit_sha256": sha256(FINAL_TRIGGER_LUMI_BIN_AUDIT),
            "final_trigger_lumi_family_audit": rel(FINAL_TRIGGER_LUMI_FAMILY_AUDIT),
            "final_trigger_lumi_family_audit_sha256": sha256(FINAL_TRIGGER_LUMI_FAMILY_AUDIT),
            "sidecar_status": rel(SIDECAR_STATUS) if SIDECAR_STATUS.exists() else "",
            "sidecar_status_sha256": sha256(SIDECAR_STATUS) if SIDECAR_STATUS.exists() else "",
            "aggregate_summary": rel(aggregate_dir / "trigger_denominator_sidecar_aggregation_summary.json"),
            "aggregate_summary_sha256": (
                sha256(aggregate_dir / "trigger_denominator_sidecar_aggregation_summary.json")
                if (aggregate_dir / "trigger_denominator_sidecar_aggregation_summary.json").exists()
                else ""
            ),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aggregate-dir", type=Path, default=DEFAULT_AGGREGATE_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--tag", default="20260623")
    parser.add_argument(
        "--mapping-mode",
        choices=["leading_track_y_overlap", "leading_track_pt_y_overlap"],
        default="leading_track_y_overlap",
    )
    parser.add_argument(
        "--numerator-convention",
        choices=["recorded_hlt_highpt", "recorded_hlt_jet_any", "recorded_zdc1n_xor_or_asym"],
        default="recorded_hlt_highpt",
    )
    parser.add_argument(
        "--promote",
        action="store_true",
        help="Mark non-empty rows as promoted.  Use only after full-sidecar harvest and review.",
    )
    args = parser.parse_args()

    aggregate_dir = args.aggregate_dir
    source_csv = aggregate_dir / "trigger_denominator_sidecar_source_summary.csv"
    bins_csv = aggregate_dir / "trigger_denominator_sidecar_leading_track_bins.csv"
    paths_csv = aggregate_dir / "trigger_denominator_sidecar_trigger_path_counts.csv"
    aggregate_summary_json = aggregate_dir / "trigger_denominator_sidecar_aggregation_summary.json"

    for path in [source_csv, bins_csv, paths_csv]:
        if not path.exists():
            raise FileNotFoundError(path)

    final_bins = read_csv(FINAL_TRIGGER_LUMI_BIN_AUDIT)
    family_rows = read_csv(FINAL_TRIGGER_LUMI_FAMILY_AUDIT)
    leading_rows = read_csv(bins_csv)
    path_rows = read_csv(paths_csv)
    aggregate_summary = read_json_if_exists(aggregate_summary_json)
    sidecar_status = read_json_if_exists(SIDECAR_STATUS)

    rows = build_rows(
        final_bins=final_bins,
        family_rows=family_rows,
        leading_rows=leading_rows,
        path_rows=path_rows,
        aggregate_dir=aggregate_dir,
        mapping_mode=args.mapping_mode,
        numerator_convention=args.numerator_convention,
        tag=args.tag,
        allow_promote=args.promote,
    )

    suffix = f"{args.tag}_{args.mapping_mode}_{args.numerator_convention}"
    output_csv = args.out_dir / f"highpt_trigger_correction_scaffold_{suffix}.csv"
    summary_json = args.out_dir / f"highpt_trigger_correction_scaffold_{suffix}_summary.json"
    write_csv(output_csv, rows, OUTPUT_COLUMNS)
    summary = build_summary(output_csv, rows, aggregate_dir, aggregate_summary, sidecar_status, args)
    summary_json.parent.mkdir(parents=True, exist_ok=True)
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
