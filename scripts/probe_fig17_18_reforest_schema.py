#!/usr/bin/env python3
"""Probe the Vanderbilt primary ReForest schema needed by Figures 017/018."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
PROBE_DIR = RUN_DIR / "branch_probes"

SAMPLE_URL = (
    "root://xrootd-vanderbilt.sites.opensciencegrid.org//store/user/jdlang/Run3_PbPbUPC/"
    "Forest_2023_Jan2024ReReco_2025Reforest/HIForward0/"
    "crab_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward0/260212_170406/0000/"
    "HiForest_2023PbPbUPC_Jan24Reco_1.root"
)

JSON_OUT = PROBE_DIR / "figure017_018_primary_reforest_schema_probe.json"
CSV_OUT = PROBE_DIR / "figure017_018_primary_reforest_schema_branches.csv"


REMOTE = r'''
import json
import ROOT

url = "URL_PLACEHOLDER"
targets = [
    "hltanalysis/HltTree",
    "skimanalysis/HltTree",
    "hiEvtAnalyzer/HiTree",
    "PbPbTracks/trackTree",
    "Dfinder/ntDkpi",
]

def leaf_type(branch):
    leaves = branch.GetListOfLeaves()
    if not leaves or leaves.GetEntries() == 0:
        return ""
    leaf = leaves.At(0)
    return "%s/%s" % (leaf.GetTypeName(), leaf.GetLenType())

def role_for(tree_path, branch):
    low = branch.lower()
    roles = []
    if branch in ("nRun", "RunNo", "run", "Run"):
        roles.append("event_run")
    if branch in ("nLumi", "LumiNo", "LumiBlock", "lumi", "Lumi"):
        roles.append("event_lumi")
    if branch in ("nEv", "EvtNo", "Event", "event"):
        roles.append("event_number")
    if tree_path == "PbPbTracks/trackTree":
        if branch in ("nTrk", "nVtx"):
            roles.append("event_count")
        if branch in ("trkPt", "trkEta", "trkPhi", "trkCharge"):
            roles.append("charged_track_observable")
        if "purity" in low or "quality" in low:
            roles.append("track_quality_candidate")
    if tree_path == "Dfinder/ntDkpi":
        if branch in ("Dsize", "Dmass", "Dpt", "Dy", "DpassCutNominal"):
            roles.append("d0_candidate_selection")
    return ",".join(roles)

def get_object(root_file, path):
    obj = root_file.Get(path)
    return obj if obj and obj.InheritsFrom("TTree") else None

root_file = ROOT.TFile.Open(url)
result = {
    "sample_url": url,
    "open_status": "opened" if root_file and not root_file.IsZombie() else "failed",
    "trees": [],
    "all_tree_paths": [],
}
if not root_file or root_file.IsZombie():
    print("JSON_RESULT_START")
    print(json.dumps(result, indent=2, sort_keys=True))
    print("JSON_RESULT_END")
    raise SystemExit(1)

for key in root_file.GetListOfKeys():
    obj = key.ReadObj()
    if obj.InheritsFrom("TTree"):
        result["all_tree_paths"].append(key.GetName())
    if obj.InheritsFrom("TDirectory"):
        for child_key in obj.GetListOfKeys():
            child = child_key.ReadObj()
            if child.InheritsFrom("TTree"):
                result["all_tree_paths"].append("%s/%s" % (key.GetName(), child_key.GetName()))

for path in targets:
    tree = get_object(root_file, path)
    item = {
        "tree_path": path,
        "status": "present" if tree else "missing",
        "entries": int(tree.GetEntries()) if tree else 0,
        "branches": [],
        "required_branch_status": {},
    }
    if tree:
        for branch in tree.GetListOfBranches():
            name = branch.GetName()
            item["branches"].append(
                {
                    "name": name,
                    "leaf_type": leaf_type(branch),
                    "role": role_for(path, name),
                }
            )
        names = {b["name"] for b in item["branches"]}
        if path == "PbPbTracks/trackTree":
            required = ["nRun", "nLumi", "nEv", "nTrk", "trkPt", "trkEta", "trkPhi", "trkCharge"]
            quality = sorted([name for name in names if "purity" in name.lower() or "quality" in name.lower()])
            item["required_branch_status"] = {name: name in names for name in required}
            item["track_quality_candidates"] = quality
        if path == "Dfinder/ntDkpi":
            required = ["RunNo", "LumiNo", "EvtNo", "Dsize", "Dmass", "Dpt", "Dy", "DpassCutNominal"]
            item["required_branch_status"] = {name: name in names for name in required}
    result["trees"].append(item)

print("JSON_RESULT_START")
print(json.dumps(result, indent=2, sort_keys=True))
print("JSON_RESULT_END")
'''


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run_remote_probe() -> dict[str, object]:
    proc = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=20",
            "tewaldjr@lxplus930.cern.ch",
            "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; python3 -",
        ],
        input=REMOTE.replace("URL_PLACEHOLDER", SAMPLE_URL),
        text=True,
        capture_output=True,
        timeout=180,
        cwd=str(WORKDIR),
    )
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError((proc.stdout[-2000:] + proc.stderr[-2000:]).strip())
    result = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    result["remote_returncode"] = proc.returncode
    result["remote_stderr_tail"] = proc.stderr.strip().splitlines()[-20:]
    if proc.returncode != 0:
        raise RuntimeError(json.dumps(result, indent=2, sort_keys=True))
    return result


def main() -> None:
    PROBE_DIR.mkdir(parents=True, exist_ok=True)
    result = run_remote_probe()
    with JSON_OUT.open("w") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")

    rows = []
    for tree in result["trees"]:
        for branch in tree.get("branches", []):
            rows.append(
                {
                    "sample_url": result["sample_url"],
                    "tree_path": tree["tree_path"],
                    "tree_status": tree["status"],
                    "entries": tree["entries"],
                    "branch": branch["name"],
                    "leaf_type": branch["leaf_type"],
                    "role": branch["role"],
                }
            )
    with CSV_OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "sample_url",
                "tree_path",
                "tree_status",
                "entries",
                "branch",
                "leaf_type",
                "role",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    counts = {
        "schema_json": str(JSON_OUT.relative_to(WORKDIR)),
        "schema_json_sha256": sha256(JSON_OUT),
        "branches_csv": str(CSV_OUT.relative_to(WORKDIR)),
        "branches_csv_sha256": sha256(CSV_OUT),
        "trees_present": sum(1 for tree in result["trees"] if tree["status"] == "present"),
        "branch_rows": len(rows),
    }
    print(json.dumps(counts, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
