#!/usr/bin/env python3
"""Build QA plots for trigger-denominator sidecar aggregate outputs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
CAMPAIGN_DIR = DERIVED_DIR / "trigger_denominator_sidecar" / "crab_20260623_mit"
DEFAULT_AGGREGATE_DIR = CAMPAIGN_DIR / "aggregated_20260623_finished_partial_sample20"
DEFAULT_SCAFFOLD = (
    DERIVED_DIR
    / "highpt_trigger_correction_scaffold"
    / "highpt_trigger_correction_scaffold_20260623_leading_track_y_overlap_recorded_hlt_highpt.csv"
)
DEFAULT_OUT_DIR = DERIVED_DIR / "trigger_denominator_sidecar_qa"

TARGET_HIGHPT_PATHS = [
    "HLT_HIUPC_SingleJet8_ZDC1nXOR_MaxPixelCluster50000_v2",
    "HLT_HIUPC_SingleJet8_ZDC1nAsymXOR_MaxPixelCluster50000_v1",
]

METRIC_COLUMNS = [
    "metric_group",
    "metric_id",
    "source_id",
    "label",
    "events",
    "zdc_accept",
    "jet_accept",
    "highpt_accept",
    "lowpt_accept",
    "zdc_fraction",
    "jet_given_zdc_fraction",
    "highpt_given_zdc_fraction",
    "value",
    "notes",
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR))
    except ValueError:
        return str(path)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def i(row: dict[str, str], field: str) -> int:
    return int(float(row.get(field, "0") or 0))


def f(row: dict[str, str], field: str) -> float:
    return float(row.get(field, "0") or 0)


def ratio(num: int | float, den: int | float) -> float:
    return float(num) / float(den) if den else 0.0


def eta_label(row: dict[str, str]) -> str:
    return f"{float(row['etaLow']):g} to {float(row['etaHigh']):g}"


def build_metrics(
    source_rows: list[dict[str, str]],
    bin_rows: list[dict[str, str]],
    path_rows: list[dict[str, str]],
    scaffold_rows: list[dict[str, str]],
) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for row in source_rows:
        events = i(row, "events")
        zdc = i(row, "zdcAccept")
        jet = i(row, "jetAccept")
        highpt = i(row, "highPtAccept")
        metrics.append(
            {
                "metric_group": "source_summary",
                "metric_id": "source_acceptance",
                "source_id": row["source_id"],
                "label": row["source_id"],
                "events": events,
                "zdc_accept": zdc,
                "jet_accept": jet,
                "highpt_accept": highpt,
                "lowpt_accept": i(row, "lowPtAccept"),
                "zdc_fraction": f"{ratio(zdc, events):.12g}",
                "jet_given_zdc_fraction": f"{ratio(jet, zdc):.12g}",
                "highpt_given_zdc_fraction": f"{ratio(highpt, zdc):.12g}",
                "value": "",
                "notes": "source-level aggregate over validated sidecar files",
            }
        )

    by_eta: dict[str, defaultdict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in bin_rows:
        if float(row["etaLow"]) <= -100 or float(row["etaHigh"]) >= 100:
            continue
        label = eta_label(row)
        for field in ["events", "zdcAccept", "jetAccept", "highPtAccept", "lowPtAccept"]:
            by_eta[label][field] += i(row, field)
    for label, counts in sorted(by_eta.items()):
        zdc = counts["zdcAccept"]
        metrics.append(
            {
                "metric_group": "leading_track_eta",
                "metric_id": "eta_bin_acceptance",
                "source_id": "combined",
                "label": label,
                "events": counts["events"],
                "zdc_accept": zdc,
                "jet_accept": counts["jetAccept"],
                "highpt_accept": counts["highPtAccept"],
                "lowpt_accept": counts["lowPtAccept"],
                "zdc_fraction": f"{ratio(zdc, counts['events']):.12g}",
                "jet_given_zdc_fraction": f"{ratio(counts['jetAccept'], zdc):.12g}",
                "highpt_given_zdc_fraction": f"{ratio(counts['highPtAccept'], zdc):.12g}",
                "value": "",
                "notes": "finite eta bins only; summed over sidecar leading-track pt bins",
            }
        )

    target = set(TARGET_HIGHPT_PATHS)
    for row in path_rows:
        if row["pathName"] not in target:
            continue
        seen = i(row, "eventsSeen")
        accepted = i(row, "eventsAccepted")
        metrics.append(
            {
                "metric_group": "target_hlt_paths",
                "metric_id": "recorded_path_acceptance",
                "source_id": row["source_id"],
                "label": row["pathName"],
                "events": seen,
                "zdc_accept": "",
                "jet_accept": "",
                "highpt_accept": accepted,
                "lowpt_accept": "",
                "zdc_fraction": "",
                "jet_given_zdc_fraction": "",
                "highpt_given_zdc_fraction": "",
                "value": f"{ratio(accepted, seen):.12g}",
                "notes": "recorded target HLT path counts from triggerPathCounts",
            }
        )

    for row in scaffold_rows:
        metrics.append(
            {
                "metric_group": "d0_bin_scaffold",
                "metric_id": "trigger_efficiency",
                "source_id": row["matched_sources"],
                "label": row["bin_id"],
                "events": row["denominator_events"],
                "zdc_accept": row["denominator_events"],
                "jet_accept": "",
                "highpt_accept": row["numerator_events"],
                "lowpt_accept": "",
                "zdc_fraction": "",
                "jet_given_zdc_fraction": "",
                "highpt_given_zdc_fraction": "",
                "value": row["trigger_efficiency"],
                "notes": row["candidate_state"],
            }
        )
    return metrics


def maybe_write_dashboard(
    out_png: Path,
    source_rows: list[dict[str, str]],
    bin_rows: list[dict[str, str]],
    path_rows: list[dict[str, str]],
    scaffold_rows: list[dict[str, str]],
) -> str:
    try:
        os.environ.setdefault("MPLCONFIGDIR", str(WORKDIR / "tmp" / "matplotlib-config"))
        os.environ.setdefault("XDG_CACHE_HOME", str(WORKDIR / "tmp" / "font-cache"))
        os.environ.setdefault("FC_CACHEDIR", str(WORKDIR / "tmp" / "font-cache"))
        Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
        Path(os.environ["XDG_CACHE_HOME"]).mkdir(parents=True, exist_ok=True)
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:  # pragma: no cover
        return f"skipped_missing_matplotlib:{exc.__class__.__name__}"

    fig, axes = plt.subplots(2, 2, figsize=(14, 8.2))

    source_labels = [row["source_id"] for row in source_rows]
    zdc_fracs = [ratio(i(row, "zdcAccept"), i(row, "events")) for row in source_rows]
    jet_fracs = [ratio(i(row, "jetAccept"), i(row, "zdcAccept")) for row in source_rows]
    highpt_fracs = [ratio(i(row, "highPtAccept"), i(row, "zdcAccept")) for row in source_rows]
    width = 0.25
    x = list(range(len(source_labels)))
    axes[0, 0].bar([v - width for v in x], zdc_fracs, width=width, label="ZDC / events", color="#4f78a8")
    axes[0, 0].bar(x, jet_fracs, width=width, label="jet / ZDC", color="#5f9a68")
    axes[0, 0].bar([v + width for v in x], highpt_fracs, width=width, label="high-pT / ZDC", color="#b45b43")
    axes[0, 0].set_xticks(x)
    axes[0, 0].set_xticklabels(source_labels)
    axes[0, 0].set_title("Source accept fractions")
    axes[0, 0].set_ylim(bottom=0)
    axes[0, 0].legend(fontsize=8)

    by_eta: dict[str, defaultdict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in bin_rows:
        if float(row["etaLow"]) <= -100 or float(row["etaHigh"]) >= 100:
            continue
        label = eta_label(row)
        by_eta[label]["zdcAccept"] += i(row, "zdcAccept")
        by_eta[label]["highPtAccept"] += i(row, "highPtAccept")
    eta_labels = list(sorted(by_eta))
    zdc_counts = [by_eta[label]["zdcAccept"] for label in eta_labels]
    highpt_counts = [by_eta[label]["highPtAccept"] for label in eta_labels]
    axes[0, 1].bar(eta_labels, zdc_counts, color="#4f78a8", label="ZDC")
    axes[0, 1].bar(eta_labels, highpt_counts, color="#b45b43", label="high-pT")
    axes[0, 1].set_title("Leading-track eta denominator bins")
    axes[0, 1].tick_params(axis="x", rotation=35)
    axes[0, 1].legend(fontsize=8)

    target_rows = [row for row in path_rows if row["pathName"] in TARGET_HIGHPT_PATHS]
    path_labels = [row["pathName"].replace("HLT_HIUPC_", "").replace("_MaxPixelCluster50000", "") for row in target_rows]
    path_accepts = [i(row, "eventsAccepted") for row in target_rows]
    axes[1, 0].bar(path_labels, path_accepts, color="#6f63a9")
    axes[1, 0].set_title("Recorded target HLT path accepts")
    axes[1, 0].tick_params(axis="x", rotation=25)

    scaffold_labels = [row["bin_id"].replace("gammaN_", "").replace("Ngamma_", "") for row in scaffold_rows]
    effs = [f(row, "trigger_efficiency") for row in scaffold_rows]
    axes[1, 1].bar(range(len(scaffold_labels)), effs, color="#7a7a7a")
    axes[1, 1].set_xticks(range(len(scaffold_labels)))
    axes[1, 1].set_xticklabels(scaffold_labels, rotation=45, ha="right", fontsize=7)
    axes[1, 1].set_title("D0-bin scaffold efficiency")
    axes[1, 1].set_ylim(bottom=0)

    for ax in axes.flat:
        ax.grid(axis="y", alpha=0.25)
    fig.suptitle("Trigger-denominator sidecar QA")
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=180)
    plt.close(fig)
    return "written"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aggregate-dir", type=Path, default=DEFAULT_AGGREGATE_DIR)
    parser.add_argument("--scaffold-csv", type=Path, default=DEFAULT_SCAFFOLD)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--tag", default="20260623")
    args = parser.parse_args()

    source_csv = args.aggregate_dir / "trigger_denominator_sidecar_source_summary.csv"
    bin_csv = args.aggregate_dir / "trigger_denominator_sidecar_leading_track_bins.csv"
    path_csv = args.aggregate_dir / "trigger_denominator_sidecar_trigger_path_counts.csv"
    aggregate_summary_json = args.aggregate_dir / "trigger_denominator_sidecar_aggregation_summary.json"

    source_rows = read_csv(source_csv)
    bin_rows = read_csv(bin_csv)
    path_rows = read_csv(path_csv)
    scaffold_rows = read_csv(args.scaffold_csv)
    metrics = build_metrics(source_rows, bin_rows, path_rows, scaffold_rows)

    out_prefix = args.out_dir / f"trigger_denominator_sidecar_qa_{args.tag}"
    metrics_csv = out_prefix.with_name(out_prefix.name + "_metrics.csv")
    dashboard_png = out_prefix.with_name(out_prefix.name + "_dashboard.png")
    summary_json = out_prefix.with_name(out_prefix.name + "_summary.json")
    write_csv(metrics_csv, metrics, METRIC_COLUMNS)
    dashboard_status = maybe_write_dashboard(dashboard_png, source_rows, bin_rows, path_rows, scaffold_rows)

    aggregate_summary = json.loads(aggregate_summary_json.read_text()) if aggregate_summary_json.exists() else {}
    target_rows = [row for row in path_rows if row["pathName"] in set(TARGET_HIGHPT_PATHS)]
    summary = {
        "accepted_scope_requested": "QA dashboard and metric table for trigger-denominator sidecar aggregates.",
        "campaign_tag": args.tag,
        "promotion_status": "trigger_denominator_sidecar_qa_dashboard_built",
        "aggregate_dir": rel(args.aggregate_dir),
        "aggregate_summary_status": aggregate_summary.get("promotion_status", ""),
        "aggregate_input_rows_after_validation_filter": aggregate_summary.get("input_rows_after_validation_filter", ""),
        "source_rows": len(source_rows),
        "leading_track_bin_rows": len(bin_rows),
        "trigger_path_rows": len(path_rows),
        "scaffold_rows": len(scaffold_rows),
        "metric_rows": len(metrics),
        "target_hlt_path_rows": len(target_rows),
        "dashboard_status": dashboard_status,
        "dashboard_png": rel(dashboard_png) if dashboard_png.exists() else "",
        "dashboard_png_sha256": sha256(dashboard_png) if dashboard_png.exists() else "",
        "metrics_csv": rel(metrics_csv),
        "metrics_csv_sha256": sha256(metrics_csv),
        "input_files": {
            "source_summary_csv": rel(source_csv),
            "source_summary_csv_sha256": sha256(source_csv),
            "leading_track_bins_csv": rel(bin_csv),
            "leading_track_bins_csv_sha256": sha256(bin_csv),
            "trigger_path_counts_csv": rel(path_csv),
            "trigger_path_counts_csv_sha256": sha256(path_csv),
            "scaffold_csv": rel(args.scaffold_csv),
            "scaffold_csv_sha256": sha256(args.scaffold_csv),
            "aggregate_summary_json": rel(aggregate_summary_json),
            "aggregate_summary_json_sha256": sha256(aggregate_summary_json) if aggregate_summary_json.exists() else "",
        },
        "next_action": (
            "Use the promoted high-pT trigger-correction scaffold in the correction stack and "
            "carry this QA table/dashboard as provenance."
        ),
    }
    write_json(summary_json, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
