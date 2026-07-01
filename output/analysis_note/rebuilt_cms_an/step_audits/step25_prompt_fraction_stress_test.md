# Step 25 - Prompt-fraction danger-bin stress test

## Scope

This pass implemented the second AN-comparison reviewer priority: resolve the prompt-fraction danger bins by making the weak and boundary-sensitive final-bin DLS3D fits explicit, stress-tested, and auditable.

## Changes

- Added a main-body subsection, "Prompt-Fraction Stress Tests and Boundary Rule", in Section 8.
- Added an explicit boundary rule:
  - hard zero/unit direct fits use a nonzero \(\pt\)-merged central value when available;
  - positive direct fits whose profile touches a physical boundary are retained only with boundary-caution labeling and stress tests;
  - exact-zero prompt fractions are not used as strict positive cross-section inputs.
- Added a low-prompt explanation table for the two adopted \(f_{\mathrm{prompt}}<0.5\) bins:
  - \(Xn0n/\gamma N\), \(5<\pt<8\) GeV, \(1<y<2\), \(f_{\mathrm{prompt}}=0.0355\);
  - \(0nXn/N\gamma\), \(2<\pt<5\) GeV, \(-1<y<1\), \(f_{\mathrm{prompt}}=0.135\).
- Added the four-assumption stress figure:
  - nominal rebuilt \(f_{\mathrm{prompt}}\);
  - \(f_{\mathrm{prompt}}=1\);
  - \(\pt\)-merged prompt fraction;
  - source-AN-style high-prompt expectation.
- Added an appendix all-bin stress-test table with DLS3D data entries, sideband entries, prompt/feeddown MC template counts, direct profile intervals, merged-bin prompt fractions, reflected-topology prompt fractions, source-AN/DCA expectation values, adopted prompt fractions, and adoption reasons.
- Added machine-readable stress-test outputs:
  - `output/analysis_note/twiki_primary_dls3d_prompt_fraction_stress_test.csv`
  - `output/analysis_note/twiki_primary_dls3d_prompt_fraction_stress_test_summary.json`

## Verification

- Regenerated final AN paper plots with `scripts/make_final_an_paper_plots.py`.
- Regenerated rebuilt AN tables with `scripts/build_rebuilt_an_tables.py`.
- Recompiled `cmsan_24_063_rebuilt.tex`; the rebuilt PDF has 72 pages.
- Scanned the LaTeX log for warnings, missing files, undefined references, overfull/underfull boxes, and LaTeX/package errors; the strict scan returned no hits.
- Rendered and visually inspected the main prompt-stress pages and the appendix all-bin stress table.

## Outcome

The low prompt-fraction bins no longer silently control the final central values.  They remain in the nominal prompt-corrected result, but the note now exposes their statistics, boundary behavior, reflected/source expectations, and cross-section impact under alternate prompt assumptions.
