#!/usr/bin/env python3
"""Prepare or summarize CRAB output harvesting for trigger-denominator sidecars."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
CAMPAIGN_DIR = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "trigger_denominator_sidecar"
    / "crab_20260623_mit"
)
SUBMISSION_STATUS = CAMPAIGN_DIR / "trigger_denominator_sidecar_crab_submission_status_20260623.json"
OUT_DIR = CAMPAIGN_DIR / "output_lists_20260623"
REMOTE_HARVEST_DIR = (
    "/afs/cern.ch/user/t/tewaldjr/crab_status_area/"
    "trigger_denominator_sidecar_stage_20260623_mit/output_lists_20260623"
)
REMOTE_CMSSW_SRC = (
    "/afs/cern.ch/user/t/tewaldjr/crab_status_area/trigdenom_cmssw_20260623/"
    "CMSSW_14_1_7/src"
)
REMOTE_PROXY = (
    "/afs/cern.ch/user/t/tewaldjr/crab_status_area/proxies/"
    "x509up_u186702_triggerdenom_20260623"
)


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def shell_quote(text: str) -> str:
    return "'" + text.replace("'", "'\\''") + "'"


def output_url_lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    urls: list[str] = []
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("root://") and ".root" in line:
            urls.append(line)
    return urls


def write_remote_harvest_script(
    path: Path,
    tasks: list[dict[str, Any]],
    remote_cmssw_src: str,
    remote_harvest_dir: str,
    remote_proxy: str,
) -> None:
    lines = [
        "#!/usr/bin/env bash",
        "set -eo pipefail",
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1",
        f"cd {shell_quote(remote_cmssw_src)}",
        "eval $(scram runtime -sh)",
        "source /cvmfs/cms.cern.ch/common/crab-setup.sh >/dev/null 2>&1",
        f"export X509_USER_PROXY={shell_quote(remote_proxy)}",
        f"mkdir -p {shell_quote(remote_harvest_dir)}",
        "",
    ]
    for task in tasks:
        source_id = task["source_id"]
        project_dir = task["project_dir"]
        raw = f"{remote_harvest_dir}/{source_id}_getoutput_xrootd_raw.txt"
        stderr = f"{remote_harvest_dir}/{source_id}_getoutput_stderr.log"
        urls = f"{remote_harvest_dir}/{source_id}_xrootd_urls.txt"
        lines.extend(
            [
                f"echo HARVEST_START {source_id}",
                (
                    f"crab getoutput -d {shell_quote(project_dir)} --dump --xrootd --jobids=1 "
                    f">{shell_quote(raw)} 2>{shell_quote(stderr)} || true"
                ),
                f"grep -E '^root://' {shell_quote(raw)} >{shell_quote(urls)} || true",
                f"wc -l {shell_quote(urls)}",
                f"echo HARVEST_END {source_id}",
                "",
            ]
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))
    path.chmod(0o755)


def build_combined_output_csv(tasks: list[dict[str, Any]], out_dir: Path) -> tuple[Path, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    for task in tasks:
        source_id = task["source_id"]
        url_path = out_dir / f"{source_id}_xrootd_urls.txt"
        for index, url in enumerate(output_url_lines(url_path)):
            rows.append(
                {
                    "source_id": source_id,
                    "dataset": task["dataset"],
                    "output_index": index,
                    "output_url": url,
                }
            )
    combined_csv = out_dir / "trigger_denominator_sidecar_output_urls.csv"
    out_dir.mkdir(parents=True, exist_ok=True)
    with combined_csv.open("w", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["source_id", "dataset", "output_index", "output_url"],
        )
        writer.writeheader()
        writer.writerows(rows)
    return combined_csv, rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission-status", type=Path, default=SUBMISSION_STATUS)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--remote-cmssw-src", default=REMOTE_CMSSW_SRC)
    parser.add_argument("--remote-harvest-dir", default=REMOTE_HARVEST_DIR)
    parser.add_argument("--remote-proxy", default=REMOTE_PROXY)
    args = parser.parse_args()

    submission = read_json(args.submission_status)
    tasks = submission["tasks"]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    remote_script = args.out_dir / "harvest_trigger_denominator_sidecar_outputs_20260623.sh"
    write_remote_harvest_script(
        remote_script,
        tasks,
        args.remote_cmssw_src,
        args.remote_harvest_dir,
        args.remote_proxy,
    )
    combined_csv, rows = build_combined_output_csv(tasks, args.out_dir)

    rows_by_source = {task["source_id"]: 0 for task in tasks}
    for row in rows:
        rows_by_source[row["source_id"]] += 1
    summary = {
        "accepted_scope_requested": "CRAB getoutput harvest helper for submitted trigger-denominator sidecar tasks.",
        "harvested_at_utc": datetime.now(timezone.utc).isoformat(),
        "harvest_method": (
            "crab getoutput --dump --xrootd --jobids=1; CRAB v3.251020 rejects "
            "--quantity all above 500 jobs, while the Rucio-backed jobids dump returns the full task output list."
        ),
        "promotion_status": (
            "output_urls_harvested"
            if rows and all(rows_by_source.values())
            else "harvest_script_prepared_outputs_not_complete"
        ),
        "submission_status": rel(args.submission_status),
        "submission_status_sha256": sha256(args.submission_status),
        "remote_cmssw_src": args.remote_cmssw_src,
        "remote_harvest_dir": args.remote_harvest_dir,
        "remote_proxy": args.remote_proxy,
        "remote_harvest_script": rel(remote_script),
        "remote_harvest_script_sha256": sha256(remote_script),
        "combined_output_csv": rel(combined_csv),
        "combined_output_csv_sha256": sha256(combined_csv),
        "total_output_urls": len(rows),
        "output_urls_by_source": dict(sorted(rows_by_source.items())),
        "expected_completed_jobs_by_source": {
            task["source_id"]: int(task["input_files"]) for task in tasks
        },
        "next_action": (
            "Run the generated remote script on lxplus after CRAB jobs complete, rsync the "
            "output_lists_20260623 directory back, then rerun this script to build the combined CSV."
        ),
    }
    summary_path = args.out_dir / "trigger_denominator_sidecar_output_harvest_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
