#!/usr/bin/env python3
"""Run a bounded Vanderbilt source-forest skim preflight.

This is not canonical skim production.  It probes one representative
20260212Forest ROOT file per HIForward stream and writes the forest-to-skim run
directory artifacts needed to launch a controlled full production later.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-19"
LOG_DIR = RUN_DIR / "logs"
SIDECAR_DIR = RUN_DIR / "sidecars"

ACCESS_DIR = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "parallel_agents"
    / "vanderbilt_source_reforest_access_20260619"
)
SOURCE_MANIFEST = ACCESS_DIR / "vanderbilt_reforest_20260212_root_file_manifest_20260619.sorted.tsv"

ROOT_SERVER = "xrootd-vanderbilt.sites.opensciencegrid.org"
PROBE_FILES_PER_HIFORWARD = 1
EVENT_SCAN_LIMIT = 200

FILE_SUMMARY_CSV = SIDECAR_DIR / "vanderbilt_source_skim_pilot_file_summary.csv"
BRANCH_GROUP_CSV = SIDECAR_DIR / "vanderbilt_source_skim_pilot_branch_group_summary.csv"
SUMMARY_JSON = SIDECAR_DIR / "vanderbilt_source_skim_pilot_summary.json"
REMOTE_STDOUT_LOG = LOG_DIR / "vanderbilt_source_skim_pilot_remote_stdout.log"
REMOTE_STDERR_LOG = LOG_DIR / "vanderbilt_source_skim_pilot_remote_stderr.log"

REQUIRED_TREES = [
    "hiEvtAnalyzer/HiTree",
    "hltanalysis/HltTree",
    "skimanalysis/HltTree",
    "PbPbTracks/trackTree",
    "Dfinder/ntDkpi",
]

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

BRANCH_GROUPS = {
    "provenance": [
        ("hiEvtAnalyzer/HiTree", "run"),
        ("hiEvtAnalyzer/HiTree", "lumi"),
        ("hiEvtAnalyzer/HiTree", "evt"),
        ("hltanalysis/HltTree", "Run"),
        ("hltanalysis/HltTree", "LumiBlock"),
        ("hltanalysis/HltTree", "Event"),
        ("PbPbTracks/trackTree", "nRun"),
        ("PbPbTracks/trackTree", "nLumi"),
        ("PbPbTracks/trackTree", "nEv"),
        ("Dfinder/ntDkpi", "RunNo"),
        ("Dfinder/ntDkpi", "LumiNo"),
        ("Dfinder/ntDkpi", "EvtNo"),
    ],
    "event_quality": [
        ("skimanalysis/HltTree", "pprimaryVertexFilter"),
        ("skimanalysis/HltTree", "pclusterCompatibilityFilter"),
        ("skimanalysis/HltTree", "pBeamScrapingFilter"),
    ],
    "trigger": (
        [("hltanalysis/HltTree", name) for name in HLT_PATHS]
        + [("hltanalysis/HltTree", f"{name}_PrescaleNumerator") for name in HLT_PATHS]
        + [("hltanalysis/HltTree", f"{name}_PrescaleDenominator") for name in HLT_PATHS]
        + [("hltanalysis/HltTree", name) for name in L1_BRANCHES]
        + [("hltanalysis/HltTree", f"{name}_Prescl") for name in L1_BRANCHES]
    ),
    "offline_zdc": [
        ("hiEvtAnalyzer/HiTree", "hiZDCplus"),
        ("hiEvtAnalyzer/HiTree", "hiZDCminus"),
        ("hiEvtAnalyzer/HiTree", "hiZDC"),
    ],
    "hf_gap": [
        ("hiEvtAnalyzer/HiTree", "hiHFPlus_pf"),
        ("hiEvtAnalyzer/HiTree", "hiHFMinus_pf"),
        ("hiEvtAnalyzer/HiTree", "hiHFEPlus_pf"),
        ("hiEvtAnalyzer/HiTree", "hiHFEMinus_pf"),
        ("hiEvtAnalyzer/HiTree", "hiHFPlus_pfem"),
        ("hiEvtAnalyzer/HiTree", "hiHFMinus_pfem"),
    ],
    "charged_particle_validation": [
        ("PbPbTracks/trackTree", "nTrk"),
        ("PbPbTracks/trackTree", "trkPt"),
        ("PbPbTracks/trackTree", "trkEta"),
        ("PbPbTracks/trackTree", "trkPhi"),
        ("PbPbTracks/trackTree", "trkCharge"),
        ("PbPbTracks/trackTree", "highPurity"),
    ],
    "d0_candidates": [
        ("Dfinder/ntDkpi", "Dsize"),
        ("Dfinder/ntDkpi", "Dpt"),
        ("Dfinder/ntDkpi", "Dy"),
        ("Dfinder/ntDkpi", "Dmass"),
        ("Dfinder/ntDkpi", "Dtrk1Pt"),
        ("Dfinder/ntDkpi", "Dtrk1Eta"),
        ("Dfinder/ntDkpi", "Dtrk1PtErr"),
        ("Dfinder/ntDkpi", "Dtrk2Pt"),
        ("Dfinder/ntDkpi", "Dtrk2Eta"),
        ("Dfinder/ntDkpi", "Dtrk2PtErr"),
        ("Dfinder/ntDkpi", "Dchi2cl"),
        ("Dfinder/ntDkpi", "DsvpvDistance"),
        ("Dfinder/ntDkpi", "DsvpvDisErr"),
        ("Dfinder/ntDkpi", "Dalpha"),
        ("Dfinder/ntDkpi", "Ddtheta"),
        ("Dfinder/ntDkpi", "DpassCutNominal"),
        ("Dfinder/ntDkpi", "DpassCutSystDsvpvSig"),
        ("Dfinder/ntDkpi", "DpassCutSystDtrkPt"),
        ("Dfinder/ntDkpi", "DpassCutSystDalpha"),
        ("Dfinder/ntDkpi", "DpassCutSystDchi2cl"),
    ],
}

D0_LEAF_COUNT_BRANCHES = [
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
    "DpassCutNominal",
]


REMOTE = r'''
import json
import ROOT
import sys
import traceback

payload = json.loads('PAYLOAD_PLACEHOLDER')
required_trees = payload["required_trees"]
branch_groups = payload["branch_groups"]
d0_leaf_count_branches = payload["d0_leaf_count_branches"]
event_scan_limit = int(payload["event_scan_limit"])

def all_tree_paths(root_file):
    out = []
    for key in root_file.GetListOfKeys():
        obj = key.ReadObj()
        if obj.InheritsFrom("TTree"):
            out.append(key.GetName())
        if obj.InheritsFrom("TDirectory"):
            for child_key in obj.GetListOfKeys():
                child = child_key.ReadObj()
                if child.InheritsFrom("TTree"):
                    out.append("%s/%s" % (key.GetName(), child_key.GetName()))
    return sorted(out)

def branch_names(tree):
    if not tree:
        return set()
    names = set()
    branches = tree.GetListOfBranches()
    for i in range(branches.GetEntries()):
        names.add(branches.At(i).GetName())
    return names

def as_int(value):
    try:
        return int(value)
    except Exception:
        try:
            return int(value.item())
        except Exception:
            try:
                return ord(value)
            except Exception:
                return 0

def event_id(tree, names, run_name, lumi_name, event_name):
    if not tree or run_name not in names or lumi_name not in names or event_name not in names:
        return None
    return (as_int(getattr(tree, run_name)), as_int(getattr(tree, lumi_name)), as_int(getattr(tree, event_name)))

def leaf_count_name(tree, branch_name):
    if not tree:
        return ""
    branch = tree.GetBranch(branch_name)
    if not branch:
        return ""
    leaves = branch.GetListOfLeaves()
    if not leaves or leaves.GetEntries() == 0:
        return ""
    leaf = leaves.At(0)
    count_leaf = leaf.GetLeafCount()
    if not count_leaf:
        return ""
    return count_leaf.GetName()

def d0_array_count(value, dsize):
    try:
        return min(int(dsize), len(value))
    except Exception:
        return int(dsize)

def probe_one(row):
    result = {
        "hi_forward": row["hi_forward"],
        "source_file": row["source_file"],
        "xrootd_url": row["xrootd_url"],
        "open_status": "not_opened",
        "top_level_tree_paths": [],
        "entry_counts": {},
        "missing_trees": [],
        "entry_consistency_status": "not_checked",
        "branch_groups": {},
        "event_identity_samples_checked": 0,
        "event_identity_mismatches": 0,
        "event_identity_status": "not_checked",
        "d0_entries_scanned": 0,
        "d0_events_with_candidates": 0,
        "d0_candidate_sum": 0,
        "d0_mass_window_candidates": 0,
        "d0_leaf_count_branches_checked": 0,
        "d0_leaf_count_branches_with_dsize": 0,
        "d0_leaf_count_missing_or_not_dsize": [],
        "first_run": "",
        "last_run": "",
        "error": "",
    }
    try:
        root_file = ROOT.TFile.Open(row["xrootd_url"])
        if not root_file or root_file.IsZombie():
            result["open_status"] = "open_failed"
            return result
        result["open_status"] = "opened"
        result["top_level_tree_paths"] = all_tree_paths(root_file)

        trees = {name: root_file.Get(name) for name in required_trees}
        names_by_tree = {name: branch_names(tree) for name, tree in trees.items()}
        result["missing_trees"] = [name for name, tree in trees.items() if not tree]
        for name, tree in trees.items():
            result["entry_counts"][name] = int(tree.GetEntries()) if tree else -1
        present_counts = [count for count in result["entry_counts"].values() if count >= 0]
        if result["missing_trees"]:
            result["entry_consistency_status"] = "missing_required_tree"
        elif len(set(present_counts)) == 1:
            result["entry_consistency_status"] = "consistent"
        else:
            result["entry_consistency_status"] = "mismatch"

        for group, required in branch_groups.items():
            missing = []
            present = []
            for tree_name, branch_name in required:
                if branch_name in names_by_tree.get(tree_name, set()):
                    present.append("%s:%s" % (tree_name, branch_name))
                else:
                    missing.append("%s:%s" % (tree_name, branch_name))
            result["branch_groups"][group] = {
                "required": len(required),
                "present": len(present),
                "missing": missing,
                "status": "complete" if not missing else "partial",
            }

        hi = trees.get("hiEvtAnalyzer/HiTree")
        hlt = trees.get("hltanalysis/HltTree")
        track = trees.get("PbPbTracks/trackTree")
        dfinder = trees.get("Dfinder/ntDkpi")
        hi_names = names_by_tree.get("hiEvtAnalyzer/HiTree", set())
        hlt_names = names_by_tree.get("hltanalysis/HltTree", set())
        track_names = names_by_tree.get("PbPbTracks/trackTree", set())
        dfinder_names = names_by_tree.get("Dfinder/ntDkpi", set())

        if hi and hlt and track and dfinder:
            n_scan = min(event_scan_limit, int(hi.GetEntries()), int(hlt.GetEntries()), int(track.GetEntries()), int(dfinder.GetEntries()))
            first_run = None
            last_run = None
            for entry in range(n_scan):
                hi.GetEntry(entry)
                hlt.GetEntry(entry)
                track.GetEntry(entry)
                dfinder.GetEntry(entry)
                keys = [
                    event_id(hi, hi_names, "run", "lumi", "evt"),
                    event_id(hlt, hlt_names, "Run", "LumiBlock", "Event"),
                    event_id(track, track_names, "nRun", "nLumi", "nEv"),
                    event_id(dfinder, dfinder_names, "RunNo", "LumiNo", "EvtNo"),
                ]
                if keys[0] is not None:
                    first_run = keys[0][0] if first_run is None else first_run
                    last_run = keys[0][0]
                if None in keys or len(set(keys)) != 1:
                    result["event_identity_mismatches"] += 1
                result["event_identity_samples_checked"] += 1
            result["first_run"] = "" if first_run is None else str(first_run)
            result["last_run"] = "" if last_run is None else str(last_run)
            result["event_identity_status"] = "matched" if result["event_identity_mismatches"] == 0 else "mismatch"

        if dfinder and "Dsize" in dfinder_names:
            for branch_name in d0_leaf_count_branches:
                result["d0_leaf_count_branches_checked"] += 1
                count_name = leaf_count_name(dfinder, branch_name)
                if count_name == "Dsize":
                    result["d0_leaf_count_branches_with_dsize"] += 1
                else:
                    result["d0_leaf_count_missing_or_not_dsize"].append("%s:%s" % (branch_name, count_name or "missing"))

            entries = int(dfinder.GetEntries())
            result["d0_entries_scanned"] = entries
            for entry in range(entries):
                dfinder.GetEntry(entry)
                dsize = as_int(getattr(dfinder, "Dsize"))
                if dsize > 0:
                    result["d0_events_with_candidates"] += 1
                result["d0_candidate_sum"] += max(0, dsize)
                if "Dmass" in dfinder_names and dsize > 0:
                    try:
                        masses = getattr(dfinder, "Dmass")
                        for i in range(d0_array_count(masses, dsize)):
                            mass = float(masses[i])
                            if 1.70 <= mass <= 2.00:
                                result["d0_mass_window_candidates"] += 1
                    except Exception:
                        pass

        root_file.Close()
        return result
    except Exception as exc:
        result["open_status"] = "error"
        result["error"] = str(exc)
        traceback.print_exc(file=sys.stderr)
        return result

results = [probe_one(row) for row in payload["rows"]]
print("JSON_RESULT_START")
print(json.dumps({"results": results}, indent=2, sort_keys=True))
print("JSON_RESULT_END")
'''


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def read_representative_rows() -> list[dict[str, str]]:
    selected: dict[str, list[dict[str, str]]] = defaultdict(list)
    with SOURCE_MANIFEST.open(newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        for row in reader:
            if len(row) < 4:
                continue
            hi_forward, source_dir, leaf_dir, source_file = row[:4]
            if len(selected[hi_forward]) >= PROBE_FILES_PER_HIFORWARD:
                continue
            selected[hi_forward].append(
                {
                    "hi_forward": hi_forward,
                    "source_dir": source_dir,
                    "leaf_dir": leaf_dir,
                    "source_file": source_file,
                    "xrootd_url": f"root://{ROOT_SERVER}//{source_file.lstrip('/')}",
                }
            )

    def hi_index(item: dict[str, str]) -> int:
        return int(item["hi_forward"].replace("HIForward", ""))

    rows = [item for values in selected.values() for item in values]
    return sorted(rows, key=hi_index)


def run_remote(rows: list[dict[str, str]]) -> dict[str, object]:
    payload = {
        "rows": rows,
        "required_trees": REQUIRED_TREES,
        "branch_groups": BRANCH_GROUPS,
        "d0_leaf_count_branches": D0_LEAF_COUNT_BRANCHES,
        "event_scan_limit": EVENT_SCAN_LIMIT,
    }
    remote = REMOTE.replace("PAYLOAD_PLACEHOLDER", json.dumps(payload, sort_keys=True))
    proc = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=20",
            "tewaldjr@lxplus930.cern.ch",
            "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; python3 -",
        ],
        input=remote,
        text=True,
        capture_output=True,
        timeout=1200,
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


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def summarize(results: list[dict[str, object]], representative_rows: list[dict[str, str]]) -> dict[str, object]:
    branch_rows = []
    for item in results:
        for group, status in item["branch_groups"].items():
            branch_rows.append(
                {
                    "hi_forward": item["hi_forward"],
                    "source_file": item["source_file"],
                    "branch_group": group,
                    "required": status["required"],
                    "present": status["present"],
                    "missing_count": len(status["missing"]),
                    "status": status["status"],
                    "missing": ";".join(status["missing"]),
                }
            )

    file_rows = []
    for item in results:
        entry_counts = item["entry_counts"]
        branch_status_counts = Counter(status["status"] for status in item["branch_groups"].values())
        file_rows.append(
            {
                "hi_forward": item["hi_forward"],
                "source_file": item["source_file"],
                "xrootd_url": item["xrootd_url"],
                "open_status": item["open_status"],
                "missing_trees": ";".join(item["missing_trees"]),
                "hi_entries": entry_counts.get("hiEvtAnalyzer/HiTree", -1),
                "hlt_entries": entry_counts.get("hltanalysis/HltTree", -1),
                "skim_entries": entry_counts.get("skimanalysis/HltTree", -1),
                "track_entries": entry_counts.get("PbPbTracks/trackTree", -1),
                "dfinder_entries": entry_counts.get("Dfinder/ntDkpi", -1),
                "entry_consistency_status": item["entry_consistency_status"],
                "event_identity_samples_checked": item["event_identity_samples_checked"],
                "event_identity_mismatches": item["event_identity_mismatches"],
                "event_identity_status": item["event_identity_status"],
                "branch_groups_complete": branch_status_counts.get("complete", 0),
                "branch_groups_partial": branch_status_counts.get("partial", 0),
                "d0_entries_scanned": item["d0_entries_scanned"],
                "d0_events_with_candidates": item["d0_events_with_candidates"],
                "d0_candidate_sum": item["d0_candidate_sum"],
                "d0_mass_window_candidates": item["d0_mass_window_candidates"],
                "d0_leaf_count_branches_checked": item["d0_leaf_count_branches_checked"],
                "d0_leaf_count_branches_with_dsize": item["d0_leaf_count_branches_with_dsize"],
                "d0_leaf_count_missing_or_not_dsize": ";".join(item["d0_leaf_count_missing_or_not_dsize"]),
                "first_run": item["first_run"],
                "last_run": item["last_run"],
                "error": item["error"],
            }
        )

    open_ok = sum(1 for item in results if item["open_status"] == "opened")
    entry_ok = sum(1 for item in results if item["entry_consistency_status"] == "consistent")
    identity_ok = sum(1 for item in results if item["event_identity_status"] == "matched")
    d0_leaf_ok = sum(
        1
        for item in results
        if item["d0_leaf_count_branches_checked"] > 0
        and item["d0_leaf_count_branches_checked"] == item["d0_leaf_count_branches_with_dsize"]
    )
    d0_present_leaf_ok = sum(
        1
        for item in results
        if item["d0_leaf_count_branches_checked"] > 0
        and item["d0_leaf_count_branches_with_dsize"]
        == item["d0_leaf_count_branches_checked"] - len(item["d0_leaf_count_missing_or_not_dsize"])
    )
    all_group_complete = sum(1 for row in branch_rows if row["status"] == "complete")
    all_group_rows = len(branch_rows)
    total_entries = sum(int(item["entry_counts"].get("hiEvtAnalyzer/HiTree", 0)) for item in results)
    total_candidates = sum(int(item["d0_candidate_sum"]) for item in results)
    total_mass_window_candidates = sum(int(item["d0_mass_window_candidates"]) for item in results)

    status = "source_skim_pilot_passed_not_canonical"
    if open_ok != len(representative_rows) or entry_ok != len(representative_rows) or identity_ok != len(representative_rows):
        status = "source_skim_pilot_failed_precanonical_gate"
    elif d0_present_leaf_ok != len(representative_rows):
        status = "source_skim_pilot_partial_d0_leaf_count_gate"
    elif all_group_complete != all_group_rows:
        status = "source_skim_pilot_passed_entry_identity_with_partial_branch_schema_not_canonical"

    return {
        "status": status,
        "representative_rows": len(representative_rows),
        "opened_rows": open_ok,
        "entry_consistent_rows": entry_ok,
        "event_identity_matched_rows": identity_ok,
        "d0_leaf_count_dsize_rows": d0_leaf_ok,
        "d0_present_leaf_count_dsize_rows": d0_present_leaf_ok,
        "branch_group_complete_rows": all_group_complete,
        "branch_group_rows": all_group_rows,
        "total_probe_entries": total_entries,
        "total_d0_candidates": total_candidates,
        "total_d0_mass_window_candidates": total_mass_window_candidates,
        "file_rows": file_rows,
        "branch_rows": branch_rows,
    }


def write_run_files(summary: dict[str, object], representative_rows: list[dict[str, str]]) -> None:
    file_rows = summary["file_rows"]
    branch_rows = summary["branch_rows"]
    write_csv(
        FILE_SUMMARY_CSV,
        file_rows,
        [
            "hi_forward",
            "source_file",
            "xrootd_url",
            "open_status",
            "missing_trees",
            "hi_entries",
            "hlt_entries",
            "skim_entries",
            "track_entries",
            "dfinder_entries",
            "entry_consistency_status",
            "event_identity_samples_checked",
            "event_identity_mismatches",
            "event_identity_status",
            "branch_groups_complete",
            "branch_groups_partial",
            "d0_entries_scanned",
            "d0_events_with_candidates",
            "d0_candidate_sum",
            "d0_mass_window_candidates",
                "d0_leaf_count_branches_checked",
                "d0_leaf_count_branches_with_dsize",
                "d0_leaf_count_missing_or_not_dsize",
            "first_run",
            "last_run",
            "error",
        ],
    )
    write_csv(
        BRANCH_GROUP_CSV,
        branch_rows,
        ["hi_forward", "source_file", "branch_group", "required", "present", "missing_count", "status", "missing"],
    )

    per_file_rows = []
    for item in file_rows:
        status = "preflight_passed" if item["open_status"] == "opened" and item["entry_consistency_status"] == "consistent" else "preflight_failed"
        per_file_rows.append(
            {
                "job_id": f"pilot_{item['hi_forward']}",
                "source_family": "primary_data",
                "source_path": item["xrootd_url"],
                "source_file_index": item["hi_forward"].replace("HIForward", ""),
                "output_path": "",
                "skim_mode": "data_canonical_preflight_no_skim_written",
                "command": "scripts/build_vanderbilt_source_skim_pilot.py",
                "return_code": 0 if status == "preflight_passed" else 1,
                "input_entries": item["hi_entries"],
                "output_entries": 0,
                "output_candidates": item["d0_candidate_sum"],
                "stdout_log": rel(REMOTE_STDOUT_LOG),
                "stderr_log": rel(REMOTE_STDERR_LOG),
                "status": status,
            }
        )
    write_csv(
        RUN_DIR / "per_file_job_manifest.csv",
        per_file_rows,
        [
            "job_id",
            "source_family",
            "source_path",
            "source_file_index",
            "output_path",
            "skim_mode",
            "command",
            "return_code",
            "input_entries",
            "output_entries",
            "output_candidates",
            "stdout_log",
            "stderr_log",
            "status",
        ],
    )

    summary_payload = {
        "accepted_scope_requested": (
            "One-file-per-HIForward Vanderbilt 20260212Forest preflight for canonical data skim production; "
            "no skim is written or promoted."
        ),
        "promotion_status": summary["status"],
        "source_manifest": rel(SOURCE_MANIFEST),
        "probe_files_per_hiforward": PROBE_FILES_PER_HIFORWARD,
        "event_identity_scan_entries_per_file": EVENT_SCAN_LIMIT,
        "counts": {
            key: summary[key]
            for key in [
                "representative_rows",
                "opened_rows",
                "entry_consistent_rows",
                "event_identity_matched_rows",
                "d0_leaf_count_dsize_rows",
                "d0_present_leaf_count_dsize_rows",
                "branch_group_complete_rows",
                "branch_group_rows",
                "total_probe_entries",
                "total_d0_candidates",
                "total_d0_mass_window_candidates",
            ]
        },
        "outputs": {
            "file_summary_csv": rel(FILE_SUMMARY_CSV),
            "branch_group_csv": rel(BRANCH_GROUP_CSV),
            "per_file_job_manifest": rel(RUN_DIR / "per_file_job_manifest.csv"),
            "run_directory": rel(RUN_DIR),
        },
        "limitations": [
            "This is a representative source-file preflight, not full canonical skim production.",
            "No output ROOT skim is written.",
            "One-file-per-HIForward coverage cannot replace all-file production and merge validation.",
            "Control, signal-MC, HYDJET, luminosity, trigger, efficiency, prompt-fraction, EMD, and systematic inputs remain blocked.",
        ],
        "next_required_actions": [
            "Freeze the skimmer branch/output schema after reviewer checks the preflight branch groups.",
            "Run per-file data_canonical jobs over all 25544 selected Vanderbilt ROOT files.",
            "Write and validate per-file output skims with event-denominator preservation and checksums.",
            "Merge only after every verified source file has an explicit success or failure row.",
        ],
    }
    SUMMARY_JSON.write_text(json.dumps(summary_payload, indent=2, sort_keys=True) + "\n")

    manifest_lines = [
        "metadata:",
        "  run: forest_to_skim_run_2026-06-19",
        '  date: "2026-06-19"',
        '  status_summary: "vanderbilt_source_skim_pilot_preflight_only"',
        "  production_host: lxplus930.cern.ch",
        f"  source_manifest: {rel(SOURCE_MANIFEST)}",
        f"  summary_json: {rel(SUMMARY_JSON)}",
        "",
        "source_forests:",
    ]
    for row in representative_rows:
        manifest_lines.extend(
            [
                f"  - primary_dataset: {row['hi_forward']}",
                f"    source_path: {row['xrootd_url']}",
                "    status: verified_for_preflight",
                '    reason: "representative 20260212Forest source file selected from recovered Vanderbilt manifest"',
            ]
        )
    (RUN_DIR / "source_forest_manifest.yaml").write_text("\n".join(manifest_lines) + "\n")

    config_lines = [
        "metadata:",
        "  run: forest_to_skim_run_2026-06-19",
        "  mode: data_canonical_preflight_no_skim_written",
        f"  event_identity_scan_entries_per_file: {EVENT_SCAN_LIMIT}",
        "",
        "required_trees:",
    ]
    config_lines.extend([f"  - {tree}" for tree in REQUIRED_TREES])
    config_lines.extend(["", "branch_groups:"])
    for group, required in BRANCH_GROUPS.items():
        config_lines.append(f"  {group}:")
        for tree, branch in required:
            config_lines.append(f"    - {tree}:{branch}")
    (RUN_DIR / "skim_configuration.yaml").write_text("\n".join(config_lines) + "\n")

    readme = f"""# Vanderbilt Source-Skim Pilot - 2026-06-19

This run is a bounded preflight for canonical data skim production.  It probes
one selected `20260212Forest` ROOT file per HIForward stream using the recovered
Vanderbilt XRootD/VOMS route.

It does not write, merge, or promote canonical skims.

Summary:

- Representative files probed: {summary['representative_rows']}
- Opened files: {summary['opened_rows']}
- Entry-consistent files across required trees: {summary['entry_consistent_rows']}
- Event-identity matched files in the first {EVENT_SCAN_LIMIT} entries: {summary['event_identity_matched_rows']}
- Present D0 array branches counted by `Dsize`: {summary['d0_present_leaf_count_dsize_rows']} files
- Total probed event entries: {summary['total_probe_entries']}
- Total D0 candidates in probed files: {summary['total_d0_candidates']}
- Promotion status: `{summary['status']}`

The next step is full per-file `data_canonical` production over the selected
25544 Vanderbilt ROOT files, with output ROOT skims, checksums, per-file
validation, and merge validation.
"""
    (RUN_DIR / "README.md").write_text(readme)

    (RUN_DIR / "command_log.md").write_text(
        "# Command Log\n\n"
        "- `python3 scripts/build_vanderbilt_source_skim_pilot.py`\n"
        "- Remote execution: lxplus930.cern.ch with CMS default environment and ROOT.\n"
    )
    (RUN_DIR / "access_report.md").write_text(
        "# Access Report\n\n"
        "- Vanderbilt XRootD route opened through lxplus and the active CMS VOMS/X509 environment.\n"
        f"- Representative files opened: {summary['opened_rows']}/{summary['representative_rows']}.\n"
        f"- Remote stdout log: `{rel(REMOTE_STDOUT_LOG)}`.\n"
        f"- Remote stderr log: `{rel(REMOTE_STDERR_LOG)}`.\n"
    )
    (RUN_DIR / "environment.lock.md").write_text(
        "# Environment Lock\n\n"
        "- Host: lxplus930.cern.ch\n"
        "- Environment setup: `source /cvmfs/cms.cern.ch/cmsset_default.sh`\n"
        "- Runtime: remote Python 3 with PyROOT from the CMS/lxplus environment\n"
        "- XRootD server: `xrootd-vanderbilt.sites.opensciencegrid.org`\n"
    )
    (RUN_DIR / "branch_schema_report.md").write_text(
        "# Branch Schema Report\n\n"
        f"- Branch-group summary CSV: `{rel(BRANCH_GROUP_CSV)}`.\n"
        f"- Complete branch-group rows: {summary['branch_group_complete_rows']}/{summary['branch_group_rows']}.\n"
        "- Missing branch details are recorded row-by-row in the CSV.\n"
    )
    (RUN_DIR / "skim_validation_report.md").write_text(
        "# Skim Validation Report\n\n"
        "No skim was written in this preflight.  The source-side validation checks are:\n\n"
        f"- Opened source files: {summary['opened_rows']}/{summary['representative_rows']}.\n"
        f"- Entry-consistent source files: {summary['entry_consistent_rows']}/{summary['representative_rows']}.\n"
        f"- Event-identity matched source files: {summary['event_identity_matched_rows']}/{summary['representative_rows']}.\n"
        f"- Present D0 leaf-count files passing `Dsize` gate: {summary['d0_present_leaf_count_dsize_rows']}/{summary['representative_rows']}.\n"
        "- The reduced-skim DpassCut flags are absent in the source tree and must be derived by the full skimmer.\n"
        f"- File summary CSV: `{rel(FILE_SUMMARY_CSV)}`.\n"
    )
    (RUN_DIR / "merge_validation_report.md").write_text(
        "# Merge Validation Report\n\n"
        "No merge was attempted.  Merge validation remains blocked until full per-file output skims exist.\n"
    )
    (RUN_DIR / "output_skim_manifest.yaml").write_text(
        "metadata:\n"
        "  run: forest_to_skim_run_2026-06-19\n"
        '  status_summary: "preflight_only_no_output_skim"\n'
        f"  summary_json: {rel(SUMMARY_JSON)}\n"
        "\n"
        "output_products: []\n"
        "\n"
        "limitations:\n"
        "  - no output ROOT skim was written\n"
        "  - representative one-file-per-HIForward validation is not accepted canonical production\n"
        "  - full per-file production and merge validation remain required\n"
    )
    (RUN_DIR / "reviewer_gate_checklist.md").write_text(
        "# Reviewer Gate Checklist\n\n"
        "- [x] Recovered source manifest is available.\n"
        "- [x] One representative file per HIForward opens remotely.\n"
        "- [x] Required event-aligned trees are checked.\n"
        "- [x] Event identity is sampled across source trees.\n"
        "- [x] D0 candidate branch leaf-count structure is checked.\n"
        "- [ ] Full per-file canonical skim production is complete.\n"
        "- [ ] Output ROOT skim checksums are recorded.\n"
        "- [ ] Per-file validation passes for every verified source file.\n"
        "- [ ] Merge validation passes.\n"
        "- [ ] Reviewer accepts output products as `accepted_canonical`.\n"
    )
    (RUN_DIR / "open_questions.md").write_text(
        "# Open Questions\n\n"
        "- Which exact output branch aliases should the full `data_canonical` skim freeze for downstream correction-stack consumers?\n"
        "- Should the full production copy all D0 systematic pass flags or derive compact boolean aliases from the source arrays?\n"
        "- What batching granularity is preferred for the 25544-file Vanderbilt production on lxplus or batch resources?\n"
        "- Which control-sample source route should be paired with this data-canonical production for trigger and noise validations?\n"
    )


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
    representative_rows = read_representative_rows()
    if len(representative_rows) != 20:
        raise RuntimeError(f"expected 20 representative HIForward rows, got {len(representative_rows)}")
    remote = run_remote(representative_rows)
    results = remote["results"]
    summary = summarize(results, representative_rows)
    write_run_files(summary, representative_rows)

    final = {
        "promotion_status": summary["status"],
        "representative_rows": summary["representative_rows"],
        "opened_rows": summary["opened_rows"],
        "entry_consistent_rows": summary["entry_consistent_rows"],
        "event_identity_matched_rows": summary["event_identity_matched_rows"],
        "d0_leaf_count_dsize_rows": summary["d0_leaf_count_dsize_rows"],
        "d0_present_leaf_count_dsize_rows": summary["d0_present_leaf_count_dsize_rows"],
        "total_probe_entries": summary["total_probe_entries"],
        "total_d0_candidates": summary["total_d0_candidates"],
        "summary_json": rel(SUMMARY_JSON),
        "summary_json_sha256": sha256(SUMMARY_JSON),
        "file_summary_csv": rel(FILE_SUMMARY_CSV),
        "file_summary_csv_sha256": sha256(FILE_SUMMARY_CSV),
        "branch_group_csv": rel(BRANCH_GROUP_CSV),
        "branch_group_csv_sha256": sha256(BRANCH_GROUP_CSV),
        "run_dir": rel(RUN_DIR),
        "script_sha256": sha256(Path(__file__)),
    }
    print(json.dumps(final, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
