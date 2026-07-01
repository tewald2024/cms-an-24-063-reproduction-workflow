#!/usr/bin/env python3
"""Build an exhaustive HIForward0-19 MINIAOD run-lumi candidate map.

The original preflight map queried HIForward0 first and stopped when a run-lumi
file was found there. This script queries every HIForward primary dataset for
each selected Figure 017/018 seed lumi, preserving the distinction between
run-lumi candidate files and exact event-file truth.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"

SEED = OUT_DIR / "figure017_018_data_d0_event_seed_with_lumi.csv"
CSV_OUT = OUT_DIR / "figure017_018_data_miniaod_file_map_exhaustive.csv"
JSON_OUT = OUT_DIR / "figure017_018_data_miniaod_file_map_exhaustive_summary.json"

DATASETS = [f"/HIForward{i}/HIRun2023A-16Jan2024-v1/MINIAOD" for i in range(20)]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def remote_das_lookup(seed_rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], list[str]]:
    seeds = [
        {
            "run": int(row["run"]),
            "lumi": int(row["lumi"]),
            "event": int(row["event"]),
            "passes_figure_017_hf9p2": int(row["passes_figure_017_hf9p2"]),
            "passes_figure_018_hf15": int(row["passes_figure_018_hf15"]),
        }
        for row in seed_rows
    ]
    remote_script = f'''
import csv
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

seeds = json.loads({json.dumps(seeds)!r})
datasets = json.loads({json.dumps(DATASETS)!r})

def query_one(seed, dataset):
    run = seed["run"]
    lumi = seed["lumi"]
    proc = subprocess.run(
        [
            "dasgoclient",
            "--query=file dataset=%s run=%s lumi=%s" % (dataset, run, lumi),
            "--limit=0",
        ],
        text=True,
        capture_output=True,
        timeout=90,
    )
    files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    rows = []
    if files:
        for path in files:
            rows.append({{
                "run": run,
                "lumi": lumi,
                "event": seed["event"],
                "passes_figure_017_hf9p2": seed["passes_figure_017_hf9p2"],
                "passes_figure_018_hf15": seed["passes_figure_018_hf15"],
                "dataset": dataset,
                "file": path,
                "query_status": "file_for_run_lumi_found",
                "query_returncode": proc.returncode,
                "query_stderr": proc.stderr.strip(),
            }})
    return rows, {{
        "run": run,
        "lumi": lumi,
        "event": seed["event"],
        "dataset": dataset,
        "returncode": proc.returncode,
        "files": len(files),
        "stderr": proc.stderr.strip(),
    }}

all_rows = []
status_rows = []
with ThreadPoolExecutor(max_workers=16) as pool:
    futures = [pool.submit(query_one, seed, dataset) for seed in seeds for dataset in datasets]
    for future in as_completed(futures):
        rows, status = future.result()
        all_rows.extend(rows)
        status_rows.append(status)

fieldnames = [
    "run",
    "lumi",
    "event",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "dataset",
    "file",
    "query_status",
    "query_returncode",
    "query_stderr",
]
all_rows.sort(key=lambda row: (int(row["run"]), int(row["lumi"]), int(row["event"]), row["dataset"], row["file"]))
print("CSV_RESULT_START")
writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames)
writer.writeheader()
writer.writerows(all_rows)
print("CSV_RESULT_END")
print("STATUS_RESULT_START")
print(json.dumps(status_rows, sort_keys=True))
print("STATUS_RESULT_END")
print("queried_seed_dataset_pairs=%d" % len(status_rows), file=sys.stderr)
'''
    command = [
        "ssh",
        "-o",
        "GSSAPIAuthentication=yes",
        "-o",
        "GSSAPIDelegateCredentials=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=20",
        "tewaldjr@lxplus930.cern.ch",
        "mkdir -p /tmp/tewaldjr_das_home; source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; HOME=/tmp/tewaldjr_das_home python3 -",
    ]
    proc = subprocess.run(
        command,
        input=remote_script,
        text=True,
        capture_output=True,
        timeout=3600,
        cwd=str(WORKDIR),
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "remote DAS lookup failed with exit code %s\nSTDOUT:\n%s\nSTDERR:\n%s"
            % (proc.returncode, proc.stdout[-4000:], proc.stderr[-4000:])
        )
    csv_start = proc.stdout.find("CSV_RESULT_START")
    csv_end = proc.stdout.find("CSV_RESULT_END")
    status_start = proc.stdout.find("STATUS_RESULT_START")
    status_end = proc.stdout.find("STATUS_RESULT_END")
    if min(csv_start, csv_end, status_start, status_end) < 0 or csv_end <= csv_start or status_end <= status_start:
        raise RuntimeError("remote DAS lookup markers not found\nSTDOUT tail:\n%s" % proc.stdout[-4000:])
    csv_text = proc.stdout[csv_start + len("CSV_RESULT_START") : csv_end].strip()
    status_text = proc.stdout[status_start + len("STATUS_RESULT_START") : status_end].strip()
    rows = list(csv.DictReader(csv_text.splitlines()))
    status_rows = json.loads(status_text)
    remote_stderr = proc.stderr.strip().splitlines()
    return rows, status_rows + [{"remote_stderr_line": line} for line in remote_stderr]


def main() -> None:
    seed_rows = read_csv(SEED)
    file_rows, status_rows = remote_das_lookup(seed_rows)
    fieldnames = [
        "run",
        "lumi",
        "event",
        "passes_figure_017_hf9p2",
        "passes_figure_018_hf15",
        "dataset",
        "file",
        "query_status",
        "query_returncode",
        "query_stderr",
    ]
    with CSV_OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(file_rows)

    seed_keys = {(row["run"], row["lumi"], row["event"]) for row in seed_rows}
    found_seed_keys = {
        (row["run"], row["lumi"], row["event"])
        for row in file_rows
        if row["query_status"] == "file_for_run_lumi_found"
    }
    unique_files = sorted({row["file"] for row in file_rows if row["file"]})
    datasets = sorted({row["dataset"] for row in file_rows if row["dataset"]})
    dataset_counts = {
        dataset: sum(1 for row in file_rows if row["dataset"] == dataset)
        for dataset in datasets
    }
    summary = {
        "accepted_scope_requested": (
            "Exhaustive DAS run-lumi to HIForward0-19 MINIAOD candidate file map for "
            "Figure 017/018 exact-event packed-candidate extraction; still not event-file truth"
        ),
        "source_seed": str(SEED.relative_to(WORKDIR)),
        "source_seed_sha256": sha256(SEED),
        "query_strategy": {
            "datasets": DATASETS,
            "das_query_template": "file dataset=<dataset> run=<run> lumi=<lumi>",
            "selection_rule": "query every HIForward primary dataset for every selected seed lumi",
        },
        "counts": {
            "seed_rows": len(seed_rows),
            "seed_dataset_queries": len(seed_rows) * len(DATASETS),
            "output_rows": len(file_rows),
            "seed_rows_with_at_least_one_file_for_run_lumi": len(found_seed_keys),
            "seed_rows_without_file_for_run_lumi": len(seed_keys - found_seed_keys),
            "unique_miniaod_files": len(unique_files),
            "datasets_with_matches": len(datasets),
        },
        "datasets_with_matches": datasets,
        "dataset_output_rows": dataset_counts,
        "unique_miniaod_files": unique_files,
        "query_status_rows": status_rows,
        "outputs": {
            "csv": str(CSV_OUT.relative_to(WORKDIR)),
        },
        "limitations": [
            "DAS file map is by run/lumi only; exact event presence still needs FWLite verification",
            "multiple HIForward primary datasets can contain the same run/lumi",
            "no charged-hadron pT/eta spectra are filled by this map",
            "no MC sample, pThat stitching, D0 pT/y reweighting, normalization, or ratio uncertainty is included",
            "not a plot-ready Figure 017 or Figure 018 input",
        ],
    }
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    summary["outputs"]["json"] = str(JSON_OUT.relative_to(WORKDIR))
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
