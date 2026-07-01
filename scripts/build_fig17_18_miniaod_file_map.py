#!/usr/bin/env python3
"""Map Figure 017/018 data seed events to candidate HIForward MINIAOD files via DAS."""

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
CSV_OUT = OUT_DIR / "figure017_018_data_miniaod_file_map.csv"
JSON_OUT = OUT_DIR / "figure017_018_data_miniaod_file_map_summary.json"

DATASETS = [f"/HIForward{i}/HIRun2023A-16Jan2024-v1/MINIAOD" for i in range(20)]
PRIMARY_DATASET_FIRST = "/HIForward0/HIRun2023A-16Jan2024-v1/MINIAOD"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_seed_rows() -> list[dict[str, str]]:
    with SEED.open(newline="") as handle:
        return list(csv.DictReader(handle))


def remote_das_lookup(seed_rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], str]:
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

seeds = json.loads({json.dumps(seeds)!r})
datasets = json.loads({json.dumps(DATASETS)!r})
primary_dataset_first = {PRIMARY_DATASET_FIRST!r}

def query(dataset, run, lumi):
    proc = subprocess.run(
        [
            "dasgoclient",
            "--query=file dataset=%s run=%s lumi=%s" % (dataset, run, lumi),
            "--limit=0",
        ],
        text=True,
        capture_output=True,
        timeout=60,
    )
    files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return proc.returncode, files, proc.stderr.strip()

writer = csv.DictWriter(
    sys.stdout,
    fieldnames=[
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
    ],
)
print("CSV_RESULT_START")
writer.writeheader()
for seed in seeds:
    run = seed["run"]
    lumi = seed["lumi"]
    queried = []
    found = []

    first_code, first_files, first_stderr = query(primary_dataset_first, run, lumi)
    queried.append((primary_dataset_first, first_code, first_stderr))
    if first_files:
        found.extend((primary_dataset_first, path, first_code, first_stderr) for path in first_files)
    else:
        for dataset in datasets:
            if dataset == primary_dataset_first:
                continue
            code, files, stderr = query(dataset, run, lumi)
            queried.append((dataset, code, stderr))
            found.extend((dataset, path, code, stderr) for path in files)

    if found:
        for dataset, path, code, stderr in found:
            writer.writerow({{
                "run": run,
                "lumi": lumi,
                "event": seed["event"],
                "passes_figure_017_hf9p2": seed["passes_figure_017_hf9p2"],
                "passes_figure_018_hf15": seed["passes_figure_018_hf15"],
                "dataset": dataset,
                "file": path,
                "query_status": "file_for_run_lumi_found",
                "query_returncode": code,
                "query_stderr": stderr,
            }})
    else:
        writer.writerow({{
            "run": run,
            "lumi": lumi,
            "event": seed["event"],
            "passes_figure_017_hf9p2": seed["passes_figure_017_hf9p2"],
            "passes_figure_018_hf15": seed["passes_figure_018_hf15"],
            "dataset": "",
            "file": "",
            "query_status": "no_file_for_run_lumi_found",
            "query_returncode": ";".join("%s:%s" % (item[0], item[1]) for item in queried),
            "query_stderr": " | ".join("%s: %s" % (item[0], item[2]) for item in queried if item[2]),
        }})
print("CSV_RESULT_END")
print("queried_seed_rows=%d" % len(seeds), file=sys.stderr)
'''
    command = [
        "ssh",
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
    start = proc.stdout.find("CSV_RESULT_START")
    end = proc.stdout.find("CSV_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("remote DAS lookup markers not found\nSTDOUT tail:\n%s" % proc.stdout[-4000:])
    csv_text = proc.stdout[start + len("CSV_RESULT_START") : end].strip()
    rows = list(csv.DictReader(csv_text.splitlines()))
    return rows, proc.stderr


def main() -> None:
    seed_rows = load_seed_rows()
    file_rows, remote_stderr = remote_das_lookup(seed_rows)
    with CSV_OUT.open("w", newline="") as handle:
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
    summary = {
        "accepted_scope_requested": "DAS run-lumi to HIForward MINIAOD candidate file map for Figure 017/018 data-side packed-candidate extraction preflight only",
        "source_seed": str(SEED.relative_to(WORKDIR)),
        "source_seed_sha256": sha256(SEED),
        "query_strategy": {
            "primary_dataset_queried_first": PRIMARY_DATASET_FIRST,
            "fallback_datasets": DATASETS,
            "das_query_template": "file dataset=<dataset> run=<run> lumi=<lumi>",
        },
        "counts": {
            "seed_rows": len(seed_rows),
            "output_rows": len(file_rows),
            "seed_rows_with_at_least_one_file_for_run_lumi": len(found_seed_keys),
            "seed_rows_without_file_for_run_lumi": len(seed_keys - found_seed_keys),
            "unique_miniaod_files": len(unique_files),
            "datasets_with_matches": len(datasets),
        },
        "datasets_with_matches": datasets,
        "unique_miniaod_files": unique_files,
        "remote_stderr": remote_stderr.strip().splitlines(),
        "outputs": {
            "csv": str(CSV_OUT.relative_to(WORKDIR)),
        },
        "limitations": [
            "DAS file map is by run/lumi only; event presence inside each MINIAOD file still needs FWLite verification",
            "no packed-candidate loop has been run",
            "no charged-hadron pT/eta spectra are filled",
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
