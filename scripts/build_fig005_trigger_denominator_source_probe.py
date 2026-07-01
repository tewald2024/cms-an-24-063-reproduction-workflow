#!/usr/bin/env python3
"""Build a Figure 005 trigger-denominator source probe.

This script inventories the ZeroBias-class HIPhysicsRawPrime MINIAOD datasets that the
Twiki names for the Figure 005 trigger denominator lead.  The output is deliberately a
source-discovery product only: it does not claim an unbiased denominator, trigger
efficiency, prescale result, or D0-binned correction.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
TWIKI_INVENTORY = WORKDIR / "master_agent" / "TWIKI_DATASET_INVENTORY.md"
DATA_MINIAOD_MANIFEST = RUN_DIR / "das_manifests" / "real_data_miniaod_das_manifest.csv"
OUTDIR = RUN_DIR / "parallel_agents" / "fig005_denominator_probe"

REMOTE = "tewaldjr@lxplus930.cern.ch"
CMSSW_DIR = "/tmp/CMSSW_14_1_0/src"
PROMOTION_STATUS = "source_probe_only_not_trigger_denominator"

ZERO_BIAS_DATASETS = [
    f"/HIPhysicsRawPrime{i}/HIRun2023A-PromptReco-v2/MINIAOD" for i in range(6)
]
EMPTYBX_DATASET = "/HIEmptyBX/HIRun2023A-PromptReco-v2/MINIAOD"
HI_FORWARD_QUERY = "dataset dataset=/HIForward*/HIRun2023A-16Jan2024-v1/MINIAOD"
RAWPRIME_QUERY = "dataset dataset=/HIPhysicsRawPrime*/HIRun2023A-PromptReco-v2/MINIAOD"
EMPTYBX_QUERY = "dataset dataset=/HIEmptyBX/HIRun2023A-PromptReco-v2/MINIAOD"
RUN_OF_INTEREST = 374970

REPRESENTATIVE_FILE = (
    "/store/hidata/HIRun2023A/HIPhysicsRawPrime0/MINIAOD/PromptReco-v2/"
    "000/374/970/00000/e9782d3b-2429-42ff-a1bc-0e7a55b3e985.root"
)
EVENT_CONTENT_PATTERN = (
    "TriggerResults|packedPFCandidates|hiPixelTracks|lostTracks|"
    "offlineSlimmedPrimaryVertices|slimmedHcalRecHits"
)

CANDIDATE_COLUMNS = [
    "source_role",
    "candidate_family",
    "dataset",
    "primary_dataset",
    "processing_string",
    "data_tier",
    "n_files",
    "n_events",
    "n_lumis",
    "file_size_bytes",
    "first_file_sample",
    "run374970_file_sample",
    "das_status",
    "xrootd_url_prefix",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def run_remote(command: str, timeout: int = 120) -> dict[str, Any]:
    setup = "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true"
    full_command = f"{setup}; {command}"
    result = subprocess.run(
        ["ssh", REMOTE, full_command],
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return {
        "command": full_command,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def das_query(query: str, timeout: int = 120) -> dict[str, Any]:
    return run_remote(f'dasgoclient --query "{query}"', timeout=timeout)


def require_success(result: dict[str, Any], label: str) -> str:
    if result["returncode"] != 0:
        raise RuntimeError(f"{label} failed with code {result['returncode']}: {result['stderr']}")
    return str(result["stdout"])


def parse_summary(stdout: str) -> dict[str, Any]:
    data = json.loads(stdout)
    if not data:
        raise ValueError("empty DAS summary JSON")
    row = data[0]
    return {
        "n_files": int(row.get("nfiles", row.get("num_file", 0))),
        "n_events": int(row.get("nevents", row.get("num_event", 0))),
        "n_lumis": int(row.get("nlumis", row.get("num_lumi", 0))),
        "file_size_bytes": int(row.get("file_size", 0)),
        "n_blocks": int(row.get("nblocks", row.get("num_block", 0))),
    }


def dataset_parts(dataset: str) -> tuple[str, str, str]:
    parts = dataset.strip("/").split("/")
    if len(parts) != 3:
        return dataset.strip("/"), "", ""
    return parts[0], parts[1], parts[2]


def parse_dataset_lines(stdout: str) -> list[str]:
    return [line.strip() for line in stdout.splitlines() if line.strip().startswith("/")]


def head_lines(stdout: str, count: int) -> list[str]:
    return [line.strip() for line in stdout.splitlines() if line.strip()][:count]


def query_remote_inputs() -> dict[str, Any]:
    raw: dict[str, Any] = {
        "query_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "remote": REMOTE,
        "rawprime_dataset_query": das_query(RAWPRIME_QUERY),
        "emptybx_dataset_query": das_query(EMPTYBX_QUERY),
        "hiforward_dataset_query": das_query(HI_FORWARD_QUERY),
        "datasets": {},
    }
    for dataset in [*ZERO_BIAS_DATASETS, EMPTYBX_DATASET]:
        raw["datasets"][dataset] = {
            "summary": das_query(f"summary dataset={dataset}"),
            "first_files": das_query(f"file dataset={dataset}"),
            "run374970_files": das_query(f"file dataset={dataset} run={RUN_OF_INTEREST}"),
        }

    event_content_command = (
        f"cd {CMSSW_DIR} && eval $(scram runtime -sh) && "
        "edmDumpEventContent "
        f"root://cms-xrd-global.cern.ch/{REPRESENTATIVE_FILE} | "
        f'egrep "{EVENT_CONTENT_PATTERN}" | head -80'
    )
    raw["representative_event_content"] = run_remote(event_content_command, timeout=180)
    return raw


def load_or_refresh_raw(refresh: bool) -> dict[str, Any]:
    raw_path = OUTDIR / "remote_probe_raw.json"
    if refresh or not raw_path.exists():
        raw = query_remote_inputs()
        OUTDIR.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(json.dumps(raw, indent=2, sort_keys=True))
        return raw
    return json.loads(raw_path.read_text())


def build_candidate_rows(raw: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    evidence = "; ".join(
        [
            rel(TWIKI_INVENTORY),
            rel(OUTDIR / "remote_probe_raw.json"),
            "remote DAS queries on lxplus930.cern.ch",
        ]
    )

    for dataset in ZERO_BIAS_DATASETS:
        entry = raw["datasets"][dataset]
        summary = parse_summary(require_success(entry["summary"], f"summary {dataset}"))
        first_files = head_lines(require_success(entry["first_files"], f"files {dataset}"), 3)
        run_files = head_lines(
            require_success(entry["run374970_files"], f"run {RUN_OF_INTEREST} files {dataset}"),
            5,
        )
        primary, processing, tier = dataset_parts(dataset)
        rows.append(
            {
                "source_role": "candidate_zero_bias_denominator_source",
                "candidate_family": "HIPhysicsRawPrime0_5_promptreco_miniaod",
                "dataset": dataset,
                "primary_dataset": primary,
                "processing_string": processing,
                "data_tier": tier,
                "n_files": summary["n_files"],
                "n_events": summary["n_events"],
                "n_lumis": summary["n_lumis"],
                "file_size_bytes": summary["file_size_bytes"],
                "first_file_sample": "|".join(first_files),
                "run374970_file_sample": "|".join(run_files),
                "das_status": "summary_and_file_samples_found",
                "xrootd_url_prefix": "root://cms-xrd-global.cern.ch/",
                "current_evidence": evidence,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Source manifest only; no accepted event-level denominator, trigger path "
                    "expansion, prescale/lumi table, L1 Jet8 numerator, or D0-bin correction."
                ),
                "next_action": (
                    "Run bounded FWLite trigger-path and leading-track probes, then ask reviewer "
                    "whether HIPhysicsRawPrime0-5 is the accepted denominator family."
                ),
            }
        )

    dataset = EMPTYBX_DATASET
    entry = raw["datasets"][dataset]
    summary = parse_summary(require_success(entry["summary"], f"summary {dataset}"))
    first_files = head_lines(require_success(entry["first_files"], f"files {dataset}"), 3)
    primary, processing, tier = dataset_parts(dataset)
    rows.append(
        {
            "source_role": "control_emptybx_reference",
            "candidate_family": "HIEmptyBX_promptreco_miniaod",
            "dataset": dataset,
            "primary_dataset": primary,
            "processing_string": processing,
            "data_tier": tier,
            "n_files": summary["n_files"],
            "n_events": summary["n_events"],
            "n_lumis": summary["n_lumis"],
            "file_size_bytes": summary["file_size_bytes"],
            "first_file_sample": "|".join(first_files),
            "run374970_file_sample": "",
            "das_status": "summary_and_file_samples_found",
            "xrootd_url_prefix": "root://cms-xrd-global.cern.ch/",
            "current_evidence": evidence,
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": (
                "EmptyBX is a noise/control source, not the unbiased D0 trigger denominator."
            ),
            "next_action": "Use only for detector/trigger-bit controls unless reviewer promotes a specific use.",
        }
    )
    return rows


def event_content_presence(event_content: str) -> dict[str, Any]:
    checks = {
        "TriggerResults_HLT": r'TriggerResults"\s+""\s+"HLT"',
        "TriggerResults_RECO": r'TriggerResults"\s+""\s+"RECO"',
        "packedPFCandidates_RECO": r'packedPFCandidates"\s+""\s+"RECO"',
        "hiPixelTracks_RECO": r'hiPixelTracks"\s+""\s+"RECO"',
        "lostTracks_RECO": r'lostTracks"\s+""\s+"RECO"',
        "offlineSlimmedPrimaryVertices_RECO": r'offlineSlimmedPrimaryVertices"\s+""\s+"RECO"',
        "slimmedHcalRecHits_RECO": r'slimmedHcalRecHits"\s+"reducedHcalRecHits"\s+"RECO"',
    }
    return {key: bool(re.search(pattern, event_content)) for key, pattern in checks.items()}


def local_hiforward_summary() -> dict[str, Any]:
    rows = read_csv(DATA_MINIAOD_MANIFEST)
    return {
        "manifest": rel(DATA_MINIAOD_MANIFEST),
        "rows": len(rows),
        "datasets": [row["dataset"] for row in rows],
        "total_events": sum(int(row["n_events"]) for row in rows),
        "total_files": sum(int(row["n_files"]) for row in rows),
    }


def write_probe_commands() -> None:
    lines = [
        "# Figure 005 denominator source-probe commands",
        "",
        f"Remote host: {REMOTE}",
        "",
        f"dasgoclient --query '{RAWPRIME_QUERY.replace('dataset ', '')}'",
        f"dasgoclient --query '{EMPTYBX_QUERY.replace('dataset ', '')}'",
        f"dasgoclient --query '{HI_FORWARD_QUERY.replace('dataset ', '')}'",
    ]
    for dataset in [*ZERO_BIAS_DATASETS, EMPTYBX_DATASET]:
        lines.extend(
            [
                f"dasgoclient --query 'summary dataset={dataset}'",
                f"dasgoclient --query 'file dataset={dataset}'",
                f"dasgoclient --query 'file dataset={dataset} run={RUN_OF_INTEREST}'",
            ]
        )
    lines.append(
        "edmDumpEventContent "
        f"root://cms-xrd-global.cern.ch/{REPRESENTATIVE_FILE} | "
        f"egrep '{EVENT_CONTENT_PATTERN}' | head -80"
    )
    (OUTDIR / "probe_commands.txt").write_text("\n".join(lines) + "\n")


def write_open_questions(summary: dict[str, Any]) -> None:
    lines = [
        "# Figure 005 Denominator Probe Open Questions",
        "",
        "This source probe identifies real CERN MINIAOD denominator leads. It is not a trigger",
        "efficiency, prescale, luminosity, or D0-binned correction product.",
        "",
        "## Still Needed For Promotion",
        "",
        "- Reviewer decision that HIPhysicsRawPrime0-5 is the accepted ZeroBias-class denominator family.",
        "- Exact HLT path expansion for `HLT_HIZeroBias_HighRate_v*` and any allowed aliases.",
        "- Event-level denominator table with run, lumi, event, trigger path decisions, prescales, and good-lumi mask.",
        "- Event-level leading high-purity-track pt/eta definition and extraction.",
        "- Independent or emulated L1 Jet8 numerator decision.",
        "- D0-bin mapping and D0-binned trigger correction with uncertainties.",
        "- Non-double-counted luminosity and prescale treatment relative to the low-pT effective luminosity.",
        "",
        "## Current Probe Facts",
        "",
        f"- HIPhysicsRawPrime0-5 rows: {summary['zero_bias_rows']}.",
        f"- HIPhysicsRawPrime0-5 total events: {summary['zero_bias_total_events']}.",
        f"- HIPhysicsRawPrime0-5 total files: {summary['zero_bias_total_files']}.",
        f"- Run {RUN_OF_INTEREST} file samples were found in every HIPhysicsRawPrime0-5 stream.",
        f"- Representative event-content product checks passing: {summary['representative_event_content_present_count']}/{summary['representative_event_content_required_count']}.",
    ]
    (OUTDIR / "open_questions.md").write_text("\n".join(lines) + "\n")


def build_summary(raw: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    rawprime_datasets = parse_dataset_lines(
        require_success(raw["rawprime_dataset_query"], "rawprime dataset query")
    )
    emptybx_datasets = parse_dataset_lines(
        require_success(raw["emptybx_dataset_query"], "emptybx dataset query")
    )
    hiforward_datasets = parse_dataset_lines(
        require_success(raw["hiforward_dataset_query"], "hiforward dataset query")
    )
    event_content_result = raw["representative_event_content"]
    event_content_ok = event_content_result["returncode"] == 0
    event_content = event_content_result["stdout"] if event_content_ok else ""
    content_presence = event_content_presence(event_content)
    zero_bias_rows = [row for row in rows if row["source_role"] == "candidate_zero_bias_denominator_source"]
    summary = {
        "accepted_scope_requested": (
            "Figure 005 trigger-denominator source discovery; not a final trigger "
            "denominator, trigger efficiency, prescale, luminosity, or D0-binned correction."
        ),
        "promotion_status": PROMOTION_STATUS,
        "remote": REMOTE,
        "query_timestamp_utc": raw.get("query_timestamp_utc", ""),
        "zero_bias_rows": len(zero_bias_rows),
        "zero_bias_total_events": sum(int(row["n_events"]) for row in zero_bias_rows),
        "zero_bias_total_files": sum(int(row["n_files"]) for row in zero_bias_rows),
        "zero_bias_total_lumis_raw_sum": sum(int(row["n_lumis"]) for row in zero_bias_rows),
        "zero_bias_total_file_size_bytes": sum(int(row["file_size_bytes"]) for row in zero_bias_rows),
        "all_hi_physics_rawprime_streams_found": len(rawprime_datasets),
        "hi_physics_rawprime0_5_all_present": all(dataset in rawprime_datasets for dataset in ZERO_BIAS_DATASETS),
        "emptybx_dataset_rows": len(emptybx_datasets),
        "hiforward_reference_streams_found": len(hiforward_datasets),
        "local_hiforward_manifest_summary": local_hiforward_summary(),
        "run_of_interest": RUN_OF_INTEREST,
        "run374970_samples_found_for_zero_bias_rows": sum(
            1 for row in zero_bias_rows if str(row["run374970_file_sample"]).strip()
        ),
        "representative_event_content_file": REPRESENTATIVE_FILE,
        "representative_event_content_status": "ok" if event_content_ok else "failed",
        "representative_event_content_presence": content_presence,
        "representative_event_content_present_count": sum(1 for value in content_presence.values() if value),
        "representative_event_content_required_count": len(content_presence),
        "twiki_inventory": rel(TWIKI_INVENTORY),
        "twiki_inventory_sha256": sha256(TWIKI_INVENTORY),
        "data_miniaod_manifest": rel(DATA_MINIAOD_MANIFEST),
        "data_miniaod_manifest_sha256": sha256(DATA_MINIAOD_MANIFEST),
        "outputs": {
            "candidate_csv": rel(OUTDIR / "denominator_source_candidates.csv"),
            "summary_json": rel(OUTDIR / "denominator_source_summary.json"),
            "trigger_path_inventory_json": rel(OUTDIR / "trigger_path_inventory.json"),
            "open_questions_md": rel(OUTDIR / "open_questions.md"),
            "raw_probe_json": rel(OUTDIR / "remote_probe_raw.json"),
            "probe_commands_txt": rel(OUTDIR / "probe_commands.txt"),
        },
        "remaining_blockers": [
            "No reviewer-accepted denominator family decision yet.",
            "No expanded HLT_HIZeroBias_HighRate_v* path inventory or per-event trigger path table.",
            "No event-level leading high-purity-track pt/eta extraction.",
            "No independent or emulated L1 Jet8 numerator.",
            "No prescale/luminosity audit tied to denominator and numerator trigger paths.",
            "No D0-binned trigger-efficiency correction or uncertainty table.",
        ],
    }
    return summary


def write_trigger_path_inventory(raw: dict[str, Any], summary: dict[str, Any]) -> None:
    inventory = {
        "accepted_scope_requested": summary["accepted_scope_requested"],
        "promotion_status": PROMOTION_STATUS,
        "twiki_trigger_note": "HLT_HIZeroBias_HighRate_v",
        "candidate_denominator_family": "HIPhysicsRawPrime0-5 PromptReco MINIAOD",
        "run_of_interest": RUN_OF_INTEREST,
        "representative_event_content_file": REPRESENTATIVE_FILE,
        "representative_event_content_status": summary["representative_event_content_status"],
        "representative_event_content_presence": summary["representative_event_content_presence"],
        "representative_event_content_excerpt": raw["representative_event_content"].get("stdout", ""),
        "not_yet_available": [
            "expanded HLT path names from TriggerNames for accepted files",
            "event-level trigger decisions",
            "event-level prescale columns",
            "L1 Jet8 emulation or independent numerator",
            "leading high-purity-track pt/eta values",
        ],
        "next_action": (
            "Run a bounded FWLite event probe over a few accepted HIPhysicsRawPrime0-5 files "
            "to extract TriggerResults names, HLT_HIZeroBias_HighRate_v* decisions, leading "
            "track pt/eta candidates, and available prescale handles."
        ),
    }
    (OUTDIR / "trigger_path_inventory.json").write_text(
        json.dumps(inventory, indent=2, sort_keys=True)
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Query lxplus/DAS again instead of reusing the cached raw probe JSON.",
    )
    args = parser.parse_args()

    OUTDIR.mkdir(parents=True, exist_ok=True)
    raw = load_or_refresh_raw(args.refresh)
    rows = build_candidate_rows(raw)
    write_csv(OUTDIR / "denominator_source_candidates.csv", CANDIDATE_COLUMNS, rows)
    write_probe_commands()
    summary = build_summary(raw, rows)
    (OUTDIR / "denominator_source_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True)
    )
    write_trigger_path_inventory(raw, summary)
    write_open_questions(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
