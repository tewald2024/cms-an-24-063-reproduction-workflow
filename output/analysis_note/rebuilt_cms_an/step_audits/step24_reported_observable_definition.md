# Step 24 - Reported-observable definition and source-AN convention bridge

## Scope

This pass implemented the first reviewer priority from the AN-comparison review: make the measured observable impossible to misunderstand.  The rebuilt note now states up front that its reported central values are prompt-corrected \(\Dzero+\Dzerobar\) cross sections, while the original/source AN convention is retained as an explicit comparison bridge.

## Changes

- Updated the title, abstract, front-matter status box, overview, cross-section calculation, and results sections to identify the reported observable as prompt-corrected.
- Added a new "Definition of the Reported Observable" subsection in the introduction.
- Made Eq. 1's numerator convention explicit: the central result uses \(N_{\mathrm{raw}} f_{\mathrm{prompt}}\).
- Added an appendix comparison table that recomputes all 18 bins with \(f_{\mathrm{prompt}}=1\) using the same denominator as the final calculator.
- Added a source-AN convention bridge table showing raw yield, adopted prompt fraction, prompt-corrected central value, inclusive-equivalent central value, relative shift, and DLS3D adoption reason.
- Added machine-readable comparison outputs:
  - `output/analysis_note/prompt_corrected_observable_comparison.csv`
  - `output/analysis_note/prompt_corrected_observable_comparison_summary.json`

## Verification

- Regenerated rebuilt AN tables with `scripts/build_rebuilt_an_tables.py`.
- Recompiled `cmsan_24_063_rebuilt.tex`; the rebuilt PDF has 70 pages.
- Scanned the LaTeX log for warnings, missing files, undefined references, overfull/underfull boxes, and LaTeX/package errors; the strict scan returned no hits.
- Extracted rebuilt PDF text and confirmed the new observable-definition and source-AN bridge language is present.
- Rendered and visually inspected the title page, observable-definition page, and the two source-AN bridge table pages.

## Outcome

The note now makes a clear, auditable choice: the reported result is prompt-corrected, and the source-AN inclusive-equivalent convention is documented as a comparison table rather than left implicit.
