# Figure 018 Command Log

Date: 2026-06-15

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

## Scope And Containment

All local reads were scoped to the active workspace. No files were read, listed, searched, copied, or modified outside the workspace. No ROOT files were copied locally. New files were written only under:

```text
plots/figure_018/
```

Containment checker:

```text
./scripts/check_codex_containment.sh
```

Result: the checker reported that the OS-level session could read some outside home directories, so the project rule was enforced behaviorally by narrowing every command to workspace paths or explicit CERN ROOT URLs.

## Requirement Discovery

Search the required workflow files and adjacent artifacts:

```text
rg -n "Figure 0?18|figure_018|Fig\\.? ?18|charged|track|High|HF Plus|Emax|gammaN|Data/MC|D0|pT|rapidity|high-purity" master_agent/PLOT_AND_CHECK_MATRIX.md master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md master_agent/TWIKI_DATASET_INVENTORY.md master_agent/contracts/analysis_contract.yaml
rg -n "Figure 0?18|figure_018|Fig\\.? ?18|charged|track|HF Plus|Emax|gammaN|Data/MC|D0|pT|rapidity|missing|branch|weight|normal" plots/figure_008 plots/figure_009 plots/figure_011 plots/figure_012 plots/figure_013 plots/figure_014 plots/figure_015 plots/figure_016
```

Key result: the plot matrix places Figures 011-018 in the HF gap/event-selection/data-MC multiplicity-track block. Adjacent reports document missing pthat/reweighting/efficiency inputs for Figures 013-016.

Read workflow and contract passages:

```text
sed -n '1,120p' master_agent/PLOT_AND_CHECK_MATRIX.md
sed -n '270,330p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '390,410p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '90,160p' master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
sed -n '1,230p' master_agent/contracts/analysis_contract.yaml
```

Key result: confirmed the nominal and high HF Plus thresholds, the gammaN convention, the event-selection context, and the workflow requirement for MC stitching/reweighting products.

Read the local source-text extraction as requirements reference only:

```text
sed -n '1000,1070p' D0_analysis_note_extracted.txt
rg -n "Figure 17|Figure 18|Data/MC ratio|Distribution \\(normalized\\)|chargedhadron|charged hadron|number of selected high purity|Pythia 8 simulation|5 GeV < D|HFPlus|HF Plus" D0_analysis_note_extracted.txt
```

Key result: Figure 018 is the `HF Plus Emax = 15.0 GeV` charged-hadron data/MC comparison for `gammaN`, in the visible `5 < pT(D0) < 8 GeV/c`, `-1 < y(D0) < 0` high-statistics bin.

Search PDF metadata for embedded panel source names:

```text
strings -n 6 master_agent/D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf | rg -n -i "figure 18|fig.?18|charged|hadron|ntrack|track|hf15|15\\.0|hf9\\.2|data.?mc|pythia|high.?stat|Emax"
```

Relevant result:

```text
/compile/Plots/HFsystematic/nTrackAN_HF15.0_pt1_y1.pdf
/compile/Plots/HFsystematic/ptTrackAN_HF15.0_pt1_y1.pdf
/compile/Plots/HFsystematic/etaTrackAN_HF15.0_pt1_y1.pdf
```

These names were used only to identify the requirements-level plot intent.

## Local Branch And Product Checks

Inspect branch inventories already written by earlier makers:

```text
rg -n '"name":' plots/figure_008/figure_008_gap_event_shape_data.json
rg -n '"name":' plots/figure_001/figure_001_process_id_data.json
```

Key result:

```text
data sidecar: 80 branches; contains nTrackInAcceptanceHP and D0 candidate/daughter branches, but no generic charged-hadron pT/eta vector branches.
MC sidecar: 107 branches; contains nTrackInAcceptanceHP, D0 candidate/daughter branches, and generator D0 fields, but no generic charged-hadron pT/eta vector branches.
```

Search for local derived manifests, weights, and reweighting sidecars:

```text
rg --files master_agent plots | rg '(^|/)(mc_manifest\\.ya?ml|dataset_manifest\\.ya?ml|pthat_weight(s|_table)?\\.csv|event_efficiency\\.csv|d0_efficiency\\.csv|.*reweight.*\\.(csv|json|yaml|yml)|.*weight.*\\.(csv|json|yaml|yml))$'
```

Result: no matching artifact files were found.

Search for textual references to weights and normalization:

```text
rg -n "pthat_weights|pthat_weight|mc_manifest|event_efficiency|d0_efficiency|reweight|track multiplicity|additional_track_multiplicity_reweighting|Data/MC|data MC|normaliz|shape|distribution \\(normalized\\)|D0 pT/y reweight" master_agent plots D0_analysis_note_extracted.txt
```

Key result: product names appear as workflow requirements or adjacent missing-input findings, not as usable Figure 018 inputs.

## Read-Only CERN Branch Audit

Command pattern:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python opened or attempted to open these explicit ROOT URLs:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_prompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_nonprompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root
```

The audit tested for these expected charged-hadron or weight branch names:

```text
nTrackInAcceptanceHP
TrackPt, TrackEta, TrkPt, TrkEta, trkPt, trkEta
hiTrackPt, hiTrackEta
chargedHadronPt, chargedHadronEta
pfPt, pfEta, PFpt, PFeta, PFCandPt, PFCandEta
particlePt, particleEta
eventWeight, weight
```

Data skim result:

```json
{
  "key": "data_reduced_2023",
  "ok": true,
  "entries": 54386911,
  "n_branches": 80,
  "expected_presence": {
    "nTrackInAcceptanceHP": true,
    "TrackPt": false,
    "TrackEta": false,
    "TrkPt": false,
    "TrkEta": false,
    "trkPt": false,
    "trkEta": false,
    "hiTrackPt": false,
    "hiTrackEta": false,
    "chargedHadronPt": false,
    "chargedHadronEta": false,
    "pfPt": false,
    "pfEta": false,
    "PFpt": false,
    "PFeta": false,
    "PFCandPt": false,
    "PFCandEta": false,
    "particlePt": false,
    "particleEta": false,
    "eventWeight": false,
    "weight": false
  }
}
```

Prompt PhotonBeamA pthat0 MC result:

```json
{
  "key": "mc_prompt_beamA_pthat0",
  "ok": true,
  "entries": 48043545,
  "n_branches": 107,
  "expected_presence": {
    "nTrackInAcceptanceHP": true,
    "TrackPt": false,
    "TrackEta": false,
    "TrkPt": false,
    "TrkEta": false,
    "trkPt": false,
    "trkEta": false,
    "hiTrackPt": false,
    "hiTrackEta": false,
    "chargedHadronPt": false,
    "chargedHadronEta": false,
    "pfPt": false,
    "pfEta": false,
    "PFpt": false,
    "PFeta": false,
    "PFCandPt": false,
    "PFCandEta": false,
    "particlePt": false,
    "particleEta": false,
    "eventWeight": false,
    "weight": false
  }
}
```

BeamB pthat0 prompt/nonprompt paths:

```json
[
  {
    "key": "mc_prompt_beamB_pthat0",
    "ok": false,
    "failure": "open_exception",
    "exception": "Failed to open file root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_prompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root"
  },
  {
    "key": "mc_nonprompt_beamB_pthat0",
    "ok": false,
    "failure": "open_exception",
    "exception": "Failed to open file root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_nonprompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root"
  }
]
```

## Decision

No maker script, PNG, PDF, CSV, or JSON plot sidecar was generated. The available data/MC skims can support only the selected-track-count part of the intended comparison, while Figure 018 also requires charged-hadron `pT` and `eta` distributions plus validated MC weighting and normalization. Producing an `nTrackInAcceptanceHP`-only plot or using D0 daughter-track branches would be a proxy, not a faithful Figure 018 reproduction.

Files written:

```text
plots/figure_018/figure_018_missing_inputs.md
plots/figure_018/figure_018_command_log.md
```
