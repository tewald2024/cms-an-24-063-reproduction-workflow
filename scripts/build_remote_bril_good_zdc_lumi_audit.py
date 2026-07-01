#!/usr/bin/env python3
"""Summarize remote BRIL luminosity extraction over the 2023 Good-ZDC JSON.

The remote extraction was produced on lxplus with:

  PYTHONPATH=/tmp/tewaldjr_brilws_probe
  /cvmfs/cms-bril.cern.ch/releases/brilconda-3.3.0/bin/python

using the workspace `brilws` package copied to the remote temp directory so that the
CERN BRIL conda environment supplies the real SQLAlchemy Frontier dialect.  This script
does not promote luminosity or prescale inputs.  It records the returned HFOC/HFET/
PLTZero luminosity totals and the lumisection coverage mismatch against the Good-ZDC
mask.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUTDIR = RUN_DIR / "parallel_agents" / "remote_bril_good_zdc_lumi"
GOOD_ZDC_JSON = (
    WORKDIR
    / "output"
    / "analysis_note"
    / "certification_jsons"
    / "Cert_Collisions2023HI_374288_375823_Good_ZDC_Golden.json"
)
NORMALIZATION_CONSTANTS = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "normalization_constants.csv"
)

SUMMARY_CSV = OUTDIR / "remote_bril_good_zdc_lumi_type_summary.csv"
MISSING_LS_CSV = OUTDIR / "remote_bril_good_zdc_lumi_missing_lumisections.csv"
SUMMARY_JSON = OUTDIR / "remote_bril_good_zdc_lumi_summary.json"
COMMANDS_TXT = OUTDIR / "remote_bril_good_zdc_lumi_commands.txt"

PROMOTION_STATUS = "remote_bril_source_extraction_only_not_promoted_lumi_prescale"

SUMMARY_COLUMNS = [
    "lumi_type",
    "mode",
    "source_csv",
    "source_sha256",
    "data_tag",
    "norm_tag",
    "nfill",
    "nrun",
    "nls",
    "ncms",
    "totdelivered_nb",
    "totrecorded_nb",
    "good_zdc_runs",
    "good_zdc_lumisections",
    "missing_lumisections_vs_good_zdc",
    "extra_lumisections_vs_good_zdc",
    "contract_final_lumi_nb",
    "recorded_over_contract_final_lumi",
    "delivered_over_contract_final_lumi",
    "contract_high_pt_lumi_nb",
    "recorded_over_contract_high_pt_lumi",
    "contract_low_pt_effective_lumi_nb",
    "recorded_over_contract_low_pt_effective_lumi",
    "promotion_status",
    "non_promotion_reason",
]

MISSING_COLUMNS = [
    "lumi_type",
    "run",
    "lumi",
    "coverage_status",
    "source_byls_csv",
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


def read_normalization_constants() -> dict[str, float]:
    values: dict[str, float] = {}
    with NORMALIZATION_CONSTANTS.open(newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                values[row["key"]] = float(row["value"])
            except ValueError:
                continue
    return values


def expand_good_zdc() -> set[tuple[int, int]]:
    payload = json.loads(GOOD_ZDC_JSON.read_text())
    out: set[tuple[int, int]] = set()
    for run_text, intervals in payload.items():
        run = int(run_text)
        for start, stop in intervals:
            out.update((run, lumi) for lumi in range(int(start), int(stop) + 1))
    return out


def parse_comment_value(path: Path, prefix: str) -> str:
    for line in path.read_text().splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
    return ""


def parse_summary(path: Path) -> dict[str, Any]:
    text = path.read_text().splitlines()
    data_tag_line = next((line for line in text if line.startswith("#Data tag")), "")
    data_tag = ""
    norm_tag = ""
    match = re.match(r"#Data tag\s*:\s*(.*?)\s*,\s*Norm tag:\s*(.*)", data_tag_line)
    if match:
        data_tag = match.group(1).strip()
        norm_tag = match.group(2).strip()

    for idx, line in enumerate(text):
        if line.startswith("#nfill,nrun,nls,ncms,totdelivered"):
            if idx + 1 >= len(text):
                raise ValueError(f"Missing summary value row in {path}")
            parts = [part.strip() for part in text[idx + 1].lstrip("#").split(",")]
            if len(parts) < 6:
                raise ValueError(f"Malformed summary value row in {path}: {text[idx + 1]}")
            return {
                "data_tag": data_tag,
                "norm_tag": norm_tag,
                "nfill": int(parts[0]),
                "nrun": int(parts[1]),
                "nls": int(parts[2]),
                "ncms": int(parts[3]),
                "totdelivered_nb": float(parts[4]),
                "totrecorded_nb": float(parts[5]),
            }
    raise ValueError(f"No #Summary block found in {path}")


def parse_byls(path: Path) -> set[tuple[int, int]]:
    rows: set[tuple[int, int]] = set()
    with path.open() as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(",")
            if len(parts) < 2:
                continue
            run = int(parts[0].split(":", 1)[0])
            start, stop = [int(x) for x in parts[1].split(":", 1)]
            rows.update((run, lumi) for lumi in range(start, stop + 1))
    return rows


def ratio(numerator: float, denominator: float) -> str:
    if denominator == 0:
        return ""
    return f"{numerator / denominator:.12g}"


def main() -> None:
    constants = read_normalization_constants()
    good = expand_good_zdc()
    good_runs = len({run for run, _ in good})
    good_lumisections = len(good)

    summary_rows: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []
    byls_coverage: dict[str, dict[str, int]] = {}

    for lumi_type in ["hfoc", "hfet", "pltzero"]:
        byls_path = OUTDIR / f"good_zdc_lumi_{lumi_type}_raw_byls.csv"
        if not byls_path.exists():
            raise FileNotFoundError(byls_path)
        byls = parse_byls(byls_path)
        missing = sorted(good - byls)
        extra = sorted(byls - good)
        byls_coverage[lumi_type] = {
            "byls_lumisections": len(byls),
            "missing_lumisections_vs_good_zdc": len(missing),
            "extra_lumisections_vs_good_zdc": len(extra),
        }
        for run, lumi in missing:
            missing_rows.append(
                {
                    "lumi_type": lumi_type,
                    "run": run,
                    "lumi": lumi,
                    "coverage_status": "good_zdc_lumisection_missing_from_remote_bril_byls",
                    "source_byls_csv": rel(byls_path),
                }
            )
        for run, lumi in extra:
            missing_rows.append(
                {
                    "lumi_type": lumi_type,
                    "run": run,
                    "lumi": lumi,
                    "coverage_status": "remote_bril_lumisection_not_in_good_zdc_json",
                    "source_byls_csv": rel(byls_path),
                }
            )

        for mode in ["raw", "norm"]:
            path = OUTDIR / f"good_zdc_lumi_{lumi_type}_{mode}_summary.csv"
            if not path.exists():
                raise FileNotFoundError(path)
            parsed = parse_summary(path)
            summary_rows.append(
                {
                    "lumi_type": lumi_type,
                    "mode": mode,
                    "source_csv": rel(path),
                    "source_sha256": sha256(path),
                    "data_tag": parsed["data_tag"],
                    "norm_tag": parsed["norm_tag"],
                    "nfill": parsed["nfill"],
                    "nrun": parsed["nrun"],
                    "nls": parsed["nls"],
                    "ncms": parsed["ncms"],
                    "totdelivered_nb": f"{parsed['totdelivered_nb']:.9f}",
                    "totrecorded_nb": f"{parsed['totrecorded_nb']:.9f}",
                    "good_zdc_runs": good_runs,
                    "good_zdc_lumisections": good_lumisections,
                    "missing_lumisections_vs_good_zdc": (
                        byls_coverage[lumi_type]["missing_lumisections_vs_good_zdc"]
                        if mode == "raw"
                        else good_lumisections - int(parsed["nls"])
                    ),
                    "extra_lumisections_vs_good_zdc": (
                        byls_coverage[lumi_type]["extra_lumisections_vs_good_zdc"]
                        if mode == "raw"
                        else ""
                    ),
                    "contract_final_lumi_nb": constants["final_luminosity"],
                    "recorded_over_contract_final_lumi": ratio(
                        parsed["totrecorded_nb"], constants["final_luminosity"]
                    ),
                    "delivered_over_contract_final_lumi": ratio(
                        parsed["totdelivered_nb"], constants["final_luminosity"]
                    ),
                    "contract_high_pt_lumi_nb": constants[
                        "high_pt_combined_lumi_before_final_hfet_scale"
                    ],
                    "recorded_over_contract_high_pt_lumi": ratio(
                        parsed["totrecorded_nb"],
                        constants["high_pt_combined_lumi_before_final_hfet_scale"],
                    ),
                    "contract_low_pt_effective_lumi_nb": constants["low_pt_effective_lumi"],
                    "recorded_over_contract_low_pt_effective_lumi": ratio(
                        parsed["totrecorded_nb"], constants["low_pt_effective_lumi"]
                    ),
                    "promotion_status": PROMOTION_STATUS,
                    "non_promotion_reason": (
                        "remote BRIL luminosity source extraction only; luminosity type, "
                        "normtag coverage, low-pT effective-lumi/prescale convention, "
                        "high-pT HFET scale/trigger overlap, and final reviewer-approved "
                        "normalization table remain unresolved"
                    ),
                }
            )

    write_csv(SUMMARY_CSV, SUMMARY_COLUMNS, summary_rows)
    write_csv(MISSING_LS_CSV, MISSING_COLUMNS, missing_rows)

    commands = [
        "scp output/analysis_note/certification_jsons/Cert_Collisions2023HI_374288_375823_Good_ZDC_Golden.json "
        "tewaldjr@lxplus930.cern.ch:/tmp/good_zdc_2023.json",
        "rsync -a vendor/python/brilws vendor/python/brilws-3.9.4.dist-info "
        "tewaldjr@lxplus930.cern.ch:/tmp/tewaldjr_brilws_probe/",
    ]
    for lumi_type in ["hfoc", "hfet", "pltzero"]:
        commands.append(
            "PYTHONPATH=/tmp/tewaldjr_brilws_probe "
            "/cvmfs/cms-bril.cern.ch/releases/brilconda-3.3.0/bin/python "
            "-m brilws.cli.brilcalc_main lumi -i /tmp/good_zdc_2023.json "
            f"--type {lumi_type} --byls --without-checkjson --output-style csv -u /nb "
            f"-o /tmp/good_zdc_lumi_{lumi_type}_raw_byls.csv"
        )
        commands.append(
            "PYTHONPATH=/tmp/tewaldjr_brilws_probe "
            "/cvmfs/cms-bril.cern.ch/releases/brilconda-3.3.0/bin/python "
            "-m brilws.cli.brilcalc_main lumi -i /tmp/good_zdc_2023.json "
            f"--type {lumi_type} --without-checkjson --output-style csv -u /nb "
            f"-o /tmp/good_zdc_lumi_{lumi_type}_raw_summary.csv"
        )
        commands.append(
            "PYTHONPATH=/tmp/tewaldjr_brilws_probe "
            "/cvmfs/cms-bril.cern.ch/releases/brilconda-3.3.0/bin/python "
            "-m brilws.cli.brilcalc_main lumi -i /tmp/good_zdc_2023.json "
            f"--type {lumi_type} --normtag /cvmfs/cms-bril.cern.ch/cms-lumi-pog/Normtags/normtag_{lumi_type}.json "
            f"--without-checkjson --output-style csv -u /nb "
            f"-o /tmp/good_zdc_lumi_{lumi_type}_norm_summary.csv"
        )
    COMMANDS_TXT.write_text("\n".join(commands) + "\n")

    summary = {
        "accepted_scope_requested": (
            "Remote BRIL Good-ZDC luminosity source extraction; not final luminosity, "
            "prescale, trigger correction, or cross-section input."
        ),
        "promotion_status": PROMOTION_STATUS,
        "remote_host": "lxplus930.cern.ch",
        "remote_python": "/cvmfs/cms-bril.cern.ch/releases/brilconda-3.3.0/bin/python",
        "remote_pythonpath": "/tmp/tewaldjr_brilws_probe",
        "remote_brilws_version": "3.9.4",
        "remote_frontier_source": (
            "/cvmfs/cms-bril.cern.ch/releases/brilconda-3.3.0/"
            "lib/python3.10/site-packages/sqlalchemy/dialects/oracle/frontier.py"
        ),
        "good_zdc_json": rel(GOOD_ZDC_JSON),
        "good_zdc_json_sha256": sha256(GOOD_ZDC_JSON),
        "good_zdc_runs": good_runs,
        "good_zdc_lumisections": good_lumisections,
        "normalization_constants": rel(NORMALIZATION_CONSTANTS),
        "normalization_constants_sha256": sha256(NORMALIZATION_CONSTANTS),
        "type_summary_csv": rel(SUMMARY_CSV),
        "type_summary_csv_sha256": sha256(SUMMARY_CSV),
        "missing_lumisections_csv": rel(MISSING_LS_CSV),
        "missing_lumisections_csv_sha256": sha256(MISSING_LS_CSV),
        "commands_txt": rel(COMMANDS_TXT),
        "commands_txt_sha256": sha256(COMMANDS_TXT),
        "source_csv_sha256": {
            row["source_csv"].split("/")[-1]: row["source_sha256"] for row in summary_rows
        },
        "raw_byls_sha256": {
            f"good_zdc_lumi_{lumi_type}_raw_byls.csv": sha256(
                OUTDIR / f"good_zdc_lumi_{lumi_type}_raw_byls.csv"
            )
            for lumi_type in ["hfoc", "hfet", "pltzero"]
        },
        "raw_hfoc_recorded_nb": next(
            float(row["totrecorded_nb"])
            for row in summary_rows
            if row["lumi_type"] == "hfoc" and row["mode"] == "raw"
        ),
        "raw_hfet_recorded_nb": next(
            float(row["totrecorded_nb"])
            for row in summary_rows
            if row["lumi_type"] == "hfet" and row["mode"] == "raw"
        ),
        "raw_pltzero_recorded_nb": next(
            float(row["totrecorded_nb"])
            for row in summary_rows
            if row["lumi_type"] == "pltzero" and row["mode"] == "raw"
        ),
        "raw_hfoc_nls": next(
            int(row["nls"])
            for row in summary_rows
            if row["lumi_type"] == "hfoc" and row["mode"] == "raw"
        ),
        "raw_hfet_nls": next(
            int(row["nls"])
            for row in summary_rows
            if row["lumi_type"] == "hfet" and row["mode"] == "raw"
        ),
        "raw_pltzero_nls": next(
            int(row["nls"])
            for row in summary_rows
            if row["lumi_type"] == "pltzero" and row["mode"] == "raw"
        ),
        "raw_missing_lumisections_vs_good_zdc": byls_coverage["hfet"][
            "missing_lumisections_vs_good_zdc"
        ],
        "normtag_rows_with_reduced_nls": sum(
            1
            for row in summary_rows
            if row["mode"] == "norm"
            and int(row["nls"]) != next(
                int(raw["nls"])
                for raw in summary_rows
                if raw["lumi_type"] == row["lumi_type"] and raw["mode"] == "raw"
            )
        ),
        "remaining_blockers": [
            "reviewer-approved luminosity type and normtag convention for 2023 HI UPC D0",
            "Good-ZDC versus BRIL returned-lumisection coverage mismatch",
            "low-pT effective-luminosity versus prescale decomposition",
            "high-pT HFET scale, trigger overlap, and prescale audit",
            "D0-binned trigger correction table with uncertainties",
            "promotion of per-bin luminosity and prescale fields into the final correction stack",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
