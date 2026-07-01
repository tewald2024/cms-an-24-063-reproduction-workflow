# Step 2a mass-fit source cleanup

Date: 2026-06-30

Scope: follow-up to the Step 2 source-of-truth map.

## Purpose

The Step 2 source map found that the main-body representative raw-yield
mass-fit figure used final Twiki-primary raw-yield numbers, but its example
images were still read from the older reduced-skim RooFit plot directory.

This cleanup aligns the example images with the current nominal Twiki-primary
frozen-policy raw-yield package.

## Change

Updated `scripts/make_final_an_paper_plots.py`:

- old example image directory:
  `output/analysis_note/raw_yield_roofit_workspace_twiki_reduced_skim_final_policy/plots`
- new example image directory:
  `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots`
- old suffix:
  `.mass_fit.png`
- new suffix:
  `.frozen_policy_nominal.png`

The selected example bins are unchanged:

- `gammaN_pt2_5_yneg1_pos1`
- `gammaN_pt8_12_yneg1_0`
- `Ngamma_pt5_8_y0_pos1`
- `Ngamma_pt8_12_ypos1_pos2`

The fallback logic now scans the Twiki-primary `*.frozen_policy_nominal.png`
panel list instead of the legacy `*.mass_fit.png` list.

## Regenerated artifacts

- `plots/final_an_paper/figure_09_mass_fit_examples.pdf`
- `plots/final_an_paper/figure_09_mass_fit_examples.png`
- `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`

## Verification

- Ran `python3 scripts/make_final_an_paper_plots.py`.
- Rebuilt the AN PDF with the LaTeX compile wrapper using TeX Live.
- Output PDF still has 65 pages.
- Targeted log scan found no real `Warning`, `Undefined`, `Overfull`,
  `Underfull`, `Rerun`, or error diagnostics.  The only matched line was the
  package-identification line for `rerunfilecheck`.
- Confirmed `scripts/make_final_an_paper_plots.py` no longer references the old
  reduced-skim mass-fit plot directory.
- Rendered physical PDF page 12, printed page 10, and visually checked the
  raw-yield page.  The figure is legible, the caption is correctly placed, and
  the following paragraph has acceptable spacing.

## Result

The main-body mass-fit example figure is now source-consistent with the final
Twiki-primary frozen raw-yield policy and with the Appendix G full mass-fit
panels.

## Next recommended step

Continue with the next planned rebuild step: harden the title, abstract, and
status box so the first page reads like a polished CMS internal AN rather than
a progress report.
