#!/usr/bin/env python3
"""Extract Figure 017/018 data-side high-purity track sidecar histograms."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"

EVENT_MAP_CSV = OUT_DIR / "figure017_018_primary_reforest_event_file_map.csv"
SCHEMA_JSON = RUN_DIR / "branch_probes" / "figure017_018_primary_reforest_schema_probe.json"
EVENT_OUT = OUT_DIR / "figure017_018_reforest_track_event_summary.csv"
HIST_OUT = OUT_DIR / "figure017_018_reforest_track_histograms.csv"
FILE_OUT = OUT_DIR / "figure017_018_reforest_track_file_summary.csv"
SUMMARY_JSON = OUT_DIR / "figure017_018_reforest_track_histograms_summary.json"
PROGRESS_JSONL = OUT_DIR / "figure017_018_reforest_track_histogram_progress.jsonl"

PT_BINS = [0.0, 0.2, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 12.0, 20.0, 50.0, 100.0]
ETA_BINS = [-3.0, -2.4, -2.0, -1.0, 0.0, 1.0, 2.0, 2.4, 3.0]
NTRACK_BINS = list(range(0, 21)) + [25, 30, 40, 60, 100, 150, 200]


REMOTE = r'''
import json
import ROOT
import traceback
import sys

payload = json.loads('PAYLOAD_PLACEHOLDER')
rows = payload["rows"]
pt_bins = payload["pt_bins"]
eta_bins = payload["eta_bins"]
ntrack_bins = payload["ntrack_bins"]

def to_int(value):
    try:
        return int(value)
    except Exception:
        try:
            return ord(value)
        except Exception:
            return 0

def bin_index(value, bins):
    for i in range(len(bins) - 1):
        if bins[i] <= value < bins[i + 1]:
            return (bins[i], bins[i + 1])
    return None

def fill(hist_rows, figure_id, observable, lo, hi, selection):
    hist_rows.append({
        "figure_id": figure_id,
        "observable": observable,
        "bin_low": float(lo),
        "bin_high": float(hi),
        "raw_count": 1,
        "object_selection": selection,
    })

by_file = {}
for row in rows:
    by_file.setdefault(row["source_file"], []).append(row)

event_rows = []
hist_rows = []
file_summaries = []

for source_file, file_rows in sorted(by_file.items()):
    url = file_rows[0]["xrootd_url"]
    summary = {
        "source_file": source_file,
        "xrootd_url": url,
        "open_status": "not_opened",
        "track_tree_status": "not_checked",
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
        if not track:
            summary["track_tree_status"] = "missing"
            file_summaries.append(summary)
            root_file.Close()
            continue
        summary["track_tree_status"] = "present"
        for branch_name in ["nRun", "nLumi", "nEv", "nTrk", "trkPt", "trkEta", "trkPhi", "trkCharge", "highPurity"]:
            track.SetBranchStatus(branch_name, 1)
        for seed in file_rows:
            entry = int(seed["track_entry"])
            row = dict(seed)
            if entry < 0 or entry >= int(track.GetEntries()):
                row.update({
                    "processing_status": "entry_out_of_range",
                    "total_tracks": 0,
                    "charged_tracks": 0,
                    "high_purity_tracks": 0,
                    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4": 0,
                })
                event_rows.append(row)
                continue
            track.GetEntry(entry)
            key = (int(track.nRun), int(track.nLumi), int(track.nEv))
            expected = (int(seed["run"]), int(seed["lumi"]), int(seed["event"]))
            if key != expected:
                row.update({
                    "processing_status": "event_id_mismatch_at_mapped_entry",
                    "total_tracks": 0,
                    "charged_tracks": 0,
                    "high_purity_tracks": 0,
                    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4": 0,
                })
                event_rows.append(row)
                continue

            n_total = int(track.nTrk)
            n_charged = 0
            n_hp = 0
            n_selected = 0
            figures = []
            if str(seed["passes_figure_017_hf9p2"]) in ("1", "true", "True"):
                figures.append("figure_017")
            if str(seed["passes_figure_018_hf15"]) in ("1", "true", "True"):
                figures.append("figure_018")

            n_vec = min(n_total, len(track.trkPt), len(track.trkEta), len(track.trkCharge), len(track.highPurity))
            for i in range(n_vec):
                charge = to_int(track.trkCharge[i])
                if charge == 0:
                    continue
                n_charged += 1
                if not bool(track.highPurity[i]):
                    continue
                n_hp += 1
                pt = float(track.trkPt[i])
                eta = float(track.trkEta[i])
                pass_eta = abs(eta) < 2.4
                pass_pt = pt > 0.5
                if pass_pt and pass_eta:
                    n_selected += 1
                for figure_id in figures:
                    if pass_eta:
                        b = bin_index(pt, pt_bins)
                        if b:
                            fill(hist_rows, figure_id, "high_purity_track_pt_abs_eta_lt_2p4", b[0], b[1], "trkCharge!=0 && highPurity && abs(trkEta)<2.4")
                    if pass_pt:
                        b = bin_index(eta, eta_bins)
                        if b:
                            fill(hist_rows, figure_id, "high_purity_track_eta_pt_gt_0p5", b[0], b[1], "trkCharge!=0 && highPurity && trkPt>0.5")
            for figure_id in figures:
                b = bin_index(n_selected, ntrack_bins)
                if b:
                    fill(
                        hist_rows,
                        figure_id,
                        "selected_high_purity_track_count_pt_gt_0p5_abs_eta_lt_2p4",
                        b[0],
                        b[1],
                        "per-event count of trkCharge!=0 && highPurity && trkPt>0.5 && abs(trkEta)<2.4",
                    )

            row.update({
                "processing_status": "processed",
                "total_tracks": n_total,
                "charged_tracks": n_charged,
                "high_purity_tracks": n_hp,
                "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4": n_selected,
            })
            event_rows.append(row)
            summary["events_processed"] += 1
        root_file.Close()
    except Exception as exc:
        summary["open_status"] = "error"
        summary["last_error"] = str(exc)
        traceback.print_exc(file=sys.stderr)
    file_summaries.append(summary)

print("JSON_RESULT_START")
print(json.dumps({"event_rows": event_rows, "hist_rows": hist_rows, "file_summaries": file_summaries}, indent=2, sort_keys=True))
print("JSON_RESULT_END")
'''


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def run_remote(rows: list[dict[str, str]], timeout: int = 900) -> dict[str, object]:
    payload = {"rows": rows, "pt_bins": PT_BINS, "eta_bins": ETA_BINS, "ntrack_bins": NTRACK_BINS}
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


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def collapse_hist(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    counts: dict[tuple[str, str, float, float, str], int] = {}
    for row in rows:
        key = (
            str(row["figure_id"]),
            str(row["observable"]),
            float(row["bin_low"]),
            float(row["bin_high"]),
            str(row["object_selection"]),
        )
        counts[key] = counts.get(key, 0) + int(row["raw_count"])
    denominators: dict[tuple[str, str], int] = {}
    for key, count in counts.items():
        denominators[(key[0], key[1])] = denominators.get((key[0], key[1]), 0) + count
    out = []
    for key, count in sorted(counts.items()):
        denom = denominators[(key[0], key[1])]
        out.append(
            {
                "figure_id": key[0],
                "observable": key[1],
                "bin_low": key[2],
                "bin_high": key[3],
                "raw_count": count,
                "unit_normalized_count": float(count) / float(denom) if denom else 0.0,
                "denominator_raw_count": denom,
                "object_selection": key[4],
            }
        )
    return out


def error_head(message: object) -> str:
    text = str(message).strip().splitlines()[0] if str(message).strip() else ""
    if "Auth failed" in text or "Failed to open file" in text:
        return "xrootd_open_failed_or_auth_failed"
    return text[:160]


def relpath(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-map", type=Path, default=EVENT_MAP_CSV)
    parser.add_argument("--event-out", type=Path, default=EVENT_OUT)
    parser.add_argument("--hist-out", type=Path, default=HIST_OUT)
    parser.add_argument("--file-out", type=Path, default=FILE_OUT)
    parser.add_argument("--summary-json", type=Path, default=SUMMARY_JSON)
    parser.add_argument("--progress-jsonl", type=Path, default=PROGRESS_JSONL)
    parser.add_argument(
        "--allow-partial-exact-map",
        action="store_true",
        help="process unique exact-match rows even if the event map still contains missing seeds",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    event_map = read_csv(args.event_map)
    exact_rows = [
        row
        for row in event_map
        if row["match_status"] == "exact_run_lumi_event_found"
        and row["duplicate_status"] == "unique_exact_match"
    ]
    seed_keys = {(int(row["run"]), int(row["lumi"]), int(row["event"])) for row in event_map}
    exact_keys = {(int(row["run"]), int(row["lumi"]), int(row["event"])) for row in exact_rows}
    if len(exact_keys) != len(seed_keys) and not args.allow_partial_exact_map:
        raise SystemExit(
            "Refusing to fill histograms: the ReForest event map does not have unique exact matches for all seed events."
        )
    if not exact_rows:
        raise SystemExit("No unique exact ReForest event-map rows are available for track extraction.")
    if args.progress_jsonl.exists():
        args.progress_jsonl.unlink()
    result = run_remote(exact_rows)
    with args.progress_jsonl.open("w") as handle:
        handle.write(json.dumps(result, sort_keys=True) + "\n")

    event_rows = result["event_rows"]
    hist_rows = collapse_hist(result["hist_rows"])
    file_summary_rows = result.get("file_summaries", [])
    event_fieldnames = [
        "run",
        "lumi",
        "event",
        "primary_dataset",
        "source_file",
        "xrootd_url",
        "track_tree",
        "track_entry",
        "processing_status",
        "passes_figure_017_hf9p2",
        "passes_figure_018_hf15",
        "figure_017_candidate_count",
        "figure_018_candidate_count",
        "min_hfemax_plus",
        "max_hfemax_plus",
        "min_d0_pt",
        "max_d0_pt",
        "min_d0_y",
        "max_d0_y",
        "total_tracks",
        "charged_tracks",
        "high_purity_tracks",
        "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
    ]
    hist_fieldnames = [
        "figure_id",
        "observable",
        "bin_low",
        "bin_high",
        "raw_count",
        "unit_normalized_count",
        "denominator_raw_count",
        "object_selection",
    ]
    file_fieldnames = [
        "source_file",
        "xrootd_url",
        "open_status",
        "track_tree_status",
        "events_requested",
        "events_processed",
        "last_error",
    ]
    write_csv(args.event_out, event_rows, event_fieldnames)
    write_csv(args.hist_out, hist_rows, hist_fieldnames)
    write_csv(args.file_out, file_summary_rows, file_fieldnames)
    processed = [row for row in event_rows if row["processing_status"] == "processed"]
    failure_counts: dict[str, int] = {}
    for row in file_summary_rows:
        if row.get("open_status") == "opened" and row.get("track_tree_status") == "present":
            continue
        head = error_head(row.get("last_error", ""))
        failure_counts[head] = failure_counts.get(head, 0) + 1
    if len(processed) == len(exact_rows):
        extraction_status = (
            "data_side_track_sidecar_created"
            if len(exact_keys) == len(seed_keys)
            else "partial_data_side_track_sidecar_created"
        )
    else:
        extraction_status = "blocked_remote_file_access_or_processing"
    summary = {
        "accepted_scope_requested": (
            "Data-side Figure 017/018 selected high-purity track sidecar histograms "
            "from exact Vanderbilt primary ReForest event matches."
            if extraction_status == "data_side_track_sidecar_created"
            else (
                "Partial data-side Figure 017/018 selected high-purity track sidecar histograms "
                "from the unique exact ReForest matches available in a still-incomplete event map."
                if extraction_status == "partial_data_side_track_sidecar_created"
                else "Blocked Figure 017/018 ReForest track extraction attempt; not a plot input."
            )
        ),
        "extraction_status": extraction_status,
        "source_event_map": relpath(args.event_map),
        "source_event_map_sha256": sha256(args.event_map),
        "source_schema_probe": str(SCHEMA_JSON.relative_to(WORKDIR)),
        "source_schema_probe_sha256": sha256(SCHEMA_JSON),
        "counts": {
            "event_map_rows": len(event_map),
            "unique_exact_seed_events_used": len(exact_rows),
            "seed_events_without_unique_exact_match": len(seed_keys) - len(exact_keys),
            "source_files_requested": len(file_summary_rows),
            "source_files_opened": sum(1 for row in file_summary_rows if row.get("open_status") == "opened"),
            "source_files_failed": sum(1 for row in file_summary_rows if row.get("open_status") != "opened"),
            "processed_events": len(processed),
            "histogram_rows": len(hist_rows),
            "figure_017_events": sum(1 for row in processed if str(row["passes_figure_017_hf9p2"]) in ("1", "true", "True")),
            "figure_018_events": sum(1 for row in processed if str(row["passes_figure_018_hf15"]) in ("1", "true", "True")),
        },
        "failure_counts": failure_counts,
        "branch_evidence": {
            "tree": "PbPbTracks/trackTree",
            "event_identity": ["nRun", "nLumi", "nEv"],
            "track_observables": ["trkPt", "trkEta", "trkPhi", "trkCharge", "highPurity"],
            "high_purity_definition": "highPurity == true",
        },
        "binning": {
            "pt_bins": PT_BINS,
            "eta_bins": ETA_BINS,
            "selected_track_count_bins": NTRACK_BINS,
        },
        "outputs": {
            "event_summary_csv": relpath(args.event_out),
            "histograms_csv": relpath(args.hist_out),
            "file_summary_csv": relpath(args.file_out),
            "progress_jsonl": relpath(args.progress_jsonl),
            "summary_json": relpath(args.summary_json),
        },
        "limitations": [
            (
                "Data-side selected high-purity track sidecar only."
                if extraction_status == "data_side_track_sidecar_created"
                else (
                    "Partial data-side selected high-purity track sidecar only; the source event map is still incomplete."
                    if extraction_status == "partial_data_side_track_sidecar_created"
                    else "Remote source-file access failed; no data-side track sidecar was produced."
                )
            ),
            "Uses ReForest track branches, not packedPFCandidates.",
            "Not a data/MC comparison and not plot-ready Figure 017/018.",
            "MC histograms, pThat stitching, D0 pT/y reweighting, normalization, ratio uncertainties, and systematic uncertainties remain missing.",
        ],
    }
    with args.summary_json.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
