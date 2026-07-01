#!/usr/bin/env python3
"""Prepare the HYDJET hadronic-contamination Condor campaign."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "hydjet_contamination_condor_2026-06-25"
DERIVED = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15" / "derived_datasets"
DATASET_AUDIT = DERIVED / "figure019_hydjet_dataset_readiness_audit.csv"
GENHI_PROBE = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15" / "branch_probes" / "hydjet_genhi_first20_probe.json"
DEFAULT_FILE_MANIFEST = RUN_DIR / "sidecars" / "hydjet_winter24_nopu_miniaodsim_files.txt"
WORKER = WORKDIR / "scripts" / "hydjet_contamination_event_worker.py"
HARVESTER = WORKDIR / "scripts" / "harvest_hydjet_contamination_condor.py"

ACCEPTED_DATASET = (
    "/Hydjet_MinBias_TuneCELLO_5p36TeV_pythia8/"
    "HINPbPbWinter24MiniAOD-NoPU_141X_mcRun3_2024_realistic_HI_v14-v2/"
    "MINIAODSIM"
)
DEFAULT_REMOTE_PACKAGE_DIR = "/afs/cern.ch/user/t/tewaldjr/private/d0_upc_hydjet_contamination_20260625"
DEFAULT_EOS_OUTPUT_BASE = "/eos/user/t/tewaldjr/d0_upc_2023/hydjet_contamination_20260625"
DEFAULT_CMSSW_SRC = "/afs/cern.ch/user/t/tewaldjr/crab_status_area/CMSSW_14_1_7/src"

CHUNK_COLUMNS = ["chunk_id", "dataset", "file_index", "store_path", "root_path"]
CHUNK_MANIFEST_COLUMNS = [
    "chunk_id",
    "chunk_index",
    "chunk_csv",
    "first_file_index",
    "last_file_index",
    "files",
    "output_json",
    "output_csv",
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


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_manifest(path: Path) -> list[str]:
    files = []
    with path.open() as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            files.append(line)
    if not files:
        raise ValueError(f"empty manifest: {path}")
    return files


def accepted_dataset_row(dataset: str) -> dict[str, str]:
    rows = [row for row in read_csv(DATASET_AUDIT) if row.get("dataset") == dataset]
    if not rows:
        raise ValueError(f"accepted dataset not found in {DATASET_AUDIT}: {dataset}")
    return rows[0]


def xrootd_path(store_path: str) -> str:
    if store_path.startswith("root://"):
        return store_path
    return "root://cms-xrd-global.cern.ch/" + store_path


def chunked(items: list[str], size: int) -> list[list[str]]:
    return [items[index : index + size] for index in range(0, len(items), size)]


def write_chunks(run_dir: Path, dataset: str, files: list[str], chunk_size: int, output_base: str) -> list[dict[str, Any]]:
    manifest_rows: list[dict[str, Any]] = []
    for chunk_index, subset in enumerate(chunked(files, chunk_size)):
        chunk_id = f"hydjet_{chunk_index:05d}"
        first_index = chunk_index * chunk_size
        chunk_rel = Path("sidecars") / "chunks" / f"{chunk_id}.csv"
        rows = []
        for offset, store_path in enumerate(subset):
            file_index = first_index + offset
            rows.append(
                {
                    "chunk_id": chunk_id,
                    "dataset": dataset,
                    "file_index": file_index,
                    "store_path": store_path,
                    "root_path": xrootd_path(store_path),
                }
            )
        write_csv(run_dir / chunk_rel, rows, CHUNK_COLUMNS)
        manifest_rows.append(
            {
                "chunk_id": chunk_id,
                "chunk_index": chunk_index,
                "chunk_csv": str(chunk_rel),
                "first_file_index": first_index,
                "last_file_index": first_index + len(subset) - 1,
                "files": len(subset),
                "output_json": f"{output_base}/results/{chunk_id}.json",
                "output_csv": f"{output_base}/events/{chunk_id}.csv",
                "status": "planned",
            }
        )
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
        f'environment = "CAMPAIGN_DIR={remote_package_dir}"\n'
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
    cmssw_src: str,
    max_events: int,
) -> None:
    shutil.copy2(WORKER, run_dir / WORKER.name)
    shutil.copy2(HARVESTER, run_dir / HARVESTER.name)
    (run_dir / "run_chunk.sh").write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "CHUNK_CSV=${1:?chunk csv path required}\n"
        "BASE_DIR=${CAMPAIGN_DIR:-$(pwd)}\n"
        "if [[ ${CHUNK_CSV} != /* ]]; then\n"
        "  CHUNK_CSV=${BASE_DIR}/${CHUNK_CSV}\n"
        "fi\n"
        "CHUNK_ID=$(basename \"${CHUNK_CSV}\" .csv)\n"
        f"OUTPUT_JSON={output_base}/results/${{CHUNK_ID}}.json\n"
        f"OUTPUT_CSV={output_base}/events/${{CHUNK_ID}}.csv\n"
        "mkdir -p \"$(dirname \"${OUTPUT_JSON}\")\" \"$(dirname \"${OUTPUT_CSV}\")\"\n"
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true\n"
        f"cd \"${{HYDJET_CMSSW_SRC:-{cmssw_src}}}\"\n"
        "eval \"$(scram runtime -sh)\"\n"
        "ROOT_LIB=$(root-config --libdir)\n"
        "GCC_LIB=/cvmfs/cms.cern.ch/el9_amd64_gcc12/external/gcc/12.3.1-40d504be6370b5a30e3947a6e575ca28/lib64\n"
        "CLHEP_INC=/cvmfs/cms.cern.ch/el9_amd64_gcc12/external/clhep/2.4.7.1-f14ab48632c31ebed848ba837f87e082/include\n"
        "TBB_INC=/cvmfs/cms.cern.ch/el9_amd64_gcc12/external/tbb/v2021.9.0-0e8357ac42f036c179b83ab9d497426b/include\n"
        "export PYTHONPATH=\"${ROOT_LIB}:${PYTHONPATH:-}\"\n"
        "export LD_LIBRARY_PATH=\"${GCC_LIB}:${ROOT_LIB}:${LD_LIBRARY_PATH:-}\"\n"
        "export ROOT_INCLUDE_PATH=\"${CMSSW_BASE}/src:${CMSSW_RELEASE_BASE}/src:${CLHEP_INC}:${TBB_INC}:${ROOT_INCLUDE_PATH:-}\"\n"
        "export X509_USER_PROXY=${X509_USER_PROXY:-${BASE_DIR}/runtime/x509up_voms_proxy}\n"
        "python3 \"${BASE_DIR}/hydjet_contamination_event_worker.py\" \\\n"
        "  --chunk-csv \"${CHUNK_CSV}\" \\\n"
        "  --output-json \"${OUTPUT_JSON}\" \\\n"
        "  --output-csv \"${OUTPUT_CSV}\" \\\n"
        f"  --max-events {max_events}\n"
    )
    (run_dir / "run_chunk.sh").chmod(0o755)
    (run_dir / "stage_to_lxplus.sh").write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "LOCAL_DIR=$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\n"
        f"REMOTE_DIR={remote_package_dir}\n"
        f"OUTPUT_BASE={output_base}\n"
        "ssh tewaldjr@lxplus.cern.ch \"mkdir -p ${REMOTE_DIR}/runtime ${OUTPUT_BASE}/results ${OUTPUT_BASE}/events ${OUTPUT_BASE}/logs\"\n"
        "rsync -av --delete \"${LOCAL_DIR}/\" \"tewaldjr@lxplus.cern.ch:${REMOTE_DIR}/\"\n"
        "ssh tewaldjr@lxplus.cern.ch \"mkdir -p ${REMOTE_DIR}/runtime ${OUTPUT_BASE}/results ${OUTPUT_BASE}/events ${OUTPUT_BASE}/logs; proxy_path=\\${X509_USER_PROXY:-\\$(voms-proxy-info --path 2>/dev/null || echo /tmp/x509up_u\\$(id -u))}; cp \\\"\\${proxy_path}\\\" ${REMOTE_DIR}/runtime/x509up_voms_proxy && chmod 600 ${REMOTE_DIR}/runtime/x509up_voms_proxy || true\"\n"
        "echo \"Staged to ${REMOTE_DIR}\"\n"
    )
    (run_dir / "stage_to_lxplus.sh").chmod(0o755)


def write_docs(
    *,
    run_dir: Path,
    dataset: str,
    dataset_row: dict[str, str],
    files: list[str],
    chunks: list[dict[str, Any]],
    chunk_size: int,
    output_base: str,
    remote_package_dir: str,
    cmssw_src: str,
    max_events: int,
) -> None:
    accepted = {
        "status": "accepted_for_hydjet_contamination_event_loop",
        "accepted_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": dataset,
        "reason": (
            "Winter24 official HYDJET TuneCELLO NoPU MINIAODSIM sample matching the 2024 "
            "Run-3 PbPb MC campaign used for the source readiness probe."
        ),
        "dataset_audit_row": dataset_row,
        "source_audit": rel(DATASET_AUDIT),
        "source_probe": rel(GENHI_PROBE),
    }
    (run_dir / "accepted_hydjet_dataset.json").write_text(json.dumps(accepted, indent=2, sort_keys=True) + "\n")

    summary = {
        "status": "prepared_not_submitted",
        "purpose": "HYDJET hadronic-contamination GenHI and event-selection proxy cutflow",
        "accepted_dataset": dataset,
        "accepted_dataset_events_from_das_audit": int(dataset_row.get("n_events", 0)),
        "accepted_dataset_files_from_das_audit": int(dataset_row.get("n_files", 0)),
        "file_manifest": rel(DEFAULT_FILE_MANIFEST) if DEFAULT_FILE_MANIFEST.exists() else "",
        "file_manifest_sha256": sha256(DEFAULT_FILE_MANIFEST) if DEFAULT_FILE_MANIFEST.exists() else "",
        "file_manifest_store_path_sha256": list_sha(files),
        "file_count": len(files),
        "chunk_size": chunk_size,
        "chunks_planned": len(chunks),
        "max_events_per_file": max_events,
        "output_base": output_base,
        "remote_package_dir": remote_package_dir,
        "cmssw_src": cmssw_src,
        "promotion_status": "hydjet_event_loop_prepared_not_final_contamination_correction",
        "remaining_promotion_gates_after_run": [
            "validate that the HF/ZDC/trigger proxy corresponds to the final UPC event selection",
            "derive the hadronic-contamination normalization and bias treatment",
            "assign the systematic uncertainty and decide whether it is a correction or upper-bound nuisance",
            "attach the D0-yield contamination result to the final correction stack",
        ],
        "outputs": {
            "run_dir": rel(run_dir),
            "accepted_dataset_json": rel(run_dir / "accepted_hydjet_dataset.json"),
            "chunk_manifest": rel(run_dir / "sidecars" / "chunk_manifest.csv"),
            "probe_submit": rel(run_dir / "condor_probe.sub"),
            "full_submit": rel(run_dir / "condor_full.sub"),
            "probe_queue": rel(run_dir / "sidecars" / "condor_probe_queue.txt"),
            "full_queue": rel(run_dir / "sidecars" / "condor_full_queue.txt"),
        },
    }
    (run_dir / "campaign_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    mode_counts = Counter({"hydjet": len(chunks)})
    (run_dir / "README.md").write_text(
        "# HYDJET Hadronic-Contamination Campaign - 2026-06-25\n\n"
        "This package runs a full HYDJET MINIAODSIM event loop for the hadronic-contamination "
        "blocker.  It freezes the Winter24 NoPU HYDJET TuneCELLO sample, extracts GenHI b/Ncoll "
        "variables, and records conservative event-selection proxy inputs from available MINIAOD "
        "collections.  It does not by itself promote a final D0-yield contamination correction.\n\n"
        f"- Accepted dataset: `{dataset}`\n"
        f"- Files: {len(files)}\n"
        f"- Chunks planned: {len(chunks)} ({dict(mode_counts)})\n"
        f"- Remote package directory: `{remote_package_dir}`\n"
        f"- EOS output base: `{output_base}`\n"
        f"- CMSSW source area: `{cmssw_src}`\n\n"
        "Submit flow on lxplus:\n\n"
        "1. `./stage_to_lxplus.sh`\n"
        "2. `cd "
        f"{remote_package_dir}`\n"
        "3. `condor_submit condor_probe.sub`\n"
        "4. Inspect the probe JSON/CSV in the EOS output directory.\n"
        "5. `condor_submit condor_full.sub`\n"
        "6. Copy or read the EOS result JSONs, then run `python3 harvest_hydjet_contamination_condor.py`.\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=RUN_DIR)
    parser.add_argument("--dataset", default=ACCEPTED_DATASET)
    parser.add_argument("--file-manifest", type=Path, default=DEFAULT_FILE_MANIFEST)
    parser.add_argument("--chunk-size", type=int, default=1)
    parser.add_argument("--remote-package-dir", default=DEFAULT_REMOTE_PACKAGE_DIR)
    parser.add_argument("--output-base", default=DEFAULT_EOS_OUTPUT_BASE)
    parser.add_argument("--cmssw-src", default=DEFAULT_CMSSW_SRC)
    parser.add_argument("--request-cpus", type=int, default=1)
    parser.add_argument("--request-memory", default="3GB")
    parser.add_argument("--request-disk", default="2GB")
    parser.add_argument("--job-flavour", default="workday")
    parser.add_argument("--max-events", type=int, default=0)
    args = parser.parse_args()

    run_dir = args.run_dir.resolve()
    (run_dir / "sidecars" / "chunks").mkdir(parents=True, exist_ok=True)
    (run_dir / "logs").mkdir(parents=True, exist_ok=True)
    files = read_manifest(args.file_manifest.resolve())
    dataset_row = accepted_dataset_row(args.dataset)
    chunks = write_chunks(run_dir, args.dataset, files, args.chunk_size, args.output_base)
    write_csv(run_dir / "sidecars" / "chunk_manifest.csv", chunks, CHUNK_MANIFEST_COLUMNS)
    write_queue(run_dir / "sidecars" / "condor_probe_queue.txt", chunks[:1])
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
    write_executables(
        run_dir=run_dir,
        output_base=args.output_base,
        remote_package_dir=args.remote_package_dir,
        cmssw_src=args.cmssw_src,
        max_events=args.max_events,
    )
    manifest_copy = run_dir / "sidecars" / args.file_manifest.name
    if args.file_manifest.resolve() != manifest_copy.resolve():
        shutil.copy2(args.file_manifest.resolve(), manifest_copy)
    write_docs(
        run_dir=run_dir,
        dataset=args.dataset,
        dataset_row=dataset_row,
        files=files,
        chunks=chunks,
        chunk_size=args.chunk_size,
        output_base=args.output_base,
        remote_package_dir=args.remote_package_dir,
        cmssw_src=args.cmssw_src,
        max_events=args.max_events,
    )
    print(json.dumps(json.loads((run_dir / "campaign_summary.json").read_text()), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
