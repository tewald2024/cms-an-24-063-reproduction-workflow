#!/usr/bin/env python3
"""Extract exact55 ReForest seed-event trigger/ZDC/leading-track values.

This is a selected-seed diagnostic only.  It records event-level values for the
Figure 017/018 exact ReForest seed events, but it is not a luminosity, prescale,
trigger-efficiency, or online ZDC firmware-count result.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"

EVENT_MAP_CSV = DERIVED_DIR / "figure017_018_primary_reforest_event_file_map_rescue_exact55.csv"
BRANCH_AUDIT_CSV = DERIVED_DIR / "figure070_072_reforest_zdc_l1_schema_branch_audit.csv"
SCHEMA_JSON = RUN_DIR / "branch_probes" / "figure017_018_primary_reforest_schema_probe.json"

EVENT_OUT = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values.csv"
FILE_OUT = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_value_file_summary.csv"
SUMMARY_JSON = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values_summary.json"
PROGRESS_JSONL = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_event_values_progress.jsonl"

HLT_PATHS = {
    "hlt_zdc1nor_lowpt": "HLT_HIUPC_ZDC1nOR_SinglePixelTrackLowPt_MaxPixelCluster400_v8",
    "hlt_zdc1nor_minpixel": "HLT_HIUPC_ZDC1nOR_MinPixelCluster400_MaxPixelCluster10000_v8",
    "hlt_singlejet8_zdc1nxor": "HLT_HIUPC_SingleJet8_ZDC1nXOR_MaxPixelCluster50000_v2",
    "hlt_singlejet8_zdc1nasymxor": "HLT_HIUPC_SingleJet8_ZDC1nAsymXOR_MaxPixelCluster50000_v1",
}

L1_BRANCHES = {
    "l1_zdcp22": "L1_ZDCP22",
    "l1_zdcm22": "L1_ZDCM22",
    "l1_zdcp28": "L1_ZDCP28",
    "l1_zdcm28": "L1_ZDCM28",
    "l1_zdc1n_or_bptxand": "L1_ZDC1n_OR_BptxAND",
    "l1_zdc1n_xor_hf1_bptxand": "L1_ZDC1n_XOR_MinimumBiasHF1_AND_BptxAND",
    "l1_zdc1n_asymxor_hf1_bptxand": "L1_ZDC1n_AsymXOR_MinimumBiasHF1_AND_BptxAND",
}

SKIM_FILTERS = {
    "filter_primary_vertex": "pprimaryVertexFilter",
    "filter_cluster_compatibility": "pclusterCompatibilityFilter",
    "filter_zdc_0n_and": "pzdcEnergyFilter0nAnd",
    "filter_zdc_0n_or": "pzdcEnergyFilter0nOr",
    "filter_zdc_1n_or": "pzdcEnergyFilter1nOr",
    "filter_zdc_xor": "pzdcEnergyFilterXOr",
}

EVENT_COLUMNS = [
    "run",
    "lumi",
    "event",
    "primary_dataset",
    "source_file",
    "xrootd_url",
    "track_entry",
    "processing_status",
    "same_entry_identity_status",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
    "leading_hp_track_pt",
    "leading_hp_track_eta",
    "leading_selected_hp_track_pt_abs_eta_lt_2p4",
    "leading_selected_hp_track_eta_abs_eta_lt_2p4",
    "hi_zdc_plus",
    "hi_zdc_minus",
    "offline_zdc_value_status",
    "offline_zdc_topology",
]

for short in HLT_PATHS:
    EVENT_COLUMNS.extend(
        [
            short,
            f"{short}_prescale_num",
            f"{short}_prescale_den",
        ]
    )
for short in L1_BRANCHES:
    EVENT_COLUMNS.extend([short, f"{short}_prescale"])
EVENT_COLUMNS.extend(SKIM_FILTERS)
EVENT_COLUMNS.extend(["promotion_status", "blocking_gap"])

FILE_COLUMNS = [
    "source_file",
    "xrootd_url",
    "open_status",
    "events_requested",
    "events_processed",
    "last_error",
]

PROMOTION_STATUS = "selected_seed_event_values_only_not_trigger_lumi_or_firmware_result"
BLOCKING_GAP = (
    "Values are extracted only for the 55 Figure 017/018 selected seed events; final "
    "trigger efficiency still needs the accepted denominator, emulation/independent "
    "Jet8 numerator, luminosity, prescale, and online firmware-count inputs."
)


REMOTE = r'''
import json
import ROOT
import sys
import traceback

payload = json.loads('PAYLOAD_PLACEHOLDER')
rows = payload["rows"]
hlt_paths = payload["hlt_paths"]
l1_branches = payload["l1_branches"]
skim_filters = payload["skim_filters"]
promotion_status = payload["promotion_status"]
blocking_gap = payload["blocking_gap"]

def to_int(value):
    try:
        return int(value)
    except Exception:
        try:
            return ord(value)
        except Exception:
            return 0

def branch_names(tree):
    names = set()
    try:
        branches = tree.GetListOfBranches()
        for i in range(branches.GetEntries()):
            names.add(branches.At(i).GetName())
    except Exception:
        pass
    return names

def get_value(obj, branch_set, name, default=""):
    if name not in branch_set:
        return default
    try:
        value = getattr(obj, name)
    except Exception:
        return default
    try:
        return value.item()
    except Exception:
        return value

def as_float(value):
    try:
        return float(value)
    except Exception:
        return 0.0

def plausible_zdc(plus, minus):
    try:
        if plus != plus or minus != minus:
            return False
    except Exception:
        return False
    return abs(plus) < 1000000.0 and abs(minus) < 1000000.0

def zdc_topology(plus, minus):
    if not plausible_zdc(plus, minus):
        return "unclassified_unvalidated_zdc_value"
    plus_xn = plus > 1100.0
    minus_xn = minus > 1000.0
    if plus_xn and minus_xn:
        return "XnXn"
    if plus_xn and not minus_xn:
        return "Xn0n"
    if minus_xn and not plus_xn:
        return "0nXn"
    return "0n0n"

by_file = {}
for row in rows:
    by_file.setdefault(row["source_file"], []).append(row)

event_rows = []
file_summaries = []

for source_file, file_rows in sorted(by_file.items()):
    url = file_rows[0]["xrootd_url"]
    summary = {
        "source_file": source_file,
        "xrootd_url": url,
        "open_status": "not_opened",
        "events_requested": len(file_rows),
        "events_processed": 0,
        "last_error": "",
    }
    try:
        root_file = ROOT.TFile.Open(url)
        if not root_file or root_file.IsZombie():
            summary["open_status"] = "open_failed"
            file_summaries.append(summary)
            continue
        summary["open_status"] = "opened"
        track = root_file.Get("PbPbTracks/trackTree")
        hlt = root_file.Get("hltanalysis/HltTree")
        hi = root_file.Get("hiEvtAnalyzer/HiTree")
        skim = root_file.Get("skimanalysis/HltTree")
        if not track or not hlt or not hi or not skim:
            summary["open_status"] = "missing_required_tree"
            missing = []
            for name, tree in [("PbPbTracks/trackTree", track), ("hltanalysis/HltTree", hlt), ("hiEvtAnalyzer/HiTree", hi), ("skimanalysis/HltTree", skim)]:
                if not tree:
                    missing.append(name)
            summary["last_error"] = "missing trees: " + ",".join(missing)
            file_summaries.append(summary)
            root_file.Close()
            continue

        track_branches = branch_names(track)
        hlt_branches = branch_names(hlt)
        hi_branches = branch_names(hi)
        skim_branches = branch_names(skim)
        for tree, branches in [
            (track, ["nRun", "nLumi", "nEv", "nTrk", "trkPt", "trkEta", "trkCharge", "highPurity"]),
            (hlt, ["Run", "LumiBlock", "Event"] + list(hlt_paths.values()) + [v + "_PrescaleNumerator" for v in hlt_paths.values()] + [v + "_PrescaleDenominator" for v in hlt_paths.values()] + list(l1_branches.values()) + [v + "_Prescl" for v in l1_branches.values()]),
            (hi, ["run", "lumi", "evt", "hiZDCplus", "hiZDCminus"]),
            (skim, list(skim_filters.values())),
        ]:
            available = branch_names(tree)
            for branch in branches:
                if branch in available:
                    tree.SetBranchStatus(branch, 1)

        for seed in file_rows:
            entry = int(seed["track_entry"])
            out = dict(seed)
            out.update({
                "processing_status": "not_processed",
                "same_entry_identity_status": "not_checked",
                "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4": "",
                "leading_hp_track_pt": "",
                "leading_hp_track_eta": "",
                "leading_selected_hp_track_pt_abs_eta_lt_2p4": "",
                "leading_selected_hp_track_eta_abs_eta_lt_2p4": "",
                "hi_zdc_plus": "",
                "hi_zdc_minus": "",
                "offline_zdc_value_status": "not_checked",
                "offline_zdc_topology": "",
                "promotion_status": promotion_status,
                "blocking_gap": blocking_gap,
            })
            if entry < 0 or entry >= int(track.GetEntries()) or entry >= int(hlt.GetEntries()) or entry >= int(hi.GetEntries()) or entry >= int(skim.GetEntries()):
                out["processing_status"] = "entry_out_of_range"
                event_rows.append(out)
                continue

            track.GetEntry(entry)
            hlt.GetEntry(entry)
            hi.GetEntry(entry)
            skim.GetEntry(entry)

            expected = (int(seed["run"]), int(seed["lumi"]), int(seed["event"]))
            track_key = (int(track.nRun), int(track.nLumi), int(track.nEv))
            hlt_key = (int(hlt.Run), int(hlt.LumiBlock), int(hlt.Event))
            hi_key = (int(hi.run), int(hi.lumi), int(hi.evt))
            if track_key == expected and hlt_key == expected and hi_key == expected:
                out["same_entry_identity_status"] = "track_hlt_hi_same_entry_match"
            else:
                out["same_entry_identity_status"] = "identity_mismatch_track_%s_hlt_%s_hi_%s" % (track_key, hlt_key, hi_key)

            leading_hp_pt = None
            leading_hp_eta = None
            leading_selected_pt = None
            leading_selected_eta = None
            selected_count = 0
            n_vec = min(int(track.nTrk), len(track.trkPt), len(track.trkEta), len(track.trkCharge), len(track.highPurity))
            for i in range(n_vec):
                if to_int(track.trkCharge[i]) == 0:
                    continue
                if not bool(track.highPurity[i]):
                    continue
                pt = float(track.trkPt[i])
                eta = float(track.trkEta[i])
                if leading_hp_pt is None or pt > leading_hp_pt:
                    leading_hp_pt = pt
                    leading_hp_eta = eta
                if pt > 0.5 and abs(eta) < 2.4:
                    selected_count += 1
                    if leading_selected_pt is None or pt > leading_selected_pt:
                        leading_selected_pt = pt
                        leading_selected_eta = eta

            out["selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4"] = selected_count
            out["leading_hp_track_pt"] = "" if leading_hp_pt is None else leading_hp_pt
            out["leading_hp_track_eta"] = "" if leading_hp_eta is None else leading_hp_eta
            out["leading_selected_hp_track_pt_abs_eta_lt_2p4"] = "" if leading_selected_pt is None else leading_selected_pt
            out["leading_selected_hp_track_eta_abs_eta_lt_2p4"] = "" if leading_selected_eta is None else leading_selected_eta

            plus_value = get_value(hi, hi_branches, "hiZDCplus", "")
            minus_value = get_value(hi, hi_branches, "hiZDCminus", "")
            plus = as_float(plus_value)
            minus = as_float(minus_value)
            out["hi_zdc_plus"] = plus
            out["hi_zdc_minus"] = minus
            out["offline_zdc_value_status"] = "plausible_raw_range" if plausible_zdc(plus, minus) else "unvalidated_raw_outlier"
            out["offline_zdc_topology"] = zdc_topology(plus, minus)

            for short, branch in hlt_paths.items():
                out[short] = "" if branch not in hlt_branches else to_int(get_value(hlt, hlt_branches, branch, 0))
                out[short + "_prescale_num"] = "" if branch + "_PrescaleNumerator" not in hlt_branches else to_int(get_value(hlt, hlt_branches, branch + "_PrescaleNumerator", 0))
                out[short + "_prescale_den"] = "" if branch + "_PrescaleDenominator" not in hlt_branches else to_int(get_value(hlt, hlt_branches, branch + "_PrescaleDenominator", 0))
            for short, branch in l1_branches.items():
                out[short] = "" if branch not in hlt_branches else to_int(get_value(hlt, hlt_branches, branch, 0))
                out[short + "_prescale"] = "" if branch + "_Prescl" not in hlt_branches else to_int(get_value(hlt, hlt_branches, branch + "_Prescl", 0))
            for short, branch in skim_filters.items():
                out[short] = "" if branch not in skim_branches else to_int(get_value(skim, skim_branches, branch, 0))

            out["processing_status"] = "processed"
            event_rows.append(out)
            summary["events_processed"] += 1
        root_file.Close()
    except Exception as exc:
        summary["open_status"] = "error"
        summary["last_error"] = str(exc)
        traceback.print_exc(file=sys.stderr)
    file_summaries.append(summary)

print("JSON_RESULT_START")
print(json.dumps({"event_rows": event_rows, "file_summaries": file_summaries}, indent=2, sort_keys=True))
print("JSON_RESULT_END")
'''


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_remote(rows: list[dict[str, str]], timeout: int) -> dict[str, object]:
    payload = {
        "rows": rows,
        "hlt_paths": HLT_PATHS,
        "l1_branches": L1_BRANCHES,
        "skim_filters": SKIM_FILTERS,
        "promotion_status": PROMOTION_STATUS,
        "blocking_gap": BLOCKING_GAP,
    }
    remote = REMOTE.replace("PAYLOAD_PLACEHOLDER", json.dumps(payload, sort_keys=True))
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
        input=remote,
        text=True,
        capture_output=True,
        timeout=timeout,
        cwd=str(WORKDIR),
    )
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError((proc.stdout[-2000:] + proc.stderr[-2000:]).strip())
    result = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    result["remote_returncode"] = proc.returncode
    result["remote_stderr_tail"] = proc.stderr.strip().splitlines()[-20:]
    return result


def bool_count(rows: list[dict[str, object]], column: str) -> int:
    return sum(1 for row in rows if str(row.get(column, "")) in {"1", "true", "True"})


def nonempty_count(rows: list[dict[str, object]], column: str) -> int:
    return sum(1 for row in rows if str(row.get(column, "")) != "")


def value_coverage(rows: list[dict[str, object]], columns: list[str]) -> dict[str, int]:
    return {column: nonempty_count(rows, column) for column in columns}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-map", type=Path, default=EVENT_MAP_CSV)
    parser.add_argument("--event-out", type=Path, default=EVENT_OUT)
    parser.add_argument("--file-out", type=Path, default=FILE_OUT)
    parser.add_argument("--summary-json", type=Path, default=SUMMARY_JSON)
    parser.add_argument("--progress-jsonl", type=Path, default=PROGRESS_JSONL)
    parser.add_argument("--timeout", type=int, default=1200)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    event_map = read_csv(args.event_map)
    exact_rows = [
        row
        for row in event_map
        if row.get("match_status") == "exact_run_lumi_event_found"
        and row.get("duplicate_status") == "unique_exact_match"
    ]
    if len(exact_rows) != 55:
        raise SystemExit(f"Expected 55 unique exact ReForest event-map rows, found {len(exact_rows)}")
    result = run_remote(exact_rows, args.timeout)
    args.progress_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with args.progress_jsonl.open("w") as handle:
        handle.write(json.dumps(result, sort_keys=True) + "\n")

    event_rows = result["event_rows"]
    file_rows = result["file_summaries"]
    write_csv(args.event_out, event_rows, EVENT_COLUMNS)
    write_csv(args.file_out, file_rows, FILE_COLUMNS)

    processed = [row for row in event_rows if row.get("processing_status") == "processed"]
    identity_ok = [row for row in processed if row.get("same_entry_identity_status") == "track_hlt_hi_same_entry_match"]
    file_status_counts = Counter(str(row.get("open_status", "")) for row in file_rows)
    topology_counts = Counter(str(row.get("offline_zdc_topology", "")) for row in processed)
    zdc_value_status_counts = Counter(str(row.get("offline_zdc_value_status", "")) for row in processed)
    branch_value_columns = list(HLT_PATHS) + [f"{name}_prescale_num" for name in HLT_PATHS] + [
        f"{name}_prescale_den" for name in HLT_PATHS
    ] + list(L1_BRANCHES) + [f"{name}_prescale" for name in L1_BRANCHES] + list(SKIM_FILTERS)
    summary = {
        "accepted_scope_requested": (
            "Selected-seed ReForest event-level trigger/ZDC/filter/leading-track diagnostic for "
            "the 55 Figure 017/018 exact seed events; not a final trigger efficiency, luminosity, "
            "prescale, or online firmware-count product."
        ),
        "source_event_map": rel(args.event_map),
        "source_event_map_sha256": sha256(args.event_map),
        "source_branch_audit": rel(BRANCH_AUDIT_CSV),
        "source_branch_audit_sha256": sha256(BRANCH_AUDIT_CSV),
        "source_schema_probe": rel(SCHEMA_JSON),
        "source_schema_probe_sha256": sha256(SCHEMA_JSON),
        "remote_returncode": result.get("remote_returncode"),
        "remote_stderr_tail": result.get("remote_stderr_tail", []),
        "counts": {
            "event_map_rows": len(event_map),
            "unique_exact_seed_events_requested": len(exact_rows),
            "event_rows": len(event_rows),
            "processed_events": len(processed),
            "same_entry_identity_matches": len(identity_ok),
            "files_requested": len(file_rows),
            "files_opened": file_status_counts.get("opened", 0),
            "file_open_failures": len(file_rows) - file_status_counts.get("opened", 0),
            "leading_hp_track_values": nonempty_count(processed, "leading_hp_track_pt"),
            "leading_selected_hp_track_values": nonempty_count(processed, "leading_selected_hp_track_pt_abs_eta_lt_2p4"),
            "offline_zdc_plausible_raw_values": zdc_value_status_counts.get("plausible_raw_range", 0),
            "offline_zdc_unvalidated_raw_outliers": zdc_value_status_counts.get("unvalidated_raw_outlier", 0),
            "hlt_zdc1nor_lowpt_fired_events": bool_count(processed, "hlt_zdc1nor_lowpt"),
            "hlt_zdc1nor_minpixel_fired_events": bool_count(processed, "hlt_zdc1nor_minpixel"),
            "hlt_singlejet8_zdc1nxor_fired_events": bool_count(processed, "hlt_singlejet8_zdc1nxor"),
            "hlt_singlejet8_zdc1nasymxor_fired_events": bool_count(processed, "hlt_singlejet8_zdc1nasymxor"),
            "l1_zdc1n_or_bptxand_fired_events": bool_count(processed, "l1_zdc1n_or_bptxand"),
            "l1_zdc1n_xor_hf1_bptxand_fired_events": bool_count(processed, "l1_zdc1n_xor_hf1_bptxand"),
            "l1_zdc1n_asymxor_hf1_bptxand_fired_events": bool_count(processed, "l1_zdc1n_asymxor_hf1_bptxand"),
        },
        "branch_value_coverage": value_coverage(processed, branch_value_columns),
        "offline_zdc_value_status_counts": dict(sorted(zdc_value_status_counts.items())),
        "offline_zdc_topology_counts": dict(sorted(topology_counts.items())),
        "file_status_counts": dict(sorted(file_status_counts.items())),
        "outputs": {
            "event_values_csv": rel(args.event_out),
            "file_summary_csv": rel(args.file_out),
            "progress_jsonl": rel(args.progress_jsonl),
            "summary_json": rel(args.summary_json),
        },
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": [
            "Only the 55 selected seed events are represented, not the accepted trigger denominator.",
            "Recorded HLT/L1 bits and prescales are diagnostic values, not an independent/emulated Jet8 efficiency numerator.",
            "Run/lumi integrated luminosity and final prescale/overlap promotion remain missing.",
            "Online ZDC firmware-count source for Figures 003/004 remains missing.",
        ],
    }
    with args.summary_json.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
