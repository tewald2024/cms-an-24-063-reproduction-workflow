# Figure 005 Missing Inputs

Date: 2026-06-15

## Status

Figure 005 was not regenerated and should not be marked complete.

The original-document target is the trigger-efficiency correction workflow: a leading-track `(pT, eta)` L1 Jet8 efficiency map from a ZDCOR-triggered sample, plus a D0-binned trigger-efficiency/correction map for gamma-N events.

No source-document raster image or prose was copied.

## Required Inputs Not Found

Needed for a faithful Figure 005:

- a ZDCOR-triggered data sample after the intended event selection;
- event-level leading high-purity track `pT`;
- event-level leading high-purity track `eta`;
- an emulated L1 Jet8 trigger decision or equivalent numerator bit for the ZDCOR denominator sample;
- the D0 `(pT, y)` binning and per-event trigger weights derived from the leading-track efficiency map;
- enough event-selection state to ensure the map is calculated for the intended gamma-N topology.

## Inputs Checked

Preferred 2023 D0 reduced skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

ZeroBias control skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIPhysicsRawPrime0-5_HIRun2023A_ZB_374970.root
```

Both files opened successfully. The branch audit found high-level L1 flags (`isL1ZDCOr`, `isL1ZDCXORJet8`, etc.), event-level `nTrackInAcceptanceHP`, D0 candidate `Dpt`, `Dy`, and daughter-track branches such as `Dtrk1Pt`, `Dtrk1Eta`, `Dtrk2Pt`, and `Dtrk2Eta`.

Those are not enough to reproduce Figure 005 because the leading-track efficiency map is an event-level trigger-emulation object built from the highest-pT high-purity track in each selected event, not from D0 daughter tracks alone.

## Why No Substitute Plot Was Made

Using D0 daughter-track branches as a proxy for the event leading track would bias the denominator and would not reproduce the trigger-efficiency calculation described for Figure 005. Using the already-triggered `isL1ZDCXORJet8` flag without the ZDCOR denominator and L1 emulation state would also be circular.

For those reasons, no approximate heatmap was made.

## Next Action Needed

Provide or locate the trigger-efficiency derivation inputs, preferably the original analysis ntuple or derived map artifact, containing:

- selected-event leading high-purity track `pT` and `eta`;
- ZDCOR denominator selection;
- emulated L1 Jet8 decision;
- gamma-N topology selection;
- D0 `(pT, y)` weighted and unweighted histograms or enough per-event information to build them.

Once those inputs are available, Figure 005 can be regenerated as a two-panel trigger-efficiency map and D0-binned correction plot.
