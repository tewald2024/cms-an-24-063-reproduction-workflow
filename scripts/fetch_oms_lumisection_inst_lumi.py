#!/usr/bin/env python3
"""Fetch OMS lumisection instantaneous luminosity for a run/LS key list.

The query follows the same OMS lumisection endpoint and fields used by Jing's
omstools `runls.py`/`ratevsls.py`: `init_lumi`, `end_lumi`, `recorded_lumi`,
and `delivered_lumi`.  Credentials are read from environment variables so they
do not need to be written into `omstools/env.py` or any repository file.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

from omsapi import OMSAPI


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_KEYS = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "zdc_cut_oms_inst_lumi_stability"
    / "zdc_stability_unique_lumisections.csv"
)
DEFAULT_OUT = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "zdc_cut_oms_inst_lumi_stability"
    / "oms_inst_lumi_by_ls.csv"
)
DEFAULT_SUMMARY = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "zdc_cut_oms_inst_lumi_stability"
    / "oms_inst_lumi_by_ls_summary.json"
)


def read_keys(path: Path) -> dict[int, set[int]]:
    by_run: dict[int, set[int]] = defaultdict(set)
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            by_run[int(row["run"])].add(int(row["lumi"]))
    return dict(by_run)


def auth_oms() -> OMSAPI:
    client_id = os.environ.get("OMS_CLIENT_ID") or os.environ.get("CLIENT_ID")
    client_secret = os.environ.get("OMS_CLIENT_SECRET") or os.environ.get("CLIENT_SECRET")
    if not client_id or not client_secret:
        raise RuntimeError("Set OMS_CLIENT_ID and OMS_CLIENT_SECRET in the environment")
    omsapi = OMSAPI("https://cmsoms.cern.ch/agg/api", "v1", cert_verify=False)
    omsapi.auth_oidc(client_id, client_secret, audience="cmsoms-prod")
    return omsapi


def fetch_run_lumisections(omsapi: OMSAPI, run: int, per_page: int) -> list[dict]:
    query = omsapi.query("lumisections")
    query.set_verbose(False)
    query.filter("run_number", run, "EQ")
    rows: list[dict] = []
    page = 1
    while True:
        query.paginate(page=page, per_page=per_page)
        payload = query.data().json()
        data = payload.get("data", [])
        rows.extend(data)
        links = payload.get("links", {})
        if links.get("next") is None:
            break
        page += 1
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-ls-csv", type=Path, default=DEFAULT_KEYS)
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--summary-json", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--per-page", type=int, default=100)
    parser.add_argument("--sleep", type=float, default=0.0, help="Optional pause between run queries.")
    args = parser.parse_args()

    requested = read_keys(args.run_ls_csv)
    omsapi = auth_oms()
    rows: list[dict[str, object]] = []
    missing: list[dict[str, int]] = []
    fetched_runs: dict[str, int] = {}

    for index, run in enumerate(sorted(requested)):
        data = fetch_run_lumisections(omsapi, run, args.per_page)
        fetched_runs[str(run)] = len(data)
        by_ls = {
            int(item["attributes"]["lumisection_number"]): item
            for item in data
            if item.get("attributes", {}).get("lumisection_number") is not None
        }
        for lumi in sorted(requested[run]):
            item = by_ls.get(lumi)
            if not item:
                missing.append({"run": run, "lumi": lumi})
                continue
            attr = item["attributes"]
            init_lumi = attr.get("init_lumi")
            end_lumi = attr.get("end_lumi")
            try:
                avg_lumi = (float(init_lumi) + float(end_lumi)) / 2.0
            except (TypeError, ValueError):
                avg_lumi = ""
            rows.append(
                {
                    "run": run,
                    "lumi": lumi,
                    "oms_id": item.get("id", ""),
                    "beams_stable": attr.get("beams_stable", ""),
                    "start_time": attr.get("start_time", ""),
                    "end_time": attr.get("end_time", ""),
                    "init_lumi_1e33_cm2_s": init_lumi,
                    "end_lumi_1e33_cm2_s": end_lumi,
                    "avg_inst_lumi_1e33_cm2_s": avg_lumi,
                    "recorded_lumi": attr.get("recorded_lumi", ""),
                    "delivered_lumi": attr.get("delivered_lumi", ""),
                    "prescale_name": attr.get("prescale_name", ""),
                }
            )
        if args.sleep and index + 1 < len(requested):
            time.sleep(args.sleep)

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="") as handle:
        fieldnames = [
            "run",
            "lumi",
            "oms_id",
            "beams_stable",
            "start_time",
            "end_time",
            "init_lumi_1e33_cm2_s",
            "end_lumi_1e33_cm2_s",
            "avg_inst_lumi_1e33_cm2_s",
            "recorded_lumi",
            "delivered_lumi",
            "prescale_name",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "input_run_ls_csv": str(args.run_ls_csv),
        "output_csv": str(args.out_csv),
        "requested_runs": len(requested),
        "requested_lumisections": sum(len(values) for values in requested.values()),
        "written_lumisections": len(rows),
        "missing_lumisections": len(missing),
        "missing_examples": missing[:20],
        "fetched_lumisections_by_run": fetched_runs,
        "oms_endpoint": "https://cmsoms.cern.ch/agg/api/v1/lumisections",
        "credential_policy": "credentials read from environment; not written to output",
        "source_equivalence": "Matches omstools runls/ratevsls lumisection query fields.",
    }
    args.summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if not missing else 2


if __name__ == "__main__":
    raise SystemExit(main())
