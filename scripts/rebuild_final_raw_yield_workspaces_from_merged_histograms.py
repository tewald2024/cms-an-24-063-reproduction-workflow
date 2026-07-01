#!/usr/bin/env python3
"""Rebuild final raw-yield workspaces from merged final mass histograms.

The full canonical skim has already been reduced to one merged mass histogram
per final bin.  This script reuses those histograms to regenerate the RooFit
workspace package after updates to the sparse-bin yield extraction policy.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)

WORKDIR = Path(__file__).resolve().parents[1]
SCRIPT_DIR = WORKDIR / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import run_d0_roofit_raw_yield_workspaces_rdf as rdf  # noqa: E402


NOTE_DIR = WORKDIR / "output" / "analysis_note"
DEFAULT_PACKAGE_DIR = NOTE_DIR / "raw_yield_roofit_workspace_final_manifest_full"
DEFAULT_FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
DEFAULT_MERGED_ROOT = DEFAULT_PACKAGE_DIR / "raw_yield_merged_mass_histograms.root"
EXPECTED_DATASET_LABEL = "vanderbilt_canonical_final_full_manifest"
EXPECTED_INPUT_STATUS = "accepted_final_canonical_manifest"


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def package_relative_rel(output_dir: Path):
    def _rel(path: Path) -> str:
        resolved = path.resolve()
        try:
            return str(resolved.relative_to(output_dir.resolve()))
        except ValueError:
            return rel(resolved)

    return _rel


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rdf.SUMMARY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def read_existing_summary(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def load_histograms(merged_root: Path, bins: list[dict[str, Any]]) -> dict[str, Any]:
    root_file = ROOT.TFile.Open(str(merged_root))
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open merged histogram ROOT file: {rel(merged_root)}")
    histograms: dict[str, Any] = {}
    for row in bins:
        bin_id = row["bin_id"]
        hist = root_file.Get(bin_id)
        if not hist:
            root_file.Close()
            raise KeyError(f"merged histogram ROOT file is missing {bin_id}")
        clone = hist.Clone(f"h_mass_{bin_id}_rebuild")
        clone.SetDirectory(0)
        histograms[bin_id] = clone
    root_file.Close()
    return histograms


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-dir", type=Path, default=DEFAULT_PACKAGE_DIR)
    parser.add_argument("--final-stack", type=Path, default=DEFAULT_FINAL_STACK)
    parser.add_argument("--merged-root", type=Path, default=DEFAULT_MERGED_ROOT)
    parser.add_argument("--selection", choices=["recommended", "contract"], default="recommended")
    parser.add_argument("--min-fit-entries", type=int, default=25)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    package_dir = args.package_dir if args.package_dir.is_absolute() else WORKDIR / args.package_dir
    final_stack = args.final_stack if args.final_stack.is_absolute() else WORKDIR / args.final_stack
    merged_root = args.merged_root if args.merged_root.is_absolute() else WORKDIR / args.merged_root
    summary_csv = package_dir / "raw_yield_roofit_workspace_summary.csv"
    summary_json = package_dir / "raw_yield_roofit_workspace_summary.json"
    existing = read_existing_summary(summary_json)

    rdf.rel = package_relative_rel(package_dir)
    bins = rdf.load_final_bins(final_stack)
    histograms = load_histograms(merged_root, bins)
    selection_branch = {
        "recommended": "DpassCutRecommendedDerived",
        "contract": "DpassCutContractDerived",
    }[args.selection]

    rows: list[dict[str, Any]] = []
    for row in bins:
        workspace_info = rdf.create_workspace_from_hist(
            row,
            histograms[row["bin_id"]],
            package_dir,
            args.min_fit_entries,
        )
        rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "selection_branch": selection_branch,
                "source_files_seen": existing.get("collection_summary", {}).get("source_files_seen", ""),
                "events_seen": existing.get("collection_summary", {}).get("events_seen", ""),
                "events_passing_base": existing.get("collection_summary", {}).get("events_passing_base", ""),
                **workspace_info,
                "promotion_status": "ready_for_raw_yield_promotion_with_sparse_sideband_counting",
                "blocking_gap": (
                    "Final canonical merged mass histograms were converted to raw-yield values. "
                    "Sparse bins use sideband-counting yields; systematic variations are handled "
                    "by the separate final systematics stage."
                ),
            }
        )

    write_csv(summary_csv, rows)
    payload = {
        "status": "final_raw_yield_workspace_package_ready_with_sparse_sideband_counting",
        "dataset_label": existing.get("dataset_label", EXPECTED_DATASET_LABEL),
        "input_status": existing.get("input_status", EXPECTED_INPUT_STATUS),
        "selection": args.selection,
        "selection_branch": selection_branch,
        "final_bins": len(bins),
        "workspaces_created": sum(1 for row in rows if row["workspace_status"] == "roofit_workspace_created"),
        "fits_converged": sum(1 for row in rows if row["fit_status"] == "converged"),
        "fits_sparse_sideband_counting": sum(
            1 for row in rows if str(row["fit_status"]).startswith("sparse_sideband_counting")
        ),
        "fits_skipped_low_entries": sum(1 for row in rows if row["fit_status"] == "skipped_low_entries"),
        "bins_with_selected_candidates": sum(1 for row in rows if int(row["selected_candidates"]) > 0),
        "bins_with_zero_candidates": sum(1 for row in rows if int(row["selected_candidates"]) == 0),
        "total_selected_candidates": sum(int(row["selected_candidates"]) for row in rows),
        "promotion_status": "ready_for_raw_yield_promotion_with_sparse_sideband_counting",
        "sparse_bin_policy": (
            "Bins below min_fit_entries use a D0-mass signal-window count minus a sideband-density "
            "background estimate; zero-candidate bins keep central raw_yield=0 with a finite "
            "Poisson one-sigma scale."
        ),
        "outputs": {
            "summary_csv": package_relative_rel(package_dir)(summary_csv),
            "summary_csv_sha256": sha256(summary_csv),
            "summary_json": package_relative_rel(package_dir)(summary_json),
            "workspace_dir": "workspaces",
            "plot_dir": "plots",
            "merged_histogram_root": package_relative_rel(package_dir)(merged_root),
            "merged_histogram_root_sha256": sha256(merged_root),
        },
        "inputs": existing.get("inputs", {}),
        "collection_summary": existing.get("collection_summary", {}),
        "harvest_summary": existing.get("harvest_summary", {}),
    }
    write_json(summary_json, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
