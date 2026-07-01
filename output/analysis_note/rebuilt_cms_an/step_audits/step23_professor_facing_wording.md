# Step 23 - Professor-facing wording polish

## Scope

This pass cleaned up remaining internal-analysis wording that could distract a professor or AN reviewer from the physics content.  No physics inputs, bin values, uncertainties, or selection requirements were changed.  One stale appendix dashboard was regenerated so its status text reflects the already-promoted official-MC efficiency inputs.

## Changes

- Replaced visible "private pThat0" wording with local/capped \(p_{\mathrm{That}}=0\) validation language in the main note and appendix captions.
- Rephrased the raw-yield history paragraph so reduced-skim and sparse-sideband material reads as validation history rather than an unresolved alternate route.
- Replaced "private-branch approximation" in the DLS3D section with "ad hoc branch substitution."
- Updated the reviewer sign-off packet to point at this pass and to describe local capped-pThat0 material as validation-only.
- Polished the non-theory reviewer closure memo so it describes complete calculator inputs and assigned rows instead of internal promotion-gate mechanics.
- Regenerated the Twiki 2024 official-MC manifest dashboard from the current MC-efficiency promotion summary, replacing the obsolete "not promoted" dashboard state with 18 assigned efficiency rows and final review notes.

## Verification

- Recompiled `cmsan_24_063_rebuilt.tex` after the wording edits.
- Checked the LaTeX log for errors, missing files, undefined references, and overfull/underfull boxes.
- Re-scanned the rebuilt PDF text for stale professor-facing phrases including `private pThat0`, `private-branch`, `strict final`, `sidecar-envelope`, `sidecar artifacts`, and `zero blocked`.
- Rendered affected PDF pages covering the overview, MC-efficiency text, local \(p_{\mathrm{That}}=0\) appendix captions, the Twiki official-MC manifest dashboard, and DLS3D cross-check caption for visual inspection.

## Outcome

The note keeps the local capped-\(p_{\mathrm{That}}=0\) studies visible as validation evidence while the text now consistently emphasizes the Twiki official MC as the nominal efficiency source.
