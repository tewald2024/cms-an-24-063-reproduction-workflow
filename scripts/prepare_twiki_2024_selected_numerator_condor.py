#!/usr/bin/env python3
"""Prepare a chunked HTCondor campaign for selected-D0 numerator sidecars."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
DENOM_DIR = DERIVED_DIR / "twiki_2024_generated_d0_denominator"
OUT_DIR = DERIVED_DIR / "twiki_2024_selected_numerator"
MANIFEST_CSV = DENOM_DIR / "twiki_2024_official_signal_mc_forest_files.csv"
WORKER = WORKDIR / "scripts" / "twiki_2024_selected_numerator_worker.py"
PROXY_PATH = "/afs/cern.ch/user/t/tewaldjr/codex_twiki_2024_mc_validate_20260620/x509up_u186702"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def read_manifest() -> tuple[list[str], list[dict[str, str]]]:
    with MANIFEST_CSV.open(newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, columns: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def chunks(rows: list[dict[str, str]], size: int) -> list[list[dict[str, str]]]:
    return [rows[index : index + size] for index in range(0, len(rows), size)]


def write_run_script(path: Path, remote_dir: str) -> None:
    path.write_text(
        "\n".join(
            [
                "#!/usr/bin/env bash",
                "set -euo pipefail",
                'CHUNK="${1:?chunk name required}"',
                f'cd "{remote_dir}"',
                f'export X509_USER_PROXY="{PROXY_PATH}"',
                "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true",
                'python3 worker.py --chunk-csv "chunks/${CHUNK}.csv" --result-jsonl "results/${CHUNK}.jsonl" --skip-existing',
                "",
            ]
        )
    )
    path.chmod(0o755)


def write_submit(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "universe = vanilla",
                "executable = run_chunk.sh",
                "arguments = $(chunk)",
                "output = logs/$(chunk).out",
                "error = logs/$(chunk).err",
                "log = logs/condor.log",
                "request_cpus = 1",
                "request_memory = 2500MB",
                '+JobFlavour = "workday"',
                "queue chunk from chunks.txt",
                "",
            ]
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-tag", default="full_condor_20260621")
    parser.add_argument("--chunk-size", type=int, default=25)
    parser.add_argument(
        "--remote-dir",
        default="/afs/cern.ch/user/t/tewaldjr/codex_twiki_2024_selected_numerator_20260621",
    )
    args = parser.parse_args()
    if args.chunk_size <= 0:
        raise ValueError("--chunk-size must be positive")

    columns, rows = read_manifest()
    campaign_dir = OUT_DIR / args.campaign_tag
    chunks_dir = campaign_dir / "chunks"
    logs_dir = campaign_dir / "logs"
    results_dir = campaign_dir / "results"
    for path in [chunks_dir, logs_dir, results_dir]:
        path.mkdir(parents=True, exist_ok=True)

    chunk_names = []
    for index, chunk_rows in enumerate(chunks(rows, args.chunk_size)):
        name = f"chunk_{index:04d}"
        chunk_names.append(name)
        write_csv(chunks_dir / f"{name}.csv", columns, chunk_rows)

    (campaign_dir / "chunks.txt").write_text("\n".join(chunk_names) + "\n")
    shutil.copy2(WORKER, campaign_dir / "worker.py")
    shutil.copy2(MANIFEST_CSV, campaign_dir / MANIFEST_CSV.name)
    write_run_script(campaign_dir / "run_chunk.sh", args.remote_dir)
    write_submit(campaign_dir / "submit.sub")

    summary = {
        "accepted_scope_requested": "HTCondor campaign setup for official Twiki 2024 selected-D0 numerator available-stage sidecars",
        "campaign_tag": args.campaign_tag,
        "campaign_dir": rel(campaign_dir),
        "remote_dir": args.remote_dir,
        "manifest_csv": rel(MANIFEST_CSV),
        "manifest_csv_sha256": sha256(MANIFEST_CSV),
        "worker": rel(WORKER),
        "worker_sha256": sha256(WORKER),
        "chunk_size": args.chunk_size,
        "chunk_count": len(chunk_names),
        "input_files": len(rows),
        "submit_file": rel(campaign_dir / "submit.sub"),
        "run_script": rel(campaign_dir / "run_chunk.sh"),
        "promotion_status": "prepared_condor_campaign_not_yet_submitted",
    }
    summary_path = campaign_dir / "campaign_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
