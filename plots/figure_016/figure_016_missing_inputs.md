# Figure 016 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 016 plot was not produced.

Figure 016 is the resolved-MC companion to Figure 015. The intended artifact is a three-panel `gammaN` MC event-selection-efficiency map over generated-D0 `pT` and `y`, with the HF Plus `Emax` gap threshold set to `5.5 GeV`, `9.2 GeV`, and `15.0 GeV`.

No source-document prose or raster image was copied. The source text/PDF metadata was used only to identify the figure intent after checking the local workflow files and adjacent figure audits.

## Requirement Interpreted For Reproduction

A faithful Figure 016 needs resolved-process MC event-selection efficiencies, not selected-event or selected-candidate counts. For each threshold panel and each generated-D0 kinematic bin, the required object is:

```text
e_evt_resolved(threshold, pT_gen, y_gen) =
  weighted selected generated-D0 count in resolved gammaN MC
  /
  weighted generated-D0 count in the same resolved gammaN MC population
```

The numerator must depend on the tested HF Plus threshold through the event-side gap requirement. The denominator must be generated D0s in the same resolved MC population, not reconstructed candidates. The local workflow also requires pthat stitching, D0 pT/y reweighting, process labeling, and MC statistical uncertainties before event-selection-efficiency maps are analysis-ready.

The relevant local contract values are:

```text
nominal_HF_plus_threshold_GeV: 9.2
systematic_low_threshold_GeV: 5.5
systematic_high_threshold_GeV: 15.0
resolved_process_id_nominal: 113
```

## Verified Local Evidence

The workflow files checked were:

```text
master_agent/PLOT_AND_CHECK_MATRIX.md
master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
master_agent/TWIKI_DATASET_INVENTORY.md
master_agent/contracts/analysis_contract.yaml
```

They establish that Figures 011-018 belong to the HF-gap threshold and event-selection-efficiency block, and that event-selection efficiency is computed as selected generated-D0 count divided by generated-D0 count after MC stitching/reweighting.

The local source-text extraction and PDF embedded plot metadata identify the Figure 015/016 pair as the direct/resolved versions of the same three HF Plus threshold event-efficiency map. The PDF contains resolved-map source names:

```text
EvEffAN_HF5.5_PRes.pdf
EvEffAN_HF9.2_PRes.pdf
EvEffAN_HF15.0_PRes.pdf
```

The adjacent Figure 015 report documents the same missing event-efficiency input class for the direct version: no local generated-D0 denominator artifact, pthat/reweighting products, or derived event-efficiency table.

The adjacent Figure 010 audit verified the available candidate ROOT trees and the resolved-process label. The checked D0-filtered PhotonBeamA sample and two plausible QCD photonuclear skims all had zero entries with the nominal resolved process ID:

```json
[
  {"sample": "prompt_GNucleusToD0_PhotonBeamA_pthat0", "resolved_113": 0},
  {"sample": "prompt_GNucleus_QCD_PhotonBeamA_pthat0", "resolved_113": 0},
  {"sample": "inclusive_GNucleus_QCD_PhotonBeamA_pthat0", "resolved_113": 0}
]
```

The Figure 001 branch audit records `Dgen` as a `vector<int>` candidate-level branch in an audited candidate tree. That is not a documented generated-D0 denominator table or generated-D0 `pT/y` tree for the event-efficiency maps.

The following required upstream artifacts were not found locally:

```text
mc_manifest.yaml
pthat_weights.csv
event_efficiency.csv
d0_efficiency.csv
threshold-dependent resolved-MC event-efficiency tables
generated-D0 denominator tables or trees with documented pT/y binning
D0 pT/y reweighting factors
```

## Why No Proxy Was Made

A heatmap built from expressions such as:

```text
ZDCgammaN && ProcessID == 113 && HFEMaxPlus < threshold
```

or from reconstructed-candidate vectors such as `Dpt`, `Dy`, and `Dgen` would not reproduce Figure 016. It would mix event selection with reconstruction, candidate preselection, generator matching, skim filtering, and trigger/filter choices. It would also omit the generated-D0 denominator, pthat stitching, and D0 reweighting required by the local workflow.

The resolved category is additionally unsupported in the verified local MC candidates because `ProcessID == 113` is empty in the audited files. A selected-event or direct-only substitute would hide the physics category that Figure 016 is meant to test.

No maker script, PNG, PDF, CSV, or JSON plot sidecar was created for this missing-input outcome.

## Required To Complete

To make Figure 016 PASS-ready, provide or generate a real MC efficiency input set with:

- a verified signal-MC manifest covering resolved `gammaN` samples and any required pthat bins;
- nonzero resolved-process events under the contract label `ProcessID == 113`, or an updated contract-backed resolved label if the nominal ID is wrong for these files;
- generator-level D0 `pT` and `y` denominator information, or an already validated generated-D0 denominator table;
- threshold-dependent selected-generated-D0 numerators for HF Plus thresholds `5.5`, `9.2`, and `15.0 GeV`;
- pthat stitching weights and D0 pT/y reweighting factors used for the efficiency calculation;
- bin definitions and MC statistical uncertainties for the displayed `pT_gen` by `y_gen` maps.

Once those inputs exist, Figure 016 can be regenerated as three resolved-MC `gammaN` event-selection-efficiency maps, one per HF Plus threshold variation.
