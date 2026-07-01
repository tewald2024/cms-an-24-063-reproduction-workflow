#!/usr/bin/env python3
"""Worker for final Twiki 2024 generated-D0 denominator production.

Run on lxplus or HTCondor with PyROOT available.  It reads a chunk CSV from
``twiki_2024_official_signal_mc_forest_files.csv`` and writes one JSON result
per ROOT file.  A later local aggregation step turns those JSONL files into the
published sidecar CSV summaries.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

import ROOT


ROOT.gROOT.SetBatch(True)

KIN_BINS = [
    {"name": "pt2_5_absy0_1", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt5_8_absy0_1", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt8_12_absy0_1", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt2_5_absy1_2", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt5_8_absy1_2", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt8_12_absy1_2", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
]


def as_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        try:
            return int(value.item())
        except Exception:
            try:
                return ord(value)
            except Exception:
                return default


def as_float(value, default: float = math.nan) -> float:
    try:
        out = float(value)
    except Exception:
        try:
            out = float(value.item())
        except Exception:
            return default
    return out if math.isfinite(out) else default


def array_len(value) -> int:
    try:
        return len(value)
    except Exception:
        try:
            return value.size()
        except Exception:
            return 0


def array_int(value, index: int, default: int = 0) -> int:
    try:
        if index >= array_len(value):
            return default
        return as_int(value[index], default)
    except Exception:
        return default


def array_float(value, index: int, default: float = math.nan) -> float:
    try:
        if index >= array_len(value):
            return default
        return as_float(value[index], default)
    except Exception:
        return default


def branch_names(tree) -> set[str]:
    if not tree:
        return set()
    branches = tree.GetListOfBranches()
    return {branches.At(index).GetName() for index in range(branches.GetEntries())}


def kin_bin_name(pt: float, y: float) -> str:
    if not math.isfinite(pt) or not math.isfinite(y):
        return ""
    abs_y = abs(y)
    for kin in KIN_BINS:
        if kin["pt_low"] <= pt < kin["pt_high"] and kin["abs_y_low"] <= abs_y < kin["abs_y_high"]:
            return kin["name"]
    return ""


def process_one(row: dict[str, str]) -> dict[str, object]:
    start = time.time()
    result: dict[str, object] = {
        "source_id": row["source_id"],
        "promptness": row["promptness"],
        "photon_beam": row["photon_beam"],
        "global_file_index": int(row["global_file_index"]),
        "source_file_index": int(row["source_file_index"]),
        "root_url": row["root_url"],
        "status": "started",
        "open_status": "not_opened",
        "tree_status": "not_checked",
        "input_entries": 0,
        "events_with_signal_d0": 0,
        "events_with_leading_signal_d0_in_analysis_bins": 0,
        "generated_signal_d0_total": 0,
        "generated_signal_d0_in_analysis_bins": 0,
        "leading_signal_event_by_bin": {kin["name"]: 0 for kin in KIN_BINS},
        "generated_signal_d0_by_bin": {kin["name"]: 0 for kin in KIN_BINS},
        "g_signal_type_counts": {},
        "missing_required_branches": [],
        "elapsed_seconds": 0.0,
        "error": "",
    }
    try:
        root_file = ROOT.TFile.Open(row["root_url"], "READ")
        if not root_file or root_file.IsZombie():
            result["open_status"] = "failed"
            result["status"] = "failed"
            return result
        result["open_status"] = "opened"
        gen = root_file.Get("Dfinder/ntGen")
        if not gen:
            result["tree_status"] = "missing_Dfinder_ntGen"
            result["status"] = "failed"
            root_file.Close()
            return result
        result["tree_status"] = "present"
        names = branch_names(gen)
        for branch in ["Gsize", "Gpt", "Gy", "GisSignal"]:
            if branch not in names:
                result["missing_required_branches"].append(f"Dfinder/ntGen:{branch}")
        if result["missing_required_branches"]:
            result["status"] = "failed"
            root_file.Close()
            return result

        has_signal_type = "GSignalType" in names
        signal_type_counts: Counter[str] = Counter()
        entries = int(gen.GetEntries())
        result["input_entries"] = entries
        for entry in range(entries):
            gen.GetEntry(entry)
            gsize = max(0, as_int(getattr(gen, "Gsize"), 0))
            gpt = getattr(gen, "Gpt")
            gy = getattr(gen, "Gy")
            gis_signal = getattr(gen, "GisSignal")
            gsignal_type = getattr(gen, "GSignalType") if has_signal_type else None

            event_has_signal = False
            lead_pt = -1.0
            lead_y = math.nan
            for index in range(gsize):
                if array_int(gis_signal, index, 0) == 0:
                    continue
                pt = array_float(gpt, index)
                y = array_float(gy, index)
                if not math.isfinite(pt) or not math.isfinite(y):
                    continue
                event_has_signal = True
                result["generated_signal_d0_total"] = int(result["generated_signal_d0_total"]) + 1
                if gsignal_type is not None:
                    signal_type_counts[str(array_int(gsignal_type, index, -999))] += 1
                bin_id = kin_bin_name(pt, y)
                if bin_id:
                    result["generated_signal_d0_in_analysis_bins"] = int(result["generated_signal_d0_in_analysis_bins"]) + 1
                    result["generated_signal_d0_by_bin"][bin_id] += 1
                if pt > lead_pt:
                    lead_pt = pt
                    lead_y = y
            if event_has_signal:
                result["events_with_signal_d0"] = int(result["events_with_signal_d0"]) + 1
                lead_bin = kin_bin_name(lead_pt, lead_y)
                if lead_bin:
                    result["events_with_leading_signal_d0_in_analysis_bins"] = (
                        int(result["events_with_leading_signal_d0_in_analysis_bins"]) + 1
                    )
                    result["leading_signal_event_by_bin"][lead_bin] += 1
        result["g_signal_type_counts"] = dict(sorted(signal_type_counts.items()))
        result["status"] = "succeeded"
        root_file.Close()
    except Exception as exc:
        result["status"] = "failed"
        result["error"] = repr(exc)
        traceback.print_exc(file=sys.stderr)
    finally:
        result["elapsed_seconds"] = round(time.time() - start, 3)
    return result


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-csv", type=Path, required=True)
    parser.add_argument("--result-jsonl", type=Path, required=True)
    parser.add_argument("--max-files", type=int, default=0)
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()

    if args.skip_existing and args.result_jsonl.exists() and args.result_jsonl.stat().st_size > 0:
        print(f"skipping existing {args.result_jsonl}")
        return 0

    rows = read_csv(args.chunk_csv)
    if args.max_files > 0:
        rows = rows[: args.max_files]

    args.result_jsonl.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = args.result_jsonl.with_suffix(args.result_jsonl.suffix + f".tmp.{os.getpid()}")
    status = 0
    with tmp_path.open("w") as handle:
        for row in rows:
            result = process_one(row)
            handle.write(json.dumps(result, sort_keys=True) + "\n")
            handle.flush()
            print(json.dumps(result, sort_keys=True), flush=True)
            if result.get("status") != "succeeded":
                status = 1
    os.replace(tmp_path, args.result_jsonl)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
