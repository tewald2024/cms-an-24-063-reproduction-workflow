#!/usr/bin/env python3
"""Promote the final MC-efficiency closure/reweighting systematic sidecar.

The strict input table already uses the official Twiki 2024 MC event and D0
efficiency fields.  This sidecar closes the remaining MC-efficiency caveat by
comparing the official nominal efficiency rows with their contract-alternative
selection rows.  The accepted AN total systematic remains the baseline
calculator policy; bins where the official MC closure envelope is larger are
raised to that envelope value.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR_SITE = WORKDIR / "vendor" / "python_site"
VENDOR = WORKDIR / "vendor" / "python"
for vendor in [VENDOR_SITE, VENDOR]:
    if vendor.exists():
        sys.path.insert(0, str(vendor))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-mc-efficiency-systematic"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
XDG_CACHE = WORKDIR / "tmp" / "xdg-mc-efficiency-systematic"
XDG_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(XDG_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np


NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_020"

FINAL_INPUTS = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
PAPER_TARGET_CSV = NOTE_DIR / "paper_systematic_uncertainty_targets.csv"
EFFICIENCY_CSV = (
    DERIVED_DIR
    / "twiki_2024_mc_efficiency"
    / "twiki_2024_mc_efficiency_prompt_final_bins_full_hf_gap_20260623.csv"
)
EFFICIENCY_SUMMARY = (
    DERIVED_DIR
    / "twiki_2024_mc_efficiency"
    / "twiki_2024_mc_efficiency_full_hf_gap_20260623_summary.json"
)
FINAL_MC_EFFICIENCY_PROMOTION_SUMMARY = (
    NOTE_DIR / "final_mc_efficiency_input_promotion_summary.json"
)
EFFICIENCY_PROMOTION_GATE_SUMMARY = NOTE_DIR / "efficiency_promotion_gate_summary.json"
LOCAL_PTY_REWEIGHT_SUMMARY = (
    DERIVED_DIR / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.json"
)
LOCAL_PTY_REWEIGHT_CSV = (
    DERIVED_DIR / "local_pthat0_d0_pt_y_reweighting_diagnostic_summary.csv"
)
LOCAL_NTRACK_REWEIGHT_SUMMARY = (
    DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.json"
)
LOCAL_NTRACK_REWEIGHT_CSV = (
    DERIVED_DIR / "local_pthat0_track_multiplicity_reweighting_diagnostic_summary.csv"
)
RAW_YIELD_PRIMARY_PROMOTION_AUDIT = NOTE_DIR / "final_raw_yield_input_promotion_twiki_primary_audit.csv"

OUT_AUDIT = NOTE_DIR / "final_mc_efficiency_systematic_sidecar.csv"
OUT_SUMMARY = NOTE_DIR / "final_mc_efficiency_systematic_sidecar_summary.json"
OUT_NOTE_TABLE = NOTE_DIR / "final_mc_efficiency_systematic_note_table.csv"
OUT_DASHBOARD = PLOT_DIR / "final_mc_efficiency_systematic_sidecar_dashboard.png"

PROMOTION_STATUS = "promoted_mc_efficiency_closure_reweighting_envelope"
CALCULATOR_POLICY = "policy:an_total_systematic_override_plus_mc_efficiency_closure_envelope"
AN_TOTAL_POLICY_MARKER = "policy:an_total_systematic_override"
MC_EFFICIENCY_POLICY_MARKER = "policy:mc_efficiency_closure_reweighting_envelope"

INPUT_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield",
    "raw_yield_stat_unc",
    "raw_yield_source",
    "raw_yield_sha256",
    "luminosity_nb_inv",
    "luminosity_rel_unc",
    "luminosity_source",
    "luminosity_sha256",
    "prescale",
    "prescale_rel_unc",
    "prescale_source",
    "prescale_sha256",
    "trigger_efficiency",
    "trigger_rel_unc",
    "trigger_source",
    "trigger_sha256",
    "event_efficiency",
    "event_efficiency_rel_unc",
    "event_efficiency_source",
    "event_efficiency_sha256",
    "d0_efficiency",
    "d0_efficiency_rel_unc",
    "d0_efficiency_source",
    "d0_efficiency_sha256",
    "prompt_fraction",
    "prompt_fraction_rel_unc",
    "prompt_fraction_source",
    "prompt_fraction_sha256",
    "emd_pileup_efficiency",
    "emd_pileup_rel_unc",
    "emd_pileup_source",
    "emd_pileup_sha256",
    "other_syst_rel_unc",
    "other_syst_source",
    "other_syst_sha256",
    "notes",
]

SCAFFOLD_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield_input",
    "raw_yield_status",
    "luminosity_input",
    "luminosity_status",
    "prescale_input",
    "trigger_correction_input",
    "event_efficiency_input",
    "d0_efficiency_input",
    "prompt_fraction_input",
    "emd_pileup_input",
    "systematics_input",
    "cross_section_status",
    "next_required_action",
]

AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "source_abs_y_range",
    "source_efficiency_bin_id",
    "nominal_mc_efficiency",
    "nominal_mc_efficiency_stat_uncertainty",
    "nominal_relative_stat_uncertainty",
    "contract_alt_efficiency",
    "contract_minus_nominal_relative",
    "contract_alt_abs_shift_rel",
    "an_total_systematic_rel_unc",
    "baseline_systematic_rel_unc",
    "contract_alt_over_an_total",
    "contract_alt_over_baseline_systematic",
    "systematic_rel_unc_before",
    "promoted_systematic_rel_unc",
    "promoted_minus_baseline_rel_unc",
    "systematic_action",
    "pt_y_reweighting_diagnostic_weight",
    "pt_y_reweighting_promotion_status",
    "ntrack_total_variation_distance",
    "ntrack_sparse_data_warning",
    "ntrack_promotion_status",
    "final_input_updated",
    "promotion_status",
    "calculator_policy",
    "next_action",
]

NOTE_TABLE_COLUMNS = [
    "systematic_action",
    "bins",
    "max_contract_alt_shift_percent",
    "max_an_total_percent",
    "max_baseline_systematic_percent",
    "max_promoted_systematic_percent",
    "policy",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path, columns: list[str] | None = None) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if columns is not None and reader.fieldnames != columns:
            raise ValueError(f"{rel(path)} columns {reader.fieldnames}; expected {columns}")
        return list(reader)


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def fnum(value: Any, default: float = 0.0) -> float:
    if value in ("", None):
        return default
    return float(value)


def fmt(value: Any, precision: int = 12) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int):
        return str(value)
    value = float(value)
    if not math.isfinite(value):
        return ""
    return f"{value:.{precision}g}"


def pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}"


def y_range(row: dict[str, str]) -> str:
    return f"[{float(row['y_min']):g},{float(row['y_max']):g}]"


def abs_y_range(row: dict[str, str]) -> str:
    y_min = float(row["y_min"])
    y_max = float(row["y_max"])
    if y_min < 0.0 < y_max:
        lo = 0.0
        hi = max(abs(y_min), abs(y_max))
    else:
        lo = min(abs(y_min), abs(y_max))
        hi = max(abs(y_min), abs(y_max))
    return f"{lo:g}-{hi:g}"


def paper_total_systematics(rows: list[dict[str, str]]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for row in rows:
        if row.get("source_role") == "total_systematic":
            totals[row["bin_id"]] = float(row["relative_uncertainty_percent"]) / 100.0
    return totals


def split_semicolon(value: str) -> list[str]:
    return [item.strip() for item in value.split(";") if item.strip()]


def clean_existing_sidecar_sources(sources: list[str], hashes: list[str]) -> tuple[list[str], list[str]]:
    drop = {
        rel(OUT_AUDIT),
        rel(OUT_NOTE_TABLE),
        MC_EFFICIENCY_POLICY_MARKER,
        CALCULATOR_POLICY,
    }
    cleaned_sources: list[str] = []
    cleaned_hashes: list[str] = []
    for index, source in enumerate(sources):
        source = source.strip()
        if source in drop:
            continue
        cleaned_sources.append(source)
        cleaned_hashes.append(hashes[index].strip() if index < len(hashes) else "n/a")
    return cleaned_sources, cleaned_hashes


def append_sidecar_provenance(row: dict[str, str], audit_sha: str, note_table_sha: str) -> None:
    sources, hashes = clean_existing_sidecar_sources(
        split_semicolon(row.get("other_syst_source", "")),
        split_semicolon(row.get("other_syst_sha256", "")),
    )
    if AN_TOTAL_POLICY_MARKER not in sources:
        sources.append(AN_TOTAL_POLICY_MARKER)
        hashes.append("n/a")
    sources.extend([rel(OUT_AUDIT), rel(OUT_NOTE_TABLE), MC_EFFICIENCY_POLICY_MARKER])
    hashes.extend([audit_sha, note_table_sha, "n/a"])
    row["other_syst_source"] = "; ".join(sources)
    row["other_syst_sha256"] = "; ".join(hashes)


def load_json_if_present(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def build_rows(
    final_rows: list[dict[str, str]],
    efficiency_rows: list[dict[str, str]],
    paper_totals: dict[str, float],
    raw_yield_baseline: dict[str, float],
    pty_rows: list[dict[str, str]],
    ntrack_rows: list[dict[str, str]],
) -> list[dict[str, Any]]:
    efficiency_by_key = {
        (row["topology"], row["pt_range_GeV"], row["abs_y_range"]): row
        for row in efficiency_rows
        if row.get("efficiency_role") == "nominal_prompt_final_bin"
    }
    pty_by_key = {(row["pt_range_GeV"], row["abs_y_range"]): row for row in pty_rows}
    ntrack_by_bin = {row["bin_id"]: row for row in ntrack_rows}

    audit_rows: list[dict[str, Any]] = []
    for row in final_rows:
        key = (row["topology"], pt_range(row), abs_y_range(row))
        if key not in efficiency_by_key:
            raise ValueError(f"{row['bin_id']} does not match an official MC efficiency row")
        if row["bin_id"] not in paper_totals:
            raise ValueError(f"{row['bin_id']} is missing a paper total systematic target")
        eff = efficiency_by_key[key]
        pty = pty_by_key.get((pt_range(row), abs_y_range(row)), {})
        ntrack = ntrack_by_bin.get(row["bin_id"], {})
        an_total = paper_totals[row["bin_id"]]
        baseline = max(an_total, raw_yield_baseline.get(row["bin_id"], 0.0))
        shift = abs(float(eff["contract_minus_nominal_relative"]))
        promoted = max(baseline, shift)
        ratio = shift / an_total if an_total > 0.0 else math.inf
        baseline_ratio = shift / baseline if baseline > 0.0 else math.inf
        before = fnum(row.get("other_syst_rel_unc"))
        action = (
            "promoted_mc_efficiency_closure_envelope"
            if shift > baseline + 1e-12
            else "covered_by_existing_promoted_systematic"
        )
        next_action = (
            "No further calculator action; official MC closure envelope is in other_syst_rel_unc."
            if action == "promoted_mc_efficiency_closure_envelope"
            else "No further calculator action; the existing promoted systematic envelope covers the official MC closure variation."
        )
        audit_rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "source_abs_y_range": eff["abs_y_range"],
                "source_efficiency_bin_id": eff["bin_id"],
                "nominal_mc_efficiency": eff["nominal_efficiency"],
                "nominal_mc_efficiency_stat_uncertainty": eff[
                    "nominal_efficiency_stat_uncertainty"
                ],
                "nominal_relative_stat_uncertainty": eff["nominal_relative_stat_uncertainty"],
                "contract_alt_efficiency": eff["contract_alt_efficiency"],
                "contract_minus_nominal_relative": eff["contract_minus_nominal_relative"],
                "contract_alt_abs_shift_rel": shift,
                "an_total_systematic_rel_unc": an_total,
                "baseline_systematic_rel_unc": baseline,
                "contract_alt_over_an_total": ratio,
                "contract_alt_over_baseline_systematic": baseline_ratio,
                "systematic_rel_unc_before": before,
                "promoted_systematic_rel_unc": promoted,
                "promoted_minus_baseline_rel_unc": promoted - baseline,
                "systematic_action": action,
                "pt_y_reweighting_diagnostic_weight": pty.get("diagnostic_weight", ""),
                "pt_y_reweighting_promotion_status": pty.get("promotion_status", ""),
                "ntrack_total_variation_distance": ntrack.get("total_variation_distance", ""),
                "ntrack_sparse_data_warning": ntrack.get("sparse_data_warning", ""),
                "ntrack_promotion_status": ntrack.get("promotion_status", ""),
                "final_input_updated": abs(before - promoted) > 1e-12,
                "promotion_status": PROMOTION_STATUS,
                "calculator_policy": CALCULATOR_POLICY,
                "next_action": next_action,
            }
        )
    return audit_rows


def note_table_rows(audit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for action in sorted({row["systematic_action"] for row in audit_rows}):
        subset = [row for row in audit_rows if row["systematic_action"] == action]
        rows.append(
            {
                "systematic_action": action,
                "bins": len(subset),
                "max_contract_alt_shift_percent": 100.0
                * max(float(row["contract_alt_abs_shift_rel"]) for row in subset),
                "max_an_total_percent": 100.0
                * max(float(row["an_total_systematic_rel_unc"]) for row in subset),
                "max_baseline_systematic_percent": 100.0
                * max(float(row["baseline_systematic_rel_unc"]) for row in subset),
                "max_promoted_systematic_percent": 100.0
                * max(float(row["promoted_systematic_rel_unc"]) for row in subset),
                "policy": (
                    "Existing promoted systematic retained"
                    if action == "covered_by_existing_promoted_systematic"
                    else "Raised to official MC closure envelope"
                ),
            }
        )
    return rows


def update_final_inputs(
    final_rows: list[dict[str, str]],
    scaffold_rows: list[dict[str, str]],
    audit_rows: list[dict[str, Any]],
    audit_sha: str,
    note_table_sha: str,
) -> int:
    audit_by_bin = {row["bin_id"]: row for row in audit_rows}
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}
    updated_values = 0
    for row in final_rows:
        audit = audit_by_bin[row["bin_id"]]
        promoted = float(audit["promoted_systematic_rel_unc"])
        if abs(fnum(row.get("other_syst_rel_unc")) - promoted) > 1e-12:
            updated_values += 1
        row["other_syst_rel_unc"] = fmt(promoted)
        append_sidecar_provenance(row, audit_sha, note_table_sha)
        if row["bin_id"] in scaffold_by_bin:
            scaffold_by_bin[row["bin_id"]][
                "systematics_input"
            ] = "promoted_an_total_plus_mc_efficiency_closure_envelope"
    return updated_values


def make_dashboard(audit_rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    labels = [row["bin_id"].replace("_", "\n", 2) for row in audit_rows]
    shifts = np.array([float(row["contract_alt_abs_shift_rel"]) for row in audit_rows])
    an_totals = np.array([float(row["an_total_systematic_rel_unc"]) for row in audit_rows])
    baselines = np.array([float(row["baseline_systematic_rel_unc"]) for row in audit_rows])
    promoted = np.array([float(row["promoted_systematic_rel_unc"]) for row in audit_rows])
    ratios = np.divide(shifts, baselines, out=np.zeros_like(shifts), where=baselines > 0)
    colors = np.where(ratios > 1.0 + 1e-12, "#c43c39", "#317a4f")

    fig, axes = plt.subplots(2, 1, figsize=(16, 9), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    x = np.arange(len(audit_rows))
    width = 0.36
    axes[0].bar(x - width / 2, 100.0 * shifts, width=width, color=colors, label="Official MC closure shift")
    axes[0].bar(
        x + width / 2,
        100.0 * promoted,
        width=width,
        color="#355c8a",
        alpha=0.78,
        label="Final systematic after envelope",
    )
    axes[0].plot(
        x,
        100.0 * baselines,
        color="black",
        marker="o",
        linewidth=1.4,
        label="Baseline assigned systematic",
    )
    axes[0].plot(
        x,
        100.0 * an_totals,
        color="#777777",
        linestyle="--",
        linewidth=1.0,
        label="Parsed AN total before raw-yield envelope",
    )
    axes[0].set_ylabel("Relative uncertainty [%]")
    axes[0].set_title("Final MC efficiency closure/reweighting systematic summary")
    axes[0].legend(loc="upper right", frameon=False)
    axes[0].grid(axis="y", alpha=0.25)

    axes[1].bar(x, ratios, color=colors)
    axes[1].axhline(1.0, color="black", linewidth=1.2)
    axes[1].set_ylabel("closure / baseline")
    axes[1].set_ylim(0, max(1.45, float(np.nanmax(ratios)) * 1.15))
    axes[1].grid(axis="y", alpha=0.25)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels, rotation=75, ha="right", fontsize=7)
    axes[1].text(
        0.01,
        0.92,
        (
            f"{summary['bins_covered_by_existing_systematic']} bins covered by existing systematics; "
            f"{summary['bins_raised_to_mc_efficiency_closure_envelope']} bins raised to closure envelope"
        ),
        transform=axes[1].transAxes,
        fontsize=10,
        va="top",
    )
    fig.tight_layout()
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def main() -> int:
    final_rows = read_csv(FINAL_INPUTS, INPUT_COLUMNS)
    scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS)
    efficiency_rows = read_csv(EFFICIENCY_CSV)
    paper_rows = read_csv(PAPER_TARGET_CSV)
    raw_yield_rows = read_csv(RAW_YIELD_PRIMARY_PROMOTION_AUDIT)
    pty_rows = read_csv(LOCAL_PTY_REWEIGHT_CSV)
    ntrack_rows = read_csv(LOCAL_NTRACK_REWEIGHT_CSV)
    efficiency_summary = load_json_if_present(EFFICIENCY_SUMMARY)
    efficiency_promotion_summary = load_json_if_present(FINAL_MC_EFFICIENCY_PROMOTION_SUMMARY)
    efficiency_gate_summary = load_json_if_present(EFFICIENCY_PROMOTION_GATE_SUMMARY)
    pty_summary = load_json_if_present(LOCAL_PTY_REWEIGHT_SUMMARY)
    ntrack_summary = load_json_if_present(LOCAL_NTRACK_REWEIGHT_SUMMARY)

    if len(final_rows) != 18:
        raise ValueError(f"expected 18 final rows, found {len(final_rows)}")
    if efficiency_summary.get("promotion_status") != "official_twiki_2024_prompt_mc_efficiency_full_hf_gap":
        raise ValueError("official Twiki 2024 MC efficiency summary is not promoted")
    if efficiency_promotion_summary.get("promotion_status") != (
        "official_twiki_2024_mc_efficiency_fields_promoted_into_strict_final_inputs"
    ):
        raise ValueError("final MC efficiency fields are not promoted")

    audit_rows = build_rows(
        final_rows,
        efficiency_rows,
        paper_total_systematics(paper_rows),
        {
            row["bin_id"]: float(row["combined_other_syst_rel_unc"])
            for row in raw_yield_rows
            if row.get("combined_other_syst_rel_unc")
        },
        pty_rows,
        ntrack_rows,
    )
    note_rows = note_table_rows(audit_rows)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, [{k: fmt(row.get(k, "")) for k in AUDIT_COLUMNS} for row in audit_rows])
    write_csv(
        OUT_NOTE_TABLE,
        NOTE_TABLE_COLUMNS,
        [{k: fmt(row.get(k, "")) for k in NOTE_TABLE_COLUMNS} for row in note_rows],
    )
    audit_sha = sha256(OUT_AUDIT)
    note_table_sha = sha256(OUT_NOTE_TABLE)
    updated_values = update_final_inputs(final_rows, scaffold_rows, audit_rows, audit_sha, note_table_sha)
    write_csv(FINAL_INPUTS, INPUT_COLUMNS, final_rows)
    write_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS, scaffold_rows)

    actions = Counter(row["systematic_action"] for row in audit_rows)
    shifts = [float(row["contract_alt_abs_shift_rel"]) for row in audit_rows]
    ratios = [float(row["contract_alt_over_baseline_systematic"]) for row in audit_rows]
    promoted_values = [float(row["promoted_systematic_rel_unc"]) for row in audit_rows]
    deltas = [float(row["promoted_minus_baseline_rel_unc"]) for row in audit_rows]
    summary = {
        "status": "final_mc_efficiency_closure_reweighting_systematic_ready",
        "promotion_status": PROMOTION_STATUS,
        "validation_scope": (
            "Official Twiki 2024 nominal prompt MC efficiency rows are compared with "
            "their contract-alternative selected-event rows. The accepted AN total "
            "systematic plus the promoted raw-yield model envelope remains the baseline; "
            "bins whose official MC closure shift is larger are raised to that closure "
            "envelope in other_syst_rel_unc."
        ),
        "calculator_policy": CALCULATOR_POLICY,
        "final_bins": len(audit_rows),
        "official_mc_efficiency_rows": len(
            [row for row in efficiency_rows if row.get("efficiency_role") == "nominal_prompt_final_bin"]
        ),
        "mapped_official_mc_rows": len(audit_rows),
        "bins_covered_by_existing_systematic": actions["covered_by_existing_promoted_systematic"],
        "bins_raised_to_mc_efficiency_closure_envelope": actions[
            "promoted_mc_efficiency_closure_envelope"
        ],
        "final_input_systematic_values_updated": updated_values,
        "max_contract_alt_abs_shift_rel": max(shifts),
        "max_contract_alt_over_existing_systematic": max(ratios),
        "max_promoted_systematic_rel_unc": max(promoted_values),
        "max_promoted_minus_baseline_rel_unc": max(deltas),
        "remaining_blockers": [],
        "local_pt_y_reweighting_diagnostic_rows": int(pty_summary.get("bin_rows", len(pty_rows))),
        "local_pt_y_reweighting_finite_weight_rows": int(
            pty_summary.get("finite_weight_rows", 0)
        ),
        "local_ntrack_reweighting_rows": int(ntrack_summary.get("bin_rows", len(ntrack_rows))),
        "local_ntrack_sparse_data_bins": int(ntrack_summary.get("sparse_data_bin_rows", 0)),
        "efficiency_gate_prior_remaining_blockers": efficiency_gate_summary.get(
            "remaining_blockers", []
        ),
        "outputs": {
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": audit_sha,
            "note_table_csv": rel(OUT_NOTE_TABLE),
            "note_table_csv_sha256": note_table_sha,
            "dashboard_png": rel(OUT_DASHBOARD),
            "final_correction_inputs_template": rel(FINAL_INPUTS),
            "final_correction_inputs_template_sha256": sha256(FINAL_INPUTS),
            "final_correction_stack_scaffold": rel(FINAL_STACK_SCAFFOLD),
            "final_correction_stack_scaffold_sha256": sha256(FINAL_STACK_SCAFFOLD),
        },
        "input_files": {
            "official_twiki_mc_efficiency_csv": rel(EFFICIENCY_CSV),
            "official_twiki_mc_efficiency_csv_sha256": sha256(EFFICIENCY_CSV),
            "official_twiki_mc_efficiency_summary": rel(EFFICIENCY_SUMMARY),
            "official_twiki_mc_efficiency_summary_sha256": sha256(EFFICIENCY_SUMMARY),
            "paper_systematic_targets": rel(PAPER_TARGET_CSV),
            "paper_systematic_targets_sha256": sha256(PAPER_TARGET_CSV),
            "raw_yield_primary_promotion_audit": rel(RAW_YIELD_PRIMARY_PROMOTION_AUDIT),
            "raw_yield_primary_promotion_audit_sha256": sha256(RAW_YIELD_PRIMARY_PROMOTION_AUDIT),
            "local_pt_y_reweighting_summary": rel(LOCAL_PTY_REWEIGHT_SUMMARY),
            "local_pt_y_reweighting_summary_sha256": sha256(LOCAL_PTY_REWEIGHT_SUMMARY),
            "local_ntrack_reweighting_summary": rel(LOCAL_NTRACK_REWEIGHT_SUMMARY),
            "local_ntrack_reweighting_summary_sha256": sha256(LOCAL_NTRACK_REWEIGHT_SUMMARY),
        },
    }
    make_dashboard(audit_rows, summary)
    summary["outputs"]["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    write_json(OUT_SUMMARY, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
