# Step 26 - Prompt-fraction uncertainty accounting

## Scope

This pass implemented the third AN-comparison reviewer priority: make the final-result uncertainty accounting explicit enough that the large DLS3D prompt-profile intervals cannot be confused with the printed accepted AN-total systematic column.

## Changes

- Added a prompt-fraction uncertainty-accounting calculation to `scripts/build_rebuilt_an_tables.py`.
- Added machine-readable outputs:
  - `output/analysis_note/prompt_fraction_uncertainty_accounting.csv`
  - `output/analysis_note/prompt_fraction_uncertainty_accounting_summary.json`
- Split the prompt-fraction accounting into:
  - statistical uncertainty;
  - printed accepted AN-total systematic uncertainty;
  - accepted AN-total systematic with the source-AN Prompt component removed in quadrature;
  - source-AN Prompt component, fixed at 5% in all final bins;
  - separate asymmetric DLS3D profile/stress uncertainty from the physical lower/upper prompt-fraction interval;
  - lower and upper cross-section values obtained from that prompt-fraction envelope.
- Added `figure_14_prompt_uncertainty_accounting` to the paper-style figure set.
- Added a main-body boundary/profile accounting table in Section 10.
- Added a full all-bin uncertainty-accounting table in Appendix H.
- Updated Sections 10--12 and generated table captions so the final-result `Syst. [%]` column is described as the accepted AN-total systematic field, not as the DLS3D profile envelope.

## Key numerical outcome

- The printed final-result systematic column remains 26.214--60.401%.
- The source-AN Prompt component inside that accepted total is 5% in every bin.
- The DLS3D physical prompt-profile envelope is tabulated separately.
- The largest DLS3D profile envelope is `gammaN_pt5_8_ypos1_pos2`, with `-100%/+540.845%`.
- Two rows have a DLS3D profile-up uncertainty larger than the printed accepted systematic field:
  - `gammaN_pt5_8_ypos1_pos2`;
  - `Ngamma_pt2_5_yneg1_pos1`.

## Verification

- Ran Python syntax checks for:
  - `scripts/build_rebuilt_an_tables.py`
  - `scripts/make_final_an_paper_plots.py`
- Regenerated rebuilt AN tables with `scripts/build_rebuilt_an_tables.py`.
- Regenerated paper-style figures with `scripts/make_final_an_paper_plots.py`.
- Recompiled `cmsan_24_063_rebuilt.tex`; the rebuilt PDF has 76 pages.
- Scanned the LaTeX log for warnings, missing files, undefined references, overfull/underfull boxes, and LaTeX/package errors; the strict scan returned no hits.
- Rendered and visually inspected the main prompt-accounting text, figure, boundary table, and the appendix all-bin accounting table.

## Outcome

The note now answers where the 540% prompt-fraction uncertainty goes: it is not hidden inside the printed accepted AN-total systematic column.  It is exposed as a separate asymmetric DLS3D profile/stress envelope, with machine-readable lower and upper cross-section values for every final bin.
