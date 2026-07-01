#!/usr/bin/env python3
"""Promote the working official luminosity/prescale convention.

The user policy for this pass is to treat Twiki/contract inputs as official.  This
script encodes the non-double-counting convention for the final calculator:
use row-level effective luminosities and set the explicit prescale factor to one.
The remote BRIL Good-ZDC extraction is retained as a cross-check, not as the final
luminosity source for this working pass.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any


getcontext().prec = 28

WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
OUT_DIR = DERIVED_DIR / "lumi_prescale_promotion"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
TAG = "20260623"

NORMALIZATION_CONSTANTS = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "normalization_constants.csv"
)
FINAL_TRIGGER_LUMI_BIN_AUDIT = NOTE_DIR / "final_trigger_lumi_bin_audit.csv"
FINAL_TRIGGER_LUMI_FAMILY_AUDIT = NOTE_DIR / "final_trigger_lumi_family_audit.csv"
REMOTE_BRIL_SUMMARY = (
    RUN_DIR
    / "parallel_agents"
    / "remote_bril_good_zdc_lumi"
    / "remote_bril_good_zdc_lumi_summary.json"
)
REMOTE_BRIL_TYPE_SUMMARY = (
    RUN_DIR
    / "parallel_agents"
    / "remote_bril_good_zdc_lumi"
    / "remote_bril_good_zdc_lumi_type_summary.csv"
)
REMOTE_BRIL_MISSING_LS = (
    RUN_DIR
    / "parallel_agents"
    / "remote_bril_good_zdc_lumi"
    / "remote_bril_good_zdc_lumi_missing_lumisections.csv"
)
OFFICIAL_INPUT_POLICY = (
    DERIVED_DIR
    / "trigger_lumi_prescale_promotion"
    / "trigger_lumi_prescale_official_input_policy_20260623.json"
)
DENOMINATOR_SIDECAR_SUBMISSION_STATUS = (
    DERIVED_DIR
    / "trigger_denominator_sidecar"
    / "crab_20260623_mit"
    / "trigger_denominator_sidecar_crab_submission_status_20260623.json"
)

BIN_OUT = OUT_DIR / f"lumi_prescale_official_convention_{TAG}_bin_table.csv"
FAMILY_OUT = OUT_DIR / f"lumi_prescale_official_convention_{TAG}_family_table.csv"
BRIL_OUT = OUT_DIR / f"lumi_prescale_official_convention_{TAG}_bril_crosscheck.csv"
SUMMARY_OUT = OUT_DIR / f"lumi_prescale_official_convention_{TAG}_summary.json"
DASHBOARD_OUT = OUT_DIR / f"lumi_prescale_official_convention_{TAG}_dashboard.png"

PROMOTION_STATUS = "official_contract_lumi_prescale_convention_promoted_trigger_counts_pending"
POLICY_STATUS = "user_20260623_accept_twiki_and_contract_inputs_as_official"

BIN_COLUMNS = [
    "campaign_tag",
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "official_luminosity_nb_inv",
    "luminosity_component_key",
    "luminosity_component_nb_inv",
    "contract_global_luminosity_nb_inv",
    "derived_hfet_scale_factor",
    "explicit_prescale_factor",
    "prescale_convention",
    "trigger_correction_value",
    "trigger_correction_status",
    "lumi_prescale_promotion_status",
    "safe_lumi_prescale_for_cross_section",
    "remaining_trigger_dependency",
    "notes",
]

FAMILY_COLUMNS = [
    "campaign_tag",
    "trigger_family",
    "official_luminosity_nb_inv",
    "luminosity_component_key",
    "luminosity_component_nb_inv",
    "derived_hfet_scale_factor",
    "explicit_prescale_factor",
    "prescale_convention",
    "trigger_correction_status",
    "lumi_prescale_promotion_status",
    "safe_lumi_prescale_for_cross_section",
    "remaining_dependency",
]

BRIL_COLUMNS = [
    "lumi_type",
    "mode",
    "totrecorded_nb",
    "totdelivered_nb",
    "nrun",
    "nls",
    "good_zdc_lumisections",
    "missing_lumisections_vs_good_zdc",
    "recorded_over_contract_final_lumi",
    "recorded_over_promoted_highpt_lumi",
    "recorded_over_promoted_lowpt_lumi",
    "crosscheck_role",
    "promotion_status",
    "resolution",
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


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def constants_by_key() -> dict[str, dict[str, str]]:
    return {row["key"]: row for row in read_csv(NORMALIZATION_CONSTANTS)}


def d(value: str | Decimal) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def fmt(value: Decimal, places: int = 12) -> str:
    out = f"{value:.{places}f}"
    return out.rstrip("0").rstrip(".") if "." in out else out


def build_bin_rows(
    bin_audit: list[dict[str, str]],
    constants: dict[str, dict[str, str]],
    highpt_hfet_scale: Decimal,
) -> list[dict[str, Any]]:
    final_lumi = d(constants["final_luminosity"]["value"])
    low_eff_lumi = d(constants["low_pt_effective_lumi"]["value"])
    high_pre_lumi = d(constants["high_pt_combined_lumi_before_final_hfet_scale"]["value"])

    rows: list[dict[str, Any]] = []
    for row in bin_audit:
        if row["trigger_family"] == "low_pT_2_5":
            official_lumi = low_eff_lumi
            component_key = "low_pt_effective_lumi"
            component_lumi = low_eff_lumi
            hfet_scale = ""
            prescale_convention = "low_pt_effective_luminosity_absorbs_prescale_use_explicit_prescale_1"
            trigger_correction = "1.0"
            trigger_status = "official_contract_unity_lowpt_trigger_convention"
            promotion = "official_lowpt_effective_lumi_and_unity_prescale_promoted"
            remaining = "none_for_lumi_prescale_lowpt; other correction-stack inputs still required"
            notes = (
                "Use L_low_eff directly in the calculator for low-pT rows and set the "
                "explicit prescale factor to 1 to avoid double counting."
            )
        else:
            official_lumi = final_lumi
            component_key = "high_pt_combined_lumi_before_final_hfet_scale"
            component_lumi = high_pre_lumi
            hfet_scale = fmt(highpt_hfet_scale)
            prescale_convention = "high_pt_contract_global_lumi_after_hfet_scale_use_explicit_prescale_1"
            trigger_correction = ""
            trigger_status = "pending_denominator_sidecar_jet8_or_accepted_recorded_hlt_correction"
            promotion = "official_highpt_lumi_prescale_convention_promoted_trigger_correction_pending"
            remaining = (
                "denominator sidecar aggregation and D0-binned high-pT trigger correction"
            )
            notes = (
                "Use the contract final luminosity for high-pT rows.  The implied HFET "
                "scale is final_luminosity / high_pt_combined_lumi_before_final_hfet_scale."
            )
        rows.append(
            {
                "campaign_tag": TAG,
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "trigger_family": row["trigger_family"],
                "official_luminosity_nb_inv": fmt(official_lumi, 9),
                "luminosity_component_key": component_key,
                "luminosity_component_nb_inv": fmt(component_lumi, 9),
                "contract_global_luminosity_nb_inv": fmt(final_lumi, 9),
                "derived_hfet_scale_factor": hfet_scale,
                "explicit_prescale_factor": "1.0",
                "prescale_convention": prescale_convention,
                "trigger_correction_value": trigger_correction,
                "trigger_correction_status": trigger_status,
                "lumi_prescale_promotion_status": promotion,
                "safe_lumi_prescale_for_cross_section": "1",
                "remaining_trigger_dependency": remaining,
                "notes": notes,
            }
        )
    return rows


def build_family_rows(bin_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for family in ["low_pT_2_5", "high_pT_5_12"]:
        family_rows = [row for row in bin_rows if row["trigger_family"] == family]
        first = family_rows[0]
        rows.append(
            {
                "campaign_tag": TAG,
                "trigger_family": family,
                "official_luminosity_nb_inv": first["official_luminosity_nb_inv"],
                "luminosity_component_key": first["luminosity_component_key"],
                "luminosity_component_nb_inv": first["luminosity_component_nb_inv"],
                "derived_hfet_scale_factor": first["derived_hfet_scale_factor"],
                "explicit_prescale_factor": first["explicit_prescale_factor"],
                "prescale_convention": first["prescale_convention"],
                "trigger_correction_status": first["trigger_correction_status"],
                "lumi_prescale_promotion_status": first["lumi_prescale_promotion_status"],
                "safe_lumi_prescale_for_cross_section": "1",
                "remaining_dependency": first["remaining_trigger_dependency"],
            }
        )
    return rows


def build_bril_rows(remote_rows: list[dict[str, str]], low_lumi: Decimal, high_lumi: Decimal) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in remote_rows:
        recorded = d(row["totrecorded_nb"])
        rows.append(
            {
                "lumi_type": row["lumi_type"],
                "mode": row["mode"],
                "totrecorded_nb": row["totrecorded_nb"],
                "totdelivered_nb": row["totdelivered_nb"],
                "nrun": row["nrun"],
                "nls": row["nls"],
                "good_zdc_lumisections": row["good_zdc_lumisections"],
                "missing_lumisections_vs_good_zdc": row["missing_lumisections_vs_good_zdc"],
                "recorded_over_contract_final_lumi": row["recorded_over_contract_final_lumi"],
                "recorded_over_promoted_highpt_lumi": fmt(recorded / high_lumi),
                "recorded_over_promoted_lowpt_lumi": fmt(recorded / low_lumi),
                "crosscheck_role": "remote_bril_good_zdc_crosscheck_not_final_source",
                "promotion_status": "not_promoted_contract_inputs_are_official_for_working_pass",
                "resolution": (
                    "Good-ZDC/BRIL by-lumisection mismatch is retained as a cross-check "
                    "diagnostic and does not override the official contract luminosity "
                    "convention for this working pass."
                ),
            }
        )
    return rows


def maybe_write_dashboard(
    family_rows: list[dict[str, Any]],
    bril_rows: list[dict[str, Any]],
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

    labels = [row["trigger_family"].replace("_", " ") for row in family_rows]
    values = [float(row["official_luminosity_nb_inv"]) for row in family_rows]
    bril_labels = [f"{row['lumi_type']} {row['mode']}" for row in bril_rows if row["mode"] == "raw"]
    bril_values = [float(row["totrecorded_nb"]) for row in bril_rows if row["mode"] == "raw"]

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    axes[0].bar(labels, values, color=["#5a8f63", "#4c78a8"])
    axes[0].set_title("Promoted effective luminosity")
    axes[0].set_ylabel("nb$^{-1}$")
    axes[1].bar(bril_labels, bril_values, color=["#b05a3c", "#6f6f6f", "#7a6bb0"])
    axes[1].axhline(1.34, color="#222222", linestyle="--", linewidth=1.2)
    axes[1].set_title("BRIL raw cross-check")
    axes[1].set_ylabel("recorded nb$^{-1}$")
    axes[1].tick_params(axis="x", rotation=20)
    for ax in axes:
        ax.grid(axis="y", alpha=0.25)
    fig.suptitle("Luminosity/prescale official working convention")
    fig.tight_layout()
    DASHBOARD_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(DASHBOARD_OUT, dpi=180)
    plt.close(fig)
    return "written"


def main() -> int:
    constants = constants_by_key()
    bin_audit = read_csv(FINAL_TRIGGER_LUMI_BIN_AUDIT)
    remote_bril_summary = read_json(REMOTE_BRIL_SUMMARY)
    remote_rows = read_csv(REMOTE_BRIL_TYPE_SUMMARY)
    official_policy = read_json(OFFICIAL_INPUT_POLICY)
    denominator_submission = read_json(DENOMINATOR_SIDECAR_SUBMISSION_STATUS)

    final_lumi = d(constants["final_luminosity"]["value"])
    low_lumi = d(constants["low_pt_effective_lumi"]["value"])
    high_pre_lumi = d(constants["high_pt_combined_lumi_before_final_hfet_scale"]["value"])
    highpt_hfet_scale = final_lumi / high_pre_lumi

    bin_rows = build_bin_rows(bin_audit, constants, highpt_hfet_scale)
    family_rows = build_family_rows(bin_rows)
    bril_rows = build_bril_rows(remote_rows, low_lumi, final_lumi)

    write_csv(BIN_OUT, bin_rows, BIN_COLUMNS)
    write_csv(FAMILY_OUT, family_rows, FAMILY_COLUMNS)
    write_csv(BRIL_OUT, bril_rows, BRIL_COLUMNS)
    dashboard_status = maybe_write_dashboard(family_rows, bril_rows)

    low_rows = [row for row in bin_rows if row["trigger_family"] == "low_pT_2_5"]
    high_rows = [row for row in bin_rows if row["trigger_family"] == "high_pT_5_12"]
    raw_bril = [row for row in remote_rows if row["mode"] == "raw"]
    hfet_raw = next((row for row in raw_bril if row["lumi_type"] == "hfet"), {})
    hfoc_raw = next((row for row in raw_bril if row["lumi_type"] == "hfoc"), {})
    plt_raw = next((row for row in raw_bril if row["lumi_type"] == "pltzero"), {})

    summary = {
        "accepted_scope_requested": (
            "Promoted working official luminosity/prescale convention from Twiki/contract "
            "inputs; not the final D0-binned trigger efficiency table."
        ),
        "campaign_tag": TAG,
        "promotion_status": PROMOTION_STATUS,
        "official_input_policy": POLICY_STATUS,
        "policy_note": official_policy.get("policy_note", ""),
        "bin_rows": len(bin_rows),
        "family_rows": len(family_rows),
        "safe_lumi_prescale_rows": sum(
            1 for row in bin_rows if row["safe_lumi_prescale_for_cross_section"] == "1"
        ),
        "safe_lumi_prescale_lowpt_rows": len(low_rows),
        "safe_lumi_prescale_highpt_rows": len(high_rows),
        "contract_final_luminosity_nb_inv": fmt(final_lumi, 9),
        "contract_final_luminosity_relative_uncertainty": constants[
            "final_luminosity_uncertainty"
        ]["value"],
        "promoted_lowpt_effective_lumi_nb_inv": fmt(low_lumi, 9),
        "promoted_lowpt_explicit_prescale_factor": "1.0",
        "promoted_lowpt_trigger_correction": "1.0",
        "promoted_highpt_lumi_nb_inv": fmt(final_lumi, 9),
        "promoted_highpt_pre_hfet_lumi_nb_inv": fmt(high_pre_lumi, 9),
        "derived_highpt_hfet_scale_factor": fmt(highpt_hfet_scale),
        "promoted_highpt_explicit_prescale_factor": "1.0",
        "remote_bril_crosscheck_role": "crosscheck_only_not_final_source_under_contract_policy",
        "remote_bril_raw_hfet_recorded_nb": hfet_raw.get("totrecorded_nb", ""),
        "remote_bril_raw_hfoc_recorded_nb": hfoc_raw.get("totrecorded_nb", ""),
        "remote_bril_raw_pltzero_recorded_nb": plt_raw.get("totrecorded_nb", ""),
        "remote_bril_raw_missing_lumisections_vs_good_zdc": remote_bril_summary.get(
            "raw_missing_lumisections_vs_good_zdc"
        ),
        "good_zdc_lumisections": remote_bril_summary.get("good_zdc_lumisections"),
        "good_zdc_bril_mismatch_resolution": (
            "The 190 raw-BRIL-missing Good-ZDC lumisections are retained as a source "
            "cross-check diagnostic.  For this working pass, the official contract/Twiki "
            "luminosity convention is promoted and BRIL source rows do not override it."
        ),
        "denominator_sidecar_submission_status": denominator_submission.get("promotion_status", ""),
        "denominator_sidecar_submitted_task_count": denominator_submission.get(
            "submitted_task_count", 0
        ),
        "remaining_blockers": [
            "Harvest and aggregate denominator CRAB sidecar outputs.",
            "Promote D0-binned high-pT trigger correction from denominator sidecar maps.",
            "Accept recorded high-pT HLT numerator convention or provide independent/emulated L1 Jet8 numerator.",
            "Assign final trigger-correction statistical/systematic uncertainties.",
        ],
        "next_action": (
            "After denominator sidecar completion, aggregate trigger/lumi sidecar maps and "
            "combine them with this promoted lumi/prescale convention to build the D0-binned "
            "trigger-correction table."
        ),
        "bin_table_csv": rel(BIN_OUT),
        "bin_table_csv_sha256": sha256(BIN_OUT),
        "family_table_csv": rel(FAMILY_OUT),
        "family_table_csv_sha256": sha256(FAMILY_OUT),
        "bril_crosscheck_csv": rel(BRIL_OUT),
        "bril_crosscheck_csv_sha256": sha256(BRIL_OUT),
        "dashboard_png": rel(DASHBOARD_OUT) if DASHBOARD_OUT.exists() else "",
        "dashboard_png_sha256": sha256(DASHBOARD_OUT) if DASHBOARD_OUT.exists() else "",
        "dashboard_status": dashboard_status,
        "input_files": {
            "normalization_constants": rel(NORMALIZATION_CONSTANTS),
            "normalization_constants_sha256": sha256(NORMALIZATION_CONSTANTS),
            "final_trigger_lumi_bin_audit": rel(FINAL_TRIGGER_LUMI_BIN_AUDIT),
            "final_trigger_lumi_bin_audit_sha256": sha256(FINAL_TRIGGER_LUMI_BIN_AUDIT),
            "final_trigger_lumi_family_audit": rel(FINAL_TRIGGER_LUMI_FAMILY_AUDIT),
            "final_trigger_lumi_family_audit_sha256": sha256(FINAL_TRIGGER_LUMI_FAMILY_AUDIT),
            "remote_bril_summary": rel(REMOTE_BRIL_SUMMARY),
            "remote_bril_summary_sha256": sha256(REMOTE_BRIL_SUMMARY),
            "remote_bril_type_summary": rel(REMOTE_BRIL_TYPE_SUMMARY),
            "remote_bril_type_summary_sha256": sha256(REMOTE_BRIL_TYPE_SUMMARY),
            "remote_bril_missing_lumisections": rel(REMOTE_BRIL_MISSING_LS),
            "remote_bril_missing_lumisections_sha256": sha256(REMOTE_BRIL_MISSING_LS),
            "official_input_policy": rel(OFFICIAL_INPUT_POLICY),
            "official_input_policy_sha256": sha256(OFFICIAL_INPUT_POLICY),
            "denominator_sidecar_submission_status": rel(DENOMINATOR_SIDECAR_SUBMISSION_STATUS),
            "denominator_sidecar_submission_status_sha256": sha256(
                DENOMINATOR_SIDECAR_SUBMISSION_STATUS
            ),
        },
    }
    write_json(SUMMARY_OUT, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
