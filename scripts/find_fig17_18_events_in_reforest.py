#!/usr/bin/env python3
"""Find Figure 017/018 seed events in primary Vanderbilt ReForest files."""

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

SEED_CSV = OUT_DIR / "figure017_018_data_d0_event_seed_with_lumi.csv"
MANIFEST_CSV = OUT_DIR / "figure017_018_primary_reforest_file_manifest.csv"
EVENT_MAP_CSV = OUT_DIR / "figure017_018_primary_reforest_event_file_map.csv"
FILE_SUMMARY_CSV = OUT_DIR / "figure017_018_primary_reforest_event_scan_file_summary.csv"
SUMMARY_JSON = OUT_DIR / "figure017_018_primary_reforest_event_file_map_summary.json"
PROGRESS_JSONL = OUT_DIR / "figure017_018_primary_reforest_event_scan_progress.jsonl"


REMOTE = r'''
import json
import multiprocessing as mp
import ROOT
import sys
import traceback

payload = json.loads('PAYLOAD_PLACEHOLDER')
files = payload["files"]
seeds = {(int(row["run"]), int(row["lumi"]), int(row["event"])): row for row in payload["seeds"]}
seeds_by_pd = {}
for row in payload["seeds"]:
    pd = row.get("primary_dataset", "")
    if pd:
        seeds_by_pd.setdefault(pd, {})[(int(row["run"]), int(row["lumi"]), int(row["event"]))] = row
workers = int(payload.get("workers", 1))

def selection_for(primary_dataset):
    if seeds_by_pd:
        keys = sorted(seeds_by_pd.get(primary_dataset, {}))
    else:
        keys = sorted(seeds)
    return " || ".join("(nRun==%d && nLumi==%d && nEv==%d)" % key for key in keys)

def seed_for(primary_dataset, key):
    if seeds_by_pd:
        return seeds_by_pd.get(primary_dataset, {}).get(key)
    return seeds.get(key)

def scan_one_file(item):
    url = item["xrootd_url"]
    file_path = item["file_path"]
    primary_dataset = item["primary_dataset"]
    selection = selection_for(primary_dataset)
    matches = []
    summary = {
        "primary_dataset": primary_dataset,
        "file_path": file_path,
        "xrootd_url": url,
        "open_status": "not_opened",
        "track_tree_status": "not_checked",
        "dfinder_tree_status": "not_checked",
        "entries_scanned": 0,
        "matches_found": 0,
        "last_error": "",
    }
    try:
        if not selection:
            summary["open_status"] = "skipped_no_seed_for_primary_dataset"
            return {"matches": matches, "file_summary": summary}
        root_file = ROOT.TFile.Open(url)
        if not root_file or root_file.IsZombie():
            summary["open_status"] = "open_failed"
            return {"matches": matches, "file_summary": summary}
        summary["open_status"] = "opened"
        track = root_file.Get("PbPbTracks/trackTree")
        dfinder = root_file.Get("Dfinder/ntDkpi")
        if not track:
            summary["track_tree_status"] = "missing"
            root_file.Close()
            return {"matches": matches, "file_summary": summary}
        summary["track_tree_status"] = "present"
        summary["dfinder_tree_status"] = "present" if dfinder else "missing"
        track.SetBranchStatus("*", 0)
        for branch_name in ["nRun", "nLumi", "nEv"]:
            track.SetBranchStatus(branch_name, 1)
        summary["entries_scanned"] = int(track.GetEntries())
        n_selected = int(track.Draw("Entry$", selection, "goff")) if selection else 0
        entries = [int(track.GetV1()[i]) for i in range(n_selected)]
        if dfinder:
            dfinder.SetBranchStatus("*", 0)
            for branch_name in ["RunNo", "LumiNo", "EvtNo", "Dsize"]:
                dfinder.SetBranchStatus(branch_name, 1)
        for entry in entries:
            track.GetEntry(entry)
            key = (int(track.nRun), int(track.nLumi), int(track.nEv))
            seed = seed_for(primary_dataset, key)
            if seed is None:
                continue
            dfinder_status = "missing_tree"
            dfinder_dsize = ""
            if dfinder:
                dfinder.GetEntry(entry)
                df_key = (int(dfinder.RunNo), int(dfinder.LumiNo), int(dfinder.EvtNo))
                if df_key == key:
                    dfinder_status = "same_entry_event_id_agrees"
                    try:
                        dfinder_dsize = int(dfinder.Dsize)
                    except Exception:
                        dfinder_dsize = ""
                else:
                    dfinder_status = "same_entry_event_id_mismatch:%s:%s:%s" % df_key
            row = dict(seed)
            row.update({
                "primary_dataset": primary_dataset,
                "source_file": file_path,
                "xrootd_url": url,
                "track_tree": "PbPbTracks/trackTree",
                "track_entry": entry,
                "dfinder_tree": "Dfinder/ntDkpi" if dfinder else "",
                "dfinder_same_entry_status": dfinder_status,
                "dfinder_dsize": dfinder_dsize,
                "matched_branch_names": "nRun,nLumi,nEv",
                "match_status": "exact_run_lumi_event_found",
            })
            matches.append(row)
            summary["matches_found"] += 1
        root_file.Close()
    except Exception as exc:
        summary["open_status"] = "error"
        summary["last_error"] = str(exc)
        traceback.print_exc(file=sys.stderr)
    return {"matches": matches, "file_summary": summary}

if workers > 1 and len(files) > 1:
    with mp.Pool(processes=min(workers, len(files))) as pool:
        results = pool.map(scan_one_file, files)
else:
    results = [scan_one_file(item) for item in files]

matches = []
file_summaries = []
for item in results:
    matches.extend(item["matches"])
    file_summaries.append(item["file_summary"])

print("JSON_RESULT_START")
print(json.dumps({"matches": matches, "file_summaries": file_summaries}, indent=2, sort_keys=True))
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


def event_key(row: dict[str, object]) -> tuple[int, int, int]:
    return (int(row["run"]), int(row["lumi"]), int(row["event"]))


def routed_seed_keys_by_primary_dataset(seed_rows: list[dict[str, str]]) -> dict[str, set[tuple[int, int, int]]]:
    routed: dict[str, set[tuple[int, int, int]]] = {}
    for row in seed_rows:
        primary_dataset = row.get("primary_dataset", "")
        if not primary_dataset:
            return {}
        routed.setdefault(primary_dataset, set()).add(event_key(row))
    return routed


def unresolved_primary_datasets(
    seed_keys_by_pd: dict[str, set[tuple[int, int, int]]],
    matches: list[dict[str, object]],
) -> set[str]:
    if not seed_keys_by_pd:
        return set()
    found_by_pd: dict[str, set[tuple[int, int, int]]] = {pd: set() for pd in seed_keys_by_pd}
    for row in matches:
        if row.get("match_status") != "exact_run_lumi_event_found":
            continue
        primary_dataset = str(row.get("primary_dataset", ""))
        if primary_dataset in found_by_pd:
            found_by_pd[primary_dataset].add(event_key(row))
    return {
        primary_dataset
        for primary_dataset, keys in seed_keys_by_pd.items()
        if not keys.issubset(found_by_pd.get(primary_dataset, set()))
    }


def run_remote_chunk(files: list[dict[str, str]], seeds: list[dict[str, str]], timeout: int) -> dict[str, object]:
    payload = {"files": files, "seeds": seeds, "workers": RUN_WORKERS}
    remote = REMOTE.replace("PAYLOAD_PLACEHOLDER", json.dumps(payload, sort_keys=True))
    try:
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
    except subprocess.TimeoutExpired as exc:
        return {
            "matches": [],
            "file_summaries": [
                {
                    "primary_dataset": row["primary_dataset"],
                    "file_path": row["file_path"],
                    "xrootd_url": row["xrootd_url"],
                    "open_status": "remote_timeout",
                    "track_tree_status": "not_checked",
                    "dfinder_tree_status": "not_checked",
                    "entries_scanned": 0,
                    "matches_found": 0,
                    "last_error": f"remote chunk timed out after {timeout} seconds",
                }
                for row in files
            ],
            "remote_returncode": "timeout",
            "remote_stderr_tail": str(exc).splitlines()[-20:],
        }
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        return {
            "matches": [],
            "file_summaries": [
                {
                    "primary_dataset": row["primary_dataset"],
                    "file_path": row["file_path"],
                    "xrootd_url": row["xrootd_url"],
                    "open_status": "remote_parse_error",
                    "track_tree_status": "not_checked",
                    "dfinder_tree_status": "not_checked",
                    "entries_scanned": 0,
                    "matches_found": 0,
                    "last_error": (proc.stdout[-2000:] + proc.stderr[-2000:]).strip(),
                }
                for row in files
            ],
            "remote_returncode": proc.returncode,
            "remote_stderr_tail": proc.stderr.strip().splitlines()[-20:],
        }
    result = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    result["remote_returncode"] = proc.returncode
    result["remote_stderr_tail"] = proc.stderr.strip().splitlines()[-20:]
    return result


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


RUN_WORKERS = 1


def main() -> None:
    global RUN_WORKERS
    parser = argparse.ArgumentParser()
    parser.add_argument("--primary-dataset", action="append", help="Restrict scan to a HIForward primary dataset.")
    parser.add_argument("--max-files", type=int, default=0, help="Maximum files to scan after filtering.")
    parser.add_argument("--chunk-size", type=int, default=25)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--resume", action="store_true", help="Keep existing progress JSONL and skip already scanned files.")
    parser.add_argument("--seed-csv", default=str(SEED_CSV), help="Seed CSV to use when no route map is supplied.")
    parser.add_argument("--manifest-csv", default=str(MANIFEST_CSV), help="ReForest file manifest CSV.")
    parser.add_argument("--event-map-csv", default=str(EVENT_MAP_CSV), help="Output event-file map CSV.")
    parser.add_argument("--file-summary-csv", default=str(FILE_SUMMARY_CSV), help="Output file-summary CSV.")
    parser.add_argument("--summary-json", default=str(SUMMARY_JSON), help="Output summary JSON.")
    parser.add_argument("--progress-jsonl", default=str(PROGRESS_JSONL), help="Output/resume progress JSONL.")
    parser.add_argument(
        "--route-map",
        default="",
        help="Optional seed-to-HIForward routing CSV. When provided, scan only seed keys for each file's primary dataset.",
    )
    parser.add_argument("--workers", type=int, default=1, help="Remote worker processes per chunk.")
    args = parser.parse_args()
    RUN_WORKERS = max(1, args.workers)

    seed_csv = Path(args.seed_csv)
    manifest_csv = Path(args.manifest_csv)
    event_map_csv = Path(args.event_map_csv)
    file_summary_csv = Path(args.file_summary_csv)
    summary_json = Path(args.summary_json)
    progress_jsonl = Path(args.progress_jsonl)

    event_map_csv.parent.mkdir(parents=True, exist_ok=True)
    file_summary_csv.parent.mkdir(parents=True, exist_ok=True)
    summary_json.parent.mkdir(parents=True, exist_ok=True)
    progress_jsonl.parent.mkdir(parents=True, exist_ok=True)

    seed_rows = read_csv(Path(args.route_map)) if args.route_map else read_csv(seed_csv)
    if args.route_map:
        seed_rows = [
            row
            for row in seed_rows
            if row.get("match_status") == "exact_run_lumi_event_found_in_per_pd_skim"
            and row.get("duplicate_status") == "unique_primary_dataset_match"
        ]
        if args.primary_dataset:
            allowed = set(args.primary_dataset)
            seed_rows = [row for row in seed_rows if row.get("primary_dataset") in allowed]
    manifest_rows = [
        row
        for row in read_csv(manifest_csv)
        if row.get("listing_status") == "listed" and row.get("xrootd_url")
    ]
    if args.primary_dataset:
        allowed = set(args.primary_dataset)
        manifest_rows = [row for row in manifest_rows if row["primary_dataset"] in allowed]
    manifest_rows = sorted(manifest_rows, key=lambda row: (row["primary_dataset"], row["file_path"]))
    if args.max_files > 0:
        manifest_rows = manifest_rows[: args.max_files]
    seed_keys_by_pd = routed_seed_keys_by_primary_dataset(seed_rows)

    already_scanned: set[str] = set()
    all_matches: list[dict[str, object]] = []
    all_file_summaries: list[dict[str, object]] = []
    if args.resume and progress_jsonl.exists():
        with progress_jsonl.open() as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                item = json.loads(line)
                all_matches.extend(item.get("matches", []))
                summaries = item.get("file_summaries", [])
                all_file_summaries.extend(summaries)
                for summary in summaries:
                    already_scanned.add(str(summary["file_path"]))
    elif progress_jsonl.exists():
        progress_jsonl.unlink()

    remaining = [row for row in manifest_rows if row["file_path"] not in already_scanned]
    chunk_number = 0
    while remaining:
        unresolved_pds = unresolved_primary_datasets(seed_keys_by_pd, all_matches)
        if seed_keys_by_pd and not unresolved_pds:
            print("    all routed primary datasets resolved; stopping scan early", flush=True)
            break
        if unresolved_pds:
            remaining = [row for row in remaining if row["primary_dataset"] in unresolved_pds]
        if not remaining:
            break
        chunk = remaining[: args.chunk_size]
        remaining = remaining[args.chunk_size :]
        chunk_number += 1
        total_chunks = chunk_number + (len(remaining) + args.chunk_size - 1) // args.chunk_size
        print(f"[{chunk_number}/{total_chunks}] scanning {len(chunk)} ReForest files", flush=True)
        result = run_remote_chunk(chunk, seed_rows, args.timeout)
        all_matches.extend(result.get("matches", []))
        all_file_summaries.extend(result.get("file_summaries", []))
        with progress_jsonl.open("a") as handle:
            handle.write(json.dumps(result, sort_keys=True) + "\n")
        found_so_far = len({event_key(row) for row in all_matches})
        print(f"    exact seed events found so far: {found_so_far}/{len(seed_rows)}", flush=True)
        if found_so_far == len(seed_rows):
            print("    all seed events found; stopping scan early", flush=True)
            break

    # Preserve duplicate hits as rows, then classify them.
    hit_counts: dict[tuple[int, int, int], int] = {}
    for row in all_matches:
        key = event_key(row)
        hit_counts[key] = hit_counts.get(key, 0) + 1
    for row in all_matches:
        hits = hit_counts[event_key(row)]
        row["duplicate_status"] = "unique_exact_match" if hits == 1 else f"duplicate_exact_matches:{hits}"

    found_keys = set(hit_counts)
    for seed in seed_rows:
        key = event_key(seed)
        if key in found_keys:
            continue
        row = dict(seed)
        row.update(
            {
                "primary_dataset": "",
                "source_file": "",
                "xrootd_url": "",
                "track_tree": "PbPbTracks/trackTree",
                "track_entry": "",
                "dfinder_tree": "",
                "dfinder_same_entry_status": "",
                "dfinder_dsize": "",
                "matched_branch_names": "nRun,nLumi,nEv",
                "match_status": "not_found_in_scanned_reforest_files",
                "duplicate_status": "not_found",
            }
        )
        all_matches.append(row)

    event_fieldnames = [
        "run",
        "lumi",
        "event",
        "primary_dataset",
        "source_file",
        "xrootd_url",
        "track_tree",
        "track_entry",
        "dfinder_tree",
        "dfinder_same_entry_status",
        "dfinder_dsize",
        "matched_branch_names",
        "match_status",
        "duplicate_status",
        "source_entry",
        "lumi_lookup_status",
        "passes_figure_017_hf9p2",
        "passes_figure_018_hf15",
        "figure_017_candidate_count",
        "figure_018_candidate_count",
        "figure_017_candidate_indices",
        "figure_018_candidate_indices",
        "min_hfemax_plus",
        "max_hfemax_plus",
        "min_mass",
        "max_mass",
        "min_d0_pt",
        "max_d0_pt",
        "min_d0_y",
        "max_d0_y",
    ]
    file_fieldnames = [
        "primary_dataset",
        "file_path",
        "xrootd_url",
        "open_status",
        "track_tree_status",
        "dfinder_tree_status",
        "entries_scanned",
        "matches_found",
        "last_error",
    ]
    all_matches = sorted(all_matches, key=lambda row: (int(row["run"]), int(row["lumi"]), int(row["event"]), str(row["source_file"])))
    all_file_summaries = sorted(all_file_summaries, key=lambda row: (str(row["primary_dataset"]), str(row["file_path"])))
    write_csv(event_map_csv, all_matches, event_fieldnames)
    write_csv(file_summary_csv, all_file_summaries, file_fieldnames)

    exact_rows = [row for row in all_matches if row["match_status"] == "exact_run_lumi_event_found"]
    unique_exact = [row for row in exact_rows if row["duplicate_status"] == "unique_exact_match"]
    summary = {
        "accepted_scope_requested": (
            "Exact run-lumi-event file truth map in Vanderbilt primary ReForest files "
            "for Figure 017/018 real-data sidecar derivation."
        ),
        "source_seed": str(seed_csv.relative_to(WORKDIR)) if seed_csv.is_relative_to(WORKDIR) else str(seed_csv),
        "source_seed_sha256": sha256(seed_csv),
        "source_manifest": str(manifest_csv.relative_to(WORKDIR)) if manifest_csv.is_relative_to(WORKDIR) else str(manifest_csv),
        "source_manifest_sha256": sha256(manifest_csv),
        "derivation_command": "python3 scripts/find_fig17_18_events_in_reforest.py",
        "counts": {
            "seed_events": len(seed_rows),
            "manifest_files_after_filter": len(manifest_rows),
            "files_scanned": len(all_file_summaries),
            "files_opened": sum(1 for row in all_file_summaries if row["open_status"] == "opened"),
            "files_with_track_tree": sum(1 for row in all_file_summaries if row["track_tree_status"] == "present"),
            "exact_match_rows": len(exact_rows),
            "unique_seed_events_found": len(found_keys),
            "unique_exact_match_seed_events": len(unique_exact),
            "missing_seed_events": len(seed_rows) - len(found_keys),
            "duplicate_match_rows": sum(1 for row in exact_rows if row["duplicate_status"] != "unique_exact_match"),
        },
        "required_branch_names": {
            "event_identity": ["nRun", "nLumi", "nEv"],
            "track_tree": "PbPbTracks/trackTree",
            "dfinder_cross_check": ["RunNo", "LumiNo", "EvtNo"],
        },
        "outputs": {
            "event_file_map_csv": str(event_map_csv.relative_to(WORKDIR)) if event_map_csv.is_relative_to(WORKDIR) else str(event_map_csv),
            "file_summary_csv": str(file_summary_csv.relative_to(WORKDIR)) if file_summary_csv.is_relative_to(WORKDIR) else str(file_summary_csv),
            "progress_jsonl": str(progress_jsonl.relative_to(WORKDIR)) if progress_jsonl.is_relative_to(WORKDIR) else str(progress_jsonl),
            "summary_json": str(summary_json.relative_to(WORKDIR)) if summary_json.is_relative_to(WORKDIR) else str(summary_json),
        },
        "limitations": [
            "This is an event-file truth-map scan, not a charged-track histogram by itself.",
            "Plot-ready Figure 017/018 still requires data histograms, MC histograms, pThat stitching, D0 pT/y reweighting, normalization, and ratio uncertainties.",
            "If any seed event is missing or duplicated, the event-file truth map remains a blocker instead of an accepted input.",
        ],
    }
    with summary_json.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
