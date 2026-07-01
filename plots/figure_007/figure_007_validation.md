# Figure 007 Validation

Date: 2026-06-15

## Output Status

PASS: `figure_007_emptybx_zdc_noise.png` and `figure_007_emptybx_zdc_noise.pdf` were generated from real EmptyBX ZDC branches and ROOT graphics.

No source-document raster image or prose was copied.

## Inputs

Data source for this render:

```text
cached histogram sidecar from a previous successful CERN remote extraction
```

Sample:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIEmptyBX_HIRun2023A_PromptReco_v2.root
```

Tree:

```text
Tree
```

Branches used:

```text
ZDCsumPlus, ZDCsumMinus
```

## Noise Histograms

Binning:

```text
80 bins from -1000 to 3000 GeV, width 50 GeV
```

Threshold markers from `master_agent/contracts/analysis_contract.yaml`:

```text
ZDC plus Xn threshold = 1100 GeV
ZDC minus Xn threshold = 1000 GeV
```

Summary:

```json
{
  "ZDCsumMinus": {
    "above_threshold": 786,
    "above_threshold_fraction": 4.790482226031042e-05,
    "maximum_GeV": 179758.9375,
    "mean_in_plot_range_GeV": -4.565900436670293,
    "minimum_GeV": -173356.09375,
    "overflow": 473,
    "rms_in_plot_range_GeV": 118.99263008907302,
    "threshold_GeV": 1000,
    "underflow": 148435
  },
  "ZDCsumPlus": {
    "above_threshold": 775,
    "above_threshold_fraction": 4.723439853911014e-05,
    "maximum_GeV": 185919.078125,
    "mean_in_plot_range_GeV": -4.940572528596058,
    "minimum_GeV": -200789.03125,
    "overflow": 500,
    "rms_in_plot_range_GeV": 85.02103537391035,
    "threshold_GeV": 1100,
    "underflow": 149721
  },
  "correlation": {
    "entries_in_plot_range": 16126794,
    "entries_outside_plot_range": 280740,
    "x_branch": "ZDCsumPlus",
    "y_branch": "ZDCsumMinus"
  },
  "entries": 16407534
}
```

The histogram range is a zoom around the EmptyBX noise core and the offline Xn thresholds. Underflow and overflow counts are recorded so rare large outliers are not hidden.

The left panel is a two-dimensional EmptyBX correlation plot of `ZDCsumMinus` versus `ZDCsumPlus` in the same plotted energy range. The full 2D bin-count matrix is archived in `figure_007_emptybx_zdc_correlation.csv` and `figure_007_emptybx_zdc_histogram_data.json`.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_007/make_figure_007.py
```

Remote extraction command used inside the script:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote stderr:

```text
Rerendered from existing real-data histogram sidecar; no remote command was run for this render.
```
