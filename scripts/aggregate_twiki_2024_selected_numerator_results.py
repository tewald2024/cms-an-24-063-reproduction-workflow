#!/usr/bin/env python3
"""Aggregate selected-D0 numerator JSONL outputs into sidecar tables."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
DENOM_DIR = DERIVED_DIR / "twiki_2024_generated_d0_denominator"
OUT_DIR = DERIVED_DIR / "twiki_2024_selected_numerator"
MANIFEST_CSV = DENOM_DIR / "twiki_2024_official_signal_mc_forest_files.csv"

KIN_BINS = [
    {"name": "pt2_5_absy0_1", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt5_8_absy0_1", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt8_12_absy0_1", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt2_5_absy1_2", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt5_8_absy1_2", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt8_12_absy1_2", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
]

STAGE_KEYS = [
    "primary_cluster_filter_event",
    "hf_gap_event",
    "primary_cluster_hf_gap_event",
    "reco_truth_leading_match_event",
    "mass_window_leading_match_event",
    "contract_selected_leading_match_event",
    "recommended_selected_leading_match_event",
    "reco_truth_same_genbin_event",
    "mass_window_same_genbin_event",
    "track_quality_same_genbin_event",
    "contract_selected_same_genbin_event",
    "recommended_selected_same_genbin_event",
    "primary_cluster_reco_truth_leading_match_event",
    "primary_cluster_mass_window_leading_match_event",
    "primary_cluster_contract_selected_same_genbin_event",
    "primary_cluster_recommended_selected_same_genbin_event",
    "hf_gap_reco_truth_leading_match_event",
    "hf_gap_mass_window_leading_match_event",
    "hf_gap_contract_selected_leading_match_event",
    "hf_gap_recommended_selected_leading_match_event",
    "hf_gap_reco_truth_same_genbin_event",
    "hf_gap_mass_window_same_genbin_event",
    "hf_gap_track_quality_same_genbin_event",
    "hf_gap_contract_selected_same_genbin_event",
    "hf_gap_recommended_selected_same_genbin_event",
    "primary_cluster_hf_gap_reco_truth_leading_match_event",
    "primary_cluster_hf_gap_mass_window_leading_match_event",
    "primary_cluster_hf_gap_contract_selected_same_genbin_event",
    "primary_cluster_hf_gap_recommended_selected_same_genbin_event",
]

FILE_BIN_COLUMNS = [
    "campaign_tag",
    "source_id",
    "promptness",
    "photon_beam",
    "global_file_index",
    "source_file_index",
    "root_url",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "generated_leading_signal_event_count",
    *[f"{stage}_count" for stage in STAGE_KEYS],
    "signal_candidate_by_reco_bin",
    "signal_candidate_mass_window_by_reco_bin",
    "signal_candidate_contract_selected_by_reco_bin",
    "signal_candidate_recommended_selected_by_reco_bin",
    "signal_candidate_by_matched_gen_bin",
    "signal_candidate_mass_window_by_matched_gen_bin",
    "signal_candidate_contract_selected_by_matched_gen_bin",
    "signal_candidate_recommended_selected_by_matched_gen_bin",
    "d0_topology_stage_status",
    "hf_gap_stage_status",
    "promotion_status",
]

BIN_SUMMARY_COLUMNS = [
    "campaign_tag",
    "group_id",
    "source_id",
    "promptness",
    "photon_beam",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "files_processed",
    "input_entries",
    "generated_signal_d0_count",
    "generated_leading_signal_event_count",
]
for _stage in STAGE_KEYS:
    BIN_SUMMARY_COLUMNS.extend([f"{_stage}_count", f"{_stage}_efficiency", f"{_stage}_stat_uncertainty"])
BIN_SUMMARY_COLUMNS.extend(
    [
        "signal_candidate_by_reco_bin",
        "signal_candidate_mass_window_by_reco_bin",
        "signal_candidate_contract_selected_by_reco_bin",
        "signal_candidate_recommended_selected_by_reco_bin",
        "signal_candidate_by_matched_gen_bin",
        "signal_candidate_mass_window_by_matched_gen_bin",
        "signal_candidate_contract_selected_by_matched_gen_bin",
        "signal_candidate_recommended_selected_by_matched_gen_bin",
        "d0_topology_stage_status",
        "hf_gap_stage_status",
        "promotion_status",
    ]
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def read_manifest() -> list[dict[str, str]]:
    with MANIFEST_CSV.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_results(results_dir: Path) -> tuple[list[dict[str, object]], dict[str, int]]:
    by_index: dict[int, dict[str, object]] = {}
    duplicate_count = 0
    malformed_count = 0
    files = sorted(results_dir.glob("*.jsonl"))
    for path in files:
        with path.open() as handle:
            for line in handle:
                text = line.strip()
                if not text:
                    continue
                try:
                    row = json.loads(text)
                    index = int(row["global_file_index"])
                except Exception:
                    malformed_count += 1
                    continue
                if index in by_index:
                    duplicate_count += 1
                by_index[index] = row
    return [by_index[index] for index in sorted(by_index)], {
        "result_jsonl_files": len(files),
        "duplicate_result_rows": duplicate_count,
        "malformed_result_rows": malformed_count,
    }


def write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def kin_by_name() -> dict[str, dict[str, object]]:
    return {kin["name"]: kin for kin in KIN_BINS}


def bin_count(row: dict[str, object], key: str, bin_id: str) -> int:
    value = row.get(key, {})
    if not isinstance(value, dict):
        return 0
    return int(value.get(bin_id, 0))


def efficiency(numerator: int, denominator: int) -> tuple[float, float]:
    if denominator <= 0:
        return 0.0, 0.0
    eff = numerator / denominator
    return eff, math.sqrt(max(eff * (1.0 - eff), 0.0) / denominator)


def file_bin_rows(campaign_tag: str, results: list[dict[str, object]], promotion_status: str) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    kin_map = kin_by_name()
    for result in results:
        stage_status = result.get("applied_stage_status", {})
        reasons = result.get("unsupported_stage_reasons", {})
        for bin_id, kin in kin_map.items():
            row = {
                "campaign_tag": campaign_tag,
                "source_id": result["source_id"],
                "promptness": result["promptness"],
                "photon_beam": result["photon_beam"],
                "global_file_index": result["global_file_index"],
                "source_file_index": result["source_file_index"],
                "root_url": result["root_url"],
                "bin_id": bin_id,
                "pt_range_GeV": f"{kin['pt_low']:g}-{kin['pt_high']:g}",
                "abs_y_range": f"{kin['abs_y_low']:g}-{kin['abs_y_high']:g}",
                "generated_leading_signal_event_count": bin_count(result, "leading_signal_event_by_bin", bin_id),
                "signal_candidate_by_reco_bin": bin_count(result, "signal_candidate_by_reco_bin", bin_id),
                "signal_candidate_mass_window_by_reco_bin": bin_count(
                    result, "signal_candidate_mass_window_by_reco_bin", bin_id
                ),
                "signal_candidate_contract_selected_by_reco_bin": bin_count(
                    result, "signal_candidate_contract_selected_by_reco_bin", bin_id
                ),
                "signal_candidate_recommended_selected_by_reco_bin": bin_count(
                    result, "signal_candidate_recommended_selected_by_reco_bin", bin_id
                ),
                "signal_candidate_by_matched_gen_bin": bin_count(result, "signal_candidate_by_matched_gen_bin", bin_id),
                "signal_candidate_mass_window_by_matched_gen_bin": bin_count(
                    result, "signal_candidate_mass_window_by_matched_gen_bin", bin_id
                ),
                "signal_candidate_contract_selected_by_matched_gen_bin": bin_count(
                    result, "signal_candidate_contract_selected_by_matched_gen_bin", bin_id
                ),
                "signal_candidate_recommended_selected_by_matched_gen_bin": bin_count(
                    result, "signal_candidate_recommended_selected_by_matched_gen_bin", bin_id
                ),
                "d0_topology_stage_status": ";".join(
                    [
                        str(stage_status.get("d0_track_quality", "unknown")),
                        str(stage_status.get("d0_contract_topology_selected", "unknown")),
                        str(stage_status.get("d0_recommended_topology_selected", "unknown")),
                    ]
                ),
                "hf_gap_stage_status": stage_status.get(
                    "hf_gap_selected", reasons.get("hf_gap_selected", "unsupported_missing_branches")
                ),
                "promotion_status": promotion_status,
            }
            for stage in STAGE_KEYS:
                row[f"{stage}_count"] = bin_count(result, f"{stage}_by_bin", bin_id)
            out.append(row)
    return out


def grouped_results(results: list[dict[str, object]]) -> dict[tuple[str, str], list[dict[str, object]]]:
    groups: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    for result in results:
        groups[(f"source:{result['source_id']}", str(result["source_id"]))].append(result)
        groups[(f"promptness:{result['promptness']}", str(result["promptness"]))].append(result)
        groups[(f"beam:{result['photon_beam']}", str(result["photon_beam"]))].append(result)
        groups[("combined_official_twiki_2024_signal_mc", "combined")].append(result)
    return groups


def status_summary(items: list[dict[str, object]], key: str) -> str:
    counts: Counter[str] = Counter()
    for item in items:
        stage_status = item.get("applied_stage_status", {})
        if isinstance(stage_status, dict):
            counts[str(stage_status.get(key, "unknown"))] += 1
        else:
            counts["unknown"] += 1
    if not counts:
        return "unknown"
    if len(counts) == 1:
        return next(iter(counts))
    return ";".join(f"{status}:{count}" for status, count in sorted(counts.items()))


def aggregate_rows(campaign_tag: str, results: list[dict[str, object]], promotion_status: str) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    kin_map = kin_by_name()
    for (group_id, _group_value), items in sorted(grouped_results(results).items()):
        first = items[0]
        if group_id.startswith("source:"):
            source_id = first["source_id"]
            promptness = first["promptness"]
            photon_beam = first["photon_beam"]
        elif group_id.startswith("promptness:"):
            source_id = "combined"
            promptness = first["promptness"]
            photon_beam = "PhotonBeamA_plus_PhotonBeamB"
        elif group_id.startswith("beam:"):
            source_id = "combined"
            promptness = "prompt_plus_nonprompt"
            photon_beam = first["photon_beam"]
        else:
            source_id = "combined"
            promptness = "prompt_plus_nonprompt"
            photon_beam = "PhotonBeamA_plus_PhotonBeamB"

        for bin_id, kin in kin_map.items():
            denominator = sum(bin_count(item, "leading_signal_event_by_bin", bin_id) for item in items)
            row: dict[str, object] = {
                "campaign_tag": campaign_tag,
                "group_id": group_id,
                "source_id": source_id,
                "promptness": promptness,
                "photon_beam": photon_beam,
                "bin_id": bin_id,
                "pt_range_GeV": f"{kin['pt_low']:g}-{kin['pt_high']:g}",
                "abs_y_range": f"{kin['abs_y_low']:g}-{kin['abs_y_high']:g}",
                "files_processed": len(items),
                "input_entries": sum(int(item.get("input_entries", 0)) for item in items),
                "generated_signal_d0_count": sum(bin_count(item, "generated_signal_d0_by_bin", bin_id) for item in items),
                "generated_leading_signal_event_count": denominator,
                "signal_candidate_by_reco_bin": sum(bin_count(item, "signal_candidate_by_reco_bin", bin_id) for item in items),
                "signal_candidate_mass_window_by_reco_bin": sum(
                    bin_count(item, "signal_candidate_mass_window_by_reco_bin", bin_id) for item in items
                ),
                "signal_candidate_contract_selected_by_reco_bin": sum(
                    bin_count(item, "signal_candidate_contract_selected_by_reco_bin", bin_id) for item in items
                ),
                "signal_candidate_recommended_selected_by_reco_bin": sum(
                    bin_count(item, "signal_candidate_recommended_selected_by_reco_bin", bin_id) for item in items
                ),
                "signal_candidate_by_matched_gen_bin": sum(
                    bin_count(item, "signal_candidate_by_matched_gen_bin", bin_id) for item in items
                ),
                "signal_candidate_mass_window_by_matched_gen_bin": sum(
                    bin_count(item, "signal_candidate_mass_window_by_matched_gen_bin", bin_id) for item in items
                ),
                "signal_candidate_contract_selected_by_matched_gen_bin": sum(
                    bin_count(item, "signal_candidate_contract_selected_by_matched_gen_bin", bin_id) for item in items
                ),
                "signal_candidate_recommended_selected_by_matched_gen_bin": sum(
                    bin_count(item, "signal_candidate_recommended_selected_by_matched_gen_bin", bin_id) for item in items
                ),
                "d0_topology_stage_status": "applied_derived_track_quality_contract_and_recommended_topology",
                "hf_gap_stage_status": status_summary(items, "hf_gap_selected"),
                "promotion_status": promotion_status,
            }
            for stage in STAGE_KEYS:
                count = sum(bin_count(item, f"{stage}_by_bin", bin_id) for item in items)
                eff, unc = efficiency(count, denominator)
                row[f"{stage}_count"] = count
                row[f"{stage}_efficiency"] = f"{eff:.10g}"
                row[f"{stage}_stat_uncertainty"] = f"{unc:.10g}"
            rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-tag", default="first_file_per_source_pilot")
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=OUT_DIR / "first_file_per_source_pilot" / "results",
    )
    args = parser.parse_args()

    manifest_rows = read_manifest()
    expected_indices = {int(row["global_file_index"]) for row in manifest_rows}
    results, result_meta = read_results(args.results_dir)
    result_indices = {int(row["global_file_index"]) for row in results}
    missing_indices = sorted(expected_indices - result_indices)
    unexpected_indices = sorted(result_indices - expected_indices)
    succeeded = [row for row in results if row.get("status") == "succeeded"]
    failed = [row for row in results if row.get("status") != "succeeded"]
    all_succeeded = len(succeeded) == len(manifest_rows) and not failed and not missing_indices and not unexpected_indices
    hf_gap_status_counts: Counter[str] = Counter()
    for row in succeeded:
        stage_status = row.get("applied_stage_status", {})
        hf_gap_status_counts.update([str(stage_status.get("hf_gap_selected", "unknown"))])
    all_hf_gap_applied = bool(succeeded) and all(
        status.startswith("applied:") for status in hf_gap_status_counts
    )
    promotion_status = (
        "official_twiki_2024_selected_numerator_full_hf_gap_sidecar"
        if all_succeeded and all_hf_gap_applied
        else "official_twiki_2024_selected_numerator_full_available_stages_sidecar"
        if all_succeeded
        else "official_twiki_2024_selected_numerator_partial_or_pilot_available_stages_sidecar"
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base = OUT_DIR / f"twiki_2024_selected_numerator_{args.campaign_tag}"
    file_summary_jsonl = base.with_name(base.name + "_file_summary.jsonl")
    file_bin_csv = base.with_name(base.name + "_file_bins.csv")
    bin_summary_csv = base.with_name(base.name + "_bin_summary.csv")
    summary_json = base.with_name(base.name + "_summary.json")

    write_jsonl(file_summary_jsonl, results)
    write_csv(file_bin_csv, file_bin_rows(args.campaign_tag, results, promotion_status), FILE_BIN_COLUMNS)
    write_csv(bin_summary_csv, aggregate_rows(args.campaign_tag, succeeded, promotion_status), BIN_SUMMARY_COLUMNS)

    dgen_code_counts: Counter[str] = Counter()
    zdc_counts: Counter[str] = Counter()
    hf_gap_counts: Counter[str] = Counter()
    for row in succeeded:
        dgen_code_counts.update({key: int(value) for key, value in row.get("dgen_code_counts", {}).items()})
        zdc_counts.update({key: int(value) for key, value in row.get("zdc_diagnostic_event_counts", {}).items()})
        hf_gap_counts.update({key: int(value) for key, value in row.get("hf_gap_diagnostic_event_counts", {}).items()})

    summary = {
        "accepted_scope_requested": "Selected-D0 numerator available-stage sidecar from final Twiki 2024 forced-D0 signal-MC forests",
        "campaign_tag": args.campaign_tag,
        "input_manifest_csv": rel(MANIFEST_CSV),
        "input_manifest_csv_sha256": sha256(MANIFEST_CSV),
        "results_dir": rel(args.results_dir),
        "manifest_files_total": len(manifest_rows),
        "result_rows": len(results),
        "succeeded_files": len(succeeded),
        "failed_files": len(failed),
        "missing_files": len(missing_indices),
        "unexpected_files": len(unexpected_indices),
        "result_jsonl_files": result_meta["result_jsonl_files"],
        "duplicate_result_rows": result_meta["duplicate_result_rows"],
        "malformed_result_rows": result_meta["malformed_result_rows"],
        "source_file_counts_succeeded": dict(Counter(str(row["source_id"]) for row in succeeded)),
        "input_entries": sum(int(row.get("input_entries", 0)) for row in succeeded),
        "events_with_signal_d0": sum(int(row.get("events_with_signal_d0", 0)) for row in succeeded),
        "events_with_leading_signal_d0_in_analysis_bins": sum(
            int(row.get("events_with_leading_signal_d0_in_analysis_bins", 0)) for row in succeeded
        ),
        "generated_signal_d0_total": sum(int(row.get("generated_signal_d0_total", 0)) for row in succeeded),
        "generated_signal_d0_in_analysis_bins": sum(
            int(row.get("generated_signal_d0_in_analysis_bins", 0)) for row in succeeded
        ),
        "candidate_total": sum(int(row.get("candidate_total", 0)) for row in succeeded),
        "signal_candidate_total": sum(int(row.get("signal_candidate_total", 0)) for row in succeeded),
        "signal_candidate_mass_window_total": sum(
            int(row.get("signal_candidate_mass_window_total", 0)) for row in succeeded
        ),
        "signal_candidate_track_quality_total": sum(
            int(row.get("signal_candidate_track_quality_total", 0)) for row in succeeded
        ),
        "signal_candidate_contract_selected_total": sum(
            int(row.get("signal_candidate_contract_selected_total", 0)) for row in succeeded
        ),
        "signal_candidate_recommended_selected_total": sum(
            int(row.get("signal_candidate_recommended_selected_total", 0)) for row in succeeded
        ),
        "signal_candidate_leading_match_total": sum(
            int(row.get("signal_candidate_leading_match_total", 0)) for row in succeeded
        ),
        "signal_candidate_same_genbin_total": sum(
            int(row.get("signal_candidate_same_genbin_total", 0)) for row in succeeded
        ),
        "swapped_candidate_total": sum(int(row.get("swapped_candidate_total", 0)) for row in succeeded),
        "dgen_code_counts": dict(dgen_code_counts.most_common(20)),
        "zdc_diagnostic_event_counts": dict(sorted(zdc_counts.items())),
        "hf_gap_diagnostic_event_counts": dict(sorted(hf_gap_counts.items())),
        "hf_gap_stage_status_counts": dict(sorted(hf_gap_status_counts.items())),
        "file_summary_jsonl": rel(file_summary_jsonl),
        "file_summary_jsonl_sha256": sha256(file_summary_jsonl),
        "file_bins_csv": rel(file_bin_csv),
        "file_bins_csv_sha256": sha256(file_bin_csv),
        "bin_summary_csv": rel(bin_summary_csv),
        "bin_summary_csv_sha256": sha256(bin_summary_csv),
        "failed_file_indices": [row.get("global_file_index") for row in failed],
        "missing_file_indices_head": missing_indices[:50],
        "unexpected_file_indices_head": unexpected_indices[:50],
        "available_stage_scope": [
            "generated leading-D0 denominators from Dfinder/ntGen GisSignal",
            "truth-matched reconstructed D0 candidates from Dfinder/ntDkpi Dgen==23333",
            "truth-matched mass-window candidates with 1.70 <= Dmass <= 2.00",
            "derived D0 track-quality candidates using highPurity, |eta|, daughter pT, and pT-error cuts",
            "derived D0 topology candidates using both analysis-contract and recommended rectangular cuts",
            "partial primary+cluster event-filter counters when pprimaryVertexFilter and pclusterCompatibilityFilter are present",
            "beam-matched nominal HF rapidity-gap counters from direct gap branches or hiHFPlus/Minus_pfle1 leading-PF energy equivalents",
        ],
        "unsupported_final_stages": []
        if all_hf_gap_applied
        else [
            "Some files lack direct gap branches and hiHFPlus/Minus_pfle1 leading-PF energy equivalents",
        ],
        "promotion_status": promotion_status,
    }
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if not failed and not unexpected_indices else 1


if __name__ == "__main__":
    raise SystemExit(main())
