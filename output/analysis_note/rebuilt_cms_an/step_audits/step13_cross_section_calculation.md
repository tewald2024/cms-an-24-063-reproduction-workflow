# Step 13 audit: cross-section calculation section

Date: 2026-06-30

## Scope

Rebuilt Section 11 so the note explicitly documents how the final cross-section numbers are calculated from the strict correction inputs.  This pass turns the section from a compact formula placeholder into an auditable analysis-note section with the calculator route, input/output files, denominator convention, bin widths, uncertainty propagation, and numerical preflight checks.

## Files updated

- `output/analysis_note/rebuilt_cms_an/sections/11_cross_section.tex`
- `output/analysis_note/rebuilt_cms_an/tables/cross_section_calculation_table.tex`
- `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex`
- `scripts/build_rebuilt_an_tables.py`

## Source artifacts

- `output/analysis_note/final_cross_section_preflight_summary.json`
- `output/analysis_note/final_cross_section_preflight_report.csv`
- `output/analysis_note/final_correction_inputs_template.csv`
- `output/analysis_note/final_cross_sections.csv`
- `output/analysis_note/final_cross_sections_summary.json`
- `output/analysis_note/final_cross_sections_note_table_summary.json`
- `output/analysis_note/final_correction_stack_readiness_summary.json`
- `scripts/compute_final_cross_sections.py`

## Content changes

- Added `sec:xsec-calculation` and a full prose definition of the strict preflight gate.
- Documented that the calculator reads `final_correction_inputs_template.csv`, writes `final_cross_sections.csv`, and does not rely on hand-edited result rows.
- Kept the final differential cross-section formula and expanded the definitions of every denominator term.
- Added explicit bin-width and unit conventions: `delta_pt = 3 GeV` for the two lower pT intervals, `delta_pt = 4 GeV` for 8-12 GeV, `delta_y = 2` for the low-pT integrated rapidity bin, and `delta_y = 1` for the higher-pT rapidity bins.
- Added the low-pT and high-pT luminosity/trigger convention so no hidden scale factor is implied after the calculator runs.
- Added the statistical uncertainty propagation equation and explained the AN-total systematic override policy.
- Added `tab:xsec-calculation-route`, generated from the final JSON/CSV artifacts, with 18/18 strict rows ready and zero blocked rows.
- Updated the reviewer checklist row for final cross sections and topology reflection.

## Verification

- Regenerated rebuilt AN tables with `python3 scripts/build_rebuilt_an_tables.py`.
- Compiled `cmsan_24_063_rebuilt.tex` with the TeX Live route through `scripts/compile_latex.py`.
- Compile result: passed, 73-page PDF produced at `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- Log scan found no `Warning`, `Overfull`, `Underfull`, `undefined`, `LaTeX Error`, `Package ... Error`, or `Missing` matches.
- Rendered pages 25-30 to `output/analysis_note/rebuilt_cms_an/build/step13_render/`.
- Visual QA: Section 11 and its calculation table fit cleanly; the transition into Section 12 is clean.

## Result

Section 11 now gives a reproducible final calculation route rather than only the final formula.  The reader can trace each reported cross-section value to the strict input table, preflight report, denominator terms, and uncertainty policy.

## Recommended next step

Rebuild Section 12, especially the final results table/diagnostics.  The current result table is readable, but it splits across pages without a continued-table marker, and the reflected-topology/theory diagnostic discussion should be made as polished as the calculation section.
