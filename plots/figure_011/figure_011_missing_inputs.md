# Figure 011 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 011 plot was not produced.

The Figure 011 target is a scan of the corrected D0 cross section versus the HF-plus `Emax` rapidity-gap threshold for gammaN events in the L1 ZDCOR triggered low-pT sample. The requirements context visible in the local workflow files and local source-text extraction narrows the plotted bin to the ZDCOR low-pT case, `2 < pT(D0) < 5 GeV/c` and `-1 < y(D0) < 1`, with the HF-plus gap threshold scanned from the few-GeV region through the nominal plateau region.

No source-document raster image or prose was copied. The source PDF/text was used only to identify the required plot intent.

## Local Inputs Checked

Workflow and contract files checked:

```text
master_agent/PLOT_AND_CHECK_MATRIX.md
master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
master_agent/TWIKI_DATASET_INVENTORY.md
master_agent/contracts/analysis_contract.yaml
```

Nearby style and branch-convention artifacts checked:

```text
plots/figure_008/make_figure_008.py
plots/figure_008/figure_008_validation.md
plots/figure_009/make_figure_009.py
plots/figure_009/figure_009_validation.md
plots/data_plot_001/data_plot_001_validation.md
```

The accessible reduced 2023 D0 skim used by nearby PASS plots is:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

Existing local validation shows that this reduced skim contains the event and candidate branches needed to count selected D0 candidates versus an HF-plus threshold, including:

```text
HFEMaxPlus
ZDCgammaN
gapgammaN
isL1ZDCOr
Dpt
Dy
Dmass
DpassCutNominal
```

That is not sufficient for Figure 011 because the requested vertical axis is a corrected cross section, not a candidate-count or event-count observable.

## Missing Corrected-Cross-Section Ingredients

The workflow defines the required cross-section combination as:

```text
d2sigma_dpTdy =
  (1 / (2 * L * BR * Delta_pT * Delta_y))
  * Nraw_D0
  / (e_evt * e_trigger * P_prescale * alpha_times_e_D0 * f_EMDPU)
```

The following required upstream artifacts were not found in the local workspace:

```text
raw-yield table or fit workspaces for threshold-dependent D0 mass fits
event_efficiency.csv
d0_efficiency.csv
trigger-efficiency map or D0-binned trigger-correction table
EM pileup correction table
final_cross_sections.csv
numbers_registry.csv
systematic/statistical uncertainty table for the threshold scan
```

Figure 011 also says the ZDCOR-based trigger-efficiency maps are not recalculated while varying the HF threshold. That narrows the requirement, but it does not remove the need for the nominal trigger factor or the other correction factors listed above.

## Why No Proxy Was Made

A simple scan of events or D0 candidates passing `HFEMaxPlus < threshold` would not reproduce Figure 011. It would omit:

- the D0 signal extraction from invariant-mass fits at each threshold;
- background subtraction and raw-yield uncertainties;
- threshold-dependent MC event-selection efficiency;
- D0 acceptance and reconstruction/selection efficiency;
- trigger, luminosity/prescale, branching-fraction, and EM-pileup normalization factors.

Such a proxy could show an artificial plateau or slope driven by candidate multiplicity and background composition rather than the corrected D0 cross section. Because the original intent is specifically a corrected cross-section stability scan, no event-count or candidate-count replacement was made.

## Required To Complete

To make Figure 011 PASS-ready, provide or locate real upstream analysis artifacts for the gammaN, L1 ZDCOR, `2 < pT(D0) < 5 GeV/c`, `-1 < y(D0) < 1` bin:

- threshold-dependent fitted D0 raw yields and statistical uncertainties;
- nominal trigger correction for the ZDCOR low-pT sample, or an explicit null/one correction table with provenance;
- event-selection efficiency versus HF-plus threshold;
- D0 acceptance times reconstruction/selection efficiency for the bin;
- luminosity and prescale factors for the ZDCOR sample;
- EM-pileup correction;
- enough metadata to compute and plot the corrected cross section with statistical uncertainty bands.

Once those inputs are available, Figure 011 can be regenerated as a one-panel HF-plus threshold scan with the nominal `9.2 GeV` threshold and the low/high systematic threshold choices from the analysis contract annotated.
