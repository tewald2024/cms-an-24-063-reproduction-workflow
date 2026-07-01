#!/usr/bin/env python3
"""Run Vanderbilt data-canonical skim jobs on lxplus/HTCondor.

This script is intended to run on CERN infrastructure with PyROOT available.
It processes rows from a chunk CSV produced by
`prepare_vanderbilt_data_canonical_campaign.py`, writes one output ROOT skim per
source forest, validates event/candidate preservation, and appends one JSON
result per source file.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
import time
import traceback
from array import array
from pathlib import Path

import ROOT


ROOT.gROOT.SetBatch(True)


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def branch_names(tree) -> set[str]:
    if not tree:
        return set()
    out = set()
    branches = tree.GetListOfBranches()
    for index in range(branches.GetEntries()):
        out.add(branches.At(index).GetName())
    return out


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


def as_float(value, default: float = -999.0) -> float:
    try:
        out = float(value)
    except Exception:
        try:
            out = float(value.item())
        except Exception:
            return default
    return out if math.isfinite(out) else default


def get_int(tree, names: set[str], name: str, default: int = -1) -> int:
    if not tree or name not in names:
        return default
    try:
        return as_int(getattr(tree, name), default)
    except Exception:
        return default


def get_float(tree, names: set[str], name: str, default: float = -999.0) -> float:
    if not tree or name not in names:
        return default
    try:
        return as_float(getattr(tree, name), default)
    except Exception:
        return default


def array_len(value) -> int:
    try:
        return len(value)
    except Exception:
        try:
            return value.size()
        except Exception:
            return 0


def array_float(value, index: int, default: float = -999.0) -> float:
    if value is None:
        return default
    try:
        if index >= array_len(value):
            return default
        return as_float(value[index], default)
    except Exception:
        return default


def array_int(value, index: int, default: int = 0) -> int:
    if value is None:
        return default
    try:
        if index >= array_len(value):
            return default
        return as_int(value[index], default)
    except Exception:
        return default


def event_id(tree, names: set[str], run_name: str, lumi_name: str, event_name: str) -> tuple[int, int, int] | None:
    if not tree or run_name not in names or lumi_name not in names or event_name not in names:
        return None
    return (
        get_int(tree, names, run_name, -1),
        get_int(tree, names, lumi_name, -1),
        get_int(tree, names, event_name, -1),
    )


def kin_bin_index(config: dict, pt: float, dy: float) -> int:
    abs_y = abs(dy)
    for index, kin in enumerate(config["kin_bins"]):
        if kin["pt_low"] <= pt < kin["pt_high"] and kin["abs_y_low"] <= abs_y < kin["abs_y_high"]:
            return index
    return -1


def topology_pass(values: dict[str, float | int], cuts: dict[str, float]) -> bool:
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


def track_quality_pass(values: dict[str, float | int]) -> bool:
    dtrk1_pt = float(values["Dtrk1Pt"])
    dtrk2_pt = float(values["Dtrk2Pt"])
    if dtrk1_pt <= 0.0 or dtrk2_pt <= 0.0:
        return False
    return (
        int(values["Dtrk1highPurity"]) == 1
        and int(values["Dtrk2highPurity"]) == 1
        and abs(float(values["Dtrk1Eta"])) < 2.4
        and abs(float(values["Dtrk2Eta"])) < 2.4
        and dtrk1_pt > 1.0
        and dtrk2_pt > 1.0
        and float(values["Dtrk1PtErr"]) / dtrk1_pt < 0.1
        and float(values["Dtrk2PtErr"]) / dtrk2_pt < 0.1
    )


def clear_vectors(vectors: dict) -> None:
    for vector in vectors.values():
        vector.clear()


def make_branch(tree, name: str, holder, leaf: str | None = None) -> None:
    if leaf is None:
        tree.Branch(name, holder)
    else:
        tree.Branch(name, holder, f"{name}/{leaf}")


def scalar_int(name: str, tree, holders: dict[str, array]) -> None:
    holders[name] = array("i", [0])
    make_branch(tree, name, holders[name], "I")


def scalar_long(name: str, tree, holders: dict[str, array]) -> None:
    holders[name] = array("q", [0])
    make_branch(tree, name, holders[name], "L")


def scalar_float(name: str, tree, holders: dict[str, array]) -> None:
    holders[name] = array("f", [0.0])
    make_branch(tree, name, holders[name], "F")


def validate_output(path: str, expected_entries: int, expected_candidates: int) -> dict[str, object]:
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
    check["output_tree_entries"] = entries
    check["output_candidate_sum"] = total
    check["output_vector_size_mismatches"] = mismatches
    check["output_entry_gate"] = "passed" if entries == expected_entries else "failed"
    check["output_candidate_gate"] = "passed" if total == expected_candidates else "failed"
    check["output_vector_size_gate"] = "passed" if mismatches == 0 else "failed"
    return check


def write_metadata(root_file, row: dict[str, str], config: dict) -> None:
    metadata = {
        "job_id": row["job_id"],
        "source_file": row["source_file"],
        "source_path": row["source_path"],
        "skim_version": config["skim_version"],
        "skim_config_hash": config["skim_config_hash"],
        "skim_mode": config["skim_mode"],
    }
    for key, value in metadata.items():
        named = ROOT.TNamed(key, str(value))
        root_file.WriteObject(named, key)


def output_passed(result: dict[str, object]) -> bool:
    return (
        result.get("open_status") == "opened"
        and result.get("entry_consistency_gate") == "passed"
        and result.get("event_identity_gate") == "passed"
        and result.get("output_open_status") == "opened"
        and result.get("output_entry_gate") == "passed"
        and result.get("output_candidate_gate") == "passed"
        and result.get("output_vector_size_gate") == "passed"
        and not result.get("missing_required_branches")
    )


def skim_one(row: dict[str, str], config: dict, output_path: str) -> dict[str, object]:
    start = time.time()
    result = {
        "job_id": row["job_id"],
        "global_index": int(row["global_index"]),
        "hi_forward": row["hi_forward"],
        "hi_forward_file_index": int(row["hi_forward_file_index"]),
        "source_file": row["source_file"],
        "source_path": row["source_path"],
        "output_path": output_path,
        "status": "started",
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
        "output_bytes": 0,
        "output_sha256": "",
        "elapsed_seconds": 0.0,
        "error": "",
    }
    tmp_path = f"{output_path}.tmp.{os.getpid()}"
    try:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        source = ROOT.TFile.Open(row["source_path"])
        if not source or source.IsZombie():
            result["open_status"] = "open_failed"
            result["status"] = "failed"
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
        names = {tree_name: branch_names(tree) for tree_name, tree in trees.items()}
        for tree_name, tree in trees.items():
            result["entry_counts"][tree_name] = int(tree.GetEntries()) if tree else -1
        counts = [count for count in result["entry_counts"].values() if count >= 0]
        if len(counts) != len(trees):
            result["entry_consistency_gate"] = "missing_required_tree"
            result["status"] = "failed"
            return result
        if len(set(counts)) != 1:
            result["entry_consistency_gate"] = "failed"
            result["status"] = "failed"
            return result
        result["entry_consistency_gate"] = "passed"
        nentries = counts[0]
        result["input_entries"] = nentries

        required_d0 = ["Dsize"] + config["d0_float_branches"] + config["d0_int_branches"]
        for branch in required_d0:
            if branch not in names["Dfinder/ntDkpi"]:
                result["missing_required_branches"].append(f"Dfinder/ntDkpi:{branch}")
        if result["missing_required_branches"]:
            result["status"] = "failed"
            return result

        optional_by_tree = {
            "hiEvtAnalyzer/HiTree": config["event_float_branches"],
            "skimanalysis/HltTree": config["skim_int_branches"],
            "PbPbTracks/trackTree": config["track_scalar_int_branches"],
            "Dfinder/ntDkpi": config["dfinder_scalar_float_branches"],
        }
        for tree_name, branches in optional_by_tree.items():
            for branch in branches:
                if branch not in names.get(tree_name, set()):
                    result["missing_optional_branches"].append(f"{tree_name}:{branch}")

        out_file = ROOT.TFile(tmp_path, "RECREATE")
        write_metadata(out_file, row, config)
        out_tree = ROOT.TTree("Tree", "Event-preserving Vanderbilt data-canonical candidate skim")

        scalars_i: dict[str, array] = {}
        scalars_l: dict[str, array] = {}
        scalars_f: dict[str, array] = {}
        vectors_i: dict[str, object] = {}
        vectors_f: dict[str, object] = {}

        for branch in [
            "Run",
            "Lumi",
            "SourceEntry",
            "SourceFileIndex",
            "SourceGlobalIndex",
            "SourceHiForwardFileIndex",
            "DsizeInput",
        ]:
            scalar_int(branch, out_tree, scalars_i)
        scalar_long("Event", out_tree, scalars_l)

        for branch in config["event_float_branches"] + config["dfinder_scalar_float_branches"]:
            scalar_float(branch, out_tree, scalars_f)
        for branch in config["skim_int_branches"] + config["track_scalar_int_branches"]:
            scalar_int(branch, out_tree, scalars_i)

        trigger_scalar_names: list[str] = []
        for path in config["hlt_paths"]:
            trigger_scalar_names.extend([path, f"{path}_PrescaleNumerator", f"{path}_PrescaleDenominator"])
        for branch in config["l1_branches"]:
            trigger_scalar_names.extend([branch, f"{branch}_Prescl"])
        for branch in trigger_scalar_names:
            scalar_int(branch, out_tree, scalars_i)

        for branch in config["d0_float_branches"]:
            vectors_f[branch] = ROOT.std.vector("float")()
            make_branch(out_tree, branch, vectors_f[branch])
        for branch in config["d0_int_branches"]:
            vectors_i[branch] = ROOT.std.vector("int")()
            make_branch(out_tree, branch, vectors_i[branch])
        for branch in [
            "DanalysisBin",
            "DmassWindow1p70To2p00",
            "DpassTrackQualityDerived",
            "DpassTopologyContractDerived",
            "DpassTopologyRecommendedDerived",
            "DpassCutContractDerived",
            "DpassCutRecommendedDerived",
        ]:
            vectors_i[branch] = ROOT.std.vector("int")()
            make_branch(out_tree, branch, vectors_i[branch])

        kin_name_by_index = [kin["name"] for kin in config["kin_bins"]]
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
            scalars_i["SourceFileIndex"][0] = int(row.get("source_file_index", row["hi_forward_numeric"]))
            scalars_i["SourceGlobalIndex"][0] = int(row["global_index"])
            scalars_i["SourceHiForwardFileIndex"][0] = int(row["hi_forward_file_index"])

            for branch in config["event_float_branches"]:
                scalars_f[branch][0] = get_float(hi, names["hiEvtAnalyzer/HiTree"], branch)
            for branch in config["dfinder_scalar_float_branches"]:
                scalars_f[branch][0] = get_float(d0, names["Dfinder/ntDkpi"], branch)
            for branch in config["skim_int_branches"]:
                scalars_i[branch][0] = get_int(skim, names["skimanalysis/HltTree"], branch)
            for branch in config["track_scalar_int_branches"]:
                scalars_i[branch][0] = get_int(track, names["PbPbTracks/trackTree"], branch)
            for branch in trigger_scalar_names:
                scalars_i[branch][0] = get_int(hlt, names["hltanalysis/HltTree"], branch)

            clear_vectors(vectors_f)
            clear_vectors(vectors_i)
            dsize = max(0, get_int(d0, names["Dfinder/ntDkpi"], "Dsize", 0))
            scalars_i["DsizeInput"][0] = dsize
            result["input_candidate_sum"] += dsize
            source_arrays_f = {branch: getattr(d0, branch) for branch in config["d0_float_branches"]}
            source_arrays_i = {branch: getattr(d0, branch) for branch in config["d0_int_branches"]}

            for index in range(dsize):
                values: dict[str, float | int] = {}
                for branch in config["d0_float_branches"]:
                    values[branch] = array_float(source_arrays_f[branch], index)
                    vectors_f[branch].push_back(values[branch])
                for branch in config["d0_int_branches"]:
                    values[branch] = 1 if array_int(source_arrays_i[branch], index) else 0
                    vectors_i[branch].push_back(values[branch])

                bin_index = kin_bin_index(config, float(values["Dpt"]), float(values["Dy"]))
                mass_window = 1 if 1.70 <= float(values["Dmass"]) <= 2.00 else 0
                if mass_window:
                    result["mass_window_candidate_sum"] += 1
                pass_track = 1 if track_quality_pass(values) else 0
                pass_topology_contract = 0
                pass_topology_recommended = 0
                pass_contract = 0
                pass_recommended = 0
                if bin_index >= 0:
                    kin_name = kin_name_by_index[bin_index]
                    pass_topology_contract = 1 if topology_pass(values, config["contract_cuts"][kin_name]) else 0
                    pass_topology_recommended = 1 if topology_pass(values, config["recommended_cuts"][kin_name]) else 0
                    pass_contract = 1 if pass_track and pass_topology_contract else 0
                    pass_recommended = 1 if pass_track and pass_topology_recommended else 0
                    result["contract_pass_by_bin"][kin_name] += pass_contract
                    result["recommended_pass_by_bin"][kin_name] += pass_recommended
                result["derived_track_quality_sum"] += pass_track
                result["derived_contract_pass_sum"] += pass_contract
                result["derived_recommended_pass_sum"] += pass_recommended
                vectors_i["DanalysisBin"].push_back(bin_index)
                vectors_i["DmassWindow1p70To2p00"].push_back(mass_window)
                vectors_i["DpassTrackQualityDerived"].push_back(pass_track)
                vectors_i["DpassTopologyContractDerived"].push_back(pass_topology_contract)
                vectors_i["DpassTopologyRecommendedDerived"].push_back(pass_topology_recommended)
                vectors_i["DpassCutContractDerived"].push_back(pass_contract)
                vectors_i["DpassCutRecommendedDerived"].push_back(pass_recommended)

            out_tree.Fill()

        result["event_identity_gate"] = "passed" if result["event_identity_mismatches"] == 0 else "failed"
        out_file.Write()
        out_file.Close()
        source.Close()

        result.update(validate_output(tmp_path, nentries, result["input_candidate_sum"]))
        if output_passed(result):
            os.replace(tmp_path, output_path)
            result["output_bytes"] = os.path.getsize(output_path)
            result["output_sha256"] = sha256(output_path)
            result["status"] = "succeeded"
        else:
            result["status"] = "failed"
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
    except Exception as exc:
        result["status"] = "failed"
        result["error"] = str(exc)
        traceback.print_exc(file=sys.stderr)
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
    finally:
        result["elapsed_seconds"] = round(time.time() - start, 3)
    return result


def read_chunk(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def append_jsonl(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-csv", type=Path, required=True)
    parser.add_argument("--config-json", type=Path, required=True)
    parser.add_argument("--result-jsonl", type=Path, required=True)
    parser.add_argument("--max-files", type=int, default=0)
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()

    config = json.loads(args.config_json.read_text())
    rows = read_chunk(args.chunk_csv)
    if args.max_files > 0:
        rows = rows[: args.max_files]

    status = 0
    for row in rows:
        output_path = row["output_path"]
        if args.skip_existing and os.path.exists(output_path):
            result = {
                "job_id": row["job_id"],
                "global_index": int(row["global_index"]),
                "hi_forward": row["hi_forward"],
                "source_path": row["source_path"],
                "output_path": output_path,
                "status": "skipped_existing",
                "output_bytes": os.path.getsize(output_path),
                "output_sha256": sha256(output_path),
            }
        else:
            result = skim_one(row, config, output_path)
        append_jsonl(args.result_jsonl, result)
        print(json.dumps(result, sort_keys=True), flush=True)
        if result.get("status") == "failed":
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())
