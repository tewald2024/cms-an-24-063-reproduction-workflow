# Figure 012 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 012 plot was not produced.

Figure 012 is a corrected D0 cross-section scan versus the HF Plus `Emax` rapidity-gap threshold in the L1 ZDCXOR-AND-Jet8 triggered sample for `gammaN` events. The requirements context says the ZDCOR-based trigger-efficiency maps are not recalculated when varying the HF threshold.

This figure is therefore not an event-count scan, not a D-candidate-count scan, and not an HF `Emax` shape plot. It requires the corrected cross-section chain for each HF threshold and D0 kinematic bin.

## Requirement Evidence

Local workflow files first establish that Figures 011-018 belong to the HF gap threshold scan, event-selection efficiency scan, direct/resolved gap efficiency, and data/MC multiplicity/track-check group:

```text
master_agent/PLOT_AND_CHECK_MATRIX.md
```

The local workflow also requires cross-section construction from upstream raw yields, luminosity, branching fraction, prescales, trigger correction, event efficiency, D0 efficiency, and EM pileup:

```text
master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
```

The local source-PDF text extraction available in the workspace identifies Figure 012 more narrowly as the L1 ZDCXOR-AND-Jet8 `gammaN` corrected-cross-section scan versus HF Plus `Emax` threshold, with fixed ZDCOR-based trigger-efficiency maps across threshold variations:

```text
D0_analysis_note_extracted.txt
```

## Inputs Available In This Workspace

The existing Figure 008 and Figure 009 artifacts demonstrate that real event-level HF/ZDC branches are accessible in the 2023 data/control skims. In particular, the Figure 008 validation used the merged/reduced 2023 D0 skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

with branches such as:

```text
HFEMaxPlus
ZDCgammaN
gapgammaN
isL1ZDCXORJet8
selectedVtxFilter
cscTightHalo2015Filter
nVtx
```

Those branches are sufficient for event-level threshold counts or HF event-shape checks. They are not sufficient to regenerate the Figure 012 corrected cross-section scan.

## Missing Requirements

The workspace does not currently contain the upstream artifacts needed to compute the Figure 012 y-axis:

- raw D0 signal yields from mass fits in the L1 ZDCXOR-AND-Jet8 `gammaN` data sample for each HF Plus threshold variation and D0 `(pT, y)` bin;
- the fixed ZDCOR-based leading-track trigger-efficiency maps or D0-binned trigger-correction table used for the ZDCXOR-AND-Jet8 sample;
- event-selection efficiency tables recomputed or otherwise defined for the same HF Plus threshold scan;
- D0 acceptance/reconstruction/selection efficiency tables aligned to the plotted bins;
- luminosity, prescale, branching-fraction, EM pileup, and other normalization factors in a frozen cross-section table or one-file audit;
- statistical uncertainties propagated through the corrected cross-section calculation for each scan point.

The workflow explicitly names the expected downstream product `final_cross_sections.csv`, but no such final or threshold-scanned cross-section artifact is present under the local `plots/` or `master_agent/` trees.

## Why No Proxy Was Made

A proxy based on `Tree.GetEntries(...)`, D-candidate multiplicity, or an uncorrected mass-window count would not match the original observable. It would omit mass-fit signal extraction, trigger correction, luminosity/prescale normalization, event efficiency, D0 efficiency, branching fraction, and EM-pileup treatment.

The Figure 012 physics point is the stability of the corrected D0 cross section as the HF Plus gap threshold changes. A simple threshold count would mainly reflect event selection and background composition, not the corrected cross section. It would also ignore the stated requirement that ZDCOR-based trigger-efficiency maps remain fixed while the HF threshold is varied.

## Required To Complete

To make Figure 012 PASS-ready, provide or generate a real upstream artifact set containing, at minimum:

- threshold scan points for HF Plus `Emax`, expected to cover the visible scan range around `4-16 GeV`;
- `gammaN` L1 ZDCXOR-AND-Jet8 raw D0 signal yields and uncertainties from mass fits for each plotted D0 `(pT, y)` bin and threshold;
- the fixed ZDCOR-based trigger-efficiency map or D0-binned trigger-correction table used for these points;
- event-selection and D0-efficiency tables with matching bin definitions;
- luminosity/prescale/branching-fraction/EM-pileup factors;
- a reproducible formula or table that converts the above to corrected `d sigma / dpT dy` values and uncertainties.

Once those ingredients exist, Figure 012 should be produced from the corrected cross-section table, not from the event-level skim alone.
