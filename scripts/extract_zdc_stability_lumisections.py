#!/usr/bin/env python3
"""Extract unique run/lumisection keys from the ZDC stability ROOT input."""

from __future__ import annotations

import argparse
import csv
from array import array
from pathlib import Path

import ROOT


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = (
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-16"
    / "produced_skims"
    / "zerobias_control_event_slim.root"
)
DEFAULT_OUT = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "zdc_cut_oms_inst_lumi_stability"
    / "zdc_stability_unique_lumisections.csv"
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root-input", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--tree-name", default="Tree")
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    root_file = ROOT.TFile.Open(str(args.root_input))
    if not root_file or root_file.IsZombie():
        raise RuntimeError(f"Could not open {args.root_input}")
    tree = root_file.Get(args.tree_name)
    if not tree:
        root_file.Close()
        raise RuntimeError(f"Missing tree {args.tree_name} in {args.root_input}")

    run = array("i", [0])
    lumi = array("i", [0])
    tree.SetBranchStatus("*", 0)
    tree.SetBranchStatus("Run", 1)
    tree.SetBranchStatus("Lumi", 1)
    tree.SetBranchAddress("Run", run)
    tree.SetBranchAddress("Lumi", lumi)

    counts: dict[tuple[int, int], int] = {}
    for entry in range(int(tree.GetEntries())):
        tree.GetEntry(entry)
        key = (int(run[0]), int(lumi[0]))
        counts[key] = counts.get(key, 0) + 1
    root_file.Close()

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["run", "lumi", "event_count"])
        writer.writeheader()
        for (run_number, lumi_number), event_count in sorted(counts.items()):
            writer.writerow({"run": run_number, "lumi": lumi_number, "event_count": event_count})

    print(f"wrote {args.out_csv} with {len(counts)} unique run/lumisection keys")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
