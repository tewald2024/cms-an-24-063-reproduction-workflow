#!/usr/bin/env python3
"""Aggregate generated-D0 denominator chunk JSONL outputs into sidecars."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import produce_twiki_2024_generated_d0_denominator_lxplus as producer


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
OUT_DIR = DERIVED_DIR / "twiki_2024_generated_d0_denominator"
MANIFEST_CSV = OUT_DIR / "twiki_2024_official_signal_mc_forest_files.csv"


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
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-tag", default="full_condor_20260621")
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=OUT_DIR / "full_condor_20260621" / "results",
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
    promotion_status = (
        "official_twiki_2024_generated_d0_denominator_full_sidecar"
        if all_succeeded
        else "official_twiki_2024_generated_d0_denominator_partial_sidecar"
    )

    base = OUT_DIR / f"twiki_2024_generated_d0_denominator_{args.campaign_tag}"
    file_summary_jsonl = base.with_name(base.name + "_file_summary.jsonl")
    file_bin_csv = base.with_name(base.name + "_file_bins.csv")
    bin_summary_csv = base.with_name(base.name + "_bin_summary.csv")
    summary_json = base.with_name(base.name + "_summary.json")

    write_jsonl(file_summary_jsonl, results)
    write_csv(
        file_bin_csv,
        producer.file_bin_rows(args.campaign_tag, results, promotion_status),
        producer.FILE_BIN_COLUMNS,
    )
    write_csv(
        bin_summary_csv,
        producer.aggregate_rows(args.campaign_tag, succeeded, promotion_status),
        producer.BIN_SUMMARY_COLUMNS,
    )

    signal_type_counts: Counter[str] = Counter()
    for row in succeeded:
        signal_type_counts.update({key: int(value) for key, value in row.get("g_signal_type_counts", {}).items()})

    summary = {
        "accepted_scope_requested": "Aggregated generated-D0 denominator sidecar from final Twiki 2024 forced-D0 signal-MC forests",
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
        "g_signal_type_counts": dict(sorted(signal_type_counts.items())),
        "file_summary_jsonl": rel(file_summary_jsonl),
        "file_summary_jsonl_sha256": sha256(file_summary_jsonl),
        "file_bins_csv": rel(file_bin_csv),
        "file_bins_csv_sha256": sha256(file_bin_csv),
        "bin_summary_csv": rel(bin_summary_csv),
        "bin_summary_csv_sha256": sha256(bin_summary_csv),
        "failed_file_indices": [row.get("global_file_index") for row in failed],
        "missing_file_indices_head": missing_indices[:50],
        "unexpected_file_indices_head": unexpected_indices[:50],
        "normalization_scope": "Counts generated signal D0 objects from Dfinder/ntGen using GisSignal; promptness class comes from the official Twiki source row.",
        "promotion_status": promotion_status,
    }
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if all_succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
