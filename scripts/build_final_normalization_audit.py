#!/usr/bin/env python3
"""Build a reproducible normalization audit for the final cross-section scaffold."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
NORMALIZATION_CONSTANTS = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "normalization_constants.csv"
)
LUMI_PRESCALE_SOURCE_PROBE_SUMMARY = (
    RUN_DIR / "parallel_agents" / "lumi_prescale_source_probe" / "lumi_prescale_source_probe_summary.json"
)
REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY = (
    RUN_DIR / "parallel_agents" / "remote_bril_good_zdc_lumi" / "remote_bril_good_zdc_lumi_summary.json"
)
REMOTE_BRIL_GOOD_ZDC_LUMI_TYPE_SUMMARY = (
    RUN_DIR / "parallel_agents" / "remote_bril_good_zdc_lumi" / "remote_bril_good_zdc_lumi_type_summary.csv"
)
REMOTE_BRIL_GOOD_ZDC_LUMI_MISSING_LS = (
    RUN_DIR / "parallel_agents" / "remote_bril_good_zdc_lumi" / "remote_bril_good_zdc_lumi_missing_lumisections.csv"
)
SCAFFOLD = WORKDIR / "output" / "analysis_note" / "final_correction_stack_scaffold.csv"
OUT_AUDIT = WORKDIR / "output" / "analysis_note" / "final_normalization_audit.csv"
OUT_BIN_MAP = WORKDIR / "output" / "analysis_note" / "final_normalization_bin_map.csv"
OUT_SUMMARY = WORKDIR / "output" / "analysis_note" / "final_normalization_audit_summary.json"

AUDIT_COLUMNS = [
    "item",
    "formula_symbol",
    "value",
    "rel_uncertainty",
    "unit",
    "source_artifact",
    "source_sha256",
    "evidence_status",
    "promotion_status",
    "applies_to",
    "caveat",
]

BIN_MAP_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "contract_luminosity_value",
    "contract_luminosity_unit",
    "contract_luminosity_key",
    "companion_global_lumi_nb_inv",
    "luminosity_promotion_status",
    "prescale_status",
    "trigger_correction_status",
    "normalization_blocker",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text())


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def constants_by_key() -> dict[str, dict[str, str]]:
    return {row["key"]: row for row in read_csv(NORMALIZATION_CONSTANTS)}


def value(constants: dict[str, dict[str, str]], key: str) -> str:
    if key not in constants:
        raise KeyError(f"Missing normalization key: {key}")
    return constants[key]["value"]


def unit(constants: dict[str, dict[str, str]], key: str) -> str:
    if key not in constants:
        raise KeyError(f"Missing normalization key: {key}")
    return constants[key]["unit"]


def source(constants: dict[str, dict[str, str]], key: str) -> str:
    if key not in constants:
        raise KeyError(f"Missing normalization key: {key}")
    return constants[key]["source"]


def status(constants: dict[str, dict[str, str]], key: str) -> str:
    if key not in constants:
        raise KeyError(f"Missing normalization key: {key}")
    return constants[key]["status"]


def make_audit_rows(constants: dict[str, dict[str, str]], source_hash: str) -> list[dict[str, object]]:
    emd_nominal = float(value(constants, "emd_pileup_efficiency_nominal"))
    emd_variation = float(value(constants, "emd_pileup_efficiency_variation"))
    emd_rel_variation = abs(emd_nominal - emd_variation) / emd_nominal

    normalization_source = str(NORMALIZATION_CONSTANTS.relative_to(WORKDIR))
    rows = [
        {
            "item": "final_luminosity",
            "formula_symbol": "L",
            "value": value(constants, "final_luminosity"),
            "rel_uncertainty": value(constants, "final_luminosity_uncertainty"),
            "unit": unit(constants, "final_luminosity"),
            "source_artifact": normalization_source,
            "source_sha256": source_hash,
            "evidence_status": status(constants, "final_luminosity"),
            "promotion_status": "contract_target_not_promoted_to_final_inputs",
            "applies_to": "global target luminosity",
            "caveat": "Remote BRIL Good-ZDC source extraction exists, but the accepted luminosity type/normtag, lumisection coverage, and trigger/prescale audit are still missing.",
        },
        {
            "item": "low_pt_effective_lumi",
            "formula_symbol": "L_low_eff",
            "value": value(constants, "low_pt_effective_lumi"),
            "rel_uncertainty": "",
            "unit": unit(constants, "low_pt_effective_lumi"),
            "source_artifact": normalization_source,
            "source_sha256": source_hash,
            "evidence_status": status(constants, "low_pt_effective_lumi"),
            "promotion_status": "contract_target_not_promoted_to_final_inputs",
            "applies_to": "2 < pT < 5 GeV trigger family",
            "caveat": "Effective luminosity may already encode trigger/prescale treatment; final calculator input is held back to avoid double counting.",
        },
        {
            "item": "high_pt_combined_lumi_before_final_hfet_scale",
            "formula_symbol": "L_high_preHFET",
            "value": value(constants, "high_pt_combined_lumi_before_final_hfet_scale"),
            "rel_uncertainty": "",
            "unit": unit(constants, "high_pt_combined_lumi_before_final_hfet_scale"),
            "source_artifact": normalization_source,
            "source_sha256": source_hash,
            "evidence_status": status(constants, "high_pt_combined_lumi_before_final_hfet_scale"),
            "promotion_status": "pre_final_scale_not_promoted_to_final_inputs",
            "applies_to": "5 < pT < 12 GeV trigger family",
            "caveat": "Value is explicitly recorded before final HFET scale; trigger overlap, prescale, and final scale audit are missing.",
        },
        {
            "item": "branching_fraction_D0_to_Kpi",
            "formula_symbol": "B",
            "value": value(constants, "branching_fraction_D0_to_Kpi"),
            "rel_uncertainty": value(constants, "branching_fraction_relative_uncertainty"),
            "unit": unit(constants, "branching_fraction_D0_to_Kpi"),
            "source_artifact": normalization_source,
            "source_sha256": source_hash,
            "evidence_status": status(constants, "branching_fraction_D0_to_Kpi"),
            "promotion_status": "calculator_default_verified",
            "applies_to": "all final cross-section rows",
            "caveat": "Used by the final calculator formula only when all row-level inputs pass preflight.",
        },
        {
            "item": "particle_antiparticle_average_factor",
            "formula_symbol": "2",
            "value": value(constants, "particle_antiparticle_average_factor"),
            "rel_uncertainty": "",
            "unit": unit(constants, "particle_antiparticle_average_factor"),
            "source_artifact": normalization_source,
            "source_sha256": source_hash,
            "evidence_status": status(constants, "particle_antiparticle_average_factor"),
            "promotion_status": "calculator_default_verified",
            "applies_to": "all final cross-section rows",
            "caveat": "Averages particle and antiparticle candidates in the contracted formula.",
        },
        {
            "item": "emd_pileup_efficiency_nominal",
            "formula_symbol": "f_EMDPU",
            "value": value(constants, "emd_pileup_efficiency_nominal"),
            "rel_uncertainty": f"{emd_rel_variation:.8f}",
            "unit": unit(constants, "emd_pileup_efficiency_nominal"),
            "source_artifact": normalization_source,
            "source_sha256": source_hash,
            "evidence_status": status(constants, "emd_pileup_efficiency_nominal"),
            "promotion_status": "contract_target_not_promoted_to_final_inputs",
            "applies_to": "all final cross-section rows",
            "caveat": "Nominal and variation are in the contract, but the local EMD pileup derivation and systematic propagation are still missing.",
        },
        {
            "item": "emd_pileup_efficiency_variation",
            "formula_symbol": "f_EMDPU_variation",
            "value": value(constants, "emd_pileup_efficiency_variation"),
            "rel_uncertainty": "",
            "unit": unit(constants, "emd_pileup_efficiency_variation"),
            "source_artifact": normalization_source,
            "source_sha256": source_hash,
            "evidence_status": status(constants, "emd_pileup_efficiency_variation"),
            "promotion_status": "systematic_variation_contract_target_only",
            "applies_to": "EMD pileup systematic check",
            "caveat": "Recorded as the contracted variation point; not a completed systematic table.",
        },
    ]
    return rows


def make_bin_map(constants: dict[str, dict[str, str]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    global_lumi = value(constants, "final_luminosity")
    for scaffold in read_csv(SCAFFOLD):
        pt_min = float(scaffold["pt_min_GeV"])
        pt_max = float(scaffold["pt_max_GeV"])
        if pt_min == 2.0 and pt_max == 5.0:
            trigger_family = "low_pT_2_5"
            lumi_key = "low_pt_effective_lumi"
            promotion_status = "contract_target_effective_lumi_not_promoted"
            prescale_status = "missing_prescale_audit_or_effective_lumi_decomposition"
            trigger_status = "trigger_correction_none_expected_but_unity_not_proven"
            blocker = "Need a run/lumi/prescale audit showing whether the effective luminosity replaces or accompanies P_prescale."
        else:
            trigger_family = "high_pT_5_12"
            lumi_key = "high_pt_combined_lumi_before_final_hfet_scale"
            promotion_status = "pre_final_hfet_scale_lumi_not_promoted"
            prescale_status = "missing_prescale_and_trigger_overlap_audit"
            trigger_status = "missing_d0_binned_leading_track_trigger_correction"
            blocker = "Need final HFET scale, trigger overlap/exclusivity, prescale, and D0-binned trigger-correction audit."

        rows.append(
            {
                "bin_id": scaffold["bin_id"],
                "topology": scaffold["topology"],
                "photon_direction_label": scaffold["photon_direction_label"],
                "pt_range_GeV": f"{scaffold['pt_min_GeV']}-{scaffold['pt_max_GeV']}",
                "y_range": f"[{scaffold['y_min']},{scaffold['y_max']}]",
                "trigger_family": trigger_family,
                "contract_luminosity_value": value(constants, lumi_key),
                "contract_luminosity_unit": unit(constants, lumi_key),
                "contract_luminosity_key": lumi_key,
                "companion_global_lumi_nb_inv": global_lumi,
                "luminosity_promotion_status": promotion_status,
                "prescale_status": prescale_status,
                "trigger_correction_status": trigger_status,
                "normalization_blocker": blocker,
            }
        )
    return rows


def main() -> None:
    constants = constants_by_key()
    source_probe = read_json(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY)
    remote_bril = read_json(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY)
    source_hash = sha256(NORMALIZATION_CONSTANTS)
    audit_rows = make_audit_rows(constants, source_hash)
    bin_rows = make_bin_map(constants)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)
    write_csv(OUT_BIN_MAP, BIN_MAP_COLUMNS, bin_rows)

    summary = {
        "accepted_scope_requested": "Contract-derived final normalization audit and bin map; not final cross-section inputs.",
        "normalization_constants": str(NORMALIZATION_CONSTANTS.relative_to(WORKDIR)),
        "normalization_constants_sha256": source_hash,
        "lumi_prescale_source_probe_summary": str(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY.relative_to(WORKDIR)),
        "lumi_prescale_source_probe_summary_sha256": sha256(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY),
        "remote_bril_good_zdc_lumi_summary": str(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY.relative_to(WORKDIR)),
        "remote_bril_good_zdc_lumi_summary_sha256": sha256(REMOTE_BRIL_GOOD_ZDC_LUMI_SUMMARY),
        "remote_bril_good_zdc_lumi_type_summary": str(
            REMOTE_BRIL_GOOD_ZDC_LUMI_TYPE_SUMMARY.relative_to(WORKDIR)
        ),
        "remote_bril_good_zdc_lumi_type_summary_sha256": sha256(
            REMOTE_BRIL_GOOD_ZDC_LUMI_TYPE_SUMMARY
        ),
        "remote_bril_good_zdc_lumi_missing_lumisections": str(
            REMOTE_BRIL_GOOD_ZDC_LUMI_MISSING_LS.relative_to(WORKDIR)
        ),
        "remote_bril_good_zdc_lumi_missing_lumisections_sha256": sha256(
            REMOTE_BRIL_GOOD_ZDC_LUMI_MISSING_LS
        ),
        "remote_bril_raw_hfoc_recorded_nb": remote_bril["raw_hfoc_recorded_nb"],
        "remote_bril_raw_hfet_recorded_nb": remote_bril["raw_hfet_recorded_nb"],
        "remote_bril_raw_pltzero_recorded_nb": remote_bril["raw_pltzero_recorded_nb"],
        "remote_bril_raw_missing_lumisections_vs_good_zdc": remote_bril[
            "raw_missing_lumisections_vs_good_zdc"
        ],
        "remote_bril_normtag_rows_with_reduced_nls": remote_bril[
            "normtag_rows_with_reduced_nls"
        ],
        "lumi_prescale_source_probe_check_rows": source_probe["check_rows"],
        "lumi_prescale_source_probe_remote_brilcalc_present_rows": source_probe[
            "remote_brilcalc_present_rows"
        ],
        "lumi_prescale_source_probe_local_brilcalc_runnable_rows": source_probe[
            "local_brilcalc_runnable_rows"
        ],
        "lumi_prescale_source_probe_local_brilcalc_query_backend_ready_rows": source_probe[
            "local_brilcalc_query_backend_ready_rows"
        ],
        "lumi_prescale_source_probe_local_brilcalc_lumi_query_smoke_rows": source_probe[
            "local_brilcalc_lumi_query_smoke_rows"
        ],
        "lumi_prescale_source_probe_local_brilcalc_lumi_query_timeout_rows": source_probe[
            "local_brilcalc_lumi_query_timeout_rows"
        ],
        "lumi_prescale_source_probe_local_sqlalchemy_cx_oracle_engine_constructible_rows": source_probe[
            "local_sqlalchemy_cx_oracle_engine_constructible_rows"
        ],
        "lumi_prescale_source_probe_local_sqlalchemy_frontier_engine_constructible_rows": source_probe[
            "local_sqlalchemy_frontier_engine_constructible_rows"
        ],
        "lumi_prescale_source_probe_local_frontier_dialect_missing": source_probe[
            "local_frontier_dialect_missing"
        ],
        "lumi_prescale_source_probe_local_sqlalchemy_version": source_probe[
            "local_sqlalchemy_version"
        ],
        "lumi_prescale_source_probe_local_brilws_frontier_import_present": source_probe[
            "local_brilws_frontier_import_present"
        ],
        "lumi_prescale_source_probe_local_frontier_module_present": source_probe[
            "local_frontier_module_present"
        ],
        "lumi_prescale_source_probe_local_frontier_module_is_workspace_shim": source_probe[
            "local_frontier_module_is_workspace_shim"
        ],
        "lumi_prescale_source_probe_local_cx_oracle_importable": source_probe[
            "local_cx_oracle_importable"
        ],
        "lumi_prescale_source_probe_local_cx_oracle_module_is_oracledb_bridge": source_probe[
            "local_cx_oracle_module_is_oracledb_bridge"
        ],
        "lumi_prescale_source_probe_local_cx_oracle_reported_version": source_probe[
            "local_cx_oracle_reported_version"
        ],
        "lumi_prescale_source_probe_local_oracledb_importable": source_probe[
            "local_oracledb_importable"
        ],
        "lumi_prescale_source_probe_local_oracledb_version": source_probe["local_oracledb_version"],
        "lumi_prescale_source_probe_local_pyyaml_version": source_probe["local_pyyaml_version"],
        "lumi_prescale_source_probe_local_brilws_requires_dist_count": source_probe[
            "local_brilws_requires_dist_count"
        ],
        "audit_csv": str(OUT_AUDIT.relative_to(WORKDIR)),
        "bin_map_csv": str(OUT_BIN_MAP.relative_to(WORKDIR)),
        "audit_rows": len(audit_rows),
        "bin_map_rows": len(bin_rows),
        "calculator_defaults_verified": [
            row["item"] for row in audit_rows if row["promotion_status"] == "calculator_default_verified"
        ],
        "not_promoted_to_final_inputs": [
            row["item"] for row in audit_rows if "not_promoted" in row["promotion_status"]
        ],
        "remaining_blockers": [
            "reviewer-approved luminosity type and normtag convention",
            "Good-ZDC versus BRIL returned-lumisection coverage mismatch",
            "independent luminosity and prescale audit",
            "low-pT effective-luminosity versus prescale decomposition",
            "high-pT final HFET scale and trigger overlap/exclusivity audit",
            "D0-binned trigger correction",
            "local EMD pileup derivation and systematic propagation",
        ],
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
