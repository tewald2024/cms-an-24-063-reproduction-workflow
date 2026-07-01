#!/usr/bin/env python3
"""Summarize recovered Vanderbilt 2025 ReForest source access.

The output is a provenance artifact only.  It records that the previously blocked
VOMS/XRootD route can now list the source directories and selects the
contract-compatible 20260212Forest member in each HIForward directory.  It does
not claim that canonical skims have been produced.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
ACCESS_DIR = RUN_DIR / "parallel_agents" / "vanderbilt_source_reforest_access_20260619"
PLOT_DIR = WORKDIR / "plots" / "figure_067_069"

TOP_LISTING = ACCESS_DIR / "vanderbilt_reforest_top_listing_20260619.txt"
COUNTS_TSV = ACCESS_DIR / "vanderbilt_reforest_file_counts_20260619.sorted.tsv"
MANIFEST_TSV = ACCESS_DIR / "vanderbilt_reforest_file_manifest_20260619.sorted.tsv"
STDERR_LOG = ACCESS_DIR / "vanderbilt_reforest_file_manifest_20260619.err"
ROOT_FILE_MANIFEST_TSV = ACCESS_DIR / "vanderbilt_reforest_20260212_root_file_manifest_20260619.sorted.tsv"
ROOT_FILE_COUNTS_TSV = ACCESS_DIR / "vanderbilt_reforest_20260212_root_file_counts_20260619.sorted.tsv"
ROOT_FILE_STDERR_LOG = ACCESS_DIR / "vanderbilt_reforest_20260212_root_file_manifest_20260619.err"
ROOT_SCHEMA_PROBE_CSV = ACCESS_DIR / "vanderbilt_reforest_20260212_root_schema_probe_20260619.csv"
ROOT_SCHEMA_PROBE_SUMMARY = ACCESS_DIR / "vanderbilt_reforest_20260212_root_schema_probe_20260619_summary.json"

OUT_CLASSIFICATION = ACCESS_DIR / "vanderbilt_reforest_manifest_classification.tsv"
OUT_SELECTED = ACCESS_DIR / "vanderbilt_reforest_selected_20260212_sources.tsv"
OUT_SUMMARY = ACCESS_DIR / "vanderbilt_reforest_access_summary.json"
OUT_DASHBOARD = PLOT_DIR / "vanderbilt_source_reforest_access_dashboard.png"

PROMOTION_STATUS = "source_access_verified_not_canonical_skim_produced"


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_lines(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text().splitlines() if line.strip()]


def read_counts(path: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with path.open() as handle:
        for line in handle:
            pieces = line.rstrip("\n").split("\t")
            if len(pieces) != 3:
                raise ValueError(f"Malformed counts row: {line!r}")
            hi_forward, status, entry_count = pieces
            rows.append(
                {
                    "hi_forward": hi_forward,
                    "xrdfs_status": int(status),
                    "entry_count": int(entry_count),
                }
            )
    return rows


def read_manifest(path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with path.open() as handle:
        for line in handle:
            pieces = line.rstrip("\n").split("\t")
            if len(pieces) != 2:
                raise ValueError(f"Malformed manifest row: {line!r}")
            rows.append({"hi_forward": pieces[0], "source_path": pieces[1]})
    return rows


def read_root_file_counts(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    rows: list[dict[str, object]] = []
    with path.open() as handle:
        for line in handle:
            pieces = line.rstrip("\n").split("\t")
            if len(pieces) != 5:
                raise ValueError(f"Malformed ROOT file-count row: {line!r}")
            rows.append(
                {
                    "hi_forward": pieces[0],
                    "timestamp_dir": pieces[1],
                    "leaf_dir": pieces[2],
                    "xrdfs_status": int(pieces[3]),
                    "root_file_count": int(pieces[4]),
                }
            )
    return rows


def read_json(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def classify_path(path: str) -> tuple[str, str, str]:
    name = Path(path).name
    if "TEST" in name:
        return (
            "rejected_test_probe",
            "contract_rejected",
            "Old HIForward0 TEST production is retained only as listing evidence.",
        )
    if "20260201Forest" in name:
        return (
            "rejected_obsolete_20260201Forest",
            "contract_rejected",
            "Contract rejects the obsolete 20260201Forest production pattern.",
        )
    if "20260212Forest" in name:
        return (
            "selected_20260212Forest_candidate",
            "selected_source_candidate",
            "Selected contract-compatible 20260212Forest member for canonical source skimming.",
        )
    return (
        "unclassified_candidate",
        "needs_review",
        "Unexpected Vanderbilt source member; manual review required before use.",
    )


def write_tsv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def build_dashboard(summary: dict[str, object], classified: list[dict[str, object]], root_counts: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    status_counts = Counter(str(row["classification_status"]) for row in classified)
    labels = ["selected_source_candidate", "contract_rejected", "needs_review"]
    values = [status_counts.get(label, 0) for label in labels]
    colors = ["#2f7f62", "#b45f3c", "#6f6f7a"]

    fig = plt.figure(figsize=(11.0, 7.0), dpi=160)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.15], width_ratios=[1.1, 0.9])
    ax_bar = fig.add_subplot(gs[0, 0])
    ax_text = fig.add_subplot(gs[0, 1])
    ax_dir = fig.add_subplot(gs[1, :])

    ax_bar.bar(labels, values, color=colors)
    ax_bar.set_ylabel("Manifest rows")
    ax_bar.set_title("Vanderbilt source-member classification")
    ax_bar.tick_params(axis="x", labelrotation=18)
    for idx, value in enumerate(values):
        ax_bar.text(idx, value + 0.35, str(value), ha="center", va="bottom", fontsize=9)
    ax_bar.set_ylim(0, max(values) + 5)
    ax_bar.grid(axis="y", alpha=0.25)

    ax_text.axis("off")
    lines = [
        "Recovered XRootD/VOMS access",
        f"Top-level HIForward dirs: {summary['top_level_directories']}/20",
        f"Listed source members: {summary['manifest_rows']}",
        f"Selected 20260212 members: {summary['selected_source_candidates']}/20",
        f"ROOT files enumerated: {summary['root_file_manifest_rows']}",
        f"Representative ROOT opens: {summary['root_schema_probe_opened_non_zombie_rows']}/20",
        f"Rejected 20260201 members: {summary['obsolete_20260201_rows']}",
        f"Rejected TEST members: {summary['test_probe_rows']}",
        f"Promotion status: {PROMOTION_STATUS}",
    ]
    y = 0.95
    for i, line in enumerate(lines):
        weight = "bold" if i == 0 else "normal"
        ax_text.text(0.0, y, line, transform=ax_text.transAxes, fontsize=10.5, weight=weight, va="top")
        y -= 0.12 if i == 0 else 0.105

    hi_dirs = [f"HIForward{i}" for i in range(20)]
    xvals = list(range(len(hi_dirs)))
    if root_counts:
        root_by_dir = Counter()
        for row in root_counts:
            root_by_dir[str(row["hi_forward"])] += int(row["root_file_count"])
        root_values = [root_by_dir.get(item, 0) for item in hi_dirs]
        ax_dir.bar(xvals, root_values, color="#3478a6")
        ax_dir.axhline(sum(root_values) / len(root_values), color="#333333", lw=1.0, ls="--", label="mean")
        ax_dir.set_ylabel("ROOT files")
        ax_dir.set_title("ROOT files per selected HIForward source member")
        ax_dir.legend(loc="upper right", frameon=False)
    else:
        by_dir: dict[str, Counter[str]] = {}
        for row in classified:
            by_dir.setdefault(str(row["hi_forward"]), Counter())[str(row["classification_status"])] += 1
        selected = [by_dir.get(item, Counter()).get("selected_source_candidate", 0) for item in hi_dirs]
        rejected = [by_dir.get(item, Counter()).get("contract_rejected", 0) for item in hi_dirs]
        review = [by_dir.get(item, Counter()).get("needs_review", 0) for item in hi_dirs]
        ax_dir.bar(xvals, selected, color="#2f7f62", label="selected")
        ax_dir.bar(xvals, rejected, bottom=selected, color="#b45f3c", label="rejected")
        bottoms = [a + b for a, b in zip(selected, rejected)]
        ax_dir.bar(xvals, review, bottom=bottoms, color="#6f6f7a", label="needs review")
        ax_dir.set_ylabel("Rows per directory")
        ax_dir.set_title("Per-HIForward selected/rejected listing rows")
        ax_dir.legend(loc="upper right", frameon=False, ncols=3)
    ax_dir.set_xticks(xvals)
    ax_dir.set_xticklabels([item.replace("HIForward", "HI") for item in hi_dirs], rotation=0, fontsize=8)
    ax_dir.grid(axis="y", alpha=0.25)

    fig.suptitle("Primary data source-forest access recovery", fontsize=14, weight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(OUT_DASHBOARD)
    plt.close(fig)


def main() -> int:
    top_listing = read_lines(TOP_LISTING)
    counts = read_counts(COUNTS_TSV)
    manifest = read_manifest(MANIFEST_TSV)
    root_counts = read_root_file_counts(ROOT_FILE_COUNTS_TSV)
    schema_probe = read_json(ROOT_SCHEMA_PROBE_SUMMARY)
    root_manifest_rows = len(read_lines(ROOT_FILE_MANIFEST_TSV)) if ROOT_FILE_MANIFEST_TSV.exists() else 0

    classified: list[dict[str, object]] = []
    for row in manifest:
        classification, status, note = classify_path(row["source_path"])
        classified.append(
            {
                "hi_forward": row["hi_forward"],
                "source_path": row["source_path"],
                "source_member": Path(row["source_path"]).name,
                "classification": classification,
                "classification_status": status,
                "promotion_status": PROMOTION_STATUS,
                "note": note,
            }
        )

    selected = [row for row in classified if row["classification_status"] == "selected_source_candidate"]
    selected_dirs = sorted({str(row["hi_forward"]) for row in selected}, key=lambda item: int(item.replace("HIForward", "")))
    expected_dirs = [f"HIForward{i}" for i in range(20)]
    missing_selected_dirs = [item for item in expected_dirs if item not in selected_dirs]
    duplicate_selected_dirs = sorted(
        item for item, count in Counter(str(row["hi_forward"]) for row in selected).items() if count > 1
    )
    status_counts = Counter(str(row["classification_status"]) for row in classified)
    class_counts = Counter(str(row["classification"]) for row in classified)
    failed_count_rows = [row for row in counts if int(row["xrdfs_status"]) != 0]
    failed_root_leaf_rows = [row for row in root_counts if int(row["xrdfs_status"]) != 0]
    root_files_by_hi = Counter()
    for row in root_counts:
        root_files_by_hi[str(row["hi_forward"])] += int(row["root_file_count"])

    selected_rows = [
        {
            "hi_forward": row["hi_forward"],
            "selected_source_path": row["source_path"],
            "source_member": row["source_member"],
            "selection_status": row["classification_status"],
            "promotion_status": PROMOTION_STATUS,
            "next_action": "Run bounded schema/open probes, then produce accepted canonical skims from these source members.",
        }
        for row in selected
    ]

    classification_columns = [
        "hi_forward",
        "source_path",
        "source_member",
        "classification",
        "classification_status",
        "promotion_status",
        "note",
    ]
    selected_columns = [
        "hi_forward",
        "selected_source_path",
        "source_member",
        "selection_status",
        "promotion_status",
        "next_action",
    ]
    write_tsv(OUT_CLASSIFICATION, classified, classification_columns)
    write_tsv(OUT_SELECTED, selected_rows, selected_columns)

    summary: dict[str, object] = {
        "accepted_scope_requested": (
            "Recover and summarize Vanderbilt source-forest XRootD access; not a canonical skim, "
            "not final raw yields, and not final correction-stack inputs."
        ),
        "promotion_status": PROMOTION_STATUS,
        "access_route": "lxplus VOMS proxy plus xrdfs to root://xrootd-vanderbilt.sites.opensciencegrid.org",
        "proxy_validity_observed": "valid until 2026-06-20 11:20:05 CEST during the probe",
        "top_level_directories": len(top_listing),
        "counts_rows": len(counts),
        "manifest_rows": len(manifest),
        "selected_source_candidates": len(selected),
        "selected_hi_forward_directories": selected_dirs,
        "selected_hi_forward_complete": selected_dirs == expected_dirs and not duplicate_selected_dirs,
        "missing_selected_hi_forward_directories": missing_selected_dirs,
        "duplicate_selected_hi_forward_directories": duplicate_selected_dirs,
        "failed_xrdfs_count_rows": len(failed_count_rows),
        "root_leaf_count_rows": len(root_counts),
        "root_file_manifest_rows": root_manifest_rows,
        "root_file_total_from_counts": sum(root_files_by_hi.values()),
        "root_file_counts_by_hi_forward": dict(sorted(root_files_by_hi.items(), key=lambda item: int(item[0].replace("HIForward", "")))),
        "root_file_min_per_hi_forward": min(root_files_by_hi.values()) if root_files_by_hi else 0,
        "root_file_max_per_hi_forward": max(root_files_by_hi.values()) if root_files_by_hi else 0,
        "failed_root_leaf_rows": len(failed_root_leaf_rows),
        "root_schema_probe_rows": int(schema_probe.get("probed_rows", 0) or 0),
        "root_schema_probe_opened_non_zombie_rows": int(schema_probe.get("opened_non_zombie_rows", 0) or 0),
        "root_schema_probe_opened_with_candidate_trees": int(schema_probe.get("opened_with_candidate_trees", 0) or 0),
        "root_schema_probe_status_counts": schema_probe.get("probe_status_counts", {}),
        "classification_status_counts": dict(status_counts),
        "classification_counts": dict(class_counts),
        "obsolete_20260201_rows": class_counts["rejected_obsolete_20260201Forest"],
        "test_probe_rows": class_counts["rejected_test_probe"],
        "needs_review_rows": status_counts["needs_review"],
        "outputs": {
            "classification_tsv": rel(OUT_CLASSIFICATION),
            "selected_sources_tsv": rel(OUT_SELECTED),
            "summary_json": rel(OUT_SUMMARY),
            "dashboard_png": rel(OUT_DASHBOARD),
        },
        "source_inputs": {
            "top_listing": rel(TOP_LISTING),
            "counts_tsv": rel(COUNTS_TSV),
            "manifest_tsv": rel(MANIFEST_TSV),
            "stderr_log": rel(STDERR_LOG),
            "root_file_manifest_tsv": rel(ROOT_FILE_MANIFEST_TSV),
            "root_file_counts_tsv": rel(ROOT_FILE_COUNTS_TSV),
            "root_file_stderr_log": rel(ROOT_FILE_STDERR_LOG),
            "root_schema_probe_csv": rel(ROOT_SCHEMA_PROBE_CSV),
            "root_schema_probe_summary": rel(ROOT_SCHEMA_PROBE_SUMMARY),
        },
        "source_sha256": {
            "top_listing": sha256(TOP_LISTING),
            "counts_tsv": sha256(COUNTS_TSV),
            "manifest_tsv": sha256(MANIFEST_TSV),
            "stderr_log": sha256(STDERR_LOG),
            "root_file_manifest_tsv": sha256(ROOT_FILE_MANIFEST_TSV) if ROOT_FILE_MANIFEST_TSV.exists() else None,
            "root_file_counts_tsv": sha256(ROOT_FILE_COUNTS_TSV) if ROOT_FILE_COUNTS_TSV.exists() else None,
            "root_file_stderr_log": sha256(ROOT_FILE_STDERR_LOG) if ROOT_FILE_STDERR_LOG.exists() else None,
            "root_schema_probe_csv": sha256(ROOT_SCHEMA_PROBE_CSV) if ROOT_SCHEMA_PROBE_CSV.exists() else None,
            "root_schema_probe_summary": sha256(ROOT_SCHEMA_PROBE_SUMMARY) if ROOT_SCHEMA_PROBE_SUMMARY.exists() else None,
        },
        "remaining_blockers": [
            "Build accepted canonical data skims from the selected source members.",
            "Validate event-denominator preservation, trigger branches, leading-track objects, and D0 candidate branches.",
            "Promote only after checksum, schema, and reviewer-gate artifacts are complete.",
        ],
    }

    build_dashboard(summary, classified, root_counts)
    summary["outputs"]["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    summary["outputs"]["classification_tsv_sha256"] = sha256(OUT_CLASSIFICATION)
    summary["outputs"]["selected_sources_tsv_sha256"] = sha256(OUT_SELECTED)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
