# Step 29 - Raw-yield model proof pass

This pass implements the next reviewer priority after the trigger/luminosity algebra closure: make the raw-yield strategy look like evidence, not merely a policy statement.

## Changes made

- Added a machine-readable raw-yield proof table:
  - `output/analysis_note/twiki_primary_raw_yield_model_proof.csv`
  - `output/analysis_note/twiki_primary_raw_yield_model_proof_summary.json`
- Added `tables/raw_yield_edge_audit_table.tex` to Section 7 for the bins with raw-yield model envelopes above 25%.
- Added `tables/raw_yield_qa_table.tex` to Appendix G with all 18 final bins.
- The full QA table includes fit-window entries, validation signal-window entries, sideband entries, \(N_{\mathrm{raw}}\), statistical uncertainty, source-AN statistical-target ratio, \(\chi^2/\mathrm{ndf}\), approximate binned-fit \(p_{\chi^2}\), raw-yield model envelope, and dominant variation family.
- Added text explaining that the signal-window and sideband counts are validation-only and do not replace the RooFit central yields.
- Added text explaining the no-central-swap decision: the broad swapped-component variation is kept as an explicit envelope source, and the available local capped-\(p_{\mathrm{That}}=0\) swapped-template proxy has a maximum alternate-template shift of 0.111 statistical standard deviations.

## Numerical anchors

- Final Twiki-primary raw-yield package: 18/18 converged RooFit rows, covariance quality 3.
- Total selected candidates in the frozen full-skim fit histograms: 55036.
- Variation refits: 198 usable, zero failed or excluded.
- Median relative raw-yield fit uncertainty: 5.82%.
- Median raw-yield model envelope: 4.30%.
- Largest raw-yield model envelope: 49.5%.
- Five bins have model envelope above 25%; all keep the central RooFit yield and propagate the full envelope.
- 17/18 bins are within \(1.5\times\) the source-AN total-statistical target and 18/18 are within \(2\times\).

## Validation

- Python table generator compile check passed.
- Generated raw-yield proof CSV/JSON and both TeX tables from the frozen Twiki-primary sidecars and merged mass histograms.
- Full PDF rebuild passed with TeX Live through the bundled LaTeX compile helper.
- Strict LaTeX log scan found no warnings, overfull/underfull boxes, missing references, or LaTeX/package errors.
- Rendered and visually checked the main-text raw-yield edge-bin audit page.
- Rendered and visually checked Appendix G with the full raw-yield QA table.
- Freeze manifest refreshed: 244 tracked files, zero missing.
