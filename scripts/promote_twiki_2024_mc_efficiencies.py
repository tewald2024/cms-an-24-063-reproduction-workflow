#!/usr/bin/env python3
"""Promote official Twiki 2024 signal-MC efficiencies from denominator/numerator sidecars."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Iterable


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
DENOM_DIR = DERIVED_DIR / "twiki_2024_generated_d0_denominator"
NUM_DIR = DERIVED_DIR / "twiki_2024_selected_numerator"
OUT_DIR = DERIVED_DIR / "twiki_2024_mc_efficiency"

DENOM_SUMMARY_JSON = DENOM_DIR / "twiki_2024_generated_d0_denominator_full_condor_20260621_summary.json"
DENOM_BIN_CSV = DENOM_DIR / "twiki_2024_generated_d0_denominator_full_condor_20260621_bin_summary.csv"
NUM_SUMMARY_JSON = NUM_DIR / "twiki_2024_selected_numerator_full_condor_hf_gap_20260622_summary.json"
NUM_BIN_CSV = NUM_DIR / "twiki_2024_selected_numerator_full_condor_hf_gap_20260622_bin_summary.csv"

TAG = "full_hf_gap_20260623"
ALL_ROWS_CSV = OUT_DIR / f"twiki_2024_mc_efficiency_{TAG}.csv"
PROMPT_FINAL_CSV = OUT_DIR / f"twiki_2024_mc_efficiency_prompt_final_bins_{TAG}.csv"
SUMMARY_JSON = OUT_DIR / f"twiki_2024_mc_efficiency_{TAG}_summary.json"
DASHBOARD_PNG = OUT_DIR / f"twiki_2024_mc_efficiency_prompt_final_bins_{TAG}.png"

PROMOTION_STATUS = "official_twiki_2024_prompt_mc_efficiency_full_hf_gap"
NOMINAL_STAGE = "primary_cluster_hf_gap_recommended_selected_same_genbin_event"
CONTRACT_STAGE = "primary_cluster_hf_gap_contract_selected_same_genbin_event"

KIN_BIN_ORDER = [
    "pt2_5_absy0_1",
    "pt5_8_absy0_1",
    "pt8_12_absy0_1",
    "pt2_5_absy1_2",
    "pt5_8_absy1_2",
    "pt8_12_absy1_2",
]

STAGES = [
    "primary_cluster_filter_event",
    "hf_gap_event",
    "primary_cluster_hf_gap_event",
    "reco_truth_same_genbin_event",
    "mass_window_same_genbin_event",
    "track_quality_same_genbin_event",
    "recommended_selected_same_genbin_event",
    "hf_gap_recommended_selected_same_genbin_event",
    "primary_cluster_recommended_selected_same_genbin_event",
    NOMINAL_STAGE,
    CONTRACT_STAGE,
]

BASE_COLUMNS = [
    "campaign_tag",
    "efficiency_role",
    "group_id",
    "source_id",
    "promptness",
    "photon_beam",
    "topology",
    "photon_direction",
    "bin_id",
    "pt_range_GeV",
    "abs_y_range",
    "files_processed",
    "input_entries",
    "denominator_generated_signal_d0_count",
    "denominator_generated_leading_signal_event_count",
    "nominal_stage",
    "nominal_selected_event_count",
    "nominal_efficiency",
    "nominal_efficiency_stat_uncertainty",
    "nominal_relative_stat_uncertainty",
    "nominal_correction_weight",
    "nominal_correction_weight_stat_uncertainty",
    "contract_alt_selected_event_count",
    "contract_alt_efficiency",
    "contract_alt_efficiency_stat_uncertainty",
    "contract_minus_nominal_relative",
    "d0_topology_stage_status",
    "hf_gap_stage_status",
    "promotion_status",
]

STAGE_COLUMNS: list[str] = []
for _stage in STAGES:
    STAGE_COLUMNS.extend([f"{_stage}_count", f"{_stage}_efficiency", f"{_stage}_stat_uncertainty"])

CSV_COLUMNS = BASE_COLUMNS + STAGE_COLUMNS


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


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def int_value(row: dict[str, str], key: str) -> int:
    value = row.get(key, "")
    return int(value) if value not in ("", None) else 0


def float_string(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return ""
    return f"{value:.12g}"


def efficiency(numerator: int, denominator: int) -> tuple[float | None, float | None]:
    if denominator <= 0:
        return None, None
    eff = numerator / denominator
    unc = math.sqrt(max(eff * (1.0 - eff), 0.0) / denominator)
    return eff, unc


def correction_weight(eff: float | None, unc: float | None) -> tuple[float | None, float | None]:
    if eff is None or unc is None or eff <= 0:
        return None, None
    return 1.0 / eff, unc / (eff * eff)


def row_key(row: dict[str, str]) -> tuple[str, str]:
    return row["group_id"], row["bin_id"]


def source_role(group_id: str, source_id: str, promptness: str, photon_beam: str) -> str:
    if source_id.startswith("prompt_") and photon_beam in {"PhotonBeamA", "PhotonBeamB"}:
        return "nominal_prompt_final_bin"
    if source_id.startswith("nonprompt_") and photon_beam in {"PhotonBeamA", "PhotonBeamB"}:
        return "nonprompt_reference_for_dca"
    if group_id.startswith("beam:"):
        return "prompt_plus_nonprompt_beam_diagnostic"
    if group_id == "promptness:prompt":
        return "prompt_combined_beams_diagnostic"
    if group_id == "promptness:nonprompt":
        return "nonprompt_combined_beams_diagnostic"
    if group_id == "combined_official_twiki_2024_signal_mc":
        return "all_sources_combined_diagnostic"
    return f"{promptness}_source_diagnostic"


def topology_for(photon_beam: str) -> tuple[str, str]:
    if photon_beam == "PhotonBeamA":
        return "Xn0n", "gammaN"
    if photon_beam == "PhotonBeamB":
        return "0nXn", "Ngamma"
    return "combined", "combined"


def sorted_rows(rows: Iterable[dict[str, object]]) -> list[dict[str, object]]:
    role_order = {
        "nominal_prompt_final_bin": 0,
        "nonprompt_reference_for_dca": 1,
        "prompt_plus_nonprompt_beam_diagnostic": 2,
        "prompt_combined_beams_diagnostic": 3,
        "nonprompt_combined_beams_diagnostic": 4,
        "all_sources_combined_diagnostic": 5,
    }
    beam_order = {"PhotonBeamA": 0, "PhotonBeamB": 1, "PhotonBeamA_plus_PhotonBeamB": 2}
    bin_order = {name: index for index, name in enumerate(KIN_BIN_ORDER)}
    return sorted(
        rows,
        key=lambda row: (
            role_order.get(str(row["efficiency_role"]), 99),
            beam_order.get(str(row["photon_beam"]), 99),
            str(row["source_id"]),
            bin_order.get(str(row["bin_id"]), 99),
        ),
    )


def make_dashboard(rows: list[dict[str, object]]) -> str:
    try:
        os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/codex_matplotlib_config")
        os.environ.setdefault("XDG_CACHE_HOME", "/private/tmp/codex_xdg_cache")
        Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
        Path(os.environ["XDG_CACHE_HOME"]).mkdir(parents=True, exist_ok=True)
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:  # pragma: no cover - optional visual output
        return f"skipped_missing_matplotlib:{exc.__class__.__name__}"

    prompt_rows = [row for row in rows if row["efficiency_role"] == "nominal_prompt_final_bin"]
    if not prompt_rows:
        return "skipped_no_prompt_rows"

    labels = {
        "pt2_5_absy0_1": "2-5, |y|<1",
        "pt5_8_absy0_1": "5-8, |y|<1",
        "pt8_12_absy0_1": "8-12, |y|<1",
        "pt2_5_absy1_2": "2-5, 1<|y|<2",
        "pt5_8_absy1_2": "5-8, 1<|y|<2",
        "pt8_12_absy1_2": "8-12, 1<|y|<2",
    }
    by_beam = {beam: [] for beam in ("PhotonBeamA", "PhotonBeamB")}
    for row in prompt_rows:
        by_beam[str(row["photon_beam"])].append(row)

    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    offsets = {"PhotonBeamA": -0.12, "PhotonBeamB": 0.12}
    colors = {"PhotonBeamA": "#2b6f9e", "PhotonBeamB": "#b05a3c"}
    names = {"PhotonBeamA": "Xn0n / gammaN", "PhotonBeamB": "0nXn / Ngamma"}
    xs = list(range(len(KIN_BIN_ORDER)))
    for beam, beam_rows in by_beam.items():
        by_bin = {str(row["bin_id"]): row for row in beam_rows}
        y = [float(by_bin[bin_id]["nominal_efficiency"]) for bin_id in KIN_BIN_ORDER]
        yerr = [float(by_bin[bin_id]["nominal_efficiency_stat_uncertainty"]) for bin_id in KIN_BIN_ORDER]
        x = [value + offsets[beam] for value in xs]
        ax.errorbar(
            x,
            y,
            yerr=yerr,
            marker="o",
            linestyle="none",
            color=colors[beam],
            capsize=3,
            label=names[beam],
        )

    ax.set_xticks(xs)
    ax.set_xticklabels([labels[bin_id] for bin_id in KIN_BIN_ORDER], rotation=28, ha="right")
    ax.set_ylabel("Nominal MC selection efficiency")
    ax.set_title("Official Twiki 2024 prompt MC efficiency with HF-gap selection")
    ax.grid(axis="y", alpha=0.28)
    ax.legend(frameon=False)
    fig.tight_layout()
    DASHBOARD_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(DASHBOARD_PNG, dpi=180)
    plt.close(fig)
    return "written"


def main() -> int:
    denom_rows = read_csv(DENOM_BIN_CSV)
    num_rows = read_csv(NUM_BIN_CSV)
    denom_by_key = {row_key(row): row for row in denom_rows}
    num_by_key = {row_key(row): row for row in num_rows}

    missing_in_num = sorted(set(denom_by_key) - set(num_by_key))
    missing_in_denom = sorted(set(num_by_key) - set(denom_by_key))
    denominator_mismatches: list[dict[str, object]] = []
    invalid_efficiencies: list[dict[str, object]] = []
    promoted_rows: list[dict[str, object]] = []

    for key in sorted(set(denom_by_key) & set(num_by_key)):
        denom = denom_by_key[key]
        num = num_by_key[key]
        denominator = int_value(denom, "leading_signal_event_count")
        numerator_denominator = int_value(num, "generated_leading_signal_event_count")
        generated_d0 = int_value(denom, "generated_signal_d0_count")
        numerator_generated_d0 = int_value(num, "generated_signal_d0_count")
        if denominator != numerator_denominator or generated_d0 != numerator_generated_d0:
            denominator_mismatches.append(
                {
                    "group_id": key[0],
                    "bin_id": key[1],
                    "denominator_leading_signal_event_count": denominator,
                    "numerator_generated_leading_signal_event_count": numerator_denominator,
                    "denominator_generated_signal_d0_count": generated_d0,
                    "numerator_generated_signal_d0_count": numerator_generated_d0,
                }
            )

        topology, photon_direction = topology_for(num["photon_beam"])
        role = source_role(num["group_id"], num["source_id"], num["promptness"], num["photon_beam"])
        nominal_count = int_value(num, f"{NOMINAL_STAGE}_count")
        nominal_eff, nominal_unc = efficiency(nominal_count, denominator)
        nominal_weight, nominal_weight_unc = correction_weight(nominal_eff, nominal_unc)
        contract_count = int_value(num, f"{CONTRACT_STAGE}_count")
        contract_eff, contract_unc = efficiency(contract_count, denominator)
        contract_delta = None
        if nominal_eff is not None and nominal_eff > 0 and contract_eff is not None:
            contract_delta = (contract_eff - nominal_eff) / nominal_eff

        row: dict[str, object] = {
            "campaign_tag": TAG,
            "efficiency_role": role,
            "group_id": num["group_id"],
            "source_id": num["source_id"],
            "promptness": num["promptness"],
            "photon_beam": num["photon_beam"],
            "topology": topology,
            "photon_direction": photon_direction,
            "bin_id": num["bin_id"],
            "pt_range_GeV": num["pt_range_GeV"],
            "abs_y_range": num["abs_y_range"],
            "files_processed": num["files_processed"],
            "input_entries": num["input_entries"],
            "denominator_generated_signal_d0_count": generated_d0,
            "denominator_generated_leading_signal_event_count": denominator,
            "nominal_stage": NOMINAL_STAGE,
            "nominal_selected_event_count": nominal_count,
            "nominal_efficiency": float_string(nominal_eff),
            "nominal_efficiency_stat_uncertainty": float_string(nominal_unc),
            "nominal_relative_stat_uncertainty": float_string(
                None if not nominal_eff or nominal_unc is None else nominal_unc / nominal_eff
            ),
            "nominal_correction_weight": float_string(nominal_weight),
            "nominal_correction_weight_stat_uncertainty": float_string(nominal_weight_unc),
            "contract_alt_selected_event_count": contract_count,
            "contract_alt_efficiency": float_string(contract_eff),
            "contract_alt_efficiency_stat_uncertainty": float_string(contract_unc),
            "contract_minus_nominal_relative": float_string(contract_delta),
            "d0_topology_stage_status": num["d0_topology_stage_status"],
            "hf_gap_stage_status": num["hf_gap_stage_status"],
            "promotion_status": PROMOTION_STATUS,
        }

        for stage in STAGES:
            count = int_value(num, f"{stage}_count")
            eff, unc = efficiency(count, denominator)
            if denominator > 0 and count > denominator:
                invalid_efficiencies.append(
                    {"group_id": key[0], "bin_id": key[1], "stage": stage, "count": count, "denominator": denominator}
                )
            row[f"{stage}_count"] = count
            row[f"{stage}_efficiency"] = float_string(eff)
            row[f"{stage}_stat_uncertainty"] = float_string(unc)
        promoted_rows.append(row)

    promoted_rows = sorted_rows(promoted_rows)
    prompt_final_rows = [row for row in promoted_rows if row["efficiency_role"] == "nominal_prompt_final_bin"]
    write_csv(ALL_ROWS_CSV, promoted_rows, CSV_COLUMNS)
    write_csv(PROMPT_FINAL_CSV, prompt_final_rows, CSV_COLUMNS)
    plot_status = make_dashboard(prompt_final_rows)

    denom_summary = json.loads(DENOM_SUMMARY_JSON.read_text())
    num_summary = json.loads(NUM_SUMMARY_JSON.read_text())
    all_hf_gap_applied = all(str(row["hf_gap_stage_status"]).startswith("applied:") for row in promoted_rows)
    all_valid = (
        not missing_in_num
        and not missing_in_denom
        and not denominator_mismatches
        and not invalid_efficiencies
        and all_hf_gap_applied
        and len(prompt_final_rows) == 12
    )

    nominal_efficiencies = [float(row["nominal_efficiency"]) for row in prompt_final_rows]
    summary = {
        "accepted_scope_requested": (
            "Promoted prompt-D0 MC selection efficiencies from official Twiki 2024 forced-D0 signal-MC "
            "generated denominator and HF-gap selected-numerator sidecars."
        ),
        "campaign_tag": TAG,
        "promotion_status": PROMOTION_STATUS if all_valid else "partial_twiki_2024_mc_efficiency_requires_review",
        "nominal_stage": NOMINAL_STAGE,
        "nominal_denominator": "generated leading signal-D0 events in the same generated pT/|y| bin",
        "nominal_prompt_final_rows": len(prompt_final_rows),
        "all_promoted_rows": len(promoted_rows),
        "input_denominator_summary_json": rel(DENOM_SUMMARY_JSON),
        "input_denominator_summary_json_sha256": sha256(DENOM_SUMMARY_JSON),
        "input_denominator_bin_csv": rel(DENOM_BIN_CSV),
        "input_denominator_bin_csv_sha256": sha256(DENOM_BIN_CSV),
        "input_numerator_summary_json": rel(NUM_SUMMARY_JSON),
        "input_numerator_summary_json_sha256": sha256(NUM_SUMMARY_JSON),
        "input_numerator_bin_csv": rel(NUM_BIN_CSV),
        "input_numerator_bin_csv_sha256": sha256(NUM_BIN_CSV),
        "denominator_promotion_status": denom_summary.get("promotion_status"),
        "numerator_promotion_status": num_summary.get("promotion_status"),
        "denominator_input_entries": denom_summary.get("input_entries"),
        "denominator_generated_signal_d0_total": denom_summary.get("generated_signal_d0_total"),
        "denominator_generated_signal_d0_in_analysis_bins": denom_summary.get("generated_signal_d0_in_analysis_bins"),
        "numerator_result_rows": num_summary.get("result_rows"),
        "numerator_hf_gap_stage_status_counts": num_summary.get("hf_gap_stage_status_counts"),
        "missing_denominator_keys_in_numerator": [list(key) for key in missing_in_num],
        "missing_numerator_keys_in_denominator": [list(key) for key in missing_in_denom],
        "denominator_mismatch_count": len(denominator_mismatches),
        "denominator_mismatches_head": denominator_mismatches[:20],
        "invalid_efficiency_count": len(invalid_efficiencies),
        "invalid_efficiencies_head": invalid_efficiencies[:20],
        "all_hf_gap_applied": all_hf_gap_applied,
        "nominal_prompt_efficiency_min": min(nominal_efficiencies) if nominal_efficiencies else None,
        "nominal_prompt_efficiency_max": max(nominal_efficiencies) if nominal_efficiencies else None,
        "nominal_prompt_efficiency_rows": [
            {
                "topology": row["topology"],
                "photon_direction": row["photon_direction"],
                "bin_id": row["bin_id"],
                "denominator": row["denominator_generated_leading_signal_event_count"],
                "numerator": row["nominal_selected_event_count"],
                "efficiency": row["nominal_efficiency"],
                "stat_uncertainty": row["nominal_efficiency_stat_uncertainty"],
                "correction_weight": row["nominal_correction_weight"],
            }
            for row in prompt_final_rows
        ],
        "all_rows_csv": rel(ALL_ROWS_CSV),
        "all_rows_csv_sha256": sha256(ALL_ROWS_CSV),
        "prompt_final_bins_csv": rel(PROMPT_FINAL_CSV),
        "prompt_final_bins_csv_sha256": sha256(PROMPT_FINAL_CSV),
        "dashboard_png": rel(DASHBOARD_PNG) if DASHBOARD_PNG.exists() else "",
        "dashboard_png_sha256": sha256(DASHBOARD_PNG) if DASHBOARD_PNG.exists() else "",
        "dashboard_status": plot_status,
        "statistical_uncertainty_model": "binomial sqrt(eff*(1-eff)/N) using generated leading signal-D0 event denominator",
        "scope_caveats": [
            "This is the MC selection-efficiency input only; it is not a raw-yield, trigger, luminosity, prescale, prompt-fraction, ZDC/EMD, or final cross-section result.",
            "Nominal prompt final rows use prompt PhotonBeamA/B sources. Nonprompt, beam-combined, promptness-combined, and all-source rows are retained as diagnostics or inputs for DCA/prompt-fraction studies.",
            "The topology labels for PhotonBeamA/B follow the existing analysis mapping: PhotonBeamA -> Xn0n/gammaN and PhotonBeamB -> 0nXn/Ngamma.",
        ],
    }
    write_json(SUMMARY_JSON, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if all_valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
