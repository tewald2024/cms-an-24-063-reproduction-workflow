#!/usr/bin/env python3
"""Map Figure 017/018 seed events to per-HIForward D0 skim files."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"

SEED_CSV = OUT_DIR / "figure017_018_data_d0_event_seed_with_lumi.csv"
MAP_CSV = OUT_DIR / "figure017_018_seed_to_hi_forward_skim_map.csv"
FILE_SUMMARY_CSV = OUT_DIR / "figure017_018_seed_to_hi_forward_skim_file_summary.csv"
SUMMARY_JSON = OUT_DIR / "figure017_018_seed_to_hi_forward_skim_map_summary.json"
PROGRESS_JSONL = OUT_DIR / "figure017_018_seed_to_hi_forward_skim_map_progress.jsonl"

SKIM_URLS = {
    f"HIForward{i}": (
        "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
        f"Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward{i}_Drej-pasor_Trig-4.root"
    )
    for i in range(20)
}


REMOTE = r'''
import json
import ROOT
import traceback
import sys

payload = json.loads('PAYLOAD_PLACEHOLDER')
seeds = {(int(row["run"]), int(row["lumi"]), int(row["event"])): row for row in payload["seeds"]}
skim_urls = payload["skim_urls"]
selection = " || ".join(
    "(Run==%d && Lumi==%d && Event==%d)" % key
    for key in sorted(seeds)
)

matches = []
file_summaries = []

for primary_dataset in sorted(skim_urls, key=lambda item: int(item.replace("HIForward", ""))):
    url = skim_urls[primary_dataset]
    summary = {
        "primary_dataset": primary_dataset,
        "source_file": url,
        "open_status": "not_opened",
        "tree_status": "not_checked",
        "entries_scanned": 0,
        "matching_tree_rows": 0,
        "unique_seed_events_found": 0,
        "last_error": "",
    }
    try:
        f = ROOT.TFile.Open(url)
        if not f or f.IsZombie():
            summary["open_status"] = "open_failed"
            file_summaries.append(summary)
            continue
        summary["open_status"] = "opened"
        t = f.Get("Tree")
        if not t:
            summary["tree_status"] = "missing"
            f.Close()
            file_summaries.append(summary)
            continue
        summary["tree_status"] = "present"
        t.SetBranchStatus("*", 0)
        for branch_name in ["Run", "Lumi", "Event"]:
            t.SetBranchStatus(branch_name, 1)
        summary["entries_scanned"] = int(t.GetEntries())
        t.SetEstimate(max(100000, int(t.GetEntries())))
        n_selected = int(t.Draw("Entry$:Run:Lumi:Event", selection, "goff")) if selection else 0
        summary["matching_tree_rows"] = n_selected
        seen = set()
        for i in range(n_selected):
            entry = int(t.GetV1()[i])
            run = int(t.GetV2()[i])
            lumi = int(t.GetV3()[i])
            event = int(t.GetV4()[i])
            key = (run, lumi, event)
            if key not in seeds:
                continue
            seen.add(key)
            row = dict(seeds[key])
            row.update({
                "primary_dataset": primary_dataset,
                "source_file": url,
                "tree": "Tree",
                "source_entry": entry,
                "matched_branch_names": "Run,Lumi,Event",
                "match_status": "exact_run_lumi_event_found_in_per_pd_skim",
            })
            matches.append(row)
        summary["unique_seed_events_found"] = len(seen)
        f.Close()
    except Exception as exc:
        summary["open_status"] = "error"
        summary["last_error"] = str(exc)
        traceback.print_exc(file=sys.stderr)
    file_summaries.append(summary)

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


def run_remote(seeds: list[dict[str, str]]) -> dict[str, object]:
    payload = {"seeds": seeds, "skim_urls": SKIM_URLS}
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
        timeout=3600,
        cwd=str(WORKDIR),
    )
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError((proc.stdout[-2000:] + proc.stderr[-4000:]).strip())
    result = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    result["remote_returncode"] = proc.returncode
    result["remote_stderr_tail"] = proc.stderr.strip().splitlines()[-20:]
    if proc.returncode != 0:
        raise RuntimeError(json.dumps(result, indent=2, sort_keys=True))
    return result


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    seeds = read_csv(SEED_CSV)
    if PROGRESS_JSONL.exists():
        PROGRESS_JSONL.unlink()
    result = run_remote(seeds)
    with PROGRESS_JSONL.open("w") as handle:
        handle.write(json.dumps(result, sort_keys=True) + "\n")

    matches = result["matches"]
    hit_counts: dict[tuple[int, int, int], int] = {}
    pd_counts: dict[tuple[int, int, int], set[str]] = {}
    for row in matches:
        key = event_key(row)
        hit_counts[key] = hit_counts.get(key, 0) + 1
        pd_counts.setdefault(key, set()).add(str(row["primary_dataset"]))
    for row in matches:
        key = event_key(row)
        row["duplicate_status"] = (
            "unique_primary_dataset_match"
            if len(pd_counts[key]) == 1
            else "multiple_primary_dataset_matches:%s" % ";".join(sorted(pd_counts[key]))
        )
        row["matching_tree_rows_for_seed"] = hit_counts[key]

    matched_keys = set(hit_counts)
    for seed in seeds:
        key = event_key(seed)
        if key in matched_keys:
            continue
        row = dict(seed)
        row.update(
            {
                "primary_dataset": "",
                "source_file": "",
                "tree": "Tree",
                "source_entry": "",
                "matched_branch_names": "Run,Lumi,Event",
                "match_status": "not_found_in_per_pd_skims",
                "duplicate_status": "not_found",
                "matching_tree_rows_for_seed": 0,
            }
        )
        matches.append(row)

    event_fieldnames = [
        "run",
        "lumi",
        "event",
        "primary_dataset",
        "source_file",
        "tree",
        "source_entry",
        "matched_branch_names",
        "match_status",
        "duplicate_status",
        "matching_tree_rows_for_seed",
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
        "source_file",
        "open_status",
        "tree_status",
        "entries_scanned",
        "matching_tree_rows",
        "unique_seed_events_found",
        "last_error",
    ]
    matches = sorted(matches, key=lambda row: (int(row["run"]), int(row["lumi"]), int(row["event"]), str(row["primary_dataset"])))
    file_summaries = sorted(result["file_summaries"], key=lambda row: int(row["primary_dataset"].replace("HIForward", "")))
    write_csv(MAP_CSV, matches, event_fieldnames)
    write_csv(FILE_SUMMARY_CSV, file_summaries, file_fieldnames)

    unique_pd = {
        key: next(iter(pds))
        for key, pds in pd_counts.items()
        if len(pds) == 1
    }
    pd_summary: dict[str, int] = {}
    for pd in unique_pd.values():
        pd_summary[pd] = pd_summary.get(pd, 0) + 1
    summary = {
        "accepted_scope_requested": (
            "Routing map from Figure 017/018 seed events to exact per-HIForward D0 skim "
            "primary datasets; used only to target primary ReForest event scans."
        ),
        "source_seed": str(SEED_CSV.relative_to(WORKDIR)),
        "source_seed_sha256": sha256(SEED_CSV),
        "skim_url_pattern": (
            "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
            "Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward{0..19}_Drej-pasor_Trig-4.root"
        ),
        "counts": {
            "seed_events": len(seeds),
            "per_pd_skim_files_requested": len(SKIM_URLS),
            "per_pd_skim_files_opened": sum(1 for row in file_summaries if row["open_status"] == "opened"),
            "per_pd_skim_files_with_tree": sum(1 for row in file_summaries if row["tree_status"] == "present"),
            "match_rows": sum(1 for row in matches if row["match_status"] == "exact_run_lumi_event_found_in_per_pd_skim"),
            "unique_seed_events_mapped_to_one_primary_dataset": len(unique_pd),
            "seed_events_not_found": len(seeds) - len(matched_keys),
            "seed_events_with_multiple_primary_datasets": sum(1 for pds in pd_counts.values() if len(pds) > 1),
            "unique_seed_events_by_primary_dataset": pd_summary,
        },
        "outputs": {
            "map_csv": str(MAP_CSV.relative_to(WORKDIR)),
            "file_summary_csv": str(FILE_SUMMARY_CSV.relative_to(WORKDIR)),
            "progress_jsonl": str(PROGRESS_JSONL.relative_to(WORKDIR)),
            "summary_json": str(SUMMARY_JSON.relative_to(WORKDIR)),
        },
        "limitations": [
            "This is a routing map only; it is not a charged-track histogram.",
            "Per-PD skims are reduced D0 skim files, not the primary Vanderbilt ReForest track source.",
            "The accepted ReForest event-file truth map still requires exact matching in PbPbTracks/trackTree source files.",
        ],
    }
    with SUMMARY_JSON.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
