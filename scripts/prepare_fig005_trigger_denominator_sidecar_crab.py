#!/usr/bin/env python3
"""Prepare CRAB configs for the accepted Figure 005 trigger-denominator sidecar."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
SOURCE_CANDIDATES = (
    RUN_DIR / "parallel_agents" / "fig005_denominator_probe" / "denominator_source_candidates.csv"
)
PROMOTION_DIR = RUN_DIR / "derived_datasets" / "trigger_lumi_prescale_promotion"
OFFICIAL_POLICY = PROMOTION_DIR / "trigger_lumi_prescale_official_input_policy_20260623.json"
OUT_DIR = RUN_DIR / "derived_datasets" / "trigger_denominator_sidecar"
PACKAGE_DIR = WORKDIR / "cmssw_hf_gap_sidecar"
TEMPLATE = (
    PACKAGE_DIR
    / "HfGapSidecar"
    / "Producer"
    / "crab"
    / "crab_trigger_denominator_sidecar_template.py"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def validate_request_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name)
    return cleaned[:100]


def read_candidate_rows() -> list[dict[str, str]]:
    with SOURCE_CANDIDATES.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [
        row
        for row in rows
        if row["source_role"] == "candidate_zero_bias_denominator_source"
        and row["candidate_family"] == "HIPhysicsRawPrime0_5_promptreco_miniaod"
    ]


def primary_slug(dataset: str) -> str:
    primary = dataset.strip("/").split("/")[0]
    return primary.replace("HIPhysicsRawPrime", "rawprime")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-tag", default="crab_20260623_mit")
    parser.add_argument("--request-suffix", default=None)
    parser.add_argument("--work-area", default=None)
    parser.add_argument("--storage-site", default="T2_US_MIT")
    parser.add_argument(
        "--output-lfn-dir-base",
        default="/store/user/%s/Run3_PbPbUPC/TriggerDenominatorSidecar_20260623",
        help="CRAB output LFN base; keep one %%s for CRAB username interpolation.",
    )
    args = parser.parse_args()

    if not OFFICIAL_POLICY.exists():
        raise RuntimeError(f"Missing accepted-denominator policy JSON: {OFFICIAL_POLICY}")
    policy = json.loads(OFFICIAL_POLICY.read_text())
    rows = read_candidate_rows()
    if len(rows) != 6:
        raise RuntimeError(f"Expected 6 accepted RawPrime rows, found {len(rows)}")

    request_suffix = args.request_suffix or args.campaign_tag.removeprefix("crab_")
    work_area = args.work_area or f"CrabWorkArea_TriggerDenominatorSidecar_{request_suffix}"
    campaign_dir = OUT_DIR / args.campaign_tag
    crab_dir = campaign_dir / "crab_configs"
    crab_dir.mkdir(parents=True, exist_ok=True)

    template = TEMPLATE.read_text()
    config_rows: list[dict[str, str]] = []
    for row in rows:
        slug = primary_slug(row["dataset"])
        request_name = validate_request_name(f"trigDenomSidecar_{slug}_{request_suffix}")
        config_path = crab_dir / f"crab_{slug}.py"
        rendered = (
            template.replace("__REQUEST_NAME__", request_name)
            .replace("__INPUT_DATASET__", row["dataset"])
            .replace("__WORK_AREA__", work_area)
            .replace("__OUTPUT_LFN_DIR_BASE__", args.output_lfn_dir_base)
            .replace("__STORAGE_SITE__", args.storage_site)
        )
        config_path.write_text(rendered)
        config_rows.append(
            {
                "source_id": slug,
                "dataset": row["dataset"],
                "request_name": request_name,
                "crab_config": rel(config_path),
                "work_area": work_area,
                "storage_site": args.storage_site,
                "output_lfn_base": args.output_lfn_dir_base.replace("%s", "${USER}"),
                "input_files": row["n_files"],
                "input_events": row["n_events"],
                "status": "prepared_not_submitted",
            }
        )

    csv_path = campaign_dir / "trigger_denominator_sidecar_crab_configs.csv"
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(config_rows[0].keys()))
        writer.writeheader()
        writer.writerows(config_rows)

    summary = {
        "accepted_scope_requested": (
            "CRAB campaign preparation for accepted HIPhysicsRawPrime0-5 Figure 005 "
            "trigger-denominator sidecar extraction."
        ),
        "campaign_tag": args.campaign_tag,
        "request_suffix": request_suffix,
        "promotion_status": "prepared_crab_campaign_not_submitted",
        "accepted_denominator_family": policy["accepted_denominator_family"],
        "denominator_acceptance_status": policy["denominator_acceptance_status"],
        "twiki_inputs_policy": policy["twiki_inputs_policy"],
        "campaign_dir": rel(campaign_dir),
        "cmssw_package_dir": rel(PACKAGE_DIR),
        "template": rel(TEMPLATE),
        "template_sha256": sha256(TEMPLATE),
        "source_candidates": rel(SOURCE_CANDIDATES),
        "source_candidates_sha256": sha256(SOURCE_CANDIDATES),
        "official_policy": rel(OFFICIAL_POLICY),
        "official_policy_sha256": sha256(OFFICIAL_POLICY),
        "crab_config_rows": len(config_rows),
        "total_input_files": sum(int(row["input_files"]) for row in config_rows),
        "total_input_events": sum(int(row["input_events"]) for row in config_rows),
        "work_area": work_area,
        "storage_site": args.storage_site,
        "output_lfn_base": args.output_lfn_dir_base.replace("%s", "${USER}"),
        "config_csv": rel(csv_path),
        "config_csv_sha256": sha256(csv_path),
        "sidecar_contents": {
            "summary": "per-job total HLT category counts",
            "lumiSummary": "run/lumisection counts for ZDC, Jet, UPC, low-pT, and high-pT trigger families",
            "leadingTrackBins": "leading high-purity hiPixelTrack pT/eta binned trigger counts",
            "triggerPathCounts": "full HLT path seen/accepted counts and category flags",
            "eventSample": "bounded validation sample with run/lumi/event and leading-track values",
        },
        "storage_decision": {
            "T2_US_MIT": "Use the previously validated writable CRAB site for this account.",
        },
    }
    summary_path = campaign_dir / "trigger_denominator_sidecar_crab_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
