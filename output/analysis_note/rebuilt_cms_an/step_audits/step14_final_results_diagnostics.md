# Step 14 audit: final results and diagnostics section

Date: 2026-06-30

## Scope

Rebuilt Section 12 so the note presents the final measurement first, then the diagnostics.  This pass improves the result-section structure, adds an artifact-generated bookkeeping table, keeps the final cross-section table on one page, and makes the reflected-topology and theory-ratio figures explicitly secondary checks.

## Files updated

- `output/analysis_note/rebuilt_cms_an/sections/12_results.tex`
- `output/analysis_note/rebuilt_cms_an/tables/results_summary_table.tex`
- `output/analysis_note/rebuilt_cms_an/tables/cross_section_table.tex`
- `scripts/build_rebuilt_an_tables.py`

## Source artifacts

- `output/analysis_note/final_cross_sections.csv`
- `output/analysis_note/final_cross_sections_note_table_summary.json`
- `output/analysis_note/final_symmetry_ratio_diagnostic.csv`
- `output/analysis_note/final_theory_comparison_summary.json`

## Content changes

- Reorganized Section 12 into a measurement-first flow:
  - final result overview,
  - `tab:results-summary`,
  - measured differential cross-section figure,
  - final numerical cross-section table,
  - reflected-topology and theory diagnostics.
- Added `results_summary_table.tex`, generated from the frozen result, symmetry, and theory-diagnostic artifacts.
- Moved the final numerical table directly after the final cross-section figure so it is no longer buried after the diagnostics.
- Added `tab:final-cross-sections` to the generated longtable.
- Added proper longtable continuation metadata, while the final layout now keeps the full 18-row result table on one page.
- Changed the generated cross-section table values from `e+06` notation to LaTeX scientific notation.
- Added an explicit page break before the diagnostic subsection to avoid figure clipping.
- Folded the closing diagnostic caveat into the theory-diagnostic prose to remove an orphaned tail page.

## Verification

- Regenerated rebuilt AN tables with `python3 scripts/build_rebuilt_an_tables.py`.
- Compiled `cmsan_24_063_rebuilt.tex` with the TeX Live route through `scripts/compile_latex.py`.
- Compile result: passed, 73-page PDF produced at `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- Log scan found no `Warning`, `Overfull`, `Underfull`, `undefined`, `LaTeX Error`, `Package ... Error`, or `Missing` matches.
- Rendered pages 28-31 to `output/analysis_note/rebuilt_cms_an/build/step14_render/`.
- Visual QA:
  - Section 12 summary table is readable.
  - Final result plot and full numerical table fit cleanly on one page.
  - Diagnostic subsection starts cleanly after the page break.
  - Reflected-topology and theory-diagnostic figures are not clipped.
  - No orphaned one-line tail page remains.

## Result

Section 12 now reads like a final-results section instead of a plot dump.  The measured result is foregrounded, the numerical table is close to the result figure, and the diagnostic plots are clearly labeled as checks that do not alter the reported observable.

## Recommended next step

Run the next editorial/reviewer pass over the appendix/checklist material and the front/back matter: make sure the reviewer closure table, artifact manifest, figure list, and section-transition language all match the rebuilt Sections 6-12.
