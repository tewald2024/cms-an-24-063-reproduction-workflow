# Figure 017 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 017 plot was not produced.

No source-document raster image or prose was copied. The local extracted text was used only as a narrow requirements reference after the workflow files and adjacent figure reports were checked.

## Intended Figure

The local workflow matrix places Figures 011-018 in the trigger/event-selection block covering HF gap threshold scans, event-selection efficiency scans, direct/resolved gap efficiency, and data/MC multiplicity or track checks.

The local source-text extraction narrows Figure 017 to a data/MC validation in the high-statistics D0 bin:

```text
5 < pT(D0) < 8 GeV/c
-1 < y(D0) < 0
gammaN events only
HF Plus Emax threshold = 9.2 GeV
```

The intended comparison has normalized data and MC distributions with Data/MC ratio panels for:

```text
number of selected high-purity tracks
charged-hadron pT, with the charged-hadron eta acceptance applied
charged-hadron eta, with the charged-hadron pT threshold applied
```

## Local Evidence Checked First

Workflow and contract files checked:

```text
master_agent/PLOT_AND_CHECK_MATRIX.md
master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
master_agent/TWIKI_DATASET_INVENTORY.md
master_agent/contracts/analysis_contract.yaml
```

Adjacent and nearby figure artifacts checked:

```text
plots/figure_008/
plots/figure_009/
plots/figure_011/figure_011_missing_inputs.md
plots/figure_012/figure_012_missing_inputs.md
plots/figure_013/figure_013_missing_inputs.md
plots/figure_014/figure_014_missing_inputs.md
plots/figure_015/figure_015_missing_inputs.md
plots/figure_010/figure_010_missing_inputs.md
plots/figure_001/figure_001_validation.md
```

The nearby PASS plots show that the reduced 2023 data skim can support event-level HF and aggregate track-multiplicity checks. The adjacent missing-input reports show that no local MC manifest, pthat stitching product, D0 reweighting product, or derived event-efficiency table is currently available.

## Verified CERN Branch Audit

A focused remote ROOT audit was run through CERN SSH. No ROOT file was copied locally.

Data skim audited:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

MC skim audited:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

Audit summary:

```json
{
  "data_reduced_skim": {
    "entries": 54386911,
    "branch_count": 80,
    "present_core_branches": [
      "HFEMaxPlus",
      "ZDCgammaN",
      "gapgammaN",
      "selectedVtxFilter",
      "cscTightHalo2015Filter",
      "nVtx",
      "nTrackInAcceptanceHP",
      "Dpt",
      "Dy",
      "Dmass",
      "DpassCutNominal"
    ],
    "present_charged_hadron_candidate_names": [],
    "present_weight_candidate_names": [],
    "gammaN_hfplus_9p2_event_count": 25107410,
    "gammaN_hfplus_9p2_d0bin_event_count": 287
  },
  "mc_prompt_photon_beam_a_pthat0": {
    "entries": 48043545,
    "branch_count": 107,
    "present_core_branches": [
      "HFEMaxPlus",
      "ZDCgammaN",
      "gapgammaN",
      "selectedVtxFilter",
      "cscTightHalo2015Filter",
      "nVtx",
      "nTrackInAcceptanceHP",
      "Dpt",
      "Dy",
      "Dmass",
      "DpassCutNominal"
    ],
    "present_charged_hadron_candidate_names": [],
    "present_weight_candidate_names": [],
    "gammaN_hfplus_9p2_event_count": 0,
    "gammaN_hfplus_9p2_d0bin_event_count": 0
  }
}
```

The audited trees contain `nTrackInAcceptanceHP`, so the first panel could be proxied as an aggregate track-count distribution in data. They do not expose inclusive charged-hadron `pT` and `eta` vectors under the checked charged-track/PF-candidate branch names. The branches with track-like names are D0-candidate daughter variables such as `Dtrk1Pt`, `Dtrk1Eta`, `Dtrk2Pt`, and `Dtrk2Eta`; those are not the inclusive charged-hadron population requested by Figure 017.

The audited MC skim also lacks event/sample weight branches under the checked names and has zero events under the requested `ZDCgammaN && HFEMaxPlus < 9.2` event selection. It is therefore not a matched MC input for the Figure 017 gammaN validation.

## Missing Requirements

A faithful Figure 017 requires all of the following:

```text
event-level inclusive charged-hadron pT and eta branches, or validated derived histograms, for data and MC
the exact charged-hadron selection used for the pT and eta panels
a matched gammaN MC sample with nonzero yield in the 5 < pT(D0) < 8, -1 < y(D0) < 0 bin after HF Plus Emax < 9.2 GeV
MC sample weights, pthat stitching, and any D0 pT/y or multiplicity reweighting needed for the displayed MC distribution
the data/MC normalization and ratio uncertainty definition
the D0-bin selection definition used for data and MC, including whether candidates are signal-window, fitted/signal-weighted, matched, or otherwise selected
```

The local workspace does not contain these inputs as derived tables, branch-level inputs, or configuration products.

## Why No Proxy Was Made

Plotting only `nTrackInAcceptanceHP` would reproduce at most one of the three requested distributions and would still lack a validated MC normalization. Using `Dtrk1Pt`, `Dtrk2Pt`, `Dtrk1Eta`, or `Dtrk2Eta` would substitute D0 decay daughters for inclusive charged hadrons, changing the physics content of the figure. Using raw event or candidate counts would ignore the requested data/MC shape comparison and ratio.

Because the required charged-hadron branches, matched data/MC samples, MC weights/reweighting, and normalization definitions are unavailable, no PNG/PDF or maker script was generated for Figure 017.

## Required To Complete

To make Figure 017 PASS-ready, provide or locate:

```text
data and MC ntuples containing inclusive selected high-purity charged-track or charged-hadron pT/eta vectors
a verified MC sample or stitched MC mixture matching gammaN events at HF Plus Emax < 9.2 GeV
sample weights and any reweighting factors used for the MC curve
the exact D0 candidate/bin selection and data/MC normalization convention
```

With those inputs, Figure 017 can be regenerated as a three-panel data/MC comparison with ratio pads, using real data and MC only.
