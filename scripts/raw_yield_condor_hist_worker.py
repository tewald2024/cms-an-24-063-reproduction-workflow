#!/usr/bin/env python3
"""HTCondor worker for final raw-yield mass histograms.

Each job reads a chunk CSV of Vanderbilt data-canonical ROOT files, fills the
18 final-bin D0 mass histograms with the RDataFrame collector, and writes one
small ROOT file plus a JSON sidecar.  RooFit workspaces are built after merging
all chunk histograms.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import ROOT


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_d0_roofit_raw_yield_workspaces_rdf import collect_histograms  # noqa: E402
from run_d0_roofit_raw_yield_workspaces import load_final_bins  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_chunk(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def output_sha(path: Path) -> str:
    try:
        return sha256(path)
    except OSError:
        return ""


def write_histograms(path: Path, histograms: dict[str, Any], metadata: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    root_file = ROOT.TFile(str(path), "RECREATE")
    for bin_id, hist in histograms.items():
        clone = hist.Clone(bin_id)
        clone.SetDirectory(root_file)
        clone.Write(bin_id)
    ROOT.TNamed("metadata_json", json.dumps(metadata, sort_keys=True)).Write("metadata_json")
    root_file.Close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-csv", type=Path, required=True)
    parser.add_argument("--final-stack", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--selection", choices=["recommended", "contract"], default="recommended")
    parser.add_argument("--eos-xrootd-prefix", default="")
    parser.add_argument("--threads", type=int, default=1)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    start = time.time()
    if args.threads > 1:
        ROOT.EnableImplicitMT(args.threads)
    chunk_rows = read_chunk(args.chunk_csv)
    input_paths = [row["root_path"] for row in chunk_rows]
    bins = load_final_bins(args.final_stack)
    selection_branch = {
        "recommended": "DpassCutRecommendedDerived",
        "contract": "DpassCutContractDerived",
    }[args.selection]
    payload: dict[str, Any] = {
        "chunk_id": args.chunk_csv.stem,
        "chunk_csv": str(args.chunk_csv),
        "status": "started",
        "input_files": len(input_paths),
        "first_root_path": input_paths[0] if input_paths else "",
        "last_root_path": input_paths[-1] if input_paths else "",
        "selection": args.selection,
        "selection_branch": selection_branch,
        "threads": args.threads,
        "output_root": str(args.output_root),
        "output_json": str(args.output_json),
    }
    try:
        histograms, collection = collect_histograms(
            input_paths=input_paths,
            bins=bins,
            selection_branch=selection_branch,
            eos_xrootd_prefix=args.eos_xrootd_prefix,
            chunk_size=len(input_paths),
        )
        selected_by_bin = {bin_id: int(hist.Integral()) for bin_id, hist in histograms.items()}
        payload.update(
            {
                "status": "succeeded",
                "selected_candidates": sum(selected_by_bin.values()),
                "selected_candidates_by_bin": selected_by_bin,
                "collection_summary": collection,
            }
        )
        write_histograms(args.output_root, histograms, payload)
        payload["output_root_sha256"] = output_sha(args.output_root)
    except Exception as exc:
        payload.update({"status": "failed", "error": repr(exc)})
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        raise
    finally:
        payload["elapsed_seconds"] = round(time.time() - start, 3)
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
