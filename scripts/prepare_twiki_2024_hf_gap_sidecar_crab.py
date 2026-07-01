#!/usr/bin/env python3
"""Prepare CRAB configs for the Twiki 2024 HF rapidity-gap sidecar."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
MANIFEST = DERIVED_DIR / "twiki_2024_official_mc_manifest_audit.csv"
PACKAGE_DIR = WORKDIR / "cmssw_hf_gap_sidecar"
TEMPLATE = PACKAGE_DIR / "HfGapSidecar" / "Producer" / "crab" / "crab_hf_gap_sidecar_template.py"
OUT_DIR = DERIVED_DIR / "twiki_2024_hf_gap_sidecar"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def slug(row: dict[str, str]) -> str:
    promptness = row["promptness"].replace("nonprompt", "nonprompt").replace("prompt", "prompt")
    beam = row["photon_beam"].replace("PhotonBeam", "beam")
    pthat = f"pthat{row['pthat_min_GeV']}"
    return f"{promptness}_{beam}_{pthat}"


def read_rows() -> list[dict[str, str]]:
    with MANIFEST.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [
        row
        for row in rows
        if row["source_role"] == "forced_d0_signal_mc"
        and row["final_manifest_status"] == "final_official_signal_mc_source_not_efficiency_ready"
    ]


def validate_request_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if len(cleaned) > 100:
        cleaned = cleaned[:100]
    return cleaned


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-tag", default="crab_20260622_mit")
    parser.add_argument("--request-suffix", default=None)
    parser.add_argument("--work-area", default=None)
    parser.add_argument("--storage-site", default="T2_US_MIT")
    parser.add_argument(
        "--output-lfn-dir-base",
        default="/store/user/%s/Run3_PbPbUPC/HfGapSidecar_20260622",
        help="CRAB output LFN base; keep one %%s for CRAB username interpolation.",
    )
    args = parser.parse_args()
    request_suffix = args.request_suffix or args.campaign_tag.removeprefix("crab_")
    work_area = args.work_area or f"CrabWorkArea_HfGapSidecar_{request_suffix}"

    rows = read_rows()
    if not rows:
        raise RuntimeError(f"No final forced-D0 rows found in {MANIFEST}")

    campaign_dir = OUT_DIR / args.campaign_tag
    crab_dir = campaign_dir / "crab_configs"
    crab_dir.mkdir(parents=True, exist_ok=True)

    template = TEMPLATE.read_text()
    config_rows: list[dict[str, str]] = []
    for row in rows:
        row_slug = slug(row)
        request_name = validate_request_name(f"hfGapSidecar_{row_slug}_{request_suffix}")
        config_path = crab_dir / f"crab_{row_slug}.py"
        rendered = (
            template.replace("__REQUEST_NAME__", request_name)
            .replace("__INPUT_DATASET__", row["das_dataset"])
            .replace("__WORK_AREA__", work_area)
            .replace("__OUTPUT_LFN_DIR_BASE__", args.output_lfn_dir_base)
            .replace("__STORAGE_SITE__", args.storage_site)
        )
        config_path.write_text(rendered)
        config_rows.append(
            {
                "source_id": f"{row['promptness']}_{row['photon_beam']}_pThat{row['pthat_min_GeV']}",
                "promptness": row["promptness"],
                "photon_beam": row["photon_beam"],
                "das_dataset": row["das_dataset"],
                "request_name": request_name,
                "crab_config": rel(config_path),
                "work_area": work_area,
                "storage_site": args.storage_site,
                "output_lfn_base": args.output_lfn_dir_base.replace("%s", "${USER}"),
                "status": "prepared_not_submitted",
            }
        )

    csv_path = campaign_dir / "twiki_2024_hf_gap_sidecar_crab_configs.csv"
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(config_rows[0].keys()))
        writer.writeheader()
        writer.writerows(config_rows)

    summary = {
        "accepted_scope_requested": "CRAB campaign preparation for Twiki 2024 HF rapidity-gap sidecar",
        "campaign_tag": args.campaign_tag,
        "request_suffix": request_suffix,
        "campaign_dir": rel(campaign_dir),
        "manifest": rel(MANIFEST),
        "manifest_sha256": sha256(MANIFEST),
        "cmssw_package_dir": rel(PACKAGE_DIR),
        "template": rel(TEMPLATE),
        "template_sha256": sha256(TEMPLATE),
        "crab_config_rows": len(config_rows),
        "work_area": work_area,
        "storage_site": args.storage_site,
        "output_lfn_base": args.output_lfn_dir_base.replace("%s", "${USER}"),
        "storage_decision": {
            "T2_CH_CERN": "crab checkwrite failed with HTTP 403 on /store/user/tewaldjr/codex_hf_gap_sidecar_20260622",
            "T2_US_MIT": "crab checkwrite succeeded for /store/user/tewaldjr/Run3_PbPbUPC/HfGapSidecar_check_20260622",
            "T2_US_Nebraska": "crab checkwrite succeeded for /store/user/tewaldjr/Run3_PbPbUPC/HfGapSidecar_check_20260622",
        },
        "config_csv": rel(csv_path),
        "config_csv_sha256": sha256(csv_path),
        "convention": {
            "packed_candidates": "packedPFCandidates,,PAT",
            "eta_acceptance": "3.0 < abs(eta) < 5.2",
            "HFEMaxPlus": "max candidate.energy() for eta > 0 in HF acceptance",
            "HFEMaxMinus": "max candidate.energy() for eta < 0 in HF acceptance",
            "gapgammaN": "HFEMaxPlus < 9.2",
            "gapNgamma": "HFEMaxMinus < 8.6",
        },
        "promotion_status": "prepared_crab_campaign_not_submitted",
    }
    summary_path = campaign_dir / "twiki_2024_hf_gap_sidecar_crab_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
