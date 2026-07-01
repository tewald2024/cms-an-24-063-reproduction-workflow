# Step 20: Editorial Sign-Off Polish

## Scope

This pass converted the rebuilt AN from construction/work-log language into final-note language and prepared the reviewer sign-off packet.  Historical blocker and promotion-gate artifacts remain in the workspace as provenance, but the compiled note now presents the accepted correction-input package, validation material, and remaining human sign-off items without treating them as active blockers.

## Files Updated

- `scripts/build_rebuilt_an_tables.py`: regenerated final-note table wording for the input-completeness, prompt-fraction, small-correction, systematics, and cross-section calculation tables.
- `scripts/make_final_an_paper_plots.py`: changed the overview flowchart label from "Correction stack" to "Correction table" and regenerated `plots/final_an_paper/`.
- `scripts/build_final_dls3d_prompt_fraction_validation_package.py` and `scripts/build_an_style_dls3d_validation.py`: regenerated the DLS3D validation dashboard and AN-style validation table with "correction inputs" / "cross-section calculator" wording.
- Main sections `02`--`04` and `06`--`13`: removed stale promotion/preflight/sidecar phrasing where it was being used as reviewer-facing language; retained provenance terms only where they name actual historical files.
- `output/analysis_note/rebuilt_cms_an/reviewer_signoff_packet.md`: added the compact human sign-off checklist for data/certification, trigger/luminosity, raw yields, DLS3D prompt fraction, official MC efficiency, HYDJET, systematics, and reflected-topology/theory treatment.

## Verification

- Re-ran `python3 scripts/build_rebuilt_an_tables.py`.
- Re-ran `python3 scripts/make_final_an_paper_plots.py`.
- Re-ran `python3 scripts/build_final_dls3d_prompt_fraction_validation_package.py`.
- Re-ran `python3 scripts/build_an_style_dls3d_validation.py` and synced its generated table into the rebuilt-note table directory.
- Recompiled `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex` with `latexmk`.
- Final PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- Page count after the polish pass: 67 pages.
- LaTeX log scan found no warnings, overfull or underfull boxes, undefined references, missing files, or errors.
- Section/table/aux scans found no rendered `blocked`, `blocker`, `todo`, `tbd`, `strict`, `promotion`, `preflight`, `correction stack`, or `final stack` language.
- Rendered and visually checked representative pages from the overview, MC/raw-yield, DLS3D validation, systematics/results, and reviewer-checklist appendix ranges under `output/analysis_note/rebuilt_cms_an/build/step20_render/`.
- Refreshed the freeze manifest after the final pass: 203 tracked files, 0 missing.

## Human Sign-Off Boundary

The package is mechanically complete for internal review.  Final collaboration approval still requires human sign-off on the physics policies summarized in `reviewer_signoff_packet.md`; this pass does not substitute for that approval.
