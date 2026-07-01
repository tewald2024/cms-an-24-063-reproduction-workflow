#!/usr/bin/env python3
"""Build a Vanderbilt data-canonical Condor wave from an exact chunk queue."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-20_data_canonical_campaign"
DEFAULT_REMOTE_PACKAGE_DIR = "/afs/cern.ch/user/t/tewaldjr/private/d0_upc_vanderbilt_data_canonical_20260620"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR))
    except ValueError:
        return str(path)


def read_chunk_manifest(path: Path) -> dict[str, dict[str, str]]:
    with path.open(newline="") as handle:
        return {row["chunk_id"]: row for row in csv.DictReader(handle)}


def read_exact_queue(path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with path.open(newline="") as handle:
        reader = csv.reader(handle)
        for row in reader:
            if not row:
                continue
            if len(row) != 2:
                raise ValueError(f"expected 2 columns in {path}, found {len(row)}: {row!r}")
            rows.append({"chunk_id": row[0], "chunk_csv": row[1]})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--wave-id", required=True, help="Wave identifier, e.g. wave_008_missing")
    parser.add_argument("--exact-queue", type=Path, required=True)
    parser.add_argument("--remote-package-dir", default=DEFAULT_REMOTE_PACKAGE_DIR)
    parser.add_argument("--job-flavour", default="tomorrow")
    parser.add_argument("--request-memory", default="2GB")
    parser.add_argument("--request-disk", default="4GB")
    args = parser.parse_args()

    run_dir = args.run_dir if args.run_dir.is_absolute() else WORKDIR / args.run_dir
    exact_queue = args.exact_queue if args.exact_queue.is_absolute() else WORKDIR / args.exact_queue
    chunk_manifest = read_chunk_manifest(run_dir / "sidecars" / "chunk_manifest.csv")
    rows = read_exact_queue(exact_queue)
    if not rows:
        raise SystemExit(f"no chunks found in {exact_queue}")

    seen: set[str] = set()
    validated_rows: list[dict[str, str]] = []
    for row in rows:
        chunk_id = row["chunk_id"]
        if chunk_id in seen:
            raise SystemExit(f"duplicate chunk in exact queue: {chunk_id}")
        seen.add(chunk_id)
        manifest_row = chunk_manifest.get(chunk_id)
        if manifest_row is None:
            raise SystemExit(f"chunk is not in campaign manifest: {chunk_id}")
        if row["chunk_csv"] != manifest_row["chunk_csv"]:
            raise SystemExit(
                f"chunk CSV mismatch for {chunk_id}: "
                f"queue has {row['chunk_csv']!r}, manifest has {manifest_row['chunk_csv']!r}"
            )
        validated_rows.append(row)

    label = args.wave_id.replace("_", "")
    queue_rel = Path("sidecars") / f"condor_{args.wave_id}_queue.txt"
    queue_path = run_dir / queue_rel
    submit_path = run_dir / f"condor_{args.wave_id}.sub"

    queue_path.write_text("".join(f"{row['chunk_id']},{row['chunk_csv']}\n" for row in validated_rows))
    remote_proxy_path = f"{args.remote_package_dir}/runtime/x509up_voms_proxy"
    submit_path.write_text(
        "universe = vanilla\n"
        "executable = run_chunk.sh\n"
        "arguments = $(chunk_csv)\n"
        f"output = logs/condor_{label}_$(chunk_id).out\n"
        f"error = logs/condor_{label}_$(chunk_id).err\n"
        f"log = logs/condor_{label}_$(chunk_id).log\n"
        "request_cpus = 1\n"
        f"request_memory = {args.request_memory}\n"
        f"request_disk = {args.request_disk}\n"
        f'+JobFlavour = "{args.job_flavour}"\n'
        f'environment = "CAMPAIGN_DIR={args.remote_package_dir}"\n'
        "use_x509userproxy = true\n"
        f"x509userproxy = {remote_proxy_path}\n"
        "should_transfer_files = NO\n"
        f"queue chunk_id,chunk_csv from {queue_rel}\n"
    )

    chunk_indices = [int(chunk_manifest[row["chunk_id"]]["chunk_index"]) for row in validated_rows]
    summary = {
        "wave_id": args.wave_id,
        "chunks": len(validated_rows),
        "first_chunk": validated_rows[0]["chunk_id"],
        "last_chunk": validated_rows[-1]["chunk_id"],
        "min_chunk_index": min(chunk_indices),
        "max_chunk_index": max(chunk_indices),
        "source_exact_queue": rel(exact_queue),
        "source_exact_queue_sha256": sha256(exact_queue),
        "queue_file": rel(queue_path),
        "queue_sha256": sha256(queue_path),
        "submit_file": rel(submit_path),
        "submit_sha256": sha256(submit_path),
        "remote_package_dir": args.remote_package_dir,
        "job_flavour": args.job_flavour,
        "request_memory": args.request_memory,
        "request_disk": args.request_disk,
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
