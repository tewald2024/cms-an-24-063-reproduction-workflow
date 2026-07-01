# Figure 003 Missing Inputs

Date: 2026-06-15

## Status

Figure 003 was not regenerated and should not be marked complete.

The original-document target is the ZDC monitoring-trigger validation: plus and minus 1n monitoring-seed efficiencies versus the online ZDC energy-sum count, shown for run 375002. A faithful regeneration requires online ZDC count variables and the corresponding plus/minus monitoring trigger bits.

No source-document raster image or prose was copied.

## Required Inputs Not Found

Needed for a faithful Figure 003:

- a run-375002 L1 monitoring-seed sample, or equivalent;
- online ZDC plus energy sum in firmware/LUT count units;
- online ZDC minus energy sum in firmware/LUT count units;
- ZDC plus monitoring trigger bit corresponding to the original bit 448;
- ZDC minus monitoring trigger bit corresponding to the original bit 450.

## Inputs Checked

Preferred 2023 D0 reduced skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

ZeroBias control skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIPhysicsRawPrime0-5_HIRun2023A_ZB_374970.root
```

EmptyBX control skim:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIEmptyBX_HIRun2023A_PromptReco_v2.root
```

All three files opened successfully through delegated CERN SSH. Their relevant ZDC/trigger branches are listed in `figure_003_branch_audit.txt`.

## Why No Substitute Plot Was Made

The checked skims provide high-level flags such as `isL1ZDCOr` and offline-like sums such as `ZDCsumPlus` and `ZDCsumMinus`. Those are not the same as the online firmware/LUT energy-sum count and monitoring trigger bits used in the original Figure 003 validation.

Plotting `isL1ZDCOr` versus `ZDCsumPlus` or `ZDCsumMinus` would be a different diagnostic and could be misleading as a Figure 003 reproduction, so it was not made here.

## Next Action Needed

Provide or locate a verified L1 monitoring ntuple for run 375002, or an equivalent trigger-emulation input, containing:

- ZDC plus online energy sum count;
- ZDC minus online energy sum count;
- ZDCP22 monitoring decision, or original trigger bit 448;
- ZDCM22 monitoring decision, or original trigger bit 450.

Once those inputs are available, Figure 003 can be regenerated as a two-panel efficiency plot with one-count binning over the online ZDC energy-sum range.
