#!/usr/bin/env python3
"""Probe representative Vanderbilt ReForest ROOT files on lxplus.

Run this on a host with ROOT and a valid VOMS proxy.  It opens one file per
HIForward directory from the recovered ROOT-file manifest and records top-level
keys plus candidate tree names.  The output is an access/schema probe only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import ROOT


DEFAULT_XRD = "root://xrootd-vanderbilt.sites.opensciencegrid.org//"
TREE_CANDIDATES = [
    "Tree",
    "hiEvtAnalyzer/HiTree",
    "hltanalysis/HltTree",
    "skimanalysis/HltTree",
    "ggHiNtuplizer/EventTree",
    "hltobject/jetObjTree",
    "hltobject/trackObjTree",
    "Dfinder/ntDkpi",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def root_url(xrd: str, path: str) -> str:
    clean_path = path.lstrip("/")
    if xrd.endswith("//"):
        return f"{xrd}{clean_path}"
    if xrd.startswith("root://"):
        return f"{xrd.rstrip('/')}//{clean_path}"
    return f"{xrd.rstrip('/')}/{clean_path}"


def read_manifest(path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with path.open() as handle:
        for line in handle:
            pieces = line.rstrip("\n").split("\t")
            if len(pieces) != 4:
                raise ValueError(f"Malformed manifest row: {line!r}")
            rows.append(
                {
                    "hi_forward": pieces[0],
                    "timestamp_dir": pieces[1],
                    "leaf_dir": pieces[2],
                    "root_path": pieces[3],
                }
            )
    return rows


def first_per_hi(rows: list[dict[str, str]], limit: int | None) -> list[dict[str, str]]:
    selected: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in rows:
        hi = row["hi_forward"]
        if hi in seen:
            continue
        selected.append(row)
        seen.add(hi)
        if limit is not None and len(selected) >= limit:
            break
    return selected


def object_class(root_file: ROOT.TFile, name: str) -> str:
    obj = root_file.Get(name)
    if not obj:
        return ""
    return obj.ClassName()


def tree_entries(root_file: ROOT.TFile, name: str) -> int | None:
    obj = root_file.Get(name)
    if not obj or not hasattr(obj, "GetEntries"):
        return None
    return int(obj.GetEntries())


def probe_one(row: dict[str, str], xrd: str) -> dict[str, object]:
    url = root_url(xrd, row["root_path"])
    result: dict[str, object] = {
        "hi_forward": row["hi_forward"],
        "root_path": row["root_path"],
        "root_url": url,
        "open_status": "not_opened",
        "is_zombie": "",
        "top_level_keys": "",
        "top_level_key_count": 0,
        "tree_candidates_present": "",
        "tree_candidate_entries": "",
        "probe_status": "not_started",
        "error": "",
    }
    try:
        root_file = ROOT.TFile.Open(url, "READ")
        if not root_file:
            result["open_status"] = "failed_null_file"
            result["probe_status"] = "blocked_open_failed"
            return result
        result["open_status"] = "opened"
        result["is_zombie"] = bool(root_file.IsZombie())
        if root_file.IsZombie():
            result["probe_status"] = "blocked_zombie_file"
            root_file.Close()
            return result
        keys = [key.GetName() for key in root_file.GetListOfKeys()]
        result["top_level_keys"] = ";".join(keys[:60])
        result["top_level_key_count"] = len(keys)
        present = []
        entries = []
        for candidate in TREE_CANDIDATES:
            cls = object_class(root_file, candidate)
            if not cls:
                continue
            present.append(f"{candidate}:{cls}")
            n_entries = tree_entries(root_file, candidate)
            if n_entries is not None:
                entries.append(f"{candidate}:{n_entries}")
        result["tree_candidates_present"] = ";".join(present)
        result["tree_candidate_entries"] = ";".join(entries)
        result["probe_status"] = "opened_with_candidate_trees" if present else "opened_no_known_candidate_tree"
        root_file.Close()
    except Exception as exc:  # ROOT can raise cppyy exceptions.
        result["open_status"] = "exception"
        result["probe_status"] = "blocked_exception"
        result["error"] = repr(exc)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    parser.add_argument("--out-summary", type=Path, required=True)
    parser.add_argument("--xrd", default=DEFAULT_XRD)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    rows = read_manifest(args.manifest)
    selected = first_per_hi(rows, args.limit)
    probe_rows = [probe_one(row, args.xrd) for row in selected]

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "hi_forward",
        "root_path",
        "root_url",
        "open_status",
        "is_zombie",
        "top_level_keys",
        "top_level_key_count",
        "tree_candidates_present",
        "tree_candidate_entries",
        "probe_status",
        "error",
    ]
    with args.out_csv.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(probe_rows)

    opened = sum(1 for row in probe_rows if row["open_status"] == "opened" and row["is_zombie"] is False)
    with_candidate_trees = sum(1 for row in probe_rows if row["probe_status"] == "opened_with_candidate_trees")
    summary = {
        "accepted_scope_requested": "Representative ROOT open/schema probe for recovered Vanderbilt source paths; not a skim or correction input.",
        "manifest": str(args.manifest),
        "manifest_sha256": sha256(args.manifest),
        "probed_rows": len(probe_rows),
        "opened_non_zombie_rows": opened,
        "opened_with_candidate_trees": with_candidate_trees,
        "probe_status_counts": {
            status: sum(1 for row in probe_rows if row["probe_status"] == status)
            for status in sorted({str(row["probe_status"]) for row in probe_rows})
        },
        "out_csv": str(args.out_csv),
        "out_csv_sha256": sha256(args.out_csv),
        "promotion_status": "representative_root_schema_probe_not_canonical_skim",
        "remaining_blockers": [
            "Run full canonical skim production over selected source files.",
            "Validate required branches and event-denominator preservation on produced skims.",
            "Promote source skims only after checksums and reviewer gates are complete.",
        ],
    }
    args.out_summary.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
