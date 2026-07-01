#!/usr/bin/env python3
"""Probe the legacy MC pThat source-identity gap behind the stitching audit.

The current reproduction freezes the 2024 Twiki forced-D0 pThat0 rows as the
official source manifest.  This older probe is retained as Spring23 pThat-route
reconciliation evidence: the DAS audit has beam-labeled PhotonBeamA pThat0/2 and
PhotonBeamB pThat0/2/5/8, but no beam-labeled PhotonBeamA pThat5/8 rows.  The probe
records broad negative DAS queries for the missing BeamA names, positive generic
pThat5/8 candidates, and representative EDM product availability for the generic
candidates.

The outputs are deliberately not final stitching weights or efficiencies.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUTDIR = RUN_DIR / "parallel_agents" / "mc_pthat_source_reconciliation"

REMOTE = "tewaldjr@lxplus930.cern.ch"
CMSSW_DIR = "/tmp/CMSSW_14_1_0/src"
PROMOTION_STATUS = "source_reconciliation_only_not_final_mc_manifest"

QUERY_SPECS = [
    {
        "query_id": "beamA_pthat5_exact_spring23",
        "role": "expected_beam_labeled_missing",
        "beam": "PhotonBeamA",
        "pthat_min_GeV": 5,
        "query": (
            "dataset dataset=/GNucleusToD0-PhotonBeamA_Pthat5_UPC_5p36TeV_pythia8_evtgen/"
            "HINPbPbSpring23MiniAOD-NoPU_UPC_UPC_132X_mcRun3_2023_realistic_HI_v9*/MINIAODSIM"
        ),
    },
    {
        "query_id": "beamA_pthat8_exact_spring23",
        "role": "expected_beam_labeled_missing",
        "beam": "PhotonBeamA",
        "pthat_min_GeV": 8,
        "query": (
            "dataset dataset=/GNucleusToD0-PhotonBeamA_Pthat8_UPC_5p36TeV_pythia8_evtgen/"
            "HINPbPbSpring23MiniAOD-NoPU_UPC_UPC_132X_mcRun3_2023_realistic_HI_v9*/MINIAODSIM"
        ),
    },
    {
        "query_id": "beamA_pthat5_broad",
        "role": "expected_beam_labeled_missing",
        "beam": "PhotonBeamA",
        "pthat_min_GeV": 5,
        "query": "dataset dataset=/GNucleusToD0-PhotonBeamA*Pthat5*/*/MINIAODSIM",
    },
    {
        "query_id": "beamA_pthat8_broad",
        "role": "expected_beam_labeled_missing",
        "beam": "PhotonBeamA",
        "pthat_min_GeV": 8,
        "query": "dataset dataset=/GNucleusToD0-PhotonBeamA*Pthat8*/*/MINIAODSIM",
    },
    {
        "query_id": "beamA_pthat5_prompt_winter24",
        "role": "expected_beam_labeled_missing",
        "beam": "PhotonBeamA",
        "pthat_min_GeV": 5,
        "query": "dataset dataset=/prompt-GNucleusToD0-PhotonBeamA_Bin-Pthat5*/*/MINIAODSIM",
    },
    {
        "query_id": "beamA_pthat8_prompt_winter24",
        "role": "expected_beam_labeled_missing",
        "beam": "PhotonBeamA",
        "pthat_min_GeV": 8,
        "query": "dataset dataset=/prompt-GNucleusToD0-PhotonBeamA_Bin-Pthat8*/*/MINIAODSIM",
    },
    {
        "query_id": "generic_pthat5",
        "role": "generic_replacement_candidate",
        "beam": "not_beam_labeled",
        "pthat_min_GeV": 5,
        "query": "dataset dataset=/GNucleusToD0_Pthat5*/*/MINIAODSIM",
    },
    {
        "query_id": "generic_pthat8",
        "role": "generic_replacement_candidate",
        "beam": "not_beam_labeled",
        "pthat_min_GeV": 8,
        "query": "dataset dataset=/GNucleusToD0_Pthat8*/*/MINIAODSIM",
    },
    {
        "query_id": "beamB_pthat5_reference",
        "role": "beam_labeled_reference",
        "beam": "PhotonBeamB",
        "pthat_min_GeV": 5,
        "query": "dataset dataset=/GNucleusToD0-PhotonBeamB_Pthat5_UPC_5p36TeV_pythia8_evtgen/*/MINIAODSIM",
    },
    {
        "query_id": "beamB_pthat8_reference",
        "role": "beam_labeled_reference",
        "beam": "PhotonBeamB",
        "pthat_min_GeV": 8,
        "query": "dataset dataset=/GNucleusToD0-PhotonBeamB_Pthat8_UPC_5p36TeV_pythia8_evtgen/*/MINIAODSIM",
    },
    {
        "query_id": "beamA_pthat2_reference",
        "role": "beam_labeled_reference",
        "beam": "PhotonBeamA",
        "pthat_min_GeV": 2,
        "query": "dataset dataset=/GNucleusToD0-PhotonBeamA_Pthat2_UPC_5p36TeV_pythia8_evtgen/*/MINIAODSIM",
    },
]

REQUIRED_EVENT_CONTENT_PATTERNS = {
    "GenEventInfo": "GenEventInfoProduct",
    "prunedGenParticles": "prunedGenParticles",
    "packedGenParticles": "packedGenParticles",
    "packedPFCandidates": "packedPFCandidates",
    "hiPixelTracks": "hiPixelTracks",
    "lostTracks": "lostTracks",
    "slimmedHcalRecHits": "slimmedHcalRecHits",
    "TriggerResultsHLT": '"HLT"',
}

QUERY_COLUMNS = [
    "query_id",
    "role",
    "beam",
    "pthat_min_GeV",
    "query",
    "matched_dataset_count",
    "matched_datasets",
    "das_status",
    "current_evidence",
    "promotion_status",
    "interpretation",
]

CANDIDATE_COLUMNS = [
    "candidate_role",
    "beam",
    "pthat_min_GeV",
    "dataset",
    "primary_dataset",
    "processing_string",
    "data_tier",
    "n_files",
    "n_events",
    "n_lumis",
    "file_size_bytes",
    "site_locations",
    "first_file_sample",
    "event_content_checked",
    "required_event_content_present",
    "required_event_content_present_count",
    "required_event_content_total",
    "event_content_missing",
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


def dataset_lines(stdout: str) -> list[str]:
    return [line.strip() for line in stdout.splitlines() if line.strip().startswith("/")]


def first_lines(stdout: str, count: int = 3) -> list[str]:
    return [line.strip() for line in stdout.splitlines() if line.strip()][:count]


def dataset_parts(dataset: str) -> tuple[str, str, str]:
    parts = dataset.strip("/").split("/")
    if len(parts) != 3:
        return dataset.strip("/"), "", ""
    return parts[0], parts[1], parts[2]


def parse_summary(stdout: str) -> dict[str, int]:
    data = json.loads(stdout)
    if not data:
        raise ValueError("empty DAS summary JSON")
    row = data[0]
    return {
        "n_files": int(row.get("nfiles", row.get("num_file", 0))),
        "n_events": int(row.get("nevents", row.get("num_event", 0))),
        "n_lumis": int(row.get("nlumis", row.get("num_lumi", 0))),
        "file_size_bytes": int(row.get("file_size", 0)),
    }


def event_content_command(file_path: str) -> str:
    pattern = "|".join(REQUIRED_EVENT_CONTENT_PATTERNS.values())
    return (
        f"cd {CMSSW_DIR} && eval $(scram runtime -sh) && "
        f"edmDumpEventContent root://cms-xrd-global.cern.ch/{file_path} "
        f'| egrep "{pattern}" | head -80'
    )


def query_remote_inputs() -> dict[str, Any]:
    raw: dict[str, Any] = {
        "query_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "remote": REMOTE,
        "queries": {},
        "datasets": {},
        "event_content": {},
    }

    matched_datasets: set[str] = set()
    for spec in QUERY_SPECS:
        result = das_query(spec["query"])
        if result["returncode"] != 0:
            raise RuntimeError(
                f"DAS query {spec['query_id']} failed with code {result['returncode']}: "
                f"{result['stderr']}"
            )
        raw["queries"][spec["query_id"]] = {**spec, "result": result}
        matched_datasets.update(dataset_lines(result["stdout"]))

    for dataset in sorted(matched_datasets):
        raw["datasets"][dataset] = {
            "summary": das_query(f"summary dataset={dataset}"),
            "sites": das_query(f"site dataset={dataset}"),
            "files": das_query(f"file dataset={dataset}"),
        }

    for dataset in sorted(matched_datasets):
        primary, _, _ = dataset_parts(dataset)
        if primary.startswith("GNucleusToD0_Pthat"):
            files = first_lines(require_success(raw["datasets"][dataset]["files"], f"files {dataset}"), 1)
            if files:
                raw["event_content"][dataset] = run_remote(event_content_command(files[0]), timeout=180)

    return raw


def load_or_refresh_raw(refresh: bool) -> dict[str, Any]:
    raw_path = OUTDIR / "remote_probe_raw.json"
    if refresh or not raw_path.exists():
        raw = query_remote_inputs()
        OUTDIR.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(json.dumps(raw, indent=2, sort_keys=True))
        return raw
    return json.loads(raw_path.read_text())


def build_query_rows(raw: dict[str, Any]) -> list[dict[str, Any]]:
    evidence = "; ".join([rel(OUTDIR / "remote_probe_raw.json"), "remote DAS queries on lxplus930.cern.ch"])
    rows: list[dict[str, Any]] = []
    for spec in QUERY_SPECS:
        entry = raw["queries"][spec["query_id"]]
        result = entry["result"]
        if result["returncode"] == 0:
            matches = dataset_lines(result["stdout"])
            status = "query_ok"
        else:
            matches = []
            status = f"query_failed_{result['returncode']}"

        if spec["role"] == "expected_beam_labeled_missing" and not matches:
            interpretation = "No DAS dataset found for this BeamA pThat search pattern."
        elif spec["role"] == "generic_replacement_candidate" and matches:
            interpretation = "Generic non-beam-labeled pThat source lead found; replacement role is unapproved."
        elif spec["role"] == "beam_labeled_reference" and matches:
            interpretation = "Beam-labeled reference row found for comparison with missing BeamA pThat5/8."
        elif not matches:
            interpretation = "No matched datasets."
        else:
            interpretation = "Matched datasets require reviewer classification before final use."

        rows.append(
            {
                "query_id": spec["query_id"],
                "role": spec["role"],
                "beam": spec["beam"],
                "pthat_min_GeV": spec["pthat_min_GeV"],
                "query": spec["query"],
                "matched_dataset_count": len(matches),
                "matched_datasets": "|".join(matches),
                "das_status": status,
                "current_evidence": evidence,
                "promotion_status": PROMOTION_STATUS,
                "interpretation": interpretation,
            }
        )
    return rows


def event_content_summary(raw: dict[str, Any], dataset: str) -> tuple[str, str, int, int, str]:
    result = raw.get("event_content", {}).get(dataset)
    if result is None:
        return "no", "not_checked", 0, len(REQUIRED_EVENT_CONTENT_PATTERNS), "|".join(REQUIRED_EVENT_CONTENT_PATTERNS)
    stdout = require_success(result, f"event content {dataset}")
    missing = [
        name for name, pattern in REQUIRED_EVENT_CONTENT_PATTERNS.items() if pattern not in stdout
    ]
    present_count = len(REQUIRED_EVENT_CONTENT_PATTERNS) - len(missing)
    return (
        "yes",
        "yes" if not missing else "partial",
        present_count,
        len(REQUIRED_EVENT_CONTENT_PATTERNS),
        "|".join(missing),
    )


def dataset_to_role(dataset: str, query_rows: list[dict[str, Any]]) -> tuple[str, str, str | int]:
    roles: list[str] = []
    beams: list[str] = []
    pthats: list[str | int] = []
    for row in query_rows:
        matched = str(row["matched_datasets"]).split("|") if row["matched_datasets"] else []
        if dataset in matched:
            roles.append(str(row["role"]))
            beams.append(str(row["beam"]))
            pthats.append(row["pthat_min_GeV"])
    role_order = ["generic_replacement_candidate", "beam_labeled_reference", "expected_beam_labeled_missing"]
    for role in role_order:
        if role in roles:
            index = roles.index(role)
            return role, beams[index], pthats[index]
    return "unclassified_match", "", ""


def build_candidate_rows(raw: dict[str, Any], query_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    evidence = "; ".join(
        [
            rel(OUTDIR / "remote_probe_raw.json"),
            rel(OUTDIR / "mc_pthat_source_reconciliation_queries.csv"),
            "remote DAS summary/site/file queries on lxplus930.cern.ch",
        ]
    )
    rows: list[dict[str, Any]] = []
    for dataset, entry in sorted(raw["datasets"].items()):
        summary = parse_summary(require_success(entry["summary"], f"summary {dataset}"))
        sites = first_lines(require_success(entry["sites"], f"sites {dataset}"), 12)
        files = first_lines(require_success(entry["files"], f"files {dataset}"), 3)
        primary, processing, tier = dataset_parts(dataset)
        checked, present, present_count, total, missing = event_content_summary(raw, dataset)
        candidate_role, beam, pthat = dataset_to_role(dataset, query_rows)
        if candidate_role == "generic_replacement_candidate":
            blocking_gap = (
                "Generic non-beam-labeled pThat source lead only; not approved as PhotonBeamA pThat5/8 "
                "replacement and not connected to final generated-D0 denominators or selected numerators."
            )
            next_action = (
                "Reviewer must decide whether generic pThat5/8 replaces missing PhotonBeamA samples; "
                "if accepted, run full file-manifest and generated-D0 denominator/numerator production."
            )
        else:
            blocking_gap = (
                "Reference DAS metadata only; final stitching still needs accepted production identity, "
                "generated-D0 denominators, selected numerators, and reweighting closure."
            )
            next_action = (
                "Use as a legacy reference row only if the Spring23 pThat route is explicitly reselected."
            )
        rows.append(
            {
                "candidate_role": candidate_role,
                "beam": beam,
                "pthat_min_GeV": pthat,
                "dataset": dataset,
                "primary_dataset": primary,
                "processing_string": processing,
                "data_tier": tier,
                "n_files": summary["n_files"],
                "n_events": summary["n_events"],
                "n_lumis": summary["n_lumis"],
                "file_size_bytes": summary["file_size_bytes"],
                "site_locations": "|".join(sites),
                "first_file_sample": "|".join(files),
                "event_content_checked": checked,
                "required_event_content_present": present,
                "required_event_content_present_count": present_count,
                "required_event_content_total": total,
                "event_content_missing": missing,
                "xrootd_url_prefix": "root://cms-xrd-global.cern.ch/",
                "current_evidence": evidence,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": blocking_gap,
                "next_action": next_action,
            }
        )
    return rows


def build_open_questions(query_rows: list[dict[str, Any]], candidate_rows: list[dict[str, Any]]) -> str:
    generic = [
        row for row in candidate_rows if row["candidate_role"] == "generic_replacement_candidate"
    ]
    missing = [
        row for row in query_rows if row["role"] == "expected_beam_labeled_missing" and int(row["matched_dataset_count"]) == 0
    ]
    lines = [
        "# MC pThat source-reconciliation open questions",
        "",
        "This probe is source evidence only.  It does not promote final MC stitching weights,",
        "efficiencies, generated-D0 denominators, selected numerators, or D0 pT/y reweighting.",
        "",
        "## Current evidence",
        "",
        f"- Broad BeamA pThat5/8 search patterns with zero matches: {len(missing)}.",
        f"- Generic non-beam-labeled pThat5/8 candidate datasets found: {len(generic)}.",
        "- Generic candidates have representative EDM product checks, but their beam-direction role is unapproved.",
        "",
        "## Reviewer decisions still needed",
        "",
        "1. Are the generic `GNucleusToD0_Pthat5/8` samples acceptable replacements for the missing",
        "   PhotonBeamA pThat5/8 rows, or are they a separate inclusive/generic production?",
        "2. If generic samples are acceptable, what beam-direction split or weighting should be used?",
        "3. Which exact file set is the accepted final signal-MC manifest for pThat 2/5/8?",
        "4. Which generated-D0 denominator and selected-numerator definitions should be produced before",
        "   final D0/event efficiencies and pThat stitching are promoted?",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="rerun remote DAS/EDM probes")
    args = parser.parse_args()

    raw = load_or_refresh_raw(args.refresh)
    query_rows = build_query_rows(raw)
    candidate_rows = build_candidate_rows(raw, query_rows)

    query_csv = OUTDIR / "mc_pthat_source_reconciliation_queries.csv"
    candidate_csv = OUTDIR / "mc_pthat_source_reconciliation_candidates.csv"
    summary_json = OUTDIR / "mc_pthat_source_reconciliation_summary.json"
    open_questions = OUTDIR / "open_questions.md"
    commands_txt = OUTDIR / "probe_commands.txt"

    write_csv(query_csv, QUERY_COLUMNS, query_rows)
    write_csv(candidate_csv, CANDIDATE_COLUMNS, candidate_rows)
    open_questions.write_text(build_open_questions(query_rows, candidate_rows) + "\n")
    commands_txt.write_text(
        "\n".join(
            [
                "# Remote query commands",
                *[raw["queries"][spec["query_id"]]["result"]["command"] for spec in QUERY_SPECS],
                "",
                "# Dataset summary/site/file commands",
                *[
                    command
                    for dataset in sorted(raw["datasets"])
                    for command in [
                        raw["datasets"][dataset]["summary"]["command"],
                        raw["datasets"][dataset]["sites"]["command"],
                        raw["datasets"][dataset]["files"]["command"],
                    ]
                ],
                "",
                "# Representative event-content commands",
                *[
                    result["command"]
                    for result in raw.get("event_content", {}).values()
                ],
            ]
        )
        + "\n"
    )

    beam_a_missing_zero_match_queries = [
        row["query_id"]
        for row in query_rows
        if row["role"] == "expected_beam_labeled_missing" and int(row["matched_dataset_count"]) == 0
    ]
    generic_candidates = [
        row for row in candidate_rows if row["candidate_role"] == "generic_replacement_candidate"
    ]
    generic_complete_event_content = [
        row for row in generic_candidates if row["required_event_content_present"] == "yes"
    ]
    reference_candidates = [
        row for row in candidate_rows if row["candidate_role"] == "beam_labeled_reference"
    ]
    summary = {
        "accepted_scope_requested": (
            "MC pThat source-reconciliation probe for missing BeamA pThat5/8 rows; "
            "not final MC weights, efficiencies, denominators, or accepted sample replacement."
        ),
        "promotion_status": PROMOTION_STATUS,
        "query_rows": len(query_rows),
        "candidate_rows": len(candidate_rows),
        "beamA_missing_zero_match_query_rows": len(beam_a_missing_zero_match_queries),
        "beamA_missing_zero_match_query_ids": beam_a_missing_zero_match_queries,
        "generic_replacement_candidate_rows": len(generic_candidates),
        "generic_replacement_candidates": [row["dataset"] for row in generic_candidates],
        "generic_candidates_with_complete_required_event_content": len(generic_complete_event_content),
        "beam_labeled_reference_rows": len(reference_candidates),
        "query_csv": rel(query_csv),
        "query_csv_sha256": sha256(query_csv),
        "candidate_csv": rel(candidate_csv),
        "candidate_csv_sha256": sha256(candidate_csv),
        "remote_probe_raw": rel(OUTDIR / "remote_probe_raw.json"),
        "remote_probe_raw_sha256": sha256(OUTDIR / "remote_probe_raw.json"),
        "open_questions": rel(open_questions),
        "open_questions_sha256": sha256(open_questions),
        "commands": rel(commands_txt),
        "commands_sha256": sha256(commands_txt),
        "remaining_blockers": [
            "No BeamA pThat5/8 beam-labeled DAS datasets found in broad searches.",
            "Generic pThat5/8 datasets exist but are not approved replacements for missing PhotonBeamA rows.",
            "This is legacy Spring23 pThat-route evidence; generated-D0 denominators, selected numerators, D0 pT/y reweighting, and MC statistical uncertainties remain missing for the final 2024 Twiki route.",
        ],
    }
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
