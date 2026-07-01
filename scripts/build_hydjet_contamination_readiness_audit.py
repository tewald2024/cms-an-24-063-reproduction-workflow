#!/usr/bin/env python3
"""Build a local HYDJET contamination-readiness audit for Figure 019.

The existing workspace has DAS metadata for HYDJET candidate samples and a first-20
GenHI probe proving the `heavyIon::HLT` product can be read for b/Ncoll-style Glauber
variables. This audit turns those inputs into reviewable source/readout evidence.
It must not be used as a final hadronic-contamination efficiency or normalization.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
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
import numpy as np
from PIL import Image


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
MANIFEST_CSV = RUN_DIR / "das_manifests" / "real_das_dataset_manifest.csv"
PROBE_CSV = RUN_DIR / "branch_probes" / "hydjet_genhi_first20_probe.csv"
PROBE_JSON = RUN_DIR / "branch_probes" / "hydjet_genhi_first20_probe.json"
PLOT_DIR = WORKDIR / "plots" / "figure_019"

DATASET_AUDIT_CSV = DERIVED_DIR / "figure019_hydjet_dataset_readiness_audit.csv"
PROBE_SUMMARY_CSV = DERIVED_DIR / "figure019_hydjet_genhi_probe_summary.csv"
READINESS_GATE_CSV = DERIVED_DIR / "figure019_hydjet_contamination_readiness_gate_audit.csv"
SUMMARY_JSON = DERIVED_DIR / "figure019_hydjet_contamination_readiness_summary.json"
PLOT_PNG = PLOT_DIR / "figure019_hydjet_contamination_readiness_dashboard.png"

PROMOTION_STATUS = "readiness_only_first20_genhi_no_full_cutflow"

DATASET_COLUMNS = [
    "dataset_role",
    "dataset",
    "primary_dataset",
    "processing_string",
    "data_tier",
    "n_files",
    "n_events",
    "n_lumis",
    "file_size_bytes",
    "dataset_status",
    "xrootd_stat_first_file",
    "first_file",
    "site_locations",
    "parent_dataset_sample",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

PROBE_SUMMARY_COLUMNS = [
    "probe_item",
    "value",
    "unit",
    "source_artifact",
    "evidence_status",
    "promotion_status",
    "caveat",
]

READINESS_GATE_COLUMNS = [
    "audit_item",
    "requirement",
    "current_evidence",
    "evidence_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def truthy(value: object) -> bool:
    return str(value).strip().lower() in {"1", "true", "t", "yes", "y"}


def hydjet_manifest_rows() -> list[dict[str, str]]:
    rows = [row for row in read_csv(MANIFEST_CSV) if row.get("role") == "hydjet_candidate"]
    if not rows:
        raise ValueError("No hydjet_candidate rows found in DAS manifest")
    return rows


def build_dataset_audit(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for row in rows:
        out.append(
            {
                "dataset_role": row["role"],
                "dataset": row["dataset"],
                "primary_dataset": row["primary_dataset"],
                "processing_string": row["processing_string"],
                "data_tier": row["data_tier"],
                "n_files": row["n_files"],
                "n_events": row["n_events"],
                "n_lumis": row["n_lumis"],
                "file_size_bytes": row["file_size"],
                "dataset_status": row["dataset_status"],
                "xrootd_stat_first_file": row["xrootd_stat_first_file"],
                "first_file": row["first_file"],
                "site_locations": row["site_locations"],
                "parent_dataset_sample": row["parent_dataset_sample"],
                "current_evidence": rel(MANIFEST_CSV),
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "DAS sample is identified and first-file access was checked, but no full HYDJET "
                    "event loop, event-selection cutflow, or D0-yield contamination normalization exists."
                ),
                "next_action": (
                    "Run the accepted HYDJET event loop over the final sample set with b/Ncoll bins, "
                    "selection-stage numerators/denominators, weights, and uncertainty propagation."
                ),
            }
        )
    return out


def load_probe() -> tuple[list[dict[str, str]], dict[str, object]]:
    rows = read_csv(PROBE_CSV)
    if not rows:
        raise ValueError("HYDJET GenHI probe CSV has no rows")
    meta = json.loads(PROBE_JSON.read_text())
    return rows, meta


def values(rows: list[dict[str, str]], key: str) -> np.ndarray:
    return np.array([float(row[key]) for row in rows], dtype=float)


def build_probe_summary(rows: list[dict[str, str]], meta: dict[str, object]) -> tuple[list[dict[str, object]], dict[str, object]]:
    valid = np.array([truthy(row["product_valid"]) for row in rows], dtype=bool)
    b = values(rows, "b")
    ncoll = values(rows, "Ncoll")
    npart = values(rows, "Npart")
    nhard = values(rows, "Nhard")
    label = ":".join(str(part) for part in meta.get("label", []))
    probe_stats = {
        "probe_events": len(rows),
        "valid_probe_events": int(valid.sum()),
        "valid_probe_fraction": float(valid.mean()),
        "b_min_fm": float(np.min(b)),
        "b_max_fm": float(np.max(b)),
        "b_mean_fm": float(np.mean(b)),
        "ncoll_min": int(np.min(ncoll)),
        "ncoll_max": int(np.max(ncoll)),
        "ncoll_mean": float(np.mean(ncoll)),
        "npart_min": int(np.min(npart)),
        "npart_max": int(np.max(npart)),
        "nhard_min": int(np.min(nhard)),
        "nhard_max": int(np.max(nhard)),
        "b_ge_14_count": int(np.sum(b >= 14.0)),
        "ncoll_ge_50_count": int(np.sum(ncoll >= 50.0)),
        "product_label": label,
        "probe_dataset": str(meta.get("dataset", "")),
        "probe_file": str(meta.get("file", "")),
    }
    source = f"{rel(PROBE_CSV)}; {rel(PROBE_JSON)}"
    rows_out = [
        ("probe_events", probe_stats["probe_events"], "events", "present", "First-20 HYDJET GenHI probe rows."),
        ("valid_probe_events", probe_stats["valid_probe_events"], "events", "present", "Rows with product_valid=true."),
        ("valid_probe_fraction", probe_stats["valid_probe_fraction"], "fraction", "present", "First-20 readout validity only."),
        ("product_label", probe_stats["product_label"], "EDM label", "present", "Probe label used for GenHI readout."),
        ("b_min", probe_stats["b_min_fm"], "fm", "present", "Minimum b in first-20 probe."),
        ("b_max", probe_stats["b_max_fm"], "fm", "present", "Maximum b in first-20 probe."),
        ("b_mean", probe_stats["b_mean_fm"], "fm", "present", "Mean b in first-20 probe."),
        ("Ncoll_min", probe_stats["ncoll_min"], "count", "present", "Minimum Ncoll in first-20 probe."),
        ("Ncoll_max", probe_stats["ncoll_max"], "count", "present", "Maximum Ncoll in first-20 probe."),
        ("Ncoll_mean", probe_stats["ncoll_mean"], "count", "present", "Mean Ncoll in first-20 probe."),
        ("Npart_range", f"{probe_stats['npart_min']}-{probe_stats['npart_max']}", "count", "present", "Npart range in first-20 probe."),
        ("Nhard_range", f"{probe_stats['nhard_min']}-{probe_stats['nhard_max']}", "count", "present", "Nhard range in first-20 probe."),
        ("b_ge_14_count", probe_stats["b_ge_14_count"], "events", "present", "Peripheral-like count in first-20 probe, not a physics bin."),
        ("Ncoll_ge_50_count", probe_stats["ncoll_ge_50_count"], "events", "present", "High-Ncoll count in first-20 probe, not a physics bin."),
    ]
    summary_rows = [
        {
            "probe_item": item,
            "value": value,
            "unit": unit,
            "source_artifact": source,
            "evidence_status": status,
            "promotion_status": PROMOTION_STATUS,
            "caveat": caveat,
        }
        for item, value, unit, status, caveat in rows_out
    ]
    return summary_rows, probe_stats


def build_readiness_gate(dataset_rows: list[dict[str, object]], probe_rows: list[dict[str, str]]) -> list[dict[str, object]]:
    evidence = f"{rel(MANIFEST_CSV)}; {rel(PROBE_CSV)}; {rel(PROBE_JSON)}"
    valid = sum(1 for row in probe_rows if truthy(row["product_valid"]))
    gate_specs = [
        (
            "hydjet_dataset_manifest",
            "Identify HYDJET candidate MINIAODSIM datasets and access status.",
            f"{len(dataset_rows)} candidate rows in DAS manifest",
            "present_readiness",
            PROMOTION_STATUS,
            "Final accepted HYDJET sample choice is not frozen.",
            "Select the final HYDJET production and record accepted file manifest/checksums.",
        ),
        (
            "xrootd_first_file_access",
            "Check that each candidate has a reachable first XRootD file.",
            f"{sum(1 for row in dataset_rows if row['xrootd_stat_first_file'] == 'ok')} first-file checks ok",
            "present_readiness",
            PROMOTION_STATUS,
            "First-file access is not a full production read.",
            "Run a full file-manifest validation before final production.",
        ),
        (
            "genhi_product_readout",
            "Read the GenHI heavyIon product used for b/Ncoll/Npart/Nhard.",
            f"{valid}/{len(probe_rows)} first-20 rows valid",
            "present_readiness",
            PROMOTION_STATUS,
            "Only a first-20 probe exists.",
            "Run the full HYDJET GenHI reader over the accepted file set.",
        ),
        (
            "b_ncoll_variables",
            "Record b and Ncoll variables needed by Figure 019.",
            rel(PROBE_CSV),
            "present_readiness",
            PROMOTION_STATUS,
            "Only first-20 rows are present; no final binning or weights.",
            "Fill final b/Ncoll bins with all accepted events and propagated weights.",
        ),
        (
            "full_file_event_loop",
            "Loop all accepted HYDJET files.",
            "missing",
            "missing_final_input",
            "blocked_missing_full_hydjet_loop",
            "No full-file HYDJET loop output exists in the workspace.",
            "Produce event-level HYDJET sidecars with file/job provenance.",
        ),
        (
            "selection_stage_cutflow",
            "Apply the final event selection and record stage numerators/denominators.",
            "missing",
            "missing_final_input",
            "blocked_missing_stage_cutflow",
            "No weighted HYDJET stage cutflow exists.",
            "Apply vertex, filters, ZDC topology, HF-gap, and D0-candidate stages.",
        ),
        (
            "contamination_normalization",
            "Convert selected HYDJET yields to the hadronic-contamination estimate.",
            "missing",
            "missing_final_input",
            "blocked_missing_contamination_normalization",
            "No contamination normalization or bias treatment exists.",
            "Define the normalization, centrality/peripheral bias treatment, and uncertainty model.",
        ),
        (
            "d0_yield_coupling",
            "Propagate contamination to the D0-yield or cross-section correction.",
            "missing",
            "missing_final_input",
            "blocked_missing_d0_yield_coupling",
            "No D0-yield contamination correction table exists.",
            "Attach contamination estimates to the final bin-level correction stack.",
        ),
    ]
    return [
        {
            "audit_item": item,
            "requirement": requirement,
            "current_evidence": current if current == "missing" else f"{current}; {evidence}",
            "evidence_status": evidence_status,
            "promotion_status": promotion,
            "blocking_gap": blocker,
            "next_action": next_action,
        }
        for item, requirement, current, evidence_status, promotion, blocker, next_action in gate_specs
    ]


def build_summary(
    manifest_rows: list[dict[str, str]],
    dataset_rows: list[dict[str, object]],
    probe_stats: dict[str, object],
    probe_summary_rows: list[dict[str, object]],
    gate_rows: list[dict[str, object]],
) -> dict[str, object]:
    probe_dataset = str(probe_stats["probe_dataset"])
    primary = next((row for row in manifest_rows if row["dataset"] == probe_dataset), manifest_rows[0])
    total_events = sum(int(row["n_events"]) for row in manifest_rows)
    total_files = sum(int(row["n_files"]) for row in manifest_rows)
    blocked_gate_rows = sum(1 for row in gate_rows if str(row["evidence_status"]).startswith("missing"))
    present_gate_rows = len(gate_rows) - blocked_gate_rows
    return {
        "accepted_scope_requested": (
            "Local HYDJET source/readout readiness audit for Figure 019; not a final "
            "hadronic-contamination efficiency, cutflow, bias correction, or D0-yield normalization."
        ),
        "dataset_audit_rows": len(dataset_rows),
        "probe_summary_rows": len(probe_summary_rows),
        "readiness_gate_rows": len(gate_rows),
        "present_readiness_gate_rows": present_gate_rows,
        "blocked_final_gate_rows": blocked_gate_rows,
        "hydjet_candidate_datasets": len(manifest_rows),
        "hydjet_candidate_total_events": total_events,
        "hydjet_candidate_total_files": total_files,
        "primary_probe_dataset": probe_dataset,
        "primary_probe_dataset_events": int(primary["n_events"]),
        "primary_probe_dataset_files": int(primary["n_files"]),
        "primary_probe_xrootd_status": primary["xrootd_stat_first_file"],
        "probe_events": probe_stats["probe_events"],
        "valid_probe_events": probe_stats["valid_probe_events"],
        "valid_probe_fraction": probe_stats["valid_probe_fraction"],
        "b_min_fm": probe_stats["b_min_fm"],
        "b_max_fm": probe_stats["b_max_fm"],
        "ncoll_min": probe_stats["ncoll_min"],
        "ncoll_max": probe_stats["ncoll_max"],
        "npart_max": probe_stats["npart_max"],
        "product_label": probe_stats["product_label"],
        "source_manifest": rel(MANIFEST_CSV),
        "source_manifest_sha256": sha256(MANIFEST_CSV),
        "source_probe_csv": rel(PROBE_CSV),
        "source_probe_csv_sha256": sha256(PROBE_CSV),
        "source_probe_json": rel(PROBE_JSON),
        "source_probe_json_sha256": sha256(PROBE_JSON),
        "promotion_status": PROMOTION_STATUS,
        "outputs": {
            "dataset_audit_csv": rel(DATASET_AUDIT_CSV),
            "probe_summary_csv": rel(PROBE_SUMMARY_CSV),
            "readiness_gate_csv": rel(READINESS_GATE_CSV),
            "summary_json": rel(SUMMARY_JSON),
            "dashboard_png": rel(PLOT_PNG),
        },
        "remaining_blockers": [
            "The final accepted HYDJET sample and full file manifest are not frozen.",
            "No full HYDJET event loop exists over the accepted file set.",
            "No weighted event-selection stage cutflow exists in b/Ncoll bins.",
            "No hadronic-contamination normalization, bias treatment, or uncertainty model exists.",
            "No D0-yield contamination correction is attached to the final correction stack.",
        ],
    }


def short_dataset_label(row: dict[str, str]) -> str:
    processing = row["processing_string"]
    if "Winter24" in processing and "FEVT" not in processing and "pilot" not in processing:
        return "Winter24\nNoPU"
    if "FEVTDEBUGHLT" in processing:
        return "Winter24\nFEVT"
    if "Winter24" in processing and "pilot" in processing:
        return "Winter24\npilot"
    if "Winter25" in processing and "pilot" in processing:
        return "Winter25\npilot"
    return "Winter25\nquenched"


def build_dashboard(
    manifest_rows: list[dict[str, str]],
    probe_rows: list[dict[str, str]],
    gate_rows: list[dict[str, object]],
    summary: dict[str, object],
) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.set_facecolor("white")
    fig.suptitle("Figure 019 HYDJET Contamination Readiness", fontsize=17, fontweight="bold")

    ax = axes[0, 0]
    labels = [short_dataset_label(row) for row in manifest_rows]
    events_m = [int(row["n_events"]) / 1.0e6 for row in manifest_rows]
    files = [int(row["n_files"]) for row in manifest_rows]
    x = np.arange(len(labels))
    bars = ax.bar(x, events_m, color=["#4f8a8b", "#6b5aa6", "#d19a3a", "#3b7f5a", "#c35d5d"])
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("events (millions)")
    ax.set_title("HYDJET candidate DAS samples")
    ax.set_ylim(0, max(events_m) * 1.22)
    ax.grid(True, axis="y", alpha=0.25)
    for i, (bar, event_count, file_count) in enumerate(zip(bars, events_m, files)):
        ax.text(
            i,
            bar.get_height() + max(events_m) * 0.025,
            f"{event_count:.2f}M\n{file_count} files",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    ax = axes[0, 1]
    b = values(probe_rows, "b")
    ncoll = values(probe_rows, "Ncoll")
    npart = values(probe_rows, "Npart")
    sc = ax.scatter(b, ncoll, s=40 + npart * 1.2, c=npart, cmap="viridis", edgecolor="#222222", linewidth=0.35)
    ax.set_xlabel("b from GenHI first-20 probe (fm)")
    ax.set_ylabel("Ncoll")
    ax.set_title("First-20 Glauber-variable readout")
    ax.grid(True, alpha=0.25)
    cbar = fig.colorbar(sc, ax=ax)
    cbar.set_label("Npart")

    ax = axes[1, 0]
    readiness = [
        ("DAS\nsamples", 1),
        ("XRootD\nfirst file", 1),
        ("GenHI\nproduct", 1),
        ("b/Ncoll\nreadout", 1),
        ("full file\nloop", 0),
        ("weighted\ncutflow", 0),
        ("normalization\nuncertainty", 0),
        ("D0-yield\ncoupling", 0),
    ]
    r_labels = [item[0] for item in readiness]
    r_values = [item[1] for item in readiness]
    colors = ["#3b7f5a" if value else "#c35d5d" for value in r_values]
    ax.bar(np.arange(len(r_labels)), [1] * len(r_labels), color="#d8d8d8")
    ax.bar(np.arange(len(r_labels)), r_values, color=colors)
    ax.set_xticks(np.arange(len(r_labels)))
    ax.set_xticklabels(r_labels, fontsize=8)
    ax.set_ylim(0, 1.18)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["blocked", "present"])
    ax.set_title("Promotion gates")
    ax.grid(True, axis="y", alpha=0.25)
    for i, value in enumerate(r_values):
        ax.text(i, 1.04, "present" if value else "blocked", ha="center", fontsize=8)

    ax = axes[1, 1]
    items = [row["audit_item"].replace("_", "\n") for row in gate_rows]
    vals = [1 if row["evidence_status"] == "present_readiness" else 0 for row in gate_rows]
    ax.bar(np.arange(len(items)), [1] * len(items), color=["#3b7f5a" if value else "#c35d5d" for value in vals])
    ax.set_xticks(np.arange(len(items)))
    ax.set_xticklabels(items, rotation=35, ha="right", fontsize=7)
    ax.set_ylim(0, 1)
    ax.set_yticks([])
    ax.set_title("Figure 019 evidence state")
    for i, value in enumerate(vals):
        ax.text(i, 0.5, "readiness" if value else "missing", ha="center", va="center", fontsize=8, color="white", rotation=90)

    fig.text(
        0.02,
        0.02,
        (
            f"{summary['hydjet_candidate_datasets']} candidate HYDJET datasets; "
            f"{summary['valid_probe_events']}/{summary['probe_events']} first-20 GenHI rows valid; "
            f"b={summary['b_min_fm']:.2f}-{summary['b_max_fm']:.2f} fm and "
            f"Ncoll={summary['ncoll_min']}-{summary['ncoll_max']}. "
            "Full weighted cutflow, contamination normalization, and D0-yield coupling remain blocked."
        ),
        fontsize=9,
        color="#222222",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(PLOT_PNG, dpi=180, facecolor="white", edgecolor="white", transparent=False)
    plt.close(fig)
    with Image.open(PLOT_PNG) as image:
        image.convert("RGB").save(PLOT_PNG)


def main() -> None:
    manifest_rows = hydjet_manifest_rows()
    dataset_rows = build_dataset_audit(manifest_rows)
    probe_rows, probe_meta = load_probe()
    probe_summary_rows, probe_stats = build_probe_summary(probe_rows, probe_meta)
    gate_rows = build_readiness_gate(dataset_rows, probe_rows)
    summary = build_summary(manifest_rows, dataset_rows, probe_stats, probe_summary_rows, gate_rows)
    write_csv(DATASET_AUDIT_CSV, DATASET_COLUMNS, dataset_rows)
    write_csv(PROBE_SUMMARY_CSV, PROBE_SUMMARY_COLUMNS, probe_summary_rows)
    write_csv(READINESS_GATE_CSV, READINESS_GATE_COLUMNS, gate_rows)
    build_dashboard(manifest_rows, probe_rows, gate_rows, summary)
    with SUMMARY_JSON.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
