# Rebuilt CMS AN-24-063 Freeze Manifest

Generated: `2026-06-30T21:09:03+00:00`

## Freeze Summary

- Final PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- Main TeX: `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex`
- Total tracked files: 261
- Missing files: 0
- Current compile status: passed; latest PDF and log present

## Rebuild Commands

Run the first two and final commands from the repository root.  Run the LaTeX helper from the Codex LaTeX plugin directory as shown:

```bash
python3 scripts/make_final_an_paper_plots.py
python3 scripts/build_rebuilt_an_tables.py
cd /Users/thomasewald/.codex/plugins/cache/openai-bundled/latex/0.2.4
python3 scripts/compile_latex.py "/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis/output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex" --compiler texlive --output-directory "/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis/output/analysis_note/rebuilt_cms_an/build"
cd "/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis"
python3 scripts/build_rebuilt_an_freeze_manifest.py
```

The LaTeX compile command uses the Codex LaTeX plugin helper because the helper script is not part of this repository.

## Categories

- `build_output`: 2 files, 0 missing
- `figure_preview`: 22 files, 0 missing
- `generated_table_tex`: 27 files, 0 missing
- `handoff_doc`: 2 files, 0 missing
- `latex_source`: 14 files, 0 missing
- `note_graphic`: 91 files, 0 missing
- `source_script`: 13 files, 0 missing
- `step_audit`: 32 files, 0 missing
- `strict_input`: 58 files, 0 missing

## File Inventory

### build_output

- `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.log` - ok; 87382 bytes; role: latest compiled note output
- `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf` - ok; 10368332 bytes; role: latest compiled note output

### figure_preview

- `plots/final_an_paper/figure_00_topology_schematic.png` - ok; 87762 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_01_measurement_flow.png` - ok; 82576 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_02_final_cross_sections.png` - ok; 87944 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_02_run_certification_coverage.png` - ok; 75823 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_03_correction_factor_maps.png` - ok; 170834 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_04_final_binning_map.png` - ok; 61405 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_04_raw_yield_summary.png` - ok; 81540 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_05_raw_yield_variations.png` - ok; 93196 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_06_prompt_fraction_summary.png` - ok; 126316 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_07_systematics_breakdown.png` - ok; 140578 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_08_hf_threshold_response.png` - ok; 112201 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_09_mass_fit_examples.png` - ok; 266187 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_09_mc_efficiency_closure.png` - ok; 127637 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_10_theory_ratio_diagnostic.png` - ok; 89448 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_11_dls3d_fit_examples.png` - ok; 203546 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_11_reflected_topology_ratios.png` - ok; 66028 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_12_normalization_summary.png` - ok; 69856 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_12_small_corrections_policy.png` - ok; 73966 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_13_prompt_fraction_stress_test.png` - ok; 152067 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_14_prompt_uncertainty_accounting.png` - ok; 133015 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_15_trigger_lumi_algebra_closure.png` - ok; 138706 bytes; role: PNG companion for note PDF figure
- `plots/final_an_paper/figure_16_systematics_correlation_matrix.png` - ok; 155843 bytes; role: PNG companion for note PDF figure

### generated_table_tex

- `output/analysis_note/rebuilt_cms_an/tables/an_style_dls3d_validation_table.tex` - ok; 868 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/binning_table.tex` - ok; 243 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/certification_table.tex` - ok; 286 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/cross_section_calculation_table.tex` - ok; 1488 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/cross_section_table.tex` - ok; 3233 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/event_selection_table.tex` - ok; 404 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/inclusive_equivalent_cross_section_table.tex` - ok; 2526 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/normalization_table.tex` - ok; 277 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/prompt_fraction_low_bin_explanation_table.tex` - ok; 1582 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/prompt_fraction_stress_test_table.tex` - ok; 3204 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/prompt_fraction_table.tex` - ok; 1959 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/prompt_uncertainty_accounting_table.tex` - ok; 4542 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/prompt_uncertainty_boundary_table.tex` - ok; 2609 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/raw_yield_edge_audit_table.tex` - ok; 1243 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/raw_yield_qa_table.tex` - ok; 3071 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/raw_yield_table.tex` - ok; 1666 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/readiness_table.tex` - ok; 643 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/results_summary_table.tex` - ok; 1555 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/small_corrections_table.tex` - ok; 1614 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/source_an_delta_table.tex` - ok; 4008 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/source_an_prompt_convention_comparison_table.tex` - ok; 4336 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/systematics_correlation_model_table.tex` - ok; 1839 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/systematics_covariance_summary_table.tex` - ok; 721 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/systematics_policy_table.tex` - ok; 1855 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/systematics_reconciliation_table.tex` - ok; 2810 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/systematics_table.tex` - ok; 355 bytes; role: generated table included by note
- `output/analysis_note/rebuilt_cms_an/tables/trigger_lumi_algebra_table.tex` - ok; 2718 bytes; role: generated table included by note

### handoff_doc

- `output/analysis_note/rebuilt_cms_an/professor_handoff_packet.md` - ok; 3619 bytes; role: professor or reviewer handoff document
- `output/analysis_note/rebuilt_cms_an/reviewer_signoff_packet.md` - ok; 6339 bytes; role: professor or reviewer handoff document

### latex_source

- `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex` - ok; 5531 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/01_introduction.tex` - ok; 3702 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/02_analysis_overview.tex` - ok; 7433 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/03_data_certification.tex` - ok; 3342 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/04_event_selection.tex` - ok; 7875 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/05_d0_reconstruction.tex` - ok; 4316 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/06_mc_efficiency.tex` - ok; 6998 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/07_raw_yields.tex` - ok; 6305 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/08_prompt_fraction.tex` - ok; 7676 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/09_other_corrections.tex` - ok; 2984 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/10_systematics.tex` - ok; 8390 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/11_cross_section.tex` - ok; 4012 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/12_results.tex` - ok; 4301 bytes; role: main note TeX source
- `output/analysis_note/rebuilt_cms_an/sections/13_appendix_plan.tex` - ok; 38617 bytes; role: main note TeX source

### note_graphic

- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt2_5_yneg1_pos1.frozen_policy_nominal.png` - ok; 28182 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt5_8_y0_pos1.frozen_policy_nominal.png` - ok; 27601 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt5_8_yneg1_0.frozen_policy_nominal.png` - ok; 29009 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt5_8_yneg2_neg1.frozen_policy_nominal.png` - ok; 27320 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt5_8_ypos1_pos2.frozen_policy_nominal.png` - ok; 29488 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt8_12_y0_pos1.frozen_policy_nominal.png` - ok; 28772 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt8_12_yneg1_0.frozen_policy_nominal.png` - ok; 27309 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt8_12_yneg2_neg1.frozen_policy_nominal.png` - ok; 26348 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/Ngamma_pt8_12_ypos1_pos2.frozen_policy_nominal.png` - ok; 28131 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt2_5_yneg1_pos1.frozen_policy_nominal.png` - ok; 27908 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt5_8_y0_pos1.frozen_policy_nominal.png` - ok; 29037 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt5_8_yneg1_0.frozen_policy_nominal.png` - ok; 27864 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt5_8_yneg2_neg1.frozen_policy_nominal.png` - ok; 29224 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt5_8_ypos1_pos2.frozen_policy_nominal.png` - ok; 29012 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt8_12_y0_pos1.frozen_policy_nominal.png` - ok; 27050 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt8_12_yneg1_0.frozen_policy_nominal.png` - ok; 28641 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt8_12_yneg2_neg1.frozen_policy_nominal.png` - ok; 28001 bytes; role: graphic directly included by note
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/plots/gammaN_pt8_12_ypos1_pos2.frozen_policy_nominal.png` - ok; 26866 bytes; role: graphic directly included by note
- `plots/d0_peak_plots/d0_peak_data_mc_nominal_overlay.png` - ok; 32895 bytes; role: graphic directly included by note
- `plots/d0_peak_plots/d0_peak_data_nominal_analysis_bins.png` - ok; 77245 bytes; role: graphic directly included by note
- `plots/d0_peak_plots/d0_peak_data_nominal_inclusive.png` - ok; 26130 bytes; role: graphic directly included by note
- `plots/d0_peak_plots/d0_peak_upc_highpt_combined.png` - ok; 150659 bytes; role: graphic directly included by note
- `plots/data_plot_001/data_plot_001_inclusive_d0_mass.png` - ok; 24975 bytes; role: graphic directly included by note
- `plots/figure_001/figure_001_direct_photoproduction_process_id.png` - ok; 24018 bytes; role: graphic directly included by note
- `plots/figure_002/figure_002_resolved_photoproduction.png` - ok; 24439 bytes; role: graphic directly included by note
- `plots/figure_005/figure005_highpt_trigger_correction_matrix.png` - ok; 238800 bytes; role: graphic directly included by note
- `plots/figure_005/figure005_highpt_trigger_sidecar_provenance.png` - ok; 267506 bytes; role: graphic directly included by note
- `plots/figure_006/figure_006_zdc_offline_energy_sums.png` - ok; 23891 bytes; role: graphic directly included by note
- `plots/figure_007/figure_007_emptybx_zdc_noise.png` - ok; 42983 bytes; role: graphic directly included by note
- `plots/figure_008/figure_008_gap_pass_fail_event_shape.png` - ok; 38257 bytes; role: graphic directly included by note
- `plots/figure_009/figure_009_emptybx_hf_emax_noise.png` - ok; 27851 bytes; role: graphic directly included by note
- `plots/figure_011_012/final_hf_threshold_systematic_dashboard.png` - ok; 247350 bytes; role: graphic directly included by note
- `plots/figure_011_012/hf_threshold_fixed_correction_propagation_dashboard.png` - ok; 255526 bytes; role: graphic directly included by note
- `plots/figure_011_012/hf_threshold_scan_coverage_dashboard.png` - ok; 267446 bytes; role: graphic directly included by note
- `plots/figure_017_018/figure017_018_d0_skim_ntrack_sidecar_dashboard.png` - ok; 195564 bytes; role: graphic directly included by note
- `plots/figure_017_018/figure_017_018_reforest_track_diagnostic_rescue_exact39.png` - ok; 139487 bytes; role: graphic directly included by note
- `plots/figure_017_018/figure_017_018_reforest_track_diagnostic_rescue_exact55.png` - ok; 137322 bytes; role: graphic directly included by note
- `plots/figure_020/figure020_022_official_event_efficiency_projections.png` - ok; 189234 bytes; role: graphic directly included by note
- `plots/figure_020/figure020_022_official_event_efficiency_stage_matrix.png` - ok; 232725 bytes; role: graphic directly included by note
- `plots/figure_020/final_mc_efficiency_systematic_sidecar_dashboard.png` - ok; 263625 bytes; role: graphic directly included by note
- `plots/figure_020/local_pthat0_d0_reco_efficiency_diagnostic.png` - ok; 113614 bytes; role: graphic directly included by note
- `plots/figure_020/local_pthat0_event_efficiency_diagnostic.png` - ok; 102953 bytes; role: graphic directly included by note
- `plots/figure_020/local_pthat0_final_stack_efficiency_proxy_map.png` - ok; 154783 bytes; role: graphic directly included by note
- `plots/figure_023_031/figure023_031_d0_cut_quality_metrics.png` - ok; 66776 bytes; role: graphic directly included by note
- `plots/figure_023_031/figure023_031_d0_cut_robust_mass_panels.png` - ok; 153432 bytes; role: graphic directly included by note
- `plots/figure_023_031/figure023_031_d0_cut_score_mass_panels.png` - ok; 160241 bytes; role: graphic directly included by note
- `plots/figure_023_031/figure023_031_d0_selection_quality_ranking.png` - ok; 47366 bytes; role: graphic directly included by note
- `plots/figure_032_036/twiki_primary_raw_yield_envelope_matrix.png` - ok; 186255 bytes; role: graphic directly included by note
- `plots/figure_032_036/twiki_primary_raw_yield_fit_evidence_dashboard.png` - ok; 325872 bytes; role: graphic directly included by note
- `plots/figure_037_043/local_pthat0_d0_pt_y_reweighting_diagnostic.png` - ok; 123254 bytes; role: graphic directly included by note
- `plots/figure_037_043/local_pthat0_track_multiplicity_reweighting_diagnostic.png` - ok; 240024 bytes; role: graphic directly included by note
- `plots/figure_050_052/final_dls3d_prompt_fraction_fit_dashboard.png` - ok; 67385 bytes; role: graphic directly included by note
- `plots/figure_050_052/final_dls3d_prompt_fraction_validation_dashboard.png` - ok; 116924 bytes; role: graphic directly included by note
- `plots/figure_050_052/local_pthat0_dca_template_readiness_dashboard.png` - ok; 177392 bytes; role: graphic directly included by note
- `plots/figure_050_052/local_pthat0_prompt_fraction_diagnostic.png` - ok; 113489 bytes; role: graphic directly included by note
- `plots/figure_050_052/twiki_primary_dls3d_prompt_fraction_fit_dashboard.png` - ok; 68454 bytes; role: graphic directly included by note
- `plots/figure_053_055/final_systematics_validation_component_heatmap.png` - ok; 155621 bytes; role: graphic directly included by note
- `plots/figure_053_055/final_systematics_validation_dashboard.png` - ok; 267949 bytes; role: graphic directly included by note
- `plots/figure_053_055/final_systematics_validation_totals.png` - ok; 128723 bytes; role: graphic directly included by note
- `plots/figure_053_055/paper_systematic_uncertainty_targets_dashboard.png` - ok; 249452 bytes; role: graphic directly included by note
- `plots/figure_058_064/final_theory_comparison_data_ready_dashboard.png` - ok; 214313 bytes; role: graphic directly included by note
- `plots/figure_058_064/final_theory_comparison_ratio_slots.png` - ok; 129367 bytes; role: graphic directly included by note
- `plots/figure_058_064/theory_emd_no_breakup_source_fig63_dashboard.png` - ok; 131727 bytes; role: graphic directly included by note
- `plots/figure_058_064/theory_prediction_digitized_fig64_dashboard.png` - ok; 224039 bytes; role: graphic directly included by note
- `plots/figure_067_069/signal_mc_manifest_decision_dashboard.png` - ok; 241543 bytes; role: graphic directly included by note
- `plots/figure_067_069/twiki_2024_official_mc_manifest_dashboard.png` - ok; 125464 bytes; role: graphic directly included by note
- `plots/figure_070_072/figure070_072_reforest_zdc_l1_seed_event_values_dashboard.png` - ok; 240482 bytes; role: graphic directly included by note
- `plots/figure_070_072/zdc_cut_lumi_stability_dashboard.png` - ok; 296236 bytes; role: graphic directly included by note
- `plots/figure_070_072/zdc_unnormalized_spectra_5bins.png` - ok; 219010 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_00_topology_schematic.pdf` - ok; 26698 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_01_measurement_flow.pdf` - ok; 68029 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_02_final_cross_sections.pdf` - ok; 103378 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_02_run_certification_coverage.pdf` - ok; 75008 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_03_correction_factor_maps.pdf` - ok; 98887 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_04_final_binning_map.pdf` - ok; 65734 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_04_raw_yield_summary.pdf` - ok; 61721 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_05_raw_yield_variations.pdf` - ok; 66751 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_06_prompt_fraction_summary.pdf` - ok; 92893 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_07_systematics_breakdown.pdf` - ok; 40810 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_08_hf_threshold_response.pdf` - ok; 46221 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_09_mass_fit_examples.pdf` - ok; 379196 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_09_mc_efficiency_closure.pdf` - ok; 66389 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_10_theory_ratio_diagnostic.pdf` - ok; 67523 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_11_dls3d_fit_examples.pdf` - ok; 173940 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_11_reflected_topology_ratios.pdf` - ok; 70168 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_12_normalization_summary.pdf` - ok; 43909 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_12_small_corrections_policy.pdf` - ok; 63358 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_13_prompt_fraction_stress_test.pdf` - ok; 94856 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_14_prompt_uncertainty_accounting.pdf` - ok; 78313 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_15_trigger_lumi_algebra_closure.pdf` - ok; 101749 bytes; role: graphic directly included by note
- `plots/final_an_paper/figure_16_systematics_correlation_matrix.pdf` - ok; 84691 bytes; role: graphic directly included by note

### source_script

- `scripts/build_final_mc_efficiency_systematic_sidecar.py` - ok; 25667 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/build_rebuilt_an_freeze_manifest.py` - ok; 15580 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/build_rebuilt_an_tables.py` - ok; 114580 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/build_twiki_primary_dls3d_prompt_fraction_fit.py` - ok; 5694 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/compute_final_cross_sections.py` - ok; 20585 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/make_final_an_paper_plots.py` - ok; 54111 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/promote_emd_pileup_to_final_inputs.py` - ok; 14594 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/promote_hf_threshold_systematic.py` - ok; 24728 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/promote_hydjet_contamination_upper_bound.py` - ok; 10990 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/promote_systematics_to_final_inputs.py` - ok; 16995 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/promote_twiki_primary_dls3d_prompt_fractions_to_scenario.py` - ok; 12568 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/promote_twiki_primary_raw_yields_to_final_inputs.py` - ok; 22654 bytes; role: script required to rebuild tables, figures, or central inputs
- `scripts/run_twiki_primary_raw_yield_systematic_envelope.py` - ok; 37335 bytes; role: script required to rebuild tables, figures, or central inputs

### step_audit

- `output/analysis_note/rebuilt_cms_an/step_audits/step01_current_state_inventory.md` - ok; 12747 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step02_source_of_truth_map.md` - ok; 18230 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step02a_mass_fit_source_cleanup.md` - ok; 2386 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step03_front_matter_hardening.md` - ok; 2778 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step04_section2_roadmap_rewrite.md` - ok; 2851 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step05_data_certification_luminosity.md` - ok; 3367 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step06_trigger_zdc_hf_selection.md` - ok; 3442 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step07_d0_reconstruction_candidate_selection.md` - ok; 3466 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step08_signal_mc_efficiency.md` - ok; 3050 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step09_raw_yield_extraction.md` - ok; 3481 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step10_prompt_fraction_dls3d.md` - ok; 4101 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step11_other_corrections.md` - ok; 4388 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step12_systematic_uncertainties.md` - ok; 4803 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step13_cross_section_calculation.md` - ok; 3524 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step14_final_results_diagnostics.md` - ok; 3307 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step15_appendix_reviewer_closure.md` - ok; 3212 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step16_tone_caption_consistency.md` - ok; 3072 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step17_freeze_package_manifest.md` - ok; 2448 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step18_reviewer_readiness_pass.md` - ok; 5303 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step19_stale_blocker_plot_cleanup.md` - ok; 2091 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step20_editorial_signoff_polish.md` - ok; 2994 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step21_pdf_text_visual_review.md` - ok; 2121 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step22_handoff_language_polish.md` - ok; 2181 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step23_professor_facing_wording.md` - ok; 2119 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step24_reported_observable_definition.md` - ok; 2136 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step25_prompt_fraction_stress_test.md` - ok; 2504 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step26_prompt_uncertainty_accounting.md` - ok; 2948 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step27_source_an_delta_bridge.md` - ok; 2579 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step28_trigger_lumi_algebra.md` - ok; 2583 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step29_raw_yield_model_proof.md` - ok; 2551 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step30_systematics_covariance_model.md` - ok; 3345 bytes; role: human-readable rebuild audit trail
- `output/analysis_note/rebuilt_cms_an/step_audits/step31_professor_readiness_pass.md` - ok; 2887 bytes; role: human-readable rebuild audit trail

### strict_input

- `master_agent/real_cern_derivation_run_2026-06-15/derived_datasets/lumi_prescale_promotion/lumi_prescale_official_convention_20260623_summary.json` - ok; 5821 bytes; role: machine-readable input used by tables or figures
- `master_agent/real_cern_derivation_run_2026-06-15/parallel_agents/remote_bril_good_zdc_lumi/remote_bril_good_zdc_lumi_summary.json` - ok; 3683 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv` - ok; 113984 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_correction_stack_readiness_summary.json` - ok; 15250 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_cross_section_preflight_report.csv` - ok; 3679 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_cross_section_preflight_summary.json` - ok; 348 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_cross_section_preflight_twiki_primary_dls3d_prompt_fraction_summary.json` - ok; 411 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_cross_sections.csv` - ok; 5748 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_cross_sections_note_table_summary.json` - ok; 790 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_cross_sections_summary.json` - ok; 875 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_emd_pileup_input_promotion_audit.csv` - ok; 16076 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_emd_pileup_input_promotion_summary.json` - ok; 3309 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_hf_threshold_systematic_audit.csv` - ok; 9871 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_hf_threshold_systematic_scan.csv` - ok; 53547 bytes, 162 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_hf_threshold_systematic_summary.json` - ok; 4164 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_hydjet_contamination_promotion_audit.csv` - ok; 8653 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_hydjet_contamination_promotion_summary.json` - ok; 2561 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_mc_efficiency_systematic_sidecar.csv` - ok; 13373 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_mc_efficiency_systematic_sidecar_summary.json` - ok; 4087 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_raw_yield_input_promotion_twiki_primary_summary.json` - ok; 4084 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_raw_yield_mc_swapped_template_proxy.csv` - ok; 670 bytes, 2 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_run_period_certification_json_summary.csv` - ok; 1156 bytes, 2 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_symmetry_ratio_diagnostic.csv` - ok; 3535 bytes, 9 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_absolute_covariance_matrix.csv` - ok; 6804 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_correlation_matrix.csv` - ok; 6874 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_correlation_model.csv` - ok; 1199 bytes, 10 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_covariance_model_summary.json` - ok; 1074 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_input_promotion_summary.json` - ok; 3454 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_reconciliation_table.csv` - ok; 3855 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_relative_covariance_matrix.csv` - ok; 6037 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_validation_audit.csv` - ok; 5457 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_validation_component_matrix.csv` - ok; 28763 bytes, 360 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_validation_note_table.csv` - ok; 291 bytes, 2 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_systematics_validation_summary.json` - ok; 4494 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_theory_comparison_slots.csv` - ok; 17220 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/final_theory_comparison_summary.json` - ok; 3912 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/final_trigger_lumi_prescale_input_promotion_audit.csv` - ok; 12991 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/prompt_corrected_observable_comparison.csv` - ok; 4043 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/prompt_corrected_observable_comparison_summary.json` - ok; 410 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/prompt_fraction_uncertainty_accounting.csv` - ok; 10365 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/prompt_fraction_uncertainty_accounting_summary.json` - ok; 2047 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/source_an_rebuilt_delta_table.csv` - ok; 3205 bytes, 7 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/source_an_rebuilt_delta_table_summary.json` - ok; 579 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/trigger_lumi_algebra_closure.csv` - ok; 4404 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/trigger_lumi_algebra_closure_summary.json` - ok; 1134 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_dls3d_an_style_validation.csv` - ok; 2614 bytes, 6 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_overlay_histograms.csv` - ok; 210380 bytes, 1512 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_results.csv` - ok; 6087 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_stress_test.csv` - ok; 7152 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_stress_test_summary.json` - ok; 567 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_audit.csv` - ok; 20146 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_summary.json` - ok; 3165 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_dls3d_prompt_fraction_template_audit.csv` - ok; 2717 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_raw_yield_model_proof.csv` - ok; 6004 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_raw_yield_model_proof_summary.json` - ok; 1451 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv` - ok; 8591 bytes, 18 CSV rows; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_envelope_summary.json` - ok; 6310 bytes; role: machine-readable input used by tables or figures
- `output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_variations.csv` - ok; 77688 bytes, 198 CSV rows; role: machine-readable input used by tables or figures

## Notes

- The generated-table and generated-figure scripts are included as manifest source scripts.
- The raw-yield appendix PNGs are included because they are directly referenced by Section 13.
- Historical render PNGs under `build/step*_render/` are intentionally not part of the freeze package; they are QA artifacts, not source inputs.
- The full JSON manifest includes SHA-256 hashes, sizes, mtimes, CSV row counts, and JSON top-level summaries where applicable.
