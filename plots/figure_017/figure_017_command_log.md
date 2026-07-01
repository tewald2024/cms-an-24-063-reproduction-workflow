# Figure 017 Command Log

Date: 2026-06-15

## Scope And Containment

All reads and writes were scoped to the active workspace:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

No files were read, listed, searched, copied, or modified outside the workspace. No ROOT files were copied locally. New files were written only under:

```text
plots/figure_017/
```

## Requirement Discovery

Read workflow and contract files:

```text
sed -n '1,260p' master_agent/PLOT_AND_CHECK_MATRIX.md
sed -n '1,260p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '1,260p' master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
sed -n '1,320p' master_agent/contracts/analysis_contract.yaml
sed -n '1,320p' master_agent/TWIKI_DATASET_INVENTORY.md
```

Relevant result:

```text
PLOT_AND_CHECK_MATRIX.md assigns Figures 011-018 to HF gap threshold scans, event-selection efficiency scans, direct/resolved gap efficiency, and data/MC multiplicity or track checks.
analysis_contract.yaml defines gamma_N as Xn0n with the HF-plus gap convention and gives the nominal HF-plus threshold as 9.2 GeV.
STANDALONE_ANALYSIS_BLUEPRINT.md defines selected high-purity track requirements and requires MC manifests, pthat stitching, and reweighting before MC-derived comparisons are analysis-ready.
```

Read adjacent or nearby artifacts:

```text
sed -n '1,260p' plots/figure_008/figure_008_validation.md
sed -n '1,280p' plots/figure_008/make_figure_008.py
sed -n '1,260p' plots/figure_009/figure_009_validation.md
sed -n '1,300p' plots/figure_009/make_figure_009.py
sed -n '1,260p' plots/figure_011/figure_011_missing_inputs.md
sed -n '1,260p' plots/figure_012/figure_012_missing_inputs.md
sed -n '1,260p' plots/figure_013/figure_013_missing_inputs.md
sed -n '1,260p' plots/figure_014/figure_014_missing_inputs.md
sed -n '1,260p' plots/figure_015/figure_015_missing_inputs.md
sed -n '1,260p' plots/figure_010/figure_010_missing_inputs.md
sed -n '1,260p' plots/figure_001/figure_001_validation.md
```

Relevant result:

```text
Figure 008 verifies the reduced 2023 data skim contains event-level HF branches and nTrackInAcceptanceHP.
Figures 011-015 document absence of local mc_manifest.yaml, pthat_weights.csv, event_efficiency.csv, d0_efficiency.csv, D0 reweighting products, and generated-D0 denominator products.
Figure 010 documents that the accessible MC candidates do not contain the nominal resolved process ID needed for direct/resolved comparisons.
Figure 001 verifies the accessible prompt PhotonBeamA pthat0 MC skim and its process-ID branch.
```

Search for the Figure 017 target:

```text
rg -n "Figure 0?17|Fig\\.? ?17|Figure 17|charged hadron|charged-hadron|selected high-purity|high-purity tracks|HF Plus Emax|9\\.2|gammaN" D0_analysis_note_extracted.txt
sed -n '1000,1065p' D0_analysis_note_extracted.txt
```

Relevant result:

```text
D0_analysis_note_extracted.txt lines 1028-1030 identify Figure 017 as a data/MC comparison of selected high-purity track count, charged-hadron pT, and charged-hadron eta for gammaN events at HF Plus Emax threshold 9.2 GeV in the high-statistics D0 bin.
The surrounding extracted-text region shows the displayed D0 bin as 5 < pT(D0) < 8 GeV/c and -1 < y(D0) < 0.
```

Search local branch sidecars for track, charged-hadron, and weighting evidence:

```text
rg -n "\"name\": \"(nTrack|trk|track|Trk|charged|hadron|pt|eta|Dpt|Dy|Dmass|Dpass|ProcessID|weight|Weight|pthat|Gpt|Gy)" plots/figure_008/figure_008_gap_event_shape_data.json plots/figure_001/figure_001_process_id_data.json
rg -n "nTrack|Track|track|Trk|charged|hadron|Dpt|Dy|Dmass|Dpass|ProcessID|weight|Weight|pthat|Gpt|Gy" plots/figure_008/figure_008_gap_event_shape_data.json plots/figure_001/figure_001_process_id_data.json
```

Relevant result:

```text
Both audited local sidecars contain nTrackInAcceptanceHP and D0-candidate variables Dpt, Dy, Dmass, and DpassCutNominal.
The track-like branches found locally are D0-candidate daughter branches such as Dtrk1Pt, Dtrk1Eta, Dtrk2Pt, and Dtrk2Eta, not inclusive charged-hadron vectors.
No local sidecar evidence for event/sample weight or pthat-weight branches was found.
```

Search for derived MC inputs:

```text
find master_agent plots -maxdepth 4 -type f -iname '*eff*' -o -iname '*manifest*' -o -iname '*weight*' -o -iname '*pthat*'
```

Relevant result:

```text
No derived efficiency, manifest, pthat, or weight products were returned by this search.
```

## CERN Branch Audit

Initial interactive command:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Result:

```text
Stopped with Ctrl-C before execution because the PTY echoed and mangled one input line while entering the remote script. No evidence from this attempt was used.
```

Non-escalated non-interactive retry:

```text
printf '%s\n' '<remote audit script>' | ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Result:

```text
ssh: Could not resolve hostname lxplus.cern.ch: -65563
```

Escalated non-interactive retry:

```text
printf '%s\n' '<remote audit script>' | ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote script:

```python
import json
import re
import ROOT

ROOT.gROOT.SetBatch(True)

samples = [
    {
        "key": "data_reduced_skim",
        "label": "2023 UPC D0 reduced data skim used by Figure 008",
        "root_url": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root",
    },
    {
        "key": "mc_prompt_photon_beam_a_pthat0",
        "label": "2024 prompt PhotonBeamA pthat0 MC skim used by Figure 001",
        "root_url": "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root",
    },
]

tree_name = "Tree"
core_branches = [
    "HFEMaxPlus", "ZDCgammaN", "gapgammaN", "selectedVtxFilter",
    "cscTightHalo2015Filter", "nVtx", "nTrackInAcceptanceHP",
    "Dpt", "Dy", "Dmass", "DpassCutNominal",
]
charged_hadron_candidate_names = [
    "trkPt", "trkEta", "TrkPt", "TrkEta", "trackPt", "trackEta",
    "TrackPt", "TrackEta", "chargedHadronPt", "chargedHadronEta",
    "chargedPt", "chargedEta", "hadronPt", "hadronEta", "chPt", "chEta",
    "pfPt", "pfEta", "PFpt", "PFeta", "PFCand_pt", "PFCand_eta",
    "pfCandPt", "pfCandEta", "pfCand_pt", "pfCand_eta",
    "pfcand_pt", "pfcand_eta", "candPt", "candEta",
]
weight_candidate_names = [
    "weight", "Weight", "eventWeight", "EventWeight", "genWeight", "GenWeight",
    "pthat", "pThat", "pthatWeight", "pThatWeight", "sampleWeight", "SampleWeight",
]
interest_regex = re.compile(r"(trk|track|charged|hadron|pf|pfcand|cand|eta|pt|weight|pthat)", re.IGNORECASE)

result = {"ok": True, "tree_name": tree_name, "samples": []}

for sample in samples:
    row = dict(sample)
    f = ROOT.TFile.Open(sample["root_url"], "READ")
    if not f or f.IsZombie():
        row.update({"ok": False, "failure": "open_failed"})
        result["samples"].append(row)
        continue
    t = f.Get(tree_name)
    if not t:
        row.update({"ok": False, "failure": "missing_tree"})
        result["samples"].append(row)
        continue
    branch_info = []
    branch_names = []
    for br in t.GetListOfBranches():
        name = br.GetName()
        branch_names.append(name)
        branch_info.append({"name": name, "class": br.GetClassName(), "title": br.GetTitle()})
    row["ok"] = True
    row["entries"] = int(t.GetEntries())
    row["branch_count"] = len(branch_names)
    row["missing_core_branches"] = [name for name in core_branches if name not in branch_names]
    row["present_core_branches"] = [name for name in core_branches if name in branch_names]
    row["present_charged_hadron_candidate_names"] = [name for name in charged_hadron_candidate_names if name in branch_names]
    row["present_weight_candidate_names"] = [name for name in weight_candidate_names if name in branch_names]
    row["branches_matching_interest_regex"] = [info for info in branch_info if interest_regex.search(info["name"])]
    row["all_branch_names"] = sorted(branch_names)
    if not row["missing_core_branches"]:
        selection = "selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && ZDCgammaN && HFEMaxPlus<9.2"
        candidate_selection = selection + " && Sum$(Dpt>5 && Dpt<8 && Dy>-1 && Dy<0 && DpassCutNominal)>0"
        row["gammaN_hfplus_9p2_event_count"] = int(t.GetEntries(selection))
        row["gammaN_hfplus_9p2_d0bin_event_count"] = int(t.GetEntries(candidate_selection))
    result["samples"].append(row)

print("JSON_RESULT_START")
print(json.dumps(result, sort_keys=True, indent=2))
print("JSON_RESULT_END")
```

Remote audit output summary:

```json
{
  "data_reduced_skim": {
    "entries": 54386911,
    "branch_count": 80,
    "missing_core_branches": [],
    "present_charged_hadron_candidate_names": [],
    "present_weight_candidate_names": [],
    "gammaN_hfplus_9p2_event_count": 25107410,
    "gammaN_hfplus_9p2_d0bin_event_count": 287
  },
  "mc_prompt_photon_beam_a_pthat0": {
    "entries": 48043545,
    "branch_count": 107,
    "missing_core_branches": [],
    "present_charged_hadron_candidate_names": [],
    "present_weight_candidate_names": [],
    "gammaN_hfplus_9p2_event_count": 0,
    "gammaN_hfplus_9p2_d0bin_event_count": 0
  }
}
```

Data branch names returned by the audit:

```text
ClusterCompatibilityFilter, Dalpha, Dchi2cl, Ddtheta, Dip3D, Dip3derr, DisSignalCalc, DisSignalCalcFeeddown, DisSignalCalcPrompt, Dmass, DpassCut23LowPt, DpassCut23PAS, DpassCut23PASSystDalpha, DpassCut23PASSystDchi2cl, DpassCut23PASSystDsvpvSig, DpassCut23PASSystDtrkPt, DpassCutLoose, DpassCutNominal, DpassCutSystDalpha, DpassCutSystDalphaDdtheta, DpassCutSystDchi2cl, DpassCutSystDdtheta, DpassCutSystDsvpvSig, DpassCutSystDtrkPt, Dpt, Dsize, DsvpvDisErr, DsvpvDisErr_2D, DsvpvDistance, DsvpvDistance_2D, Dtrk1Eta, Dtrk1MassHypo, Dtrk1P, Dtrk1PixelHit, Dtrk1Pt, Dtrk1PtErr, Dtrk1StripHit, Dtrk2Eta, Dtrk2MassHypo, Dtrk2P, Dtrk2PixelHit, Dtrk2Pt, Dtrk2PtErr, Dtrk2StripHit, Dy, Event, HFEMaxMinus, HFEMaxMinus_eta5, HFEMaxMinus_forest, HFEMaxMinus_pt0p1, HFEMaxPlus, HFEMaxPlus_eta5, HFEMaxPlus_forest, HFEMaxPlus_pt0p1, Lumi, Ngamma, ProcessID, Run, VX, VY, VZ, ZDCNgamma, ZDCgammaN, ZDCsumMinus, ZDCsumPlus, clusComp_nPixHits, clusComp_quality, cscTightHalo2015Filter, gammaN, gapNgamma, gapgammaN, isL1ZDCOr, isL1ZDCXORJet12, isL1ZDCXORJet16, isL1ZDCXORJet8, isZeroBias, nTrackInAcceptanceHP, nVtx, selectedBkgFilter, selectedVtxFilter
```

MC branch names returned by the audit:

```text
ClusterCompatibilityFilter, Dalpha, Dchi2cl, Ddtheta, Dgen, Dip3D, Dip3derr, DisSignalCalc, DisSignalCalcFeeddown, DisSignalCalcPrompt, Dmass, DpassCut23LowPt, DpassCut23PAS, DpassCut23PASSystDalpha, DpassCut23PASSystDchi2cl, DpassCut23PASSystDsvpvSig, DpassCut23PASSystDtrkPt, DpassCutLoose, DpassCutNominal, DpassCutSystDalpha, DpassCutSystDalphaDdtheta, DpassCutSystDchi2cl, DpassCutSystDdtheta, DpassCutSystDsvpvSig, DpassCutSystDtrkPt, Dpt, Dsize, DsvpvDisErr, DsvpvDisErr_2D, DsvpvDistance, DsvpvDistance_2D, Dtrk1Eta, Dtrk1KaonScore, Dtrk1MassHypo, Dtrk1P, Dtrk1PionScore, Dtrk1PixelHit, Dtrk1ProtScore, Dtrk1Pt, Dtrk1PtErr, Dtrk1StripHit, Dtrk1dedx, Dtrk2Eta, Dtrk2KaonScore, Dtrk2MassHypo, Dtrk2P, Dtrk2PionScore, Dtrk2PixelHit, Dtrk2ProtScore, Dtrk2Pt, Dtrk2PtErr, Dtrk2StripHit, Dtrk2dedx, Dy, Event, GisSignalCalc, GisSignalCalcFeeddown, GisSignalCalcPrompt, Gpt, Gsize, Gy, HFEMaxMinus, HFEMaxMinus_eta5, HFEMaxMinus_forest, HFEMaxMinus_pt0p1, HFEMaxPlus, HFEMaxPlus_eta5, HFEMaxPlus_forest, HFEMaxPlus_pt0p1, Lumi, Ngamma, ProcessID, Run, VX, VXError, VY, VYError, VZ, VZError, ZDCNgamma, ZDCgammaN, ZDCsumMinus, ZDCsumPlus, clusComp_nPixHits, clusComp_quality, cscTightHalo2015Filter, gammaN, gapNgamma, gapgammaN, isL1ZDCOr, isL1ZDCOr_Max10000, isL1ZDCOr_Max400_Pixel, isL1ZDCOr_Min400_Max10000, isL1ZDCXORJet12, isL1ZDCXORJet16, isL1ZDCXORJet8, isNotBptxOR, isUnpairedBunchBptxMinus, isUnpairedBunchBptxPlus, isZeroBias, isZeroBias_Max10000, isZeroBias_Max400_Pixel, isZeroBias_Min400_Max10000, nTrackInAcceptanceHP, nVtx, selectedBkgFilter, selectedVtxFilter
```

## Decision

No maker script, PNG, PDF, CSV, or JSON plot sidecar was generated. The audited inputs support an aggregate `nTrackInAcceptanceHP` check, but they do not provide inclusive charged-hadron `pT` and `eta` branches or a matched weighted gammaN MC sample. Producing a partial or D0-daughter-track proxy would not satisfy the Figure 017 requirement.

Files written:

```text
plots/figure_017/figure_017_missing_inputs.md
plots/figure_017/figure_017_command_log.md
```
