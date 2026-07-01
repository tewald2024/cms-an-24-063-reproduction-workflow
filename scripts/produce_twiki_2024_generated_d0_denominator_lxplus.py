#!/usr/bin/env python3
"""Produce generated-D0 denominator sidecars from final Twiki 2024 MC forests.

This orchestrates a PyROOT worker on lxplus.  The worker reads the official
forest file manifest, counts generated signal D0 objects from Dfinder/ntGen, and
returns per-file sidecars that are aggregated locally.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
import time
from collections import Counter, defaultdict
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
OUT_DIR = DERIVED_DIR / "twiki_2024_generated_d0_denominator"

MANIFEST_CSV = OUT_DIR / "twiki_2024_official_signal_mc_forest_files.csv"
SCHEMA_SUMMARY = OUT_DIR / "twiki_2024_signal_mc_schema_probe_summary.json"

REMOTE_HOST = "tewaldjr@lxplus.cern.ch"
PROXY_PATH = "/afs/cern.ch/user/t/tewaldjr/codex_twiki_2024_mc_validate_20260620/x509up_u186702"

KIN_BINS = [
    {"name": "pt2_5_absy0_1", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt5_8_absy0_1", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt8_12_absy0_1", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt2_5_absy1_2", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt5_8_absy1_2", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt8_12_absy1_2", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
]

FILE_BIN_COLUMNS = [
    "campaign_tag",
    "source_id",
    "promptness",
    "photon_beam",
    "global_file_index",
    "source_file_index",
    "root_url",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "generated_signal_d0_count",
    "leading_signal_event_count",
    "promotion_status",
]

BIN_SUMMARY_COLUMNS = [
    "campaign_tag",
    "group_id",
    "source_id",
    "promptness",
    "photon_beam",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "files_processed",
    "input_entries",
    "events_with_signal_d0",
    "generated_signal_d0_count",
    "leading_signal_event_count",
    "promotion_status",
]


REMOTE_CODE = r"""
import json
import math
import os
import sys
import time
import traceback
from collections import Counter

import ROOT

ROOT.gROOT.SetBatch(True)
payload = json.loads(r'''PAYLOAD_JSON''')
os.environ["X509_USER_PROXY"] = payload["proxy_path"]
kin_bins = payload["kin_bins"]

def as_int(value, default=0):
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

def as_float(value, default=float("nan")):
    try:
        out = float(value)
    except Exception:
        try:
            out = float(value.item())
        except Exception:
            return default
    return out if math.isfinite(out) else default

def array_len(value):
    try:
        return len(value)
    except Exception:
        try:
            return value.size()
        except Exception:
            return 0

def array_int(value, index, default=0):
    try:
        if index >= array_len(value):
            return default
        return as_int(value[index], default)
    except Exception:
        return default

def array_float(value, index, default=float("nan")):
    try:
        if index >= array_len(value):
            return default
        return as_float(value[index], default)
    except Exception:
        return default

def branch_names(tree):
    if not tree:
        return set()
    branches = tree.GetListOfBranches()
    return {branches.At(i).GetName() for i in range(branches.GetEntries())}

def kin_bin_name(pt, y):
    if not math.isfinite(pt) or not math.isfinite(y):
        return ""
    abs_y = abs(y)
    for kin in kin_bins:
        if kin["pt_low"] <= pt < kin["pt_high"] and kin["abs_y_low"] <= abs_y < kin["abs_y_high"]:
            return kin["name"]
    return ""

def process_one(row):
    start = time.time()
    result = {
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
        "leading_signal_event_by_bin": {kin["name"]: 0 for kin in kin_bins},
        "generated_signal_d0_by_bin": {kin["name"]: 0 for kin in kin_bins},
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
                result["missing_required_branches"].append("Dfinder/ntGen:%s" % branch)
        if result["missing_required_branches"]:
            result["status"] = "failed"
            root_file.Close()
            return result

        has_signal_type = "GSignalType" in names
        entries = int(gen.GetEntries())
        result["input_entries"] = entries
        signal_type_counts = Counter()
        for entry in range(entries):
            gen.GetEntry(entry)
            gsize = max(0, as_int(getattr(gen, "Gsize"), 0))
            gpt = getattr(gen, "Gpt")
            gy = getattr(gen, "Gy")
            gis_signal = getattr(gen, "GisSignal")
            gsignal_type = getattr(gen, "GSignalType") if has_signal_type else None

            event_has_signal = False
            lead_pt = -1.0
            lead_y = float("nan")
            for index in range(gsize):
                if array_int(gis_signal, index, 0) == 0:
                    continue
                pt = array_float(gpt, index)
                y = array_float(gy, index)
                if not math.isfinite(pt) or not math.isfinite(y):
                    continue
                event_has_signal = True
                result["generated_signal_d0_total"] += 1
                if gsignal_type is not None:
                    signal_type_counts[str(array_int(gsignal_type, index, -999))] += 1
                name = kin_bin_name(pt, y)
                if name:
                    result["generated_signal_d0_in_analysis_bins"] += 1
                    result["generated_signal_d0_by_bin"][name] += 1
                if pt > lead_pt:
                    lead_pt = pt
                    lead_y = y
            if event_has_signal:
                result["events_with_signal_d0"] += 1
                lead_bin = kin_bin_name(lead_pt, lead_y)
                if lead_bin:
                    result["events_with_leading_signal_d0_in_analysis_bins"] += 1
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

results = [process_one(row) for row in payload["rows"]]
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


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def select_rows(rows: list[dict[str, str]], max_files_per_source: int | None, source_id: str | None) -> list[dict[str, str]]:
    selected = []
    per_source: Counter[str] = Counter()
    for row in rows:
        if source_id and row["source_id"] != source_id:
            continue
        if max_files_per_source is not None and per_source[row["source_id"]] >= max_files_per_source:
            continue
        selected.append(row)
        per_source[row["source_id"]] += 1
    return selected


def run_remote(rows: list[dict[str, str]], timeout: int) -> list[dict[str, object]]:
    payload = {
        "proxy_path": PROXY_PATH,
        "rows": rows,
        "kin_bins": KIN_BINS,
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
        timeout=timeout,
    )
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError((proc.stdout[-5000:] + proc.stderr[-5000:]).strip())
    results = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    if proc.returncode != 0:
        raise RuntimeError(json.dumps({"returncode": proc.returncode, "results": results, "stderr": proc.stderr}, indent=2))
    return results


def kin_by_name() -> dict[str, dict[str, object]]:
    return {kin["name"]: kin for kin in KIN_BINS}


def write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def file_bin_rows(campaign_tag: str, results: list[dict[str, object]], promotion_status: str) -> list[dict[str, object]]:
    out = []
    kin_map = kin_by_name()
    for result in results:
        for bin_id, kin in kin_map.items():
            out.append(
                {
                    "campaign_tag": campaign_tag,
                    "source_id": result["source_id"],
                    "promptness": result["promptness"],
                    "photon_beam": result["photon_beam"],
                    "global_file_index": result["global_file_index"],
                    "source_file_index": result["source_file_index"],
                    "root_url": result["root_url"],
                    "bin_id": bin_id,
                    "pt_range_GeV": f"{kin['pt_low']:g}-{kin['pt_high']:g}",
                    "abs_y_range": f"{kin['abs_y_low']:g}-{kin['abs_y_high']:g}",
                    "generated_signal_d0_count": result["generated_signal_d0_by_bin"].get(bin_id, 0),
                    "leading_signal_event_count": result["leading_signal_event_by_bin"].get(bin_id, 0),
                    "promotion_status": promotion_status,
                }
            )
    return out


def aggregate_rows(campaign_tag: str, results: list[dict[str, object]], promotion_status: str) -> list[dict[str, object]]:
    kin_map = kin_by_name()
    groups: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    for result in results:
        groups[(f"source:{result['source_id']}", str(result["source_id"]))].append(result)
        groups[(f"promptness:{result['promptness']}", str(result["promptness"]))].append(result)
        groups[(f"beam:{result['photon_beam']}", str(result["photon_beam"]))].append(result)
        groups[("combined_official_twiki_2024_signal_mc", "combined")].append(result)

    rows = []
    for (group_id, _group_value), items in sorted(groups.items()):
        first = items[0]
        if group_id.startswith("source:"):
            source_id = first["source_id"]
            promptness = first["promptness"]
            photon_beam = first["photon_beam"]
        elif group_id.startswith("promptness:"):
            source_id = "combined"
            promptness = first["promptness"]
            photon_beam = "PhotonBeamA_plus_PhotonBeamB"
        elif group_id.startswith("beam:"):
            source_id = "combined"
            promptness = "prompt_plus_nonprompt"
            photon_beam = first["photon_beam"]
        else:
            source_id = "combined"
            promptness = "prompt_plus_nonprompt"
            photon_beam = "PhotonBeamA_plus_PhotonBeamB"
        files_processed = len(items)
        input_entries = sum(int(item.get("input_entries", 0)) for item in items)
        events_with_signal = sum(int(item.get("events_with_signal_d0", 0)) for item in items)
        for bin_id, kin in kin_map.items():
            rows.append(
                {
                    "campaign_tag": campaign_tag,
                    "group_id": group_id,
                    "source_id": source_id,
                    "promptness": promptness,
                    "photon_beam": photon_beam,
                    "bin_id": bin_id,
                    "pt_range_GeV": f"{kin['pt_low']:g}-{kin['pt_high']:g}",
                    "abs_y_range": f"{kin['abs_y_low']:g}-{kin['abs_y_high']:g}",
                    "files_processed": files_processed,
                    "input_entries": input_entries,
                    "events_with_signal_d0": events_with_signal,
                    "generated_signal_d0_count": sum(
                        int(item["generated_signal_d0_by_bin"].get(bin_id, 0)) for item in items
                    ),
                    "leading_signal_event_count": sum(
                        int(item["leading_signal_event_by_bin"].get(bin_id, 0)) for item in items
                    ),
                    "promotion_status": promotion_status,
                }
            )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-tag", default="first_file_per_source_pilot")
    parser.add_argument("--max-files-per-source", type=int, default=1)
    parser.add_argument("--source-id", default=None)
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args()

    manifest_rows = read_csv(MANIFEST_CSV)
    max_files = args.max_files_per_source if args.max_files_per_source > 0 else None
    selected_rows = select_rows(manifest_rows, max_files, args.source_id)
    if not selected_rows:
        raise RuntimeError("No manifest rows selected")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    full_manifest_count = len(manifest_rows)
    is_full = len(selected_rows) == full_manifest_count and args.source_id is None
    promotion_status = (
        "official_twiki_2024_generated_d0_denominator_full_sidecar"
        if is_full
        else "official_twiki_2024_generated_d0_denominator_pilot_sidecar"
    )

    started = time.time()
    results = run_remote(selected_rows, args.timeout)
    succeeded = [row for row in results if row.get("status") == "succeeded"]
    failed = [row for row in results if row.get("status") != "succeeded"]

    base = OUT_DIR / f"twiki_2024_generated_d0_denominator_{args.campaign_tag}"
    file_summary_jsonl = base.with_name(base.name + "_file_summary.jsonl")
    file_bin_csv = base.with_name(base.name + "_file_bins.csv")
    bin_summary_csv = base.with_name(base.name + "_bin_summary.csv")
    summary_json = base.with_name(base.name + "_summary.json")

    write_jsonl(file_summary_jsonl, results)
    write_csv(file_bin_csv, file_bin_rows(args.campaign_tag, results, promotion_status), FILE_BIN_COLUMNS)
    write_csv(bin_summary_csv, aggregate_rows(args.campaign_tag, succeeded, promotion_status), BIN_SUMMARY_COLUMNS)

    signal_type_counts: Counter[str] = Counter()
    for row in succeeded:
        signal_type_counts.update({key: int(value) for key, value in row.get("g_signal_type_counts", {}).items()})
    summary = {
        "accepted_scope_requested": "Generated-D0 denominator sidecar from final Twiki 2024 forced-D0 signal-MC forests",
        "campaign_tag": args.campaign_tag,
        "input_manifest_csv": rel(MANIFEST_CSV),
        "input_manifest_csv_sha256": sha256(MANIFEST_CSV),
        "schema_summary": rel(SCHEMA_SUMMARY) if SCHEMA_SUMMARY.exists() else "",
        "schema_summary_sha256": sha256(SCHEMA_SUMMARY) if SCHEMA_SUMMARY.exists() else "",
        "manifest_files_total": full_manifest_count,
        "selected_files": len(selected_rows),
        "processed_files": len(results),
        "succeeded_files": len(succeeded),
        "failed_files": len(failed),
        "source_file_counts_selected": dict(Counter(row["source_id"] for row in selected_rows)),
        "source_file_counts_succeeded": dict(Counter(str(row["source_id"]) for row in succeeded)),
        "input_entries": sum(int(row.get("input_entries", 0)) for row in succeeded),
        "events_with_signal_d0": sum(int(row.get("events_with_signal_d0", 0)) for row in succeeded),
        "events_with_leading_signal_d0_in_analysis_bins": sum(
            int(row.get("events_with_leading_signal_d0_in_analysis_bins", 0)) for row in succeeded
        ),
        "generated_signal_d0_total": sum(int(row.get("generated_signal_d0_total", 0)) for row in succeeded),
        "generated_signal_d0_in_analysis_bins": sum(
            int(row.get("generated_signal_d0_in_analysis_bins", 0)) for row in succeeded
        ),
        "g_signal_type_counts": dict(sorted(signal_type_counts.items())),
        "file_summary_jsonl": rel(file_summary_jsonl),
        "file_summary_jsonl_sha256": sha256(file_summary_jsonl),
        "file_bins_csv": rel(file_bin_csv),
        "file_bins_csv_sha256": sha256(file_bin_csv),
        "bin_summary_csv": rel(bin_summary_csv),
        "bin_summary_csv_sha256": sha256(bin_summary_csv),
        "elapsed_seconds": round(time.time() - started, 3),
        "failed_file_indices": [row.get("global_file_index") for row in failed],
        "normalization_scope": "Counts generated signal D0 objects from Dfinder/ntGen using GisSignal; promptness class comes from the official Twiki source row.",
        "promotion_status": promotion_status,
    }
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    if failed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
