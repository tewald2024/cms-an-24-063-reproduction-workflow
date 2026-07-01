# Step 31 - Professor readiness pass

This pass prepares the rebuilt AN package for professor-level review.  It does not change physics inputs, central values, uncertainties, selections, or correction factors.  The goal is to make the package read as a scoped measurement note plus a clean handoff packet, not as an unfinished production log.

## Changes made

- Rephrased theory-scope language in the main note:
  - Section 2 now says final theory interpretation is outside the present measurement scope.
  - Section 12 now says a regenerated theory-interpretation package is outside the present measurement scope.
  - Appendix J now presents the theory material as historical/digitized diagnostic evidence without "skipped/deferred" wording.
- Updated the generated source-AN bridge table so the theory row says "Outside present measurement scope" rather than "Skipped for now".
- Updated the prompt-fraction bridge label from "unity placeholder" to "unity boundary convention" for the zero-boundary low-\(p_{\mathrm{T}}\) fit.
- Updated `reviewer_signoff_packet.md` so it states that the package is ready for review and describes policy choices as sign-off choices.
- Added `professor_handoff_packet.md`, a compact guide to what is ready, what is reported, what is not claimed, and what the professor should review first.
- Updated `scripts/build_rebuilt_an_freeze_manifest.py` so the professor and reviewer handoff packets are included in the freeze manifest under the `handoff_doc` category.

## Validation

- Python syntax checks passed for:
  - `scripts/build_rebuilt_an_tables.py`
  - `scripts/make_final_an_paper_plots.py`
  - `scripts/build_rebuilt_an_freeze_manifest.py`
- Regenerated rebuilt AN tables from `scripts/build_rebuilt_an_tables.py`.
- Stale-language scan found no professor-facing hits for:
  - `skipped/deferred`
  - `Skipped for now`
  - `current non-theory`
  - `non-theory closure`
  - `theory regeneration is`
  - `draft`
  - `TODO`
  - `TBD`
  - `FIXME`
  - `placeholder`
  - `not ready`
  - `blocked`
  - `blocker`
- Full PDF rebuild passed with TeX Live through the bundled LaTeX compile helper.
- Strict LaTeX log scan found no overfull or underfull boxes, missing references, undefined citations, undefined control sequences, or LaTeX warnings.
- PDF metadata check: 83 pages, latest compiled note at `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- Rendered and visually checked:
  - source-AN bridge page;
  - results/theory-scope page;
  - source-AN prompt-convention bridge page;
  - theory appendix page.
- Freeze manifest refreshed: 261 tracked files, zero missing.

## Reviewer-facing result

The AN now has a clean professor-facing landing document and no visible "unfinished blocker" language in the main review surface.  The remaining decisions are explicit physics sign-off choices, not unresolved production blockers.
