# Step 9 Audit: Raw-Yield Extraction

## Scope

Expanded Section 7 into an AN-style raw-yield extraction section for the Twiki-primary full-skim frozen constrained-shape package.

## Files updated

- `output/analysis_note/rebuilt_cms_an/sections/07_raw_yields.tex`
- `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex`

## Main changes

- Made explicit that the final raw-yield source is the official Twiki-primary full D0 skim, not the earlier reduced-skim sparse-sideband validation package.
- Added the central mass-fit model \(F(m)=N_{\mathrm{raw}}S(m)+N_{\mathrm{bkg}}B(m)\).
- Recorded the fixed global double-Gaussian signal-shape parameters:
  - mean \(=1.864570~\mathrm{GeV}\)
  - \(\sigma_1=10.828~\mathrm{MeV}\)
  - \(\sigma_2=20.691~\mathrm{MeV}\)
  - narrow fraction \(=0.590\)
- Added Table `tab:raw-yield-policy`, summarizing the input source, fit coverage, mass range, signal and background treatment, swapped-component policy, central-value promotion, and systematic-envelope coverage.
- Clarified that all 18 rows are promoted from converged covariance-quality-3 RooFit fits, with no final sparse-sideband rows.
- Kept the model-envelope treatment explicit: 198 usable variation fits, no failed/excluded variation fits, median fit uncertainty 5.82%, median model envelope 4.30%, largest edge-bin envelope 49.5%, and maximum envelope/statistical-uncertainty ratio 6.18.
- Updated the reviewer checklist to mention the full-skim package, fixed global signal-shape parameters, zero final sparse-sideband rows, and 198 usable systematic variation fits.

## Source artifacts used

- `output/analysis_note/final_roofit_raw_yield_package_twiki_primary_summary.json`
- `output/analysis_note/final_raw_yield_input_promotion_twiki_primary_summary.json`
- `output/analysis_note/twiki_primary_raw_yield_fit_evidence_summary.json`
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_envelope_summary.json`
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_envelope_note.md`
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv`

## Verification

- Recompiled `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex` with the bundled LaTeX compile helper using TeX Live/latexmk.
- Output PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- Final compiled length: 68 pages.
- Log scan found no undefined references, overfull boxes, LaTeX errors, or package errors.
- Rendered and visually checked the raw-yield section pages:
  - `tmp/pdfs/step09_section7_clean-14.png`
  - `tmp/pdfs/step09_section7_clean-15.png`
  - earlier full-section render: `tmp/pdfs/step09_section7_fixed-14.png` through `tmp/pdfs/step09_section7_fixed-18.png`
- Adjusted float placement after visual QA so the Section 7 prose is not interrupted by floated figures.

## Result

Step 9 is complete.  Section 7 now defines the final raw-yield extraction policy, the promoted source, the fit model, the fixed signal-shape parameters, and the model-envelope treatment directly in the main note.

## Recommended next step

Step 10 should apply the same treatment to Section 8, prompt fraction and DLS3D: make the final observable, sideband subtraction, template inputs, merged-bin validation policy, boundary/profile uncertainty treatment, and final 18-bin propagation fully explicit in the main text.
