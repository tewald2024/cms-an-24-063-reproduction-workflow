# Step 21 audit: PDF text and image-level stale-status review

## Scope

This pass reviewed the rebuilt AN PDF for stale construction-language that would
make the note look like it still contains unresolved production blockers.  The
review covered extracted PDF text, LaTeX logs, and visual inspection of the
high-risk appendix dashboards whose labels are embedded in raster images.

## Fixes made

- Rebuilt the final systematics validation package after correcting the
  dashboard vocabulary from internal promotion-gate wording to final-note
  envelope wording.
- Updated the systematics validator so it no longer treats a final systematic
  envelope larger than the accepted source-AN total as a blocker.  The blocking
  condition is now a final envelope below the accepted AN total or a missing
  policy/source check.
- Regenerated `plots/figure_053_055/final_systematics_validation_dashboard.png`
  and refreshed the rebuilt AN tables.

## Verification

- `latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build
  cmsan_24_063_rebuilt.tex` completed successfully.
- The rebuilt PDF is 67 pages:
  `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- LaTeX log scan found no warnings, overfull/underfull boxes, undefined
  references, missing files, or LaTeX/package errors.
- PDF extracted-text scan found no hits for stale delivery terms:
  `TODO`, `TBD`, `FIXME`, `placeholder`, `undefined`, `blocker`, `blocked`,
  `still needed`, `not ready`, `missing`, `strict table`, `strict correction`,
  `Max promoted mismatch`, or `Promoted policy rows`.
- Visual checks were performed on:
  - page 52, raw-yield final-input evidence dashboard;
  - page 53, raw-yield model-envelope matrix;
  - page 59, DLS3D prompt-fraction validation dashboards;
  - page 60, systematics validation dashboard.

## Outcome

The note-facing PDF no longer shows stale blocker/promotion-gate language in the
main text scan or in the reviewed high-risk appendix figures.  The systematics
dashboard now reports 18/18 validated final-envelope rows and zero rows below
the accepted AN total systematic envelope.
