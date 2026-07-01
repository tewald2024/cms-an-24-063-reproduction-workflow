# Step 6 audit: trigger, ZDC, and HF-gap selection

Date: 2026-06-30

## Files touched

- `sections/04_event_selection.tex`
- `sections/03_data_certification.tex`

## What changed

- Added the main-text label `sec:trigger-zdc-hf` for the trigger/ZDC/HF selection definition.
- Reorganized Section 4 around the forward-detector event-class definition:
  - topology assignment is made before the `D0` candidate fit;
  - the charm-candidate kinematics do not define the event topology;
  - the assigned topology is propagated unchanged through raw-yield, efficiency, prompt-fraction, systematic, and correction tables.
- Made the topology branch and HF-threshold mapping explicit:
  - `Xn0n/gammaN`: `ZDCgammaN`, `gapgammaN`, `HFEMaxMinus < 8.6 GeV`;
  - `0nXn/Ngamma`: `ZDCNgamma`, `gapNgamma`, `HFEMaxPlus < 9.2 GeV`.
- Clarified the offline event preselection:
  - good primary vertex with `|vz| < 15 cm`;
  - `nVtx <= 3`;
  - `selectedVtxFilter` and `cscTightHalo2015Filter`;
  - HF maximum particle-flow candidate energy on the `0n`, photon-going side in `3.0 < |eta| < 5.2`.
- Stated that the `5.5 GeV` and `15 GeV` HF-threshold variations are systematic variations, not alternate nominal selections.
- Tightened the trigger/luminosity convention:
  - low-pT `2 < pT < 5 GeV` uses the ZDCOR effective luminosity `0.00780289 nb^-1` and unity trigger efficiency;
  - high-pT `5 < pT < 12 GeV` uses `L = 1.34 nb^-1` and the promoted `isL1ZDCXORJet8` efficiency field;
  - high-pT final-bin trigger efficiencies are about `0.00220`, corresponding to inverse corrections of order `4.5e2`;
  - trigger denominator, efficiency, correction, and uncertainty remain attached to each final correction row.
- Separated online and offline ZDC definitions:
  - online seeding uses firmware/LUT energy mapping and `TS2 - 0.4 TS1`;
  - offline neutron tagging uses `TS2 - TS1` and `ZDC_signal = sum E_HAD + 0.1 sum E_EM`;
  - offline single-neutron thresholds are `ZDC+ > 1100 GeV` and `ZDC- > 1000 GeV`;
  - XOR requires activity on exactly one ZDC side.
- Added an explicit appendix handoff to Appendix C for trigger/luminosity promotion, high-pT sidecar provenance, correction matrix, ZDC schema checks, HF-threshold propagation, and ZDC stability plots.
- Updated the Section 3 cross-reference from a bare `Section 4` to `Section~\ref{sec:trigger-zdc-hf}`.

## Verification

- Recompiled `cmsan_24_063_rebuilt.tex` with the LaTeX compile helper.
- Output PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- Page count: 66 pages.
- Log scan:
  - no LaTeX errors;
  - no undefined references;
  - no overfull/underfull box hits in the scan pattern;
  - only benign `rerunfilecheck` package line was reported.
- Rendered PDF pages 7--9 to:
  - `tmp/pdfs/step06_section4-07.png`
  - `tmp/pdfs/step06_section4-08.png`
  - `tmp/pdfs/step06_section4-09.png`
- Visual check:
  - Section 4 opening page is readable and aligned;
  - event-selection table fits the text width;
  - HLT-path table is readable;
  - trigger/luminosity table is readable;
  - normalization figure and transition into Section 5 are clean.

## Next recommended step

Step 7 should expand Section 5, `D0 Reconstruction and Candidate Selection`, so the main note gives a more official definition of the track selection, candidate variables, final binning, candidate-ranking policy, and how the appendix validation supports but does not replace `DpassCutNominal`.
