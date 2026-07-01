# Figure 006 Validation

Date: 2026-06-15

## Output Status

PASS: `figure_006_zdc_offline_energy_sums.png` and `figure_006_zdc_offline_energy_sums.pdf` were generated from real data branches and ROOT graphics.

No source-document raster image or prose was copied.

## Inputs

- `zerobias`: `root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIPhysicsRawPrime0-5_HIRun2023A_ZB_374970.root`, entries `2350957`, note: Available ZeroBias control skim, run 374970
- `data`: `root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root`, entries `54386911`, note: Available merged/reduced D0 skim, not the full 64M-event HIForward primary sample

Tree:

```text
Tree
```

Branches used:

```text
ZDCsumPlus, ZDCsumMinus
```

The available samples differ from the original-document example sizes: the ZeroBias control skim has about 2.35M entries rather than the quoted approximate 3M example, and the data-side panel uses the accessible merged/reduced 2023 D0 skim rather than the full HIForward primary sample. The figure labels and this validation report state the actual inputs used.

## Histogram And Fits

Binning:

```text
140 bins from 0 to 14000 GeV, width 100 GeV
```

Threshold markers from `master_agent/contracts/analysis_contract.yaml`:

```text
ZDC plus Xn threshold = 1100 GeV
ZDC minus Xn threshold = 1000 GeV
```

Gaussian peak-fit summaries:

```json
[
  {
    "sample": "zerobias",
    "side": "plus",
    "peak": "1n",
    "mean_GeV": 2515.213,
    "sigma_GeV": 563.305,
    "fit_range_GeV": [
      1400,
      3400
    ],
    "status": 0,
    "diagnostic_status": "ok",
    "overlay_drawn": true
  },
  {
    "sample": "zerobias",
    "side": "plus",
    "peak": "2n",
    "mean_GeV": 3500.0,
    "sigma_GeV": 2500.0,
    "fit_range_GeV": [
      3500,
      6000
    ],
    "status": 0,
    "diagnostic_status": "limited_or_not_converged",
    "overlay_drawn": false
  },
  {
    "sample": "zerobias",
    "side": "plus",
    "peak": "3n",
    "mean_GeV": 5600.0,
    "sigma_GeV": 2035.43,
    "fit_range_GeV": [
      5600,
      8800
    ],
    "status": 0,
    "diagnostic_status": "limited_or_not_converged",
    "overlay_drawn": false
  },
  {
    "sample": "zerobias",
    "side": "minus",
    "peak": "1n",
    "mean_GeV": 2678.633,
    "sigma_GeV": 763.504,
    "fit_range_GeV": [
      1400,
      3800
    ],
    "status": 0,
    "diagnostic_status": "ok",
    "overlay_drawn": true
  },
  {
    "sample": "zerobias",
    "side": "minus",
    "peak": "2n",
    "mean_GeV": 3900.0,
    "sigma_GeV": 2657.913,
    "fit_range_GeV": [
      3900,
      6800
    ],
    "status": 0,
    "diagnostic_status": "limited_or_not_converged",
    "overlay_drawn": false
  },
  {
    "sample": "zerobias",
    "side": "minus",
    "peak": "3n",
    "mean_GeV": 6000.0,
    "sigma_GeV": 2624.861,
    "fit_range_GeV": [
      6000,
      10200
    ],
    "status": 0,
    "diagnostic_status": "limited_or_not_converged",
    "overlay_drawn": false
  },
  {
    "sample": "data",
    "side": "plus",
    "peak": "1n",
    "mean_GeV": 2403.666,
    "sigma_GeV": 642.394,
    "fit_range_GeV": [
      1400,
      3400
    ],
    "status": 0,
    "diagnostic_status": "ok",
    "overlay_drawn": true
  },
  {
    "sample": "data",
    "side": "plus",
    "peak": "2n",
    "mean_GeV": 4766.526,
    "sigma_GeV": 1827.279,
    "fit_range_GeV": [
      3500,
      6000
    ],
    "status": 0,
    "diagnostic_status": "ok",
    "overlay_drawn": true
  },
  {
    "sample": "data",
    "side": "plus",
    "peak": "3n",
    "mean_GeV": 6245.288,
    "sigma_GeV": 3200.0,
    "fit_range_GeV": [
      5600,
      8800
    ],
    "status": 0,
    "diagnostic_status": "limited_or_not_converged",
    "overlay_drawn": false
  },
  {
    "sample": "data",
    "side": "minus",
    "peak": "1n",
    "mean_GeV": 2547.42,
    "sigma_GeV": 863.162,
    "fit_range_GeV": [
      1400,
      3800
    ],
    "status": 0,
    "diagnostic_status": "ok",
    "overlay_drawn": true
  },
  {
    "sample": "data",
    "side": "minus",
    "peak": "2n",
    "mean_GeV": 5105.015,
    "sigma_GeV": 1911.929,
    "fit_range_GeV": [
      3900,
      6800
    ],
    "status": 0,
    "diagnostic_status": "ok",
    "overlay_drawn": true
  },
  {
    "sample": "data",
    "side": "minus",
    "peak": "3n",
    "mean_GeV": 6517.448,
    "sigma_GeV": 4200.0,
    "fit_range_GeV": [
      6000,
      10200
    ],
    "status": 0,
    "diagnostic_status": "limited_or_not_converged",
    "overlay_drawn": false
  }
]
```

The fits are diagnostic Gaussian fits over fixed ranges around the expected 1n, 2n, and 3n peak regions; they are not used as final calibration constants. Fits are overlaid only when the constrained Gaussian converges away from parameter boundaries. Boundary-limited or non-converged fits are still reported in the table as diagnostics for the accessible samples.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_006/make_figure_006.py
```

Remote extraction command used inside the script:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote stderr:

```text
Rerendered from existing real-data histogram sidecar; no remote command was run for this render.
```
