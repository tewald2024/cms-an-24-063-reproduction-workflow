#!/usr/bin/env python3
"""Fetch the accepted HYDJET DAS file manifest from lxplus.

This is a small provenance helper for the HYDJET hadronic-contamination campaign.
It assumes a valid VOMS proxy is already present on lxplus.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "hydjet_contamination_condor_2026-06-25"
DEFAULT_DATASET = (
    "/Hydjet_MinBias_TuneCELLO_5p36TeV_pythia8/"
    "HINPbPbWinter24MiniAOD-NoPU_141X_mcRun3_2024_realistic_HI_v14-v2/"
    "MINIAODSIM"
)
DEFAULT_REMOTE = "tewaldjr@lxplus.cern.ch"
DEFAULT_OUTPUT_TXT = RUN_DIR / "sidecars" / "hydjet_winter24_nopu_miniaodsim_files.txt"
DEFAULT_OUTPUT_JSON = RUN_DIR / "sidecars" / "hydjet_winter24_nopu_miniaodsim_manifest_summary.json"


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256_text(lines: list[str]) -> str:
    digest = hashlib.sha256()
    for line in lines:
        digest.update(line.encode())
        digest.update(b"\n")
    return digest.hexdigest()


def run_remote_query(remote: str, dataset: str, timeout: int) -> dict[str, Any]:
    query = f"file dataset={dataset}"
    command = (
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; "
        "voms-proxy-info --exists --valid 0:10 >/dev/null 2>&1 || "
        "(echo 'missing_or_expired_voms_proxy' >&2; exit 17); "
        f"dasgoclient --query {shlex.quote(query)}"
    )
    result = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", remote, command],
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return {
        "remote": remote,
        "command": command,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def parse_files(stdout: str) -> list[str]:
    files = sorted({line.strip() for line in stdout.splitlines() if line.strip().startswith("/store/")})
    if not files:
        raise ValueError("DAS query returned no /store/ file paths")
    return files


def write_manifest(path: Path, dataset: str, files: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "# Accepted HYDJET MINIAODSIM file manifest",
        f"# dataset: {dataset}",
        f"# generated_utc: {datetime.now(timezone.utc).isoformat()}",
        f"# files: {len(files)}",
    ]
    path.write_text("\n".join([*header, *files]) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--remote", default=DEFAULT_REMOTE)
    parser.add_argument("--output-txt", type=Path, default=DEFAULT_OUTPUT_TXT)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT_JSON)
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()

    output_txt = args.output_txt.resolve()
    output_json = args.output_json.resolve()
    result = run_remote_query(args.remote, args.dataset, args.timeout)
    if result["returncode"] != 0:
        raise RuntimeError(
            "Remote DAS query failed with code "
            f"{result['returncode']}:\n{result['stderr']}"
        )

    files = parse_files(result["stdout"])
    write_manifest(output_txt, args.dataset, files)
    summary = {
        "status": "fetched",
        "dataset": args.dataset,
        "remote": args.remote,
        "fetched_utc": datetime.now(timezone.utc).isoformat(),
        "file_count": len(files),
        "store_path_sha256": sha256_text(files),
        "output_txt": rel(output_txt),
        "output_json": rel(output_json),
        "first_file": files[0],
        "last_file": files[-1],
        "remote_stderr": result["stderr"].strip(),
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
