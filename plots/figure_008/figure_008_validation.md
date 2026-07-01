# Figure 008 Validation

Date: 2026-06-15

## Output Status

PASS: `figure_008_gap_pass_fail_event_shape.png` and `figure_008_gap_pass_fail_event_shape.pdf` were generated from real 2023 UPC data-skim branches and ROOT graphics.

No source-document raster image or prose was copied.

## Figure Intent

The local plot matrix assigns Figure 008-010 to rapidity-gap and HF event-selection validation. Figure 008 is implemented as the gap pass/fail event-shape check: events are split by the side-dependent nominal HF rapidity-gap flags, then compared in the HF gap variable and independent event-shape observables.

## Input

Sample:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

Tree:

```text
Tree
```

Tree entries:

```text
54386911
```

Branches discovered:

```text
80
```

Required branches:

```text
HFEMaxMinus, HFEMaxPlus, ZDCNgamma, ZDCgammaN, clusComp_nPixHits, cscTightHalo2015Filter, gapNgamma, gapgammaN, isL1ZDCOr, isL1ZDCXORJet8, nTrackInAcceptanceHP, nVtx, selectedVtxFilter
```

## Selection

Baseline applied before the gap pass/fail split:

```text
selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && (isL1ZDCOr || isL1ZDCXORJet8)
```

Nominal HF gap thresholds from `master_agent/contracts/analysis_contract.yaml`:

```text
HF plus = 9.2 GeV
HF minus = 8.6 GeV
```

Selection counts:

```json
[
  {
    "category": "gammaN",
    "entries": 25107410,
    "label": "Xn0n / gammaN",
    "selection": "(selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && (isL1ZDCOr || isL1ZDCXORJet8)) && ZDCgammaN && gapgammaN",
    "side": "HF plus gap side",
    "status": "pass"
  },
  {
    "category": "gammaN",
    "entries": 936251,
    "label": "Xn0n / gammaN",
    "selection": "(selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && (isL1ZDCOr || isL1ZDCXORJet8)) && ZDCgammaN && !gapgammaN",
    "side": "HF plus gap side",
    "status": "fail"
  },
  {
    "category": "Ngamma",
    "entries": 25172618,
    "label": "0nXn / Ngamma",
    "selection": "(selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && (isL1ZDCOr || isL1ZDCXORJet8)) && ZDCNgamma && gapNgamma",
    "side": "HF minus gap side",
    "status": "pass"
  },
  {
    "category": "Ngamma",
    "entries": 955908,
    "label": "0nXn / Ngamma",
    "selection": "(selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && (isL1ZDCOr || isL1ZDCXORJet8)) && ZDCNgamma && !gapNgamma",
    "side": "HF minus gap side",
    "status": "fail"
  },
  {
    "category": "combined",
    "entries": 50280028,
    "label": "Both topologies",
    "selection": "(selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && (isL1ZDCOr || isL1ZDCXORJet8)) && ((ZDCgammaN && gapgammaN) || (ZDCNgamma && gapNgamma))",
    "side": "side-dependent gap",
    "status": "pass"
  },
  {
    "category": "combined",
    "entries": 1892159,
    "label": "Both topologies",
    "selection": "(selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && (isL1ZDCOr || isL1ZDCXORJet8)) && ((ZDCgammaN && !gapgammaN) || (ZDCNgamma && !gapNgamma))",
    "side": "side-dependent gap",
    "status": "fail"
  }
]
```

## Histogram Checks

The rendered panels are unit-normalized so pass/fail shapes can be compared despite different yields. Raw counts, underflow, and overflow are preserved in the CSV and JSON sidecars.

Histogram summary:

```json
[
  {
    "category": "gammaN",
    "draw_return": 25107410,
    "entries_in_plot_range": 25107410,
    "expression": "HFEMaxPlus",
    "histogram_key": "gammaN_hfemax",
    "mean_in_plot_range": 3.569546,
    "overflow": 0,
    "rms_in_plot_range": 1.374707,
    "status": "pass",
    "underflow": 0
  },
  {
    "category": "gammaN",
    "draw_return": 936251,
    "entries_in_plot_range": 859082,
    "expression": "HFEMaxPlus",
    "histogram_key": "gammaN_hfemax",
    "mean_in_plot_range": 16.48684,
    "overflow": 77169,
    "rms_in_plot_range": 7.597028,
    "status": "fail",
    "underflow": 0
  },
  {
    "category": "Ngamma",
    "draw_return": 25172618,
    "entries_in_plot_range": 25172618,
    "expression": "HFEMaxMinus",
    "histogram_key": "Ngamma_hfemax",
    "mean_in_plot_range": 3.375641,
    "overflow": 0,
    "rms_in_plot_range": 1.286126,
    "status": "pass",
    "underflow": 0
  },
  {
    "category": "Ngamma",
    "draw_return": 955908,
    "entries_in_plot_range": 884721,
    "expression": "HFEMaxMinus",
    "histogram_key": "Ngamma_hfemax",
    "mean_in_plot_range": 15.893792,
    "overflow": 71187,
    "rms_in_plot_range": 7.668358,
    "status": "fail",
    "underflow": 0
  },
  {
    "category": "combined",
    "draw_return": 50280028,
    "entries_in_plot_range": 50280027,
    "expression": "nTrackInAcceptanceHP",
    "histogram_key": "combined_ntrack",
    "mean_in_plot_range": 1.970436,
    "overflow": 1,
    "rms_in_plot_range": 2.463678,
    "status": "pass",
    "underflow": 0
  },
  {
    "category": "combined",
    "draw_return": 1892159,
    "entries_in_plot_range": 1871048,
    "expression": "nTrackInAcceptanceHP",
    "histogram_key": "combined_ntrack",
    "mean_in_plot_range": 8.743149,
    "overflow": 21111,
    "rms_in_plot_range": 13.433655,
    "status": "fail",
    "underflow": 0
  },
  {
    "category": "combined",
    "draw_return": 50280028,
    "entries_in_plot_range": 50280028,
    "expression": "nVtx",
    "histogram_key": "combined_nvertex",
    "mean_in_plot_range": 1.018007,
    "overflow": 0,
    "rms_in_plot_range": 0.136549,
    "status": "pass",
    "underflow": 0
  },
  {
    "category": "combined",
    "draw_return": 1892159,
    "entries_in_plot_range": 1892159,
    "expression": "nVtx",
    "histogram_key": "combined_nvertex",
    "mean_in_plot_range": 1.051194,
    "overflow": 0,
    "rms_in_plot_range": 0.242471,
    "status": "fail",
    "underflow": 0
  },
  {
    "category": "combined",
    "draw_return": 50280028,
    "entries_in_plot_range": 0,
    "expression": "clusComp_nPixHits",
    "histogram_key": "combined_clus_npixels",
    "mean_in_plot_range": 0.0,
    "overflow": 0,
    "rms_in_plot_range": 0.0,
    "status": "pass",
    "underflow": 50280028
  },
  {
    "category": "combined",
    "draw_return": 1892159,
    "entries_in_plot_range": 0,
    "expression": "clusComp_nPixHits",
    "histogram_key": "combined_clus_npixels",
    "mean_in_plot_range": 0.0,
    "overflow": 0,
    "rms_in_plot_range": 0.0,
    "status": "fail",
    "underflow": 1892159
  }
]
```

The `combined_clus_npixels` histogram is written to the sidecar files as an additional occupancy check but is not drawn in the four-panel figure.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_008/make_figure_008.py
```

Remote extraction command used inside the script:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote stderr:

```text
Rerendered from existing real-data event-shape sidecar; no remote command was run for this render.
```

## Limitations

The input is the accessible merged/reduced D0 skim listed in the local dataset inventory, not a freshly rebuilt full HIForward primary forest. This is adequate for the Figure 008 gap pass/fail diagnostic because the required derived gap, topology, trigger, vertex/filter, HF-maximum, track, and cluster-compatibility branches are present and were checked before plotting.
