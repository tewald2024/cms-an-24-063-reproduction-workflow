#!/usr/bin/env python3
"""Build a raw-yield workspace package from the Twiki reduced D0 skim trace.

The reduced EOS/Twiki skim already contains the analysis-ready event topology
branches (`ZDCgammaN`, `ZDCNgamma`, `HFEMaxPlus`, `HFEMaxMinus`) used by the AN
workflow.  This script takes the mass histograms from the reduced-skim RooFit
trace package, rewrites them into a final-package-like directory, and applies the
same sparse-bin sideband policy used by the existing final raw-yield package.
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
DEFAULT_SOURCE_DIR = NOTE_DIR / "raw_yield_roofit_workspace_reduced_eos_microt_trace"
DEFAULT_OUTPUT_DIR = NOTE_DIR / "raw_yield_roofit_workspace_twiki_reduced_skim_final_policy"
DEFAULT_FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def package_rel(output_dir: Path):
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


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rdf.SUMMARY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def load_histogram(workspace_path: Path, bin_id: str) -> Any:
    root_file = ROOT.TFile.Open(str(workspace_path))
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open {rel(workspace_path)}")
    hist = root_file.Get("mass_hist")
    if not hist:
        root_file.Close()
        raise KeyError(f"{rel(workspace_path)} missing mass_hist")
    clone = hist.Clone(bin_id)
    clone.SetDirectory(0)
    root_file.Close()
    return clone


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--final-stack", type=Path, default=DEFAULT_FINAL_STACK)
    parser.add_argument("--min-fit-entries", type=int, default=25)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    source_dir = args.source_dir if args.source_dir.is_absolute() else WORKDIR / args.source_dir
    output_dir = args.output_dir if args.output_dir.is_absolute() else WORKDIR / args.output_dir
    final_stack = args.final_stack if args.final_stack.is_absolute() else WORKDIR / args.final_stack
    source_csv = source_dir / "raw_yield_roofit_workspace_summary.csv"
    source_json = source_dir / "raw_yield_roofit_workspace_summary.json"
    if not source_csv.exists():
        raise FileNotFoundError(rel(source_csv))
    if not source_json.exists():
        raise FileNotFoundError(rel(source_json))

    source_summary = json.loads(source_json.read_text())
    source_rows = {row["bin_id"]: row for row in read_csv(source_csv)}
    bins = rdf.load_final_bins(final_stack)
    missing = [row["bin_id"] for row in bins if row["bin_id"] not in source_rows]
    if missing:
        raise ValueError(f"source reduced-skim package missing bins: {missing}")

    output_dir.mkdir(parents=True, exist_ok=True)
    rdf.rel = package_rel(output_dir)

    merged_root_path = output_dir / "raw_yield_merged_mass_histograms.root"
    merged_root = ROOT.TFile(str(merged_root_path), "RECREATE")
    histograms: dict[str, Any] = {}
    for row in bins:
        bin_id = row["bin_id"]
        workspace_path = WORKDIR / source_rows[bin_id]["workspace_path"]
        hist = load_histogram(workspace_path, bin_id)
        histograms[bin_id] = hist
        merged_root.cd()
        hist.Write(bin_id)
    merged_root.Close()

    rows: list[dict[str, Any]] = []
    for row in bins:
        bin_id = row["bin_id"]
        workspace_info = rdf.create_workspace_from_hist(
            row,
            histograms[bin_id],
            output_dir,
            args.min_fit_entries,
        )
        rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "selection_branch": "DpassCutNominal",
                "source_files_seen": source_summary.get("collection_summary", {}).get("source_files_seen", ""),
                "events_seen": source_summary.get("collection_summary", {}).get("events_seen", ""),
                "events_passing_base": source_summary.get("collection_summary", {}).get("events_passing_base", ""),
                "selected_candidates": int(round(histograms[bin_id].Integral())),
                **workspace_info,
                "promotion_status": "ready_for_raw_yield_promotion_with_twiki_reduced_skim_policy",
                "blocking_gap": (
                    "Twiki/EOS reduced D0 skim mass histograms were converted to raw-yield values. "
                    "Bins below min-fit-entries use the same sparse sideband-counting policy as the "
                    "prior final package; fit-status warnings remain explicit in the summary."
                ),
            }
        )

    summary_csv = output_dir / "raw_yield_roofit_workspace_summary.csv"
    summary_json = output_dir / "raw_yield_roofit_workspace_summary.json"
    write_csv(summary_csv, rows)
    payload = {
        "status": "twiki_reduced_skim_raw_yield_workspace_package_built",
        "dataset_label": "twiki_reduced_eos_microt_d0_skim",
        "input_status": "accepted_twiki_reduced_d0_skim",
        "selection": "nominal",
        "selection_branch": "DpassCutNominal",
        "final_bins": len(bins),
        "workspaces_created": sum(1 for row in rows if row["workspace_status"] == "roofit_workspace_created"),
        "fits_converged": sum(1 for row in rows if row["fit_status"] == "converged"),
        "fits_status_warning": sum(1 for row in rows if str(row["fit_status"]).startswith("fit_status_")),
        "fits_sparse_sideband_counting": sum(
            1 for row in rows if str(row["fit_status"]).startswith("sparse_sideband_counting")
        ),
        "fits_skipped_low_entries": sum(1 for row in rows if row["fit_status"] == "skipped_low_entries"),
        "bins_with_selected_candidates": sum(1 for row in rows if int(row["selected_candidates"]) > 0),
        "bins_with_zero_candidates": sum(1 for row in rows if int(row["selected_candidates"]) == 0),
        "total_selected_candidates": sum(int(row["selected_candidates"]) for row in rows),
        "promotion_status": "ready_for_raw_yield_promotion_with_twiki_reduced_skim_policy",
        "sparse_bin_policy": (
            "Bins below min_fit_entries use a D0-mass signal-window count minus a sideband-density "
            "background estimate; zero-candidate bins keep central raw_yield=0 with a finite "
            "Poisson one-sigma scale."
        ),
        "fit_status_policy": (
            "Rows with fit_status_N are retained with their fitted values for inspection, but strict "
            "promotion should either accept the status explicitly or replace the row with a validated "
            "alternate fit/sideband policy."
        ),
        "outputs": {
            "summary_csv": rel(summary_csv),
            "summary_csv_sha256": sha256(summary_csv),
            "summary_json": rel(summary_json),
            "workspace_dir": rel(output_dir / "workspaces"),
            "plot_dir": rel(output_dir / "plots"),
            "merged_histogram_root": rel(merged_root_path),
            "merged_histogram_root_sha256": sha256(merged_root_path),
        },
        "inputs": {
            "source_reduced_skim_package_csv": rel(source_csv),
            "source_reduced_skim_package_csv_sha256": sha256(source_csv),
            "source_reduced_skim_package_json": rel(source_json),
            "source_reduced_skim_package_json_sha256": sha256(source_json),
            "source_root_files": source_summary.get("inputs", {}).get("root_files", []),
            "upstream_twiki_eos_source": (
                "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
                "Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_"
                "Drej-pasor_Trig-4_isL1ZDCOr_microt.root"
            ),
            "final_stack": rel(final_stack),
            "final_stack_sha256": sha256(final_stack),
        },
        "collection_summary": source_summary.get("collection_summary", {}),
    }
    write_json(summary_json, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
