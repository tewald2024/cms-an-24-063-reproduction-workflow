# Step 12 Audit: Systematic Uncertainties

## Scope

Expanded Section 10 into an AN-style systematic-uncertainty policy section using the promoted AN-total override and final sidecar/elevation inputs.

## Files updated

- `output/analysis_note/rebuilt_cms_an/sections/10_systematics.tex`
- `output/analysis_note/rebuilt_cms_an/tables/systematics_table.tex`
- `output/analysis_note/rebuilt_cms_an/tables/systematics_policy_table.tex`
- `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex`
- `scripts/build_rebuilt_an_tables.py`

## Main changes

- Made explicit that the accepted source-AN total systematic uncertainties from Tables 10 and 11 are the baseline and that the strict input table stores one final per-bin systematic field.
- Clarified the no-double-counting policy: component studies are sidecars and upward guards, not additional terms summed again on top of the final assigned systematic.
- Added the source-AN validation details:
  - 396 source rows parsed,
  - 18 total-statistical rows,
  - 18 total-systematic rows,
  - 360 component rows,
  - 18/18 strict rows promoted,
  - zero missing systematic fields,
  - source-total agreement to numerical precision,
  - component quadrature closure within 0.0077 percentage points.
- Added Table `tab:systematics-policy`, summarizing the final systematic sidecar policy for AN-total override, source-table validation, dominant components, raw-yield model, MC-efficiency closure, HF threshold, prompt fraction, EMD, and HYDJET.
- Updated the topology summary table to show both the source-AN baseline range and the final assigned systematic-field range.
- Corrected the main-text ranges:
  - source baseline: \(26.05\%\)--\(47.95\%\) for \(\xngamman{}\), \(26.1\%\)--\(37.68\%\) for \(\ngammagamma{}\),
  - final assigned field: \(26.21\%\)--\(55.62\%\) for \(\xngamman{}\), \(26.37\%\)--\(60.40\%\) for \(\ngammagamma{}\).
- Updated the systematics figure caption so it no longer implies that the source baseline alone is the final assigned field.
- Updated the reviewer checklist to mark the systematics policy as explicit.
- Updated `scripts/build_rebuilt_an_tables.py` so the new systematics policy and topology tables are generated from promoted artifacts.

## Source artifacts used

- `output/analysis_note/final_systematics_validation_summary.json`
- `output/analysis_note/final_systematics_validation_note_table.csv`
- `output/analysis_note/final_systematics_validation_component_matrix.csv`
- `output/analysis_note/final_systematics_input_promotion_summary.json`
- `output/analysis_note/final_cross_sections.csv`
- `output/analysis_note/final_correction_inputs_template.csv`
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_envelope_summary.json`
- `output/analysis_note/final_mc_efficiency_systematic_sidecar_summary.json`
- `output/analysis_note/final_hf_threshold_systematic_summary.json`
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_summary.json`
- `output/analysis_note/final_emd_pileup_input_promotion_summary.json`
- `output/analysis_note/final_hydjet_contamination_promotion_summary.json`

## Verification

- Regenerated rebuilt-note tables with `python3 scripts/build_rebuilt_an_tables.py`.
- Recompiled `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex` using the LaTeX compile helper with TeX Live/latexmk.
- Output PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- Final compiled length: 73 pages.
- Log scan found no undefined references, overfull boxes, underfull boxes, LaTeX warnings, LaTeX errors, or package errors.
- Rendered and visually checked the affected pages:
  - `output/analysis_note/rebuilt_cms_an/build/step12_render/section10_final-23.png`
  - `output/analysis_note/rebuilt_cms_an/build/step12_render/section10_final-24.png`
  - `output/analysis_note/rebuilt_cms_an/build/step12_render/section10_final-25.png`
  - `output/analysis_note/rebuilt_cms_an/build/step12_render/section10_final-26.png`
- Visual QA confirmed that the Section 10 prose, policy table, topology summary table, systematics heatmap, and HF-threshold response figure are readable and contained within the page.

## Result

Step 12 is complete.  Section 10 now states the final systematic-uncertainty policy directly, distinguishes the source-AN baseline from the final assigned systematic field, and documents the promoted sidecars that close the systematic-uncertainty blockers.

## Recommended next step

Step 13 should rebuild Section 11, cross-section calculation: make the formula inputs, denominator convention, units, bin-width handling, uncertainty propagation, and final-table production route explicit, and verify that the result table reflects the final correction-stack fields.
