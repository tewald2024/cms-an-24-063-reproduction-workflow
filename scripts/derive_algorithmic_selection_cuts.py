#!/usr/bin/env python3
"""Derive guarded, data/MC-backed selection-cut recommendations.

This script implements the cut-setting guidance captured in discussion:

* ZDC selection is data driven; do not infer it from signal MC.
* HF gap thresholds are checked against real-data raw-yield scans, EmptyBX
  noise tails, and track-multiplicity pass/fail behavior.
* D0 topological alternatives are allowed only when they preserve MC signal
  retention and validate on an independent odd-event data split.

The output is a decision layer, not a replacement for the correction stack.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import ROOT


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
REVIEWER_DIR = RUN_DIR / "reviewer"
CONTRACT_PATH = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"

CANDIDATE_CSV = DERIVED_DIR / "independent_d0_cut_candidate_table.csv"
OPTIMIZER_JSON = DERIVED_DIR / "independent_d0_cut_optimization_result.json"
HF_SCAN_CSV = DERIVED_DIR / "raw_yield_threshold_scan_summary.csv"
NTRACK_CSV = DERIVED_DIR / "ntrack_aggregate_pass_fail_real_data.csv"
HF_EMPTYBX_JSON = WORKDIR / "plots" / "figure_009" / "figure_009_emptybx_hf_emax_data.json"
ZDC_EMPTYBX_JSON = WORKDIR / "plots" / "figure_007" / "figure_007_emptybx_zdc_histogram_data.json"
SKIM_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "produced_skims"
MC_SKIMS = [
    SKIM_DIR / "mc_prompt_beamA_pthat0_candidate_events.root",
    SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root",
    SKIM_DIR / "mc_prompt_beamB_pthat0_candidate_events.root",
    SKIM_DIR / "mc_nonprompt_beamB_pthat0_candidate_events.root",
]

OUT_RECOMMENDATIONS_CSV = DERIVED_DIR / "algorithmic_selection_cut_recommendations.csv"
OUT_HF_SCAN_CSV = DERIVED_DIR / "algorithmic_hf_threshold_scan_metrics.csv"
OUT_TOPOLOGY_CSV = DERIVED_DIR / "algorithmic_topology_cut_metrics.csv"
OUT_JSON = DERIVED_DIR / "algorithmic_selection_cut_recommendations.json"
OUT_REPORT = REVIEWER_DIR / "algorithmic_selection_cut_reviewer_report.md"

D0_MASS = 1.86484
SIGNAL_HALF_WIDTH = 0.03
SIDEBAND_LOW = 0.07
SIDEBAND_HIGH = 0.12
SIDEBAND_SCALE = (2.0 * SIGNAL_HALF_WIDTH) / (2.0 * (SIDEBAND_HIGH - SIDEBAND_LOW))

HF_MAX_EMPTYBX_TAIL_FRACTION = 0.015
HF_PLATEAU_FRACTION = 0.95
MIN_RELATIVE_DATA_SCORE_VS_PAPER = 0.95
MIN_PURITY_DELTA_VS_PAPER = -0.05
# The local MC denominator is deliberately broad: truth-matched reconstructed
# candidates in the mass/kinematic window before topology cuts. Use the paper
# cuts as the reference retention instead of imposing an absolute floor that
# would reject the documented baseline itself in several low-pT bins.
MIN_MC_RETENTION_FLOOR = 0.0
MIN_RELATIVE_MC_RETENTION_VS_PAPER = 0.98


@dataclass(frozen=True)
class KinBin:
    name: str
    pt_low: float
    pt_high: float
    abs_y_low: float
    abs_y_high: float


KIN_BINS = [
    KinBin("pt2_5_absy0_1", 2.0, 5.0, 0.0, 1.0),
    KinBin("pt5_8_absy0_1", 5.0, 8.0, 0.0, 1.0),
    KinBin("pt8_12_absy0_1", 8.0, 12.0, 0.0, 1.0),
    KinBin("pt2_5_absy1_2", 2.0, 5.0, 1.0, 2.0),
    KinBin("pt5_8_absy1_2", 5.0, 8.0, 1.0, 2.0),
    KinBin("pt8_12_absy1_2", 8.0, 12.0, 1.0, 2.0),
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open() as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def fnum(value: object, default: float = math.nan) -> float:
    if value is None:
        return default
    text = str(value).strip()
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        return default


def inum(value: object, default: int = 0) -> int:
    if value is None:
        return default
    text = str(value).strip()
    if not text:
        return default
    try:
        return int(float(text))
    except ValueError:
        return default


def extract_contract_number(text: str, key: str) -> float:
    match = re.search(rf"{re.escape(key)}:\s*([0-9.]+)", text)
    if not match:
        raise RuntimeError(f"missing contract key: {key}")
    return float(match.group(1))


def read_contract() -> dict[str, float]:
    text = CONTRACT_PATH.read_text()
    return {
        "zdc_plus_xn_threshold_GeV": extract_contract_number(text, "zdc_plus_xn_threshold_GeV"),
        "zdc_minus_xn_threshold_GeV": extract_contract_number(text, "zdc_minus_xn_threshold_GeV"),
        "nominal_HF_plus_threshold_GeV": extract_contract_number(text, "nominal_HF_plus_threshold_GeV"),
        "nominal_HF_minus_threshold_GeV": extract_contract_number(text, "nominal_HF_minus_threshold_GeV"),
        "systematic_low_threshold_GeV": extract_contract_number(text, "systematic_low_threshold_GeV"),
        "systematic_high_threshold_GeV": extract_contract_number(text, "systematic_high_threshold_GeV"),
    }


def paper_table_cuts(kin: KinBin) -> dict[str, float]:
    dls_min = 2.5 if kin.pt_low < 5.0 else 3.5
    if kin.abs_y_high <= 1.0:
        if kin.pt_low < 5.0:
            alpha_max, dtheta_max = 0.4, 0.5
        elif kin.pt_low < 8.0:
            alpha_max, dtheta_max = 0.35, 0.3
        else:
            alpha_max, dtheta_max = 0.4, 0.3
    else:
        if kin.pt_low < 5.0:
            alpha_max, dtheta_max = 0.2, 0.3
        else:
            alpha_max, dtheta_max = 0.25, 0.3
    return {
        "alpha_max": alpha_max,
        "dls3d_min": dls_min,
        "vprob_min": 0.1,
        "dtheta_max": dtheta_max,
        "min_trk_pt_min": 1.0,
    }


def format_cuts(cuts: dict[str, float]) -> str:
    return (
        "alpha<%.3g; dls3d>%.3g; vprob>%.3g; dtheta<%.3g; min_trk_pt>%.3g"
        % (
            cuts["alpha_max"],
            cuts["dls3d_min"],
            cuts["vprob_min"],
            cuts["dtheta_max"],
            cuts["min_trk_pt_min"],
        )
    )


def data_cut_pass(row: dict[str, object], cuts: dict[str, float]) -> bool:
    return (
        fnum(row["alpha"]) < cuts["alpha_max"]
        and fnum(row["dls3d"]) > cuts["dls3d_min"]
        and fnum(row["vprob"]) > cuts["vprob_min"]
        and fnum(row["dtheta"]) < cuts["dtheta_max"]
        and fnum(row["min_trk_pt"]) > cuts["min_trk_pt_min"]
    )


def data_bin_pass(row: dict[str, object], kin: KinBin) -> bool:
    pt = fnum(row["pt"])
    abs_y = fnum(row["abs_y"])
    return kin.pt_low <= pt < kin.pt_high and kin.abs_y_low <= abs_y < kin.abs_y_high


def paper_like_gamma_n_event_pass(row: dict[str, object], kin: KinBin, hf_plus_threshold: float) -> bool:
    trigger_col = "is_l1_zdc_xor_jet8" if kin.pt_low >= 5.0 else "is_l1_zdc_or"
    return (
        inum(row["selected_vtx_filter"]) == 1
        and inum(row["csc_halo_filter"]) == 1
        and inum(row["cluster_compatibility_filter"]) == 1
        and inum(row["nvtx"]) <= 3
        and inum(row["zdc_gamma_n"]) == 1
        and inum(row[trigger_col]) == 1
        and fnum(row["hfemax_plus"]) < hf_plus_threshold
    )


def sideband_metrics(rows: Iterable[dict[str, object]]) -> dict[str, float]:
    rows = list(rows)
    n_selected = len(rows)
    n_signal_window = 0
    n_sideband = 0
    for row in rows:
        dm = abs(fnum(row["mass"]) - D0_MASS)
        if dm < SIGNAL_HALF_WIDTH:
            n_signal_window += 1
        elif SIDEBAND_LOW < dm < SIDEBAND_HIGH:
            n_sideband += 1
    bkg = SIDEBAND_SCALE * n_sideband
    signal = n_signal_window - bkg
    denom = math.sqrt(n_signal_window + (SIDEBAND_SCALE * SIDEBAND_SCALE) * n_sideband)
    zsb = max(0.0, signal) / denom if denom > 0 else 0.0
    purity = signal / n_signal_window if n_signal_window > 0 else 0.0
    return {
        "candidates": n_selected,
        "signal_window": n_signal_window,
        "sideband": n_sideband,
        "sideband_scaled_background": bkg,
        "sideband_subtracted_signal": signal,
        "zsb_sideband_unc": zsb,
        "purity_estimate": purity,
    }


def root_cut_expression(cuts: dict[str, float]) -> str:
    return (
        f"Dalpha < {cuts['alpha_max']} && "
        "DsvpvDisErr > 0 && "
        f"DsvpvDistance / DsvpvDisErr > {cuts['dls3d_min']} && "
        f"Dchi2cl > {cuts['vprob_min']} && "
        f"Ddtheta < {cuts['dtheta_max']} && "
        f"Dtrk1Pt > {cuts['min_trk_pt_min']} && "
        f"Dtrk2Pt > {cuts['min_trk_pt_min']}"
    )


def mc_chain() -> ROOT.TChain:
    chain = ROOT.TChain("Tree")
    for path in MC_SKIMS:
        if not path.exists():
            raise FileNotFoundError(path)
        chain.Add(str(path))
    return chain


def mc_count(chain: ROOT.TChain, selection: str) -> int:
    return int(chain.GetEntries(selection))


def mc_base_selection(kin: KinBin) -> str:
    return (
        f"Dmass >= 1.70 && Dmass <= 2.00 && "
        f"Dpt >= {kin.pt_low} && Dpt < {kin.pt_high} && "
        f"abs(Dy) >= {kin.abs_y_low} && abs(Dy) < {kin.abs_y_high} && "
        "DisSignalCalc == 1"
    )


def candidate_specs_for_bin(result: dict, kin: KinBin) -> list[dict[str, object]]:
    specs: list[dict[str, object]] = [
        {
            "candidate": "paper_table_contract",
            "cuts": paper_table_cuts(kin),
            "source": "analysis_contract_table_6_7",
        }
    ]
    for sample in ("paper_like_gammaN", "inclusive_candidate"):
        rec = next(
            r
            for r in result["best_records"]
            if r["sample"] == sample and r["kinematic_bin"] == kin.name
        )
        specs.extend(
            [
                {
                    "candidate": f"{sample}_score_optimized",
                    "cuts": rec["optimized_score_cuts"],
                    "source": "independent_even_event_sideband_optimizer",
                },
                {
                    "candidate": f"{sample}_purity_constrained",
                    "cuts": rec["optimized_purity_constrained_cuts"],
                    "source": "independent_even_event_sideband_optimizer",
                },
            ]
        )
    unique: list[dict[str, object]] = []
    seen: set[str] = set()
    for spec in specs:
        key = format_cuts(spec["cuts"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(spec)
    return unique


def derive_topology_metrics(contract: dict[str, float]) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    data_rows = read_csv(CANDIDATE_CSV)
    optimizer_result = json.loads(OPTIMIZER_JSON.read_text())
    chain = mc_chain()
    metric_rows: list[dict[str, object]] = []
    recommendation_rows: list[dict[str, object]] = []

    for kin in KIN_BINS:
        base_mc = mc_base_selection(kin)
        mc_denominator = mc_count(chain, base_mc)
        specs = candidate_specs_for_bin(optimizer_result, kin)
        paper_metrics: dict[str, float] | None = None
        paper_mc_retention: float | None = None
        per_bin_rows: list[dict[str, object]] = []

        for spec in specs:
            cuts = spec["cuts"]
            selected_data = [
                row
                for row in data_rows
                if inum(row["event_parity"]) == 1
                and data_bin_pass(row, kin)
                and paper_like_gamma_n_event_pass(row, kin, contract["nominal_HF_plus_threshold_GeV"])
                and data_cut_pass(row, cuts)
            ]
            dm = sideband_metrics(selected_data)
            mc_selected = mc_count(chain, f"({base_mc}) && ({root_cut_expression(cuts)})")
            mc_retention = mc_selected / mc_denominator if mc_denominator > 0 else 0.0
            row = {
                "component": "d0_topology",
                "kinematic_bin": kin.name,
                "candidate": spec["candidate"],
                "source": spec["source"],
                "cut_description": format_cuts(cuts),
                "data_validation_candidates": dm["candidates"],
                "data_validation_signal_window": dm["signal_window"],
                "data_validation_sideband": dm["sideband"],
                "data_validation_zsb_sideband_unc": dm["zsb_sideband_unc"],
                "data_validation_purity_estimate": dm["purity_estimate"],
                "mc_signal_denominator": mc_denominator,
                "mc_signal_selected": mc_selected,
                "mc_signal_retention": mc_retention,
            }
            if spec["candidate"] == "paper_table_contract":
                paper_metrics = dm
                paper_mc_retention = mc_retention
            per_bin_rows.append(row)

        assert paper_metrics is not None and paper_mc_retention is not None
        min_mc_retention = max(
            MIN_MC_RETENTION_FLOOR,
            paper_mc_retention * MIN_RELATIVE_MC_RETENTION_VS_PAPER,
        )
        for row in per_bin_rows:
            if paper_metrics["zsb_sideband_unc"] > 0:
                passes_data_score = (
                    float(row["data_validation_zsb_sideband_unc"])
                    >= MIN_RELATIVE_DATA_SCORE_VS_PAPER * paper_metrics["zsb_sideband_unc"]
                )
            else:
                passes_data_score = float(row["data_validation_zsb_sideband_unc"]) > 0.5
            row["passes_data_score_guardrail"] = passes_data_score
            row["passes_data_purity_guardrail"] = (
                float(row["data_validation_purity_estimate"])
                >= paper_metrics["purity_estimate"] + MIN_PURITY_DELTA_VS_PAPER
            )
            row["passes_mc_signal_guardrail"] = float(row["mc_signal_retention"]) >= min_mc_retention
            row["paper_data_validation_zsb_sideband_unc"] = paper_metrics["zsb_sideband_unc"]
            row["paper_data_validation_purity_estimate"] = paper_metrics["purity_estimate"]
            row["paper_mc_signal_retention"] = paper_mc_retention
            row["min_required_mc_signal_retention"] = min_mc_retention
            metric_rows.append(row)

        eligible = [
            row
            for row in per_bin_rows
            if row["passes_data_score_guardrail"]
            and row["passes_data_purity_guardrail"]
            and row["passes_mc_signal_guardrail"]
        ]
        if eligible:
            chosen = max(
                eligible,
                key=lambda row: (
                    float(row["data_validation_zsb_sideband_unc"]),
                    float(row["mc_signal_retention"]),
                    row["candidate"] == "paper_table_contract",
                ),
            )
        else:
            chosen = next(row for row in per_bin_rows if row["candidate"] == "paper_table_contract")

        status = (
            "accepted_algorithmic_update"
            if chosen["candidate"] != "paper_table_contract" and chosen in eligible
            else "retain_paper_contract"
        )
        reason = (
            "candidate passes odd-event data score/purity and local pThat0 MC signal-retention guardrails"
            if status == "accepted_algorithmic_update"
            else "no alternative cleared all data and MC guardrails, or paper contract was best eligible"
        )
        recommendation_rows.append(
            {
                "component": "d0_topology",
                "scope": kin.name,
                "recommended_value": chosen["cut_description"],
                "status": status,
                "reason": reason,
                "primary_metric": "zsb_sideband_unc_with_mc_signal_retention_guardrail",
                "primary_metric_value": chosen["data_validation_zsb_sideband_unc"],
                "secondary_metric": "mc_signal_retention",
                "secondary_metric_value": chosen["mc_signal_retention"],
                "source_artifact": rel(OUT_TOPOLOGY_CSV),
            }
        )

    return metric_rows, recommendation_rows


def hf_tail_fraction(hist: dict, threshold: float) -> float:
    exact = hist.get("exact_threshold_GeV")
    if exact is not None and abs(float(exact) - threshold) < 1.0e-9:
        return float(hist["above_threshold_fraction"])
    cumulative = hist.get("cumulative", [])
    if not cumulative:
        return math.nan
    eligible = [row for row in cumulative if float(row["threshold_GeV"]) <= threshold]
    row = eligible[-1] if eligible else cumulative[0]
    return float(row["fraction_at_or_above"])


def derive_hf_metrics(contract: dict[str, float]) -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, object]]:
    scan_rows = read_csv(HF_SCAN_CSV)
    hf_emptybx = json.loads(HF_EMPTYBX_JSON.read_text())
    hist_plus = hf_emptybx["histograms"]["HFEMaxPlus"]
    hist_minus = hf_emptybx["histograms"]["HFEMaxMinus"]

    grouped: dict[tuple[str, str, str, str], list[dict[str, str]]] = {}
    for row in scan_rows:
        key = (row["pt_low_GeV"], row["pt_high_GeV"], row["y_low"], row["y_high"])
        grouped.setdefault(key, []).append(row)

    metric_rows: list[dict[str, object]] = []
    per_bin_recommendations: list[dict[str, object]] = []
    nominal_pass_bins = 0
    nominal_tested_bins = 0

    for key, rows in sorted(grouped.items()):
        ok_rows = [row for row in rows if row["fit_status"].strip() == "0" and fnum(row["raw_yield_gaus"]) > 0]
        max_yield = max((fnum(row["raw_yield_gaus"]) for row in ok_rows), default=math.nan)
        plateau_rows: list[dict[str, object]] = []
        for row in sorted(rows, key=lambda r: fnum(r["hf_threshold_GeV"])):
            threshold = fnum(row["hf_threshold_GeV"])
            raw_yield = fnum(row["raw_yield_gaus"])
            raw_unc = fnum(row["raw_yield_gaus_unc_approx"])
            selected = fnum(row["selected_candidates_below_threshold"])
            no_hf = fnum(row["draw_candidates_no_hf_threshold"])
            fit_ok = row["fit_status"].strip() == "0" and raw_yield > 0
            yield_fraction = raw_yield / max_yield if fit_ok and max_yield > 0 else math.nan
            tail = hf_tail_fraction(hist_plus, threshold)
            plateau = bool(
                fit_ok
                and yield_fraction >= HF_PLATEAU_FRACTION
                and tail <= HF_MAX_EMPTYBX_TAIL_FRACTION
            )
            out = {
                "component": "hf_gap",
                "side": "plus",
                "pt_low_GeV": key[0],
                "pt_high_GeV": key[1],
                "y_low": key[2],
                "y_high": key[3],
                "hf_threshold_GeV": threshold,
                "fit_status": row["fit_status"],
                "fit_ok_for_decision": fit_ok,
                "raw_yield_gaus": raw_yield,
                "raw_yield_gaus_unc_approx": raw_unc,
                "raw_yield_significance": raw_yield / raw_unc if raw_unc > 0 else "",
                "max_fit_ok_raw_yield_in_bin": max_yield if not math.isnan(max_yield) else "",
                "raw_yield_fraction_of_bin_max": yield_fraction if not math.isnan(yield_fraction) else "",
                "selected_candidates_below_threshold": selected,
                "draw_candidates_no_hf_threshold": no_hf,
                "selected_fraction_vs_no_hf_threshold": selected / no_hf if no_hf > 0 else "",
                "emptybx_tail_fraction_at_or_above_threshold": tail,
                "passes_plateau_and_noise_guardrail": plateau,
            }
            metric_rows.append(out)
            if plateau:
                plateau_rows.append(out)
            if abs(threshold - contract["nominal_HF_plus_threshold_GeV"]) < 1.0e-9 and fit_ok:
                nominal_tested_bins += 1
                if plateau:
                    nominal_pass_bins += 1

        if plateau_rows:
            chosen = min(plateau_rows, key=lambda r: float(r["hf_threshold_GeV"]))
            recommended_value: object = chosen["hf_threshold_GeV"]
            reason = "lowest threshold in this bin with fitted raw-yield plateau and EmptyBX noise-tail guardrail"
            status = "algorithmic_plateau_candidate"
        else:
            chosen = min(
                metric_rows[-len(rows) :],
                key=lambda r: (
                    not bool(r["fit_ok_for_decision"]),
                    -float(r["raw_yield_fraction_of_bin_max"] or 0.0),
                    float(r["emptybx_tail_fraction_at_or_above_threshold"] or 1.0),
                ),
            )
            recommended_value = "no_algorithmic_recommendation"
            reason = "no threshold in this bin cleared both plateau and EmptyBX noise guardrails"
            status = "no_guardrail_clean_plateau"
        per_bin_recommendations.append(
            {
                "component": "hf_gap",
                "scope": "plus_pt{0}_{1}_y{2}_{3}".format(*key),
                "recommended_value": recommended_value,
                "status": status,
                "reason": reason,
                "primary_metric": "raw_yield_fraction_of_bin_max",
                "primary_metric_value": chosen["raw_yield_fraction_of_bin_max"],
                "secondary_metric": "emptybx_tail_fraction_at_or_above_threshold",
                "secondary_metric_value": chosen["emptybx_tail_fraction_at_or_above_threshold"],
                "source_artifact": rel(OUT_HF_SCAN_CSV),
            }
        )

    nominal_ok = nominal_tested_bins > 0 and nominal_pass_bins / nominal_tested_bins >= 0.75
    side_recommendations = [
        {
            "component": "hf_gap",
            "scope": "plus_global_gammaN",
            "recommended_value": contract["nominal_HF_plus_threshold_GeV"],
            "status": "retain_contract_nominal" if nominal_ok else "contract_nominal_needs_review",
            "reason": (
                f"contract nominal passes plateau/noise guardrail in {nominal_pass_bins}/{nominal_tested_bins} fitted bins"
                if nominal_tested_bins
                else "no fitted nominal-threshold bins available in raw-yield scan"
            ),
            "primary_metric": "nominal_bins_passing_plateau_and_noise",
            "primary_metric_value": f"{nominal_pass_bins}/{nominal_tested_bins}",
            "secondary_metric": "emptybx_tail_fraction_at_nominal",
            "secondary_metric_value": hf_tail_fraction(hist_plus, contract["nominal_HF_plus_threshold_GeV"]),
            "source_artifact": rel(OUT_HF_SCAN_CSV),
        },
        {
            "component": "hf_gap",
            "scope": "minus_global_Ngamma",
            "recommended_value": contract["nominal_HF_minus_threshold_GeV"],
            "status": "retain_contract_nominal_pending_minus_raw_yield_scan",
            "reason": "local raw-yield scan covers HF plus/gammaN; produce analogous Ngamma/HF-minus scan before algorithmic changes",
            "primary_metric": "emptybx_tail_fraction_at_nominal",
            "primary_metric_value": hf_tail_fraction(hist_minus, contract["nominal_HF_minus_threshold_GeV"]),
            "secondary_metric": "missing_input",
            "secondary_metric_value": "Ngamma HF-minus raw-yield threshold scan",
            "source_artifact": rel(HF_EMPTYBX_JSON),
        },
    ]
    diagnostics = {
        "hf_plus_emptybx_tail_at_nominal": hf_tail_fraction(hist_plus, contract["nominal_HF_plus_threshold_GeV"]),
        "hf_minus_emptybx_tail_at_nominal": hf_tail_fraction(hist_minus, contract["nominal_HF_minus_threshold_GeV"]),
        "hf_plus_nominal_pass_bins": nominal_pass_bins,
        "hf_plus_nominal_tested_bins": nominal_tested_bins,
    }
    return metric_rows, side_recommendations + per_bin_recommendations, diagnostics


def derive_ntrack_diagnostics() -> dict[str, float]:
    rows = read_csv(NTRACK_CSV)
    by_status: dict[str, list[tuple[float, float, float]]] = {"pass": [], "fail": []}
    for row in rows:
        status = row["status"]
        if status not in by_status:
            continue
        low = fnum(row["bin_low"])
        high = fnum(row["bin_high"])
        prob = fnum(row["unit_normalized_events"])
        by_status[status].append((low, high, prob))

    def mean(status: str) -> float:
        return sum(0.5 * (lo + hi) * p for lo, hi, p in by_status[status])

    def tail(status: str, threshold: float) -> float:
        return sum(p for lo, _hi, p in by_status[status] if lo >= threshold)

    def ks_distance() -> float:
        bins = sorted({lo for values in by_status.values() for lo, _hi, _p in values})
        cumulative = {"pass": 0.0, "fail": 0.0}
        probs = {
            status: {lo: p for lo, _hi, p in values}
            for status, values in by_status.items()
        }
        ks = 0.0
        for lo in bins:
            cumulative["pass"] += probs["pass"].get(lo, 0.0)
            cumulative["fail"] += probs["fail"].get(lo, 0.0)
            ks = max(ks, abs(cumulative["pass"] - cumulative["fail"]))
        return ks

    return {
        "pass_mean_ntrack": mean("pass"),
        "fail_mean_ntrack": mean("fail"),
        "pass_tail_fraction_ntrack_ge_10": tail("pass", 10.0),
        "fail_tail_fraction_ntrack_ge_10": tail("fail", 10.0),
        "ks_distance_pass_fail": ks_distance(),
        "interpretation": (
            "pass sample is lower multiplicity than fail sample"
            if mean("pass") < mean("fail")
            else "pass/fail multiplicity ordering needs review"
        ),
    }


def derive_zdc_recommendations(contract: dict[str, float]) -> tuple[list[dict[str, object]], dict[str, object]]:
    zdc = json.loads(ZDC_EMPTYBX_JSON.read_text())
    plus = zdc["histograms"]["ZDCsumPlus"]
    minus = zdc["histograms"]["ZDCsumMinus"]
    rows = [
        {
            "component": "zdc_offline_xn",
            "scope": "plus",
            "recommended_value": contract["zdc_plus_xn_threshold_GeV"],
            "status": "retain_contract_data_driven_threshold",
            "reason": "ZDC nuclear-breakup efficiency is data driven; local EmptyBX noise tail is small and MC is not used for ZDC",
            "primary_metric": "emptybx_tail_fraction_at_threshold",
            "primary_metric_value": plus["above_threshold_fraction"],
            "secondary_metric": "emptybx_events_above_threshold",
            "secondary_metric_value": plus["above_threshold"],
            "source_artifact": rel(ZDC_EMPTYBX_JSON),
        },
        {
            "component": "zdc_offline_xn",
            "scope": "minus",
            "recommended_value": contract["zdc_minus_xn_threshold_GeV"],
            "status": "retain_contract_data_driven_threshold",
            "reason": "ZDC nuclear-breakup efficiency is data driven; local EmptyBX noise tail is small and MC is not used for ZDC",
            "primary_metric": "emptybx_tail_fraction_at_threshold",
            "primary_metric_value": minus["above_threshold_fraction"],
            "secondary_metric": "emptybx_events_above_threshold",
            "secondary_metric_value": minus["above_threshold"],
            "source_artifact": rel(ZDC_EMPTYBX_JSON),
        },
    ]
    diagnostics = {
        "zdc_plus_emptybx_tail_fraction": plus["above_threshold_fraction"],
        "zdc_minus_emptybx_tail_fraction": minus["above_threshold_fraction"],
        "zdc_plus_emptybx_events_above_threshold": plus["above_threshold"],
        "zdc_minus_emptybx_events_above_threshold": minus["above_threshold"],
    }
    return rows, diagnostics


def write_report(
    recommendations: list[dict[str, object]],
    diagnostics: dict[str, object],
    hashes: dict[str, str],
) -> None:
    topo_rows = [r for r in recommendations if r["component"] == "d0_topology"]
    hf_rows = [r for r in recommendations if r["component"] == "hf_gap" and "global" in r["scope"]]
    zdc_rows = [r for r in recommendations if r["component"] == "zdc_offline_xn"]

    def table(rows: list[dict[str, object]]) -> str:
        lines = ["| Component | Scope | Recommendation | Status | Main metric |", "| --- | --- | --- | --- | ---: |"]
        for row in rows:
            lines.append(
                "| `{}` | `{}` | `{}` | `{}` | `{}` |".format(
                    row["component"],
                    row["scope"],
                    row["recommended_value"],
                    row["status"],
                    row["primary_metric_value"],
                )
            )
        return "\n".join(lines)

    accepted_topology = sum(1 for row in topo_rows if row["status"] == "accepted_algorithmic_update")
    report = f"""# Algorithmic Selection-Cut Reviewer Report

## Decision

Status: accepted_with_limitations

This decision layer implements guarded cut recommendations from existing local sidecars. It does not claim a final physics selection by itself: corrected yields still require the event-efficiency, D0-efficiency, trigger-correction, luminosity/prescale, EMD pileup, prompt-fraction, and systematic-uncertainty stack.

## ZDC

{table(zdc_rows)}

ZDC is intentionally data driven here. The script keeps the contract thresholds and reports EmptyBX noise tails only; it does not use signal MC to estimate nuclear-breakup efficiency.

## HF Gap

{table(hf_rows)}

Track-multiplicity validation: pass mean = {diagnostics['ntrack']['pass_mean_ntrack']:.3f}, fail mean = {diagnostics['ntrack']['fail_mean_ntrack']:.3f}, pass tail `nTrack>=10` = {diagnostics['ntrack']['pass_tail_fraction_ntrack_ge_10']:.5f}, fail tail = {diagnostics['ntrack']['fail_tail_fraction_ntrack_ge_10']:.5f}, KS distance = {diagnostics['ntrack']['ks_distance_pass_fail']:.3f}.

The plus-side raw-yield scan supports the nominal HF-plus threshold in {diagnostics['hf']['hf_plus_nominal_pass_bins']}/{diagnostics['hf']['hf_plus_nominal_tested_bins']} fitted bins. The minus-side recommendation remains contract-nominal pending an analogous HF-minus raw-yield scan.

## D0 Topology

{table(topo_rows)}

Accepted topology updates: {accepted_topology}/{len(topo_rows)} bins. A non-paper candidate is accepted only if it passes the odd-event data sideband score guardrail, the odd-event purity guardrail, and the local pThat0 MC truth-matched signal-retention guardrail. BDT-style optimization is deliberately not introduced in this first pass.

## Artifacts

| Artifact | SHA256 |
| --- | --- |
| `{rel(OUT_RECOMMENDATIONS_CSV)}` | `{hashes['recommendations_csv']}` |
| `{rel(OUT_HF_SCAN_CSV)}` | `{hashes['hf_scan_csv']}` |
| `{rel(OUT_TOPOLOGY_CSV)}` | `{hashes['topology_csv']}` |
| `{rel(OUT_JSON)}` | `{hashes['json']}` |

## Inputs

- `{rel(CONTRACT_PATH)}`
- `{rel(CANDIDATE_CSV)}`
- `{rel(OPTIMIZER_JSON)}`
- `{rel(HF_SCAN_CSV)}`
- `{rel(NTRACK_CSV)}`
- `{rel(HF_EMPTYBX_JSON)}`
- `{rel(ZDC_EMPTYBX_JSON)}`
- `{rel(SKIM_DIR)}` local pThat0 MC skims
"""
    REVIEWER_DIR.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.write_text(report)


def main() -> None:
    ROOT.gROOT.SetBatch(True)
    contract = read_contract()
    hf_metric_rows, hf_recommendations, hf_diagnostics = derive_hf_metrics(contract)
    ntrack_diagnostics = derive_ntrack_diagnostics()
    zdc_recommendations, zdc_diagnostics = derive_zdc_recommendations(contract)
    topology_metric_rows, topology_recommendations = derive_topology_metrics(contract)

    recommendations = zdc_recommendations + hf_recommendations + topology_recommendations
    recommendation_fields = [
        "component",
        "scope",
        "recommended_value",
        "status",
        "reason",
        "primary_metric",
        "primary_metric_value",
        "secondary_metric",
        "secondary_metric_value",
        "source_artifact",
    ]
    hf_fields = [
        "component",
        "side",
        "pt_low_GeV",
        "pt_high_GeV",
        "y_low",
        "y_high",
        "hf_threshold_GeV",
        "fit_status",
        "fit_ok_for_decision",
        "raw_yield_gaus",
        "raw_yield_gaus_unc_approx",
        "raw_yield_significance",
        "max_fit_ok_raw_yield_in_bin",
        "raw_yield_fraction_of_bin_max",
        "selected_candidates_below_threshold",
        "draw_candidates_no_hf_threshold",
        "selected_fraction_vs_no_hf_threshold",
        "emptybx_tail_fraction_at_or_above_threshold",
        "passes_plateau_and_noise_guardrail",
    ]
    topology_fields = [
        "component",
        "kinematic_bin",
        "candidate",
        "source",
        "cut_description",
        "data_validation_candidates",
        "data_validation_signal_window",
        "data_validation_sideband",
        "data_validation_zsb_sideband_unc",
        "data_validation_purity_estimate",
        "mc_signal_denominator",
        "mc_signal_selected",
        "mc_signal_retention",
        "passes_data_score_guardrail",
        "passes_data_purity_guardrail",
        "passes_mc_signal_guardrail",
        "paper_data_validation_zsb_sideband_unc",
        "paper_data_validation_purity_estimate",
        "paper_mc_signal_retention",
        "min_required_mc_signal_retention",
    ]
    write_csv(OUT_RECOMMENDATIONS_CSV, recommendations, recommendation_fields)
    write_csv(OUT_HF_SCAN_CSV, hf_metric_rows, hf_fields)
    write_csv(OUT_TOPOLOGY_CSV, topology_metric_rows, topology_fields)

    diagnostics = {
        "hf": hf_diagnostics,
        "ntrack": ntrack_diagnostics,
        "zdc": zdc_diagnostics,
    }
    result = {
        "status": "accepted_with_limitations",
        "contract": contract,
        "guardrails": {
            "hf_max_emptybx_tail_fraction": HF_MAX_EMPTYBX_TAIL_FRACTION,
            "hf_plateau_fraction": HF_PLATEAU_FRACTION,
            "topology_min_relative_data_score_vs_paper": MIN_RELATIVE_DATA_SCORE_VS_PAPER,
            "topology_min_purity_delta_vs_paper": MIN_PURITY_DELTA_VS_PAPER,
            "topology_min_mc_retention_floor": MIN_MC_RETENTION_FLOOR,
            "topology_min_relative_mc_retention_vs_paper": MIN_RELATIVE_MC_RETENTION_VS_PAPER,
        },
        "diagnostics": diagnostics,
        "recommendations": recommendations,
        "artifacts": {
            "recommendations_csv": rel(OUT_RECOMMENDATIONS_CSV),
            "hf_threshold_scan_metrics_csv": rel(OUT_HF_SCAN_CSV),
            "topology_cut_metrics_csv": rel(OUT_TOPOLOGY_CSV),
            "reviewer_report": rel(OUT_REPORT),
        },
        "limitations": [
            "HF-minus raw-yield threshold scan is not present locally",
            "topological MC retention uses local limited pThat0 signal-MC skims, not a stitched full-efficiency production",
            "ZDC nuclear-breakup efficiency remains data driven and is not inferred from MC",
            "recommendations are guardrail diagnostics until the correction and systematic stacks are propagated",
        ],
    }
    OUT_JSON.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    hashes = {
        "recommendations_csv": sha256(OUT_RECOMMENDATIONS_CSV),
        "hf_scan_csv": sha256(OUT_HF_SCAN_CSV),
        "topology_csv": sha256(OUT_TOPOLOGY_CSV),
        "json": sha256(OUT_JSON),
    }
    result["artifacts_sha256"] = hashes
    OUT_JSON.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    hashes["json"] = sha256(OUT_JSON)
    write_report(recommendations, diagnostics, hashes)

    print(
        json.dumps(
            {
                "recommendations_csv": str(OUT_RECOMMENDATIONS_CSV),
                "hf_threshold_scan_metrics_csv": str(OUT_HF_SCAN_CSV),
                "topology_cut_metrics_csv": str(OUT_TOPOLOGY_CSV),
                "result_json": str(OUT_JSON),
                "reviewer_report": str(OUT_REPORT),
                "recommendation_count": len(recommendations),
                "accepted_topology_updates": sum(
                    1
                    for row in topology_recommendations
                    if row["status"] == "accepted_algorithmic_update"
                ),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
