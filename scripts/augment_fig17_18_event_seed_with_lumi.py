#!/usr/bin/env python3
"""Augment the Figure 017/018 event seed list with Lumi from the real D0 skim."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"

SOURCE_SEED = OUT_DIR / "figure017_018_data_d0_event_seed.csv"
SOURCE_ROOT_URL = (
    "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
    "Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_"
    "HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root"
)
CSV_OUT = OUT_DIR / "figure017_018_data_d0_event_seed_with_lumi.csv"
JSON_OUT = OUT_DIR / "figure017_018_data_d0_event_seed_with_lumi_summary.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def event_key(run: int, event: int) -> int:
    if event >= (1 << 44):
        raise ValueError(f"event number too large for packed key: {event}")
    return (run << 44) | event


def load_seed_rows() -> list[dict[str, str]]:
    with SOURCE_SEED.open(newline="") as handle:
        return list(csv.DictReader(handle))


def remote_lumi_lookup(rows: list[dict[str, str]]) -> tuple[dict[tuple[int, int], dict[str, int]], str]:
    keys = sorted(event_key(int(row["run"]), int(row["event"])) for row in rows)
    key_literal = ",".join(str(key) for key in keys)
    remote_script = f'''
import ROOT
ROOT.gROOT.SetBatch(True)

path = "{SOURCE_ROOT_URL}"
keys = {{{key_literal}}}
f = ROOT.TFile.Open(path, "READ")
if not f or f.IsZombie():
    raise RuntimeError("failed to open " + path)
t = f.Get("Tree")
if not t:
    raise RuntimeError("Tree not found")

ROOT.gInterpreter.Declare(r"""
#include <algorithm>
#include <iostream>
#include <unordered_set>
#include <vector>
#include "TTree.h"

unsigned long long seed_key(int run, long long event) {{
  return (((unsigned long long)run) << 44) | (((unsigned long long)event) & ((1ULL << 44) - 1ULL));
}}

void scan_seed_lumis(TTree *t, const std::vector<unsigned long long> &wanted) {{
  std::unordered_set<unsigned long long> wanted_set(wanted.begin(), wanted.end());
  std::unordered_set<unsigned long long> found;
  Int_t Run = 0;
  Int_t Lumi = 0;
  Long64_t Event = 0;
  t->SetBranchStatus("*", 0);
  t->SetBranchStatus("Run", 1);
  t->SetBranchStatus("Lumi", 1);
  t->SetBranchStatus("Event", 1);
  t->SetBranchAddress("Run", &Run);
  t->SetBranchAddress("Lumi", &Lumi);
  t->SetBranchAddress("Event", &Event);
  std::cout << "CSV_RESULT_START\\n";
  std::cout << "run,lumi,event,source_entry\\n";
  const Long64_t nentries = t->GetEntries();
  for (Long64_t entry = 0; entry < nentries; ++entry) {{
    t->GetEntry(entry);
    const auto key = seed_key(Run, Event);
    if (wanted_set.find(key) == wanted_set.end()) continue;
    if (found.insert(key).second) {{
      std::cout << Run << "," << Lumi << "," << Event << "," << entry << "\\n";
      if (found.size() == wanted_set.size()) break;
    }}
  }}
  std::cout << "CSV_RESULT_END\\n";
  std::cerr << "wanted_events=" << wanted_set.size() << "\\n";
  std::cerr << "found_events=" << found.size() << "\\n";
}}
""")

wanted = ROOT.std.vector("unsigned long long")()
for key in sorted(keys):
    wanted.push_back(int(key))
ROOT.scan_seed_lumis(t, wanted)
'''
    command = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=20",
        "tewaldjr@lxplus930.cern.ch",
        "cd /tmp/CMSSW_14_1_0/src && eval $(scram runtime -sh) && python3 -",
    ]
    proc = subprocess.run(
        command,
        input=remote_script,
        text=True,
        capture_output=True,
        timeout=1800,
        cwd=str(WORKDIR),
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "remote lumi lookup failed with exit code %s\nSTDOUT:\n%s\nSTDERR:\n%s"
            % (proc.returncode, proc.stdout[-4000:], proc.stderr[-4000:])
        )
    start = proc.stdout.find("CSV_RESULT_START")
    end = proc.stdout.find("CSV_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("remote lumi lookup markers not found\nSTDOUT tail:\n%s" % proc.stdout[-4000:])
    csv_text = proc.stdout[start + len("CSV_RESULT_START") : end].strip()
    lookup: dict[tuple[int, int], dict[str, int]] = {}
    for row in csv.DictReader(csv_text.splitlines()):
        key = (int(row["run"]), int(row["event"]))
        lookup[key] = {
            "lumi": int(row["lumi"]),
            "source_entry": int(row["source_entry"]),
        }
    return lookup, proc.stderr


def main() -> None:
    rows = load_seed_rows()
    lookup, remote_stderr = remote_lumi_lookup(rows)
    output_rows = []
    for row in rows:
        key = (int(row["run"]), int(row["event"]))
        found = lookup.get(key)
        out = dict(row)
        out["lumi"] = found["lumi"] if found else ""
        out["source_entry"] = found["source_entry"] if found else ""
        out["lumi_lookup_status"] = "found" if found else "missing"
        output_rows.append(out)

    fieldnames = ["run", "lumi", "event", "source_entry", "lumi_lookup_status"] + [
        name for name in rows[0].keys() if name not in {"run", "event"}
    ]
    with CSV_OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)

    found_count = sum(1 for row in output_rows if row["lumi_lookup_status"] == "found")
    summary = {
        "accepted_scope_requested": "Figure 017/018 real-data run-lumi-event seed list for MINIAOD join preflight only",
        "source_seed": str(SOURCE_SEED.relative_to(WORKDIR)),
        "source_seed_sha256": sha256(SOURCE_SEED),
        "source_root_url": SOURCE_ROOT_URL,
        "remote_command": "ssh tewaldjr@lxplus930.cern.ch 'cd /tmp/CMSSW_14_1_0/src && eval $(scram runtime -sh) && python3 -'",
        "remote_stderr": remote_stderr.strip().splitlines(),
        "counts": {
            "seed_rows": len(rows),
            "lumi_found_rows": found_count,
            "lumi_missing_rows": len(rows) - found_count,
        },
        "outputs": {
            "csv": str(CSV_OUT.relative_to(WORKDIR)),
        },
        "limitations": [
            "real-data run-lumi-event seed list only",
            "no MINIAOD packed-candidate loop has been run",
            "no charged-hadron pT/eta spectra are filled",
            "no MC sample, pThat stitching, D0 pT/y reweighting, normalization, or ratio uncertainty is included",
            "not a plot-ready Figure 017 or Figure 018 input",
        ],
    }
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    summary["outputs"]["json"] = str(JSON_OUT.relative_to(WORKDIR))
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
