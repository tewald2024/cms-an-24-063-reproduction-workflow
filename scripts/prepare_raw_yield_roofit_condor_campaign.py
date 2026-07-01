#!/usr/bin/env python3
"""Prepare an HTCondor campaign for final raw-yield mass histograms."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "raw_yield_roofit_condor_2026-06-25"
FINAL_MANIFEST = WORKDIR / "output" / "analysis_note" / "vanderbilt_canonical_skim_latest_final_root_manifest.txt"
FINAL_STACK = WORKDIR / "output" / "analysis_note" / "final_correction_stack_scaffold.csv"
WORKER = WORKDIR / "scripts" / "raw_yield_condor_hist_worker.py"
RDF_RUNNER = WORKDIR / "scripts" / "run_d0_roofit_raw_yield_workspaces_rdf.py"
ROOFIT_RUNNER = WORKDIR / "scripts" / "run_d0_roofit_raw_yield_workspaces.py"
HARVESTER = WORKDIR / "scripts" / "harvest_raw_yield_roofit_condor_campaign.py"

DEFAULT_REMOTE_PACKAGE_DIR = "/afs/cern.ch/user/t/tewaldjr/private/d0_upc_raw_yield_roofit_20260625"
DEFAULT_EOS_OUTPUT_BASE = "/eos/user/t/tewaldjr/d0_upc_2023/raw_yield_roofit_20260625"
DEFAULT_CHUNK_SIZE = 50

CHUNK_COLUMNS = ["chunk_id", "file_index", "root_path"]
CHUNK_MANIFEST_COLUMNS = [
    "chunk_id",
    "chunk_index",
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


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def read_manifest(path: Path) -> list[str]:
    with path.open() as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_chunks(run_dir: Path, root_paths: list[str], chunk_size: int, output_base: str) -> list[dict[str, Any]]:
    chunk_dir = run_dir / "sidecars" / "chunks"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    manifest_rows: list[dict[str, Any]] = []
    for chunk_index in range(math.ceil(len(root_paths) / chunk_size)):
        chunk_id = f"chunk_{chunk_index:05d}"
        start = chunk_index * chunk_size
        subset = root_paths[start : start + chunk_size]
        chunk_rel = Path("sidecars") / "chunks" / f"{chunk_id}.csv"
        chunk_path = run_dir / chunk_rel
        chunk_rows = [
            {"chunk_id": chunk_id, "file_index": start + offset, "root_path": path}
            for offset, path in enumerate(subset)
        ]
        write_csv(chunk_path, chunk_rows, CHUNK_COLUMNS)
        manifest_rows.append(
            {
                "chunk_id": chunk_id,
                "chunk_index": chunk_index,
                "chunk_csv": str(chunk_rel),
                "first_file_index": start,
                "last_file_index": start + len(subset) - 1,
                "files": len(subset),
                "output_root": f"{output_base}/histograms/{chunk_id}.raw_yield_hist.root",
                "output_json": f"{output_base}/results/{chunk_id}.json",
                "status": "planned",
            }
        )
    write_csv(run_dir / "sidecars" / "chunk_manifest.csv", manifest_rows, CHUNK_MANIFEST_COLUMNS)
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
        f'environment = "CAMPAIGN_DIR={remote_package_dir} RAW_YIELD_THREADS={request_cpus}"\n'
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
    selection: str,
) -> None:
    shutil.copy2(WORKER, run_dir / "raw_yield_condor_hist_worker.py")
    shutil.copy2(RDF_RUNNER, run_dir / "run_d0_roofit_raw_yield_workspaces_rdf.py")
    shutil.copy2(ROOFIT_RUNNER, run_dir / "run_d0_roofit_raw_yield_workspaces.py")
    shutil.copy2(HARVESTER, run_dir / "harvest_raw_yield_roofit_condor_campaign.py")
    shutil.copy2(FINAL_STACK, run_dir / "final_correction_stack_scaffold.csv")
    shutil.copy2(FINAL_MANIFEST, run_dir / "vanderbilt_canonical_skim_latest_final_root_manifest.txt")
    (run_dir / "run_chunk.sh").write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "CHUNK_CSV=${1:?chunk csv path required}\n"
        "BASE_DIR=${CAMPAIGN_DIR:-$(pwd)}\n"
        "if [[ ${CHUNK_CSV} != /* ]]; then\n"
        "  CHUNK_CSV=${BASE_DIR}/${CHUNK_CSV}\n"
        "fi\n"
        "CHUNK_ID=$(basename \"${CHUNK_CSV}\" .csv)\n"
        f"OUTPUT_ROOT={output_base}/histograms/${{CHUNK_ID}}.raw_yield_hist.root\n"
        f"OUTPUT_JSON={output_base}/results/${{CHUNK_ID}}.json\n"
        "mkdir -p \"$(dirname \"${OUTPUT_ROOT}\")\" \"$(dirname \"${OUTPUT_JSON}\")\"\n"
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true\n"
        "python3 \"${BASE_DIR}/raw_yield_condor_hist_worker.py\" \\\n"
        "  --chunk-csv \"${CHUNK_CSV}\" \\\n"
        "  --final-stack \"${BASE_DIR}/final_correction_stack_scaffold.csv\" \\\n"
        "  --output-root \"${OUTPUT_ROOT}\" \\\n"
        "  --output-json \"${OUTPUT_JSON}\" \\\n"
        f"  --selection {selection} \\\n"
        "  --eos-xrootd-prefix root://eosuser.cern.ch/ \\\n"
        "  --threads \"${RAW_YIELD_THREADS:-2}\"\n"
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
        "echo \"Before submit, stage a valid proxy on lxplus:\"\n"
        "echo \"  cp \\${X509_USER_PROXY:-/tmp/x509up_u\\$(id -u)} ${REMOTE}/runtime/x509up_voms_proxy && chmod 600 ${REMOTE}/runtime/x509up_voms_proxy\"\n"
        "echo \"Probe submit: cd ${REMOTE} && condor_submit condor_probe.sub\"\n"
        "echo \"Full submit after probe review: cd ${REMOTE} && condor_submit condor_full.sub\"\n"
    )
    (run_dir / "stage_to_lxplus.sh").chmod(0o755)


def write_docs(
    *,
    run_dir: Path,
    root_paths: list[str],
    chunks: list[dict[str, Any]],
    chunk_size: int,
    output_base: str,
    remote_package_dir: str,
    selection: str,
    request_cpus: int,
) -> None:
    (run_dir / "README.md").write_text(
        "# Raw-Yield RooFit Histogram Condor Campaign - 2026-06-25\n\n"
        "This package fills final-bin D0 mass histograms from the Vanderbilt data-canonical "
        "skim manifest.  It does not promote raw-yield numbers; promotion still requires "
        "the merged RooFit package, accepted swapped templates, toys/bootstrap, and "
        "systematic refits.\n\n"
        f"- Input ROOT files: {len(root_paths)}\n"
        f"- Chunk size: {chunk_size} files/job\n"
        f"- Chunks planned: {len(chunks)}\n"
        f"- Selection branch: `{selection}`\n"
        f"- Request CPUs: {request_cpus}\n"
        f"- Remote package directory: `{remote_package_dir}`\n"
        f"- EOS output base: `{output_base}`\n\n"
        "Submit flow:\n\n"
        "1. `./stage_to_lxplus.sh`\n"
        "2. On lxplus, stage a valid proxy to `runtime/x509up_voms_proxy`.\n"
        "3. `condor_submit condor_probe.sub`\n"
        "4. Review the first JSON/root histogram output.\n"
        "5. `condor_submit condor_full.sub`\n"
        "6. While running or after completion, audit the campaign:\n"
        "   `python3 harvest_raw_yield_roofit_condor_campaign.py`\n"
        "7. Once all chunks are ready, build the workspace package:\n"
        "   `python3 harvest_raw_yield_roofit_condor_campaign.py --build-workspaces`\n"
    )
    summary = {
        "status": "prepared_not_submitted",
        "input_root_files": len(root_paths),
        "chunk_size": chunk_size,
        "chunks_planned": len(chunks),
        "selection": selection,
        "output_base": output_base,
        "remote_package_dir": remote_package_dir,
        "source_manifest": rel(FINAL_MANIFEST),
        "source_manifest_sha256": sha256(FINAL_MANIFEST),
        "final_stack": rel(FINAL_STACK),
        "final_stack_sha256": sha256(FINAL_STACK),
        "outputs": {
            "run_dir": rel(run_dir),
            "chunk_manifest": rel(run_dir / "sidecars" / "chunk_manifest.csv"),
            "probe_submit": rel(run_dir / "condor_probe.sub"),
            "full_submit": rel(run_dir / "condor_full.sub"),
            "stage_script": rel(run_dir / "stage_to_lxplus.sh"),
        },
    }
    (run_dir / "campaign_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=RUN_DIR)
    parser.add_argument("--final-manifest", type=Path, default=FINAL_MANIFEST)
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    parser.add_argument("--remote-package-dir", default=DEFAULT_REMOTE_PACKAGE_DIR)
    parser.add_argument("--output-base", default=DEFAULT_EOS_OUTPUT_BASE)
    parser.add_argument("--selection", choices=["recommended", "contract"], default="recommended")
    parser.add_argument("--request-cpus", type=int, default=2)
    parser.add_argument("--request-memory", default="4GB")
    parser.add_argument("--request-disk", default="2GB")
    parser.add_argument("--job-flavour", default="tomorrow")
    args = parser.parse_args()

    run_dir = args.run_dir if args.run_dir.is_absolute() else WORKDIR / args.run_dir
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "logs").mkdir(exist_ok=True)
    root_paths = read_manifest(args.final_manifest)
    chunks = write_chunks(run_dir, root_paths, args.chunk_size, args.output_base)
    write_queue(run_dir / "sidecars" / "condor_probe_queue.txt", chunks[:1])
    write_queue(run_dir / "sidecars" / "condor_full_queue.txt", chunks)
    write_submit(
        path=run_dir / "condor_probe.sub",
        queue_rel=Path("sidecars") / "condor_probe_queue.txt",
        label="condor_probe",
        remote_package_dir=args.remote_package_dir,
        request_cpus=args.request_cpus,
        request_memory=args.request_memory,
        request_disk=args.request_disk,
        job_flavour=args.job_flavour,
    )
    write_submit(
        path=run_dir / "condor_full.sub",
        queue_rel=Path("sidecars") / "condor_full_queue.txt",
        label="condor_full",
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
        selection=args.selection,
    )
    write_docs(
        run_dir=run_dir,
        root_paths=root_paths,
        chunks=chunks,
        chunk_size=args.chunk_size,
        output_base=args.output_base,
        remote_package_dir=args.remote_package_dir,
        selection=args.selection,
        request_cpus=args.request_cpus,
    )
    print((run_dir / "campaign_summary.json").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
