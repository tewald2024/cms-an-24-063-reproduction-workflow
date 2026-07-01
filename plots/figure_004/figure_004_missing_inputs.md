# Figure 004 Missing Inputs

Date: 2026-06-15

## Status

Figure 004 was not regenerated and should not be marked complete.

The original-document target is the ZDC threshold turn-on curve in a ZeroBias sample: side-specific ZDC plus/minus efficiency versus online ZDC energy-sum count for the 16-count threshold, equivalent to 800 GeV in the analysis contract.

No source-document raster image or prose was copied.

## Contract Thresholds

From `master_agent/contracts/analysis_contract.yaml`:

```text
online_zdc.one_neutron_threshold_counts = 16
online_zdc.one_neutron_threshold_GeV = 800
online_zdc.asymmetric_xor_high_veto_counts = 28
online_zdc.asymmetric_xor_high_veto_GeV = 1400
```

## Required Inputs Not Found

Needed for a faithful Figure 004:

- ZeroBias events with online ZDC plus and minus energy-sum count variables;
- side-specific online threshold decisions for ZDC plus and ZDC minus at 16 counts;
- enough provenance to confirm the plotted sample is the intended ZeroBias trigger sample.

## Inputs Checked

ZeroBias control skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIPhysicsRawPrime0-5_HIRun2023A_ZB_374970.root
```

EmptyBX control skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIEmptyBX_HIRun2023A_PromptReco_v2.root
```

Preferred 2023 D0 reduced skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

The ZeroBias and EmptyBX files opened successfully. The relevant branch audit is the same high-level branch set recorded for Figure 003:

```text
isL1ZDCOr
isL1ZDCOr_Min400_Max10000
isL1ZDCOr_Max400_Pixel
isL1ZDCOr_Max10000
isL1ZDCXORJet8
isL1ZDCXORJet12
isL1ZDCXORJet16
ZDCgammaN
ZDCNgamma
ZDCsumPlus
ZDCsumMinus
```

These branches do not include side-specific online count variables or side-specific 16-count trigger decisions.

## Why No Substitute Plot Was Made

Using `isL1ZDCOr` against `ZDCsumPlus` or `ZDCsumMinus` would mix a combined OR decision with offline-like calibrated sums and would not reproduce the side-specific online turn-on requested for Figure 004. That substitute could falsely imply that the online threshold turn-on was validated, so no proxy plot was made.

## Next Action Needed

Provide a verified ZeroBias or L1 monitoring ntuple containing:

- ZDC plus online energy-sum count;
- ZDC minus online energy-sum count;
- ZDC plus 16-count threshold decision;
- ZDC minus 16-count threshold decision.

Once those are available, Figure 004 can be regenerated as a two-curve turn-on plot with the 16-count threshold annotated.
