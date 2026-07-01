#!/usr/bin/env python3
"""Validate Twiki 2024 Official MC paths from an lxplus/VOMS session.

The script intentionally checks source accessibility and file inventory only.
It does not run the physics denominator or numerator loops.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import socket
import subprocess
import time
from pathlib import Path


FORCED_ROLE = "forced_d0_signal_mc"

COLUMNS = [
    "source_id",
    "promptness",
    "photon_beam",
    "das_dataset",
    "forest_host",
    "forest_directory",
    "forest_list_status",
    "forest_root_file_count",
    "forest_first_root_file",
    "forest_first_stat_status",
    "forest_first_size_bytes",
    "skim_path",
    "skim_resolved_path",
    "skim_stat_status",
    "skim_size_bytes",
    "validation_status",
    "blocking_gap",
]


def run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)


def parse_xroot_url(url: str) -> tuple[str, str]:
    match = re.match(r"^root://([^/]+)/+(.+)$", url.strip())
    if not match:
        raise ValueError(f"Not a root:// URL: {url}")
    return match.group(1), "/" + match.group(2)


def parse_stat_size(stdout: str) -> str:
    for line in stdout.splitlines():
        if line.strip().startswith("Size:"):
            return line.split(":", 1)[1].strip()
    return ""


def stat_eos_path(path: str) -> tuple[str, str, str]:
    stat = run(["xrdfs", "eoscms.cern.ch", "stat", path])
    if stat.returncode == 0:
        return path, "ok", parse_stat_size(stat.stdout)

    direct_error = f"failed_rc_{stat.returncode}: {stat.stderr.strip()[:220]}"
    parent = str(Path(path).parent)
    basename = Path(path).name
    listing = run(["xrdfs", "eoscms.cern.ch", "ls", parent], timeout=60)
    if listing.returncode != 0:
        return "", direct_error, ""

    for candidate_dir in listing.stdout.splitlines():
        candidate_dir = candidate_dir.strip()
        if not candidate_dir:
            continue
        candidate = f"{candidate_dir.rstrip('/')}/{basename}"
        candidate_stat = run(["xrdfs", "eoscms.cern.ch", "stat", candidate])
        if candidate_stat.returncode == 0:
            return candidate, "ok_resolved_one_level_below_listed_parent", parse_stat_size(candidate_stat.stdout)

    return "", direct_error, ""


def source_id(row: dict[str, str]) -> str:
    return f"{row['promptness']}_{row['photon_beam']}_pThat{row['pthat_min_GeV']}"


def check_row(row: dict[str, str]) -> dict[str, str]:
    host, forest_dir = parse_xroot_url(row["forest_path"])
    listing = run(["xrdfs", host, "ls", forest_dir])
    root_files: list[str] = []
    forest_list_status = "ok"
    if listing.returncode != 0:
        forest_list_status = f"failed_rc_{listing.returncode}: {listing.stderr.strip()[:220]}"
    else:
        root_files = sorted(line.strip() for line in listing.stdout.splitlines() if line.strip().endswith(".root"))

    first_root = root_files[0] if root_files else ""
    first_stat_status = "not_checked_no_root_files"
    first_size = ""
    if first_root:
        stat = run(["xrdfs", host, "stat", first_root])
        if stat.returncode == 0:
            first_stat_status = "ok"
            first_size = parse_stat_size(stat.stdout)
        else:
            first_stat_status = f"failed_rc_{stat.returncode}: {stat.stderr.strip()[:220]}"

    skim_path = row.get("skim_path", "").strip()
    skim_resolved_path = ""
    skim_stat_status = "not_listed_on_twiki"
    skim_size = ""
    if skim_path and "not listed" not in skim_path.lower():
        skim_resolved_path, skim_stat_status, skim_size = stat_eos_path(skim_path)

    validation_ok = forest_list_status == "ok" and bool(root_files) and first_stat_status == "ok"

    if validation_ok:
        validation_status = "validated_lxplus_voms_forest_access"
        blocking_gap = "none_for_forest_source_access; physics denominator and numerator production still required"
    else:
        validation_status = "blocked_source_access_validation"
        blocking_gap = "forest source access or stat check failed; inspect forest status fields"

    return {
        "source_id": source_id(row),
        "promptness": row["promptness"],
        "photon_beam": row["photon_beam"],
        "das_dataset": row["das_dataset"],
        "forest_host": host,
        "forest_directory": forest_dir,
        "forest_list_status": forest_list_status,
        "forest_root_file_count": str(len(root_files)),
        "forest_first_root_file": first_root,
        "forest_first_stat_status": first_stat_status,
        "forest_first_size_bytes": first_size,
        "skim_path": skim_path,
        "skim_resolved_path": skim_resolved_path,
        "skim_stat_status": skim_stat_status,
        "skim_size_bytes": skim_size,
        "validation_status": validation_status,
        "blocking_gap": blocking_gap,
    }


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [row for row in rows if row.get("source_role") == FORCED_ROLE]


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out-csv", required=True, type=Path)
    parser.add_argument("--out-json", required=True, type=Path)
    args = parser.parse_args()

    start = int(time.time())
    manifest_rows = read_manifest(args.manifest)
    rows = [check_row(row) for row in manifest_rows]
    write_csv(args.out_csv, rows)

    proxy_time = run(["voms-proxy-info", "-timeleft"], timeout=30)
    proxy_path = run(["voms-proxy-info", "-path"], timeout=30)
    validated = [row for row in rows if row["validation_status"] == "validated_lxplus_voms_forest_access"]
    summary = {
        "accepted_scope_requested": "lxplus/VOMS validation of final Twiki 2024 forced-D0 MC source paths; not denominator or numerator production",
        "hostname": socket.gethostname(),
        "unix_time_start": start,
        "unix_time_end": int(time.time()),
        "source_rows": len(rows),
        "validated_source_rows": len(validated),
        "blocked_source_rows": len(rows) - len(validated),
        "forest_root_files_total": sum(int(row["forest_root_file_count"]) for row in rows),
        "rows_with_listed_skim": sum(row["skim_stat_status"] != "not_listed_on_twiki" for row in rows),
        "rows_with_valid_skim": sum(row["skim_stat_status"].startswith("ok") for row in rows),
        "voms_proxy_timeleft_seconds": proxy_time.stdout.strip() if proxy_time.returncode == 0 else "",
        "voms_proxy_path": proxy_path.stdout.strip() if proxy_path.returncode == 0 else "",
        "audit_csv": str(args.out_csv),
        "validation_status": (
            "all_final_twiki_forced_d0_sources_accessible"
            if len(validated) == len(rows)
            else "some_final_twiki_forced_d0_sources_blocked"
        ),
        "remaining_physics_work": [
            "run generated-D0 denominator production over validated forest files",
            "run selected-event and selected-candidate numerator production",
            "derive D0 pT/y and nTrack reweighting closure and uncertainties",
            "promote final event-efficiency and D0-efficiency maps with source hashes",
        ],
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
