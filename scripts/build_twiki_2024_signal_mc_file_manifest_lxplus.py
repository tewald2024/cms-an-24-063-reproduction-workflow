#!/usr/bin/env python3
"""Build a full file manifest for final Twiki 2024 signal MC forests.

The validation audit proves the four forest directories are accessible.  This
script freezes the per-ROOT-file input list used by generated-D0 denominator
production.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
VALIDATION_CSV = DERIVED_DIR / "lxplus_validation" / "twiki_2024_official_mc_lxplus_validation.csv"
OUT_DIR = DERIVED_DIR / "twiki_2024_generated_d0_denominator"

OUT_CSV = OUT_DIR / "twiki_2024_official_signal_mc_forest_files.csv"
OUT_SUMMARY = OUT_DIR / "twiki_2024_official_signal_mc_forest_files_summary.json"

REMOTE_HOST = "tewaldjr@lxplus.cern.ch"
PROXY_PATH = "/afs/cern.ch/user/t/tewaldjr/codex_twiki_2024_mc_validate_20260620/x509up_u186702"

COLUMNS = [
    "global_file_index",
    "source_file_index",
    "source_id",
    "promptness",
    "photon_beam",
    "das_dataset",
    "forest_host",
    "forest_directory",
    "forest_file_path",
    "root_url",
    "forest_size_bytes",
    "validation_status",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def read_validation_rows() -> list[dict[str, str]]:
    with VALIDATION_CSV.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [
        row
        for row in rows
        if row.get("validation_status") == "validated_lxplus_voms_forest_access"
    ]


def remote_listing(host: str, directory: str, with_stat: bool) -> list[dict[str, str]]:
    command = (
        "python3 - <<'PY'\n"
        "import json, subprocess\n"
        f"host = {host!r}\n"
        f"directory = {directory!r}\n"
        f"with_stat = {with_stat!r}\n"
        "ls = subprocess.run(['xrdfs', host, 'ls', directory], text=True, capture_output=True, timeout=300)\n"
        "if ls.returncode != 0:\n"
        "    raise SystemExit((ls.stdout + ls.stderr).strip())\n"
        "paths = sorted(line.strip() for line in ls.stdout.splitlines() if line.strip().endswith('.root'))\n"
        "out = []\n"
        "for path in paths:\n"
        "    size = ''\n"
        "    if with_stat:\n"
        "        stat = subprocess.run(['xrdfs', host, 'stat', path], text=True, capture_output=True, timeout=120)\n"
        "    else:\n"
        "        stat = None\n"
        "    if stat is not None and stat.returncode == 0:\n"
        "        for line in stat.stdout.splitlines():\n"
        "            text = line.strip()\n"
        "            if text.startswith('Size:'):\n"
        "                size = text.split(':', 1)[1].strip()\n"
        "                break\n"
        "    out.append({'path': path, 'size': size})\n"
        "print(json.dumps(out, sort_keys=True))\n"
        "PY"
    )
    proc = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=20",
            REMOTE_HOST,
            f"export X509_USER_PROXY={PROXY_PATH}; source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; {command}",
        ],
        text=True,
        capture_output=True,
        timeout=900,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stdout + proc.stderr).strip())
    return json.loads(proc.stdout)


def write_csv(rows: list[dict[str, object]]) -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-stat", action="store_true", help="Also run xrdfs stat for each file size.")
    args = parser.parse_args()

    validation_rows = read_validation_rows()
    manifest_rows: list[dict[str, object]] = []
    global_index = 0
    source_counts: dict[str, int] = {}
    for row in validation_rows:
        listing = remote_listing(row["forest_host"], row["forest_directory"], args.with_stat)
        source_counts[row["source_id"]] = len(listing)
        for source_index, item in enumerate(listing):
            path = item["path"]
            manifest_rows.append(
                {
                    "global_file_index": global_index,
                    "source_file_index": source_index,
                    "source_id": row["source_id"],
                    "promptness": row["promptness"],
                    "photon_beam": row["photon_beam"],
                    "das_dataset": row["das_dataset"],
                    "forest_host": row["forest_host"],
                    "forest_directory": row["forest_directory"],
                    "forest_file_path": path,
                    "root_url": f"root://{row['forest_host']}//{path.lstrip('/')}",
                    "forest_size_bytes": item.get("size", ""),
                    "validation_status": row["validation_status"],
                }
            )
            global_index += 1
    write_csv(manifest_rows)
    summary = {
        "accepted_scope_requested": "Full file manifest for final Twiki 2024 forced-D0 signal-MC denominator production",
        "validation_csv": rel(VALIDATION_CSV),
        "validation_csv_sha256": sha256(VALIDATION_CSV),
        "manifest_csv": rel(OUT_CSV),
        "manifest_csv_sha256": sha256(OUT_CSV),
        "source_rows": len(validation_rows),
        "forest_root_files_total": len(manifest_rows),
        "source_file_counts": source_counts,
        "file_size_mode": "xrdfs_stat" if args.with_stat else "path_only",
        "promotion_status": "official_twiki_2024_signal_mc_file_manifest_for_denominator_production",
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
