#!/usr/bin/env python3
"""Build and optionally validate the trigger-denominator sidecar output manifest."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
CAMPAIGN_DIR = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "trigger_denominator_sidecar"
    / "crab_20260623_mit"
)
INPUT_CSV = CAMPAIGN_DIR / "output_lists_20260623" / "trigger_denominator_sidecar_output_urls.csv"
OUT_DIR = CAMPAIGN_DIR / "output_manifest_20260623"

EXPECTED_TREES = {
    "summary": [
        "totalEvents",
        "hltValidEvents",
        "zdcAcceptEvents",
        "lowPtAcceptEvents",
        "highPtAcceptEvents",
    ],
    "lumiSummary": ["run", "lumi", "events", "zdcAccept", "lowPtAccept", "highPtAccept"],
    "leadingTrackBins": ["ptBin", "etaBin", "events", "zdcAccept", "lowPtAccept", "highPtAccept"],
    "triggerPathCounts": ["pathName", "eventsSeen", "eventsAccepted"],
    "eventSample": ["run", "lumi", "event", "hltValid"],
}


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


def parse_output_url(url: str) -> dict[str, str]:
    logical = url.split("//store/", 1)
    store_path = "/store/" + logical[1] if len(logical) == 2 else ""
    parts = store_path.strip("/").split("/") if store_path else []
    job_id = ""
    match = re.search(r"trigger_denominator_sidecar_(\d+)\.root$", url)
    if match:
        job_id = match.group(1)
    return {
        "store_path": store_path,
        "dataset_dir": parts[5] if len(parts) > 5 else "",
        "crab_request_dir": parts[6] if len(parts) > 6 else "",
        "crab_timestamp": parts[7] if len(parts) > 7 else "",
        "crab_subdir": parts[8] if len(parts) > 8 else "",
        "output_file_name": parts[9] if len(parts) > 9 else "",
        "crab_job_id": job_id,
    }


def import_root() -> Any:
    import ROOT  # type: ignore

    ROOT.gROOT.SetBatch(True)
    return ROOT


def branch_names(tree: Any) -> set[str]:
    branches = tree.GetListOfBranches()
    return {branches.At(index).GetName() for index in range(branches.GetEntries())}


def validate_root_file(root: Any, url: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "file_size_bytes": -1,
        "validation_status": "not_validated",
        "validation_error": "",
    }
    for name in EXPECTED_TREES:
        out[f"{name}_entries"] = -1
        out[f"{name}_missing_branches"] = ""
    try:
        root_file = root.TFile.Open(url, "READ")
        if not root_file or root_file.IsZombie():
            out["validation_status"] = "open_failed"
            out["validation_error"] = "TFile.Open returned null or zombie"
            return out
        out["file_size_bytes"] = int(root_file.GetSize())
        missing_trees: list[str] = []
        missing_branches_all: list[str] = []
        for tree_name, expected_branches in EXPECTED_TREES.items():
            tree = root_file.Get(f"triggerDenominatorSidecar/{tree_name}")
            if not tree:
                missing_trees.append(tree_name)
                continue
            out[f"{tree_name}_entries"] = int(tree.GetEntries())
            names = branch_names(tree)
            missing = [branch for branch in expected_branches if branch not in names]
            out[f"{tree_name}_missing_branches"] = ";".join(missing)
            missing_branches_all.extend(f"{tree_name}:{branch}" for branch in missing)
        if missing_trees:
            out["validation_status"] = "tree_missing"
            out["validation_error"] = ";".join(missing_trees)
        elif missing_branches_all:
            out["validation_status"] = "missing_branches"
            out["validation_error"] = ";".join(missing_branches_all)
        else:
            out["validation_status"] = "validated"
        root_file.Close()
        return out
    except Exception as exc:  # noqa: BLE001 - ROOT/XRootD failures are data here
        out["validation_status"] = "exception"
        out["validation_error"] = repr(exc)
        return out


def build_rows(input_csv: Path, validate: bool, limit: int | None) -> list[dict[str, Any]]:
    root = import_root() if validate else None
    with input_csv.open(newline="") as handle:
        input_rows = list(csv.DictReader(handle))
    if limit is not None:
        input_rows = input_rows[:limit]
    rows: list[dict[str, Any]] = []
    for row in input_rows:
        out: dict[str, Any] = {
            "source_id": row["source_id"],
            "dataset": row["dataset"],
            "output_index": row["output_index"],
            **parse_output_url(row["output_url"]),
            "output_url": row["output_url"],
            "file_size_bytes": -1,
            "validation_status": "not_validated",
            "validation_error": "",
        }
        for name in EXPECTED_TREES:
            out[f"{name}_entries"] = -1
            out[f"{name}_missing_branches"] = ""
        if validate and root is not None:
            out.update(validate_root_file(root, row["output_url"]))
        rows.append(out)
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "source_id",
        "dataset",
        "output_index",
        "crab_job_id",
        "dataset_dir",
        "crab_request_dir",
        "crab_timestamp",
        "crab_subdir",
        "output_file_name",
        "file_size_bytes",
        *[f"{name}_entries" for name in EXPECTED_TREES],
        *[f"{name}_missing_branches" for name in EXPECTED_TREES],
        "validation_status",
        "validation_error",
        "store_path",
        "output_url",
    ]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_summary(rows: list[dict[str, Any]], input_csv: Path, output_csv: Path, validate: bool) -> dict[str, Any]:
    by_source = Counter(row["source_id"] for row in rows)
    validation_counts = Counter(row["validation_status"] for row in rows)
    events_by_source: dict[str, int] = {}
    for row in rows:
        events_by_source.setdefault(row["source_id"], 0)
        entries = int(row["summary_entries"])
        if entries >= 0:
            events_by_source[row["source_id"]] += entries
    return {
        "accepted_scope_requested": "Trigger-denominator sidecar output-file manifest.",
        "input_csv": rel(input_csv),
        "input_csv_sha256": sha256(input_csv) if input_csv.exists() else "",
        "output_csv": rel(output_csv),
        "output_csv_sha256": sha256(output_csv),
        "rows": len(rows),
        "validated": validate,
        "expected_trees": EXPECTED_TREES,
        "row_counts_by_source": dict(sorted(by_source.items())),
        "validation_status_counts": dict(sorted(validation_counts.items())),
        "summary_tree_rows_by_source": dict(sorted(events_by_source.items())),
        "promotion_status": (
            "manifest_validated_all_rows"
            if validate and validation_counts == {"validated": len(rows)}
            else "manifest_built_with_validation_issues"
            if validate
            else "manifest_built_not_validated"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", type=Path, default=INPUT_CSV)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--validate-root", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    rows = build_rows(args.input_csv, args.validate_root, args.limit)
    output_csv = args.out_dir / "trigger_denominator_sidecar_file_manifest.csv"
    summary_json = args.out_dir / "trigger_denominator_sidecar_file_manifest_summary.json"
    write_csv(output_csv, rows)
    summary = build_summary(rows, args.input_csv, output_csv, args.validate_root)
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
