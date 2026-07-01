# Figure 018 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 018 plot was not produced.

Figure 018 is the high-threshold companion to Figure 017 in the HF gap validation block. The intended object is a three-panel data/MC shape comparison in the high-statistics `D0` bin:

```text
5 < pT(D0) < 8 GeV/c
-1 < y(D0) < 0
gammaN events only
HF Plus Emax threshold = 15.0 GeV
```

The three observables are:

```text
number of selected high-purity tracks
charged-hadron pT with |eta| < 2.4
charged-hadron eta with pT > 0.5 GeV/c
```

Each panel needs the data and Pythia 8 MC distributions and a Data/MC ratio pad. No source-document raster image, digitized curve, or prose was copied.

## Requirement Interpreted For Reproduction

A faithful Figure 018 requires real selected data and MC charged-hadron distributions for the same analysis bin and threshold. At minimum, the workflow needs:

- event-level selected high-purity track multiplicity for data and MC;
- per-charged-hadron `pT` and `eta` arrays, or validated prefilled histograms, after the same event and D0-bin selections;
- the threshold-varied gammaN selection using `HFEMaxPlus < 15.0 GeV`, not only the nominal `gapgammaN` boolean;
- a verified matched data/MC sample set for the high-statistics bin;
- MC weighting and reweighting definitions used for the comparison, including pthat stitching and any D0 kinematic or track-multiplicity reweighting;
- the exact normalization rule for the distributions and Data/MC ratio.

The available `nTrackInAcceptanceHP` branch is enough to count selected tracks, but it is not enough to fill the charged-hadron `pT` and `eta` panels.

## Verified Local And Remote Evidence

The local workflow files establish the figure class:

- `master_agent/PLOT_AND_CHECK_MATRIX.md` assigns Figures 011-018 to HF gap threshold scans, event-selection efficiency scans, direct/resolved gap efficiency, and data/MC multiplicity or track checks.
- `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md` and `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md` require MC pthat stitching and D0 pT/y reweighting in the efficiency and MC workflow.
- `master_agent/contracts/analysis_contract.yaml` gives the high HF Plus systematic threshold as `15.0 GeV` and defines `gamma_N` as the HF-plus-gap convention.

The local source-text extraction was used only as a requirements reference. It identifies Figure 018 as the `15.0 GeV` HF Plus version of the data/MC charged-hadron comparison, in the `5 < pT(D0) < 8 GeV/c`, `-1 < y(D0) < 0` bin, for `gammaN` events. A PDF metadata search independently found the embedded panel source names:

```text
/compile/Plots/HFsystematic/nTrackAN_HF15.0_pt1_y1.pdf
/compile/Plots/HFsystematic/ptTrackAN_HF15.0_pt1_y1.pdf
/compile/Plots/HFsystematic/etaTrackAN_HF15.0_pt1_y1.pdf
```

Local sidecar branch inventories and a focused read-only CERN branch audit agree on the available skim schema.

For the reduced 2023 data skim:

```text
entries: 54386911
branches: 80
present: nTrackInAcceptanceHP, Dpt, Dy, Dtrk1Pt, Dtrk1Eta, Dtrk2Pt, Dtrk2Eta, HFEMaxPlus, ZDCgammaN
absent: TrackPt, TrackEta, TrkPt, TrkEta, trkPt, trkEta, hiTrackPt, hiTrackEta,
        chargedHadronPt, chargedHadronEta, pfPt, pfEta, PFpt, PFeta,
        PFCandPt, PFCandEta, particlePt, particleEta, eventWeight, weight
```

For the official prompt PhotonBeamA pthat0 MC skim:

```text
entries: 48043545
branches: 107
present: nTrackInAcceptanceHP, Dpt, Dy, Dtrk1Pt, Dtrk1Eta, Dtrk2Pt, Dtrk2Eta, Gpt, Gy, HFEMaxPlus, ZDCgammaN
absent: TrackPt, TrackEta, TrkPt, TrkEta, trkPt, trkEta, hiTrackPt, hiTrackEta,
        chargedHadronPt, chargedHadronEta, pfPt, pfEta, PFpt, PFeta,
        PFCandPt, PFCandEta, particlePt, particleEta, eventWeight, weight
```

The D0-daughter branches are not a substitute for inclusive charged-hadron track distributions. They describe the two tracks used to form each D0 candidate, not all selected charged hadrons in the event.

The BeamB prompt and nonprompt pthat0 skim paths listed in the local inventory did not open from the checked `eoscms` URLs, so the inventory remains unverified for a matched MC sample set. The workspace also lacks local derived products with the canonical names:

```text
mc_manifest.yaml
dataset_manifest.yaml
pthat_weights.csv
pthat_weight_table.csv
event_efficiency.csv
d0_efficiency.csv
reweighting sidecars
```

Adjacent missing-input audits reinforce the same upstream gap:

- Figure 010 found no nonzero nominal resolved sample in the checked MC files.
- Figures 013-016 found no local pthat stitching, D0 reweighting, generated-D0 denominator, or derived event-efficiency products.

## Why No Proxy Was Made

A plot made from only `nTrackInAcceptanceHP` would reproduce at most one of the three Figure 018 panels. A plot made from `Dtrk1Pt/Dtrk2Pt` or `Dtrk1Eta/Dtrk2Eta` would show D0 daughter-track kinematics, not charged-hadron activity in the event. A plot made from unweighted pthat0 PhotonBeamA MC would omit the matched MC manifest, pthat stitching, reweighting, and normalization definitions required by the workflow and by the user request.

Those substitutions would turn Figure 018 into a proxy event-count or D-daughter-track check, so no PNG/PDF, CSV/JSON plot sidecar, or maker script was created.

## Required To Complete

To make Figure 018 PASS-ready, provide or generate a real input set with:

- data and MC charged-hadron `pT` and `eta` vectors, or validated prefilled histograms, after the Figure 018 event/D0-bin selections;
- a verified data/MC sample manifest for the `gammaN`, `5 < pT(D0) < 8`, `-1 < y(D0) < 0`, `HFEMaxPlus < 15.0 GeV` selection;
- MC pthat stitching weights and D0 pT/y reweighting factors used for this comparison;
- any additional track-multiplicity reweighting or an explicit statement that none is applied;
- the distribution normalization and Data/MC ratio convention, including binning and uncertainty treatment.

Once those inputs exist, Figure 018 can be regenerated as three normalized data/MC charged-hadron comparison panels with ratio pads for the high HF Plus threshold variation.
