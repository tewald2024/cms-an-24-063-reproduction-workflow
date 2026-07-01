#!/usr/bin/env python3
"""Write a bounded derived output skim from one Vanderbilt source forest.

This is an output-writing pilot, not accepted canonical production.  It proves
that a source ReForest file can be converted into an event-preserving output
tree with derived D0 selection flags and machine-checkable validation sidecars.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
import argparse
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-20_output_pilot"
LOG_DIR = RUN_DIR / "logs"
SIDECAR_DIR = RUN_DIR / "sidecars"
OUTPUT_DIR = RUN_DIR / "outputs"

ACCESS_DIR = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "parallel_agents"
    / "vanderbilt_source_reforest_access_20260619"
)
SOURCE_MANIFEST = ACCESS_DIR / "vanderbilt_reforest_20260212_root_file_manifest_20260619.sorted.tsv"
RECOMMENDATION_CSV = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "algorithmic_selection_cut_recommendations.csv"
)

ROOT_SERVER = "xrootd-vanderbilt.sites.opensciencegrid.org"
REMOTE_HOST = "tewaldjr@lxplus930.cern.ch"
REMOTE_DIR = "/tmp/codex_vanderbilt_source_output_skim_pilot_20260620"
PILOT_HIFORWARD = "HIForward0"
PILOT_FILE_INDEX = 0

REMOTE_STDOUT_LOG = LOG_DIR / "vanderbilt_source_output_skim_pilot_remote_stdout.log"
REMOTE_STDERR_LOG = LOG_DIR / "vanderbilt_source_output_skim_pilot_remote_stderr.log"
SUMMARY_JSON = SIDECAR_DIR / "vanderbilt_source_output_skim_pilot_summary.json"
FILE_SUMMARY_CSV = SIDECAR_DIR / "vanderbilt_source_output_skim_pilot_file_summary.csv"

KIN_BINS = [
    {"name": "pt2_5_absy0_1", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt5_8_absy0_1", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt8_12_absy0_1", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 0.0, "abs_y_high": 1.0},
    {"name": "pt2_5_absy1_2", "pt_low": 2.0, "pt_high": 5.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt5_8_absy1_2", "pt_low": 5.0, "pt_high": 8.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
    {"name": "pt8_12_absy1_2", "pt_low": 8.0, "pt_high": 12.0, "abs_y_low": 1.0, "abs_y_high": 2.0},
]

CONTRACT_CUTS = {
    "pt2_5_absy0_1": {"alpha_max": 0.4, "dls3d_min": 2.5, "vprob_min": 0.1, "dtheta_max": 0.5, "min_trk_pt_min": 1.0},
    "pt5_8_absy0_1": {"alpha_max": 0.35, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt8_12_absy0_1": {"alpha_max": 0.4, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt2_5_absy1_2": {"alpha_max": 0.2, "dls3d_min": 2.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt5_8_absy1_2": {"alpha_max": 0.25, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
    "pt8_12_absy1_2": {"alpha_max": 0.25, "dls3d_min": 3.5, "vprob_min": 0.1, "dtheta_max": 0.3, "min_trk_pt_min": 1.0},
}

HLT_PATHS = [
    "HLT_HIUPC_ZDC1nOR_SinglePixelTrackLowPt_MaxPixelCluster400_v8",
    "HLT_HIUPC_ZDC1nOR_MinPixelCluster400_MaxPixelCluster10000_v8",
    "HLT_HIUPC_SingleJet8_ZDC1nXOR_MaxPixelCluster50000_v2",
    "HLT_HIUPC_SingleJet8_ZDC1nAsymXOR_MaxPixelCluster50000_v1",
]

L1_BRANCHES = [
    "L1_ZDCP22",
    "L1_ZDCM22",
    "L1_ZDCP28",
    "L1_ZDCM28",
    "L1_ZDC1n_OR_BptxAND",
    "L1_ZDC1n_XOR_MinimumBiasHF1_AND_BptxAND",
    "L1_ZDC1n_AsymXOR_MinimumBiasHF1_AND_BptxAND",
]

D0_FLOAT_BRANCHES = [
    "Dmass",
    "Dpt",
    "Dy",
    "Dtrk1Pt",
    "Dtrk1Eta",
    "Dtrk1PtErr",
    "Dtrk2Pt",
    "Dtrk2Eta",
    "Dtrk2PtErr",
    "Dchi2cl",
    "DsvpvDistance",
    "DsvpvDisErr",
    "Dalpha",
    "Ddtheta",
]

D0_INT_BRANCHES = [
    "Dtrk1highPurity",
    "Dtrk2highPurity",
]


REMOTE = r"""
import hashlib
import json
import math
import os
import sys
import traceback
from array import array

import ROOT

payload = json.loads(r'''PAYLOAD_PLACEHOLDER''')

ROOT.gROOT.SetBatch(True)

def branch_names(tree):
    if not tree:
        return set()
    out = set()
    branches = tree.GetListOfBranches()
    for i in range(branches.GetEntries()):
        out.add(branches.At(i).GetName())
    return out

def as_int(value, default=0):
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

def as_float(value, default=-999.0):
    try:
        val = float(value)
    except Exception:
        try:
            val = float(value.item())
        except Exception:
            return default
    if not math.isfinite(val):
        return default
    return val

def get_int(tree, names, name, default=-1):
    if not tree or name not in names:
        return default
    try:
        return as_int(getattr(tree, name), default)
    except Exception:
        return default

def get_float(tree, names, name, default=-999.0):
    if not tree or name not in names:
        return default
    try:
        return as_float(getattr(tree, name), default)
    except Exception:
        return default

def array_len(value):
    try:
        return len(value)
    except Exception:
        try:
            return value.size()
        except Exception:
            return 0

def array_float(value, index, default=-999.0):
    if value is None:
        return default
    try:
        if index >= array_len(value):
            return default
        return as_float(value[index], default)
    except Exception:
        return default

def array_int(value, index, default=0):
    if value is None:
        return default
    try:
        if index >= array_len(value):
            return default
        return as_int(value[index], default)
    except Exception:
        return default

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def event_id(tree, names, run_name, lumi_name, event_name):
    if not tree or run_name not in names or lumi_name not in names or event_name not in names:
        return None
    return (
        get_int(tree, names, run_name, -1),
        get_int(tree, names, lumi_name, -1),
        get_int(tree, names, event_name, -1),
    )

def kin_bin_index(pt, dy):
    abs_y = abs(dy)
    for idx, kin in enumerate(payload["kin_bins"]):
        if kin["pt_low"] <= pt < kin["pt_high"] and kin["abs_y_low"] <= abs_y < kin["abs_y_high"]:
            return idx
    return -1

def topology_pass(values, cuts):
    dsv_err = values["DsvpvDisErr"]
    dls3d = values["DsvpvDistance"] / dsv_err if dsv_err > 0.0 else -999.0
    min_trk_pt = values["Dtrk1Pt"] if values["Dtrk1Pt"] < values["Dtrk2Pt"] else values["Dtrk2Pt"]
    return (
        values["Dalpha"] < cuts["alpha_max"]
        and dls3d > cuts["dls3d_min"]
        and values["Dchi2cl"] > cuts["vprob_min"]
        and values["Ddtheta"] < cuts["dtheta_max"]
        and min_trk_pt > cuts["min_trk_pt_min"]
    )

def track_quality_pass(values):
    return (
        values["Dtrk1highPurity"] == 1
        and values["Dtrk2highPurity"] == 1
        and abs(values["Dtrk1Eta"]) < 2.4
        and abs(values["Dtrk2Eta"]) < 2.4
        and values["Dtrk1Pt"] > 1.0
        and values["Dtrk2Pt"] > 1.0
        and values["Dtrk1Pt"] > 0.0
        and values["Dtrk2Pt"] > 0.0
        and values["Dtrk1PtErr"] / values["Dtrk1Pt"] < 0.1
        and values["Dtrk2PtErr"] / values["Dtrk2Pt"] < 0.1
    )

def clear_vectors(vectors):
    for vec in vectors.values():
        vec.clear()

def push(vec, value):
    vec.push_back(value)

def make_branch(tree, name, holder, leaf=None):
    if leaf is None:
        tree.Branch(name, holder)
    else:
        tree.Branch(name, holder, "%s/%s" % (name, leaf))

def validate_output(path, expected_entries, expected_candidates):
    check = {
        "output_open_status": "not_opened",
        "output_tree_entries": -1,
        "output_candidate_sum": -1,
        "output_vector_size_mismatches": 0,
        "output_entry_gate": "not_checked",
        "output_candidate_gate": "not_checked",
        "output_vector_size_gate": "not_checked",
    }
    root_file = ROOT.TFile.Open(path)
    if not root_file or root_file.IsZombie():
        check["output_open_status"] = "open_failed"
        return check
    tree = root_file.Get("Tree")
    if not tree:
        check["output_open_status"] = "missing_tree"
        root_file.Close()
        return check
    check["output_open_status"] = "opened"
    entries = int(tree.GetEntries())
    check["output_tree_entries"] = entries
    total = 0
    mismatches = 0
    for entry in range(entries):
        tree.GetEntry(entry)
        dsize = as_int(tree.DsizeInput, 0)
        try:
            vsize = len(tree.Dmass)
        except Exception:
            vsize = tree.Dmass.size()
        total += vsize
        if vsize != dsize:
            mismatches += 1
    root_file.Close()
    check["output_candidate_sum"] = total
    check["output_vector_size_mismatches"] = mismatches
    check["output_entry_gate"] = "passed" if entries == expected_entries else "failed"
    check["output_candidate_gate"] = "passed" if total == expected_candidates else "failed"
    check["output_vector_size_gate"] = "passed" if mismatches == 0 else "failed"
    return check

def write_one():
    row = payload["row"]
    os.makedirs(payload["remote_dir"], exist_ok=True)
    output_path = os.path.join(payload["remote_dir"], payload["output_name"])
    result = {
        "hi_forward": row["hi_forward"],
        "source_file": row["source_file"],
        "xrootd_url": row["xrootd_url"],
        "remote_output_path": output_path,
        "remote_output_bytes": 0,
        "remote_output_sha256": "",
        "open_status": "not_opened",
        "entry_counts": {},
        "entry_consistency_gate": "not_checked",
        "event_identity_gate": "not_checked",
        "event_identity_mismatches": 0,
        "input_entries": 0,
        "input_candidate_sum": 0,
        "mass_window_candidate_sum": 0,
        "derived_track_quality_sum": 0,
        "derived_contract_pass_sum": 0,
        "derived_recommended_pass_sum": 0,
        "contract_pass_by_bin": {},
        "recommended_pass_by_bin": {},
        "missing_required_branches": [],
        "missing_optional_branches": [],
        "first_event": [],
        "last_event": [],
        "error": "",
    }
    try:
        source = ROOT.TFile.Open(row["xrootd_url"])
        if not source or source.IsZombie():
            result["open_status"] = "open_failed"
            return result
        result["open_status"] = "opened"

        hi = source.Get("hiEvtAnalyzer/HiTree")
        hlt = source.Get("hltanalysis/HltTree")
        skim = source.Get("skimanalysis/HltTree")
        track = source.Get("PbPbTracks/trackTree")
        d0 = source.Get("Dfinder/ntDkpi")
        trees = {
            "hiEvtAnalyzer/HiTree": hi,
            "hltanalysis/HltTree": hlt,
            "skimanalysis/HltTree": skim,
            "PbPbTracks/trackTree": track,
            "Dfinder/ntDkpi": d0,
        }
        names = {key: branch_names(tree) for key, tree in trees.items()}
        for key, tree in trees.items():
            result["entry_counts"][key] = int(tree.GetEntries()) if tree else -1
        counts = [count for count in result["entry_counts"].values() if count >= 0]
        if len(counts) != 5:
            result["entry_consistency_gate"] = "missing_required_tree"
            return result
        if len(set(counts)) != 1:
            result["entry_consistency_gate"] = "failed"
            return result
        result["entry_consistency_gate"] = "passed"
        nentries = counts[0]
        result["input_entries"] = nentries

        required_d0 = ["Dsize"] + payload["d0_float_branches"] + payload["d0_int_branches"]
        for branch in required_d0:
            if branch not in names["Dfinder/ntDkpi"]:
                result["missing_required_branches"].append("Dfinder/ntDkpi:%s" % branch)
        if result["missing_required_branches"]:
            return result

        optional_event = [
            "hiZDCplus",
            "hiZDCminus",
            "hiZDC",
            "hiHFPlus_pf",
            "hiHFMinus_pf",
            "hiHFEPlus_pf",
            "hiHFEMinus_pf",
            "hiHFPlus_pfem",
            "hiHFMinus_pfem",
        ]
        for branch in optional_event:
            if branch not in names["hiEvtAnalyzer/HiTree"]:
                result["missing_optional_branches"].append("hiEvtAnalyzer/HiTree:%s" % branch)
        for branch in ["pprimaryVertexFilter", "pclusterCompatibilityFilter", "pBeamScrapingFilter"]:
            if branch not in names["skimanalysis/HltTree"]:
                result["missing_optional_branches"].append("skimanalysis/HltTree:%s" % branch)

        out_file = ROOT.TFile(output_path, "RECREATE")
        out_tree = ROOT.TTree("Tree", "Event-preserving Vanderbilt source output skim pilot")

        scalars_i = {}
        scalars_l = {}
        scalars_f = {}
        vectors_f = {}
        vectors_i = {}

        for name in [
            "Run",
            "Lumi",
            "SourceEntry",
            "SourceFileIndex",
            "DsizeInput",
            "nTrk",
            "pprimaryVertexFilter",
            "pclusterCompatibilityFilter",
            "pBeamScrapingFilter",
        ]:
            scalars_i[name] = array("i", [0])
            make_branch(out_tree, name, scalars_i[name], "I")
        scalars_l["Event"] = array("q", [0])
        make_branch(out_tree, "Event", scalars_l["Event"], "L")
        for name in optional_event:
            scalars_f[name] = array("f", [0.0])
            make_branch(out_tree, name, scalars_f[name], "F")

        trigger_scalar_names = []
        for path in payload["hlt_paths"]:
            trigger_scalar_names.extend([path, path + "_PrescaleNumerator", path + "_PrescaleDenominator"])
        for branch in payload["l1_branches"]:
            trigger_scalar_names.extend([branch, branch + "_Prescl"])
        for name in trigger_scalar_names:
            scalars_i[name] = array("i", [0])
            make_branch(out_tree, name, scalars_i[name], "I")

        for name in payload["d0_float_branches"]:
            vectors_f[name] = ROOT.std.vector("float")()
            make_branch(out_tree, name, vectors_f[name])
        for name in payload["d0_int_branches"]:
            vectors_i[name] = ROOT.std.vector("int")()
            make_branch(out_tree, name, vectors_i[name])
        for name in [
            "DanalysisBin",
            "DmassWindow1p70To2p00",
            "DpassTrackQualityDerived",
            "DpassTopologyContractDerived",
            "DpassTopologyRecommendedDerived",
            "DpassCutContractDerived",
            "DpassCutRecommendedDerived",
        ]:
            vectors_i[name] = ROOT.std.vector("int")()
            make_branch(out_tree, name, vectors_i[name])

        contract_by_name = payload["contract_cuts"]
        recommended_by_name = payload["recommended_cuts"]
        kin_name_by_index = [kin["name"] for kin in payload["kin_bins"]]
        result["contract_pass_by_bin"] = {name: 0 for name in kin_name_by_index}
        result["recommended_pass_by_bin"] = {name: 0 for name in kin_name_by_index}

        for entry in range(nentries):
            hi.GetEntry(entry)
            hlt.GetEntry(entry)
            skim.GetEntry(entry)
            track.GetEntry(entry)
            d0.GetEntry(entry)

            ids = [
                event_id(hi, names["hiEvtAnalyzer/HiTree"], "run", "lumi", "evt"),
                event_id(hlt, names["hltanalysis/HltTree"], "Run", "LumiBlock", "Event"),
                event_id(track, names["PbPbTracks/trackTree"], "nRun", "nLumi", "nEv"),
                event_id(d0, names["Dfinder/ntDkpi"], "RunNo", "LumiNo", "EvtNo"),
            ]
            if None in ids or len(set(ids)) != 1:
                result["event_identity_mismatches"] += 1
            if entry == 0 and ids[0] is not None:
                result["first_event"] = list(ids[0])
            if ids[0] is not None:
                result["last_event"] = list(ids[0])

            scalars_i["Run"][0] = get_int(hi, names["hiEvtAnalyzer/HiTree"], "run", -1)
            scalars_i["Lumi"][0] = get_int(hi, names["hiEvtAnalyzer/HiTree"], "lumi", -1)
            scalars_l["Event"][0] = get_int(hi, names["hiEvtAnalyzer/HiTree"], "evt", -1)
            scalars_i["SourceEntry"][0] = entry
            scalars_i["SourceFileIndex"][0] = row["source_file_index"]
            scalars_i["nTrk"][0] = get_int(track, names["PbPbTracks/trackTree"], "nTrk", -1)
            for name in optional_event:
                scalars_f[name][0] = get_float(hi, names["hiEvtAnalyzer/HiTree"], name, -999.0)
            scalars_i["pprimaryVertexFilter"][0] = get_int(skim, names["skimanalysis/HltTree"], "pprimaryVertexFilter", -1)
            scalars_i["pclusterCompatibilityFilter"][0] = get_int(skim, names["skimanalysis/HltTree"], "pclusterCompatibilityFilter", -1)
            scalars_i["pBeamScrapingFilter"][0] = get_int(skim, names["skimanalysis/HltTree"], "pBeamScrapingFilter", -1)
            for name in trigger_scalar_names:
                scalars_i[name][0] = get_int(hlt, names["hltanalysis/HltTree"], name, -1)

            clear_vectors(vectors_f)
            clear_vectors(vectors_i)
            dsize = max(0, get_int(d0, names["Dfinder/ntDkpi"], "Dsize", 0))
            scalars_i["DsizeInput"][0] = dsize
            result["input_candidate_sum"] += dsize
            source_arrays_f = {name: getattr(d0, name) for name in payload["d0_float_branches"]}
            source_arrays_i = {name: getattr(d0, name) for name in payload["d0_int_branches"]}

            for idx in range(dsize):
                values = {}
                for name in payload["d0_float_branches"]:
                    values[name] = array_float(source_arrays_f[name], idx)
                    push(vectors_f[name], values[name])
                for name in payload["d0_int_branches"]:
                    values[name] = 1 if array_int(source_arrays_i[name], idx) else 0
                    push(vectors_i[name], values[name])

                bin_index = kin_bin_index(values["Dpt"], values["Dy"])
                mass_window = 1 if 1.70 <= values["Dmass"] <= 2.00 else 0
                if mass_window:
                    result["mass_window_candidate_sum"] += 1
                pass_track = 1 if track_quality_pass(values) else 0
                pass_topology_contract = 0
                pass_topology_recommended = 0
                pass_contract = 0
                pass_recommended = 0
                if bin_index >= 0:
                    kin_name = kin_name_by_index[bin_index]
                    if topology_pass(values, contract_by_name[kin_name]):
                        pass_topology_contract = 1
                    if topology_pass(values, recommended_by_name[kin_name]):
                        pass_topology_recommended = 1
                    pass_contract = 1 if pass_track and pass_topology_contract else 0
                    pass_recommended = 1 if pass_track and pass_topology_recommended else 0
                    result["contract_pass_by_bin"][kin_name] += pass_contract
                    result["recommended_pass_by_bin"][kin_name] += pass_recommended
                result["derived_track_quality_sum"] += pass_track
                result["derived_contract_pass_sum"] += pass_contract
                result["derived_recommended_pass_sum"] += pass_recommended
                push(vectors_i["DanalysisBin"], bin_index)
                push(vectors_i["DmassWindow1p70To2p00"], mass_window)
                push(vectors_i["DpassTrackQualityDerived"], pass_track)
                push(vectors_i["DpassTopologyContractDerived"], pass_topology_contract)
                push(vectors_i["DpassTopologyRecommendedDerived"], pass_topology_recommended)
                push(vectors_i["DpassCutContractDerived"], pass_contract)
                push(vectors_i["DpassCutRecommendedDerived"], pass_recommended)

            out_tree.Fill()

        result["event_identity_gate"] = "passed" if result["event_identity_mismatches"] == 0 else "failed"
        out_file.Write()
        out_file.Close()
        source.Close()

        result.update(validate_output(output_path, nentries, result["input_candidate_sum"]))
        result["remote_output_bytes"] = os.path.getsize(output_path)
        result["remote_output_sha256"] = sha256(output_path)
        return result
    except Exception as exc:
        result["error"] = str(exc)
        traceback.print_exc(file=sys.stderr)
        return result

result = write_one()
print("JSON_RESULT_START")
print(json.dumps(result, indent=2, sort_keys=True))
print("JSON_RESULT_END")
"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def parse_cut_values(text: str) -> dict[str, float]:
    values = {}
    patterns = {
        "alpha_max": r"alpha<([0-9.]+)",
        "dls3d_min": r"dls3d>([0-9.]+)",
        "vprob_min": r"vprob>([0-9.]+)",
        "dtheta_max": r"dtheta<([0-9.]+)",
        "min_trk_pt_min": r"min_trk_pt>([0-9.]+)",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, text)
        if not match:
            raise RuntimeError(f"Could not parse {key} from cut string: {text}")
        values[key] = float(match.group(1))
    return values


def read_recommended_cuts() -> dict[str, dict[str, float]]:
    cuts = dict(CONTRACT_CUTS)
    with RECOMMENDATION_CSV.open(newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("component") != "d0_topology":
                continue
            scope = row["scope"]
            if scope not in cuts:
                continue
            cuts[scope] = parse_cut_values(row["recommended_value"])
    return cuts


def configure_run_paths(run_dir: Path) -> None:
    global RUN_DIR, LOG_DIR, SIDECAR_DIR, OUTPUT_DIR
    global REMOTE_STDOUT_LOG, REMOTE_STDERR_LOG, SUMMARY_JSON, FILE_SUMMARY_CSV

    RUN_DIR = run_dir if run_dir.is_absolute() else WORKDIR / run_dir
    LOG_DIR = RUN_DIR / "logs"
    SIDECAR_DIR = RUN_DIR / "sidecars"
    OUTPUT_DIR = RUN_DIR / "outputs"
    REMOTE_STDOUT_LOG = LOG_DIR / "vanderbilt_source_output_skim_pilot_remote_stdout.log"
    REMOTE_STDERR_LOG = LOG_DIR / "vanderbilt_source_output_skim_pilot_remote_stderr.log"
    SUMMARY_JSON = SIDECAR_DIR / "vanderbilt_source_output_skim_pilot_summary.json"
    FILE_SUMMARY_CSV = SIDECAR_DIR / "vanderbilt_source_output_skim_pilot_file_summary.csv"


def read_pilot_row(hi_forward: str, file_index: int) -> dict[str, object]:
    matches = []
    with SOURCE_MANIFEST.open(newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        for row in reader:
            if len(row) < 4 or row[0] != hi_forward:
                continue
            matches.append(row)
    if len(matches) <= file_index:
        raise RuntimeError(f"Could not find {hi_forward} pilot file index {file_index}")
    hi_forward, source_dir, leaf_dir, source_file = matches[file_index][:4]
    return {
        "hi_forward": hi_forward,
        "source_dir": source_dir,
        "leaf_dir": leaf_dir,
        "source_file": source_file,
        "source_file_index": int(hi_forward.replace("HIForward", "")),
        "manifest_file_index_within_hi_forward": file_index,
        "xrootd_url": f"root://{ROOT_SERVER}//{source_file.lstrip('/')}",
    }


def run_remote(payload: dict[str, object]) -> dict[str, object]:
    remote = REMOTE.replace("PAYLOAD_PLACEHOLDER", json.dumps(payload, sort_keys=True))
    proc = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=20",
            REMOTE_HOST,
            "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; python3 -",
        ],
        input=remote,
        text=True,
        capture_output=True,
        timeout=1800,
        cwd=str(WORKDIR),
    )
    REMOTE_STDOUT_LOG.write_text(proc.stdout)
    REMOTE_STDERR_LOG.write_text(proc.stderr)
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError((proc.stdout[-3000:] + proc.stderr[-3000:]).strip())
    result = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    result["remote_returncode"] = proc.returncode
    result["remote_stderr_tail"] = proc.stderr.strip().splitlines()[-20:]
    if proc.returncode != 0:
        raise RuntimeError(json.dumps(result, indent=2, sort_keys=True))
    return result


def copy_remote_output(remote_path: str, local_path: Path) -> None:
    local_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["scp", "-p", f"{REMOTE_HOST}:{remote_path}", str(local_path)],
        text=True,
        capture_output=True,
        timeout=900,
        cwd=str(WORKDIR),
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stdout + proc.stderr).strip())


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def promotion_status(result: dict[str, object]) -> str:
    gates = [
        result.get("open_status") == "opened",
        result.get("entry_consistency_gate") == "passed",
        result.get("event_identity_gate") == "passed",
        result.get("output_open_status") == "opened",
        result.get("output_entry_gate") == "passed",
        result.get("output_candidate_gate") == "passed",
        result.get("output_vector_size_gate") == "passed",
        not result.get("missing_required_branches"),
        Path(result.get("local_output_path", "")).exists(),
    ]
    if all(gates):
        return "output_skim_pilot_passed_not_canonical"
    return "output_skim_pilot_failed_precanonical_gate"


def write_run_files(result: dict[str, object], payload: dict[str, object]) -> None:
    status = promotion_status(result)
    file_row = {
        "job_id": payload["job_id"],
        "source_family": "primary_data",
        "source_path": result["xrootd_url"],
        "source_file_index": result["hi_forward"].replace("HIForward", ""),
        "output_path": result.get("local_output_path", ""),
        "remote_output_path": result.get("remote_output_path", ""),
        "skim_mode": "data_output_skim_pilot_derived_d0_flags",
        "command": "scripts/build_vanderbilt_source_output_skim_pilot.py",
        "return_code": 0 if status == "output_skim_pilot_passed_not_canonical" else 1,
        "input_entries": result.get("input_entries", 0),
        "output_entries": result.get("output_tree_entries", -1),
        "input_candidates": result.get("input_candidate_sum", 0),
        "output_candidates": result.get("output_candidate_sum", -1),
        "derived_contract_pass_candidates": result.get("derived_contract_pass_sum", 0),
        "derived_recommended_pass_candidates": result.get("derived_recommended_pass_sum", 0),
        "local_output_sha256": result.get("local_output_sha256", ""),
        "remote_output_sha256": result.get("remote_output_sha256", ""),
        "stdout_log": rel(REMOTE_STDOUT_LOG),
        "stderr_log": rel(REMOTE_STDERR_LOG),
        "status": status,
    }
    write_csv(
        FILE_SUMMARY_CSV,
        [file_row],
        [
            "job_id",
            "source_family",
            "source_path",
            "source_file_index",
            "output_path",
            "remote_output_path",
            "skim_mode",
            "command",
            "return_code",
            "input_entries",
            "output_entries",
            "input_candidates",
            "output_candidates",
            "derived_contract_pass_candidates",
            "derived_recommended_pass_candidates",
            "local_output_sha256",
            "remote_output_sha256",
            "stdout_log",
            "stderr_log",
            "status",
        ],
    )

    summary = {
        "accepted_scope_requested": (
            "One Vanderbilt 20260212Forest source file converted to an event-preserving output ROOT tree "
            "with derived D0 contract/recommended pass flags. This is a pilot, not canonical production."
        ),
        "promotion_status": status,
        "run_directory": rel(RUN_DIR),
        "source_manifest": rel(SOURCE_MANIFEST),
        "recommendation_csv": rel(RECOMMENDATION_CSV),
        "contract_cuts": payload["contract_cuts"],
        "recommended_cuts": payload["recommended_cuts"],
        "result": result,
        "outputs": {
            "root_output": result.get("local_output_path", ""),
            "file_summary_csv": rel(FILE_SUMMARY_CSV),
            "summary_json": rel(SUMMARY_JSON),
        },
        "limitations": [
            "Only one source ROOT file is skimmed.",
            "The output branch names are explicitly marked Derived and are not yet frozen canonical aliases.",
            "No all-file production, merge validation, trigger/lumi correction, efficiency, prompt-fraction, EMD, or systematic inputs are promoted by this pilot.",
        ],
        "next_required_actions": [
            "Reviewer-check the derived flag definitions against the intended canonical DpassCut aliases.",
            "Scale this skimmer to all 25544 selected Vanderbilt source ROOT files with per-file checksums.",
            "Merge only after every source file has a success or explicit failure row.",
            "Use accepted output skims to rebuild raw yields and downstream correction-stack inputs.",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    (RUN_DIR / "README.md").write_text(
        "# Vanderbilt Source Output-Skim Pilot - 2026-06-20\n\n"
        "This run writes one event-preserving output ROOT tree from a recovered Vanderbilt "
        "20260212Forest source file.  It is a proof of output mechanics and derived D0 "
        "selection flags, not accepted canonical production.\n\n"
        f"- Source file: `{result['xrootd_url']}`\n"
        f"- Output ROOT file: `{result.get('local_output_path', '')}`\n"
        f"- Input/output entries: {result.get('input_entries', 0)} / {result.get('output_tree_entries', -1)}\n"
        f"- Input/output D0 candidates: {result.get('input_candidate_sum', 0)} / {result.get('output_candidate_sum', -1)}\n"
        f"- Derived contract-pass candidates: {result.get('derived_contract_pass_sum', 0)}\n"
        f"- Derived recommended-pass candidates: {result.get('derived_recommended_pass_sum', 0)}\n"
        f"- Promotion status: `{status}`\n"
    )
    (RUN_DIR / "skim_validation_report.md").write_text(
        "# Skim Validation Report\n\n"
        f"- Source open gate: `{result.get('open_status')}`.\n"
        f"- Source entry consistency gate: `{result.get('entry_consistency_gate')}`.\n"
        f"- Event identity gate: `{result.get('event_identity_gate')}` "
        f"({result.get('event_identity_mismatches', 0)} mismatches).\n"
        f"- Output open gate: `{result.get('output_open_status')}`.\n"
        f"- Output entry gate: `{result.get('output_entry_gate')}`.\n"
        f"- Output candidate gate: `{result.get('output_candidate_gate')}`.\n"
        f"- Output vector-size gate: `{result.get('output_vector_size_gate')}`.\n"
        f"- Missing required branches: `{';'.join(result.get('missing_required_branches', [])) or 'none'}`.\n"
        f"- Missing optional branches: `{';'.join(result.get('missing_optional_branches', [])) or 'none'}`.\n"
        f"- Local output SHA256: `{result.get('local_output_sha256', '')}`.\n"
    )
    (RUN_DIR / "output_skim_manifest.yaml").write_text(
        "metadata:\n"
        "  run: forest_to_skim_run_2026-06-20_output_pilot\n"
        f"  status_summary: {status}\n"
        f"  summary_json: {rel(SUMMARY_JSON)}\n"
        "\n"
        "output_products:\n"
        f"  - path: {result.get('local_output_path', '')}\n"
        "    status: pilot_not_canonical\n"
        f"    sha256: {result.get('local_output_sha256', '')}\n"
        f"    entries: {result.get('output_tree_entries', -1)}\n"
        f"    candidates: {result.get('output_candidate_sum', -1)}\n"
        "\n"
        "limitations:\n"
        "  - one source file only\n"
        "  - derived Dpass branches are not canonical aliases\n"
        "  - all-file production and merge validation remain required\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hi-forward", default=PILOT_HIFORWARD)
    parser.add_argument("--file-index", type=int, default=PILOT_FILE_INDEX)
    parser.add_argument("--run-dir", type=Path, default=RUN_DIR)
    parser.add_argument("--remote-dir", default=REMOTE_DIR)
    parser.add_argument("--output-name", default="")
    args = parser.parse_args()

    configure_run_paths(args.run_dir)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    row = read_pilot_row(args.hi_forward, args.file_index)
    source_stem = Path(str(row["source_file"])).stem
    output_name = args.output_name or f"{args.hi_forward}_{source_stem}.derived_output_pilot.root"
    payload = {
        "row": row,
        "remote_dir": args.remote_dir,
        "output_name": output_name,
        "job_id": f"pilot_{args.hi_forward}_file{args.file_index}",
        "kin_bins": KIN_BINS,
        "contract_cuts": CONTRACT_CUTS,
        "recommended_cuts": read_recommended_cuts(),
        "hlt_paths": HLT_PATHS,
        "l1_branches": L1_BRANCHES,
        "d0_float_branches": D0_FLOAT_BRANCHES,
        "d0_int_branches": D0_INT_BRANCHES,
    }
    result = run_remote(payload)
    local_output = OUTPUT_DIR / output_name
    if result.get("remote_output_path") and result.get("remote_output_bytes", 0):
        copy_remote_output(str(result["remote_output_path"]), local_output)
        result["local_output_path"] = rel(local_output)
        result["local_output_bytes"] = local_output.stat().st_size
        result["local_output_sha256"] = sha256(local_output)
        result["local_remote_sha256_gate"] = (
            "passed" if result["local_output_sha256"] == result.get("remote_output_sha256") else "failed"
        )
    else:
        result["local_output_path"] = ""
        result["local_output_bytes"] = 0
        result["local_output_sha256"] = ""
        result["local_remote_sha256_gate"] = "not_checked"

    write_run_files(result, payload)
    final = {
        "promotion_status": promotion_status(result),
        "run_dir": rel(RUN_DIR),
        "summary_json": rel(SUMMARY_JSON),
        "summary_json_sha256": sha256(SUMMARY_JSON),
        "file_summary_csv": rel(FILE_SUMMARY_CSV),
        "file_summary_csv_sha256": sha256(FILE_SUMMARY_CSV),
        "root_output": result.get("local_output_path", ""),
        "root_output_sha256": result.get("local_output_sha256", ""),
        "input_entries": result.get("input_entries", 0),
        "output_entries": result.get("output_tree_entries", -1),
        "input_candidates": result.get("input_candidate_sum", 0),
        "output_candidates": result.get("output_candidate_sum", -1),
        "derived_contract_pass_candidates": result.get("derived_contract_pass_sum", 0),
        "derived_recommended_pass_candidates": result.get("derived_recommended_pass_sum", 0),
        "script_sha256": sha256(Path(__file__)),
    }
    print(json.dumps(final, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
