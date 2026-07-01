# Step 8 Audit: Signal MC and Efficiency Corrections

## Scope

Expanded Section 6 from a short provenance note into an AN-style definition of the official 2024 Twiki signal-MC efficiency correction.

## Files updated

- `output/analysis_note/rebuilt_cms_an/sections/06_mc_efficiency.tex`
- `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex`

## Main changes

- Added `sec:mc-efficiency` for stable cross-references.
- Defined the nominal official forced-D0 MC correction scope separately from raw yields, trigger/luminosity, prompt fraction, ZDC/EMD, and final cross-section arithmetic.
- Recorded the PYTHIA8 photonuclear setup, PhotonBeamA/B topology mapping, official pThat sample treatment, and diagnostic-only status of private/capped pThat0 checks.
- Defined the generated leading signal-D0 denominator, selected-event numerator stage, nominal HF-gap application, binomial statistical uncertainty model, and final-bin mapping.
- Added a 12-row table of official prompt event-efficiency source rows, including generated and selected counts, efficiencies, and statistical uncertainties.
- Recorded the MC-efficiency closure/systematic policy: 16/18 bins covered by the existing promoted systematic, two low-pT bins raised to the closure envelope, largest closure shift 36.3%, largest promoted systematic 60.4%, and largest increase over baseline 8.70 percentage points.
- Updated the reviewer checklist row so the official-MC item points to Section 6 and names the denominator, numerator, topology mapping, source table, reflection policy, and closure envelope.

## Source artifacts used

- `master_agent/real_cern_derivation_run_2026-06-15/derived_datasets/twiki_2024_mc_efficiency/twiki_2024_mc_efficiency_full_hf_gap_20260623_summary.json`
- `output/analysis_note/final_mc_efficiency_systematic_sidecar_summary.json`

## Verification

- Recompiled `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex` with the bundled LaTeX compile helper using TeX Live/latexmk.
- Output PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- Final compiled length: 67 pages.
- Log scan found no undefined references, overfull boxes, LaTeX errors, or package errors.
- Rendered and visually checked Section 6 pages:
  - `tmp/pdfs/step08_section6-11.png`
  - `tmp/pdfs/step08_section6-12.png`
  - `tmp/pdfs/step08_section6-13.png`
- Rendered and visually checked the updated reviewer-checklist page:
  - `tmp/pdfs/step08_reviewer_checklist-66.png`

## Result

Step 8 is complete.  Section 6 now carries the official-MC efficiency provenance, denominator/numerator definition, numerical source table, and closure-envelope treatment directly in the main note.

## Recommended next step

Step 9 should make the same style of pass over Section 7, raw-yield extraction: ensure the frozen constrained-shape policy, 18/18 converged fit status, zero sparse-sideband promotion, systematic variation count, edge-bin envelopes, and representative/full fit figure logic are all stated in the main text before the appendix.
