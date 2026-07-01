#!/usr/bin/env python3
"""Probe schema, trigger scope, and final-bin D0 counts in Twiki primary skims."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import ROOT


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_d0_roofit_raw_yield_workspaces import (  # noqa: E402
    FINAL_STACK,
    HIGH_PT_HLT,
    LOW_PT_HLT,
    MASS_HIGH,
    MASS_LOW,
    WORKDIR,
    base_event_pass,
    branch_names,
    candidate_matches,
    load_final_bins,
    rel,
    root_open_path,
    topology_passes,
    trigger_passes,
    vector_bool,
    vector_float,
    vector_size,
)


ROOT.gROOT.SetBatch(True)

NOTE_DIR = WORKDIR / "output" / "analysis_note"
DEFAULT_MANIFEST = NOTE_DIR / "twiki_primary_data_skim_manifest.txt"
DEFAULT_OUT_DIR = NOTE_DIR / "twiki_primary_skim_statistics_probe"

SELECTION_CANDIDATES = [
    "DpassCutNominal",
    "DpassCutLoose",
    "DpassCutRecommendedDerived",
    "DpassCutContractDerived",
]

INTERESTING_TOKENS = [
    "Dmass",
    "Dpt",
    "Dy",
    "Dpass",
    "ZDC",
    "HFE",
    "HFEMax",
    "gap",
    "HLT_HIUPC",
    "L1_ZDC",
    "isL1",
    "Filter",
    "nVtx",
]

BIN_COUNT_COLUMNS = [
    "selection_branch",
    "bin_id",
    "topology",
    "pt_range_GeV",
    "y_range",
    "selected_candidates_final_trigger",
    "selected_candidates_no_trigger_requirement",
    "selected_candidates_no_topology_requirement",
]

FILE_STATUS_COLUMNS = [
    "file_index",
    "path",
    "open_path",
    "status",
    "entries",
    "events_scanned",
    "selection_branches_present",
    "missing_required_branches",
    "error",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_manifest(path: Path) -> list[str]:
    with path.open() as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def present_selection_branches(names: set[str], requested: list[str]) -> list[str]:
    return [name for name in requested if name in names]


def interesting_branches(names: set[str]) -> list[str]:
    out = []
    for name in sorted(names):
        if any(token.lower() in name.lower() for token in INTERESTING_TOKENS):
            out.append(name)
    return out


def required_branch_status(names: set[str], selections: list[str]) -> dict[str, bool]:
    groups = {
        "candidate_core": ["Dmass", "Dpt", "Dy"],
        "requested_selection": selections,
        "direct_topology": ["ZDCgammaN", "gapgammaN", "ZDCNgamma", "gapNgamma"],
        "numeric_topology": [
            "hiZDCplus",
            "hiZDCminus",
            "ZDCsumPlus",
            "ZDCsumMinus",
            "hiHFEPlus_pf",
            "hiHFEMinus_pf",
            "HFEMaxPlus",
            "HFEMaxMinus",
            "hiHFPlus_pfle1",
            "hiHFMinus_pfle1",
        ],
        "low_pt_trigger": LOW_PT_HLT + ["isL1ZDCOr", "L1_ZDC1n_OR_BptxAND"],
        "high_pt_trigger": HIGH_PT_HLT
        + [
            "isL1ZDCXORJet8",
            "L1_ZDC1n_XOR_MinimumBiasHF1_AND_BptxAND",
            "L1_ZDC1n_AsymXOR_MinimumBiasHF1_AND_BptxAND",
        ],
        "event_filters": [
            "pprimaryVertexFilter",
            "selectedVtxFilter",
            "pclusterCompatibilityFilter",
            "ClusterCompatibilityFilter",
            "cscTightHalo2015Filter",
            "nVtx",
        ],
    }
    return {f"{group}.{name}": name in names for group, values in groups.items() for name in values}


def scalar_bool(tree: Any, names: set[str], candidates: list[str]) -> bool:
    for name in candidates:
        if name not in names:
            continue
        try:
            return bool(int(getattr(tree, name)))
        except Exception:
            return bool(getattr(tree, name))
    return False


def trigger_counters_for_event(tree: Any, names: set[str]) -> dict[str, bool]:
    low_hlt = any(scalar_bool(tree, names, [name]) for name in LOW_PT_HLT if name in names)
    high_hlt = any(scalar_bool(tree, names, [name]) for name in HIGH_PT_HLT if name in names)
    l1_or = scalar_bool(tree, names, ["isL1ZDCOr", "L1_ZDC1n_OR_BptxAND"])
    l1_xor_jet = scalar_bool(
        tree,
        names,
        [
            "isL1ZDCXORJet8",
            "L1_ZDC1n_XOR_MinimumBiasHF1_AND_BptxAND",
            "L1_ZDC1n_AsymXOR_MinimumBiasHF1_AND_BptxAND",
        ],
    )
    low = low_hlt or l1_or
    high = high_hlt or l1_xor_jet
    return {
        "low_trigger": low,
        "high_trigger": high,
        "low_hlt": low_hlt,
        "high_hlt": high_hlt,
        "l1_zdc_or": l1_or,
        "l1_zdc_xor_jet": l1_xor_jet,
        "high_not_low": high and not low,
        "l1_xor_jet_not_l1_or": l1_xor_jet and not l1_or,
    }


def empty_counts(selections: list[str], bins: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    return {selection: {row["bin_id"]: 0 for row in bins} for selection in selections}


def add_bin_count(
    counts: dict[str, dict[str, int]],
    selection: str,
    by_photon: dict[str, list[dict[str, Any]]],
    photon: str,
    mass: float,
    pt: float,
    rapidity: float,
) -> None:
    for row in by_photon[photon]:
        if candidate_matches(row, mass, pt, rapidity):
            counts[selection][row["bin_id"]] += 1


def selection_label(branches: list[str]) -> str:
    return ";".join(branches)


def probe(
    *,
    input_paths: list[str],
    bins: list[dict[str, Any]],
    selection_branches: list[str],
    max_events_per_file: int,
    eos_xrootd_prefix: str,
    progress_every_files: int,
) -> dict[str, Any]:
    by_photon: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in bins:
        by_photon[row["photon_direction_label"]].append(row)

    final_trigger_counts = empty_counts(selection_branches, bins)
    no_trigger_counts = empty_counts(selection_branches, bins)
    no_topology_counts = empty_counts(selection_branches, bins)
    selection_totals = {
        selection: {
            "candidate_vectors_seen": 0,
            "candidate_after_d0_selection": 0,
            "candidate_after_mass_window": 0,
        }
        for selection in selection_branches
    }

    summary: dict[str, Any] = {
        "source_files_seen": len(input_paths),
        "source_files_opened": 0,
        "events_seen": 0,
        "events_passing_base": 0,
        "events_passing_gammaN": 0,
        "events_passing_Ngamma": 0,
        "events_passing_either_topology": 0,
        "trigger_counters": {
            "low_trigger": 0,
            "high_trigger": 0,
            "low_hlt": 0,
            "high_hlt": 0,
            "l1_zdc_or": 0,
            "l1_zdc_xor_jet": 0,
            "high_not_low": 0,
            "l1_xor_jet_not_l1_or": 0,
        },
        "selection_totals": selection_totals,
        "selection_branches_requested": selection_branches,
        "selection_branches_seen": {},
        "schema": {},
        "file_status": [],
        "bin_counts_final_trigger": final_trigger_counts,
        "bin_counts_no_trigger_requirement": no_trigger_counts,
        "bin_counts_no_topology_requirement": no_topology_counts,
    }

    required_core = ["Dmass", "Dpt", "Dy"]
    for file_index, path in enumerate(input_paths, start=1):
        open_path = root_open_path(path, eos_xrootd_prefix)
        status: dict[str, Any] = {
            "file_index": file_index - 1,
            "path": path,
            "open_path": open_path if open_path != path else "",
            "status": "started",
            "entries": 0,
            "events_scanned": 0,
            "selection_branches_present": "",
            "missing_required_branches": "",
            "error": "",
        }
        if progress_every_files > 0 and (
            file_index == 1 or file_index % progress_every_files == 0 or file_index == len(input_paths)
        ):
            print(
                (
                    f"[twiki-primary-probe] opening file {file_index}/{len(input_paths)}; "
                    f"opened={summary['source_files_opened']} events={summary['events_seen']}"
                ),
                file=sys.stderr,
                flush=True,
            )
        try:
            root_file = ROOT.TFile.Open(open_path)
        except Exception as exc:
            status["status"] = "open_exception"
            status["error"] = repr(exc)
            summary["file_status"].append(status)
            continue
        if not root_file or root_file.IsZombie():
            status["status"] = "open_failed"
            summary["file_status"].append(status)
            continue
        tree = root_file.Get("Tree")
        if not tree:
            status["status"] = "missing_tree"
            summary["file_status"].append(status)
            root_file.Close()
            continue
        names = branch_names(tree)
        entries = int(tree.GetEntries())
        status["entries"] = entries
        present_selections = present_selection_branches(names, selection_branches)
        missing = [name for name in required_core if name not in names]
        if not present_selections:
            missing.append("any_requested_selection_branch")
        status["selection_branches_present"] = selection_label(present_selections)
        status["missing_required_branches"] = selection_label(missing)
        if not summary["schema"]:
            summary["schema"] = {
                "probe_file": path,
                "entries": entries,
                "branch_count": len(names),
                "branch_status": required_branch_status(names, selection_branches),
                "interesting_branches": interesting_branches(names),
                "branch_sample": sorted(names)[:200],
            }
        if missing:
            status["status"] = "missing_required_branches"
            summary["file_status"].append(status)
            root_file.Close()
            continue

        summary["source_files_opened"] += 1
        for selection in present_selections:
            summary["selection_branches_seen"][selection] = summary["selection_branches_seen"].get(selection, 0) + 1
        scan_entries = entries if max_events_per_file <= 0 else min(entries, max_events_per_file)
        status["status"] = "opened"
        status["events_scanned"] = scan_entries
        for entry in range(scan_entries):
            tree.GetEntry(entry)
            summary["events_seen"] += 1
            trigger_bits = trigger_counters_for_event(tree, names)
            for key, value in trigger_bits.items():
                if value:
                    summary["trigger_counters"][key] += 1
            base_pass = base_event_pass(tree, names)
            if not base_pass:
                continue
            summary["events_passing_base"] += 1
            topo = topology_passes(tree, names)
            gamma_event = bool(topo["gammaN"])
            ngamma_event = bool(topo["Ngamma"])
            if gamma_event:
                summary["events_passing_gammaN"] += 1
            if ngamma_event:
                summary["events_passing_Ngamma"] += 1
            if gamma_event or ngamma_event:
                summary["events_passing_either_topology"] += 1

            dmass = getattr(tree, "Dmass")
            dpt = getattr(tree, "Dpt")
            dy = getattr(tree, "Dy")
            size = vector_size(dmass)
            for selection in present_selections:
                dpass = getattr(tree, selection)
                summary["selection_totals"][selection]["candidate_vectors_seen"] += size
                for index in range(size):
                    mass = vector_float(dmass, index)
                    pt = vector_float(dpt, index)
                    rapidity = vector_float(dy, index)
                    if not vector_bool(dpass, index):
                        continue
                    summary["selection_totals"][selection]["candidate_after_d0_selection"] += 1
                    if not (MASS_LOW <= mass <= MASS_HIGH):
                        continue
                    summary["selection_totals"][selection]["candidate_after_mass_window"] += 1
                    if not all(math.isfinite(value) for value in [mass, pt, rapidity]):
                        continue
                    trigger_family = "low" if pt < 5.0 else "high"
                    for photon in ["gammaN", "Ngamma"]:
                        add_bin_count(no_topology_counts, selection, by_photon, photon, mass, pt, rapidity)
                    if gamma_event:
                        add_bin_count(no_trigger_counts, selection, by_photon, "gammaN", mass, pt, rapidity)
                        if trigger_passes(tree, names)[trigger_family]:
                            add_bin_count(final_trigger_counts, selection, by_photon, "gammaN", mass, pt, rapidity)
                    if ngamma_event:
                        add_bin_count(no_trigger_counts, selection, by_photon, "Ngamma", mass, pt, rapidity)
                        if trigger_passes(tree, names)[trigger_family]:
                            add_bin_count(final_trigger_counts, selection, by_photon, "Ngamma", mass, pt, rapidity)
        summary["file_status"].append(status)
        root_file.Close()
    return summary


def bin_count_rows(summary: dict[str, Any], bins: list[dict[str, Any]], selections: list[str]) -> list[dict[str, Any]]:
    rows = []
    for selection in selections:
        for row in bins:
            bin_id = row["bin_id"]
            rows.append(
                {
                    "selection_branch": selection,
                    "bin_id": bin_id,
                    "topology": row["photon_direction_label"],
                    "pt_range_GeV": row["pt_range_GeV"],
                    "y_range": row["y_range"],
                    "selected_candidates_final_trigger": summary["bin_counts_final_trigger"][selection][bin_id],
                    "selected_candidates_no_trigger_requirement": summary["bin_counts_no_trigger_requirement"][selection][
                        bin_id
                    ],
                    "selected_candidates_no_topology_requirement": summary["bin_counts_no_topology_requirement"][selection][
                        bin_id
                    ],
                }
            )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--final-stack", type=Path, default=FINAL_STACK)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--max-files", type=int, default=2)
    parser.add_argument("--max-events-per-file", type=int, default=200_000)
    parser.add_argument("--selection-branch", action="append", dest="selection_branches")
    parser.add_argument("--eos-xrootd-prefix", default="")
    parser.add_argument("--progress-every-files", type=int, default=1)
    args = parser.parse_args()

    start = time.time()
    manifest = args.input_manifest if args.input_manifest.is_absolute() else WORKDIR / args.input_manifest
    final_stack = args.final_stack if args.final_stack.is_absolute() else WORKDIR / args.final_stack
    out_dir = args.output_dir if args.output_dir.is_absolute() else WORKDIR / args.output_dir
    input_paths = read_manifest(manifest)
    if args.max_files > 0:
        input_paths = input_paths[: args.max_files]
    if not input_paths:
        raise ValueError(f"No inputs in {manifest}")
    bins = load_final_bins(final_stack)
    selections = args.selection_branches or SELECTION_CANDIDATES
    summary = probe(
        input_paths=input_paths,
        bins=bins,
        selection_branches=selections,
        max_events_per_file=args.max_events_per_file,
        eos_xrootd_prefix=args.eos_xrootd_prefix,
        progress_every_files=args.progress_every_files,
    )
    summary.update(
        {
            "status": "completed" if summary["source_files_opened"] else "blocked_no_files_opened",
            "input_manifest": rel(manifest),
            "input_manifest_sha256": sha256(manifest),
            "final_stack": rel(final_stack),
            "final_stack_sha256": sha256(final_stack),
            "max_files": args.max_files,
            "max_events_per_file": args.max_events_per_file,
            "elapsed_seconds": round(time.time() - start, 3),
        }
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    bin_csv = out_dir / "twiki_primary_skim_statistics_probe_bin_counts.csv"
    file_csv = out_dir / "twiki_primary_skim_statistics_probe_file_status.csv"
    json_out = out_dir / "twiki_primary_skim_statistics_probe_summary.json"
    write_csv(bin_csv, bin_count_rows(summary, bins, selections), BIN_COUNT_COLUMNS)
    write_csv(file_csv, summary["file_status"], FILE_STATUS_COLUMNS)
    summary["outputs"] = {
        "bin_counts_csv": rel(bin_csv),
        "file_status_csv": rel(file_csv),
        "summary_json": rel(json_out),
    }
    summary["output_sha256"] = {
        "bin_counts_csv": sha256(bin_csv),
        "file_status_csv": sha256(file_csv),
    }
    write_json(json_out, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
