#!/usr/bin/env python3
"""Worker for official Twiki 2024 selected-D0 numerator sidecars.

The final Twiki 2024 forced-D0 forests expose generated D0 branches and a
minimal reconstructed D0 candidate tree.  They support truth-matched reco,
mass-window, derived D0 track/topology selection counts, and the HF leading-PF
energy branches needed for nominal rapidity-gap selection.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

import ROOT


ROOT.gROOT.SetBatch(True)

MASS_LOW = 1.70
MASS_HIGH = 2.00
SIGNAL_DGEN_CODE = 23333
SWAPPED_DGEN_CODE = 23344
HF_PLUS_GAP_THRESHOLD_GEV = 9.2
HF_MINUS_GAP_THRESHOLD_GEV = 8.6

KIN_BINS = [
    {"name": "pt2_5_absy0_1", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt5_8_absy0_1", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt8_12_absy0_1", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt2_5_absy1_2", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt5_8_absy1_2", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt8_12_absy1_2", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
]

REQUIRED_GEN_BRANCHES = ["Gsize", "Gpt", "Gy", "GisSignal"]
REQUIRED_RECO_BRANCHES = ["Dsize", "Dpt", "Dy", "Dmass", "Dgen", "DgenIndex", "Dgenpt", "Dgeny"]
REQUIRED_D0_SELECTION_BRANCHES = [
    "Dalpha",
    "Ddtheta",
    "Dchi2cl",
    "DsvpvDistance",
    "DsvpvDisErr",
    "Dtrk1Pt",
    "Dtrk2Pt",
    "Dtrk1Eta",
    "Dtrk2Eta",
    "Dtrk1PtErr",
    "Dtrk2PtErr",
    "Dtrk1highPurity",
    "Dtrk2highPurity",
]
OPTIONAL_BASIC_FILTER_BRANCHES = ["pprimaryVertexFilter", "pclusterCompatibilityFilter"]
OPTIONAL_ZDC_BRANCHES = ["hiZDCplus", "hiZDCminus", "hiZDC"]
OPTIONAL_CONVENIENCE_BRANCHES = ["DpassCutNominal"]
HF_PLUS_EMAX_BRANCH_CANDIDATES = ["HFEMaxPlus", "hiHFPlus_pfle1"]
HF_MINUS_EMAX_BRANCH_CANDIDATES = ["HFEMaxMinus", "hiHFMinus_pfle1"]
DIRECT_HF_GAP_BRANCHES = ["gapgammaN", "gapNgamma"]

CONTRACT_CUTS = {
    "pt2_5_absy0_1": {"alpha_max": 0.4, "dls3d_min": 2.5, "vprob_min": 0.1, "dtheta_max": 0.5, "min_trk_pt_min": 1.0},
    "pt5_8_absy0_1": {"alpha_max": 0.35, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt8_12_absy0_1": {"alpha_max": 0.4, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt2_5_absy1_2": {"alpha_max": 0.2, "dls3d_min": 2.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt5_8_absy1_2": {"alpha_max": 0.25, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt8_12_absy1_2": {"alpha_max": 0.25, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
}

RECOMMENDED_CUTS = {
    "pt2_5_absy0_1": {"alpha_max": 0.7, "dls3d_min": 1.5, "vprob_min": 0.05, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt5_8_absy0_1": {"alpha_max": 0.35, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt8_12_absy0_1": {"alpha_max": 0.4, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt2_5_absy1_2": {"alpha_max": 0.2, "dls3d_min": 2.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt5_8_absy1_2": {"alpha_max": 0.25, "dls3d_min": 1.5, "vprob_min": 0.15, "dtheta_max": 0.25, "min_trk_pt_min": 1.2},
    "pt8_12_absy1_2": {"alpha_max": 0.25, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
}


def zero_bins() -> dict[str, int]:
    return {kin["name"]: 0 for kin in KIN_BINS}


def as_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        try:
            return int(value.item())
        except Exception:
            try:
                return ord(value)
            except Exception:
                return default


def as_float(value, default: float = math.nan) -> float:
    try:
        out = float(value)
    except Exception:
        try:
            out = float(value.item())
        except Exception:
            return default
    return out if math.isfinite(out) else default


def array_len(value) -> int:
    try:
        return len(value)
    except Exception:
        try:
            return value.size()
        except Exception:
            return 0


def array_int(value, index: int, default: int = 0) -> int:
    try:
        if index >= array_len(value):
            return default
        return as_int(value[index], default)
    except Exception:
        return default


def array_float(value, index: int, default: float = math.nan) -> float:
    try:
        if index >= array_len(value):
            return default
        return as_float(value[index], default)
    except Exception:
        return default


def branch_names(tree) -> set[str]:
    if not tree:
        return set()
    branches = tree.GetListOfBranches()
    return {branches.At(index).GetName() for index in range(branches.GetEntries())}


def kin_bin_name(pt: float, y: float) -> str:
    if not math.isfinite(pt) or not math.isfinite(y):
        return ""
    abs_y = abs(y)
    for kin in KIN_BINS:
        if kin["pt_low"] <= pt < kin["pt_high"] and kin["abs_y_low"] <= abs_y < kin["abs_y_high"]:
            return kin["name"]
    return ""


def track_quality_pass(values: dict[str, object]) -> bool:
    trk1_pt = float(values["Dtrk1Pt"])
    trk2_pt = float(values["Dtrk2Pt"])
    return (
        int(values["Dtrk1highPurity"]) == 1
        and int(values["Dtrk2highPurity"]) == 1
        and abs(float(values["Dtrk1Eta"])) < 2.4
        and abs(float(values["Dtrk2Eta"])) < 2.4
        and trk1_pt > 1.0
        and trk2_pt > 1.0
        and float(values["Dtrk1PtErr"]) / trk1_pt < 0.1
        and float(values["Dtrk2PtErr"]) / trk2_pt < 0.1
    )


def topology_pass(values: dict[str, object], cuts: dict[str, float]) -> bool:
    dsv_err = float(values["DsvpvDisErr"])
    dls3d = float(values["DsvpvDistance"]) / dsv_err if dsv_err > 0.0 else -999.0
    min_trk_pt = min(float(values["Dtrk1Pt"]), float(values["Dtrk2Pt"]))
    return (
        float(values["Dalpha"]) < cuts["alpha_max"]
        and dls3d > cuts["dls3d_min"]
        and float(values["Dchi2cl"]) > cuts["vprob_min"]
        and float(values["Ddtheta"]) < cuts["dtheta_max"]
        and min_trk_pt > cuts["min_trk_pt_min"]
    )


def event_filter_pass(skim, skim_names: set[str]) -> bool:
    if any(branch not in skim_names for branch in OPTIONAL_BASIC_FILTER_BRANCHES):
        return False
    return as_int(getattr(skim, "pprimaryVertexFilter"), 0) == 1 and as_int(
        getattr(skim, "pclusterCompatibilityFilter"), 0
    ) == 1


def zdc_state(hi, hi_names: set[str]) -> dict[str, object]:
    out: dict[str, object] = {
        "has_hi_zdc_scalars": all(branch in hi_names for branch in OPTIONAL_ZDC_BRANCHES),
        "hiZDCplus": math.nan,
        "hiZDCminus": math.nan,
        "hiZDC": math.nan,
    }
    if not out["has_hi_zdc_scalars"]:
        return out
    out["hiZDCplus"] = as_float(getattr(hi, "hiZDCplus"))
    out["hiZDCminus"] = as_float(getattr(hi, "hiZDCminus"))
    out["hiZDC"] = as_float(getattr(hi, "hiZDC"))
    return out


def first_present(candidates: list[str], names: set[str]) -> str:
    for candidate in candidates:
        if candidate in names:
            return candidate
    return ""


def hf_gap_config(hi_names: set[str]) -> dict[str, object]:
    plus_branch = first_present(HF_PLUS_EMAX_BRANCH_CANDIDATES, hi_names)
    minus_branch = first_present(HF_MINUS_EMAX_BRANCH_CANDIDATES, hi_names)
    direct_gapgamma = "gapgammaN" in hi_names
    direct_gapngamma = "gapNgamma" in hi_names
    has_plus = direct_gapgamma or bool(plus_branch)
    has_minus = direct_gapngamma or bool(minus_branch)
    return {
        "has_hf_gap": has_plus and has_minus,
        "plus_emax_branch": plus_branch,
        "minus_emax_branch": minus_branch,
        "has_direct_gapgammaN": direct_gapgamma,
        "has_direct_gapNgamma": direct_gapngamma,
    }


def hf_gap_state(hi, config: dict[str, object], photon_beam: str) -> dict[str, object]:
    out: dict[str, object] = {
        "has_hf_gap": bool(config.get("has_hf_gap")),
        "HFEMaxPlus": math.nan,
        "HFEMaxMinus": math.nan,
        "gapgammaN": False,
        "gapNgamma": False,
        "matched_beam_gap": False,
    }
    if not out["has_hf_gap"] or not hi:
        return out

    plus_branch = str(config.get("plus_emax_branch", ""))
    minus_branch = str(config.get("minus_emax_branch", ""))
    if bool(config.get("has_direct_gapgammaN")):
        out["gapgammaN"] = bool(as_int(getattr(hi, "gapgammaN"), 0))
    elif plus_branch:
        out["HFEMaxPlus"] = as_float(getattr(hi, plus_branch))
        out["gapgammaN"] = bool(out["HFEMaxPlus"] < HF_PLUS_GAP_THRESHOLD_GEV)

    if bool(config.get("has_direct_gapNgamma")):
        out["gapNgamma"] = bool(as_int(getattr(hi, "gapNgamma"), 0))
    elif minus_branch:
        out["HFEMaxMinus"] = as_float(getattr(hi, minus_branch))
        out["gapNgamma"] = bool(out["HFEMaxMinus"] < HF_MINUS_GAP_THRESHOLD_GEV)

    if photon_beam == "PhotonBeamA":
        out["matched_beam_gap"] = bool(out["gapgammaN"])
    elif photon_beam == "PhotonBeamB":
        out["matched_beam_gap"] = bool(out["gapNgamma"])
    else:
        out["matched_beam_gap"] = False
    return out


def leading_generated_signal(gen) -> tuple[int, float, float, str, bool, int, int, dict[str, int]]:
    gsize = max(0, as_int(getattr(gen, "Gsize"), 0))
    gpt = getattr(gen, "Gpt")
    gy = getattr(gen, "Gy")
    gis_signal = getattr(gen, "GisSignal")

    lead_index = -1
    lead_pt = -1.0
    lead_y = math.nan
    signal_count = 0
    signal_in_bins = 0
    signal_by_bin = zero_bins()
    for index in range(gsize):
        if array_int(gis_signal, index, 0) == 0:
            continue
        pt = array_float(gpt, index)
        y = array_float(gy, index)
        if not math.isfinite(pt) or not math.isfinite(y):
            continue
        signal_count += 1
        bin_id = kin_bin_name(pt, y)
        if bin_id:
            signal_in_bins += 1
            signal_by_bin[bin_id] += 1
        if pt > lead_pt:
            lead_index = index
            lead_pt = pt
            lead_y = y
    lead_bin = kin_bin_name(lead_pt, lead_y)
    return lead_index, lead_pt, lead_y, lead_bin, lead_index >= 0, signal_count, signal_in_bins, signal_by_bin


def process_one(row: dict[str, str]) -> dict[str, object]:
    start = time.time()
    result: dict[str, object] = {
        "source_id": row["source_id"],
        "promptness": row["promptness"],
        "photon_beam": row["photon_beam"],
        "global_file_index": int(row["global_file_index"]),
        "source_file_index": int(row["source_file_index"]),
        "root_url": row["root_url"],
        "status": "started",
        "open_status": "not_opened",
        "tree_status": "not_checked",
        "entry_counts": {},
        "entry_consistency_gate": "not_checked",
        "input_entries": 0,
        "events_with_signal_d0": 0,
        "events_with_leading_signal_d0_in_analysis_bins": 0,
        "generated_signal_d0_total": 0,
        "generated_signal_d0_in_analysis_bins": 0,
        "leading_signal_event_by_bin": zero_bins(),
        "generated_signal_d0_by_bin": zero_bins(),
        "primary_cluster_filter_event_by_bin": zero_bins(),
        "hf_gap_event_by_bin": zero_bins(),
        "primary_cluster_hf_gap_event_by_bin": zero_bins(),
        "candidate_total": 0,
        "signal_candidate_total": 0,
        "swapped_candidate_total": 0,
        "signal_candidate_mass_window_total": 0,
        "signal_candidate_track_quality_total": 0,
        "signal_candidate_contract_selected_total": 0,
        "signal_candidate_recommended_selected_total": 0,
        "signal_candidate_leading_match_total": 0,
        "signal_candidate_same_genbin_total": 0,
        "signal_candidate_by_reco_bin": zero_bins(),
        "signal_candidate_mass_window_by_reco_bin": zero_bins(),
        "signal_candidate_contract_selected_by_reco_bin": zero_bins(),
        "signal_candidate_recommended_selected_by_reco_bin": zero_bins(),
        "signal_candidate_by_matched_gen_bin": zero_bins(),
        "signal_candidate_mass_window_by_matched_gen_bin": zero_bins(),
        "signal_candidate_contract_selected_by_matched_gen_bin": zero_bins(),
        "signal_candidate_recommended_selected_by_matched_gen_bin": zero_bins(),
        "reco_truth_leading_match_event_by_bin": zero_bins(),
        "mass_window_leading_match_event_by_bin": zero_bins(),
        "contract_selected_leading_match_event_by_bin": zero_bins(),
        "recommended_selected_leading_match_event_by_bin": zero_bins(),
        "reco_truth_same_genbin_event_by_bin": zero_bins(),
        "mass_window_same_genbin_event_by_bin": zero_bins(),
        "track_quality_same_genbin_event_by_bin": zero_bins(),
        "contract_selected_same_genbin_event_by_bin": zero_bins(),
        "recommended_selected_same_genbin_event_by_bin": zero_bins(),
        "primary_cluster_reco_truth_leading_match_event_by_bin": zero_bins(),
        "primary_cluster_mass_window_leading_match_event_by_bin": zero_bins(),
        "primary_cluster_contract_selected_same_genbin_event_by_bin": zero_bins(),
        "primary_cluster_recommended_selected_same_genbin_event_by_bin": zero_bins(),
        "hf_gap_reco_truth_leading_match_event_by_bin": zero_bins(),
        "hf_gap_mass_window_leading_match_event_by_bin": zero_bins(),
        "hf_gap_contract_selected_leading_match_event_by_bin": zero_bins(),
        "hf_gap_recommended_selected_leading_match_event_by_bin": zero_bins(),
        "hf_gap_reco_truth_same_genbin_event_by_bin": zero_bins(),
        "hf_gap_mass_window_same_genbin_event_by_bin": zero_bins(),
        "hf_gap_track_quality_same_genbin_event_by_bin": zero_bins(),
        "hf_gap_contract_selected_same_genbin_event_by_bin": zero_bins(),
        "hf_gap_recommended_selected_same_genbin_event_by_bin": zero_bins(),
        "primary_cluster_hf_gap_reco_truth_leading_match_event_by_bin": zero_bins(),
        "primary_cluster_hf_gap_mass_window_leading_match_event_by_bin": zero_bins(),
        "primary_cluster_hf_gap_contract_selected_same_genbin_event_by_bin": zero_bins(),
        "primary_cluster_hf_gap_recommended_selected_same_genbin_event_by_bin": zero_bins(),
        "zdc_diagnostic_event_counts": {
            "hiZDCplus_ge_1100": 0,
            "hiZDCminus_ge_1000": 0,
            "either_side_xn_threshold": 0,
            "both_sides_xn_threshold": 0,
        },
        "hf_gap_diagnostic_event_counts": {
            "gapgammaN": 0,
            "gapNgamma": 0,
            "matched_beam_gap": 0,
            "both_hf_gaps": 0,
        },
        "hf_gap_branch_mapping": {},
        "dgen_code_counts": {},
        "missing_required_branches": [],
        "missing_optional_branches": [],
        "unsupported_stage_reasons": {
            "full_event_selected": "partial_only:pprimaryVertexFilter_and_pclusterCompatibilityFilter_available; nVtx_cscHalo_HF_gap_final_mapping_not_available",
        },
        "applied_stage_status": {
            "generated_denominator": "applied:Dfinder_ntGen_GisSignal",
            "reco_truth_match": "applied:Dfinder_ntDkpi_Dgen_eq_23333",
            "mass_window": "applied:1.70_le_Dmass_le_2.00",
            "primary_cluster_filter": "pending_branch_check",
            "d0_track_quality": "pending_branch_check",
            "d0_contract_topology_selected": "pending_branch_check",
            "d0_recommended_topology_selected": "pending_branch_check",
            "hf_gap_selected": "pending_branch_check",
        },
        "elapsed_seconds": 0.0,
        "error": "",
    }
    try:
        root_file = ROOT.TFile.Open(row["root_url"], "READ")
        if not root_file or root_file.IsZombie():
            result["open_status"] = "failed"
            result["status"] = "failed"
            return result
        result["open_status"] = "opened"

        gen = root_file.Get("Dfinder/ntGen")
        d0 = root_file.Get("Dfinder/ntDkpi")
        hi = root_file.Get("hiEvtAnalyzer/HiTree")
        skim = root_file.Get("skimanalysis/HltTree")
        trees = {
            "Dfinder/ntGen": gen,
            "Dfinder/ntDkpi": d0,
            "hiEvtAnalyzer/HiTree": hi,
            "skimanalysis/HltTree": skim,
        }
        names = {tree_name: branch_names(tree) for tree_name, tree in trees.items()}
        for tree_name, tree in trees.items():
            result["entry_counts"][tree_name] = int(tree.GetEntries()) if tree else -1
        if not gen or not d0:
            result["tree_status"] = "missing_required_tree"
            result["status"] = "failed"
            root_file.Close()
            return result
        result["tree_status"] = "required_trees_present"

        for branch in REQUIRED_GEN_BRANCHES:
            if branch not in names["Dfinder/ntGen"]:
                result["missing_required_branches"].append(f"Dfinder/ntGen:{branch}")
        for branch in REQUIRED_RECO_BRANCHES:
            if branch not in names["Dfinder/ntDkpi"]:
                result["missing_required_branches"].append(f"Dfinder/ntDkpi:{branch}")
        for branch in REQUIRED_D0_SELECTION_BRANCHES:
            if branch not in names["Dfinder/ntDkpi"]:
                result["missing_required_branches"].append(f"Dfinder/ntDkpi:{branch}")
        for branch in OPTIONAL_BASIC_FILTER_BRANCHES:
            if branch not in names["skimanalysis/HltTree"]:
                result["missing_optional_branches"].append(f"skimanalysis/HltTree:{branch}")
        for branch in OPTIONAL_ZDC_BRANCHES:
            if branch not in names["hiEvtAnalyzer/HiTree"]:
                result["missing_optional_branches"].append(f"hiEvtAnalyzer/HiTree:{branch}")
        for branch in OPTIONAL_CONVENIENCE_BRANCHES:
            if branch not in names["Dfinder/ntDkpi"]:
                result["missing_optional_branches"].append(f"Dfinder/ntDkpi:{branch}")

        if result["missing_required_branches"]:
            result["status"] = "failed"
            root_file.Close()
            return result

        entries = int(gen.GetEntries())
        if int(d0.GetEntries()) != entries:
            result["entry_consistency_gate"] = "failed_required_gen_d0_mismatch"
            result["status"] = "failed"
            root_file.Close()
            return result
        optional_counts = [
            int(tree.GetEntries())
            for tree in [hi, skim]
            if tree
        ]
        if optional_counts and any(count != entries for count in optional_counts):
            result["entry_consistency_gate"] = "optional_tree_entry_mismatch"
        else:
            result["entry_consistency_gate"] = "passed"
        result["input_entries"] = entries

        primary_cluster_available = all(branch in names["skimanalysis/HltTree"] for branch in OPTIONAL_BASIC_FILTER_BRANCHES)
        hf_config = hf_gap_config(names["hiEvtAnalyzer/HiTree"])
        result["applied_stage_status"]["primary_cluster_filter"] = (
            "applied:pprimaryVertexFilter_and_pclusterCompatibilityFilter"
            if primary_cluster_available
            else "not_available_missing_branches"
        )
        result["hf_gap_branch_mapping"] = hf_config
        if hf_config["has_hf_gap"]:
            plus_source = "gapgammaN" if hf_config["has_direct_gapgammaN"] else hf_config["plus_emax_branch"]
            minus_source = "gapNgamma" if hf_config["has_direct_gapNgamma"] else hf_config["minus_emax_branch"]
            result["applied_stage_status"]["hf_gap_selected"] = (
                f"applied:beam_matched_nominal_hf_gap_from_{plus_source}_and_{minus_source}"
            )
        else:
            result["applied_stage_status"]["hf_gap_selected"] = "not_available_missing_hf_gap_branches"
            result["unsupported_stage_reasons"]["hf_gap_selected"] = (
                "missing_HFEMaxPlus_or_hiHFPlus_pfle1_and_HFEMaxMinus_or_hiHFMinus_pfle1"
            )
        result["applied_stage_status"]["d0_track_quality"] = "applied:highPurity_eta_pt_ptErrOverPt"
        result["applied_stage_status"]["d0_contract_topology_selected"] = "applied:analysis_contract_rectangular_cuts"
        result["applied_stage_status"]["d0_recommended_topology_selected"] = (
            "applied:algorithmic_selection_cut_recommendations_20260621"
        )

        dgen_counts: Counter[str] = Counter()
        for entry in range(entries):
            gen.GetEntry(entry)
            d0.GetEntry(entry)
            if hi:
                hi.GetEntry(entry)
            if skim:
                skim.GetEntry(entry)

            (
                lead_index,
                _lead_pt,
                _lead_y,
                lead_bin,
                has_signal,
                signal_count,
                signal_in_bins,
                signal_by_bin,
            ) = leading_generated_signal(gen)
            result["generated_signal_d0_total"] = int(result["generated_signal_d0_total"]) + signal_count
            result["generated_signal_d0_in_analysis_bins"] = (
                int(result["generated_signal_d0_in_analysis_bins"]) + signal_in_bins
            )
            for bin_id, count in signal_by_bin.items():
                result["generated_signal_d0_by_bin"][bin_id] += count
            if has_signal:
                result["events_with_signal_d0"] = int(result["events_with_signal_d0"]) + 1
            if lead_bin:
                result["events_with_leading_signal_d0_in_analysis_bins"] = (
                    int(result["events_with_leading_signal_d0_in_analysis_bins"]) + 1
                )
                result["leading_signal_event_by_bin"][lead_bin] += 1

            primary_cluster = primary_cluster_available and event_filter_pass(skim, names["skimanalysis/HltTree"])
            hf_gap = hf_gap_state(hi, hf_config, row["photon_beam"])
            if lead_bin and primary_cluster:
                result["primary_cluster_filter_event_by_bin"][lead_bin] += 1
            if hf_gap["has_hf_gap"]:
                if hf_gap["gapgammaN"]:
                    result["hf_gap_diagnostic_event_counts"]["gapgammaN"] += 1
                if hf_gap["gapNgamma"]:
                    result["hf_gap_diagnostic_event_counts"]["gapNgamma"] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_diagnostic_event_counts"]["matched_beam_gap"] += 1
                if hf_gap["gapgammaN"] and hf_gap["gapNgamma"]:
                    result["hf_gap_diagnostic_event_counts"]["both_hf_gaps"] += 1
                if lead_bin and hf_gap["matched_beam_gap"]:
                    result["hf_gap_event_by_bin"][lead_bin] += 1
                    if primary_cluster:
                        result["primary_cluster_hf_gap_event_by_bin"][lead_bin] += 1

            if hi:
                zdc = zdc_state(hi, names["hiEvtAnalyzer/HiTree"])
                if zdc["has_hi_zdc_scalars"]:
                    plus_xn = bool(as_float(zdc["hiZDCplus"]) >= 1100.0)
                    minus_xn = bool(as_float(zdc["hiZDCminus"]) >= 1000.0)
                    if plus_xn:
                        result["zdc_diagnostic_event_counts"]["hiZDCplus_ge_1100"] += 1
                    if minus_xn:
                        result["zdc_diagnostic_event_counts"]["hiZDCminus_ge_1000"] += 1
                    if plus_xn or minus_xn:
                        result["zdc_diagnostic_event_counts"]["either_side_xn_threshold"] += 1
                    if plus_xn and minus_xn:
                        result["zdc_diagnostic_event_counts"]["both_sides_xn_threshold"] += 1

            dsize = max(0, as_int(getattr(d0, "Dsize"), 0))
            result["candidate_total"] = int(result["candidate_total"]) + dsize
            dpt = getattr(d0, "Dpt")
            dy = getattr(d0, "Dy")
            dmass = getattr(d0, "Dmass")
            dgen = getattr(d0, "Dgen")
            dgen_index = getattr(d0, "DgenIndex")
            dgenpt = getattr(d0, "Dgenpt")
            dgeny = getattr(d0, "Dgeny")
            selection_arrays = {
                branch: getattr(d0, branch)
                for branch in REQUIRED_D0_SELECTION_BRANCHES
            }

            event_has_leading_match = False
            event_has_mass_leading_match = False
            event_has_contract_selected_leading_match = False
            event_has_recommended_selected_leading_match = False
            event_has_same_genbin = False
            event_has_mass_same_genbin = False
            event_has_track_quality_same_genbin = False
            event_has_contract_selected_same_genbin = False
            event_has_recommended_selected_same_genbin = False
            for index in range(dsize):
                code = array_int(dgen, index, 0)
                dgen_counts[str(code)] += 1
                if code == SWAPPED_DGEN_CODE:
                    result["swapped_candidate_total"] = int(result["swapped_candidate_total"]) + 1
                if code != SIGNAL_DGEN_CODE:
                    continue

                result["signal_candidate_total"] = int(result["signal_candidate_total"]) + 1
                reco_bin = kin_bin_name(array_float(dpt, index), array_float(dy, index))
                matched_gen_bin = kin_bin_name(array_float(dgenpt, index), array_float(dgeny, index))
                in_mass = MASS_LOW <= array_float(dmass, index) <= MASS_HIGH
                values: dict[str, object] = {
                    "Dpt": array_float(dpt, index),
                    "Dy": array_float(dy, index),
                    "Dmass": array_float(dmass, index),
                }
                for branch, source_array in selection_arrays.items():
                    if branch in ["Dtrk1highPurity", "Dtrk2highPurity"]:
                        values[branch] = array_int(source_array, index, 0)
                    else:
                        values[branch] = array_float(source_array, index)
                pass_track_quality = track_quality_pass(values)
                pass_contract = bool(reco_bin and topology_pass(values, CONTRACT_CUTS[reco_bin]))
                pass_recommended = bool(reco_bin and topology_pass(values, RECOMMENDED_CUTS[reco_bin]))
                contract_selected = in_mass and pass_track_quality and pass_contract
                recommended_selected = in_mass and pass_track_quality and pass_recommended
                leading_match = lead_index >= 0 and array_int(dgen_index, index, -999999) == lead_index
                same_genbin = bool(lead_bin and matched_gen_bin == lead_bin)

                if reco_bin:
                    result["signal_candidate_by_reco_bin"][reco_bin] += 1
                    if in_mass:
                        result["signal_candidate_mass_window_by_reco_bin"][reco_bin] += 1
                    if contract_selected:
                        result["signal_candidate_contract_selected_by_reco_bin"][reco_bin] += 1
                    if recommended_selected:
                        result["signal_candidate_recommended_selected_by_reco_bin"][reco_bin] += 1
                if matched_gen_bin:
                    result["signal_candidate_by_matched_gen_bin"][matched_gen_bin] += 1
                    if in_mass:
                        result["signal_candidate_mass_window_by_matched_gen_bin"][matched_gen_bin] += 1
                    if contract_selected:
                        result["signal_candidate_contract_selected_by_matched_gen_bin"][matched_gen_bin] += 1
                    if recommended_selected:
                        result["signal_candidate_recommended_selected_by_matched_gen_bin"][matched_gen_bin] += 1
                if in_mass:
                    result["signal_candidate_mass_window_total"] = int(result["signal_candidate_mass_window_total"]) + 1
                if pass_track_quality:
                    result["signal_candidate_track_quality_total"] = int(result["signal_candidate_track_quality_total"]) + 1
                if contract_selected:
                    result["signal_candidate_contract_selected_total"] = (
                        int(result["signal_candidate_contract_selected_total"]) + 1
                    )
                if recommended_selected:
                    result["signal_candidate_recommended_selected_total"] = (
                        int(result["signal_candidate_recommended_selected_total"]) + 1
                    )
                if leading_match:
                    result["signal_candidate_leading_match_total"] = int(result["signal_candidate_leading_match_total"]) + 1
                    event_has_leading_match = True
                    if in_mass:
                        event_has_mass_leading_match = True
                    if contract_selected:
                        event_has_contract_selected_leading_match = True
                    if recommended_selected:
                        event_has_recommended_selected_leading_match = True
                if same_genbin:
                    result["signal_candidate_same_genbin_total"] = int(result["signal_candidate_same_genbin_total"]) + 1
                    event_has_same_genbin = True
                    if in_mass:
                        event_has_mass_same_genbin = True
                    if pass_track_quality:
                        event_has_track_quality_same_genbin = True
                    if contract_selected:
                        event_has_contract_selected_same_genbin = True
                    if recommended_selected:
                        event_has_recommended_selected_same_genbin = True

            if lead_bin and event_has_leading_match:
                result["reco_truth_leading_match_event_by_bin"][lead_bin] += 1
                if primary_cluster:
                    result["primary_cluster_reco_truth_leading_match_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_reco_truth_leading_match_event_by_bin"][lead_bin] += 1
                    if primary_cluster:
                        result["primary_cluster_hf_gap_reco_truth_leading_match_event_by_bin"][lead_bin] += 1
            if lead_bin and event_has_mass_leading_match:
                result["mass_window_leading_match_event_by_bin"][lead_bin] += 1
                if primary_cluster:
                    result["primary_cluster_mass_window_leading_match_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_mass_window_leading_match_event_by_bin"][lead_bin] += 1
                    if primary_cluster:
                        result["primary_cluster_hf_gap_mass_window_leading_match_event_by_bin"][lead_bin] += 1
            if lead_bin and event_has_contract_selected_leading_match:
                result["contract_selected_leading_match_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_contract_selected_leading_match_event_by_bin"][lead_bin] += 1
            if lead_bin and event_has_recommended_selected_leading_match:
                result["recommended_selected_leading_match_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_recommended_selected_leading_match_event_by_bin"][lead_bin] += 1
            if lead_bin and event_has_same_genbin:
                result["reco_truth_same_genbin_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_reco_truth_same_genbin_event_by_bin"][lead_bin] += 1
            if lead_bin and event_has_mass_same_genbin:
                result["mass_window_same_genbin_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_mass_window_same_genbin_event_by_bin"][lead_bin] += 1
            if lead_bin and event_has_track_quality_same_genbin:
                result["track_quality_same_genbin_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_track_quality_same_genbin_event_by_bin"][lead_bin] += 1
            if lead_bin and event_has_contract_selected_same_genbin:
                result["contract_selected_same_genbin_event_by_bin"][lead_bin] += 1
                if primary_cluster:
                    result["primary_cluster_contract_selected_same_genbin_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_contract_selected_same_genbin_event_by_bin"][lead_bin] += 1
                    if primary_cluster:
                        result["primary_cluster_hf_gap_contract_selected_same_genbin_event_by_bin"][lead_bin] += 1
            if lead_bin and event_has_recommended_selected_same_genbin:
                result["recommended_selected_same_genbin_event_by_bin"][lead_bin] += 1
                if primary_cluster:
                    result["primary_cluster_recommended_selected_same_genbin_event_by_bin"][lead_bin] += 1
                if hf_gap["matched_beam_gap"]:
                    result["hf_gap_recommended_selected_same_genbin_event_by_bin"][lead_bin] += 1
                    if primary_cluster:
                        result["primary_cluster_hf_gap_recommended_selected_same_genbin_event_by_bin"][lead_bin] += 1

        result["dgen_code_counts"] = dict(sorted(dgen_counts.items(), key=lambda item: (-item[1], item[0])))
        result["status"] = "succeeded"
        root_file.Close()
    except Exception as exc:
        result["status"] = "failed"
        result["error"] = repr(exc)
        traceback.print_exc(file=sys.stderr)
    finally:
        result["elapsed_seconds"] = round(time.time() - start, 3)
    return result


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-csv", type=Path, required=True)
    parser.add_argument("--result-jsonl", type=Path, required=True)
    parser.add_argument("--max-files", type=int, default=0)
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()

    if args.skip_existing and args.result_jsonl.exists() and args.result_jsonl.stat().st_size > 0:
        print(f"skipping existing {args.result_jsonl}")
        return 0

    rows = read_csv(args.chunk_csv)
    if args.max_files > 0:
        rows = rows[: args.max_files]

    args.result_jsonl.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = args.result_jsonl.with_suffix(args.result_jsonl.suffix + f".tmp.{os.getpid()}")
    status = 0
    with tmp_path.open("w") as handle:
        for row in rows:
            result = process_one(row)
            handle.write(json.dumps(result, sort_keys=True) + "\n")
            handle.flush()
            print(json.dumps(result, sort_keys=True), flush=True)
            if result.get("status") != "succeeded":
                status = 1
    os.replace(tmp_path, args.result_jsonl)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
