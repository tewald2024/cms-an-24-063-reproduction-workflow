# Step 22 audit: handoff-language and appendix image-label polish

## Scope

This pass removed remaining construction-era language from the professor-facing
PDF path.  The target was not physics content, but presentation: terms such as
`not embedded`, `readiness`, `scaffold`, `blocked`, and image-level sidecar
labels that made appendix material read like a work log rather than an analysis
note.

## Fixes made

- Rewrote appendix prose that explained omitted historical dashboards.  The
  appendix now states the positive final scope of each validation block.
- Regenerated the MC-efficiency systematic plot with final-note wording:
  `Final MC efficiency closure/reweighting systematic summary`.
- Regenerated the local pThat0 DCA-template cross-check plot with
  `Cross-Check` wording instead of `Readiness`.
- Regenerated the D0-skim nTrack validation plot, replacing `Still blocked` and
  the internal status token with `Use in note: Validation cross-check only`.

## Verification

- Rebuilt the PDF with `latexmk -pdf -interaction=nonstopmode -halt-on-error
  -outdir=build cmsan_24_063_rebuilt.tex`.
- The rebuilt PDF remains 67 pages:
  `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- LaTeX log scan found no warnings, overfull/underfull boxes, undefined
  references, missing files, or LaTeX/package errors.
- PDF extracted-text scan found no hits for stale handoff terms:
  `TODO`, `TBD`, `FIXME`, `placeholder`, `undefined`, `blocker`, `blocked`,
  `still needed`, `not ready`, `missing`, `strict table`, `strict correction`,
  `not embedded`, `scaffold`, `readiness`, `incomplete`, `obsolete
  construction`, `construction-stage`, `Still blocked`, `Sidecar Readiness`,
  `DCA-Template Readiness`, or `systematic sidecar`.
- Visual checks were performed on:
  - page 40, MC-efficiency systematic summary;
  - page 49, D0-skim nTrack validation;
  - page 59, DLS3D prompt-fraction validation;
  - page 60, systematics validation.

## Note

The nTrack plotting script emitted matplotlib/font-cache warnings because the
system cache directories are not writable in this environment.  The command
completed successfully and wrote the updated plot.
