#!/usr/bin/env python3
"""Prepare an HTCondor campaign for final DLS3D prompt-fraction templates."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "final_dls3d_prompt_fraction_condor_2026-06-25"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
DERIVED = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15" / "derived_datasets"

FINAL_DATA_MANIFEST = NOTE_DIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt"
FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
MC_FILE_BINS = DERIVED / "twiki_2024_selected_numerator" / "twiki_2024_selected_numerator_full_condor_20260621_file_bins.csv"
MC_VALIDATION_CSV = DERIVED / "lxplus_validation" / "twiki_2024_official_mc_lxplus_validation.csv"
BRANCH_SUMMARY = NOTE_DIR / "final_dca_template_branch_readiness_summary.json"
BRANCH_AUDIT = NOTE_DIR / "final_dca_template_branch_readiness_audit.csv"
WORKER = WORKDIR / "scripts" / "final_dls3d_template_hist_worker.py"
HARVESTER = WORKDIR / "scripts" / "harvest_final_dls3d_prompt_fraction_condor.py"

DEFAULT_REMOTE_PACKAGE_DIR = "/afs/cern.ch/user/t/tewaldjr/private/d0_upc_dls3d_prompt_fraction_20260625"
DEFAULT_EOS_OUTPUT_BASE = "/eos/user/t/tewaldjr/d0_upc_2023/dls3d_prompt_fraction_20260625"
DEFAULT_DATA_CHUNK_SIZE = 50
DEFAULT_MC_CHUNK_SIZE = 5

CHUNK_COLUMNS = [
    "chunk_id",
    "mode",
    "file_index",
    "source_id",
    "promptness",
    "photon_beam",
    "source_file_index",
    "global_file_index",
    "root_path",
]

CHUNK_MANIFEST_COLUMNS = [
    "chunk_id",
    "chunk_index",
    "mode",
    "source_id",
    "promptness",
    "photon_beam",
    "chunk_csv",
    "first_file_index",
    "last_file_index",
    "files",
    "output_root",
    "output_json",
    "status",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def list_sha(lines: list[str]) -> str:
    digest = hashlib.sha256()
    for line in lines:
        digest.update(line.encode())
        digest.update(b"\n")
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def read_manifest(path: Path) -> list[str]:
    with path.open() as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def chunked(items: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    return [items[index : index + size] for index in range(0, len(items), size)]


def mc_unique_files(path: Path) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    rows: list[dict[str, Any]] = []
    for row in read_csv(path):
        key = (row["source_id"], row["root_url"])
        if key in seen:
            continue
        seen.add(key)
        rows.append(
            {
                "source_id": row["source_id"],
                "promptness": row["promptness"],
                "photon_beam": row["photon_beam"],
                "source_file_index": int(row["source_file_index"]),
                "global_file_index": int(row["global_file_index"]),
                "root_path": row["root_url"],
            }
        )
    rows.sort(key=lambda item: (item["source_id"], item["source_file_index"], item["root_path"]))
    return rows


def write_data_chunks(
    *,
    run_dir: Path,
    root_paths: list[str],
    chunk_size: int,
    output_base: str,
    start_chunk_index: int,
) -> list[dict[str, Any]]:
    manifest_rows: list[dict[str, Any]] = []
    chunk_dir = run_dir / "sidecars" / "chunks"
    for local_index in range(math.ceil(len(root_paths) / chunk_size)):
        chunk_index = start_chunk_index + local_index
        chunk_id = f"data_{local_index:05d}"
        start = local_index * chunk_size
        subset = root_paths[start : start + chunk_size]
        chunk_rel = Path("sidecars") / "chunks" / f"{chunk_id}.csv"
        chunk_rows = [
            {
                "chunk_id": chunk_id,
                "mode": "data",
                "file_index": start + offset,
                "source_id": "final_canonical_data",
                "promptness": "data",
                "photon_beam": "mixed",
                "source_file_index": start + offset,
                "global_file_index": start + offset,
                "root_path": path,
            }
            for offset, path in enumerate(subset)
        ]
        write_csv(run_dir / chunk_rel, chunk_rows, CHUNK_COLUMNS)
        manifest_rows.append(
            {
                "chunk_id": chunk_id,
                "chunk_index": chunk_index,
                "mode": "data",
                "source_id": "final_canonical_data",
                "promptness": "data",
                "photon_beam": "mixed",
                "chunk_csv": str(chunk_rel),
                "first_file_index": start,
                "last_file_index": start + len(subset) - 1,
                "files": len(subset),
                "output_root": f"{output_base}/histograms/{chunk_id}.dls3d_template_hist.root",
                "output_json": f"{output_base}/results/{chunk_id}.json",
                "status": "planned",
            }
        )
    chunk_dir.mkdir(parents=True, exist_ok=True)
    return manifest_rows


def write_mc_chunks(
    *,
    run_dir: Path,
    mc_rows: list[dict[str, Any]],
    chunk_size: int,
    output_base: str,
    start_chunk_index: int,
) -> list[dict[str, Any]]:
    manifest_rows: list[dict[str, Any]] = []
    chunk_dir = run_dir / "sidecars" / "chunks"
    by_source: dict[str, list[dict[str, Any]]] = {}
    for row in mc_rows:
        by_source.setdefault(row["source_id"], []).append(row)

    local_counter = 0
    for source_id in sorted(by_source):
        source_rows = by_source[source_id]
        for source_chunk_index, subset in enumerate(chunked(source_rows, chunk_size)):
            chunk_index = start_chunk_index + local_counter
            chunk_id = f"mc_{source_id}_{source_chunk_index:05d}"
            chunk_rel = Path("sidecars") / "chunks" / f"{chunk_id}.csv"
            chunk_rows = []
            for offset, item in enumerate(subset):
                chunk_rows.append(
                    {
                        "chunk_id": chunk_id,
                        "mode": "mc",
                        "file_index": offset,
                        "source_id": item["source_id"],
                        "promptness": item["promptness"],
                        "photon_beam": item["photon_beam"],
                        "source_file_index": item["source_file_index"],
                        "global_file_index": item["global_file_index"],
                        "root_path": item["root_path"],
                    }
                )
            write_csv(run_dir / chunk_rel, chunk_rows, CHUNK_COLUMNS)
            manifest_rows.append(
                {
                    "chunk_id": chunk_id,
                    "chunk_index": chunk_index,
                    "mode": "mc",
                    "source_id": source_id,
                    "promptness": subset[0]["promptness"],
                    "photon_beam": subset[0]["photon_beam"],
                    "chunk_csv": str(chunk_rel),
                    "first_file_index": subset[0]["source_file_index"],
                    "last_file_index": subset[-1]["source_file_index"],
                    "files": len(subset),
                    "output_root": f"{output_base}/histograms/{chunk_id}.dls3d_template_hist.root",
                    "output_json": f"{output_base}/results/{chunk_id}.json",
                    "status": "planned",
                }
            )
            local_counter += 1
    chunk_dir.mkdir(parents=True, exist_ok=True)
    return manifest_rows


def write_queue(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{row['chunk_id']},{row['chunk_csv']}\n" for row in rows))


def write_submit(
    *,
    path: Path,
    queue_rel: Path,
    label: str,
    remote_package_dir: str,
    request_cpus: int,
    request_memory: str,
    request_disk: str,
    job_flavour: str,
) -> None:
    remote_proxy_path = f"{remote_package_dir}/runtime/x509up_voms_proxy"
    path.write_text(
        "universe = vanilla\n"
        "executable = run_chunk.sh\n"
        "arguments = $(chunk_csv)\n"
        f"output = logs/{label}_$(chunk_id).out\n"
        f"error = logs/{label}_$(chunk_id).err\n"
        f"log = logs/{label}_$(chunk_id).log\n"
        f"request_cpus = {request_cpus}\n"
        f"request_memory = {request_memory}\n"
        f"request_disk = {request_disk}\n"
        f'+JobFlavour = "{job_flavour}"\n'
        f'environment = "CAMPAIGN_DIR={remote_package_dir} DLS3D_TEMPLATE_THREADS={request_cpus}"\n'
        "use_x509userproxy = true\n"
        f"x509userproxy = {remote_proxy_path}\n"
        "should_transfer_files = NO\n"
        f"queue chunk_id,chunk_csv from {queue_rel}\n"
    )


def write_executables(
    *,
    run_dir: Path,
    output_base: str,
    remote_package_dir: str,
) -> None:
    shutil.copy2(WORKER, run_dir / WORKER.name)
    shutil.copy2(HARVESTER, run_dir / HARVESTER.name)
    shutil.copy2(FINAL_STACK, run_dir / FINAL_STACK.name)
    shutil.copy2(RECOMMENDATIONS_CSV, run_dir / RECOMMENDATIONS_CSV.name)
    shutil.copy2(FINAL_DATA_MANIFEST, run_dir / FINAL_DATA_MANIFEST.name)
    shutil.copy2(MC_FILE_BINS, run_dir / MC_FILE_BINS.name)
    shutil.copy2(MC_VALIDATION_CSV, run_dir / MC_VALIDATION_CSV.name)
    shutil.copy2(BRANCH_SUMMARY, run_dir / BRANCH_SUMMARY.name)
    shutil.copy2(BRANCH_AUDIT, run_dir / BRANCH_AUDIT.name)
    (run_dir / "run_chunk.sh").write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "CHUNK_CSV=${1:?chunk csv path required}\n"
        "BASE_DIR=${CAMPAIGN_DIR:-$(pwd)}\n"
        "if [[ ${CHUNK_CSV} != /* ]]; then\n"
        "  CHUNK_CSV=${BASE_DIR}/${CHUNK_CSV}\n"
        "fi\n"
        "CHUNK_ID=$(basename \"${CHUNK_CSV}\" .csv)\n"
        f"OUTPUT_ROOT={output_base}/histograms/${{CHUNK_ID}}.dls3d_template_hist.root\n"
        f"OUTPUT_JSON={output_base}/results/${{CHUNK_ID}}.json\n"
        "mkdir -p \"$(dirname \"${OUTPUT_ROOT}\")\" \"$(dirname \"${OUTPUT_JSON}\")\"\n"
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true\n"
        "export X509_USER_PROXY=${X509_USER_PROXY:-${BASE_DIR}/runtime/x509up_voms_proxy}\n"
        "python3 \"${BASE_DIR}/final_dls3d_template_hist_worker.py\" \\\n"
        "  --chunk-csv \"${CHUNK_CSV}\" \\\n"
        "  --final-stack \"${BASE_DIR}/final_correction_stack_scaffold.csv\" \\\n"
        "  --recommendations-csv \"${BASE_DIR}/algorithmic_selection_cut_recommendations.csv\" \\\n"
        "  --output-root \"${OUTPUT_ROOT}\" \\\n"
        "  --output-json \"${OUTPUT_JSON}\" \\\n"
        "  --eos-xrootd-prefix root://eosuser.cern.ch/ \\\n"
        "  --threads \"${DLS3D_TEMPLATE_THREADS:-2}\"\n"
    )
    (run_dir / "run_chunk.sh").chmod(0o755)
    (run_dir / "stage_to_lxplus.sh").write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "LOCAL_DIR=$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\n"
        f"REMOTE={remote_package_dir}\n"
        f"OUTPUT_BASE={output_base}\n"
        "ssh tewaldjr@lxplus.cern.ch \"mkdir -p ${REMOTE}/runtime ${OUTPUT_BASE}/results ${OUTPUT_BASE}/histograms ${OUTPUT_BASE}/logs\"\n"
        "rsync -av --delete \"${LOCAL_DIR}/\" \"tewaldjr@lxplus.cern.ch:${REMOTE}/\"\n"
        "echo \"Staged to ${REMOTE}\"\n"
    )
    (run_dir / "stage_to_lxplus.sh").chmod(0o755)


def write_docs(
    *,
    run_dir: Path,
    data_files: list[str],
    mc_files: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    data_chunk_size: int,
    mc_chunk_size: int,
    output_base: str,
    remote_package_dir: str,
    request_cpus: int,
) -> None:
    source_counts = Counter(row["source_id"] for row in mc_files)
    mode_counts = Counter(row["mode"] for row in chunks)
    summary = {
        "status": "prepared_not_submitted",
        "purpose": "final DLS3D prompt-fraction template histograms, no reforest",
        "data_root_files": len(data_files),
        "mc_root_files": len(mc_files),
        "mc_root_files_by_source": dict(sorted(source_counts.items())),
        "data_chunk_size": data_chunk_size,
        "mc_chunk_size": mc_chunk_size,
        "chunks_planned": len(chunks),
        "chunks_by_mode": dict(sorted(mode_counts.items())),
        "output_base": output_base,
        "remote_package_dir": remote_package_dir,
        "request_cpus": request_cpus,
        "inputs": {
            "final_data_manifest": rel(FINAL_DATA_MANIFEST),
            "final_data_manifest_sha256": sha256(FINAL_DATA_MANIFEST),
            "final_data_manifest_root_file_list_sha256": list_sha(data_files),
            "final_stack": rel(FINAL_STACK),
            "final_stack_sha256": sha256(FINAL_STACK),
            "recommendations_csv": rel(RECOMMENDATIONS_CSV),
            "recommendations_csv_sha256": sha256(RECOMMENDATIONS_CSV),
            "mc_file_bins": rel(MC_FILE_BINS),
            "mc_file_bins_sha256": sha256(MC_FILE_BINS),
            "mc_validation_csv": rel(MC_VALIDATION_CSV),
            "mc_validation_csv_sha256": sha256(MC_VALIDATION_CSV),
            "branch_summary": rel(BRANCH_SUMMARY),
            "branch_summary_sha256": sha256(BRANCH_SUMMARY),
            "branch_audit": rel(BRANCH_AUDIT),
            "branch_audit_sha256": sha256(BRANCH_AUDIT),
        },
        "outputs": {
            "run_dir": rel(run_dir),
            "chunk_manifest": rel(run_dir / "sidecars" / "chunk_manifest.csv"),
            "probe_submit": rel(run_dir / "condor_probe.sub"),
            "full_submit": rel(run_dir / "condor_full.sub"),
            "probe_queue": rel(run_dir / "sidecars" / "condor_probe_queue.txt"),
            "full_queue": rel(run_dir / "sidecars" / "condor_full_queue.txt"),
        },
    }
    (run_dir / "campaign_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (run_dir / "README.md").write_text(
        "# Final DLS3D Prompt-Fraction Template Campaign - 2026-06-25\n\n"
        "This package builds the final-source DLS3D histograms needed for the prompt-fraction "
        "fit gate.  It uses the existing final canonical data skims and the official Twiki "
        "2024 forced-D0 forest files.  It does not reforest.\n\n"
        f"- Final data files: {len(data_files)}\n"
        f"- Official MC files: {len(mc_files)}\n"
        f"- Chunks planned: {len(chunks)} ({dict(sorted(mode_counts.items()))})\n"
        f"- Remote package directory: `{remote_package_dir}`\n"
        f"- EOS output base: `{output_base}`\n\n"
        "Submit flow on lxplus:\n\n"
        "1. Stage the package and proxy.\n"
        "2. `condor_submit condor_probe.sub`\n"
        "3. Inspect the probe JSON files.\n"
        "4. `condor_submit condor_full.sub`\n"
        "5. `python3 harvest_final_dls3d_prompt_fraction_condor.py --merge-histograms`\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=RUN_DIR)
    parser.add_argument("--data-manifest", type=Path, default=FINAL_DATA_MANIFEST)
    parser.add_argument("--mc-file-bins", type=Path, default=MC_FILE_BINS)
    parser.add_argument("--data-chunk-size", type=int, default=DEFAULT_DATA_CHUNK_SIZE)
    parser.add_argument("--mc-chunk-size", type=int, default=DEFAULT_MC_CHUNK_SIZE)
    parser.add_argument("--remote-package-dir", default=DEFAULT_REMOTE_PACKAGE_DIR)
    parser.add_argument("--output-base", default=DEFAULT_EOS_OUTPUT_BASE)
    parser.add_argument("--request-cpus", type=int, default=2)
    parser.add_argument("--request-memory", default="4GB")
    parser.add_argument("--request-disk", default="4GB")
    parser.add_argument("--job-flavour", default="tomorrow")
    args = parser.parse_args()

    run_dir = args.run_dir if args.run_dir.is_absolute() else WORKDIR / args.run_dir
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "logs").mkdir(exist_ok=True)
    (run_dir / "sidecars" / "chunks").mkdir(parents=True, exist_ok=True)

    data_files = read_manifest(args.data_manifest)
    mc_files = mc_unique_files(args.mc_file_bins)
    data_chunks = write_data_chunks(
        run_dir=run_dir,
        root_paths=data_files,
        chunk_size=args.data_chunk_size,
        output_base=args.output_base,
        start_chunk_index=0,
    )
    mc_chunks = write_mc_chunks(
        run_dir=run_dir,
        mc_rows=mc_files,
        chunk_size=args.mc_chunk_size,
        output_base=args.output_base,
        start_chunk_index=len(data_chunks),
    )
    chunks = data_chunks + mc_chunks
    write_csv(run_dir / "sidecars" / "chunk_manifest.csv", chunks, CHUNK_MANIFEST_COLUMNS)

    probe_rows = data_chunks[:1]
    first_by_source: dict[str, dict[str, Any]] = {}
    for row in mc_chunks:
        first_by_source.setdefault(row["source_id"], row)
    probe_rows.extend(first_by_source[source_id] for source_id in sorted(first_by_source))
    write_queue(run_dir / "sidecars" / "condor_probe_queue.txt", probe_rows)
    write_queue(run_dir / "sidecars" / "condor_full_queue.txt", chunks)
    write_submit(
        path=run_dir / "condor_probe.sub",
        queue_rel=Path("sidecars") / "condor_probe_queue.txt",
        label="probe",
        remote_package_dir=args.remote_package_dir,
        request_cpus=args.request_cpus,
        request_memory=args.request_memory,
        request_disk=args.request_disk,
        job_flavour=args.job_flavour,
    )
    write_submit(
        path=run_dir / "condor_full.sub",
        queue_rel=Path("sidecars") / "condor_full_queue.txt",
        label="full",
        remote_package_dir=args.remote_package_dir,
        request_cpus=args.request_cpus,
        request_memory=args.request_memory,
        request_disk=args.request_disk,
        job_flavour=args.job_flavour,
    )
    write_executables(run_dir=run_dir, output_base=args.output_base, remote_package_dir=args.remote_package_dir)
    write_docs(
        run_dir=run_dir,
        data_files=data_files,
        mc_files=mc_files,
        chunks=chunks,
        data_chunk_size=args.data_chunk_size,
        mc_chunk_size=args.mc_chunk_size,
        output_base=args.output_base,
        remote_package_dir=args.remote_package_dir,
        request_cpus=args.request_cpus,
    )
    print((run_dir / "campaign_summary.json").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
