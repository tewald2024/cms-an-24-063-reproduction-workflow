# Figure 010 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 010 plot was not produced.

The Figure 010 intent is a direct-vs-resolved signal-MC distribution of the HF maximum-energy gap variable. The local workflow matrix assigns Figures 008-010 to gap pass/fail event-shape checks, EBX HF noise, and direct/resolved MC `Emax` distributions. A requirements-only inspection of the source PDF streams further identified Figure 010 as the `Emax` comparison for direct and resolved MC in gamma-N events, using the HF-plus maximum-energy observable and the visible D0 bin around `5 < pT < 8 GeV/c`, `-1 < y < 0`.

## Verified Inputs

The following verified official D0-filtered MC skim is accessible and has the branches needed for a direct-only version of the plot:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

This file was already used by Figure 001 and contains `Tree` branches including:

```text
ProcessID
HFEMaxPlus
HFEMaxMinus
ZDCgammaN
ZDCNgamma
Dpt
Dy
```

The process-ID count check run with ROOT RDataFrame gave:

```json
{"direct": 19781274, "entries": 48043545, "resolved": 0}
```

Here `direct` is `ProcessID` in `[281, 282, 283, 284]`, and `resolved` is the nominal resolved label `ProcessID == 113` from `master_agent/contracts/analysis_contract.yaml`.

## Missing Requirement

The verified D0-filtered PhotonBeamA sample contains no nominal resolved events. It therefore cannot support the required direct-vs-resolved `Emax` comparison.

The local Twiki inventory lists two inclusive/QCD photonuclear skims that may be relevant for resolved-process validation:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
```

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
```

The two QCD candidates were then verified with focused branch and scalar process-ID audits. Both files open, both contain `Tree`, and both contain the required branches `ProcessID`, `HFEMaxPlus`, `HFEMaxMinus`, `ZDCgammaN`, `ZDCNgamma`, `Dpt`, and `Dy`.

Full-file scalar process-ID counts gave:

```json
[
  {
    "key": "prompt_qcd",
    "entries": 391875820,
    "direct_281_284": 160067274,
    "resolved_113": 0
  },
  {
    "key": "inclusive_qcd",
    "entries": 199929265,
    "direct_281_284": 3924847,
    "resolved_113": 0
  }
]
```

The plausible QCD candidates therefore also do not contain the nominal resolved-process label required for the Figure 010 direct-vs-resolved comparison.

## Why A Proxy Would Be Misleading

A direct-only `Emax` histogram would not test the Figure 010 physics point, which is the contrast between direct and resolved MC activity in the HF gap variable. Reusing the direct sample for both curves, substituting EBX or data for resolved MC, or plotting only the direct curve would hide the resolved component that the figure is meant to validate. The source-reference text indicates that resolved events are expected to populate larger `Emax` values more often, so a direct-only proxy would bias the reviewer toward the wrong conclusion.

## Required To Complete

To make Figure 010 PASS-ready, provide or verify a real MC file with all of the following:

- `Tree` containing `ProcessID`, `HFEMaxPlus`, `ZDCgammaN`, `Dpt`, and `Dy`;
- nonzero direct-process IDs `[281, 282, 283, 284]` or the appropriate beam-B analogs;
- nonzero nominal resolved process ID `113`;
- enough events in the Figure 010 D0 candidate bin to fill a self-normalized direct/resolved `Emax` comparison.
