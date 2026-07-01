# Figure 021 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 021 plot was not produced.

Figure 021 is an event-selection efficiency comparison in signal MC versus generated D rapidity. It compares two empty rapidity-gap definitions against the same no-gap denominator:

```text
nominal empty gap: 3.0 < |eta| < 5.2
narrow empty gap:  3.8 < |eta| < 5.2
ratio panel:       selected/generated count divided by no-gap generated count
```

No source-document raster image, digitized curve, or prose was copied.

## Requirement Interpreted For Reproduction

A faithful regeneration needs one of the following real input sets:

1. A validated efficiency table with, per generated-D rapidity bin, the no-gap generated denominator and selected/generated numerators for both the nominal `3.0 < |eta| < 5.2` and the narrower `3.8 < |eta| < 5.2` empty-gap definitions.
2. Event-level signal-MC inputs containing generated-D kinematics plus the underlying PF/HF candidate eta and energy information needed to recompute the maximum-energy gap variable for both eta windows.

The numerator and denominator must come from the same signal-MC population, with the workflow-required MC stitching/reweighting provenance. A plot made from reconstructed D0 candidate counts, a fixed nominal `gapgammaN/gapNgamma` boolean, or unrelated HF-noise sidecars would not be the requested event-selection efficiency.

## Verified Local Evidence

The local workflow establishes the figure class and the efficiency definition:

- `master_agent/PLOT_AND_CHECK_MATRIX.md` assigns Figures 020-022 to event-selection efficiency maps and projections, including the alternate rapidity-gap definition.
- `master_agent/contracts/analysis_contract.yaml` defines the nominal rapidity gap as `3.0 < |eta| < 5.2` with side-dependent HF thresholds.
- `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md` defines event-selection efficiency as selected generated-D0 count divided by generated-D0 count, after pthat stitching and D0 pT/y reweighting.
- `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md` requires generated-D0 pT/y event-selection efficiencies, alternative efficiency tables, and reweighting products.
- `D0_analysis_note_extracted.txt` was used only as a requirements reference; around Figure 021 it identifies the two eta windows and the comparison versus generated D rapidity.

Adjacent reports document the same missing upstream efficiency machinery:

- `plots/figure_013/figure_013_missing_inputs.md`: no local generated-D0 denominator artifact, pthat weights, MC manifest, D0 reweighting factors, or event-efficiency table for threshold-dependent event-selection efficiency.
- `plots/figure_014/figure_014_missing_inputs.md`: no threshold-dependent selected-generated-D0 numerators or stitched/reweighted efficiency product for multi-bin event-selection efficiency.
- `plots/figure_015/figure_015_missing_inputs.md` and `plots/figure_016/figure_016_missing_inputs.md`: no direct/resolved threshold-map efficiency products; `Dgen` is documented only as a candidate-level branch in the audited tree, not a standalone generated-D0 denominator table.
- `plots/figure_018/figure_018_missing_inputs.md`: the accessible data and MC skims lack generic PF/charged-hadron eta/energy vector branches.

The local search for canonical derived inputs found none:

```text
mc_manifest.yaml
dataset_manifest.yaml
pthat_weights.csv
pthat_weight_table.csv
event_efficiency.csv
d0_efficiency.csv
validated D0 pT/y reweighting sidecars
validated alternate-gap efficiency sidecars
```

## Focused CERN Branch Audit

A read-only CERN check was run through:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

The check opened or attempted to open the MC ROOT URLs listed in the local inventory and adjacent reports. The only D0 signal-MC skim that opened was:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

It contains one populated candidate tree:

```json
{
  "tree": "Tree",
  "entries": 48043545,
  "n_branches": 107,
  "present": [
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
  ]
}
```

The audit specifically checked for, and did not find, any branch that would make the `3.8 < |eta| < 5.2` gap definition reproducible:

```text
HFEMaxPlus_eta3p8, HFEMaxMinus_eta3p8
HFEMaxPlus_3p8,    HFEMaxMinus_3p8
gapgammaN_eta3p8,  gapNgamma_eta3p8
gapgammaN_3p8,     gapNgamma_3p8
PFpt/PFeta/PFEnergy or pfPt/pfEta/pfEnergy
PFCandPt/PFCandEta/PFCandEnergy
particlePt/particleEta/particleEnergy
chargedHadronPt/chargedHadronEta
eventWeight, weight, pthatWeight
```

The checked BeamB D0 skim paths from the local inventory did not open from the `eoscms` URLs:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_prompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_nonprompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root
```

Two QCD photonuclear skims also opened and showed the same structural limitation: nominal HF `Emax` scalars and generated-like D fields are present, but no `3.8` narrow-gap branch, no PF candidate eta/energy arrays, and no event weights. They are not a replacement for the required signal-MC efficiency product.

## Missing Requirement

The workspace and checked CERN-side skims do not provide:

- a no-gap generated-D rapidity denominator table for the Figure 021 signal-MC population;
- selected/generated-D numerators for both `3.0 < |eta| < 5.2` and `3.8 < |eta| < 5.2`;
- a branch or sidecar with the `3.8 < |eta| < 5.2` maximum PF-candidate energy on the 0n side;
- PF candidate eta/energy vectors from which the nominal and narrow gap decisions can be recomputed consistently;
- pthat stitching weights, D0 pT/y reweighting factors, or a verified MC manifest tying the numerator and denominator to the same weighted signal-MC population;
- a verified BeamB signal-MC skim through the checked EOS paths.

## Why A Proxy Would Be Misleading

Using `gapgammaN`/`gapNgamma` would give only the nominal, precomputed gap decision and cannot create the narrower `3.8 < |eta| < 5.2` curve. Using `HFEMaxPlus`, `HFEMaxMinus`, or their `_eta5`/`_pt0p1` variants would still use precomputed scalar definitions whose eta windows are not the requested `3.8 < |eta| < 5.2` lower bound. Using `Dpt`, `Dy`, `Dgen`, `Gpt`, or `Gy` from the accessible pthat0 candidate tree would also omit the alternate-gap recomputation, the complete signal-MC sample set, and the documented stitching/reweighting provenance.

Those substitutions would produce a selected-candidate or nominal-gap study, not the Figure 021 generated-D rapidity efficiency comparison.

## Required To Complete

To make Figure 021 PASS-ready, provide or generate one of:

- a validated signal-MC efficiency table with no-gap denominators and both nominal/narrow-gap numerators versus generated D rapidity, including raw and weighted counts plus uncertainties; or
- signal-MC ntuples with generated D kinematics, PF/HF candidate eta and energy arrays, event-selection branches, sample weights, and pthat/reweighting metadata sufficient to recompute both gap definitions from the same events.

The completed artifact should archive the per-bin denominator, numerator, efficiency, ratio-to-no-cut, statistical uncertainty, sample labels, gap-definition config, and command provenance in CSV/JSON sidecars.
