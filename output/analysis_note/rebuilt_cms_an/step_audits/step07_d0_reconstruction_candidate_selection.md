# Step 7 audit: D0 reconstruction and candidate selection

Date: 2026-06-30

## Files touched

- `sections/05_d0_reconstruction.tex`
- `sections/07_raw_yields.tex`
- `sections/13_appendix_plan.tex`

## What changed

- Added the main-text label `sec:d0-reconstruction`.
- Expanded Section 5 from a compact placeholder into a fuller object and candidate-selection definition.
- Stated that the reported object is the sum of `D0` and `D0bar`, with no charge-separated cross section extracted.
- Made `DpassCutNominal` the explicit authoritative branch for:
  - final raw-yield mass histograms;
  - DLS3D prompt-fraction inputs;
  - MC efficiency numerator consistency.
- Stated the candidate mass window, `1.70 < m_Kpi < 2.00 GeV`, and linked it to the final RooFit raw-yield extraction.
- Clarified the candidate-entry policy:
  - every selected candidate satisfying topology, trigger, mass-window, and final-bin requirements contributes to the corresponding mass histogram;
  - no additional diagnostic candidate-ranking rule replaces `DpassCutNominal`.
- Defined the reconstruction variables used by the rectangular selection:
  - high-purity daughter tracks with `|eta| < 2.4`, `pT > 1.0 GeV`, and relative `pT` uncertainty below 0.1;
  - `alpha`;
  - `DLS3D = D_svpv / sigma(D_svpv)`;
  - `Dchi2cl` as the secondary-vertex probability;
  - `Delta theta`;
  - daughter-track `pT`.
- Expanded the `DpassCutNominal` table to include the minimum daughter-track threshold for both daughter tracks.
- Made the appendix boundary explicit:
  - cut-quality metrics, selection-ranking tables, and mass-stability panels are validation/provenance checks;
  - alternate diagnostic optimized cuts are not promoted into the final correction chain.
- Added `sec:raw-yields` to Section 7 so Section 5 can cross-reference the final mass-fit extraction.
- Updated the review-checklist row to reflect the expanded Section 5 content and the explicit no-alternate-cut-promotion policy.

## Verification

- First compile attempt caught a LaTeX double-subscript issue in the table header.
- Fixed the header from `p_T_min` style to `min. daughter pT`.
- Recompiled `cmsan_24_063_rebuilt.tex` successfully with the LaTeX compile helper.
- Output PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- Page count: 67 pages.
- Log scan:
  - no LaTeX errors;
  - no undefined references;
  - no overfull/underfull box hits in the scan pattern;
  - only benign `rerunfilecheck` package line was reported.
- Rendered PDF pages 9--14 to:
  - `tmp/pdfs/step07_section5-09.png`
  - `tmp/pdfs/step07_section5-10.png`
  - `tmp/pdfs/step07_section5-11.png`
  - `tmp/pdfs/step07_section5-12.png`
  - `tmp/pdfs/step07_section5-13.png`
  - `tmp/pdfs/step07_section5-14.png`
- Visual check:
  - Section 5 start under the normalization figure is clean;
  - the expanded text is readable;
  - the `DpassCutNominal` table is legible and aligned;
  - final-binning figure/table placement is clean;
  - Section 6 and Section 7 transitions are visually acceptable.

## Next recommended step

Step 8 should expand Section 6, `Signal MC and Efficiency Corrections`, into a more complete official-MC and efficiency section: Twiki 2024 sample identity, pThat categories, prompt/nonprompt handling, event-efficiency and D0-efficiency definitions, pThat stitching/reweighting, closure/systematic policy, and the boundary between official MC nominal inputs and private/capped diagnostic samples.
