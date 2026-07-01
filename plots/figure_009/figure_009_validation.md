# Figure 009 Validation

Date: 2026-06-15

## Output Status

PASS: `figure_009_emptybx_hf_emax_noise.png` and `figure_009_emptybx_hf_emax_noise.pdf` were generated from real EmptyBX HF `Emax` branches and ROOT graphics.

No source-document raster image or prose was copied.

## Input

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
HFEMaxPlus, HFEMaxMinus
```

## Histogram And Cumulative Tail

Binning:

```text
80 bins from 0 to 40 GeV, width 0.5 GeV
```

Nominal HF rapidity-gap thresholds from `master_agent/contracts/analysis_contract.yaml`:

```text
HF plus threshold = 9.2 GeV
HF minus threshold = 8.6 GeV
```

Summary:

```json
{
  "HFEMaxMinus": {
    "above_threshold": 177461,
    "above_threshold_fraction": 0.010815823998901969,
    "binned_above_threshold": 132233,
    "binned_above_threshold_fraction": 0.008059285447770518,
    "maximum_GeV": 717.2071533203125,
    "minimum_GeV": 0.0,
    "overflow": 348,
    "threshold_GeV": 8.6,
    "underflow": 0
  },
  "HFEMaxPlus": {
    "above_threshold": 184679,
    "above_threshold_fraction": 0.011255743855231383,
    "binned_above_threshold": 153744,
    "binned_above_threshold_fraction": 0.00937032950838316,
    "maximum_GeV": 704.5928955078125,
    "minimum_GeV": 0.0,
    "overflow": 360,
    "threshold_GeV": 9.2,
    "underflow": 0
  },
  "entries": 16407534
}
```

The left panel shows the EmptyBX `Emax` distributions for HF plus and HF minus. The right panel shows binned cumulative fractions evaluated at histogram bin edges. The nominal threshold tail counts in the legend and summary are exact ROOT selection counts at `HFEMaxPlus >= 9.2` and `HFEMaxMinus >= 8.6`, not rounded to the nearest histogram bin. Raw histograms, binned cumulative tails, exact threshold tails, underflow, and overflow are archived in CSV/JSON sidecars.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_009/make_figure_009.py
```

Remote extraction command used inside the script:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote stderr:

```text
Rerendered from existing real-data HF Emax sidecar; no remote command was run for this render.
```
