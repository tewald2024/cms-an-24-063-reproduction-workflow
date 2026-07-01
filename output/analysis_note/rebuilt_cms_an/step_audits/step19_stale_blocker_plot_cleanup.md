# Step 19: Stale Blocker-Plot Cleanup

## Scope

This pass removed historical promotion-gate and readiness dashboards from the reviewer-facing rebuilt AN when those plots preserved obsolete pre-promotion states.  The files remain in the workspace as provenance, but they are no longer embedded in the compiled note.

## Removed From The PDF

- Trigger/luminosity promotion-gate and trigger-map readiness dashboards.
- Process-label readiness dashboard.
- HYDJET contamination readiness dashboard.
- MC-efficiency promotion-gate dashboard.
- Signal-MC denominator-readiness and generic-pThat compatibility dashboards.
- Systematic-scaffold and EMD-readiness dashboards.
- Kinematic/theory readiness and final-interpretation sidecar dashboards.
- Run-period operational and ZDC/L1 schema readiness dashboards.
- Prompt-fraction/DCA promotion-gate dashboard that still showed pre-promotion blocked rows.

## Replaced Or Kept

- Kept promoted high-\(p_{\mathrm{T}}\) trigger sidecar and correction-matrix figures.
- Kept official 2024 MC efficiency, Twiki MC-manifest, raw-yield, DLS3D validation, systematics-validation, and ZDC stability figures.
- Regenerated `plots/figure_050_052/final_dls3d_prompt_fraction_validation_dashboard.png` from its source script with final-note wording: “Final Input Coverage” and “remaining review items = 0.”
- Kept the local pThat0 DCA-template readiness plot only as a clearly labeled private diagnostic cross-check; it does not show blocked promotion gates.

## Verification

- Recompiled `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex` with `latexmk`.
- Final PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- Page count after cleanup: 67 pages.
- LaTeX log scan found no warnings, undefined references, missing files, or errors.
- Source/aux/build scans found no rendered `blocked`/`blocker` language in note sections or tables and no references to the removed stale dashboard filenames.
- Rendered the DLS3D appendix page after recompilation and confirmed the PDF contains the cleaned dashboard wording.
