#!/usr/bin/env python3
"""Build and optionally validate the Twiki 2024 HF-gap sidecar output manifest."""

from __future__ import annotations

import argparse
import csv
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
    / "twiki_2024_hf_gap_sidecar"
    / "crab_20260622_mit"
)
INPUT_CSV = CAMPAIGN_DIR / "output_lists_20260622" / "twiki_2024_hf_gap_sidecar_output_urls.csv"
OUT_DIR = CAMPAIGN_DIR / "output_manifest_20260622"

EXPECTED_BRANCHES = [
    "run",
    "lumi",
    "evt",
    "event",
    "nPackedPFCandidates",
    "nHFPFPlus",
    "nHFPFMinus",
    "HFEMaxPlus",
    "HFEMaxMinus",
    "hiHFPlus_pf",
    "hiHFMinus_pf",
    "gapgammaN",
    "gapNgamma",
    "hfPlusGapThresholdGeV",
    "hfMinusGapThresholdGeV",
    "etaMinAbs",
    "etaMaxAbs",
]


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(WORKDIR))
    except ValueError:
        return str(path)


def parse_output_url(url: str) -> dict[str, str]:
    logical = url.split("//store/", 1)
    store_path = "/store/" + logical[1] if len(logical) == 2 else ""
    parts = store_path.strip("/").split("/") if store_path else []

    job_id = ""
    match = re.search(r"hf_gap_sidecar_(\d+)\.root$", url)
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


def validate_root_file(ROOT: Any, url: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "file_size_bytes": -1,
        "tree_path": "",
        "tree_entries": -1,
        "branch_count": -1,
        "missing_branches": "",
        "validation_status": "not_validated",
        "validation_error": "",
    }
    try:
        root_file = ROOT.TFile.Open(url, "READ")
        if not root_file or root_file.IsZombie():
            out["validation_status"] = "open_failed"
            out["validation_error"] = "TFile.Open returned null or zombie"
            return out

        out["file_size_bytes"] = int(root_file.GetSize())
        tree = root_file.Get("hfGapSidecar/hfGapSidecar")
        tree_path = "hfGapSidecar/hfGapSidecar"
        if not tree:
            tree = root_file.Get("hfGapSidecar")
            tree_path = "hfGapSidecar"
        if not tree or not hasattr(tree, "GetEntries"):
            out["validation_status"] = "tree_missing"
            out["validation_error"] = "Missing hfGapSidecar/hfGapSidecar tree"
            root_file.Close()
            return out

        branches = tree.GetListOfBranches()
        branch_names = {
            branches.At(index).GetName() for index in range(branches.GetEntries())
        }
        missing = [name for name in EXPECTED_BRANCHES if name not in branch_names]
        out["tree_path"] = tree_path
        out["tree_entries"] = int(tree.GetEntries())
        out["branch_count"] = int(branches.GetEntries())
        out["missing_branches"] = ";".join(missing)
        out["validation_status"] = "validated" if not missing else "missing_branches"
        root_file.Close()
        return out
    except Exception as exc:  # noqa: BLE001 - record ROOT/XRootD exceptions as data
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
        parsed = parse_output_url(row["output_url"])
        out: dict[str, Any] = {
            "source_id": row["source_id"],
            "promptness": row["promptness"],
            "photon_beam": row["photon_beam"],
            "output_index": row["output_index"],
            **parsed,
            "output_url": row["output_url"],
            "file_size_bytes": -1,
            "tree_path": "",
            "tree_entries": -1,
            "branch_count": -1,
            "missing_branches": "",
            "validation_status": "not_validated",
            "validation_error": "",
        }
        if validate:
            out.update(validate_root_file(root, row["output_url"]))
        rows.append(out)
        if validate and len(rows) % 100 == 0:
            print(f"validated {len(rows)} / {len(input_rows)}", flush=True)
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "source_id",
        "promptness",
        "photon_beam",
        "output_index",
        "crab_job_id",
        "dataset_dir",
        "crab_request_dir",
        "crab_timestamp",
        "crab_subdir",
        "output_file_name",
        "file_size_bytes",
        "tree_path",
        "tree_entries",
        "branch_count",
        "missing_branches",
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
    entries_by_source: dict[str, int] = {}
    size_by_source: dict[str, int] = {}
    for row in rows:
        entries_by_source.setdefault(row["source_id"], 0)
        size_by_source.setdefault(row["source_id"], 0)
        entries = int(row["tree_entries"])
        size = int(row["file_size_bytes"])
        if entries >= 0:
            entries_by_source[row["source_id"]] += entries
        if size >= 0:
            size_by_source[row["source_id"]] += size

    return {
        "input_csv": rel(input_csv),
        "output_csv": rel(output_csv),
        "rows": len(rows),
        "validated": validate,
        "expected_branches": EXPECTED_BRANCHES,
        "row_counts_by_source": dict(sorted(by_source.items())),
        "validation_status_counts": dict(sorted(validation_counts.items())),
        "tree_entries_by_source": dict(sorted(entries_by_source.items())),
        "file_size_bytes_by_source": dict(sorted(size_by_source.items())),
        "tree_entries_total": sum(entries_by_source.values()),
        "file_size_bytes_total": sum(size_by_source.values()),
        "status": (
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
    output_csv = args.out_dir / "twiki_2024_hf_gap_sidecar_file_manifest.csv"
    summary_path = args.out_dir / "twiki_2024_hf_gap_sidecar_file_manifest_summary.json"
    write_csv(output_csv, rows)
    summary = build_summary(rows, args.input_csv, output_csv, args.validate_root)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
