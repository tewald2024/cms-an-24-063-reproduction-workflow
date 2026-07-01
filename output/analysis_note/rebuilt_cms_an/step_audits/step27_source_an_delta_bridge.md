# Step 27 - Source-AN delta bridge and theory-scope note

This pass implements the reviewer request for an explicit bridge from the June 7 source AN to the rebuilt note.

## Changes made

- Added a generated table, `tables/source_an_delta_table.tex`, titled "Major changes relative to the June 7 source AN."
- Added machine-readable companion files:
  - `output/analysis_note/source_an_rebuilt_delta_table.csv`
  - `output/analysis_note/source_an_rebuilt_delta_table_summary.json`
- The bridge covers dataset certification, trigger/luminosity, official MC efficiency, prompt fraction, raw yields, systematics, and theory.
- Added front-matter overview text that explains the table is a delta bridge, not an extra correction table.
- Made the theory scope explicit: theory regeneration is skipped/deferred for now, and all theory material is retained only as historical/digitized diagnostic material.
- Retitled the theory appendix as "Historical and Diagnostic Theory Comparison" and removed any possible implication of a final theory-agreement claim.

## Numerical anchors

- Dataset certification moves from Golden JSON coverage of 93 runs / 35508 LS to Good-ZDC Golden coverage of 62 runs / 25748 LS.
- Trigger/luminosity promotion has 18/18 rows, with 2 low-pT ZDCOR rows and 16 high-pT ZDCXOR+Jet8 rows.
- Official 2024 MC efficiency maps to 18 final bins, with 16 bins covered by the existing baseline and 2 bins raised to the closure envelope.
- Prompt-fraction central corrections span `f_prompt = 0.0355--1.0`, with a maximum shift of 96.45% relative to the `f_prompt=1` convention.
- Raw-yield fits have 18/18 CovQual3 nominal rows and 198 usable variation fits.
- Systematic inputs have 18/18 promoted rows, with source-AN totals retained as the accepted baseline and validation sidecars prevented from being double-counted.
- Theory has 18/18 digitized reference slots, but no regenerated final theory tables are claimed.

## Validation

The generated table is built from the existing promoted CSV/JSON sidecars.

- Python table generator compile check passed.
- Full PDF rebuild passed with TeX Live through the bundled LaTeX compile helper.
- Strict LaTeX log scan found no warnings, overfull/underfull boxes, missing references, or LaTeX/package errors.
- Rendered page 3 of the rebuilt note and visually checked the new bridge table for readability and margin fit.
- Rendered the updated theory appendix page and verified that the section title and skipped/deferred diagnostic-only scope are visible.
- Freeze manifest refreshed: 230 tracked files, zero missing.
