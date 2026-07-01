# Step 17: Freeze Package Manifest

Date: 2026-06-30

## Scope

This pass created a reproducibility manifest for the current rebuilt CMS AN-24-063 package.  The goal was to bind the 74-page compiled PDF to its exact TeX sources, generated tables, note figures, appendix mass-fit PNGs, strict CSV/JSON inputs, source scripts, and rebuild audit trail.

## Updates Made

- Added `scripts/build_rebuilt_an_freeze_manifest.py`.
- Generated:
  - `output/analysis_note/rebuilt_cms_an/freeze_manifest.md`
  - `output/analysis_note/rebuilt_cms_an/freeze_manifest.json`
  - `output/analysis_note/rebuilt_cms_an/freeze_manifest_files.csv`
- The manifest records SHA-256 hashes, file sizes, modification times, CSV row counts, and JSON top-level summaries where applicable.
- The manifest intentionally excludes historical rendered QA PNGs under `build/step*_render/`; those are visual-check artifacts, not source inputs.

## Manifest Coverage

The manifest tracks:

- latest compiled note PDF and log;
- main TeX file and all section TeX files;
- all generated table TeX files included by the note;
- all graphics directly included by the note, including final paper figures and raw-yield appendix PNGs;
- PNG companions for the final paper figure PDFs;
- strict analysis CSV/JSON inputs consumed by the table and figure builders;
- scripts needed to rebuild figures, tables, and central note inputs;
- all step-audit markdown files in the rebuilt-note audit trail.

## Verification

Ran:

```bash
python3 scripts/build_rebuilt_an_freeze_manifest.py
```

Final result after adding this audit file and extending the manifest parser to capture appendix `\appplot` and `\apptwoplot` graphics:

- tracked files: 214;
- missing files: 0;
- categories covered: build outputs, LaTeX sources, generated tables, 101 note graphics, figure previews, strict inputs, source scripts, and step audits.

The manifest was regenerated after this audit was added so that the audit trail itself is included in the frozen package inventory.  The appendix figure paths are now included in the manifest rather than only the raw `\includegraphics` calls visible to the first parser.

## Recommended Next Step

Run a final reviewer-readiness pass over the 74-page PDF using the manifest as the source-of-truth checklist: verify that each final claim in the note points to either a strict input, generated table, generated figure, or explicit scope/policy decision in the audit trail.
