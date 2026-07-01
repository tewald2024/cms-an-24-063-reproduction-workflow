#!/usr/bin/env python3
"""Build limited local ROOT skims from accepted EOS D0 reduced trees.

These are not source-forest canonical skims. They are compact local products
derived from already-existing reduced EOS skims, with enough provenance to feed
smoke checks, raw-yield probes, and offline ZDC/HF/D0 diagnostics.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import ROOT


TREE = "Tree"

SOURCES = [
    {
        "id": "data_merged_d0_candidate_events",
        "role": "data_micro_candidate",
        "path": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root",
        "filter": "Dsize > 0",
        "filter_label": "events_with_at_least_one_D0_candidate",
    },
    {
        "id": "emptybx_control_event_slim",
        "role": "emptybx_control_limited",
        "path": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIEmptyBX_HIRun2023A_PromptReco_v2.root",
        "filter": "",
        "filter_label": "all_entries_event_level_branches",
    },
    {
        "id": "zerobias_control_event_slim",
        "role": "zerobias_control_limited",
        "path": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIPhysicsRawPrime0-5_HIRun2023A_ZB_374970.root",
        "filter": "",
        "filter_label": "all_entries_event_level_branches",
    },
    {
        "id": "mc_prompt_beamA_pthat0_candidate_events",
        "role": "signal_mc_pthat0_limited",
        "path": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/260203/Dzero_260203_HiForest_260120_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_Dpt1_PF0p1.root",
        "filter": "Dsize > 0",
        "filter_label": "events_with_at_least_one_D0_candidate",
    },
    {
        "id": "mc_nonprompt_beamA_pthat0_candidate_events",
        "role": "signal_mc_pthat0_limited",
        "path": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/260203/Dzero_260203_HiForest_260120_nonprompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_Dpt1_PF0p1.root",
        "filter": "Dsize > 0",
        "filter_label": "events_with_at_least_one_D0_candidate",
    },
    {
        "id": "mc_prompt_beamB_pthat0_candidate_events",
        "role": "signal_mc_pthat0_limited",
        "path": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/260203/Dzero_260203_HiForest_260120_prompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root",
        "filter": "Dsize > 0",
        "filter_label": "events_with_at_least_one_D0_candidate",
    },
    {
        "id": "mc_nonprompt_beamB_pthat0_candidate_events",
        "role": "signal_mc_pthat0_limited",
        "path": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/260203/Dzero_260203_HiForest_260120_nonprompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root",
        "filter": "Dsize > 0",
        "filter_label": "events_with_at_least_one_D0_candidate",
    },
]

DESIRED_BRANCHES = [
    "Run",
    "Event",
    "Lumi",
    "ProcessID",
    "clusComp_nPixHits",
    "clusComp_quality",
    "VX",
    "VY",
    "VZ",
    "VXError",
    "VYError",
    "VZError",
    "nVtx",
    "isL1ZDCOr",
    "isL1ZDCOr_Min400_Max10000",
    "isL1ZDCOr_Max400_Pixel",
    "isL1ZDCOr_Max10000",
    "isL1ZDCXORJet8",
    "isL1ZDCXORJet12",
    "isL1ZDCXORJet16",
    "isZeroBias",
    "isZeroBias_Min400_Max10000",
    "isZeroBias_Max400_Pixel",
    "isZeroBias_Max10000",
    "selectedBkgFilter",
    "selectedVtxFilter",
    "ClusterCompatibilityFilter",
    "cscTightHalo2015Filter",
    "ZDCgammaN",
    "ZDCNgamma",
    "gapgammaN",
    "gapNgamma",
    "gammaN",
    "Ngamma",
    "ZDCsumPlus",
    "ZDCsumMinus",
    "HFEMaxPlus",
    "HFEMaxPlus_forest",
    "HFEMaxPlus_eta5",
    "HFEMaxPlus_pt0p1",
    "HFEMaxMinus",
    "HFEMaxMinus_forest",
    "HFEMaxMinus_eta5",
    "HFEMaxMinus_pt0p1",
    "nTrackInAcceptanceHP",
    "Dsize",
    "Dpt",
    "Dy",
    "Dmass",
    "Dtrk1Pt",
    "Dtrk1PtErr",
    "Dtrk1Eta",
    "Dtrk1MassHypo",
    "Dtrk1PixelHit",
    "Dtrk1StripHit",
    "Dtrk1P",
    "Dtrk2Pt",
    "Dtrk2PtErr",
    "Dtrk2Eta",
    "Dtrk2MassHypo",
    "Dtrk2PixelHit",
    "Dtrk2StripHit",
    "Dtrk2P",
    "Dchi2cl",
    "DsvpvDistance",
    "DsvpvDisErr",
    "DsvpvDistance_2D",
    "DsvpvDisErr_2D",
    "Dip3D",
    "Dip3derr",
    "Dalpha",
    "Ddtheta",
    "DpassCutNominal",
    "DpassCutLoose",
    "DpassCutSystDsvpvSig",
    "DpassCutSystDtrkPt",
    "DpassCutSystDalpha",
    "DpassCutSystDalphaDdtheta",
    "DpassCutSystDdtheta",
    "DpassCutSystDchi2cl",
    "Dgen",
    "DisSignalCalc",
    "DisSignalCalcPrompt",
    "DisSignalCalcFeeddown",
    "Gsize",
    "Gpt",
    "Gy",
    "GisSignalCalc",
    "GisSignalCalcPrompt",
    "GisSignalCalcFeeddown",
]

EVENT_ONLY_BRANCHES = [
    "Run",
    "Event",
    "Lumi",
    "ProcessID",
    "clusComp_nPixHits",
    "clusComp_quality",
    "VX",
    "VY",
    "VZ",
    "VXError",
    "VYError",
    "VZError",
    "nVtx",
    "isL1ZDCOr",
    "isL1ZDCXORJet8",
    "isL1ZDCXORJet12",
    "isL1ZDCXORJet16",
    "isZeroBias",
    "selectedBkgFilter",
    "selectedVtxFilter",
    "ClusterCompatibilityFilter",
    "cscTightHalo2015Filter",
    "ZDCgammaN",
    "ZDCNgamma",
    "gapgammaN",
    "gapNgamma",
    "ZDCsumPlus",
    "ZDCsumMinus",
    "HFEMaxPlus",
    "HFEMaxPlus_forest",
    "HFEMaxPlus_eta5",
    "HFEMaxPlus_pt0p1",
    "HFEMaxMinus",
    "HFEMaxMinus_forest",
    "HFEMaxMinus_eta5",
    "HFEMaxMinus_pt0p1",
    "nTrackInAcceptanceHP",
]


def branch_names(path: str) -> set[str]:
    root_file = ROOT.TFile.Open(path, "READ")
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open {path}")
    tree = root_file.Get(TREE)
    if not tree:
        raise OSError(f"missing tree {TREE} in {path}")
    return {branch.GetName() for branch in tree.GetListOfBranches()}


def vector_of_strings(items: list[str]):
    vec = ROOT.std.vector("string")()
    for item in items:
        vec.push_back(item)
    return vec


def make_one(source: dict, out_dir: Path, limit: int | None = None) -> dict:
    out_path = out_dir / f"{source['id']}.root"
    names = branch_names(source["path"])
    desired = EVENT_ONLY_BRANCHES if source["filter"] == "" else DESIRED_BRANCHES
    branches = [branch for branch in desired if branch in names]

    df = ROOT.RDataFrame(TREE, source["path"])
    input_entries = int(df.Count().GetValue())
    filtered = df.Filter(source["filter"]) if source["filter"] else df
    if limit is not None:
        filtered = filtered.Range(limit)
    output_entries = int(filtered.Count().GetValue())
    filtered.Snapshot(TREE, str(out_path), vector_of_strings(branches))

    return {
        "id": source["id"],
        "role": source["role"],
        "source_path": source["path"],
        "output_path": str(out_path),
        "tree": TREE,
        "filter": source["filter"],
        "filter_label": source["filter_label"],
        "limit": limit,
        "input_entries": input_entries,
        "output_entries": output_entries,
        "branches": branches,
        "missing_desired_branches": [branch for branch in desired if branch not in names],
        "status": "produced_limited",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--only", action="append", help="Product id to build; may be repeated")
    parser.add_argument("--limit", type=int, default=None, help="Optional entry cap after filtering")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    selected = [src for src in SOURCES if not args.only or src["id"] in set(args.only)]
    results = [make_one(src, args.out_dir, args.limit) for src in selected]

    manifest_path = args.out_dir / "produced_limited_skim_manifest.json"
    manifest_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {manifest_path}")
    for result in results:
        print(result["id"], result["output_entries"], result["output_path"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
