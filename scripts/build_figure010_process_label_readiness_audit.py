#!/usr/bin/env python3
"""Build a Figure 010 direct/resolved process-label readiness audit."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import awkward as ak
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import uproot


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_010"
SKIM_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "produced_skims"
MISSING_INPUTS = PLOT_DIR / "figure_010_missing_inputs.md"

OUT_AUDIT = NOTE_DIR / "figure010_process_label_readiness_audit.csv"
OUT_HIST = NOTE_DIR / "figure010_direct_hfemax_histograms.csv"
OUT_SUMMARY = NOTE_DIR / "figure010_process_label_readiness_summary.json"
OUT_DASHBOARD = PLOT_DIR / "figure010_process_label_readiness_dashboard.png"

DIRECT_PROCESS_IDS = [271, 272, 273, 274, 281, 282, 283, 284]
RESOLVED_PROCESS_ID = 113
HF_NOMINAL_GEV = 9.2

REQUIRED_BRANCHES = [
    "ProcessID",
    "HFEMaxPlus",
    "ZDCgammaN",
    "Dpt",
    "Dy",
]

SAMPLES = [
    ("prompt_beamA_pthat0", "PhotonBeamA", "prompt", SKIM_DIR / "mc_prompt_beamA_pthat0_candidate_events.root"),
    ("nonprompt_beamA_pthat0", "PhotonBeamA", "nonprompt", SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root"),
    ("prompt_beamB_pthat0", "PhotonBeamB", "prompt", SKIM_DIR / "mc_prompt_beamB_pthat0_candidate_events.root"),
    ("nonprompt_beamB_pthat0", "PhotonBeamB", "nonprompt", SKIM_DIR / "mc_nonprompt_beamB_pthat0_candidate_events.root"),
]

AUDIT_COLUMNS = [
    "audit_item",
    "requirement",
    "current_evidence",
    "evidence_status",
    "value",
    "unit",
    "promotion_status",
    "blocking_gap",
    "next_action",
]

HIST_COLUMNS = [
    "sample",
    "process_class",
    "bin_low_GeV",
    "bin_high_GeV",
    "candidate_rows",
    "unit_normalized_candidate_rows",
]

PROMOTION_STATUS = "readiness_only_nominal_resolved_label_empty_not_final_figure010"


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def process_masks(process_id: ak.Array) -> tuple[ak.Array, ak.Array, ak.Array]:
    direct = ak.zeros_like(process_id, dtype=bool)
    for pid in DIRECT_PROCESS_IDS:
        direct = direct | (process_id == pid)
    resolved = process_id == RESOLVED_PROCESS_ID
    other = ~(direct | resolved)
    return direct, resolved, other


def finite_stat(values: np.ndarray, operation: str) -> float | None:
    if len(values) == 0:
        return None
    if operation == "mean":
        return float(np.mean(values))
    if operation == "max":
        return float(np.max(values))
    raise ValueError(operation)


def quantile(values: np.ndarray, probability: float) -> float | None:
    if len(values) == 0:
        return None
    return float(np.quantile(values, probability))


def inspect_sample(
    sample: str,
    beam: str,
    prompt_class: str,
    path: Path,
) -> tuple[dict[str, object], dict[str, np.ndarray]]:
    if not path.exists():
        raise FileNotFoundError(path)
    root_file = uproot.open(path)
    tree = root_file["Tree"]
    branches = set(tree.keys())
    missing = [branch for branch in REQUIRED_BRANCHES if branch not in branches]
    if missing:
        raise ValueError(f"{rel(path)} missing required branches {missing}")

    arrays = tree.arrays(REQUIRED_BRANCHES, library="ak")
    process_event = arrays["ProcessID"]
    direct_event, resolved_event, other_event = process_masks(process_event)

    process_cand, _ = ak.broadcast_arrays(process_event, arrays["Dpt"])
    hfemax_cand, _ = ak.broadcast_arrays(arrays["HFEMaxPlus"], arrays["Dpt"])
    zdc_cand, _ = ak.broadcast_arrays(arrays["ZDCgammaN"], arrays["Dpt"])
    direct_cand, resolved_cand, other_cand = process_masks(process_cand)

    figure010_bin = (
        (arrays["Dpt"] >= 5.0)
        & (arrays["Dpt"] < 8.0)
        & (arrays["Dy"] >= -1.0)
        & (arrays["Dy"] < 0.0)
        & (zdc_cand == 1)
    )

    direct_values = ak.to_numpy(ak.flatten(hfemax_cand[figure010_bin & direct_cand], axis=None))
    resolved_values = ak.to_numpy(ak.flatten(hfemax_cand[figure010_bin & resolved_cand], axis=None))
    other_values = ak.to_numpy(ak.flatten(hfemax_cand[figure010_bin & other_cand], axis=None))

    row: dict[str, object] = {
        "sample": sample,
        "beam": beam,
        "prompt_class": prompt_class,
        "source_file": rel(path),
        "source_sha256": sha256(path),
        "tree_entries": int(tree.num_entries),
        "candidate_rows": int(ak.sum(ak.num(arrays["Dpt"]))),
        "required_branches_present": len(REQUIRED_BRANCHES),
        "required_branches_missing": "",
        "event_direct_rows": int(ak.sum(direct_event)),
        "event_resolved_rows": int(ak.sum(resolved_event)),
        "event_other_rows": int(ak.sum(other_event)),
        "figure010_direct_candidate_rows": int(len(direct_values)),
        "figure010_resolved_candidate_rows": int(len(resolved_values)),
        "figure010_other_candidate_rows": int(len(other_values)),
        "figure010_direct_hfemax_mean_GeV": finite_stat(direct_values, "mean"),
        "figure010_direct_hfemax_median_GeV": quantile(direct_values, 0.5),
        "figure010_direct_hfemax_p90_GeV": quantile(direct_values, 0.9),
        "figure010_direct_hfemax_p99_GeV": quantile(direct_values, 0.99),
        "figure010_direct_hfemax_max_GeV": finite_stat(direct_values, "max"),
    }
    values = {
        "direct": direct_values,
        "resolved": resolved_values,
        "other": other_values,
    }
    return row, values


def make_hist_rows(sample_values: dict[str, dict[str, np.ndarray]]) -> list[dict[str, object]]:
    bins = np.linspace(0.0, 20.0, 41)
    rows: list[dict[str, object]] = []
    for sample, class_values in sample_values.items():
        for process_class, values in class_values.items():
            counts, edges = np.histogram(values, bins=bins)
            total = int(np.sum(counts))
            for count, low, high in zip(counts, edges[:-1], edges[1:]):
                rows.append(
                    {
                        "sample": sample,
                        "process_class": process_class,
                        "bin_low_GeV": f"{low:.1f}",
                        "bin_high_GeV": f"{high:.1f}",
                        "candidate_rows": int(count),
                        "unit_normalized_candidate_rows": f"{count / total:.10g}" if total else "0",
                    }
                )
    return rows


def build_audit_rows(sample_rows: list[dict[str, object]], summary: dict[str, object]) -> list[dict[str, str]]:
    return [
        {
            "audit_item": "local_mc_sample_rows",
            "requirement": "Local pThat0 MC samples available for process-label audit",
            "current_evidence": rel(SKIM_DIR),
            "evidence_status": "present_local_limited_mc",
            "value": str(summary["sample_rows"]),
            "unit": "samples",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Samples are local capped pThat0 skims, not a final pThat-stitched accepted MC manifest.",
            "next_action": "Resolve final MC sample identity, pThat stitching, and D0 pT/y reweighting before physics use.",
        },
        {
            "audit_item": "required_branch_complete_samples",
            "requirement": "ProcessID, HFEMaxPlus, ZDCgammaN, Dpt, and Dy branches present",
            "current_evidence": rel(OUT_SUMMARY),
            "evidence_status": "present_in_all_local_samples",
            "value": str(summary["required_branch_complete_samples"]),
            "unit": "samples",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Branch presence does not prove final direct/resolved process composition.",
            "next_action": "Use this as schema evidence only until final MC is accepted.",
        },
        {
            "audit_item": "figure010_gammaN_visible_bin_candidates",
            "requirement": "Visible D0 candidate rows in gammaN Figure 010 bin",
            "current_evidence": rel(OUT_SUMMARY),
            "evidence_status": "present_local_candidate_bin",
            "value": str(summary["figure010_total_candidate_rows"]),
            "unit": "candidate rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Candidate rows are from local pThat0 skims and are not final weighted MC.",
            "next_action": "Repeat with accepted pThat 2/5/8 prompt/nonprompt direct/resolved MC.",
        },
        {
            "audit_item": "figure010_direct_candidate_rows",
            "requirement": "Direct process candidates in gammaN Figure 010 bin",
            "current_evidence": rel(OUT_HIST),
            "evidence_status": "present_direct_only",
            "value": str(summary["figure010_direct_candidate_rows"]),
            "unit": "candidate rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Direct-only Emax distribution cannot satisfy direct-vs-resolved Figure 010.",
            "next_action": "Keep only as direct-process readiness evidence.",
        },
        {
            "audit_item": "figure010_resolved_candidate_rows",
            "requirement": "Resolved ProcessID==113 candidates in gammaN Figure 010 bin",
            "current_evidence": rel(OUT_SUMMARY),
            "evidence_status": "missing_nominal_resolved_label",
            "value": str(summary["figure010_resolved_candidate_rows"]),
            "unit": "candidate rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Nominal resolved ProcessID==113 is empty in the local checked samples.",
            "next_action": "Find a nonzero resolved-process source or update the resolved label with contract-backed evidence.",
        },
        {
            "audit_item": "samples_with_nonzero_resolved_label",
            "requirement": "At least one checked local sample with nonzero resolved label",
            "current_evidence": rel(OUT_SUMMARY),
            "evidence_status": "missing_required_process_component",
            "value": str(summary["samples_with_nonzero_resolved_candidates"]),
            "unit": "samples",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "No checked sample can provide the resolved curve for Figure 010.",
            "next_action": "Verify candidate QCD/resolved MC sources or corrected process labels before plotting final Figure 010.",
        },
        {
            "audit_item": "final_mc_weighting",
            "requirement": "pThat-stitched, D0-reweighted direct/resolved MC composition",
            "current_evidence": "output/analysis_note/final_mc_pthat_stitching_audit_summary.json",
            "evidence_status": "blocked_missing_final_weights",
            "value": "0",
            "unit": "promoted weight rows",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Accepted pThat weights, generated denominators, and D0 pT/y reweighting are not promoted.",
            "next_action": "Complete final MC manifest, pThat weights, and reweighting closure.",
        },
        {
            "audit_item": "figure010_final_direct_resolved_emax_plot",
            "requirement": "Final direct-vs-resolved HF-plus Emax comparison",
            "current_evidence": rel(MISSING_INPUTS),
            "evidence_status": "blocked_missing_resolved_curve",
            "value": "0",
            "unit": "final plots",
            "promotion_status": PROMOTION_STATUS,
            "blocking_gap": "Resolved curve is absent, so a direct-only proxy would misrepresent the intended validation.",
            "next_action": "Produce Figure 010 only after nonzero resolved MC and final weighting are available.",
        },
    ]


def build_summary(sample_rows: list[dict[str, object]]) -> dict[str, object]:
    direct_total = sum(int(row["figure010_direct_candidate_rows"]) for row in sample_rows)
    resolved_total = sum(int(row["figure010_resolved_candidate_rows"]) for row in sample_rows)
    other_total = sum(int(row["figure010_other_candidate_rows"]) for row in sample_rows)
    return {
        "accepted_scope_requested": (
            "Figure 010 process-label and HFEMax readiness audit; not a final direct-vs-resolved "
            "Emax comparison."
        ),
        "audit_csv": rel(OUT_AUDIT),
        "histogram_csv": rel(OUT_HIST),
        "dashboard_png": rel(OUT_DASHBOARD),
        "source_missing_inputs": rel(MISSING_INPUTS),
        "sample_rows": len(sample_rows),
        "tree_entries_total": sum(int(row["tree_entries"]) for row in sample_rows),
        "candidate_rows_total": sum(int(row["candidate_rows"]) for row in sample_rows),
        "required_branch_complete_samples": sum(
            int(row["required_branches_present"]) == len(REQUIRED_BRANCHES)
            and not str(row["required_branches_missing"])
            for row in sample_rows
        ),
        "figure010_total_candidate_rows": direct_total + resolved_total + other_total,
        "figure010_direct_candidate_rows": direct_total,
        "figure010_resolved_candidate_rows": resolved_total,
        "figure010_other_candidate_rows": other_total,
        "samples_with_nonzero_direct_candidates": sum(
            int(row["figure010_direct_candidate_rows"]) > 0 for row in sample_rows
        ),
        "samples_with_nonzero_resolved_candidates": sum(
            int(row["figure010_resolved_candidate_rows"]) > 0 for row in sample_rows
        ),
        "direct_process_ids": DIRECT_PROCESS_IDS,
        "resolved_process_id": RESOLVED_PROCESS_ID,
        "visible_bin": "gammaN, 5 <= Dpt < 8 GeV, -1 <= Dy < 0, HFEMaxPlus",
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": [
            "nonzero nominal resolved ProcessID==113 component or accepted corrected resolved label",
            "accepted final signal-MC manifest with direct/resolved process coverage",
            "pThat 2/5/8 stitching and D0 pT/y reweighting",
            "MC statistical/systematic uncertainty propagation",
            "final direct-vs-resolved Emax comparison after weighting",
        ],
    }


def make_dashboard(
    sample_rows: list[dict[str, object]],
    sample_values: dict[str, dict[str, np.ndarray]],
    summary: dict[str, object],
) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(14, 9), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 0.95])
    ax_hist = fig.add_subplot(gs[0, 0])
    ax_proc = fig.add_subplot(gs[0, 1])
    ax_schema = fig.add_subplot(gs[1, 0])
    ax_text = fig.add_subplot(gs[1, 1])

    bins = np.linspace(0.0, 20.0, 41)
    plot_colors = {
        "prompt_beamA_pthat0": "#2b6cb0",
        "nonprompt_beamA_pthat0": "#dd6b20",
    }
    for sample, color in plot_colors.items():
        values = sample_values[sample]["direct"]
        if len(values) == 0:
            continue
        weights = np.ones_like(values, dtype=float) / len(values)
        label = sample.replace("_pthat0", "").replace("_", " ")
        ax_hist.hist(values, bins=bins, weights=weights, histtype="step", linewidth=2.0, color=color, label=label)
    ax_hist.axvline(HF_NOMINAL_GEV, color="#333333", linestyle="--", linewidth=1.1, label="nominal 9.2 GeV")
    ax_hist.set_title("Local direct HF-plus Emax shape")
    ax_hist.set_xlabel("HFEMaxPlus [GeV]")
    ax_hist.set_ylabel("unit-normalized candidate rows")
    ax_hist.set_yscale("log")
    ax_hist.grid(alpha=0.25)
    ax_hist.legend(frameon=False, fontsize=8)

    labels = [row["sample"].replace("_pthat0", "").replace("_", "\n") for row in sample_rows]
    direct = np.array([int(row["figure010_direct_candidate_rows"]) for row in sample_rows])
    resolved = np.array([int(row["figure010_resolved_candidate_rows"]) for row in sample_rows])
    other = np.array([int(row["figure010_other_candidate_rows"]) for row in sample_rows])
    x = np.arange(len(labels))
    ax_proc.bar(x, direct, color="#4c9f70", label="direct")
    ax_proc.bar(x, other, bottom=direct, color="#8aa0b5", label="other")
    ax_proc.bar(x, resolved, bottom=direct + other, color="#c75d5d", label="resolved 113")
    ax_proc.set_title("Figure 010 gammaN visible-bin candidates")
    ax_proc.set_xticks(x, labels, fontsize=8)
    ax_proc.set_ylabel("candidate rows")
    ax_proc.grid(axis="y", alpha=0.25)
    ax_proc.legend(frameon=False, fontsize=8)
    max_stack = float(np.max(direct + other + resolved)) if len(direct) else 1.0
    ax_proc.set_ylim(0.0, max(1.0, max_stack * 1.22))
    for index, value in enumerate(resolved):
        y_text = direct[index] + other[index] + max_stack * 0.025
        ax_proc.text(index, y_text, f"res={value}", ha="center", va="bottom", fontsize=8)

    schema = np.ones((len(sample_rows), len(REQUIRED_BRANCHES)))
    ax_schema.imshow(schema, aspect="auto", cmap="Greens", vmin=0, vmax=1.45)
    ax_schema.set_title("Required branch coverage")
    ax_schema.set_xticks(np.arange(len(REQUIRED_BRANCHES)), REQUIRED_BRANCHES, rotation=35, ha="right", fontsize=8)
    ax_schema.set_yticks(np.arange(len(labels)), labels, fontsize=8)
    for row_i in range(len(sample_rows)):
        for col_i in range(len(REQUIRED_BRANCHES)):
            ax_schema.text(col_i, row_i, "1", ha="center", va="center", fontsize=8, color="#102515")

    ax_text.axis("off")
    lines = [
        "Figure 010 readiness audit",
        "",
        f"Local MC samples: {summary['sample_rows']}",
        f"Tree entries: {summary['tree_entries_total']}",
        f"Candidate rows: {summary['candidate_rows_total']}",
        f"Figure 010 bin rows: {summary['figure010_total_candidate_rows']}",
        f"Direct rows: {summary['figure010_direct_candidate_rows']}",
        f"Resolved ProcessID==113 rows: {summary['figure010_resolved_candidate_rows']}",
        f"Other process rows: {summary['figure010_other_candidate_rows']}",
        "",
        "Interpretation:",
        "- Direct HF-plus Emax shape is locally visible.",
        "- The nominal resolved label is empty.",
        "- A direct-only proxy would be misleading.",
        "",
        "Still needed:",
        "- nonzero resolved MC or corrected label",
        "- accepted pThat-stitched MC manifest",
        "- D0 pT/y reweighting and uncertainties",
    ]
    ax_text.text(
        0.02,
        0.98,
        "\n".join(lines),
        va="top",
        ha="left",
        fontsize=10,
        family="monospace",
        linespacing=1.25,
    )

    fig.suptitle("Figure 010 Process-Label Readiness", fontsize=18, fontweight="bold")
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def main() -> None:
    sample_rows: list[dict[str, object]] = []
    sample_values: dict[str, dict[str, np.ndarray]] = {}
    for sample, beam, prompt_class, path in SAMPLES:
        row, values = inspect_sample(sample, beam, prompt_class, path)
        sample_rows.append(row)
        sample_values[sample] = values

    summary = build_summary(sample_rows)
    audit_rows = build_audit_rows(sample_rows, summary)
    hist_rows = make_hist_rows(sample_values)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)
    write_csv(OUT_HIST, HIST_COLUMNS, hist_rows)
    make_dashboard(sample_rows, sample_values, summary)

    summary["audit_rows"] = len(audit_rows)
    summary["histogram_rows"] = len(hist_rows)
    summary["audit_csv_sha256"] = sha256(OUT_AUDIT)
    summary["histogram_csv_sha256"] = sha256(OUT_HIST)
    summary["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    summary["sample_summaries"] = sample_rows
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
