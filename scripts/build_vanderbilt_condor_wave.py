#!/usr/bin/env python3
"""Build a bounded Vanderbilt data-canonical Condor wave submit file."""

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
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--wave-id", required=True, help="Wave identifier, e.g. wave_002")
    parser.add_argument("--start-chunk-index", type=int, required=True)
    parser.add_argument("--num-chunks", type=int, required=True)
    parser.add_argument("--remote-package-dir", default=DEFAULT_REMOTE_PACKAGE_DIR)
    parser.add_argument("--job-flavour", default="tomorrow")
    parser.add_argument("--request-memory", default="2GB")
    parser.add_argument("--request-disk", default="4GB")
    args = parser.parse_args()

    run_dir = args.run_dir if args.run_dir.is_absolute() else WORKDIR / args.run_dir
    manifest_path = run_dir / "sidecars" / "chunk_manifest.csv"
    end_chunk_index = args.start_chunk_index + args.num_chunks - 1
    label = args.wave_id.replace("_", "")
    queue_rel = Path("sidecars") / f"condor_{args.wave_id}_queue.txt"
    queue_path = run_dir / queue_rel
    submit_path = run_dir / f"condor_{args.wave_id}.sub"

    rows: list[dict[str, str]] = []
    with manifest_path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            chunk_index = int(row["chunk_index"])
            if args.start_chunk_index <= chunk_index <= end_chunk_index:
                rows.append(row)

    if len(rows) != args.num_chunks:
        raise SystemExit(
            f"expected {args.num_chunks} chunks from {args.start_chunk_index} "
            f"through {end_chunk_index}, found {len(rows)}"
        )

    queue_path.write_text("".join(f"{row['chunk_id']},{row['chunk_csv']}\n" for row in rows))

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

    summary = {
        "wave_id": args.wave_id,
        "chunks": len(rows),
        "first_chunk": rows[0]["chunk_id"],
        "last_chunk": rows[-1]["chunk_id"],
        "queue_file": str(queue_path.relative_to(WORKDIR)),
        "submit_file": str(submit_path.relative_to(WORKDIR)),
        "queue_sha256": sha256(queue_path),
        "submit_sha256": sha256(submit_path),
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
