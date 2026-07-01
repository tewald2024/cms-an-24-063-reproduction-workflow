#!/usr/bin/env python3
"""Prepare a full Vanderbilt data-canonical skim campaign package."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from build_vanderbilt_source_output_skim_pilot import (
    CONTRACT_CUTS,
    D0_FLOAT_BRANCHES,
    D0_INT_BRANCHES,
    HLT_PATHS,
    KIN_BINS,
    L1_BRANCHES,
    ROOT_SERVER,
    SOURCE_MANIFEST,
    read_recommended_cuts,
)


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-20_data_canonical_campaign"
REMOTE_SKIMMER = WORKDIR / "scripts" / "vanderbilt_data_canonical_remote_skimmer.py"
DEFAULT_EOS_OUTPUT_BASE = "/eos/user/t/tewaldjr/d0_upc_2023/vanderbilt_data_canonical_20260620"
DEFAULT_REMOTE_PACKAGE_DIR = "/afs/cern.ch/user/t/tewaldjr/private/d0_upc_vanderbilt_data_canonical_20260620"
DEFAULT_CHUNK_SIZE = 10
SKIM_VERSION = "vanderbilt_data_canonical_20260620_v1"

PILOT_OUTPUTS = [
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-20_output_pilot"
    / "outputs"
    / "HIForward0_HiForest_2023PbPbUPC_Jan24Reco_1.derived_output_pilot.root",
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-20_output_pilot_file1"
    / "outputs"
    / "HIForward0_HiForest_2023PbPbUPC_Jan24Reco_2.derived_output_pilot.root",
]

PER_FILE_FIELDS = [
    "job_id",
    "global_index",
    "hi_forward",
    "hi_forward_numeric",
    "hi_forward_file_index",
    "source_dir",
    "leaf_dir",
    "source_file",
    "source_path",
    "source_family",
    "skim_mode",
    "output_path",
    "result_jsonl",
    "status",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def hi_numeric(hi_forward: str) -> int:
    return int(hi_forward.replace("HIForward", ""))


def source_url(source_file: str) -> str:
    return f"root://{ROOT_SERVER}//{source_file.lstrip('/')}"


def output_path_for(output_base: str, hi_forward: str, job_id: str) -> str:
    return f"{output_base}/per_file/{hi_forward}/{job_id}.root"


def result_path_for(output_base: str, chunk_id: str) -> str:
    return f"{output_base}/results/{chunk_id}.jsonl"


def read_source_rows(output_base: str) -> list[dict[str, object]]:
    counts_by_hi: dict[str, int] = defaultdict(int)
    rows = []
    with SOURCE_MANIFEST.open(newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        for global_index, row in enumerate(reader):
            if len(row) < 4:
                continue
            hi_forward, source_dir, leaf_dir, source_file = row[:4]
            file_index = counts_by_hi[hi_forward]
            counts_by_hi[hi_forward] += 1
            job_id = f"data_canonical_HIForward{hi_numeric(hi_forward):02d}_file{file_index:06d}_global{global_index:06d}"
            rows.append(
                {
                    "job_id": job_id,
                    "global_index": global_index,
                    "hi_forward": hi_forward,
                    "hi_forward_numeric": hi_numeric(hi_forward),
                    "hi_forward_file_index": file_index,
                    "source_dir": source_dir,
                    "leaf_dir": leaf_dir,
                    "source_file": source_file,
                    "source_path": source_url(source_file),
                    "source_family": "primary_data",
                    "skim_mode": "data_canonical_candidate",
                    "output_path": output_path_for(output_base, hi_forward, job_id),
                    "result_jsonl": "",
                    "status": "planned",
                }
            )
    return rows


def make_config() -> dict[str, object]:
    config = {
        "skim_version": SKIM_VERSION,
        "skim_mode": "data_canonical_candidate",
        "source_manifest": rel(SOURCE_MANIFEST),
        "kin_bins": KIN_BINS,
        "contract_cuts": CONTRACT_CUTS,
        "recommended_cuts": read_recommended_cuts(),
        "hlt_paths": HLT_PATHS,
        "l1_branches": L1_BRANCHES,
        "event_float_branches": [
            "hiZDCplus",
            "hiZDCminus",
            "hiZDC",
            "hiHFPlus_pf",
            "hiHFMinus_pf",
            "hiHFEPlus_pf",
            "hiHFEMinus_pf",
            "hiHFPlus_pfem",
            "hiHFMinus_pfem",
        ],
        "skim_int_branches": [
            "pprimaryVertexFilter",
            "pclusterCompatibilityFilter",
            "pBeamScrapingFilter",
            "cscTightHalo2015Filter",
        ],
        "track_scalar_int_branches": [
            "nTrk",
            "nVtx",
        ],
        "dfinder_scalar_float_branches": [
            "PVx",
            "PVy",
            "PVz",
            "PVnchi2",
        ],
        "d0_float_branches": D0_FLOAT_BRANCHES,
        "d0_int_branches": D0_INT_BRANCHES,
        "derived_d0_branches": [
            "DanalysisBin",
            "DmassWindow1p70To2p00",
            "DpassTrackQualityDerived",
            "DpassTopologyContractDerived",
            "DpassTopologyRecommendedDerived",
            "DpassCutContractDerived",
            "DpassCutRecommendedDerived",
        ],
        "known_limitations": [
            "pBeamScrapingFilter is absent in the representative source schema and will be filled with -1 if absent.",
            "cscTightHalo2015Filter has not been found in the representative source schema and will be filled with -1 if absent.",
            "Nominal/systematic DpassCut aliases remain derived branch names until reviewer promotion.",
        ],
    }
    text = json.dumps(config, indent=2, sort_keys=True) + "\n"
    config["skim_config_hash"] = sha256_text(text)
    return config


def write_chunks(rows: list[dict[str, object]], chunk_size: int, output_base: str, run_dir: Path) -> list[dict[str, object]]:
    chunk_dir = run_dir / "sidecars" / "chunks"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    chunks = []
    for chunk_index in range(math.ceil(len(rows) / chunk_size)):
        chunk_rows = rows[chunk_index * chunk_size : (chunk_index + 1) * chunk_size]
        chunk_id = f"chunk_{chunk_index:05d}"
        chunk_csv = chunk_dir / f"{chunk_id}.csv"
        chunk_rel = f"sidecars/chunks/{chunk_id}.csv"
        result_jsonl = result_path_for(output_base, chunk_id)
        for row in chunk_rows:
            row["result_jsonl"] = result_jsonl
        write_csv(chunk_csv, chunk_rows, PER_FILE_FIELDS)
        chunks.append(
            {
                "chunk_id": chunk_id,
                "chunk_index": chunk_index,
                "chunk_csv": chunk_rel,
                "first_global_index": chunk_rows[0]["global_index"],
                "last_global_index": chunk_rows[-1]["global_index"],
                "jobs": len(chunk_rows),
                "result_jsonl": result_jsonl,
                "status": "planned",
            }
        )
    return chunks


def pilot_size_estimate(total_files: int) -> dict[str, object]:
    sizes = [path.stat().st_size for path in PILOT_OUTPUTS if path.exists()]
    if not sizes:
        return {
            "pilot_files_used": 0,
            "mean_pilot_output_bytes": 0,
            "estimated_all_file_output_bytes": 0,
            "estimated_all_file_output_gib": 0.0,
        }
    mean_size = sum(sizes) / len(sizes)
    estimate = int(mean_size * total_files)
    return {
        "pilot_files_used": len(sizes),
        "mean_pilot_output_bytes": int(mean_size),
        "estimated_all_file_output_bytes": estimate,
        "estimated_all_file_output_gib": round(estimate / (1024**3), 3),
    }


def write_text_artifacts(
    run_dir: Path,
    rows: list[dict[str, object]],
    chunks: list[dict[str, object]],
    config: dict[str, object],
    output_base: str,
    remote_package_dir: str,
    chunk_size: int,
) -> None:
    counts = Counter(str(row["hi_forward"]) for row in rows)
    estimate = pilot_size_estimate(len(rows))
    config_hash = str(config["skim_config_hash"])

    (run_dir / "README.md").write_text(
        "# Vanderbilt Data-Canonical Skim Campaign - 2026-06-20\n\n"
        "This run directory freezes a planned full data-canonical campaign over the recovered "
        "Vanderbilt `20260212Forest` source manifest.  It is HTCondor-ready but not promoted; "
        "promotion requires completed per-file jobs, validation sidecars, and merge validation.\n\n"
        f"- Source files planned: {len(rows)}\n"
        f"- HIForward streams: {len(counts)}\n"
        f"- Chunk size: {chunk_size} files/job\n"
        f"- Chunks planned: {len(chunks)}\n"
        f"- Remote package directory: `{remote_package_dir}`\n"
        f"- EOS output base: `{output_base}`\n"
        f"- Skim config hash: `{config_hash}`\n"
        f"- Estimated all-file output: {estimate['estimated_all_file_output_gib']} GiB "
        f"from {estimate['pilot_files_used']} pilot outputs.\n\n"
        "No outputs are accepted by this preparation step.  The next action is to stage this "
        "run directory to lxplus, run a small chunk, inspect `results/*.jsonl`, and only then "
        "submit the full Condor queue.\n"
    )

    source_lines = [
        "metadata:",
        "  run: forest_to_skim_run_2026-06-20_data_canonical_campaign",
        '  status_summary: "planned_not_submitted"',
        f"  source_manifest_tsv: {rel(SOURCE_MANIFEST)}",
        f"  total_source_files: {len(rows)}",
        "",
        "counts_by_hi_forward:",
    ]
    for hi_forward in sorted(counts, key=hi_numeric):
        source_lines.append(f"  {hi_forward}: {counts[hi_forward]}")
    (run_dir / "source_forest_manifest.yaml").write_text("\n".join(source_lines) + "\n")

    config_lines = [
        "metadata:",
        "  mode: data_canonical_candidate",
        f"  skim_version: {SKIM_VERSION}",
        f"  skim_config_hash: {config_hash}",
        f"  config_json: {rel(run_dir / 'skim_configuration.json')}",
        "",
        "output_schema:",
        "  provenance: [Run, Lumi, Event, SourceEntry, SourceFileIndex, SourceGlobalIndex, SourceHiForwardFileIndex]",
        "  metadata_tnamed: [job_id, source_file, source_path, skim_version, skim_config_hash, skim_mode]",
        "  event_float_branches:",
    ]
    config_lines.extend([f"    - {name}" for name in config["event_float_branches"]])
    config_lines.append("  event_int_branches:")
    config_lines.extend([f"    - {name}" for name in config["skim_int_branches"] + config["track_scalar_int_branches"]])
    config_lines.append("  dfinder_scalar_float_branches:")
    config_lines.extend([f"    - {name}" for name in config["dfinder_scalar_float_branches"]])
    config_lines.append("  d0_float_branches:")
    config_lines.extend([f"    - {name}" for name in config["d0_float_branches"]])
    config_lines.append("  d0_int_branches:")
    config_lines.extend([f"    - {name}" for name in config["d0_int_branches"]])
    config_lines.append("  derived_d0_branches:")
    config_lines.extend([f"    - {name}" for name in config["derived_d0_branches"]])
    config_lines.append("")
    config_lines.append("known_limitations:")
    config_lines.extend([f"  - {item}" for item in config["known_limitations"]])
    (run_dir / "skim_configuration.yaml").write_text("\n".join(config_lines) + "\n")

    (run_dir / "command_log.md").write_text(
        "# Command Log\n\n"
        "- `python3 scripts/prepare_vanderbilt_data_canonical_campaign.py`\n"
        "- Stage command is written to `stage_to_lxplus.sh`.\n"
        "- Condor submit description is written to `condor_submit.sub`.\n"
        "- Planned smoke command after staging:\n"
        "  `./run_chunk.sh sidecars/chunks/chunk_00000.csv --max-files 1`\n"
    )
    (run_dir / "access_report.md").write_text(
        "# Access Report\n\n"
        "- Vanderbilt source access was previously recovered and validated through lxplus/VOMS.\n"
        "- `condor_submit`, `python3`, ROOT, and `/eos/user/t/tewaldjr` were observed on lxplus before campaign preparation.\n"
        f"- Planned EOS output base: `{output_base}`.\n"
        "- Full campaign submission remains pending.\n"
    )
    (run_dir / "environment.lock.md").write_text(
        "# Environment Lock\n\n"
        "- Execution host class: lxplus/HTCondor worker node.\n"
        "- Setup command: `source /cvmfs/cms.cern.ch/cmsset_default.sh`.\n"
        "- Required runtime: Python 3 with PyROOT/ROOT available.\n"
        "- Remote skimmer: `vanderbilt_data_canonical_remote_skimmer.py`.\n"
    )
    (run_dir / "branch_schema_report.md").write_text(
        "# Branch Schema Report\n\n"
        "- Output schema is frozen in `skim_configuration.yaml` and `skim_configuration.json`.\n"
        "- Required D0 derivation branches passed in two output-writing pilots.\n"
        "- `pBeamScrapingFilter` is known absent in representative source files and is filled as `-1` when absent.\n"
        "- `cscTightHalo2015Filter` is requested as a config field but has not been found in representative schema; it is filled as `-1` when absent.\n"
        "- The campaign cannot be promoted beyond candidate/limited until the missing event-quality equivalences are reviewed.\n"
    )
    (run_dir / "skim_validation_report.md").write_text(
        "# Skim Validation Report\n\n"
        "No full-campaign skim outputs have been produced by this preparation step.\n\n"
        "Validation criteria for each per-file job:\n\n"
        "- Source file opens.\n"
        "- Required source trees have consistent entry counts.\n"
        "- Cross-tree `(run,lumi,event)` identity has zero mismatches.\n"
        "- Output ROOT file opens.\n"
        "- Output entries equal input entries.\n"
        "- Output D0 candidate vector sum equals input `Dsize` sum.\n"
        "- Candidate vector sizes match `DsizeInput` for every event.\n"
        "- Output checksum is recorded in the per-chunk JSONL result.\n"
    )
    (run_dir / "merge_validation_report.md").write_text(
        "# Merge Validation Report\n\n"
        "Merge validation is blocked until the per-file campaign has completed with explicit "
        "success or failure rows for every planned source file.\n"
    )
    (run_dir / "output_skim_manifest.yaml").write_text(
        "metadata:\n"
        "  run: forest_to_skim_run_2026-06-20_data_canonical_campaign\n"
        '  status_summary: "planned_not_submitted_no_outputs_promoted"\n'
        f"  skim_config_hash: {config_hash}\n"
        f"  per_file_job_manifest: {rel(run_dir / 'per_file_job_manifest.csv')}\n"
        f"  chunk_manifest: {rel(run_dir / 'sidecars' / 'chunk_manifest.csv')}\n"
        "\n"
        "planned_output_base:\n"
        f"  eos_path: {output_base}\n"
        f"  expected_source_files: {len(rows)}\n"
        f"  expected_chunks: {len(chunks)}\n"
        "\n"
        "promotion_status: candidate_planned_not_submitted\n"
    )
    (run_dir / "reviewer_gate_checklist.md").write_text(
        "# Reviewer Gate Checklist\n\n"
        "- [x] Vanderbilt 20260212 source manifest recovered.\n"
        "- [x] One-file-per-HIForward source-access preflight passed.\n"
        "- [x] Two output-writing pilots passed event/candidate preservation.\n"
        "- [x] Full per-file campaign manifest generated.\n"
        "- [x] Skim configuration JSON/YAML generated.\n"
        "- [ ] Package staged to lxplus.\n"
        "- [ ] First chunk run and reviewed.\n"
        "- [ ] Full HTCondor campaign submitted.\n"
        "- [ ] Every source file has a success or explicit failure row.\n"
        "- [ ] Merge validation passed.\n"
        "- [ ] Reviewer promotion to `accepted_canonical` or `accepted_limited`.\n"
    )
    (run_dir / "open_questions.md").write_text(
        "# Open Questions\n\n"
        "- Should `DpassCutContractDerived` become the canonical `DpassCutNominal` alias, or should both contract/recommended branches remain downstream-visible?\n"
        "- What event-quality equivalence should replace absent `pBeamScrapingFilter` and absent/unknown `cscTightHalo2015Filter` in the source schema?\n"
        "- What merge granularity should be used after successful per-file production: per HIForward stream first, then all-data, or only per-stream products?\n"
        "- Should an event-selected micro-skim be derived after canonical outputs pass, to reduce repeated raw-yield fit I/O?\n"
    )


def write_executable_artifacts(run_dir: Path, output_base: str, remote_package_dir: str) -> None:
    shutil.copy2(REMOTE_SKIMMER, run_dir / "vanderbilt_data_canonical_remote_skimmer.py")
    remote_proxy_path = f"{remote_package_dir}/runtime/x509up_voms_proxy"
    (run_dir / "run_chunk.sh").write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "CHUNK_CSV=${1:?chunk csv path required}\n"
        "shift || true\n"
        "BASE_DIR=${CAMPAIGN_DIR:-$(pwd)}\n"
        "if [[ ${CHUNK_CSV} != /* ]]; then\n"
        "  CHUNK_CSV=${BASE_DIR}/${CHUNK_CSV}\n"
        "fi\n"
        "CHUNK_ID=$(basename \"${CHUNK_CSV}\" .csv)\n"
        f"RESULT_JSONL={output_base}/results/${{CHUNK_ID}}.jsonl\n"
        "mkdir -p \"$(dirname \"${RESULT_JSONL}\")\"\n"
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true\n"
        "python3 \"${BASE_DIR}/vanderbilt_data_canonical_remote_skimmer.py\" \\\n"
        "  --chunk-csv \"${CHUNK_CSV}\" \\\n"
        "  --config-json \"${BASE_DIR}/skim_configuration.json\" \\\n"
        "  --result-jsonl \"${RESULT_JSONL}\" \\\n"
        "  --skip-existing \\\n"
        "  \"$@\"\n"
    )
    (run_dir / "run_chunk.sh").chmod(0o755)

    queue_path = run_dir / "sidecars" / "condor_queue.txt"
    (run_dir / "condor_submit.sub").write_text(
        "universe = vanilla\n"
        "executable = run_chunk.sh\n"
        "arguments = $(chunk_csv)\n"
        "output = logs/condor_$(chunk_id).out\n"
        "error = logs/condor_$(chunk_id).err\n"
        "log = logs/condor_$(chunk_id).log\n"
        "request_cpus = 1\n"
        "request_memory = 2GB\n"
        "request_disk = 4GB\n"
        '+JobFlavour = "tomorrow"\n'
        f'environment = "CAMPAIGN_DIR={remote_package_dir}"\n'
        "use_x509userproxy = true\n"
        f"x509userproxy = {remote_proxy_path}\n"
        "should_transfer_files = NO\n"
        "queue chunk_id,chunk_csv from sidecars/condor_queue.txt\n"
    )

    (run_dir / "stage_to_lxplus.sh").write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "LOCAL_DIR=$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\n"
        f"REMOTE={remote_package_dir}\n"
        f"OUTPUT_BASE={output_base}\n"
        "ssh tewaldjr@lxplus930.cern.ch \"mkdir -p ${REMOTE} ${OUTPUT_BASE}/results ${OUTPUT_BASE}/per_file\"\n"
        "rsync -av --delete \"${LOCAL_DIR}/\" \"tewaldjr@lxplus930.cern.ch:${REMOTE}/\"\n"
        "echo \"Staged to ${REMOTE}\"\n"
        "echo \"Smoke test on lxplus: cd ${REMOTE} && ./run_chunk.sh sidecars/chunks/chunk_00000.csv --max-files 1\"\n"
        "echo \"Submit after smoke review: cd ${REMOTE} && condor_submit condor_submit.sub\"\n"
    )
    (run_dir / "stage_to_lxplus.sh").chmod(0o755)


def write_summary(
    run_dir: Path,
    rows: list[dict[str, object]],
    chunks: list[dict[str, object]],
    config: dict[str, object],
    output_base: str,
    remote_package_dir: str,
    chunk_size: int,
) -> None:
    estimate = pilot_size_estimate(len(rows))
    summary = {
        "status": "data_canonical_campaign_prepared_not_submitted",
        "run_dir": rel(run_dir),
        "source_manifest": rel(SOURCE_MANIFEST),
        "source_files": len(rows),
        "chunks": len(chunks),
        "chunk_size": chunk_size,
        "hi_forward_counts": dict(sorted(Counter(str(row["hi_forward"]) for row in rows).items(), key=lambda item: hi_numeric(item[0]))),
        "output_base": output_base,
        "remote_package_dir": remote_package_dir,
        "skim_version": SKIM_VERSION,
        "skim_config_hash": config["skim_config_hash"],
        "output_size_estimate": estimate,
        "artifacts": {
            "per_file_job_manifest": rel(run_dir / "per_file_job_manifest.csv"),
            "chunk_manifest": rel(run_dir / "sidecars" / "chunk_manifest.csv"),
            "condor_submit": rel(run_dir / "condor_submit.sub"),
            "run_chunk": rel(run_dir / "run_chunk.sh"),
            "stage_to_lxplus": rel(run_dir / "stage_to_lxplus.sh"),
            "remote_skimmer": rel(run_dir / "vanderbilt_data_canonical_remote_skimmer.py"),
            "skim_configuration_json": rel(run_dir / "skim_configuration.json"),
            "skim_configuration_yaml": rel(run_dir / "skim_configuration.yaml"),
        },
        "promotion_status": "candidate_planned_not_submitted",
        "next_actions": [
            "Stage the package to lxplus.",
            "Run one chunk with --max-files 1 and inspect the JSONL result.",
            "Submit the full HTCondor queue only after the smoke chunk passes.",
            "Aggregate JSONL results and run merge validation before promotion.",
        ],
    }
    summary_path = run_dir / "sidecars" / "campaign_preparation_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=RUN_DIR)
    parser.add_argument("--output-base", default=DEFAULT_EOS_OUTPUT_BASE)
    parser.add_argument("--remote-package-dir", default=DEFAULT_REMOTE_PACKAGE_DIR)
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    args = parser.parse_args()

    run_dir = args.run_dir if args.run_dir.is_absolute() else WORKDIR / args.run_dir
    for subdir in ["logs", "sidecars", "sidecars/chunks"]:
        (run_dir / subdir).mkdir(parents=True, exist_ok=True)

    config = make_config()
    config_json = run_dir / "skim_configuration.json"
    config_json.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")
    rows = read_source_rows(args.output_base)
    chunks = write_chunks(rows, args.chunk_size, args.output_base, run_dir)
    write_csv(run_dir / "per_file_job_manifest.csv", rows, PER_FILE_FIELDS)
    write_csv(
        run_dir / "sidecars" / "chunk_manifest.csv",
        chunks,
        ["chunk_id", "chunk_index", "chunk_csv", "first_global_index", "last_global_index", "jobs", "result_jsonl", "status"],
    )
    queue_lines = [f"{chunk['chunk_id']},{chunk['chunk_csv']}" for chunk in chunks]
    (run_dir / "sidecars" / "condor_queue.txt").write_text("\n".join(queue_lines) + "\n")

    write_executable_artifacts(run_dir, args.output_base, args.remote_package_dir)
    write_text_artifacts(run_dir, rows, chunks, config, args.output_base, args.remote_package_dir, args.chunk_size)
    write_summary(run_dir, rows, chunks, config, args.output_base, args.remote_package_dir, args.chunk_size)

    final = {
        "status": "data_canonical_campaign_prepared_not_submitted",
        "run_dir": rel(run_dir),
        "source_files": len(rows),
        "chunks": len(chunks),
        "chunk_size": args.chunk_size,
        "output_base": args.output_base,
        "remote_package_dir": args.remote_package_dir,
        "skim_config_hash": config["skim_config_hash"],
        "summary_json": rel(run_dir / "sidecars" / "campaign_preparation_summary.json"),
        "summary_json_sha256": sha256(run_dir / "sidecars" / "campaign_preparation_summary.json"),
        "per_file_job_manifest_sha256": sha256(run_dir / "per_file_job_manifest.csv"),
        "chunk_manifest_sha256": sha256(run_dir / "sidecars" / "chunk_manifest.csv"),
        "remote_skimmer_sha256": sha256(run_dir / "vanderbilt_data_canonical_remote_skimmer.py"),
        "prepare_script_sha256": sha256(Path(__file__)),
    }
    print(json.dumps(final, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
