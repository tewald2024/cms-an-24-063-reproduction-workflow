# Figure 015 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 015 plot was not produced.

Figure 015 is an event-selection-efficiency map study for direct MC in `gammaN` events. The intended artifact is a three-panel comparison of the change in event-selection efficiency over generated-D0 `pT` and `y` when the HF Plus `Emax` gap threshold is set to `5.5 GeV`, `9.2 GeV`, and `15.0 GeV`.

No source-document raster image or prose was copied. The source text extraction was used only as a requirements reference after checking the local workflow files and adjacent Figure 010/013 audits.

## Requirement Interpreted For Reproduction

A faithful Figure 015 needs MC event-selection efficiencies, not selected-candidate or selected-event counts. For each threshold panel and each generated-D0 kinematic bin, the required object is:

```text
e_evt_direct(threshold, pT_gen, y_gen) =
  weighted selected generated-D0 count in direct gammaN MC
  /
  weighted generated-D0 count in the same direct gammaN MC population
```

The numerator must be threshold dependent through the HF Plus gap requirement, for example by using the HF Plus maximum-energy observable below the tested threshold together with the rest of the event selection. The denominator must be a generated-D0 denominator, not a reconstructed D0 candidate count. The workflow also requires MC pthat stitching, D0 pT/y reweighting, direct-process labeling, and MC statistical uncertainty propagation before event-efficiency maps are considered analysis-ready.

The local contract fixes the relevant threshold values and labels:

```text
nominal_HF_plus_threshold_GeV: 9.2
systematic_low_threshold_GeV: 5.5
systematic_high_threshold_GeV: 15.0
direct_process_ids:
  beam_A: [281, 282, 283, 284]
  beam_B: [271, 272, 273, 274]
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

They establish that Figures 011-018 belong to the HF gap threshold and event-selection-efficiency block, and that event-selection efficiency is computed as selected generated-D0 count divided by generated-D0 count after pthat stitching and D0 reweighting.

The local source-text extraction narrows Figure 015 to direct MC, `gammaN`, and the three HF Plus threshold panels listed above.

The adjacent Figure 013 audit already checked the same event-efficiency ingredient class and found no local generated-D0 denominator artifact, no pthat/reweighting products, and no derived event-efficiency table. Figure 010 verified the direct-process ID convention and showed that accessible MC branches support process-ID and HF `Emax` checks, but not the Figure 015 efficiency denominator.

The accessible signal-MC branch sidecar in `plots/figure_001/figure_001_process_id_data.json` contains:

```text
Dgen: vector<int>
```

That is a candidate-level generator-match indicator in the audited candidate tree, not a documented generated-D0 denominator tree or generated-D0 `pT/y` table for event-selection efficiency maps.

The following required upstream artifacts were not found under `master_agent/` or `plots/`:

```text
mc_manifest.yaml
pthat_weights.csv
event_efficiency.csv
d0_efficiency.csv
threshold-dependent direct-MC event-efficiency tables
generated-D0 denominator tables or trees with documented pT/y binning
D0 pT/y reweighting factors
```

## Why No Proxy Was Made

A plot made from expressions such as:

```text
ZDCgammaN && direct_process_id && HFEMaxPlus < threshold
```

or from reconstructed-candidate vectors such as `Dpt`, `Dy`, and `Dgen` would not reproduce Figure 015. It would mix event selection with reconstruction, candidate preselection, generator matching, skim filtering, and possibly trigger/filter choices. It would also omit the generated-D0 denominator and the required pthat/reweighting machinery.

Because Figure 015 is specifically an efficiency-map comparison for direct MC threshold variations, an event-count or candidate-count heatmap would be a misleading replacement. No PNG/PDF or maker script was created for this missing-input outcome.

## Required To Complete

To make Figure 015 PASS-ready, provide or generate a real MC efficiency input set with:

- a verified signal-MC manifest covering the direct prompt samples and any required pthat bins for `gammaN`;
- generator-level D0 `pT` and `y` denominator information, or an already validated generated-D0 denominator table;
- threshold-dependent selected-generated-D0 numerators for HF Plus thresholds `5.5`, `9.2`, and `15.0 GeV`;
- pthat stitching weights and D0 pT/y reweighting factors used for the efficiency calculation;
- direct-process labels using the contract process IDs, with beam direction handled consistently;
- bin definitions and MC statistical uncertainties for the displayed `pT_gen` by `y_gen` maps.

Once those inputs exist, Figure 015 can be regenerated as three direct-MC `gammaN` event-selection-efficiency maps, one per HF Plus threshold variation.
