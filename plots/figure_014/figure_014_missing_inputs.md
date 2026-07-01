# Figure 014 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 014 plot was not produced.

The local requirements identify Figure 014 as the multi-bin event-selection efficiency scan versus the HF Plus `Emax` rapidity-gap threshold for `gammaN` events. It follows Figure 013, which is the same scan in the single low-pT bin. Figure 014 covers the higher-pT displayed analysis bins:

- `5 < pT(D0) < 8 GeV/c` with `-2 < y(D0) < -1`, `-1 < y(D0) < 0`, `0 < y(D0) < 1`, and `1 < y(D0) < 2`;
- `8 < pT(D0) < 12 GeV/c` with the same four rapidity intervals.

No original prose, raster image, or digitized curve was copied.

## Requirement Interpreted For Reproduction

A faithful Figure 014 needs a generated-D0 MC efficiency scan in each displayed bin:

```text
efficiency(threshold, pT_gen bin, y_gen bin) =
  selected generated-D0 count in the gammaN category and displayed gen bin
  /
  generated-D0 count in the same gammaN category and displayed gen bin
```

The numerator must be recomputed for each HF Plus threshold point, using the threshold-dependent rapidity-gap condition, not a fixed-threshold boolean alone. The local workflow also requires this efficiency to be derived after the MC pthat stitching and nominal D0 pT/y reweighting machinery.

The relevant HF Plus threshold values from the local contract are:

- nominal threshold: `9.2 GeV`;
- low systematic threshold: `5.5 GeV`;
- high systematic threshold: `15.0 GeV`.

## Verified Local Inputs

The workspace contains enough information to determine the intended object and its binning:

- `master_agent/PLOT_AND_CHECK_MATRIX.md` assigns Figures 011-018 to HF gap threshold scans, event-selection efficiency scans, direct/resolved gap efficiency, and data/MC multiplicity or track checks.
- `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md` defines the nominal D0 pT/y analysis bins and states that event-selection efficiency is `selected generated D0 count / generated D0 count`.
- `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md` requires event-selection efficiency in generated D0 pT/y bins and D0 pT/y reweighting of pthat-stitched MC.
- `master_agent/contracts/analysis_contract.yaml` gives the D0 pT/y binning and the HF Plus threshold values above.
- `master_agent/TWIKI_DATASET_INVENTORY.md` lists the primary 2024 official MC source block and gives only verified pthat0 D0 skims in the local inventory excerpt.
- `D0_analysis_note_extracted.txt` was consulted as a requirements reference only; it shows Figure 014 as the high-pT multi-panel continuation of Figure 013.
- `plots/figure_013/figure_013_missing_inputs.md` and `plots/figure_013/figure_013_command_log.md` give the adjacent one-bin missing-input audit.

The local Figure 001 sidecar confirms one audited signal-MC skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

That sidecar includes high-level event branches and candidate/generator-like branches useful for auditing:

```text
ZDCgammaN
gapgammaN
HFEMaxPlus
Dpt
Dy
Dgen
Gsize
Gpt
Gy
GisSignalCalc
GisSignalCalcPrompt
GisSignalCalcFeeddown
```

Those branches are not enough by themselves to make Figure 014 faithfully, because the audited sidecar covers a single PhotonBeamA pthat0 skim and does not provide the required multi-sample stitched/reweighted efficiency product.

## Missing Requirement

The workspace does not contain the derived inputs needed to compute the Figure 014 efficiency curves:

- no verified `mc_manifest.yaml` or equivalent manifest resolving all signal-MC samples needed for the high-pT bins, including pthat bins, beam direction labels, event counts, cross sections, and filter efficiencies;
- no `pthat_weights.csv` or equivalent pthat stitching product;
- no nominal D0 pT/y reweighting factors for the event-efficiency workflow;
- no `event_efficiency.csv` or threshold-scan table with generated-D0 numerators, denominators, weighted sums, and statistical uncertainties for the eight displayed bins;
- no documented provenance showing that the threshold-dependent numerator and denominator are counted from the same stitched MC population.

## Why A Proxy Would Be Misleading

A scan such as:

```text
ZDCgammaN && HFEMaxPlus < threshold && Sum$(Dpt in bin && Dy in bin) > 0
```

would count reconstructed candidates or selected events, not generated-D0 event-selection efficiency. A variant using `Dgen`, `Gpt`, or `Gy` from only the audited pthat0 skim would still be an unstitched, unreweighted single-sample proxy and would not satisfy the workflow requirement for Figure 014.

The branch `gapgammaN` is also insufficient for this figure because it encodes an existing gap decision rather than the full HF Plus threshold scan.

No selected-candidate, raw-event, fixed-threshold, or single-sample proxy plot was made.

## Required To Complete

To make Figure 014 PASS-ready, provide or locate real MC efficiency inputs with all of the following:

- a verified signal-MC manifest covering the prompt signal samples and required pthat bins for `5-8` and `8-12 GeV/c`, both with all four high-pT rapidity intervals;
- sample event counts, cross sections, filter efficiencies, photon-beam labels, and process labels sufficient to compute or verify pthat stitching weights;
- generator-level D0 pT/y denominator logic, including the exact signal/prompt/feeddown convention;
- threshold-dependent selected-generated-D0 numerator logic using `HFEMaxPlus` or an equivalent PF-candidate gap variable;
- nominal D0 pT/y reweighting factors used before efficiency evaluation;
- a threshold-scan table with per-bin numerator, denominator, weighted numerator, weighted denominator, efficiency, and uncertainty.

Once those inputs are available, Figure 014 can be regenerated as eight efficiency-versus-HF-Plus-threshold panels with the nominal `9.2 GeV` threshold marked.
