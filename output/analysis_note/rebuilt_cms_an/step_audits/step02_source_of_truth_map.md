# Step 2 source-of-truth and artifact map

Date: 2026-06-30

Scope: numerical inputs, tables, and figures used by the rebuilt main analysis
note at `output/analysis_note/rebuilt_cms_an/`.

This step does not edit TeX or regenerate the PDF.  It records which local
artifacts own the central numbers and which artifacts are diagnostic, appendix,
or legacy supporting material.

## Executive decision

The rebuilt AN should treat the following files as the top-level numerical
source hierarchy:

1. Final result table:
   `output/analysis_note/final_cross_sections.csv`
2. Strict correction stack:
   `output/analysis_note/final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv`
3. Main table generator:
   `scripts/build_rebuilt_an_tables.py`
4. Main paper-style figure generator:
   `scripts/make_final_an_paper_plots.py`

The correction-stack CSV is the most important reproducibility file.  It
contains the per-bin correction factors and the per-row source and SHA256 fields
for raw yields, luminosity, trigger, event efficiency, D0 efficiency, prompt
fraction, EMD, and other systematic inputs.  The cross-section CSV is the final
consumer of those inputs.

## Central physics-input map

| Input class | Nominal source artifact | Supporting source artifacts | AN role | Status |
|---|---|---|---|---|
| Final cross sections | `output/analysis_note/final_cross_sections.csv` | `output/analysis_note/final_cross_section_preflight_twiki_primary_dls3d_prompt_fraction_summary.json`; `output/analysis_note/final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv` | Owns the 18 final values, statistical uncertainties, systematic uncertainties, correction factors, and denominators. | Nominal |
| Correction stack | `output/analysis_note/final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv` | Per-row source and SHA256 columns in the same file | Strict input ledger used to connect all correction factors to upstream artifacts. | Nominal |
| Data certification | `output/analysis_note/final_run_period_certification_json_summary.csv` | Certification JSONs and hashes recorded in that CSV | Defines Good-ZDC run/LS coverage and certification boundary. | Nominal |
| Luminosity and trigger normalization | `output/analysis_note/final_trigger_lumi_prescale_input_promotion_audit.csv` | Source CSV and hash columns inside the audit file | Provides luminosity, prescale, trigger efficiency, and trigger uncertainty fields used in the normalization. | Nominal |
| Raw yields | `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv` | `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_variations.csv`; raw-yield promotion JSON; raw-yield fit evidence summaries and plots | Owns central mass-fit yields, statistical errors, model envelopes, and fit-quality fields. | Nominal |
| Prompt fractions | `output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_results.csv` | `output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_summary.json`; `output/analysis_note/twiki_primary_dls3d_an_style_validation.csv`; DLS3D overlay histograms | Owns prompt-fraction values and uncertainty policy.  Merged AN-style validation is supporting evidence, not a replacement for strict-bin inputs. | Nominal plus validation |
| Official MC efficiencies | `output/analysis_note/final_mc_efficiency_systematic_sidecar.csv` | `output/analysis_note/final_mc_efficiency_systematic_sidecar_summary.json`; `master_agent/real_cern_derivation_run_2026-06-15/derived_datasets/twiki_2024_mc_efficiency/twiki_2024_mc_efficiency_prompt_final_bins_full_hf_gap_20260623.csv` | Owns event and D0 efficiency values, closure checks, and promoted systematic treatment from official 2024 MC. | Nominal |
| HF-threshold propagation | `output/analysis_note/final_hf_threshold_systematic_scan.csv` | Cross-section CSV for nominal references | Owns propagated threshold-scan response and selection systematic evidence. | Nominal systematic |
| Systematic matrix | `output/analysis_note/final_systematics_validation_component_matrix.csv` | `output/analysis_note/final_systematics_validation_note_table.csv`; `output/analysis_note/final_systematics_validation_summary.json`; raw-yield, MC, prompt, HF, trigger, EMD, and HYDJET inputs | Owns the final uncertainty component table and quadrature fractions used by the AN. | Nominal |
| EMD pileup | `output/analysis_note/final_emd_pileup_input_promotion_audit.csv` | Source and hash columns in that file | Owns the EMD pileup multiplier and uncertainty policy. | Nominal |
| HYDJET contamination | `output/analysis_note/final_hydjet_contamination_promotion_audit.csv` | HYDJET campaign summaries recorded in the audit file | Owns the hadronic contamination upper-bound nuisance.  No central subtraction is applied. | Nominal systematic |
| Reflected topology ratios | `output/analysis_note/final_symmetry_ratio_diagnostic.csv` | Final cross-section CSV | Used as a diagnostic reflected-topology comparison. | Diagnostic |
| Theory comparison | `output/analysis_note/final_theory_comparison_slots.csv` | Theory slot metadata and final cross-section CSV | Diagnostic only, unless a later pass supplies full final theory inputs. | Diagnostic |

## Main-body table map

The main generated table owner is `scripts/build_rebuilt_an_tables.py`.

| Table in rebuilt AN | Local table file | Upstream source(s) | Role | Caveat |
|---|---|---|---|---|
| Readiness summary | `output/analysis_note/rebuilt_cms_an/tables/readiness_table.tex` | Several promotion/audit summaries listed in `scripts/build_rebuilt_an_tables.py` | Section 2 readiness snapshot | Regenerate after late promotion or manifest changes. |
| Certification table | `output/analysis_note/rebuilt_cms_an/tables/certification_table.tex` | `output/analysis_note/final_run_period_certification_json_summary.csv` | Data certification summary | Nominal. |
| Binning table | `output/analysis_note/rebuilt_cms_an/tables/binning_table.tex` | `output/analysis_note/final_cross_sections.csv` | Final 18-bin phase-space definition | Nominal. |
| Event selection table | `output/analysis_note/rebuilt_cms_an/tables/event_selection_table.tex` | Generated from analysis conventions in `scripts/build_rebuilt_an_tables.py` | Compact selection branch summary | Text-driven table, not an independent numerical source. |
| Normalization table | `output/analysis_note/rebuilt_cms_an/tables/normalization_table.tex` | `output/analysis_note/final_trigger_lumi_prescale_input_promotion_audit.csv` | Luminosity, trigger, and prescale fields | Nominal. |
| Raw-yield table | `output/analysis_note/rebuilt_cms_an/tables/raw_yield_table.tex` | `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv`; raw-yield promotion summary | Central mass-fit yields and model envelope | Nominal, but raw-yield policy discussion should still point readers to Appendix G. |
| Prompt-fraction table | `output/analysis_note/rebuilt_cms_an/tables/prompt_fraction_table.tex` | `output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_results.csv`; strict prompt promotion summary | Final prompt fractions and uncertainties | Nominal. |
| AN-style DLS3D validation table | `output/analysis_note/rebuilt_cms_an/tables/an_style_dls3d_validation_table.tex` | `output/analysis_note/twiki_primary_dls3d_an_style_validation.csv`; `output/analysis_note/twiki_primary_dls3d_an_style_validation_summary.json` | Sparse-bin validation and merged-bin support | Needs integration into `scripts/build_rebuilt_an_tables.py` or explicit manual-sync note. |
| Small corrections table | `output/analysis_note/rebuilt_cms_an/tables/small_corrections_table.tex` | EMD, HYDJET, and trigger/lumi promotion audits | Branching, EMD, HYDJET, and related correction policies | Nominal. |
| Systematics table | `output/analysis_note/rebuilt_cms_an/tables/systematics_table.tex` | `output/analysis_note/final_systematics_validation_note_table.csv`; `output/analysis_note/final_systematics_validation_component_matrix.csv` | Final uncertainty policy and component mapping | Nominal. |
| Cross-section table | `output/analysis_note/rebuilt_cms_an/tables/cross_section_table.tex` | `output/analysis_note/final_cross_sections.csv` | Final measurement table | Nominal. |

## Main-body figure map

The main generated figure owner is `scripts/make_final_an_paper_plots.py`.

| Main-body figure | Generated artifact family | Upstream source(s) | Role | Status |
|---|---|---|---|---|
| Topology schematic | `plots/final_an_paper/figure_00_topology_schematic.*` | Script-generated schematic | Defines Good-ZDC and No-Gap topology convention visually. | Illustrative |
| Analysis-chain flow | `plots/final_an_paper/figure_01_measurement_flow.*` | `output/analysis_note/final_cross_sections.csv` for bin count; script-defined flow text | Shows the measurement chain. | Illustrative plus central bin count |
| Certification JSON coverage | `plots/final_an_paper/figure_02_run_certification_coverage.*` | `output/analysis_note/final_run_period_certification_json_summary.csv` | Shows data coverage/certification. | Nominal support |
| Normalization summary | `plots/final_an_paper/figure_12_normalization_summary.*` | `output/analysis_note/final_cross_sections.csv`; trigger/lumi fields | Summarizes normalization inputs. | Nominal support |
| Final binning map | `plots/final_an_paper/figure_04_final_binning_map.*` | `output/analysis_note/final_cross_sections.csv` | Shows pT, y, and topology bin coverage. | Nominal support |
| Correction-factor maps | `plots/final_an_paper/figure_03_correction_factor_maps.*` | `output/analysis_note/final_cross_sections.csv` | Shows correction factors entering cross sections. | Nominal support |
| MC-efficiency closure | `plots/final_an_paper/figure_09_mc_efficiency_closure.*` | `output/analysis_note/final_mc_efficiency_systematic_sidecar.csv` | Shows official-MC efficiency closure/systematic treatment. | Nominal systematic support |
| Mass-fit examples | `plots/final_an_paper/figure_09_mass_fit_examples.*` | Raw-yield rows from `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv`; example PNGs from `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots` | Shows representative D0 mass fits. | Resolved by `step02a_mass_fit_source_cleanup.md` |
| Raw-yield summary | `plots/final_an_paper/figure_04_raw_yield_summary.*` | `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv` | Shows central raw-yield scale and uncertainty. | Nominal |
| Raw-yield variations | `plots/final_an_paper/figure_05_raw_yield_variations.*` | `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_variations.csv` | Shows mass-fit model envelope behavior. | Nominal systematic support |
| Prompt-fraction validation and propagation | `plots/final_an_paper/figure_06_prompt_fraction_summary.*` | `output/analysis_note/final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv`; `output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_results.csv`; `output/analysis_note/twiki_primary_dls3d_an_style_validation.csv` | Shows final prompt-fraction propagation and validation. | Nominal plus validation |
| DLS3D prompt-fraction fit examples | `plots/final_an_paper/figure_11_dls3d_fit_examples.*` | `output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_overlay_histograms.csv`; `output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_results.csv` | Shows representative DLS3D fits. | Validation support |
| Small-correction policies | `plots/final_an_paper/figure_12_small_corrections_policy.*` | `output/analysis_note/final_emd_pileup_input_promotion_audit.csv`; `output/analysis_note/final_hydjet_contamination_promotion_audit.csv`; `output/analysis_note/final_trigger_lumi_prescale_input_promotion_audit.csv` | Shows treatment of EMD, HYDJET, and trigger/lumi inputs. | Nominal support |
| Systematics breakdown | `plots/final_an_paper/figure_07_systematics_breakdown.*` | `output/analysis_note/final_cross_sections.csv`; `output/analysis_note/final_systematics_validation_component_matrix.csv` | Shows uncertainty composition. | Nominal |
| HF-threshold response | `plots/final_an_paper/figure_08_hf_threshold_response.*` | `output/analysis_note/final_hf_threshold_systematic_scan.csv`; `output/analysis_note/final_cross_sections.csv` | Shows propagated HF threshold response. | Nominal systematic support |
| Final corrected cross sections | `plots/final_an_paper/figure_02_final_cross_sections.*` | `output/analysis_note/final_cross_sections.csv` | Main final result plot. | Nominal |
| Reflected-topology diagnostic ratio | `plots/final_an_paper/figure_11_reflected_topology_ratios.*` | `output/analysis_note/final_symmetry_ratio_diagnostic.csv` | Diagnostic topology-consistency ratio. | Diagnostic |
| Diagnostic data/theory comparison | `plots/final_an_paper/figure_10_theory_ratio_diagnostic.*` | `output/analysis_note/final_theory_comparison_slots.csv`; final cross-section CSV | Theory-facing diagnostic. | Diagnostic |

## Appendix and provenance figure map

The appendices contain many supporting figures.  The following are the
highest-value mapped appendix sources from this pass.

| Appendix family | Figure artifact(s) | Generator | Upstream source(s) | Role |
|---|---|---|---|---|
| Trigger denominator sidecar | `plots/figure_005/figure005_highpt_trigger_sidecar_provenance.png`; `plots/figure_005/figure005_highpt_trigger_correction_matrix.png` | `scripts/build_fig005_trigger_denominator_an_figures.py` | `master_agent/real_cern_derivation_run_2026-06-15/derived_datasets/trigger_denominator_sidecar/crab_20260623_mit/merged_aggregated_20260624_final_condor/trigger_denominator_sidecar_source_summary.csv`; leading-track-bin and trigger-path sidecars; high-pT correction scaffold | Trigger provenance and correction visual support. |
| Official MC event efficiency | `plots/figure_020/figure020_022_official_event_efficiency_stage_matrix.png`; `plots/figure_020/figure020_022_official_event_efficiency_projections.png` | `scripts/build_fig020_022_official_event_efficiency_appendix.py` | `master_agent/real_cern_derivation_run_2026-06-15/derived_datasets/twiki_2024_mc_efficiency/twiki_2024_mc_efficiency_prompt_final_bins_full_hf_gap_20260623.csv` | Functional replacement for original-style event-efficiency evidence. |
| Raw-yield evidence dashboard | Raw-yield appendix panels under the Twiki-primary raw-yield evidence directories | `scripts/build_twiki_primary_raw_yield_an_evidence.py` and raw-yield fit plotting scripts | Raw-yield frozen-policy CSV, systematic-variation CSV, fit evidence summaries, and fit plot directory | Appendix support for Section 7 policy. |
| D0 selection and mass stability | `plots/figure_023_031/...` families | Existing D0 selection appendix scripts in the repository | Limited D0 skim and validation sidecars | Appendix support for D0 selection choices.  Still not a strict one-for-one recreation of every original AN distribution. |
| DLS3D validation | DLS3D fit overlays and AN-style validation outputs | DLS3D prompt-fraction scripts in the repository | DLS3D overlay histogram CSV, prompt-fraction results CSV, AN-style validation CSV | Appendix support for Section 8 policy. |

## Stale, duplicate, or attention-needed artifacts

1. Resolved follow-up: `scripts/make_final_an_paper_plots.py` now builds the
   main-body mass-fit-example figure from PNG examples under
   `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots`.
   The source cleanup is recorded in
   `output/analysis_note/rebuilt_cms_an/step_audits/step02a_mass_fit_source_cleanup.md`.

2. `output/analysis_note/rebuilt_cms_an/tables/an_style_dls3d_validation_table.tex`
   is used by the note but is not generated by `scripts/build_rebuilt_an_tables.py`.
   It should either be integrated into the table builder or documented as a
   manual synced table derived from
   `output/analysis_note/twiki_primary_dls3d_an_style_validation.csv`.

3. Some appendix figures are functionally mapped in
   `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex`, but not
   every appendix panel has a generator/source row in this Step 2 map.  A later
   appendix-coverage pass should finish the one-for-one appendix manifest.

4. Any freeze manifest generated before the latest editorial and Step 1/Step 2
   files will be stale for document-level hashes.  Refreshing final manifests
   belongs near the end of the rebuild, after the content stops moving.

## Diagnostic-only inputs

The following inputs should not be cited as nominal correction inputs unless a
later scope decision explicitly promotes them:

- `output/analysis_note/final_theory_comparison_slots.csv`: diagnostic theory
  comparison slots only.
- `output/analysis_note/final_symmetry_ratio_diagnostic.csv`: diagnostic
  reflected-topology ratio only.
- Original-style replacement/coverage documents that compare the rebuilt note
  to the old AN: useful for review, but not calculation inputs.
- D0 cut-ranking and optimization studies: validation of the nominal selection,
  not alternate final selections.

## Source-map conclusion

The central cross-section equation is now traceable to an upstream file for
each required input:

- raw yield: Twiki-primary raw-yield frozen-policy CSV;
- luminosity, prescale, and trigger: trigger/lumi promotion audit;
- efficiencies: official-2024-MC efficiency sidecar and strict correction CSV;
- prompt fraction: Twiki-primary DLS3D prompt-fraction result and promotion
  files;
- EMD, HYDJET, and other small corrections: promotion audit files;
- total systematic uncertainty: final systematic validation component and note
  tables;
- final result: final cross-section CSV.

The next best single step is a source-consistency cleanup before more prose
growth: update the main mass-fit example figure source to use the current
Twiki-primary raw-yield evidence package, or record in the figure caption why
the old example-image directory is still being used.
