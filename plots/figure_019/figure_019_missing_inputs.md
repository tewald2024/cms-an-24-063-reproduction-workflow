# Figure 019 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 019 plot was not produced.

The intended Figure 019 artifact is a HYDJET, or equivalent hadronic-MC, selection-efficiency study for hadronic contamination. The plot needs two panels showing the cumulative event-selection survival versus generator impact parameter `b` and versus the generator/Glauber nucleon-nucleon collision count `Ncoll`.

No source-document prose, raster image, or digitized curve was copied.

## Requirement Interpreted For Reproduction

A faithful regeneration needs real hadronic MC with enough event-level information to compute:

```text
efficiency(selection stage, bin) =
  weighted hadronic-MC events passing the selection stage in the b or Ncoll bin
  /
  weighted hadronic-MC events before that stage in the same b or Ncoll bin
```

The required stages are the UPC event-selection sequence used for the hadronic-contamination check: trigger, vertex/PV, event-quality filter, rapidity-gap selection, and final ZDC plus gap topology selection. The local workflow also requires the hadronic-contamination uncertainty to be tied to the impact-parameter spectrum and D0 cross-section assumptions.

## Verified Local Evidence

The local workflow files establish the target and the required MC class:

- `master_agent/PLOT_AND_CHECK_MATRIX.md:14` assigns Figure 019 to HYDJET or equivalent hadronic-contamination selection efficiency versus impact parameter and `Ncoll`.
- `master_agent/PLOT_AND_CHECK_MATRIX.md:68` requires a HYDJET contamination estimate with uncertainty from the impact-parameter spectrum and D0 cross-section assumptions.
- `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md:148` lists peripheral HYDJET hadronic MC, preferably impact-parameter biased, as a required MC input.
- `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md:295` and `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md:143` require estimating hadronic contamination with HYDJET peripheral MC.
- `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md:147-153` defines the nominal event-selection ingredients that must be applied to the hadronic MC.
- `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md:170` sets the gate that the hadronic-contamination estimate should remain at order one D0 candidate or below for the full dataset.

The source-text extraction was consulted only after the workflow files. It narrows Figure 019 to the two generator-variable panels: selection efficiency versus impact parameter and versus `Ncoll`, using an impact-parameter-biased HYDJET sample for the peripheral region.

## Missing Requirement

The workspace does not contain the inputs needed to calculate the Figure 019 efficiencies:

- no HYDJET or equivalent hadronic-MC sample path in `master_agent/TWIKI_DATASET_INVENTORY.md`;
- no verified `mc_manifest.yaml` or equivalent manifest resolving HYDJET files, event counts, generator settings, or bias weights;
- no local table of event counts by selection stage, impact-parameter bin, and `Ncoll` bin;
- no sidecar exposing generator impact parameter `b`, `Ncoll`, or a documented equivalent such as a validated Glauber collision-count branch;
- no normalization sidecar connecting the selected hadronic-MC rate to the D0-yield contamination estimate and its impact-parameter/D0-cross-section uncertainty.

The existing accessible sidecars are not substitutes. For example, `plots/figure_001/figure_001_process_id_data.json` documents a prompt photonuclear D0 signal-MC skim with event-selection and candidate branches, but it is not hadronic HYDJET MC and it does not expose the required `b` or `Ncoll` variables. The data and EmptyBX products used for Figures 008 and 009 contain HF/ZDC event-shape information, not generator-level hadronic collision geometry.

## CERN Availability Check

A bounded CERN-side check was run against the EOS group areas already named in the local Twiki inventory:

```text
/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb
/eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb
```

No HYDJET-, peripheral-, bias-, or contamination-named files/directories were found in those top-level listings. DAS HYDJET dataset queries could not be completed in this lxplus session because no valid CMS proxy was available, so this check does not prove that no CMS HYDJET dataset exists elsewhere. It does verify that no immediately usable, locally inventoried HYDJET input was available for this Figure 019 task.

## Why A Proxy Would Be Misleading

A plot made from photonuclear signal MC, data-skim gap flags, EmptyBX noise, `HFEMaxPlus/Minus`, `nVtx`, or track multiplicity would not measure hadronic-contamination selection efficiency versus hadronic collision geometry. It would omit the generator impact parameter, omit `Ncoll`, and conflate UPC signal or detector-noise behavior with hadronic-MC rejection.

No schematic, no unrelated-MC plot, and no selected-data proxy was made.

## Required To Complete

To make Figure 019 PASS-ready, provide or locate real inputs with all of the following:

- a verified HYDJET or equivalent hadronic-MC sample, preferably with the peripheral impact-parameter bias documented;
- event weights or bias corrections needed to interpret the impact-parameter spectrum;
- branches or derived tables for generator impact parameter `b` and `Ncoll`;
- event-level branches or a validated cutflow table for trigger, vertex/PV, event-quality, HF rapidity-gap, and ZDC topology selections;
- per-bin numerator, denominator, weighted numerator, weighted denominator, efficiency, and uncertainty for each displayed selection stage;
- the D0-yield normalization assumptions used to turn the selected hadronic-MC rate into the contamination estimate.

Once those inputs exist, Figure 019 can be regenerated as a two-panel selection-efficiency plot with raw counts and weighted efficiencies archived in CSV/JSON sidecars.
