# Figure 021 Command Log

Date: 2026-06-15

## Scope

Task: regenerate Figure 021 if real inputs exist; otherwise produce a missing-input report. Local writes were confined to:

```text
plots/figure_021/
```

No ROOT files were copied locally.

## Required Local Inspections

Confirm workspace:

```text
pwd
```

Result:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Search the required workflow files, note extraction, and adjacent plot reports:

```text
rg -n "Figure 021|Figure 21|figure_021|021|empty rapidity|rapidity-gap|rapidity gap|gap definition|3\\.0|3\\.8|5\\.2|D rapidity" master_agent/PLOT_AND_CHECK_MATRIX.md master_agent/contracts/analysis_contract.yaml D0_analysis_note_extracted.txt plots -g '!*__pycache__*'
rg --files plots master_agent | sort
```

Key findings:

- `master_agent/PLOT_AND_CHECK_MATRIX.md` assigns Figures 020-022 to event-selection efficiency maps and projections, including the alternate rapidity-gap definition.
- `master_agent/contracts/analysis_contract.yaml` defines the nominal rapidity-gap eta window as `3.0 < |eta| < 5.2`.
- `D0_analysis_note_extracted.txt` around Figure 021 identifies the comparison between `3.0 < |eta| < 5.2` and `3.8 < |eta| < 5.2`, versus generated D rapidity, with a ratio to no cut.
- Adjacent Figure 013-016 reports document missing generated-D0 denominator, pthat/reweighting, and event-efficiency products.
- Adjacent Figure 018 reports document missing PF/charged-hadron vector branches in the accessible data and MC skims.

Read exact requirement sections:

```text
sed -n '1,80p' master_agent/PLOT_AND_CHECK_MATRIX.md
sed -n '80,130p' master_agent/contracts/analysis_contract.yaml
sed -n '1268,1322p' D0_analysis_note_extracted.txt
sed -n '380,420p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '205,225p' master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
```

Key findings:

- Figure 021 requires an event-selection efficiency, not a reconstructed-candidate count.
- The local workflow defines event-selection efficiency as selected generated-D0 count divided by generated-D0 count.
- The workflow requires pthat stitching and D0 pT/y reweighting before efficiency products are analysis-ready.

Read adjacent reports:

```text
sed -n '1,240p' plots/figure_013/figure_013_missing_inputs.md
sed -n '1,220p' plots/figure_014/figure_014_missing_inputs.md
sed -n '1,240p' plots/figure_015/figure_015_missing_inputs.md
sed -n '1,240p' plots/figure_016/figure_016_missing_inputs.md
sed -n '1,220p' plots/figure_018/figure_018_missing_inputs.md
sed -n '1,220p' plots/figure_019/figure_019_missing_inputs.md
```

Key findings:

- Figure 013/014 missing-input reports establish that threshold-dependent generated-D0 event-efficiency products are absent.
- Figure 015/016 missing-input reports establish that direct/resolved event-efficiency maps are absent and that `Dgen` is only documented locally as a candidate-level branch.
- Figure 018 missing-input report establishes that accessible skims do not expose generic PF candidate eta/energy arrays.

Search for derived products and manifests:

```text
rg --files master_agent plots | rg '(^|/)(mc_manifest\\.ya?ml|dataset_manifest\\.ya?ml|pthat_weight(s|_table)?\\.csv|event_efficiency\\.csv|d0_efficiency\\.csv|.*eff.*\\.(csv|json|yaml|yml)|.*reweight.*\\.(csv|json|yaml|yml)|.*weight.*\\.(csv|json|yaml|yml))$'
```

Result:

```text
(no matching usable derived-efficiency, pthat, reweighting, or manifest products)
```

Inspect local branch sidecars and prior branch audits:

```text
sed -n '80,190p' plots/figure_008/figure_008_gap_event_shape_data.json
sed -n '1,160p' plots/figure_001/figure_001_process_id_data.json
sed -n '100,230p' plots/figure_018/figure_018_command_log.md
```

Key findings:

- Local sidecars show nominal `gapgammaN`, `gapNgamma`, `HFEMaxPlus`, `HFEMaxMinus`, and several precomputed HF `Emax` variants.
- They do not document a `3.8 < |eta| < 5.2` branch or PF candidate eta/energy arrays.

## Read-Only CERN Branch Audit

Command pattern:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python opened or attempted to open these ROOT URLs:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_prompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_nonprompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
```

Expected branch classes tested:

```text
generated-D fields: Gsize, Gpt, Gy, GisSignalCalc*
D0 candidate fields: Dpt, Dy, Dgen
nominal gap fields: gapgammaN, gapNgamma, HFEMaxPlus, HFEMaxMinus
narrow-gap candidates: HFEMax*_eta3p8, HFEMax*_3p8, gap*_eta3p8, gap*_3p8
PF/HF arrays: PFpt/PFeta/PFEnergy, pfPt/pfEta/pfEnergy, PFCandPt/PFCandEta/PFCandEnergy
weights: eventWeight, weight, pthatWeight
```

Prompt PhotonBeamA D0 signal-MC result:

```json
{
  "key": "prompt_GNucleusToD0_PhotonBeamA_pthat0",
  "ok": true,
  "tree": "Tree",
  "entries": 48043545,
  "n_branches": 107,
  "present_relevant": [
    "ProcessID",
    "selectedVtxFilter",
    "cscTightHalo2015Filter",
    "ClusterCompatibilityFilter",
    "nVtx",
    "ZDCgammaN",
    "ZDCNgamma",
    "gapgammaN",
    "gapNgamma",
    "HFEMaxPlus",
    "HFEMaxMinus",
    "HFEMaxPlus_forest",
    "HFEMaxMinus_forest",
    "HFEMaxPlus_eta5",
    "HFEMaxMinus_eta5",
    "HFEMaxPlus_pt0p1",
    "HFEMaxMinus_pt0p1",
    "Dpt",
    "Dy",
    "Dgen",
    "Gsize",
    "Gpt",
    "Gy",
    "GisSignalCalc",
    "GisSignalCalcPrompt",
    "GisSignalCalcFeeddown"
  ],
  "absent_for_figure_021": [
    "HFEMaxPlus_eta3p8",
    "HFEMaxMinus_eta3p8",
    "HFEMaxPlus_3p8",
    "HFEMaxMinus_3p8",
    "gapgammaN_eta3p8",
    "gapNgamma_eta3p8",
    "gapgammaN_3p8",
    "gapNgamma_3p8",
    "PFpt",
    "PFeta",
    "PFEnergy",
    "pfPt",
    "pfEta",
    "pfEnergy",
    "PFCandPt",
    "PFCandEta",
    "PFCandEnergy",
    "particlePt",
    "particleEta",
    "particleEnergy",
    "chargedHadronPt",
    "chargedHadronEta",
    "eventWeight",
    "weight",
    "pthatWeight"
  ]
}
```

BeamB D0 signal-MC paths:

```json
[
  {
    "key": "prompt_GNucleusToD0_PhotonBeamB_pthat0",
    "ok": false,
    "failure": "open_exception",
    "exception": "Failed to open file root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_prompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root"
  },
  {
    "key": "nonprompt_GNucleusToD0_PhotonBeamB_pthat0",
    "ok": false,
    "failure": "open_exception",
    "exception": "Failed to open file root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_nonprompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root"
  }
]
```

QCD photonuclear skim result summary:

```text
Both checked QCD skims opened and contained nominal HF Emax/gap fields plus generated-like D fields, but no 3.8 narrow-gap branches, no PF candidate eta/energy arrays, and no event/pthat weight branches. They are not a replacement for the required signal-MC efficiency product.
```

## Decision

No maker script, PNG, PDF, CSV, or JSON plot sidecar was generated. A faithful Figure 021 requires either precomputed generated-D rapidity efficiency inputs for both eta-gap definitions, or PF/HF candidate eta-energy information to recompute both definitions from signal MC. The accessible skims provide nominal gap scalars and candidate/generator-like fields only, so producing a nominal-boolean or unrelated-HF proxy would be misleading.

Files written:

```text
plots/figure_021/figure_021_missing_inputs.md
plots/figure_021/figure_021_command_log.md
```
