# Step 5 data certification and luminosity hardening

Date: 2026-06-30

Scope:

- `output/analysis_note/rebuilt_cms_an/sections/03_data_certification.tex`
- reviewer-checklist consistency row in
  `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex`

## Purpose

Make the data sample, Good-ZDC certification boundary, Twiki-primary data
source, and luminosity convention auditable from the main text.

## Changes

- Added `\label{sec:data-certification}` to Section 3.
- Clarified that the Good-ZDC Golden JSON is the final certification choice:
  - run range 374804--375746;
  - 62 certified runs;
  - 25748 certified lumisections.
- Clarified that the broader Golden JSON is retained only as reference
  coverage:
  - 93 certified runs;
  - 35508 certified lumisections;
  - not the result JSON.
- Rewrote the reconstruction/data-source paragraph to state:
  - Fall 2023 PbPb UPC data;
  - CMSSW\_13\_2\_4 reconstruction;
  - CMSSW\_13\_2\_6\_patch2 foresting;
  - `132X_dataRun3_Prompt_v3`;
  - Twiki-primary HiForward/HIPhysicsRawPrime UPC forest family represented by
    the Vanderbilt primary skim as the final raw-yield and prompt-fraction
    source.
- Clarified that Vanderbilt canonical HIForward streams and reforesting
  products are validation samples, not alternate result samples.
- Made the normalization boundary explicit:
  - runs outside Good-ZDC are not used to recover statistics;
  - validation samples check branch content, trigger logic, event-selection
    stability, or original-AN figure coverage only.
- Separated certification from luminosity/prescale:
  - certification JSON is a run/LS selection input;
  - luminosity, prescale, and trigger-efficiency fields are promoted separately
    into the strict correction table.
- Stated the two trigger/luminosity families:
  - low-\(\pt\) \(2<\pt<5~\mathrm{GeV}\): effective luminosity
    \(0.00780289~\mathrm{nb}^{-1}\), trigger-efficiency field unity;
  - high-\(\pt\) \(5<\pt<12~\mathrm{GeV}\): \(L=1.34~\mathrm{nb}^{-1}\)
    with promoted leading-track trigger-efficiency map, final-bin efficiencies
    approximately \(0.00220\).
- Kept the \(6.4\%\) luminosity uncertainty as a normalization component in the
  strict input rows.
- Updated the Appendix L reviewer-checklist row so it matches the new Section 3
  wording.

## Verification

- Rebuilt the AN PDF with the LaTeX compile wrapper using TeX Live.
- Output PDF remains 66 pages.
- Targeted log scan found no real `Warning`, `Undefined`, `Overfull`,
  `Underfull`, `Rerun`, or error diagnostics.  The only matched line was the
  package-identification line for `rerunfilecheck`.
- Rendered and visually checked physical PDF pages 6--7:
  - Section 3 text is readable;
  - certification figure and table remain legible;
  - the new normalization-boundary prose flows into Section 4 without layout
    defects;
  - Section 4 begins cleanly with the trigger/ZDC/HF definitions.

## Result

Step 5 is complete.  The note now makes clear what data enter the measurement,
which JSON is final, which streams are validation-only, and how the low-\(\pt\)
and high-\(\pt\) luminosity conventions enter the strict correction inputs.

## Next recommended step

Proceed to Step 6: tighten Section 4 so the trigger, online/offline ZDC, and HF
gap definitions read as a complete selection definition plus validation
summary.
