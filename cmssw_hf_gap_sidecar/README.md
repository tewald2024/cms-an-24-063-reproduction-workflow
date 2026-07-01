# HF Gap Sidecar

This CMSSW mini-package produces the event-level HF rapidity-gap sidecar needed
for the 2024 official Twiki forced-D0 MC samples.

Install it under a CMSSW release that can read the official MiniAOD files, for
example `CMSSW_14_1_7` or newer, as `HfGapSidecar/Producer`.

The convention is taken from the UPC foresting branch
`Run3PbPbUPC_MITHIGForwardStudies` and the analysis note:

- Read `packedPFCandidates,,PAT` from the official `MINIAODSIM` parents.
- For each event, compute the largest PF-candidate energy on each HF side with
  `3.0 < abs(eta) < 5.2`.
- Store `HFEMaxPlus` for `eta > 0` and `HFEMaxMinus` for `eta < 0`.
- Store `gapgammaN = HFEMaxPlus < 9.2` and `gapNgamma = HFEMaxMinus < 8.6`.

The sidecar joins back to the official Twiki forests through
`hiEvtAnalyzer/HiTree` event identity fields: `run`, `lumi`, and `evt`.
