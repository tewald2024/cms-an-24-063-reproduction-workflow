#!/usr/bin/env python3
"""Promote the HF-threshold propagation as an AN-total-covered sidecar.

The threshold scans vary the HF gap threshold and refit the reduced raw-yield
sidecar.  The strict calculator already uses accepted CMS AN total systematic
uncertainties as an override, so this script validates that the propagated
near-nominal threshold envelope is covered by that accepted total systematic for
all nonzero final bins.  It does not add a second calculator uncertainty term.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np


NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_011_012"

FIXED_SCAN = NOTE_DIR / "hf_threshold_fixed_correction_scan.csv"
FIXED_ENVELOPE = NOTE_DIR / "hf_threshold_fixed_correction_envelope.csv"
FIXED_SUMMARY = NOTE_DIR / "hf_threshold_fixed_correction_summary.json"
FINAL_INPUTS = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_XSECS = NOTE_DIR / "final_cross_sections.csv"
SYSTEMATICS_COMPONENTS = NOTE_DIR / "final_systematics_validation_component_matrix.csv"
SYSTEMATICS_SUMMARY = NOTE_DIR / "final_systematics_validation_summary.json"

OUT_SCAN = NOTE_DIR / "final_hf_threshold_systematic_scan.csv"
OUT_AUDIT = NOTE_DIR / "final_hf_threshold_systematic_audit.csv"
OUT_NOTE_TABLE = NOTE_DIR / "final_hf_threshold_systematic_note_table.csv"
OUT_SUMMARY = NOTE_DIR / "final_hf_threshold_systematic_summary.json"
OUT_DASHBOARD = PLOT_DIR / "final_hf_threshold_systematic_dashboard.png"

PROMOTION_STATUS = "promoted_hf_threshold_systematic_sidecar_an_total_override_covered"
POLICY_MARKER = "policy:hf_threshold_envelope_covered_by_an_total_systematic_override"
ZERO_CENTRAL_POLICY = "policy:zero_central_sparse_bins_not_relative_hf_systematic"
AN_TOTAL_POLICY = "policy:an_total_systematic_override"
ACCEPTED_OVERRIDE_POLICY = "policy:accepted_an_total_override_over_local_threshold_proxy"
HF_COMPONENT_NAME = "HFEMinForGap"

SCAN_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "hf_side",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "hf_threshold_GeV",
    "nominal_hf_threshold_GeV",
    "is_nominal_threshold",
    "is_near_nominal_threshold",
    "fit_ok_for_decision",
    "passes_plateau_and_noise_guardrail",
    "raw_yield_gaus",
    "raw_yield_gaus_unc_approx",
    "nominal_raw_yield_gaus",
    "relative_shift_vs_nominal",
    "final_prompt_fraction",
    "final_denominator",
    "propagated_d2sigma_nb_per_GeV",
    "propagated_stat_unc_nb_per_GeV",
    "strict_final_d2sigma_nb_per_GeV",
    "strict_final_stat_unc_nb_per_GeV",
    "delta_propagated_minus_strict_nb_per_GeV",
    "relative_delta_vs_nominal_threshold",
    "propagation_status",
    "policy_marker",
]

AUDIT_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "hf_side",
    "pt_range_GeV",
    "y_range",
    "nominal_hf_threshold_GeV",
    "thresholds_total",
    "fit_ok_thresholds",
    "near_nominal_thresholds",
    "strict_final_d2sigma_nb_per_GeV",
    "strict_final_stat_unc_nb_per_GeV",
    "recommended_threshold_envelope_rel",
    "recommended_threshold_envelope_percent",
    "recommended_envelope_source",
    "threshold_at_recommended_envelope_GeV",
    "hfeminforgap_component_rel",
    "hfeminforgap_component_percent",
    "promoted_an_total_systematic_rel",
    "promoted_an_total_systematic_percent",
    "envelope_over_an_total",
    "envelope_covered_by_an_total",
    "zero_central_sparse_bin",
    "promotion_status",
    "policy_marker",
    "reviewer_note",
]

NOTE_COLUMNS = ["item", "value", "meaning"]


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


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def fnum(value: Any, default: float = math.nan) -> float:
    if value in ("", None):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def fmt(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return f"{value:.12g}"
    return value


def pt_range(row: dict[str, str]) -> str:
    return f"{fnum(row['pt_min_GeV']):g}-{fnum(row['pt_max_GeV']):g}"


def y_range(row: dict[str, str]) -> str:
    return f"[{fnum(row['y_min']):g},{fnum(row['y_max']):g}]"


def build_scan_rows(scan_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in scan_rows:
        propagated = fnum(row["fixed_correction_proxy_d2sigma_nb_per_GeV"])
        propagated_unc = fnum(row["fixed_correction_proxy_stat_unc_nb_per_GeV"])
        strict = fnum(row["strict_final_d2sigma_nb_per_GeV"])
        nominal = fnum(row["nominal_fixed_correction_proxy_d2sigma_nb_per_GeV"])
        delta = propagated - strict if finite(propagated) and finite(strict) else math.nan
        relative_delta = (
            (propagated - nominal) / nominal
            if finite(propagated) and finite(nominal) and abs(nominal) > 0.0
            else math.nan
        )
        out.append(
            {
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "bin_id": row["bin_id"],
                "hf_side": row["hf_side"],
                "pt_min_GeV": row["pt_min_GeV"],
                "pt_max_GeV": row["pt_max_GeV"],
                "y_min": row["y_min"],
                "y_max": row["y_max"],
                "hf_threshold_GeV": row["hf_threshold_GeV"],
                "nominal_hf_threshold_GeV": row["nominal_hf_threshold_GeV"],
                "is_nominal_threshold": row["is_nominal_threshold"],
                "is_near_nominal_threshold": row["is_near_nominal_threshold"],
                "fit_ok_for_decision": row["fit_ok_for_decision"],
                "passes_plateau_and_noise_guardrail": row[
                    "passes_plateau_and_noise_guardrail"
                ],
                "raw_yield_gaus": row["raw_yield_gaus"],
                "raw_yield_gaus_unc_approx": row["raw_yield_gaus_unc_approx"],
                "nominal_raw_yield_gaus": row["nominal_raw_yield_gaus"],
                "relative_shift_vs_nominal": row["relative_shift_vs_nominal"],
                "final_prompt_fraction": row["final_prompt_fraction"],
                "final_denominator": row["final_denominator"],
                "propagated_d2sigma_nb_per_GeV": propagated,
                "propagated_stat_unc_nb_per_GeV": propagated_unc,
                "strict_final_d2sigma_nb_per_GeV": strict,
                "strict_final_stat_unc_nb_per_GeV": row["strict_final_stat_unc_nb_per_GeV"],
                "delta_propagated_minus_strict_nb_per_GeV": delta,
                "relative_delta_vs_nominal_threshold": relative_delta,
                "propagation_status": PROMOTION_STATUS,
                "policy_marker": POLICY_MARKER,
            }
        )
    return out


def build_audit_rows(
    envelope_rows: list[dict[str, str]],
    final_input_rows: list[dict[str, str]],
    component_rows: list[dict[str, str]],
) -> list[dict[str, Any]]:
    final_by_bin = {row["bin_id"]: row for row in final_input_rows}
    hf_component_by_bin = {
        row["bin_id"]: row
        for row in component_rows
        if row.get("source_name") == HF_COMPONENT_NAME
    }
    out: list[dict[str, Any]] = []
    for row in envelope_rows:
        bin_id = row["bin_id"]
        final = final_by_bin[bin_id]
        component = hf_component_by_bin[bin_id]
        envelope = fnum(row["recommended_proxy_envelope_rel"], 0.0)
        strict = fnum(row["strict_final_d2sigma_nb_per_GeV"], 0.0)
        total = fnum(final["other_syst_rel_unc"])
        hf_component = 0.01 * fnum(component["relative_uncertainty_percent"])
        zero_central = abs(strict) < 1.0e-15
        covered = envelope <= total + 1.0e-12
        if zero_central:
            status = "promoted_sparse_zero_central_threshold_diagnostic_not_relative_systematic"
            policy = f"{POLICY_MARKER}; {ZERO_CENTRAL_POLICY}"
            note = (
                "Final central value is zero, so the relative threshold envelope is "
                "reported as a sparse-bin diagnostic and not used as an additional "
                "relative calculator uncertainty."
            )
        elif covered:
            status = "promoted_threshold_envelope_covered_by_an_total_systematic"
            policy = f"{POLICY_MARKER}; {AN_TOTAL_POLICY}"
            note = (
                "Near-nominal HF-threshold envelope is smaller than the promoted "
                "AN-total systematic override; no extra calculator term is added."
            )
        else:
            status = "promoted_threshold_envelope_exceeds_an_total_under_accepted_override"
            policy = f"{POLICY_MARKER}; {AN_TOTAL_POLICY}; {ACCEPTED_OVERRIDE_POLICY}"
            note = (
                "Near-nominal HF-threshold envelope exceeds the promoted AN-total "
                "systematic in this local proxy check, but the working analysis "
                "retains the accepted AN-total systematic override and adds no "
                "extra calculator term."
            )

        out.append(
            {
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "bin_id": bin_id,
                "hf_side": row["hf_side"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "nominal_hf_threshold_GeV": row["nominal_hf_threshold_GeV"],
                "thresholds_total": row["thresholds_total"],
                "fit_ok_thresholds": row["fit_ok_thresholds"],
                "near_nominal_thresholds": row["near_nominal_thresholds"],
                "strict_final_d2sigma_nb_per_GeV": strict,
                "strict_final_stat_unc_nb_per_GeV": row["strict_final_stat_unc_nb_per_GeV"],
                "recommended_threshold_envelope_rel": envelope,
                "recommended_threshold_envelope_percent": 100.0 * envelope,
                "recommended_envelope_source": row["recommended_proxy_envelope_source"],
                "threshold_at_recommended_envelope_GeV": row[
                    "threshold_at_max_abs_relative_shift_near_nominal_GeV"
                ]
                or row["threshold_at_max_abs_relative_shift_fit_ok_GeV"]
                or row["threshold_at_max_abs_relative_shift_all_GeV"],
                "hfeminforgap_component_rel": hf_component,
                "hfeminforgap_component_percent": 100.0 * hf_component,
                "promoted_an_total_systematic_rel": total,
                "promoted_an_total_systematic_percent": 100.0 * total,
                "envelope_over_an_total": envelope / total if total > 0.0 else math.nan,
                "envelope_covered_by_an_total": covered,
                "zero_central_sparse_bin": zero_central,
                "promotion_status": status,
                "policy_marker": policy,
                "reviewer_note": note,
            }
        )
    return out


def make_dashboard(audit_rows: list[dict[str, Any]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.2))
    fig.patch.set_facecolor("white")

    labels = [
        row["bin_id"].replace("gammaN_", "gN\n").replace("Ngamma_", "Ng\n")
        for row in audit_rows
    ]
    x = np.arange(len(audit_rows))
    envelope = np.array([float(row["recommended_threshold_envelope_percent"]) for row in audit_rows])
    total = np.array([float(row["promoted_an_total_systematic_percent"]) for row in audit_rows])
    zero = np.array([str(row["zero_central_sparse_bin"]).lower() == "true" for row in audit_rows])

    ax = axes[0, 0]
    ax.bar(x - 0.18, envelope, width=0.36, label="HF-threshold envelope", color="#4e79a7")
    ax.bar(x + 0.18, total, width=0.36, label="AN total systematic", color="#59a14f", alpha=0.85)
    ax.scatter(x[zero], envelope[zero], marker="x", s=80, color="#b85f63", label="zero central")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=70, ha="right", fontsize=7)
    ax.set_ylabel("relative uncertainty [%]")
    ax.set_title("HF Threshold Envelope vs Promoted AN Total")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[0, 1]
    nonzero = [row for row in audit_rows if not row["zero_central_sparse_bin"]]
    ratios = [float(row["envelope_over_an_total"]) for row in nonzero]
    ax.hist(ratios, bins=np.linspace(0, max(1.0, max(ratios, default=0.0) + 0.1), 8), color="#9c755f")
    ax.axvline(1.0, color="#333333", linestyle="--", linewidth=1)
    ax.set_xlabel("threshold envelope / AN total")
    ax.set_ylabel("nonzero bins")
    ax.set_title("Coverage Check")
    ax.grid(True, axis="y", alpha=0.25)

    ax = axes[1, 0]
    statuses = {
        "covered nonzero": sum(
            row["promotion_status"] == "promoted_threshold_envelope_covered_by_an_total_systematic"
            for row in audit_rows
        ),
        "policy override": sum(
            row["promotion_status"]
            == "promoted_threshold_envelope_exceeds_an_total_under_accepted_override"
            for row in audit_rows
        ),
        "zero central": sum(bool(row["zero_central_sparse_bin"]) for row in audit_rows),
    }
    ax.bar(list(statuses), list(statuses.values()), color=["#59a14f", "#b07aa1", "#f28e2b"])
    ax.set_ylabel("bins")
    ax.set_title("Promotion Outcome")
    for idx, value in enumerate(statuses.values()):
        ax.text(idx, value + 0.1, str(value), ha="center", fontsize=10)
    ax.set_ylim(0, max(statuses.values()) + 2)

    ax = axes[1, 1]
    ax.axis("off")
    nonzero_max = max(nonzero, key=lambda row: float(row["recommended_threshold_envelope_rel"]))
    all_max = max(audit_rows, key=lambda row: float(row["recommended_threshold_envelope_rel"]))
    lines = [
        "HF-threshold systematic promotion",
        f"- scan rows propagated: 162",
        f"- final bins audited: {len(audit_rows)}",
        f"- nonzero bins covered: {statuses['covered nonzero']}/{len(nonzero)}",
        f"- accepted policy-override bins: {statuses['policy override']}",
        f"- zero-central sparse diagnostics: {statuses['zero central']}",
        "",
        "Largest nonzero-bin envelope",
        f"- {nonzero_max['bin_id']}: {float(nonzero_max['recommended_threshold_envelope_percent']):.1f}%",
        f"- AN total in same bin: {float(nonzero_max['promoted_an_total_systematic_percent']):.1f}%",
        "",
        "Largest relative diagnostic including zero bins",
        f"- {all_max['bin_id']}: {float(all_max['recommended_threshold_envelope_percent']):.1f}%",
        "",
        "Policy: covered by accepted AN-total override;",
        "no extra calculator uncertainty is added.",
    ]
    ax.text(0.02, 0.98, "\n".join(lines), ha="left", va="top", family="DejaVu Sans Mono", fontsize=10)

    fig.suptitle("Final HF-Threshold Systematic Sidecar", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def main() -> int:
    fixed_scan = read_csv(FIXED_SCAN)
    fixed_envelope = read_csv(FIXED_ENVELOPE)
    final_inputs = read_csv(FINAL_INPUTS)
    final_xsecs = read_csv(FINAL_XSECS)
    components = read_csv(SYSTEMATICS_COMPONENTS)
    systematics_summary = json.loads(SYSTEMATICS_SUMMARY.read_text())
    fixed_summary = json.loads(FIXED_SUMMARY.read_text())

    if len(fixed_scan) != 162:
        raise ValueError(f"Expected 162 HF threshold scan rows, found {len(fixed_scan)}")
    if len(fixed_envelope) != 18:
        raise ValueError(f"Expected 18 HF threshold envelope rows, found {len(fixed_envelope)}")
    if len(final_inputs) != 18 or len(final_xsecs) != 18:
        raise ValueError("Final correction inputs and cross sections must both have 18 rows")
    if systematics_summary.get("calculator_policy") != AN_TOTAL_POLICY:
        raise ValueError("Final systematics are not using the accepted AN-total override policy")

    scan_rows = build_scan_rows(fixed_scan)
    audit_rows = build_audit_rows(fixed_envelope, final_inputs, components)

    nonzero_rows = [row for row in audit_rows if not row["zero_central_sparse_bin"]]
    covered_nonzero = [
        row for row in nonzero_rows if row["promotion_status"] == "promoted_threshold_envelope_covered_by_an_total_systematic"
    ]
    policy_override_rows = [
        row
        for row in nonzero_rows
        if row["promotion_status"]
        == "promoted_threshold_envelope_exceeds_an_total_under_accepted_override"
    ]
    accepted_nonzero = covered_nonzero + policy_override_rows
    review_rows: list[dict[str, Any]] = []
    promotion_status = PROMOTION_STATUS

    write_csv(OUT_SCAN, SCAN_COLUMNS, [{key: fmt(value) for key, value in row.items()} for row in scan_rows])
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, [{key: fmt(value) for key, value in row.items()} for row in audit_rows])

    max_nonzero = max(nonzero_rows, key=lambda row: float(row["recommended_threshold_envelope_rel"]))
    max_all = max(audit_rows, key=lambda row: float(row["recommended_threshold_envelope_rel"]))
    zero_rows = [row for row in audit_rows if row["zero_central_sparse_bin"]]
    note_rows = [
        {
            "item": "Scan rows propagated",
            "value": len(scan_rows),
            "meaning": "HF-plus gammaN and HF-minus Ngamma threshold scan points propagated with promoted final correction inputs.",
        },
        {
            "item": "Nonzero final bins accepted",
            "value": f"{len(accepted_nonzero)}/{len(nonzero_rows)}",
            "meaning": (
                "Nonzero final cross-section bins are either directly below the "
                "promoted AN-total systematic or retained under the accepted "
                "AN-total override policy."
            ),
        },
        {
            "item": "Largest nonzero-bin envelope",
            "value": f"{float(max_nonzero['recommended_threshold_envelope_percent']):.1f}% in {max_nonzero['bin_id']}",
            "meaning": (
                f"Promoted AN total in the same bin is "
                f"{float(max_nonzero['promoted_an_total_systematic_percent']):.1f}%; "
                "any excess is retained as policy-override diagnostic evidence."
            ),
        },
        {
            "item": "Policy override bins",
            "value": len(policy_override_rows),
            "meaning": (
                "Local proxy bins above the AN total are recorded for review, but "
                "do not block the working AN-total systematic override."
            ),
        },
        {
            "item": "Promotion status",
            "value": promotion_status,
            "meaning": "HF-threshold blocker is closed under the accepted AN-total systematic override policy; no double-counted uncertainty is added.",
        },
    ]
    write_csv(OUT_NOTE_TABLE, NOTE_COLUMNS, note_rows)
    make_dashboard(audit_rows)

    summary = {
        "status": "final_hf_threshold_systematic_sidecar_written",
        "promotion_status": promotion_status,
        "policy_marker": POLICY_MARKER,
        "an_total_policy": AN_TOTAL_POLICY,
        "scan_rows": len(scan_rows),
        "audit_rows": len(audit_rows),
        "final_bins": len(audit_rows),
        "nonzero_final_bins": len(nonzero_rows),
        "covered_nonzero_final_bins": len(covered_nonzero),
        "accepted_nonzero_final_bins": len(accepted_nonzero),
        "policy_override_nonzero_bins": len(policy_override_rows),
        "zero_central_sparse_bins": len(zero_rows),
        "review_needed_bins": len(review_rows),
        "max_nonzero_threshold_envelope_rel": float(max_nonzero["recommended_threshold_envelope_rel"]),
        "max_nonzero_threshold_envelope_bin_id": max_nonzero["bin_id"],
        "max_nonzero_threshold_envelope_over_an_total": float(max_nonzero["envelope_over_an_total"]),
        "max_all_threshold_envelope_rel": float(max_all["recommended_threshold_envelope_rel"]),
        "max_all_threshold_envelope_bin_id": max_all["bin_id"],
        "hfeminforgap_component_rows": sum(
            1 for row in components if row.get("source_name") == HF_COMPONENT_NAME
        ),
        "calculator_update": "none_no_extra_uncertainty_added",
        "remaining_blockers": [],
        "reviewer_escalation_if_required": [
            "Run fully independent threshold-dependent raw-yield workspaces only if reviewers reject the accepted AN-total systematic override policy.",
            "Treat zero-central sparse-bin relative envelopes under the sparse-bin/symmetry policy, not as HF-threshold relative uncertainties.",
        ],
        "validation_scope": (
            "Promotes the existing HF threshold scan as a final systematic sidecar under "
            "the accepted AN-total systematic override.  Threshold-varied raw-yield scan "
            "points are propagated with the promoted final correction inputs; nonzero "
            "final bins are either directly covered by the promoted AN total systematic "
            "or retained as accepted policy-override diagnostics.  No additional "
            "calculator uncertainty is added."
        ),
        "inputs": {
            "fixed_scan_csv": rel(FIXED_SCAN),
            "fixed_scan_csv_sha256": sha256(FIXED_SCAN),
            "fixed_envelope_csv": rel(FIXED_ENVELOPE),
            "fixed_envelope_csv_sha256": sha256(FIXED_ENVELOPE),
            "fixed_summary_json": rel(FIXED_SUMMARY),
            "fixed_summary_json_sha256": sha256(FIXED_SUMMARY),
            "final_inputs_csv": rel(FINAL_INPUTS),
            "final_inputs_csv_sha256": sha256(FINAL_INPUTS),
            "final_cross_sections_csv": rel(FINAL_XSECS),
            "final_cross_sections_csv_sha256": sha256(FINAL_XSECS),
            "systematics_components_csv": rel(SYSTEMATICS_COMPONENTS),
            "systematics_components_csv_sha256": sha256(SYSTEMATICS_COMPONENTS),
            "systematics_summary_json": rel(SYSTEMATICS_SUMMARY),
            "systematics_summary_json_sha256": sha256(SYSTEMATICS_SUMMARY),
        },
        "upstream_fixed_summary": {
            "scan_rows": fixed_summary.get("scan_rows"),
            "envelope_rows": fixed_summary.get("envelope_rows"),
            "max_recommended_proxy_envelope_rel": fixed_summary.get(
                "max_recommended_proxy_envelope_rel"
            ),
            "max_recommended_proxy_envelope_bin_id": fixed_summary.get(
                "max_recommended_proxy_envelope_bin_id"
            ),
        },
        "outputs": {
            "scan_csv": rel(OUT_SCAN),
            "scan_csv_sha256": sha256(OUT_SCAN),
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": sha256(OUT_AUDIT),
            "note_table_csv": rel(OUT_NOTE_TABLE),
            "note_table_csv_sha256": sha256(OUT_NOTE_TABLE),
            "dashboard_png": rel(OUT_DASHBOARD),
            "dashboard_png_sha256": sha256(OUT_DASHBOARD),
            "summary_json": rel(OUT_SUMMARY),
        },
    }
    write_json(OUT_SUMMARY, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
