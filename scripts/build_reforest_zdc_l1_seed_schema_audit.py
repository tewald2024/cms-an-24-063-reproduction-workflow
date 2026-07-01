#!/usr/bin/env python3
"""Build a local-only ReForest ZDC/L1/HLT seed schema audit.

The audit records what the already-probed ReForest schema can support for ZDC, L1, HLT,
prescale, event-filter, and offline-ZDC checks, and ties that schema to the exact
Figure 017/018 ReForest seed events already extracted locally. It does not extract
event-level L1 or prescale values and must not be used as a trigger-efficiency,
luminosity, prescale, or online firmware-count result.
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
import numpy as np
from PIL import Image


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
SCHEMA_JSON = RUN_DIR / "branch_probes" / "figure017_018_primary_reforest_schema_probe.json"
TRACK_EVENT_SUMMARY = DERIVED_DIR / "figure017_018_reforest_track_event_summary_rescue_exact55.csv"
RUN_PERIOD_SUMMARY = WORKDIR / "output" / "analysis_note" / "final_run_period_operational_audit_summary.json"
BRANCH_AUDIT_CSV = DERIVED_DIR / "figure070_072_reforest_zdc_l1_schema_branch_audit.csv"
SEED_AUDIT_CSV = DERIVED_DIR / "figure070_072_reforest_zdc_l1_seed_coverage_audit.csv"
SUMMARY_JSON = DERIVED_DIR / "figure070_072_reforest_zdc_l1_schema_audit_summary.json"
PLOT_DIR = WORKDIR / "plots" / "figure_070_072"
PLOT_PNG = PLOT_DIR / "figure070_072_reforest_zdc_l1_schema_audit_dashboard.png"

ZDC_PLUS_XN_GEV = 1100.0
ZDC_MINUS_XN_GEV = 1000.0

HLT_PATHS = {
    "hlt_zdc1nor_lowpt": "HLT_HIUPC_ZDC1nOR_SinglePixelTrackLowPt_MaxPixelCluster400_v8",
    "hlt_zdc1nor_minpixel": "HLT_HIUPC_ZDC1nOR_MinPixelCluster400_MaxPixelCluster10000_v8",
    "hlt_singlejet8_zdc1nxor": "HLT_HIUPC_SingleJet8_ZDC1nXOR_MaxPixelCluster50000_v2",
    "hlt_singlejet8_zdc1nasymxor": "HLT_HIUPC_SingleJet8_ZDC1nAsymXOR_MaxPixelCluster50000_v1",
}

L1_BRANCHES = {
    "l1_zdcp22": "L1_ZDCP22",
    "l1_zdcm22": "L1_ZDCM22",
    "l1_zdcp28": "L1_ZDCP28",
    "l1_zdcm28": "L1_ZDCM28",
    "l1_zdc1n_or_bptxand": "L1_ZDC1n_OR_BptxAND",
    "l1_zdc1n_xor_hf1_bptxand": "L1_ZDC1n_XOR_MinimumBiasHF1_AND_BptxAND",
    "l1_zdc1n_asymxor_hf1_bptxand": "L1_ZDC1n_AsymXOR_MinimumBiasHF1_AND_BptxAND",
}

SKIM_FILTERS = {
    "filter_primary_vertex": "pprimaryVertexFilter",
    "filter_cluster_compatibility": "pclusterCompatibilityFilter",
    "filter_zdc_0n_and": "pzdcEnergyFilter0nAnd",
    "filter_zdc_0n_or": "pzdcEnergyFilter0nOr",
    "filter_zdc_1n_or": "pzdcEnergyFilter1nOr",
    "filter_zdc_xor": "pzdcEnergyFilterXOr",
}

IDENTITY_BRANCHES = {
    "hlt_run": ("hltanalysis/HltTree", "Run"),
    "hlt_lumi": ("hltanalysis/HltTree", "LumiBlock"),
    "hlt_event": ("hltanalysis/HltTree", "Event"),
    "hi_run": ("hiEvtAnalyzer/HiTree", "run"),
    "hi_lumi": ("hiEvtAnalyzer/HiTree", "lumi"),
    "hi_event": ("hiEvtAnalyzer/HiTree", "evt"),
    "track_run": ("PbPbTracks/trackTree", "nRun"),
    "track_lumi": ("PbPbTracks/trackTree", "nLumi"),
    "track_event": ("PbPbTracks/trackTree", "nEv"),
}

OFFLINE_ZDC = {
    "hi_zdc_plus": "hiZDCplus",
    "hi_zdc_minus": "hiZDCminus",
}

BRANCH_COLUMNS = [
    "audit_group",
    "short_name",
    "tree_path",
    "branch_name",
    "present_in_schema",
    "required_for",
    "current_evidence",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

SEED_COLUMNS = [
    "run",
    "lumi",
    "event",
    "primary_dataset",
    "source_file",
    "xrootd_url",
    "track_entry",
    "processing_status",
    "passes_figure_017_hf9p2",
    "passes_figure_018_hf15",
    "figure_017_candidate_count",
    "figure_018_candidate_count",
    "min_hfemax_plus",
    "max_hfemax_plus",
    "min_d0_pt",
    "max_d0_pt",
    "min_d0_y",
    "max_d0_y",
    "total_tracks",
    "charged_tracks",
    "high_purity_tracks",
    "selected_hp_tracks_pt_gt_0p5_abs_eta_lt_2p4",
    "good_zdc_window_status",
    "zdc_l1_event_content_status",
    "promotion_status",
    "blocking_gap",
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


def load_schema() -> tuple[set[tuple[str, str]], dict[str, int]]:
    data = json.loads(SCHEMA_JSON.read_text())
    present: set[tuple[str, str]] = set()
    tree_entries: dict[str, int] = {}
    for tree in data["trees"]:
        tree_path = tree["tree_path"]
        tree_entries[tree_path] = int(tree.get("entries", 0))
        for branch in tree.get("branches", []):
            present.add((tree_path, branch["name"]))
    return present, tree_entries


def branch_row(
    present: set[tuple[str, str]],
    audit_group: str,
    short_name: str,
    tree_path: str,
    branch_name: str,
    required_for: str,
) -> dict[str, object]:
    available = (tree_path, branch_name) in present
    return {
        "audit_group": audit_group,
        "short_name": short_name,
        "tree_path": tree_path,
        "branch_name": branch_name,
        "present_in_schema": int(available),
        "required_for": required_for,
        "current_evidence": rel(SCHEMA_JSON),
        "promotion_status": "schema_present_denominator_values_blocked" if available else "missing_in_schema",
        "blocking_gap": (
            "Final denominator-level trigger, prescale, filter, and ZDC value products are not produced by this schema-only audit."
            if available
            else "Required branch was not present in the probed ReForest schema."
        ),
        "next_action": (
            "Use this schema evidence with the companion selected-seed sidecar, then build the accepted denominator-level products without changing promotion gates."
            if available
            else "Locate the correct tree or source file that contains this branch."
        ),
    }


def make_branch_audit(present: set[tuple[str, str]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for key, (tree_path, branch_name) in IDENTITY_BRANCHES.items():
        rows.append(branch_row(present, "event_identity", key, tree_path, branch_name, "same-entry event identity validation"))
    for key, branch_name in HLT_PATHS.items():
        tree_path = "hltanalysis/HltTree"
        rows.append(branch_row(present, "hlt_path", key, tree_path, branch_name, "contract HLT path bit"))
        rows.append(
            branch_row(
                present,
                "hlt_prescale",
                f"{key}_prescale_num",
                tree_path,
                f"{branch_name}_PrescaleNumerator",
                "contract HLT prescale numerator",
            )
        )
        rows.append(
            branch_row(
                present,
                "hlt_prescale",
                f"{key}_prescale_den",
                tree_path,
                f"{branch_name}_PrescaleDenominator",
                "contract HLT prescale denominator",
            )
        )
    for key, branch_name in L1_BRANCHES.items():
        tree_path = "hltanalysis/HltTree"
        rows.append(branch_row(present, "l1_zdc", key, tree_path, branch_name, "recorded L1 ZDC decision"))
        rows.append(
            branch_row(
                present,
                "l1_prescale",
                f"{key}_prescale",
                tree_path,
                f"{branch_name}_Prescl",
                "recorded L1 ZDC prescale",
            )
        )
    for key, branch_name in SKIM_FILTERS.items():
        rows.append(branch_row(present, "skim_filter", key, "skimanalysis/HltTree", branch_name, "event filter validation"))
    for key, branch_name in OFFLINE_ZDC.items():
        rows.append(branch_row(present, "offline_zdc", key, "hiEvtAnalyzer/HiTree", branch_name, "offline ZDC topology/stability check"))
    return rows


def make_seed_audit() -> list[dict[str, object]]:
    rows = []
    for row in read_csv(TRACK_EVENT_SUMMARY):
        out = {column: row.get(column, "") for column in SEED_COLUMNS}
        run = int(row["run"])
        out["good_zdc_window_status"] = "inside_good_zdc_contract_window" if 374804 <= run <= 375746 else "outside_good_zdc_contract_window"
        out["zdc_l1_event_content_status"] = "not_extracted_local_schema_only"
        out["promotion_status"] = "seed_coverage_only_not_trigger_or_lumi_input"
        out["blocking_gap"] = (
            "Exact seed event has track-side evidence, but event-level HLT/L1/filter/ZDC values "
            "are not present in local sidecars."
        )
        rows.append(out)
    return rows


def coverage(rows: list[dict[str, object]], group: str) -> tuple[int, int]:
    selected = [row for row in rows if row["audit_group"] == group]
    return sum(int(row["present_in_schema"]) for row in selected), len(selected)


def build_summary(
    branch_rows: list[dict[str, object]],
    seed_rows: list[dict[str, object]],
    tree_entries: dict[str, int],
) -> dict[str, object]:
    runs = sorted({int(row["run"]) for row in seed_rows})
    datasets = sorted({str(row["primary_dataset"]) for row in seed_rows})
    processed = [row for row in seed_rows if row["processing_status"] == "processed"]
    group_counts = {
        group: {"present": coverage(branch_rows, group)[0], "required": coverage(branch_rows, group)[1]}
        for group in sorted({str(row["audit_group"]) for row in branch_rows})
    }
    run_period = json.loads(RUN_PERIOD_SUMMARY.read_text()) if RUN_PERIOD_SUMMARY.exists() else {}
    return {
        "accepted_scope_requested": (
            "Local-only schema and seed-coverage audit for ReForest ZDC/L1/HLT/filter branches; "
            "not a denominator-level trigger efficiency, luminosity, prescale, or online firmware-count result."
        ),
        "branch_audit_rows": len(branch_rows),
        "seed_audit_rows": len(seed_rows),
        "processed_seed_events": len(processed),
        "unique_seed_runs": len(runs),
        "unique_seed_files": len({row["xrootd_url"] for row in seed_rows}),
        "run_min": min(runs),
        "run_max": max(runs),
        "run375002_seed_events": sum(1 for row in seed_rows if str(row["run"]) == "375002"),
        "seed_primary_datasets": datasets,
        "schema_group_coverage": group_counts,
        "schema_tree_entries": tree_entries,
        "good_zdc_certified_runs": run_period.get("good_zdc_certified_runs", ""),
        "good_zdc_certified_lumisections": run_period.get("good_zdc_certified_lumisections", ""),
        "offline_zdc_thresholds": {
            "plus_xn_GeV": ZDC_PLUS_XN_GEV,
            "minus_xn_GeV": ZDC_MINUS_XN_GEV,
        },
        "source_event_summary": rel(TRACK_EVENT_SUMMARY),
        "source_event_summary_sha256": sha256(TRACK_EVENT_SUMMARY),
        "source_schema_probe": rel(SCHEMA_JSON),
        "source_schema_probe_sha256": sha256(SCHEMA_JSON),
        "outputs": {
            "branch_audit_csv": rel(BRANCH_AUDIT_CSV),
            "seed_coverage_csv": rel(SEED_AUDIT_CSV),
            "summary_json": rel(SUMMARY_JSON),
            "dashboard_png": rel(PLOT_PNG),
        },
        "remaining_blockers": [
            "Final denominator-level HLT/L1/prescale/filter/ZDC products are not produced by this schema-only audit; selected-seed event values are tracked in the companion exact55 diagnostic sidecar.",
            "Run-by-run integrated luminosity over Good-ZDC lumisections remains missing.",
            "HLT overlap/exclusivity and prescale promotion remain missing.",
            "D0-binned trigger correction and high-pT leading-track trigger map remain missing.",
            "Online ZDC firmware-count turn-on source remains missing; this audit only proves ReForest branch availability.",
        ],
    }


def build_dashboard(branch_rows: list[dict[str, object]], seed_rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    fig.patch.set_facecolor("white")
    fig.suptitle("ReForest ZDC/L1 Seed Schema Audit", fontsize=17, fontweight="bold")
    for ax in axes.ravel():
        ax.set_facecolor("white")

    ax = axes[0, 0]
    groups = ["event_identity", "hlt_path", "hlt_prescale", "l1_zdc", "l1_prescale", "skim_filter", "offline_zdc"]
    present = [summary["schema_group_coverage"][group]["present"] for group in groups]
    required = [summary["schema_group_coverage"][group]["required"] for group in groups]
    x = np.arange(len(groups))
    ax.bar(x, required, color="#d8d8d8", label="required")
    ax.bar(x, present, color="#4f8a8b", label="present")
    ax.set_xticks(x)
    ax.set_xticklabels(["identity", "HLT", "HLT ps", "L1", "L1 ps", "filters", "offline ZDC"], rotation=25, ha="right")
    ax.set_ylabel("branches")
    ax.set_title("Schema coverage for ZDC/trigger audit")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(fontsize=8)
    for i, (p, r) in enumerate(zip(present, required)):
        ax.text(i, r + 0.25, f"{p}/{r}", ha="center", fontsize=8)

    ax = axes[0, 1]
    run_counts = Counter(int(row["run"]) for row in seed_rows)
    run_values = sorted(run_counts)
    ax.bar([str(run) for run in run_values], [run_counts[run] for run in run_values], color="#6b5aa6")
    ax.set_title("Exact ReForest seed coverage by run")
    ax.set_ylabel("seed events")
    ax.tick_params(axis="x", labelrotation=70, labelsize=7)
    ax.grid(True, axis="y", alpha=0.25)

    ax = axes[1, 0]
    status_labels = ["processed", "Fig. 017 pass", "Fig. 018 pass", "run 375002"]
    status_values = [
        sum(1 for row in seed_rows if row["processing_status"] == "processed"),
        sum(1 for row in seed_rows if str(row["passes_figure_017_hf9p2"]) == "1"),
        sum(1 for row in seed_rows if str(row["passes_figure_018_hf15"]) == "1"),
        sum(1 for row in seed_rows if str(row["run"]) == "375002"),
    ]
    ax.bar(status_labels, status_values, color=["#3b7f5a", "#3b7f5a", "#3b7f5a", "#c35d5d"])
    ax.set_ylim(0, max(1, len(seed_rows)))
    ax.set_title("Seed-side local evidence")
    ax.set_ylabel("events")
    ax.grid(True, axis="y", alpha=0.25)
    for i, value in enumerate(status_values):
        ax.text(i, value + 0.4, str(value), ha="center", fontsize=9)

    ax = axes[1, 1]
    blocker_labels = ["denom values", "lumi", "HLT overlap", "D0 trigger", "online ZDC"]
    blocker_values = [0, 0, 0, 0, 0]
    ax.bar(blocker_labels, blocker_values, color="#c35d5d")
    ax.set_ylim(0, 1)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["blocked", "ready"])
    ax.set_title("Promotion state")
    ax.tick_params(axis="x", labelrotation=25)
    for i in range(len(blocker_labels)):
        ax.text(i, 0.08, "blocked", ha="center", va="bottom", fontsize=9, color="#222222")

    fig.text(
        0.02,
        0.02,
        (
            f"{summary['processed_seed_events']} exact ReForest seed events over {summary['unique_seed_runs']} runs. "
            "Schema branches are present; selected-seed values exist separately, while denominator values, luminosity, and trigger corrections remain unpromoted."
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
    present, tree_entries = load_schema()
    branch_rows = make_branch_audit(present)
    seed_rows = make_seed_audit()
    summary = build_summary(branch_rows, seed_rows, tree_entries)
    write_csv(BRANCH_AUDIT_CSV, BRANCH_COLUMNS, branch_rows)
    write_csv(SEED_AUDIT_CSV, SEED_COLUMNS, seed_rows)
    build_dashboard(branch_rows, seed_rows, summary)
    with SUMMARY_JSON.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
