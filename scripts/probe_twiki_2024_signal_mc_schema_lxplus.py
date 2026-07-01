#!/usr/bin/env python3
"""Probe final Twiki 2024 signal-MC forest schemas on lxplus.

This records the branch/tree evidence needed before producing generated-D0
denominator sidecars.  It opens one validated forest ROOT file per final signal
source row and writes local JSON/CSV audit products.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
VALIDATION_CSV = DERIVED_DIR / "lxplus_validation" / "twiki_2024_official_mc_lxplus_validation.csv"
OUT_DIR = DERIVED_DIR / "twiki_2024_generated_d0_denominator"

OUT_JSON = OUT_DIR / "twiki_2024_signal_mc_schema_probe.json"
OUT_BRANCH_CSV = OUT_DIR / "twiki_2024_signal_mc_schema_probe_branches.csv"
OUT_SUMMARY = OUT_DIR / "twiki_2024_signal_mc_schema_probe_summary.json"

REMOTE_HOST = "tewaldjr@lxplus.cern.ch"
PROXY_PATH = "/afs/cern.ch/user/t/tewaldjr/codex_twiki_2024_mc_validate_20260620/x509up_u186702"

INTERESTING_EXACT = [
    "Run",
    "Event",
    "Lumi",
    "ProcessID",
    "selectedVtxFilter",
    "nVtx",
    "ClusterCompatibilityFilter",
    "cscTightHalo2015Filter",
    "ZDCgammaN",
    "ZDCNgamma",
    "gapgammaN",
    "gapNgamma",
    "HFEMaxPlus",
    "HFEMaxMinus",
    "Gsize",
    "Gpt",
    "Gy",
    "GisSignalCalc",
    "GisSignalCalcPrompt",
    "GisSignalCalcFeeddown",
    "Dsize",
    "Dpt",
    "Dy",
    "Dmass",
    "Dgen",
    "DisSignalCalc",
    "DisSignalCalcPrompt",
    "DisSignalCalcFeeddown",
]

TREE_CANDIDATES = [
    "Tree",
    "Dfinder/ntGen",
    "Dfinder/ntDkpi",
    "hiEvtAnalyzer/HiTree",
    "skimanalysis/HltTree",
    "hltanalysis/HltTree",
    "PbPbTracks/trackTree",
]


REMOTE_CODE = r"""
import json
import os
import sys
import traceback

import ROOT

ROOT.gROOT.SetBatch(True)
payload = json.loads(r'''PAYLOAD_JSON''')
os.environ["X509_USER_PROXY"] = payload["proxy_path"]

interesting_exact = set(payload["interesting_exact"])
tree_candidates = payload["tree_candidates"]

def all_tree_paths(root_file):
    out = []
    for key in root_file.GetListOfKeys():
        obj = key.ReadObj()
        name = key.GetName()
        if obj.InheritsFrom("TTree"):
            out.append(name)
        if obj.InheritsFrom("TDirectory"):
            for child_key in obj.GetListOfKeys():
                child = child_key.ReadObj()
                if child.InheritsFrom("TTree"):
                    out.append("%s/%s" % (name, child_key.GetName()))
    return sorted(out)

def leaf_type(branch):
    leaves = branch.GetListOfLeaves()
    if not leaves or leaves.GetEntries() == 0:
        return ""
    leaf = leaves.At(0)
    return "%s/%s" % (leaf.GetTypeName(), leaf.GetLenType())

def leaf_count_name(branch):
    leaves = branch.GetListOfLeaves()
    if not leaves or leaves.GetEntries() == 0:
        return ""
    leaf = leaves.At(0)
    count = leaf.GetLeafCount()
    return count.GetName() if count else ""

def interesting_branch(name):
    lower = name.lower()
    return (
        name in interesting_exact
        or "signal" in lower
        or "gen" in lower
        or lower.startswith("g")
        or "zdc" in lower
        or "gap" in lower
        or "hfemax" in lower
        or "filter" in lower
        or name in ("run", "lumi", "evt", "RunNo", "LumiNo", "EvtNo")
    )

def branch_records(tree):
    branches = tree.GetListOfBranches()
    records = []
    for index in range(branches.GetEntries()):
        branch = branches.At(index)
        name = branch.GetName()
        if interesting_branch(name):
            records.append(
                {
                    "name": name,
                    "leaf_type": leaf_type(branch),
                    "leaf_count": leaf_count_name(branch),
                    "required_exact": name in interesting_exact,
                }
            )
    return records

def probe_one(row):
    result = {
        "source_id": row["source_id"],
        "promptness": row["promptness"],
        "photon_beam": row["photon_beam"],
        "root_url": row["root_url"],
        "open_status": "not_opened",
        "is_zombie": "",
        "all_tree_paths": [],
        "trees": [],
        "schema_status": "not_started",
        "error": "",
    }
    try:
        root_file = ROOT.TFile.Open(row["root_url"], "READ")
        if not root_file:
            result["open_status"] = "failed_null_file"
            result["schema_status"] = "failed_open"
            return result
        result["open_status"] = "opened"
        result["is_zombie"] = bool(root_file.IsZombie())
        if root_file.IsZombie():
            result["schema_status"] = "failed_zombie"
            root_file.Close()
            return result
        result["all_tree_paths"] = all_tree_paths(root_file)
        for tree_path in tree_candidates:
            tree = root_file.Get(tree_path)
            if not tree:
                continue
            branches = branch_records(tree)
            result["trees"].append(
                {
                    "tree_path": tree_path,
                    "entries": int(tree.GetEntries()),
                    "branch_count": int(tree.GetListOfBranches().GetEntries()),
                    "interesting_branches": branches,
                    "interesting_branch_names": [item["name"] for item in branches],
                }
            )
        has_gen = any(
            set(["Gpt", "Gy"]).issubset(set(tree["interesting_branch_names"]))
            and ("GisSignal" in set(tree["interesting_branch_names"]) or "GisSignalCalc" in set(tree["interesting_branch_names"]))
            for tree in result["trees"]
        )
        result["schema_status"] = (
            "has_generated_d0_raw_signal_branches" if has_gen else "missing_generated_d0_signal_branches"
        )
        root_file.Close()
    except Exception as exc:
        result["open_status"] = "exception"
        result["schema_status"] = "exception"
        result["error"] = repr(exc)
        traceback.print_exc(file=sys.stderr)
    return result

results = [probe_one(row) for row in payload["rows"]]
print("JSON_RESULT_START")
print(json.dumps(results, indent=2, sort_keys=True))
print("JSON_RESULT_END")
"""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def root_url(host: str, path: str) -> str:
    return f"root://{host}//{path.lstrip('/')}"


def read_rows() -> list[dict[str, str]]:
    with VALIDATION_CSV.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    selected = []
    for row in rows:
        if row["validation_status"] != "validated_lxplus_voms_forest_access":
            continue
        selected.append(
            {
                "source_id": row["source_id"],
                "promptness": row["promptness"],
                "photon_beam": row["photon_beam"],
                "root_url": root_url(row["forest_host"], row["forest_first_root_file"]),
            }
        )
    return selected


def run_remote(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    payload = {
        "proxy_path": PROXY_PATH,
        "rows": rows,
        "interesting_exact": INTERESTING_EXACT,
        "tree_candidates": TREE_CANDIDATES,
    }
    remote_code = REMOTE_CODE.replace("PAYLOAD_JSON", json.dumps(payload, sort_keys=True))
    proc = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=20",
            REMOTE_HOST,
            "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; python3 -",
        ],
        input=remote_code,
        text=True,
        capture_output=True,
        timeout=600,
    )
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError((proc.stdout[-5000:] + proc.stderr[-5000:]).strip())
    results = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    if proc.returncode != 0:
        raise RuntimeError(json.dumps({"returncode": proc.returncode, "results": results, "stderr": proc.stderr}, indent=2))
    return results


def write_branch_csv(results: list[dict[str, object]]) -> None:
    rows = []
    for result in results:
        for tree in result.get("trees", []):
            for branch in tree.get("interesting_branches", []):
                rows.append(
                    {
                        "source_id": result["source_id"],
                        "promptness": result["promptness"],
                        "photon_beam": result["photon_beam"],
                        "root_url": result["root_url"],
                        "tree_path": tree["tree_path"],
                        "tree_entries": tree["entries"],
                        "tree_branch_count": tree["branch_count"],
                        "branch_name": branch["name"],
                        "leaf_type": branch["leaf_type"],
                        "leaf_count": branch["leaf_count"],
                        "required_exact": str(branch["required_exact"]).lower(),
                    }
                )
    columns = [
        "source_id",
        "promptness",
        "photon_beam",
        "root_url",
        "tree_path",
        "tree_entries",
        "tree_branch_count",
        "branch_name",
        "leaf_type",
        "leaf_count",
        "required_exact",
    ]
    with OUT_BRANCH_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = read_rows()
    results = run_remote(rows)
    OUT_JSON.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    write_branch_csv(results)

    status_counts = {
        status: sum(1 for row in results if row.get("schema_status") == status)
        for status in sorted({str(row.get("schema_status")) for row in results})
    }
    summary = {
        "accepted_scope_requested": "lxplus schema probe for official Twiki 2024 forced-D0 signal-MC generated-D0 denominator production",
        "validation_csv": rel(VALIDATION_CSV),
        "validation_csv_sha256": sha256(VALIDATION_CSV),
        "source_rows": len(results),
        "schema_status_counts": status_counts,
        "rows_with_generated_d0_branches": status_counts.get("has_generated_d0_raw_signal_branches", 0),
        "probe_json": rel(OUT_JSON),
        "probe_json_sha256": sha256(OUT_JSON),
        "branch_csv": rel(OUT_BRANCH_CSV),
        "branch_csv_sha256": sha256(OUT_BRANCH_CSV),
        "promotion_status": "schema_probe_only_not_denominator_sidecar",
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
