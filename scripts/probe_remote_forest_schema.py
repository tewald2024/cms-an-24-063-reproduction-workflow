#!/usr/bin/env python3
"""Probe a remote HiForest file schema from lxplus."""

from __future__ import annotations

import subprocess


URL = (
    "root://xrootd-vanderbilt.sites.opensciencegrid.org//store/user/jdlang/Run3_PbPbUPC/"
    "Forest_2023_Jan2024ReReco_2025Reforest/HIForward0/"
    "crab_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward0/260212_170406/0000/"
    "HiForest_2023PbPbUPC_Jan24Reco_1.root"
)


REMOTE = r'''
import ROOT
import json

url = "URL_PLACEHOLDER"
f = ROOT.TFile.Open(url)
print("open", bool(f), (f.IsZombie() if f else None))
out = []
for key in f.GetListOfKeys():
    obj = key.ReadObj()
    item = {"name": key.GetName(), "class": key.GetClassName()}
    if obj.InheritsFrom("TDirectory"):
        children = []
        for k2 in obj.GetListOfKeys():
            o2 = k2.ReadObj()
            child = {"name": k2.GetName(), "class": k2.GetClassName()}
            if o2.InheritsFrom("TTree"):
                branches = [b.GetName() for b in o2.GetListOfBranches()]
                child["entries"] = int(o2.GetEntries())
                child["interesting"] = [
                    b for b in branches
                    if any(s in b.lower() for s in ["run", "evt", "event", "lumi", "trk", "track", "pf", "cand", "pt", "eta"])
                ][:120]
                child["branch_sample"] = branches[:120]
            children.append(child)
        item["children"] = children
    elif obj.InheritsFrom("TTree"):
        branches = [b.GetName() for b in obj.GetListOfBranches()]
        item["entries"] = int(obj.GetEntries())
        item["interesting"] = [
            b for b in branches
            if any(s in b.lower() for s in ["run", "evt", "event", "lumi", "trk", "track", "pf", "cand", "pt", "eta"])
        ][:120]
        item["branch_sample"] = branches[:120]
    out.append(item)
print(json.dumps(out, indent=2))
'''


def main() -> None:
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
        input=REMOTE.replace("URL_PLACEHOLDER", URL),
        text=True,
        capture_output=True,
        timeout=120,
    )
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr)
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
