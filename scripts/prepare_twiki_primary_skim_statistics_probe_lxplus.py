#!/usr/bin/env python3
"""Prepare a self-contained lxplus package for the Twiki primary skim probe."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = WORKDIR / "master_agent" / "twiki_primary_skim_probe_2026-06-26"
DEFAULT_REMOTE_DIR = "/afs/cern.ch/user/t/tewaldjr/private/d0_upc_twiki_primary_skim_probe_20260626"
DEFAULT_MANIFEST = WORKDIR / "output" / "analysis_note" / "twiki_primary_data_skim_manifest.txt"
DEFAULT_FINAL_STACK = WORKDIR / "output" / "analysis_note" / "final_correction_stack_scaffold.csv"

FILES_TO_STAGE = [
    WORKDIR / "scripts" / "probe_twiki_primary_skim_statistics.py",
    WORKDIR / "scripts" / "run_twiki_primary_raw_yield_histograms_rdf.py",
    WORKDIR / "scripts" / "run_d0_roofit_raw_yield_workspaces_rdf.py",
    WORKDIR / "scripts" / "run_d0_roofit_raw_yield_workspaces.py",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def copy_inputs(run_dir: Path, manifest: Path, final_stack: Path) -> dict[str, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    outputs: dict[str, str] = {}
    for path in FILES_TO_STAGE:
        target = run_dir / path.name
        shutil.copy2(path, target)
        outputs[path.name] = sha256(target)
    manifest_target = run_dir / "twiki_primary_data_skim_manifest.txt"
    stack_target = run_dir / "final_correction_stack_scaffold.csv"
    shutil.copy2(manifest, manifest_target)
    shutil.copy2(final_stack, stack_target)
    outputs[manifest_target.name] = sha256(manifest_target)
    outputs[stack_target.name] = sha256(stack_target)
    return outputs


def write_run_scripts(run_dir: Path, remote_dir: str) -> None:
    run_probe = run_dir / "run_probe.sh"
    run_probe.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "BASE_DIR=$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\n"
        "MAX_FILES=${MAX_FILES:-2}\n"
        "MAX_EVENTS_PER_FILE=${MAX_EVENTS_PER_FILE:-200000}\n"
        "OUTPUT_DIR=${OUTPUT_DIR:-${BASE_DIR}/outputs/probe_${MAX_FILES}files_${MAX_EVENTS_PER_FILE}events}\n"
        "mkdir -p \"${OUTPUT_DIR}\"\n"
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true\n"
        "python3 \"${BASE_DIR}/probe_twiki_primary_skim_statistics.py\" \\\n"
        "  --input-manifest \"${BASE_DIR}/twiki_primary_data_skim_manifest.txt\" \\\n"
        "  --final-stack \"${BASE_DIR}/final_correction_stack_scaffold.csv\" \\\n"
        "  --output-dir \"${OUTPUT_DIR}\" \\\n"
        "  --max-files \"${MAX_FILES}\" \\\n"
        "  --max-events-per-file \"${MAX_EVENTS_PER_FILE}\" \\\n"
        "  --progress-every-files 1\n"
    )
    run_probe.chmod(0o755)

    raw_yield_smoke = run_dir / "run_raw_yield_smoke.sh"
    raw_yield_smoke.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "BASE_DIR=$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\n"
        "MAX_FILES=${MAX_FILES:-1}\n"
        "MAX_EVENTS=${MAX_EVENTS:-50000}\n"
        "OUTPUT_DIR=${OUTPUT_DIR:-${BASE_DIR}/outputs/raw_yield_smoke_${MAX_FILES}files_${MAX_EVENTS}events}\n"
        "mkdir -p \"${OUTPUT_DIR}\"\n"
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true\n"
        "python3 \"${BASE_DIR}/run_d0_roofit_raw_yield_workspaces.py\" \\\n"
        "  --input-manifest \"${BASE_DIR}/twiki_primary_data_skim_manifest.txt\" \\\n"
        "  --final-stack \"${BASE_DIR}/final_correction_stack_scaffold.csv\" \\\n"
        "  --output-dir \"${OUTPUT_DIR}\" \\\n"
        "  --max-files \"${MAX_FILES}\" \\\n"
        "  --max-events \"${MAX_EVENTS}\" \\\n"
        "  --selection nominal \\\n"
        "  --dataset-label twiki_primary_full_d0_skim_smoke \\\n"
        "  --input-status accepted_official_twiki_primary_data_d0_skim \\\n"
        "  --progress-every-files 1\n"
    )
    raw_yield_smoke.chmod(0o755)

    rdf_hist = run_dir / "run_primary_rdf_histograms.sh"
    rdf_hist.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "BASE_DIR=$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\n"
        "MAX_FILES=${MAX_FILES:-2}\n"
        "CHUNK_SIZE=${CHUNK_SIZE:-1}\n"
        "THREADS=${THREADS:-4}\n"
        "SELECTION=${SELECTION:-nominal}\n"
        "SKIP_WORKSPACES=${SKIP_WORKSPACES:-0}\n"
        "OUTPUT_DIR=${OUTPUT_DIR:-${BASE_DIR}/outputs/primary_rdf_${SELECTION}_${MAX_FILES}files}\n"
        "mkdir -p \"${OUTPUT_DIR}\"\n"
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true\n"
        "EXTRA=()\n"
        "if [[ ${SKIP_WORKSPACES} == 1 ]]; then\n"
        "  EXTRA+=(--skip-workspaces)\n"
        "fi\n"
        "python3 \"${BASE_DIR}/run_twiki_primary_raw_yield_histograms_rdf.py\" \\\n"
        "  --input-manifest \"${BASE_DIR}/twiki_primary_data_skim_manifest.txt\" \\\n"
        "  --final-stack \"${BASE_DIR}/final_correction_stack_scaffold.csv\" \\\n"
        "  --output-dir \"${OUTPUT_DIR}\" \\\n"
        "  --max-files \"${MAX_FILES}\" \\\n"
        "  --selection \"${SELECTION}\" \\\n"
        "  --chunk-size \"${CHUNK_SIZE}\" \\\n"
        "  --threads \"${THREADS}\" \\\n"
        "  \"${EXTRA[@]}\"\n"
    )
    rdf_hist.chmod(0o755)

    stage = run_dir / "stage_to_lxplus.sh"
    stage.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "LOCAL_DIR=$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\n"
        f"REMOTE_DIR={remote_dir}\n"
        "ssh tewaldjr@lxplus.cern.ch \"mkdir -p ${REMOTE_DIR}\"\n"
        "rsync -av --delete \"${LOCAL_DIR}/\" \"tewaldjr@lxplus.cern.ch:${REMOTE_DIR}/\"\n"
        "echo \"Staged Twiki primary skim probe to ${REMOTE_DIR}\"\n"
        "echo \"Run on lxplus: cd ${REMOTE_DIR} && ./run_probe.sh\"\n"
        "echo \"Full uncapped scan: cd ${REMOTE_DIR} && MAX_FILES=20 MAX_EVENTS_PER_FILE=0 OUTPUT_DIR=${REMOTE_DIR}/outputs/full_20files ./run_probe.sh\"\n"
        "echo \"Raw-yield smoke after probe: cd ${REMOTE_DIR} && ./run_raw_yield_smoke.sh\"\n"
        "echo \"RDF raw-yield histograms: cd ${REMOTE_DIR} && ./run_primary_rdf_histograms.sh\"\n"
    )
    stage.chmod(0o755)


def write_readme(run_dir: Path, remote_dir: str) -> None:
    (run_dir / "README.md").write_text(
        "# Twiki Primary D0 Skim Statistics Probe\n\n"
        "This package checks whether the full Twiki primary HIForward skim family fixes "
        "the sparse raw-yield statistics seen in the merged `isL1ZDCOr_microt` file.\n\n"
        "It uses the same final correction-stack bins and the same topology/trigger "
        "helper logic as the current RooFit raw-yield runner.\n\n"
        "## Files\n\n"
        "- `twiki_primary_data_skim_manifest.txt`: 20 official Twiki primary D0 skims.\n"
        "- `final_correction_stack_scaffold.csv`: final 18-bin analysis definition.\n"
        "- `probe_twiki_primary_skim_statistics.py`: schema/trigger/candidate-count probe.\n"
        "- `run_twiki_primary_raw_yield_histograms_rdf.py`: fast primary-skim histogram/workspace runner.\n"
        "- `run_d0_roofit_raw_yield_workspaces.py`: shared topology/trigger/bin helpers and raw-yield smoke runner.\n\n"
        "## lxplus Flow\n\n"
        "From the local workspace:\n\n"
        "```bash\n"
        "./stage_to_lxplus.sh\n"
        "```\n\n"
        "On lxplus:\n\n"
        "```bash\n"
        f"cd {remote_dir}\n"
        "./run_probe.sh\n"
        "```\n\n"
        "The quick default probes 2 files and 200k events/file.  If schema and counts look "
        "reasonable, run the full uncapped scan:\n\n"
        "```bash\n"
        f"cd {remote_dir}\n"
        "MAX_FILES=20 MAX_EVENTS_PER_FILE=0 OUTPUT_DIR=${PWD}/outputs/full_20files ./run_probe.sh\n"
        "```\n\n"
        "Key outputs are `twiki_primary_skim_statistics_probe_summary.json` and "
        "`twiki_primary_skim_statistics_probe_bin_counts.csv` in the selected output dir.\n"
        "\n"
        "After the probe confirms the schema and counts, run a small RooFit raw-yield smoke test:\n\n"
        "```bash\n"
        f"cd {remote_dir}\n"
        "./run_raw_yield_smoke.sh\n"
        "```\n\n"
        "That smoke test uses one file and 50k events by default.  It should not be promoted; "
        "it is only an integration check before deciding whether to run the full manifest "
        "directly or split it into Condor chunks.\n"
        "\n"
        "The practical full-statistics path is the RDF runner.  Quick validation:\n\n"
        "```bash\n"
        f"cd {remote_dir}\n"
        "./run_primary_rdf_histograms.sh\n"
        "```\n\n"
        "Full 20-file nominal pass:\n\n"
        "```bash\n"
        f"cd {remote_dir}\n"
        "MAX_FILES=20 CHUNK_SIZE=1 THREADS=4 OUTPUT_DIR=${PWD}/outputs/primary_rdf_nominal_full20 ./run_primary_rdf_histograms.sh\n"
        "```\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--remote-dir", default=DEFAULT_REMOTE_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--final-stack", type=Path, default=DEFAULT_FINAL_STACK)
    args = parser.parse_args()

    run_dir = args.run_dir if args.run_dir.is_absolute() else WORKDIR / args.run_dir
    manifest = args.manifest if args.manifest.is_absolute() else WORKDIR / args.manifest
    final_stack = args.final_stack if args.final_stack.is_absolute() else WORKDIR / args.final_stack
    staged_hashes = copy_inputs(run_dir, manifest, final_stack)
    write_run_scripts(run_dir, args.remote_dir)
    write_readme(run_dir, args.remote_dir)
    payload: dict[str, Any] = {
        "status": "prepared_not_staged",
        "purpose": "twiki_primary_data_d0_skim_statistics_probe",
        "run_dir": rel(run_dir),
        "remote_dir": args.remote_dir,
        "input_manifest": rel(manifest),
        "input_manifest_sha256": sha256(manifest),
        "final_stack": rel(final_stack),
        "final_stack_sha256": sha256(final_stack),
        "staged_files_sha256": staged_hashes,
        "commands": {
            "stage": f"{rel(run_dir)}/stage_to_lxplus.sh",
            "quick_probe_on_lxplus": f"cd {args.remote_dir} && ./run_probe.sh",
            "raw_yield_smoke_on_lxplus": f"cd {args.remote_dir} && ./run_raw_yield_smoke.sh",
            "quick_rdf_histograms_on_lxplus": f"cd {args.remote_dir} && ./run_primary_rdf_histograms.sh",
            "full_rdf_histograms_on_lxplus": (
                f"cd {args.remote_dir} && "
                "MAX_FILES=20 CHUNK_SIZE=1 THREADS=4 "
                "OUTPUT_DIR=${PWD}/outputs/primary_rdf_nominal_full20 ./run_primary_rdf_histograms.sh"
            ),
            "full_probe_on_lxplus": (
                f"cd {args.remote_dir} && "
                "MAX_FILES=20 MAX_EVENTS_PER_FILE=0 OUTPUT_DIR=${PWD}/outputs/full_20files ./run_probe.sh"
            ),
        },
    }
    summary = run_dir / "package_summary.json"
    summary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
