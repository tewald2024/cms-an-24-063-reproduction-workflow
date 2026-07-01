# Figure 013 Command Log

Date: 2026-06-15

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

## Scope And Containment

All reads and writes were scoped to the active workspace. No files were read, listed, searched, copied, or modified outside the workspace. No ROOT files were copied locally.

## Requirement Discovery

Confirm workspace and list relevant local files:

```text
pwd
```

Result:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

```text
rg --files master_agent plots/figure_008 plots/figure_009
```

Result: found the required workflow documents, the source-PDF reference, and complete Figure 008/009 artifacts.

Search local workflow files for Figure 013 and the surrounding HF-gap/efficiency context:

```text
rg -n "Figure 0?13|figure_013|Fig\\.? ?13|0?13|HF|gap|threshold|multiplicity|track|direct|resolved|efficiency" master_agent/PLOT_AND_CHECK_MATRIX.md master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md master_agent/TWIKI_DATASET_INVENTORY.md master_agent/contracts/analysis_contract.yaml
```

Result:

- `master_agent/PLOT_AND_CHECK_MATRIX.md` assigns Figures 011-018 to HF gap threshold scans, event-selection efficiency scans, direct/resolved gap efficiency, and data/MC multiplicity/track checks.
- `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md` states the nominal HF gap thresholds and requires HF gap threshold scans.
- `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md` defines event-selection efficiency as selected generated D0 count divided by generated D0 count, and says to apply pthat stitching and D0 pT/y reweighting before efficiencies.
- `master_agent/contracts/analysis_contract.yaml` gives the nominal and systematic HF gap thresholds.

Inspect nearby style/convention makers:

```text
sed -n '1,260p' plots/figure_008/make_figure_008.py
sed -n '1,300p' plots/figure_009/make_figure_009.py
```

Result: Figures 008/009 use ROOT, remote `ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -`, JSON/CSV sidecars, and validation markdown. Figure 008 confirms the local high-level event branches and the `gammaN` HF Plus convention.

Inspect the event-selection and efficiency workflow:

```text
sed -n '140,175p' master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
sed -n '250,305p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '85,105p' master_agent/contracts/analysis_contract.yaml
sed -n '380,425p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '1,230p' master_agent/TWIKI_DATASET_INVENTORY.md
```

Result: the local workflow requires generated-D0 event-selection efficiencies, pthat stitching, MC reweighting, and side-dependent HF thresholds. The contract gives `HF plus = 9.2 GeV`, `HF minus = 8.6 GeV`, low threshold `5.5 GeV`, and high threshold `15.0 GeV`.

Additional requirement context supplied by the user from local source-PDF text extraction:

```text
Figure 13 is a scan of event-selection efficiency versus HF Plus Emax gap threshold, gammaN events only; the displayed pT/y bin is around 2<pT<5 and -1<y<1.
```

No source raster image or original prose was copied.

## Existing Artifact And Input Checks

Search all local files for efficiency products, manifests, generated-D0 branches, and prior audit sidecars:

```text
rg --files plots
find plots -maxdepth 2 -type d -name 'figure_013'
rg -n "event_efficiency|event selection efficiency|efficiency scan|HF Plus|HFEMaxPlus|gapgammaN|gammaN|pT|Dpt|Gen|gen|denominator|numerator|selected generated D0|selected_mc|efficiency" .
rg --files .
rg -n "dataset_manifest|manifest|event_efficiency.csv|d0_efficiency.csv|genD|gen.*D0|Dgen|GenD|D0.*gen|gen_pt|gen_y|pthat|weight|evtWeight|HLT|clusterCompatibility|selectedVtxFilter|cscTightHalo" .
```

Result:

- no existing `plots/figure_013/` artifacts were present;
- no local `event_efficiency.csv`, `d0_efficiency.csv`, `mc_manifest.yaml`, `pthat_weights.csv`, or dataset manifest was found;
- the only local generated-D0-like branch evidence found in sidecars was `Dgen`, recorded as a candidate-level `vector<int>`.

Read the prior Figure 010 missing-input audit for MC process/branch context:

```text
sed -n '1,220p' plots/figure_010/figure_010_missing_inputs.md
sed -n '1,240p' plots/figure_010/figure_010_command_log.md
```

Result: prior MC checks verified that relevant ROOT files open and contain high-level branches, but those checks did not establish the event-efficiency denominator/numerator machinery needed for Figure 013.

Read the Figure 001 maker and branch-audit sidecar for the accessible signal-MC skim:

```text
sed -n '1,260p' plots/figure_001/make_figure_001.py
rg -n "Dgen|Gen|gen|Dpt|Dy|ProcessID|HFEMaxPlus|ZDCgammaN|gapgammaN|selectedVtxFilter|cscTightHalo2015Filter|nVtx|isL1" plots/figure_001/figure_001_process_id_data.json
sed -n '470,505p' plots/figure_001/figure_001_process_id_data.json
sed -n '130,170p' plots/figure_001/figure_001_process_id_data.json
```

Result: the audited accessible MC path was:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

The sidecar confirms branches such as:

```text
ProcessID
selectedVtxFilter
cscTightHalo2015Filter
ClusterCompatibilityFilter
nVtx
isL1ZDCOr
isL1ZDCXORJet8
ZDCgammaN
gapgammaN
HFEMaxPlus
Dpt
Dy
Dgen
```

The `Dgen` branch is:

```text
class: vector<int>
name: Dgen
title: Dgen
```

This is not a documented generated-D0 denominator for the event-selection efficiency scan.

## Decision

No maker script was written and no PNG/PDF was generated because the faithful object requires the generated-D0 denominator and threshold-dependent selected-generated-D0 numerator. The available local inputs support selected event or reconstructed-candidate threshold counts, but that would be a proxy and would not reproduce Figure 013.

Files written for this missing-input outcome:

```text
plots/figure_013/figure_013_missing_inputs.md
plots/figure_013/figure_013_command_log.md
```
