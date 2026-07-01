#!/usr/bin/env python3
"""Build a trigger/luminosity audit for the final cross-section scaffold."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
CONTRACT = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"
NORMALIZATION_CONSTANTS = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "normalization_constants.csv"
)
LOWPT_UNITY = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "trigger_correction_lowpt_unity.csv"
)
NORM_BIN_MAP = WORKDIR / "output" / "analysis_note" / "final_normalization_bin_map.csv"
FIGURE005_MISSING = WORKDIR / "plots" / "figure_005" / "figure_005_missing_inputs.md"
FIGURE005_DENOMINATOR_SOURCE_SUMMARY = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "parallel_agents"
    / "fig005_denominator_probe"
    / "denominator_source_summary.json"
)
FIGURE005_DENOMINATOR_EVENT_SUMMARY = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "parallel_agents"
    / "fig005_denominator_event_probe"
    / "event_readout_summary.json"
)
FIGURE005_SEED_LEADING_TRACK_SUMMARY = (
    DERIVED_DIR / "figure005_seed_leading_track_diagnostic_summary.json"
)
LUMI_PRESCALE_SOURCE_PROBE_SUMMARY = (
    RUN_DIR / "parallel_agents" / "lumi_prescale_source_probe" / "lumi_prescale_source_probe_summary.json"
)

OUT_FAMILY = WORKDIR / "output" / "analysis_note" / "final_trigger_lumi_family_audit.csv"
OUT_BIN_MAP = WORKDIR / "output" / "analysis_note" / "final_trigger_lumi_bin_audit.csv"
OUT_SUMMARY = WORKDIR / "output" / "analysis_note" / "final_trigger_lumi_audit_summary.json"

FAMILY_COLUMNS = [
    "trigger_family",
    "pt_range_GeV",
    "hlt_paths",
    "contract_luminosity_key",
    "contract_luminosity_value",
    "contract_luminosity_unit",
    "trigger_correction_contract",
    "trigger_correction_value",
    "trigger_correction_source",
    "trigger_correction_source_sha256",
    "trigger_status",
    "luminosity_prescale_status",
    "promotion_status",
    "missing_inputs",
]

BIN_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "trigger_family",
    "contract_luminosity_key",
    "contract_luminosity_value",
    "trigger_correction_value",
    "trigger_correction_status",
    "luminosity_prescale_status",
    "promotion_status",
    "next_action",
]


HLT_PATHS = {
    "low_pT_2_5": [
        "HLT_HIUPC_ZDC1nOR_SinglePixelTrackLowPt_MaxPixelCluster400_v8",
        "HLT_HIUPC_ZDC1nOR_MinPixelCluster400_MaxPixelCluster10000_v8",
    ],
    "high_pT_5_12": [
        "HLT_HIUPC_SingleJet8_ZDC1nXOR_MaxPixelCluster50000_v2",
        "HLT_HIUPC_SingleJet8_ZDC1nAsymXOR_MaxPixelCluster50000_v1",
    ],
}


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


def make_family_rows(constants: dict[str, dict[str, str]]) -> list[dict[str, object]]:
    lowpt_row = read_csv(LOWPT_UNITY)[0]
    lowpt_sha = sha256(LOWPT_UNITY)
    figure005_sha = sha256(FIGURE005_MISSING)
    seed_track_summary = read_json(FIGURE005_SEED_LEADING_TRACK_SUMMARY)
    seed_track_values = int(seed_track_summary["leading_track_values"])
    seed_events = int(seed_track_summary["seed_events"])

    return [
        {
            "trigger_family": "low_pT_2_5",
            "pt_range_GeV": "2-5",
            "hlt_paths": ";".join(HLT_PATHS["low_pT_2_5"]),
            "contract_luminosity_key": "low_pt_effective_lumi",
            "contract_luminosity_value": constants["low_pt_effective_lumi"]["value"],
            "contract_luminosity_unit": constants["low_pt_effective_lumi"]["unit"],
            "trigger_correction_contract": "none_expected",
            "trigger_correction_value": lowpt_row["trigger_correction"],
            "trigger_correction_source": str(LOWPT_UNITY.relative_to(WORKDIR)),
            "trigger_correction_source_sha256": lowpt_sha,
            "trigger_status": "contract_unity_convention_only",
            "luminosity_prescale_status": "effective_lumi_present_prescale_decomposition_missing",
            "promotion_status": "not_promoted_to_final_correction_inputs",
            "missing_inputs": (
                "run/lumi/prescale audit proving whether effective luminosity replaces or "
                "accompanies P_prescale; raw yields and efficiencies still absent"
            ),
        },
        {
            "trigger_family": "high_pT_5_12",
            "pt_range_GeV": "5-12",
            "hlt_paths": ";".join(HLT_PATHS["high_pT_5_12"]),
            "contract_luminosity_key": "high_pt_combined_lumi_before_final_hfet_scale",
            "contract_luminosity_value": constants[
                "high_pt_combined_lumi_before_final_hfet_scale"
            ]["value"],
            "contract_luminosity_unit": constants[
                "high_pt_combined_lumi_before_final_hfet_scale"
            ]["unit"],
            "trigger_correction_contract": "leading_track_pt_eta_map_nominal",
            "trigger_correction_value": "",
            "trigger_correction_source": str(FIGURE005_MISSING.relative_to(WORKDIR)),
            "trigger_correction_source_sha256": figure005_sha,
            "trigger_status": "blocked_selected_seed_sidecar_only_missing_denominator_map",
            "luminosity_prescale_status": "pre_final_hfet_scale_lumi_and_prescale_overlap_audit_missing",
            "promotion_status": "blocked_not_promoted",
            "missing_inputs": (
                "accepted denominator decision from the HIPhysicsRawPrime source/readout probes; "
                f"selected-seed sidecar has {seed_track_values}/{seed_events} leading high-purity "
                "track pt/eta values but no denominator-level map; ZDCOR denominator; "
                "emulated L1 Jet8 numerator; D0-binned trigger weights; final HFET scale and prescales"
            ),
        },
    ]


def make_bin_rows(family_by_key: dict[str, dict[str, object]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for row in read_csv(NORM_BIN_MAP):
        family = family_by_key[row["trigger_family"]]
        if row["trigger_family"] == "low_pT_2_5":
            next_action = "Resolve effective-lumi versus prescale treatment before promoting unity correction."
        else:
            next_action = (
                "Produce denominator-level leading-track efficiency map, D0-binned correction, "
                "final HFET scale, and prescale audit."
            )
        rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "trigger_family": row["trigger_family"],
                "contract_luminosity_key": row["contract_luminosity_key"],
                "contract_luminosity_value": row["contract_luminosity_value"],
                "trigger_correction_value": family["trigger_correction_value"],
                "trigger_correction_status": family["trigger_status"],
                "luminosity_prescale_status": family["luminosity_prescale_status"],
                "promotion_status": family["promotion_status"],
                "next_action": next_action,
            }
        )
    return rows


def main() -> None:
    constants = constants_by_key()
    source_probe = read_json(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY)
    seed_track_summary = read_json(FIGURE005_SEED_LEADING_TRACK_SUMMARY)
    family_rows = make_family_rows(constants)
    family_by_key = {str(row["trigger_family"]): row for row in family_rows}
    bin_rows = make_bin_rows(family_by_key)
    write_csv(OUT_FAMILY, FAMILY_COLUMNS, family_rows)
    write_csv(OUT_BIN_MAP, BIN_COLUMNS, bin_rows)

    lowpt_bins = [row for row in bin_rows if row["trigger_family"] == "low_pT_2_5"]
    highpt_bins = [row for row in bin_rows if row["trigger_family"] == "high_pT_5_12"]
    summary = {
        "accepted_scope_requested": "Trigger/luminosity audit from contract-derived trigger conventions; not final trigger corrections.",
        "contract": str(CONTRACT.relative_to(WORKDIR)),
        "contract_sha256": sha256(CONTRACT),
        "normalization_constants": str(NORMALIZATION_CONSTANTS.relative_to(WORKDIR)),
        "normalization_constants_sha256": sha256(NORMALIZATION_CONSTANTS),
        "lowpt_unity_source": str(LOWPT_UNITY.relative_to(WORKDIR)),
        "lowpt_unity_source_sha256": sha256(LOWPT_UNITY),
        "figure005_missing_inputs": str(FIGURE005_MISSING.relative_to(WORKDIR)),
        "figure005_missing_inputs_sha256": sha256(FIGURE005_MISSING),
        "figure005_denominator_source_summary": str(
            FIGURE005_DENOMINATOR_SOURCE_SUMMARY.relative_to(WORKDIR)
        ),
        "figure005_denominator_source_summary_sha256": sha256(
            FIGURE005_DENOMINATOR_SOURCE_SUMMARY
        ),
        "figure005_denominator_event_summary": str(
            FIGURE005_DENOMINATOR_EVENT_SUMMARY.relative_to(WORKDIR)
        ),
        "figure005_denominator_event_summary_sha256": sha256(
            FIGURE005_DENOMINATOR_EVENT_SUMMARY
        ),
        "figure005_seed_leading_track_summary": str(
            FIGURE005_SEED_LEADING_TRACK_SUMMARY.relative_to(WORKDIR)
        ),
        "figure005_seed_leading_track_summary_sha256": sha256(
            FIGURE005_SEED_LEADING_TRACK_SUMMARY
        ),
        "figure005_seed_leading_track_seed_events": seed_track_summary["seed_events"],
        "figure005_seed_leading_track_values": seed_track_summary["leading_track_values"],
        "figure005_seed_leading_track_events_pt_ge_8": seed_track_summary[
            "events_leading_pt_ge_8"
        ],
        "lumi_prescale_source_probe_summary": str(
            LUMI_PRESCALE_SOURCE_PROBE_SUMMARY.relative_to(WORKDIR)
        ),
        "lumi_prescale_source_probe_summary_sha256": sha256(LUMI_PRESCALE_SOURCE_PROBE_SUMMARY),
        "lumi_prescale_source_probe_check_rows": source_probe["check_rows"],
        "lumi_prescale_source_probe_remote_voms_timeleft_seconds": source_probe[
            "remote_voms_timeleft_seconds"
        ],
        "lumi_prescale_source_probe_remote_dasgoclient_present": source_probe[
            "remote_dasgoclient_present"
        ],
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
        "family_audit_csv": str(OUT_FAMILY.relative_to(WORKDIR)),
        "bin_audit_csv": str(OUT_BIN_MAP.relative_to(WORKDIR)),
        "family_rows": len(family_rows),
        "bin_rows": len(bin_rows),
        "lowpt_bin_rows": len(lowpt_bins),
        "highpt_bin_rows": len(highpt_bins),
        "promotion_status": "blocked_not_final_trigger_inputs",
        "remaining_blockers": [
            "BRIL/brilcalc diagnostics run locally and the cx_Oracle/oracledb engine is constructible, but no query-capable Oracle/Frontier luminosity path is validated",
            "low-pT effective luminosity versus prescale decomposition is unresolved",
            "HIPhysicsRawPrime0-5 source/readout probes are not yet reviewer-promoted to an accepted denominator",
            "high-pT denominator-level leading-track pt/eta efficiency map is missing; selected-seed sidecar exists only for exact55 seeds",
            "high-pT emulated L1 Jet8 numerator in a ZDCOR denominator sample is missing",
            "D0-binned trigger correction table is missing",
            "final HFET scale and trigger overlap/exclusivity audit are missing",
        ],
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
