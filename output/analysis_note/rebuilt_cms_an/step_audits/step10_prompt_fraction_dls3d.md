# Step 10 Audit: Prompt Fraction and DLS3D

## Scope

Expanded Section 8 into an AN-style prompt-fraction and DLS3D treatment section using the promoted Twiki-primary DLS3D inputs.

## Files updated

- `output/analysis_note/rebuilt_cms_an/sections/08_prompt_fraction.tex`
- `output/analysis_note/rebuilt_cms_an/tables/prompt_fraction_table.tex`
- `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex`

## Main changes

- Added Section label `sec:prompt-fraction` for reviewer-checklist and cross-section references.
- Made explicit that the final observable is \(\mathrm{DLS3D}=\texttt{DsvpvDistance}/\texttt{DsvpvDisErr}\), because the final Twiki-primary data skims have DLS3D information but not the direct \texttt{Dip3D}/\texttt{Dip3derr} branch pair.
- Added the DLS3D binned-Poisson template model:
  \[
  \nu_i=b_i^{\mathrm{sb}}+N_{\mathrm{sig}}\left[f_{\mathrm{prompt}}P_i+\left(1-f_{\mathrm{prompt}}\right)F_i\right].
  \]
- Added Table `tab:prompt-fraction-policy`, summarizing the observable, data source, official MC template source, validation binning, strict promotion status, boundary handling, and uncertainty convention.
- Recorded the final promotion gate in the main text: 18/18 prompt-fraction rows are promoted to canonical correction inputs; the strict preflight has 18 ready rows and zero blocked rows.
- Replaced the previous diagnostic direct-fit prompt-fraction table with the promoted strict correction-stack values:
  - seven direct interior fits,
  - three direct boundary-caution fits,
  - one low-\(\pt\) unity assignment with full relative uncertainty,
  - four \(\pt\)-merged envelopes for unit direct fits,
  - three \(\pt\)-merged envelopes for zero direct fits.
- Updated the reviewer checklist to cite Section `sec:prompt-fraction` and to distinguish direct, boundary/profile, and \(\pt\)-merged-envelope prompt-fraction rows.

## Source artifacts used

- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_summary.json`
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_audit.csv`
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_summary.json`
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_template_summary.json`
- `output/analysis_note/twiki_primary_dls3d_an_style_validation_summary.json`
- `output/analysis_note/final_dls3d_prompt_fraction_validation_summary.json`
- `output/analysis_note/final_dca_template_branch_readiness_summary.json`

## Verification

- Recompiled `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex` with TeX Live/latexmk.
- Output PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- Final compiled length: 71 pages.
- Log scan found no undefined references, overfull boxes, underfull boxes, LaTeX warnings, or package errors.
- Rendered and visually checked the affected prompt-fraction pages:
  - `output/analysis_note/rebuilt_cms_an/build/step10_render/section08-17.png`
  - `output/analysis_note/rebuilt_cms_an/build/step10_render/section08-18.png`
  - `output/analysis_note/rebuilt_cms_an/build/step10_render/section08-19.png`
  - `output/analysis_note/rebuilt_cms_an/build/step10_render/section08_tail-20.png`
  - `output/analysis_note/rebuilt_cms_an/build/step10_render/section08_tail-21.png`
- Visual QA confirmed that the policy table, validation table, prompt-fraction summary figure, DLS3D example figure, and promoted strict-input table are readable and contained within the page.

## Result

Step 10 is complete.  Section 8 now documents the final DLS3D observable, sideband-scaled prompt/feeddown template model, AN-style merged-bin validation strategy, and canonical 18-bin prompt-fraction promotion policy directly in the main note.

## Recommended next step

Step 11 should apply the same rebuild treatment to Section 9, other corrections: EMD pileup, HYDJET hadronic contamination, branching fraction, trigger correction, and any remaining small global or bin-dependent factors should be stated as final correction-stack inputs with source artifacts and uncertainty propagation.
