# Step 11 Audit: Other Corrections

## Scope

Expanded Section 9 into an AN-style correction-stack ledger for the remaining denominator and nuisance-policy inputs.

## Files updated

- `output/analysis_note/rebuilt_cms_an/sections/09_other_corrections.tex`
- `output/analysis_note/rebuilt_cms_an/tables/small_corrections_table.tex`
- `output/analysis_note/rebuilt_cms_an/tables/prompt_fraction_table.tex`
- `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex`
- `scripts/build_rebuilt_an_tables.py`

## Main changes

- Added Section label `sec:other-corrections`.
- Made explicit that the strict correction stack has 18 ready rows, zero blocked bins, and zero blocked ingredient cells.
- Documented the trigger/luminosity denominator convention in the correction-stack context:
  - \(L=0.00780289~\mathrm{nb}^{-1}\) for \(2<\pt<5~\mathrm{GeV}\),
  - \(L=1.34~\mathrm{nb}^{-1}\) for \(5<\pt<12~\mathrm{GeV}\),
  - prescale unity in all rows,
  - high-\(\pt\) trigger efficiencies 0.002199--0.002223,
  - inverse high-\(\pt\) trigger corrections 449.9--454.8.
- Recorded the EMD pileup denominator term \(f_{\mathrm{EMDPU}}=0.96\), the accepted variation to 0.92, and the corresponding 4.35% cross-section shift.
- Recorded the HYDJET zero-central upper-bound policy:
  - 161/161 accepted chunks processed,
  - 999380 valid GenHI events,
  - correction factor 1.0,
  - raw-yield subtraction 0,
  - max assigned upper bound 5.02% of the raw-yield statistical uncertainty,
  - no extra calculator uncertainty on top of the accepted AN-total systematic override.
- Recorded \(\mathcal{B}(\Dzero\to K\pi)=0.03947\), its 0.76% relative uncertainty, and \(C_{\Dzero+\Dzerobar}=2\).
- Updated the reviewer checklist with a dedicated row for the other-correction inputs.
- Updated `scripts/build_rebuilt_an_tables.py` so the generated small-corrections table uses the promoted EMD, HYDJET, trigger/luminosity, correction-stack, and systematics summaries.
- Also fixed the prompt-fraction table generator to use the promoted strict DLS3D prompt-fraction audit, preserving the Step 10 table when generated tables are rebuilt.

## Source artifacts used

- `output/analysis_note/final_correction_stack_readiness_summary.json`
- `output/analysis_note/final_cross_section_preflight_summary.json`
- `output/analysis_note/final_trigger_lumi_prescale_input_promotion_summary.json`
- `output/analysis_note/final_trigger_lumi_prescale_input_promotion_audit.csv`
- `output/analysis_note/final_emd_pileup_input_promotion_summary.json`
- `output/analysis_note/final_emd_pileup_input_promotion_audit.csv`
- `output/analysis_note/final_hydjet_contamination_promotion_summary.json`
- `output/analysis_note/final_hydjet_contamination_promotion_audit.csv`
- `output/analysis_note/final_hydjet_contamination_note_table.csv`
- `output/analysis_note/final_systematics_input_promotion_summary.json`
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_audit.csv`

## Verification

- Regenerated rebuilt-note tables with `python3 scripts/build_rebuilt_an_tables.py`.
- Recompiled `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex` using the LaTeX compile helper with TeX Live/latexmk.
- Output PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- Final compiled length: 70 pages.
- Log scan found no undefined references, overfull boxes, underfull boxes, LaTeX warnings, LaTeX errors, or package errors.
- Rendered and visually checked the affected pages:
  - `output/analysis_note/rebuilt_cms_an/build/step11_render/section09-21.png`
  - `output/analysis_note/rebuilt_cms_an/build/step11_render/section09-22.png`
  - `output/analysis_note/rebuilt_cms_an/build/step11_render/section09_tail-23.png`
- Visual QA confirmed that the Section 9 prose, small-corrections figure, expanded correction table, and Section 10 transition are readable and not crowded.

## Result

Step 11 is complete.  Section 9 now documents the small denominator and nuisance inputs as promoted correction-stack fields, rather than as loose constants.

## Recommended next step

Step 12 should rebuild Section 10, systematic uncertainties: make the AN-total override policy, component dashboards, HF-threshold response, raw-yield model envelope, MC-efficiency closure envelope, prompt-fraction uncertainty, EMD, and HYDJET treatment explicit in the main text and table.
