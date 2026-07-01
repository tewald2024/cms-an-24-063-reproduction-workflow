#!/usr/bin/env python3
"""Build a run-period and certification audit for the analysis-note package.

This is not a final luminosity or prescale result. It records public certification JSON
coverage, the contracted run window, local run/lumi seed evidence, and the remaining
operational blockers.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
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
from matplotlib.colors import ListedColormap
from PIL import Image


CONTRACT = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
CERT_DIR = NOTE_DIR / "certification_jsons"
PLOT_DIR = WORKDIR / "plots" / "figure_065_066"
GOLDEN_JSON = CERT_DIR / "Cert_Collisions2023HI_374288_375823_Golden.json"
GOOD_ZDC_JSON = CERT_DIR / "Cert_Collisions2023HI_374288_375823_Good_ZDC_Golden.json"
NORMALIZATION_AUDIT = NOTE_DIR / "final_normalization_audit.csv"
TRIGGER_FAMILY_AUDIT = NOTE_DIR / "final_trigger_lumi_family_audit.csv"
SEED_LUMI_CSV = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "figure017_018_data_d0_event_seed_with_lumi.csv"
)
AUDIT_CSV = NOTE_DIR / "final_run_period_operational_audit.csv"
JSON_SUMMARY_CSV = NOTE_DIR / "final_run_period_certification_json_summary.csv"
SUMMARY_JSON = NOTE_DIR / "final_run_period_operational_audit_summary.json"
PLOT_PNG = PLOT_DIR / "final_run_period_operational_audit_dashboard.png"

GOLDEN_URL = (
    "https://cms-service-dqmdc.web.cern.ch/CAF/certification/Collisions23HI/"
    "Cert_Collisions2023HI_374288_375823_Golden.json"
)
GOOD_ZDC_URL = (
    "https://cms-service-dqmdc.web.cern.ch/CAF/certification/Collisions23HI/"
    "Cert_Collisions2023HI_374288_375823_Good_ZDC_Golden.json"
)

AUDIT_COLUMNS = [
    "audit_item",
    "requirement",
    "value",
    "unit",
    "source_artifact",
    "source_sha256",
    "evidence_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

JSON_COLUMNS = [
    "json_name",
    "source_url",
    "local_path",
    "sha256",
    "certified_runs",
    "run_min",
    "run_max",
    "certified_intervals",
    "certified_lumisections",
    "contract_run_overlap",
    "before_contract_runs",
    "after_contract_runs",
    "evidence_status",
    "caveat",
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def contract_scalar(key: str) -> str:
    pattern = re.compile(rf"^\s*{re.escape(key)}:\s*(.+?)\s*$")
    for line in CONTRACT.read_text().splitlines():
        match = pattern.match(line)
        if match:
            return match.group(1).strip().strip('"')
    raise KeyError(key)


def contract_run_range() -> tuple[int, int]:
    text = contract_scalar("nominal_run_range")
    match = re.match(r"\[(\d+),\s*(\d+)\]", text)
    if not match:
        raise ValueError(f"Could not parse nominal_run_range={text}")
    return int(match.group(1)), int(match.group(2))


def json_stats(path: Path, source_url: str, contract_min: int, contract_max: int) -> dict[str, object]:
    data = json.loads(path.read_text())
    runs = sorted(int(run) for run in data)
    intervals = sum(len(values) for values in data.values())
    lumis = sum(hi - lo + 1 for values in data.values() for lo, hi in values)
    overlap = [run for run in runs if contract_min <= run <= contract_max]
    return {
        "json_name": path.stem,
        "source_url": source_url,
        "local_path": rel(path),
        "sha256": sha256(path),
        "certified_runs": len(runs),
        "run_min": min(runs),
        "run_max": max(runs),
        "certified_intervals": intervals,
        "certified_lumisections": lumis,
        "contract_run_overlap": len(overlap),
        "before_contract_runs": sum(run < contract_min for run in runs),
        "after_contract_runs": sum(run > contract_max for run in runs),
        "evidence_status": "downloaded_public_certification_json",
        "caveat": "Certification coverage only; not an integrated luminosity or prescale audit.",
        "_runs": runs,
        "_data": data,
    }


def normalization_value(item: str) -> str:
    for row in read_csv(NORMALIZATION_AUDIT):
        if row["item"] == item:
            return row["value"]
    raise KeyError(item)


def trigger_status(family: str, column: str) -> str:
    for row in read_csv(TRIGGER_FAMILY_AUDIT):
        if row["trigger_family"] == family:
            return row[column]
    raise KeyError(family)


def seed_lumi_stats() -> dict[str, object]:
    rows = read_csv(SEED_LUMI_CSV)
    runs = sorted({int(row["run"]) for row in rows})
    return {
        "rows": len(rows),
        "runs": len(runs),
        "run_min": min(runs),
        "run_max": max(runs),
        "source_sha256": sha256(SEED_LUMI_CSV),
    }


def audit_rows(golden: dict[str, object], good_zdc: dict[str, object]) -> list[dict[str, object]]:
    contract_min, contract_max = contract_run_range()
    golden_runs = set(golden["_runs"])
    zdc_runs = set(good_zdc["_runs"])
    seeds = seed_lumi_stats()
    source_pair = f"{rel(GOLDEN_JSON)}; {rel(GOOD_ZDC_JSON)}"
    source_pair_sha = f"{sha256(GOLDEN_JSON)}; {sha256(GOOD_ZDC_JSON)}"
    subset_status = zdc_runs.issubset(golden_runs)
    exact_contract = (
        int(good_zdc["run_min"]) == contract_min
        and int(good_zdc["run_max"]) == contract_max
        and int(good_zdc["before_contract_runs"]) == 0
        and int(good_zdc["after_contract_runs"]) == 0
    )
    rows: list[dict[str, object]] = [
        {
            "audit_item": "analysis_run_range",
            "requirement": "Contracted run range for final selected data",
            "value": f"{contract_min}-{contract_max}",
            "unit": "run",
            "source_artifact": f"{rel(CONTRACT)}; {rel(GOOD_ZDC_JSON)}",
            "source_sha256": f"{sha256(CONTRACT)}; {sha256(GOOD_ZDC_JSON)}",
            "evidence_status": "contract_and_good_zdc_json_aligned",
            "promotion_status": "certification_window_verified_not_lumi_promoted",
            "blocking_gap": "Run-by-run luminosity, prescale, and ZDC monitoring timelines are still missing.",
            "next_action": "Produce the run/lumi/prescale table and ZDC monitoring timeline from OMS/brilcalc or accepted equivalents.",
        },
        {
            "audit_item": "original_golden_json",
            "requirement": "Record original Collisions2023HI Golden JSON coverage",
            "value": f"{golden['certified_runs']} runs; {golden['certified_lumisections']} lumi sections",
            "unit": "runs; lumi_sections",
            "source_artifact": rel(GOLDEN_JSON),
            "source_sha256": sha256(GOLDEN_JSON),
            "evidence_status": "downloaded_public_certification_json",
            "promotion_status": "source_evidence_only",
            "blocking_gap": "Golden JSON alone does not encode the final Good-ZDC restriction or integrated luminosity.",
            "next_action": "Use as a reference input when building the final Good-ZDC and luminosity audit.",
        },
        {
            "audit_item": "good_zdc_golden_json",
            "requirement": "Record Good-ZDC Golden JSON coverage",
            "value": f"{good_zdc['certified_runs']} runs; {good_zdc['certified_lumisections']} lumi sections",
            "unit": "runs; lumi_sections",
            "source_artifact": rel(GOOD_ZDC_JSON),
            "source_sha256": sha256(GOOD_ZDC_JSON),
            "evidence_status": "downloaded_public_certification_json",
            "promotion_status": "source_evidence_only",
            "blocking_gap": "Good-ZDC certification coverage is not a lumi/prescale integration.",
            "next_action": "Integrate certified lumisections with the final HLT/prescale and luminosity accounting.",
        },
        {
            "audit_item": "good_zdc_exact_contract_alignment",
            "requirement": "Check whether Good-ZDC JSON spans only the contracted analysis window",
            "value": str(exact_contract),
            "unit": "boolean",
            "source_artifact": source_pair,
            "source_sha256": source_pair_sha,
            "evidence_status": "verified_from_json",
            "promotion_status": "certification_window_verified_not_lumi_promoted",
            "blocking_gap": "This verifies run-window alignment, not detector stability or luminosity integration.",
            "next_action": "Use the alignment as the run-range anchor for the final operational audit.",
        },
        {
            "audit_item": "good_zdc_subset_of_golden",
            "requirement": "Check whether Good-ZDC JSON is a subset of the original Golden JSON runs",
            "value": str(subset_status),
            "unit": "boolean",
            "source_artifact": source_pair,
            "source_sha256": source_pair_sha,
            "evidence_status": "verified_from_json",
            "promotion_status": "certification_consistency_verified",
            "blocking_gap": "Run-level subset consistency does not replace lumisection-level stability review.",
            "next_action": "Carry the JSON subset check into the final run/lumi audit report.",
        },
        {
            "audit_item": "figure017018_seed_lumi_crosscheck",
            "requirement": "Record local real-data run/lumi seed evidence",
            "value": f"{seeds['rows']} seed rows across {seeds['runs']} runs, {seeds['run_min']}-{seeds['run_max']}",
            "unit": "rows; runs",
            "source_artifact": rel(SEED_LUMI_CSV),
            "source_sha256": seeds["source_sha256"],
            "evidence_status": "partial_local_seed_run_lumi_evidence",
            "promotion_status": "diagnostic_only",
            "blocking_gap": "Seed-event coverage is not a run-by-run selected-event or luminosity table.",
            "next_action": "Use only as a cross-check that local data seeds lie inside the certified Good-ZDC range.",
        },
        {
            "audit_item": "final_luminosity_target",
            "requirement": "Record contract final luminosity target",
            "value": normalization_value("final_luminosity"),
            "unit": "nb^-1",
            "source_artifact": rel(NORMALIZATION_AUDIT),
            "source_sha256": sha256(NORMALIZATION_AUDIT),
            "evidence_status": "contract_target_recorded",
            "promotion_status": "not_promoted_final_lumi_audit_missing",
            "blocking_gap": "Independent luminosity integration and uncertainty propagation are missing.",
            "next_action": "Run brilcalc/OMS-equivalent luminosity integration over the Good-ZDC certified lumisections.",
        },
        {
            "audit_item": "low_pt_effective_lumi_target",
            "requirement": "Record low-pT trigger-family effective luminosity target",
            "value": normalization_value("low_pt_effective_lumi"),
            "unit": "nb^-1",
            "source_artifact": rel(TRIGGER_FAMILY_AUDIT),
            "source_sha256": sha256(TRIGGER_FAMILY_AUDIT),
            "evidence_status": "contract_target_recorded",
            "promotion_status": "not_promoted_prescale_decomposition_missing",
            "blocking_gap": trigger_status("low_pT_2_5", "missing_inputs"),
            "next_action": "Resolve whether the low-pT effective luminosity replaces or accompanies the prescale factor.",
        },
        {
            "audit_item": "high_pt_combined_lumi_target",
            "requirement": "Record high-pT trigger-family luminosity before final HFET scale",
            "value": normalization_value("high_pt_combined_lumi_before_final_hfet_scale"),
            "unit": "nb^-1",
            "source_artifact": rel(TRIGGER_FAMILY_AUDIT),
            "source_sha256": sha256(TRIGGER_FAMILY_AUDIT),
            "evidence_status": "contract_target_recorded",
            "promotion_status": "not_promoted_hfet_scale_and_prescale_audit_missing",
            "blocking_gap": trigger_status("high_pT_5_12", "missing_inputs"),
            "next_action": "Produce final HFET scale, overlap/exclusivity, and selected-event trigger-correction audit.",
        },
        {
            "audit_item": "excluded_before_374804",
            "requirement": "Record reason for excluding runs before the analysis window",
            "value": contract_scalar("excluded_reason_before_374804"),
            "unit": "",
            "source_artifact": rel(CONTRACT),
            "source_sha256": sha256(CONTRACT),
            "evidence_status": "contract_reason_recorded",
            "promotion_status": "reason_not_independently_audited",
            "blocking_gap": "No independent L1 seed-threshold timeline is reproduced locally.",
            "next_action": "Retrieve or build an operational trigger-threshold timeline around run 374804.",
        },
        {
            "audit_item": "excluded_after_375746",
            "requirement": "Record reason for excluding runs after the analysis window",
            "value": contract_scalar("excluded_reason_after_375746"),
            "unit": "",
            "source_artifact": rel(CONTRACT),
            "source_sha256": sha256(CONTRACT),
            "evidence_status": "contract_reason_recorded",
            "promotion_status": "reason_not_independently_audited",
            "blocking_gap": "No independent ZDC monitoring/offline-sum timeline is reproduced locally.",
            "next_action": "Retrieve or build a ZDC monitoring and trigger-availability timeline after run 375746.",
        },
        {
            "audit_item": "zdc_monitoring_timeline",
            "requirement": "Show ZDC monitoring/offline-sum stability across the run period",
            "value": "missing",
            "unit": "",
            "source_artifact": "plots/figure_006; plots/figure_007",
            "source_sha256": "",
            "evidence_status": "offline_diagnostics_present_timeline_missing",
            "promotion_status": "blocked_monitoring_timeline_missing",
            "blocking_gap": "Offline ZDC and EmptyBX diagnostics exist, but no run-period ZDC monitoring timeline is available.",
            "next_action": "Build run-binned ZDC stability and online/offline correlation products.",
        },
        {
            "audit_item": "final_run_lumi_prescale_gate",
            "requirement": "Promote run/lumi/prescale inputs to final correction stack",
            "value": "not_ready",
            "unit": "",
            "source_artifact": f"{rel(NORMALIZATION_AUDIT)}; {rel(TRIGGER_FAMILY_AUDIT)}",
            "source_sha256": f"{sha256(NORMALIZATION_AUDIT)}; {sha256(TRIGGER_FAMILY_AUDIT)}",
            "evidence_status": "audit_inputs_present",
            "promotion_status": "blocked_final_lumi_prescale_audit_missing",
            "blocking_gap": "No final run-by-run luminosity, trigger overlap, prescale, or Good-ZDC comparison table exists.",
            "next_action": "Produce the final run/lumi/prescale audit and update final correction-stack rows.",
        },
    ]
    return rows


def make_plot(golden: dict[str, object], good_zdc: dict[str, object], audit: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    contract_min, contract_max = contract_run_range()
    fig = plt.figure(figsize=(13.8, 5.2), facecolor="white")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.28, 0.95, 1.12], wspace=0.58)

    ax_timeline = fig.add_subplot(gs[0, 0])
    golden_runs = np.asarray(golden["_runs"], dtype=int)
    zdc_runs = np.asarray(good_zdc["_runs"], dtype=int)
    ax_timeline.axvspan(contract_min, contract_max, color="#eaf6ed", alpha=0.9)
    ax_timeline.scatter(golden_runs, np.full(len(golden_runs), 1.0), marker="|", s=120, color="#586675")
    ax_timeline.scatter(zdc_runs, np.full(len(zdc_runs), 0.45), marker="|", s=150, color="#37844a")
    ax_timeline.text(
        0.99,
        0.09,
        f"contract: {contract_min}-{contract_max}",
        transform=ax_timeline.transAxes,
        ha="right",
        va="bottom",
        fontsize=8,
        color="#37844a",
    )
    ax_timeline.set_title("Certified run coverage", fontsize=12)
    ax_timeline.set_xlabel("run")
    ax_timeline.set_yticks([0.45, 1.0], ["Good-ZDC", "Golden"])
    ax_timeline.set_ylim(0.18, 1.12)
    ax_timeline.set_xlim(min(golden_runs) - 20, max(golden_runs) + 20)
    ax_timeline.grid(axis="x", color="#d8dee6", linewidth=0.6)

    ax_counts = fig.add_subplot(gs[0, 1])
    labels = ["Golden", "Good-ZDC"]
    run_counts = [int(golden["certified_runs"]), int(good_zdc["certified_runs"])]
    lumi_counts = [int(golden["certified_lumisections"]), int(good_zdc["certified_lumisections"])]
    x = np.arange(len(labels))
    ax_counts.bar(x - 0.18, run_counts, width=0.34, color="#5176a3", label="runs")
    ax_counts.set_ylabel("certified runs")
    ax_counts.set_xticks(x, labels)
    ax_counts.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_counts.set_axisbelow(True)
    ax_lumi = ax_counts.twinx()
    ax_lumi.bar(x + 0.18, lumi_counts, width=0.34, color="#d7b84d", label="lumi sections")
    ax_lumi.set_yticks([])
    ax_counts.set_title("JSON coverage", fontsize=12)
    for index, count in enumerate(run_counts):
        ax_counts.text(index - 0.18, count + 2, str(count), ha="center", fontsize=8)
    for index, count in enumerate(lumi_counts):
        ax_lumi.text(index + 0.18, count + 750, str(count), ha="center", fontsize=8)

    ax_ready = fig.add_subplot(gs[0, 2])
    readiness = [
        ("public JSONs", 2),
        ("run-window alignment", 2),
        ("seed run/lumi check", 1),
        ("final lumi integration", 0),
        ("prescale decomposition", 0),
        ("ZDC monitoring timeline", 0),
        ("final promotion", 0),
    ]
    status_matrix = np.asarray([[status] for _, status in readiness], dtype=float)
    cmap = ListedColormap(["#c65b55", "#d7b84d", "#4f8f6f"])
    ax_ready.imshow(status_matrix, aspect="auto", cmap=cmap, vmin=0, vmax=2)
    ax_ready.set_title("Operational readiness", fontsize=12)
    ax_ready.set_xticks([])
    ax_ready.set_yticks(np.arange(len(readiness)), [label for label, _ in readiness], fontsize=8)
    status_text = {0: "blocked", 1: "partial", 2: "present"}
    for iy, (_, status) in enumerate(readiness):
        ax_ready.text(0, iy, status_text[status], ha="center", va="center", color="white", fontsize=8, fontweight="bold")
    for spine in ax_ready.spines.values():
        spine.set_visible(False)

    fig.suptitle("Run-Period and Certification Audit", fontsize=15, fontweight="bold")
    fig.subplots_adjust(bottom=0.17, top=0.82)
    fig.text(
        0.5,
        0.045,
        "Good-ZDC certification aligns with the contracted run window, but final luminosity, prescale, and ZDC monitoring products remain unpromoted.",
        ha="center",
        fontsize=9,
        color="#4b5563",
    )
    fig.savefig(PLOT_PNG, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    Image.open(PLOT_PNG).convert("RGB").save(PLOT_PNG)


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    for path in [GOLDEN_JSON, GOOD_ZDC_JSON, NORMALIZATION_AUDIT, TRIGGER_FAMILY_AUDIT, SEED_LUMI_CSV]:
        if not path.exists():
            raise FileNotFoundError(path)

    contract_min, contract_max = contract_run_range()
    golden = json_stats(GOLDEN_JSON, GOLDEN_URL, contract_min, contract_max)
    good_zdc = json_stats(GOOD_ZDC_JSON, GOOD_ZDC_URL, contract_min, contract_max)
    json_rows = [
        {key: value for key, value in golden.items() if not key.startswith("_")},
        {key: value for key, value in good_zdc.items() if not key.startswith("_")},
    ]
    audit = audit_rows(golden, good_zdc)
    write_csv(JSON_SUMMARY_CSV, JSON_COLUMNS, json_rows)
    write_csv(AUDIT_CSV, AUDIT_COLUMNS, audit)
    make_plot(golden, good_zdc, audit)

    blocked_rows = sum(
        any(token in str(row["promotion_status"]) for token in ["blocked", "missing", "not_promoted", "not_independently"])
        for row in audit
    )
    summary = {
        "accepted_scope_requested": "Run-period and certification audit; not final luminosity or prescale integration.",
        "audit_csv": rel(AUDIT_CSV),
        "json_summary_csv": rel(JSON_SUMMARY_CSV),
        "plot_png": rel(PLOT_PNG),
        "audit_rows": len(audit),
        "json_summary_rows": len(json_rows),
        "contract_run_min": contract_min,
        "contract_run_max": contract_max,
        "golden_certified_runs": golden["certified_runs"],
        "golden_certified_lumisections": golden["certified_lumisections"],
        "good_zdc_certified_runs": good_zdc["certified_runs"],
        "good_zdc_certified_lumisections": good_zdc["certified_lumisections"],
        "good_zdc_exact_contract_alignment": (
            int(good_zdc["run_min"]) == contract_min
            and int(good_zdc["run_max"]) == contract_max
            and int(good_zdc["before_contract_runs"]) == 0
            and int(good_zdc["after_contract_runs"]) == 0
        ),
        "good_zdc_subset_of_golden": set(good_zdc["_runs"]).issubset(set(golden["_runs"])),
        "figure017018_seed_lumi_runs": seed_lumi_stats()["runs"],
        "promoted_lumi_prescale_rows": 0,
        "blocked_audit_rows": blocked_rows,
        "promotion_status": "not_promoted_final_lumi_prescale_audit_missing",
        "input_sha256": {
            "analysis_contract": sha256(CONTRACT),
            "golden_json": sha256(GOLDEN_JSON),
            "good_zdc_json": sha256(GOOD_ZDC_JSON),
            "final_normalization_audit": sha256(NORMALIZATION_AUDIT),
            "final_trigger_lumi_family_audit": sha256(TRIGGER_FAMILY_AUDIT),
            "figure017018_seed_lumi_csv": sha256(SEED_LUMI_CSV),
        },
        "remaining_blockers": [
            "run-by-run integrated luminosity over Good-ZDC certified lumisections",
            "low-pT effective-luminosity versus prescale decomposition",
            "high-pT final HFET scale and trigger overlap/exclusivity audit",
            "ZDC monitoring/offline-sum timeline around the run-window boundaries",
            "D0-binned trigger correction and final correction-stack promotion",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
