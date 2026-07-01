#!/usr/bin/env python3
"""Build a Vanderbilt primary ReForest file manifest for Figures 017/018."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"

CSV_OUT = OUT_DIR / "figure017_018_primary_reforest_file_manifest.csv"
JSON_OUT = OUT_DIR / "figure017_018_primary_reforest_file_manifest_summary.json"

SERVER = "xrootd-vanderbilt.sites.opensciencegrid.org"
BASE = "/store/user/jdlang/Run3_PbPbUPC/Forest_2023_Jan2024ReReco_2025Reforest"
TIMESTAMPS = {
    "HIForward0": "260212_170406",
    "HIForward1": "260212_222917",
    "HIForward2": "260212_222948",
    "HIForward3": "260212_223021",
    "HIForward4": "260213_014237",
    "HIForward5": "260213_014922",
    "HIForward6": "260213_014951",
    "HIForward7": "260213_015019",
    "HIForward8": "260213_052504",
    "HIForward9": "260213_052532",
    "HIForward10": "260213_052645",
    "HIForward11": "260213_052909",
    "HIForward12": "260213_161418",
    "HIForward13": "260213_161513",
    "HIForward14": "260213_163821",
    "HIForward15": "260213_163904",
    "HIForward16": "260213_193217",
    "HIForward17": "260213_193432",
    "HIForward18": "260213_222303",
    "HIForward19": "260213_222333",
}


REMOTE = r'''
import json
import subprocess

server = "SERVER_PLACEHOLDER"
base = "BASE_PLACEHOLDER"
timestamps = json.loads('TIMESTAMPS_PLACEHOLDER')

def xrdfs_ls(path):
    proc = subprocess.run(
        ["xrdfs", server, "ls", path],
        text=True,
        capture_output=True,
        timeout=120,
    )
    return proc.returncode, proc.stdout.strip().splitlines(), proc.stderr.strip()

rows = []
for primary_dataset, timestamp in sorted(timestamps.items(), key=lambda item: int(item[0].replace("HIForward", ""))):
    crab_dir = "%s/%s/crab_2023PbPbUPC_Jan2024ReReco_20260212Forest_%s/%s" % (
        base,
        primary_dataset,
        primary_dataset,
        timestamp,
    )
    rc, subdirs, stderr = xrdfs_ls(crab_dir)
    if rc != 0:
        rows.append({
            "primary_dataset": primary_dataset,
            "timestamp": timestamp,
            "crab_dir": crab_dir,
            "subdir": "",
            "file_path": "",
            "xrootd_url": "",
            "listing_status": "timestamp_dir_listing_failed",
            "listing_returncode": rc,
            "listing_stderr": stderr,
        })
        continue
    root_files = []
    subdirs = [path for path in subdirs if path]
    if any(path.endswith(".root") for path in subdirs):
        root_files = [path for path in subdirs if path.endswith(".root")]
        subdirs_to_record = [crab_dir]
    else:
        subdirs_to_record = subdirs
        for subdir in subdirs:
            rc2, files, stderr2 = xrdfs_ls(subdir)
            if rc2 != 0:
                rows.append({
                    "primary_dataset": primary_dataset,
                    "timestamp": timestamp,
                    "crab_dir": crab_dir,
                    "subdir": subdir,
                    "file_path": "",
                    "xrootd_url": "",
                    "listing_status": "file_dir_listing_failed",
                    "listing_returncode": rc2,
                    "listing_stderr": stderr2,
                })
                continue
            root_files.extend([path for path in files if path.endswith(".root")])
    for path in sorted(root_files):
        rows.append({
            "primary_dataset": primary_dataset,
            "timestamp": timestamp,
            "crab_dir": crab_dir,
            "subdir": "/".join(path.split("/")[:-1]),
            "file_path": path,
            "xrootd_url": "root://%s//%s" % (server, path.lstrip("/")),
            "listing_status": "listed",
            "listing_returncode": 0,
            "listing_stderr": "",
        })
    if not root_files and rc == 0:
        rows.append({
            "primary_dataset": primary_dataset,
            "timestamp": timestamp,
            "crab_dir": crab_dir,
            "subdir": ",".join(subdirs_to_record),
            "file_path": "",
            "xrootd_url": "",
            "listing_status": "no_root_files_listed",
            "listing_returncode": 0,
            "listing_stderr": "",
        })

print("JSON_RESULT_START")
print(json.dumps(rows, indent=2, sort_keys=True))
print("JSON_RESULT_END")
'''


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run_remote_listing() -> list[dict[str, object]]:
    remote = (
        REMOTE.replace("SERVER_PLACEHOLDER", SERVER)
        .replace("BASE_PLACEHOLDER", BASE)
        .replace("TIMESTAMPS_PLACEHOLDER", json.dumps(TIMESTAMPS, sort_keys=True))
    )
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
        timeout=900,
        cwd=str(WORKDIR),
    )
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError((proc.stdout[-2000:] + proc.stderr[-2000:]).strip())
    rows = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-4000:])
    return rows


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = run_remote_listing()
    fieldnames = [
        "primary_dataset",
        "timestamp",
        "crab_dir",
        "subdir",
        "file_path",
        "xrootd_url",
        "listing_status",
        "listing_returncode",
        "listing_stderr",
    ]
    with CSV_OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    counts_by_pd: dict[str, int] = {}
    listing_status_counts: dict[str, int] = {}
    for row in rows:
        status = str(row["listing_status"])
        listing_status_counts[status] = listing_status_counts.get(status, 0) + 1
        if status == "listed":
            pd = str(row["primary_dataset"])
            counts_by_pd[pd] = counts_by_pd.get(pd, 0) + 1

    summary = {
        "accepted_scope_requested": (
            "Primary Vanderbilt ReForest file manifest for exact-event scanning of "
            "Figure 017/018 real-data seed events."
        ),
        "source_inventory": "master_agent/TWIKI_DATASET_INVENTORY.md",
        "xrootd_server": SERVER,
        "base_directory": BASE,
        "primary_dataset_timestamps": TIMESTAMPS,
        "counts": {
            "primary_datasets_requested": len(TIMESTAMPS),
            "manifest_rows": len(rows),
            "listed_root_files": sum(1 for row in rows if row["listing_status"] == "listed"),
            "primary_datasets_with_listed_files": len(counts_by_pd),
            "listing_status_counts": listing_status_counts,
            "listed_files_by_primary_dataset": counts_by_pd,
        },
        "outputs": {
            "manifest_csv": str(CSV_OUT.relative_to(WORKDIR)),
            "summary_json": str(JSON_OUT.relative_to(WORKDIR)),
        },
        "limitations": [
            "This manifest lists files only; it is not an event-file truth map.",
            "Files are not opened or counted by this manifest step.",
            "Exact run-lumi-event matching and track histogram filling remain separate reviewer-gated steps.",
        ],
    }
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps({**summary["counts"], "manifest_sha256": sha256(CSV_OUT)}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
