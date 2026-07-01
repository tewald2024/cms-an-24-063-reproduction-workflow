#!/usr/bin/env python3
"""Run a small official Twiki 2024 selected-numerator pilot on lxplus."""

from __future__ import annotations

import argparse
import csv
import json
import shlex
import subprocess
import time
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
DENOM_DIR = DERIVED_DIR / "twiki_2024_generated_d0_denominator"
OUT_DIR = DERIVED_DIR / "twiki_2024_selected_numerator"
MANIFEST_CSV = DENOM_DIR / "twiki_2024_official_signal_mc_forest_files.csv"
WORKER = WORKDIR / "scripts" / "twiki_2024_selected_numerator_worker.py"
AGGREGATOR = WORKDIR / "scripts" / "aggregate_twiki_2024_selected_numerator_results.py"
REMOTE_HOST = "tewaldjr@lxplus.cern.ch"
PROXY_PATH = "/afs/cern.ch/user/t/tewaldjr/codex_twiki_2024_mc_validate_20260620/x509up_u186702"


def read_manifest() -> tuple[list[str], list[dict[str, str]]]:
    with MANIFEST_CSV.open(newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def select_rows(rows: list[dict[str, str]], max_files_per_source: int, source_id: str | None) -> list[dict[str, str]]:
    selected: list[dict[str, str]] = []
    per_source: Counter[str] = Counter()
    for row in rows:
        if source_id and row["source_id"] != source_id:
            continue
        if max_files_per_source > 0 and per_source[row["source_id"]] >= max_files_per_source:
            continue
        selected.append(row)
        per_source[row["source_id"]] += 1
    return selected


def write_csv(path: Path, columns: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def run(cmd: list[str], *, input_text: str | None = None, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, input=input_text, text=True, capture_output=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(
            json.dumps(
                {
                    "cmd": cmd,
                    "returncode": proc.returncode,
                    "stdout_tail": proc.stdout[-4000:],
                    "stderr_tail": proc.stderr[-4000:],
                },
                indent=2,
            )
        )
    return proc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-tag", default="first_file_per_source_pilot")
    parser.add_argument("--max-files-per-source", type=int, default=1)
    parser.add_argument("--source-id", default=None)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument(
        "--remote-dir",
        default="/afs/cern.ch/user/t/tewaldjr/codex_twiki_2024_selected_numerator_pilot_20260621",
    )
    args = parser.parse_args()

    columns, manifest_rows = read_manifest()
    selected = select_rows(manifest_rows, args.max_files_per_source, args.source_id)
    if not selected:
        raise RuntimeError("No manifest rows selected")

    campaign_dir = OUT_DIR / args.campaign_tag
    chunks_dir = campaign_dir / "chunks"
    results_dir = campaign_dir / "results"
    logs_dir = campaign_dir / "logs"
    for path in [chunks_dir, results_dir, logs_dir]:
        path.mkdir(parents=True, exist_ok=True)
    chunk_path = chunks_dir / "chunk_0000.csv"
    result_path = results_dir / "chunk_0000.jsonl"
    write_csv(chunk_path, columns, selected)

    remote_dir = args.remote_dir.rstrip("/")
    started = time.time()
    run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=20",
            REMOTE_HOST,
            f"mkdir -p {shlex.quote(remote_dir)}/chunks {shlex.quote(remote_dir)}/results {shlex.quote(remote_dir)}/logs",
        ],
        timeout=120,
    )
    run(["scp", str(WORKER), f"{REMOTE_HOST}:{remote_dir}/worker.py"], timeout=300)
    run(["scp", str(chunk_path), f"{REMOTE_HOST}:{remote_dir}/chunks/chunk_0000.csv"], timeout=300)
    remote_command = (
        f"cd {shlex.quote(remote_dir)}; "
        f"export X509_USER_PROXY={shlex.quote(PROXY_PATH)}; "
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; "
        "python3 worker.py --chunk-csv chunks/chunk_0000.csv --result-jsonl results/chunk_0000.jsonl"
    )
    proc = run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=20",
            REMOTE_HOST,
            remote_command,
        ],
        timeout=args.timeout,
    )
    (logs_dir / "remote_stdout.log").write_text(proc.stdout)
    (logs_dir / "remote_stderr.log").write_text(proc.stderr)
    run(["scp", f"{REMOTE_HOST}:{remote_dir}/results/chunk_0000.jsonl", str(result_path)], timeout=300)

    subprocess.run(
        [
            "python3",
            str(AGGREGATOR),
            "--campaign-tag",
            args.campaign_tag,
            "--results-dir",
            str(results_dir),
        ],
        check=True,
    )

    summary = {
        "accepted_scope_requested": "lxplus pilot for official Twiki 2024 selected-D0 numerator available-stage sidecars",
        "campaign_tag": args.campaign_tag,
        "selected_files": len(selected),
        "selected_source_counts": dict(Counter(row["source_id"] for row in selected)),
        "remote_dir": remote_dir,
        "result_jsonl": str(result_path.relative_to(WORKDIR)),
        "elapsed_seconds": round(time.time() - started, 3),
        "promotion_status": "pilot_completed",
    }
    summary_path = campaign_dir / "pilot_submission_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
