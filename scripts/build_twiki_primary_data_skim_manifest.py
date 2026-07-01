#!/usr/bin/env python3
"""Freeze the official Twiki primary HIForward D0 skim manifest.

The analysis note currently promotes the merged `isL1ZDCOr_microt` convenience
skim for strict reproducibility.  This script freezes the full per-HIForward
skim family listed in the local Twiki inventory so raw-yield statistics can be
checked against the AN-scale input.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-15" / "per_file_job_manifest.csv"
DEFAULT_OUT_DIR = WORKDIR / "output" / "analysis_note"
DEFAULT_TXT = "twiki_primary_data_skim_manifest.txt"
DEFAULT_CSV = "twiki_primary_data_skim_manifest.csv"
DEFAULT_JSON = "twiki_primary_data_skim_manifest_summary.json"

PRIMARY_PATTERN = (
    "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
    "Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_"
    "HIForward{index}_Drej-pasor_Trig-4.root"
)

CSV_COLUMNS = [
    "member_index",
    "job_id",
    "root_url",
    "source_family",
    "source_manifest_status",
    "source_manifest_command",
    "source_manifest_input_entries",
    "manifest_policy",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def hi_forward_index(row: dict[str, str]) -> int:
    haystack = " ".join([row.get("job_id", ""), row.get("output_path", "")])
    match = re.search(r"HIForward(\d+)", haystack, flags=re.IGNORECASE)
    if not match:
        raise ValueError(f"Could not infer HIForward index from row: {row}")
    return int(match.group(1))


def source_rows(source: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in read_csv(source):
        if row.get("source_family") != "existing_primary_data_d0_skims":
            continue
        if not row.get("job_id", "").startswith("data_hiForward"):
            continue
        root_url = row.get("output_path", "").strip()
        if not root_url.endswith("_Drej-pasor_Trig-4.root"):
            continue
        rows.append(
            {
                "member_index": hi_forward_index(row),
                "job_id": row.get("job_id", ""),
                "root_url": root_url,
                "source_family": row.get("source_family", ""),
                "source_manifest_status": row.get("status", ""),
                "source_manifest_command": row.get("command", ""),
                "source_manifest_input_entries": row.get("input_entries", ""),
                "manifest_policy": "accepted_official_twiki_primary_data_d0_skim",
            }
        )
    return sorted(rows, key=lambda item: int(item["member_index"]))


def fallback_rows() -> list[dict[str, Any]]:
    return [
        {
            "member_index": index,
            "job_id": f"data_hiForward{index}_twiki_primary_pattern",
            "root_url": PRIMARY_PATTERN.format(index=index),
            "source_family": "existing_primary_data_d0_skims",
            "source_manifest_status": "generated_from_official_twiki_pattern",
            "source_manifest_command": "",
            "source_manifest_input_entries": "",
            "manifest_policy": "accepted_official_twiki_primary_data_d0_skim",
        }
        for index in range(20)
    ]


def validate(rows: list[dict[str, Any]]) -> None:
    indices = [int(row["member_index"]) for row in rows]
    expected = list(range(20))
    if indices != expected:
        raise ValueError(f"Expected HIForward indices {expected}, found {indices}")
    urls = [row["root_url"] for row in rows]
    if len(set(urls)) != len(urls):
        raise ValueError("Duplicate ROOT URLs in Twiki primary skim manifest")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_txt(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(str(row["root_url"]) for row in rows) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--allow-pattern-fallback", action="store_true")
    args = parser.parse_args()

    source = args.source_manifest if args.source_manifest.is_absolute() else WORKDIR / args.source_manifest
    out_dir = args.output_dir if args.output_dir.is_absolute() else WORKDIR / args.output_dir
    rows = source_rows(source)
    source_mode = "local_twiki_inventory_csv"
    if not rows and args.allow_pattern_fallback:
        rows = fallback_rows()
        source_mode = "official_pattern_fallback"
    validate(rows)

    csv_out = out_dir / DEFAULT_CSV
    txt_out = out_dir / DEFAULT_TXT
    json_out = out_dir / DEFAULT_JSON
    write_csv(csv_out, rows)
    write_txt(txt_out, rows)
    payload = {
        "status": "frozen",
        "manifest_policy": "accepted_official_twiki_primary_data_d0_skim",
        "source_mode": source_mode,
        "source_manifest": rel(source),
        "members_expected": 20,
        "members_frozen": len(rows),
        "member_indices": [int(row["member_index"]) for row in rows],
        "root_urls": [row["root_url"] for row in rows],
        "outputs": {
            "txt_manifest": rel(txt_out),
            "csv_manifest": rel(csv_out),
        },
        "checksums": {
            "txt_manifest_sha256": sha256(txt_out),
            "csv_manifest_sha256": sha256(csv_out),
        },
        "note": (
            "The user instructed Codex to accept Twiki-listed inputs as official. "
            "This manifest intentionally uses the full per-HIForward primary D0 skim "
            "family, not the merged isL1ZDCOr microtree."
        ),
    }
    json_out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
