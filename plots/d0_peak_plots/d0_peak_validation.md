# D0 Peak Plot Validation

Date: 2026-06-16

## Status

PASS: D0 invariant-mass peak plots were made from the local limited skim set produced in `master_agent/forest_to_skim_run_2026-06-16/produced_skims`.

## Outputs

- `d0_peak_data_nominal_inclusive.png`
- `d0_peak_data_nominal_inclusive.pdf`
- `d0_peak_data_nominal_analysis_bins.png`
- `d0_peak_data_nominal_analysis_bins.pdf`
- `d0_peak_data_mc_nominal_overlay.png`
- `d0_peak_data_mc_nominal_overlay.pdf`
- `d0_peak_fit_summary.csv`
- `d0_peak_histograms.json`

## Command

```text
python3 plots/d0_peak_plots/make_d0_peak_plots.py
```

## Inputs

- Data skim: `master_agent/forest_to_skim_run_2026-06-16/produced_skims/data_merged_d0_candidate_events.root`; SHA256 `cfef9bacdc3e6f30e912bc51f0d2bda22593a530d5963bf081e1120fd95ddfed`
- MC skims: four capped pThat0 prompt/nonprompt BeamA/BeamB files from `master_agent/forest_to_skim_run_2026-06-16/produced_skims`

## Selection

The data peak plots use `DpassCutNominal` plus the plotted mass and kinematic requirements.

Inclusive selection:

```text
Dmass >= 1.7 && Dmass <= 2.0 && Dpt >= 2 && Dpt < 12 && Dy >= -2 && Dy < 2 && DpassCutNominal
```

Analysis-bin plots use the contract pT/y binning: `2-5 GeV` with `-1 < y < 1`, and `5-8` plus `8-12 GeV` split into four rapidity bins from `-2` to `2`.

## Branches Required

- `data`: Dmass, Dpt, Dy, DpassCutNominal
- `mc_prompt_beamA`: Dmass, Dpt, Dy, DpassCutNominal
- `mc_nonprompt_beamA`: Dmass, Dpt, Dy, DpassCutNominal
- `mc_prompt_beamB`: Dmass, Dpt, Dy, DpassCutNominal
- `mc_nonprompt_beamB`: Dmass, Dpt, Dy, DpassCutNominal

## Fit Model

Gaussian signal plus quadratic polynomial background over `1.74 < m(Kpi) < 1.98 GeV`.

## Summary

- `data` `inclusive`: 43615 candidates, fit `ok`
- `data` `pt2_5_yneg1_pos1`: 24055 candidates, fit `ok`
- `data` `pt5_8_yneg2_neg1`: 401 candidates, fit `limited_status_0`
- `data` `pt5_8_yneg1_0`: 396 candidates, fit `ok`
- `data` `pt5_8_y0_pos1`: 362 candidates, fit `ok`
- `data` `pt5_8_ypos1_pos2`: 384 candidates, fit `ok`
- `data` `pt8_12_yneg2_neg1`: 79 candidates, fit `skipped_low_entries`
- `data` `pt8_12_yneg1_0`: 99 candidates, fit `skipped_low_entries`
- `data` `pt8_12_y0_pos1`: 99 candidates, fit `skipped_low_entries`
- `data` `pt8_12_ypos1_pos2`: 79 candidates, fit `skipped_low_entries`
- `mc_prompt_beamA` `inclusive`: 25832 candidates, fit `ok`
- `mc_nonprompt_beamA` `inclusive`: 57184 candidates, fit `ok`
- `mc_prompt_beamB` `inclusive`: 25274 candidates, fit `ok`
- `mc_nonprompt_beamB` `inclusive`: 57413 candidates, fit `ok`
- `mc_combined_pthat0` `combined_mc_inclusive`: 165703 candidates, fit `ok`

## Limitations

- These plots are diagnostic peak plots from limited local derivative skims, not final raw-yield fits.
- The MC overlay uses only capped pThat0 samples and is area-normalized; it is not pThat-stitched or efficiency-reweighted.
- No trigger correction, luminosity correction, EMD pileup correction, or final systematic variation is applied.
