# Step 28 - Trigger/luminosity algebra proof

This pass implements the reviewer request to prove the trigger and luminosity convention algebraically rather than leaving the large high-\(\pt\) inverse trigger factor as an implicit bookkeeping choice.

## Changes made

- Added a generated trigger/luminosity algebra table, `tables/trigger_lumi_algebra_table.tex`, in Section 4.
- Added machine-readable companion files:
  - `output/analysis_note/trigger_lumi_algebra_closure.csv`
  - `output/analysis_note/trigger_lumi_algebra_closure_summary.json`
- Added `figure_15_trigger_lumi_algebra_closure` to show the low-\(\pt\) effective luminosity, high-\(\pt\) pre-HFET-to-final luminosity conversion, and source-style/rebuilt denominator closure.
- Added a Section 4 algebra paragraph defining
  \(L_{\mathrm{src}}C_{\mathrm{src}}P_{\mathrm{prescale}}\equiv L_{\mathrm{rebuilt}}\epsilon_{\mathrm{trig}}P_{\mathrm{prescale}}\).
- Added Appendix K trigger/luminosity provenance handles: Good-ZDC JSON, promoted luminosity/prescale summary, BRIL command log, HLT path families, and accepted high-\(\pt\) trigger denominator family.
- Clarified that the factor near \(450\) is \(1/\epsilon_{\mathrm{trig}}\), not an additional luminosity multiplier.

## Numerical anchors

- Low-\(\pt\) effective luminosity: \(0.00780289~\mathrm{nb}^{-1}\), with \(\epsilon_{\mathrm{trig}}=1\) and explicit prescale 1.
- High-\(\pt\) source/pre-HFET luminosity component: \(1.230180259~\mathrm{nb}^{-1}\).
- High-\(\pt\) HFET scale: \(1.089271259392\).
- High-\(\pt\) rebuilt luminosity: \(1.230180259\times1.089271259392=1.34~\mathrm{nb}^{-1}\).
- Final-bin high-\(\pt\) trigger efficiencies span approximately \(0.00219869--0.00222274\).
- Printed inverse high-\(\pt\) trigger corrections span approximately \(449.9--454.8\).
- Source-style versus rebuilt denominator closure agrees to a maximum \(|\mathrm{ratio}-1|=7.97\times10^{-14}\).

## Validation

- Python plot generator compile check passed.
- Python table generator compile check passed.
- Final paper-style plot generation passed.
- Full PDF rebuild passed with TeX Live through the bundled LaTeX compile helper.
- Strict LaTeX log scan found no warnings, overfull/underfull boxes, missing references, or LaTeX/package errors.
- Rendered and visually checked the trigger/luminosity algebra page containing the new closure figure and HLT path table.
- Rendered and visually checked Appendix K to confirm the long HLT path families and provenance handles fit inside the page margins.
- Freeze manifest refreshed: 238 tracked files, zero missing.
