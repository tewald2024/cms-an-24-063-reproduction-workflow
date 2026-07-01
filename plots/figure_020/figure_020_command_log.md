# Figure 020 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

All local reads stayed inside the workspace. The only local writes were the two files in `plots/figure_020/`. CERN checks were read-only and did not copy ROOT files locally.

## Requirement And Workflow Inspection

Inspect the plot matrix:

```text
sed -n '1,240p' master_agent/PLOT_AND_CHECK_MATRIX.md
```

Key result: Figures 020-022 are event-selection efficiency maps and projections.

Inspect the analysis contract:

```text
sed -n '1,260p' master_agent/contracts/analysis_contract.yaml
```

Key result: the contract defines the event-selection stages, official signal-MC pThat metadata, process IDs, gap thresholds, and the unresolved need to confirm cluster-compatibility details from code.

Find and read the Figure 020 source-note text:

```text
rg -n "Figure 020|Figure 20|Fig\\. 20|Fig 20|event-selection|event selection|selection efficiencies|cluster compatibility|rapidity-gap|MET selection|vertex requirements" D0_analysis_note_extracted.txt
sed -n '536,590p' D0_analysis_note_extracted.txt
sed -n '1128,1292p' D0_analysis_note_extracted.txt
sed -n '1292,1362p' D0_analysis_note_extracted.txt
```

Key result: Figure 020 requires event-selection efficiencies in `(D pT,gen, D y,gen)` bins, projected versus `D pT,gen` and `D y,gen`, for vertex requirements, cluster compatibility, rapidity gap, and MET selection. The note text says the efficiency is evaluated on signal MC with direct/resolved and prompt/nonprompt D0 mesons, using a pT-reweighted combination of pThat-min 2, 5, and 8 samples.

Read efficiency-phase workflow requirements:

```text
sed -n '100,230p' master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
sed -n '388,422p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
```

Key result: efficiency work requires an MC manifest, pThat stitching weights, D0 pT/y reweighting, generated-D0 denominators, selected-generated-D0 numerators, and MC statistical uncertainties.

## Adjacent Report Inspection

List existing plot artifacts:

```text
rg --files plots
```

Read adjacent missing-input reports:

```text
sed -n '1,240p' plots/figure_019/figure_019_missing_inputs.md
sed -n '1,240p' plots/figure_018/figure_018_missing_inputs.md
sed -n '1,260p' plots/figure_013/figure_013_missing_inputs.md
sed -n '1,260p' plots/figure_014/figure_014_missing_inputs.md
sed -n '1,260p' plots/figure_015/figure_015_missing_inputs.md
sed -n '1,260p' plots/figure_016/figure_016_missing_inputs.md
```

Search neighboring reports and workflow files for the shared upstream input class:

```text
rg -n "event-selection|event selection|pthat|generated-D0|generated D0|denominator|signal MC|pT-reweighted|efficiency|reweight" plots/figure_010 plots/figure_011 plots/figure_012 plots/figure_013 plots/figure_014 plots/figure_015 plots/figure_016 plots/figure_018 plots/figure_019 master_agent/TWIKI_DATASET_INVENTORY.md master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
```

Key result: Figures 013-016 already document the absence of local `mc_manifest.yaml`, pThat weights, D0 reweighting factors, generated-D0 denominator products, and derived event-efficiency tables.

## Local Input Inspection

Inspect the audited Figure 001 MC sidecar and command log:

```text
sed -n '1,260p' plots/figure_001/figure_001_process_id_data.json
sed -n '260,620p' plots/figure_001/figure_001_process_id_data.json
sed -n '1,260p' plots/figure_001/figure_001_command_log.md
```

Key result: one prompt PhotonBeamA pThat0 signal-MC skim is accessible and contains useful event flags and generator arrays, including `selectedVtxFilter`, `ClusterCompatibilityFilter`, `cscTightHalo2015Filter`, `gapgammaN`, `gapNgamma`, `Gpt`, and `Gy`. It is only a single pThat0 candidate skim and is not the required pThat 2/5/8 stitched/reweighted signal-MC efficiency input.

Search for local derived inputs, manifests, and weights:

```text
rg -n "pthat|Pthat|PThat|Bin-Pthat|event_efficiency|mc_manifest|pthat_weight|reweight|Gpt|Gy|Gsize|Dgen|selectedVtxFilter|ClusterCompatibilityFilter|cscTightHalo2015Filter|gapgammaN|gapNgamma" master_agent plots D0_analysis_note_extracted.txt
```

Key result: no local `mc_manifest.yaml`, `pthat_weights.csv`, `pthat_weight_table.csv`, `event_efficiency.csv`, generated-D0 denominator table, or Figure 020 event-efficiency product was found.

## CERN Read-Only Checks

Initial CERN-side listing attempt failed due shell quoting before EOS was accessed:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -c 'import os,json; base="/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb"; ...'
```

Result:

```text
SyntaxError: invalid syntax
```

Retry with a quoted remote command:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch "python3 -c 'import os,json; base=\"/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb\"; keys=(\"Dzero\",\"D0\",\"Pthat\",\"pthat\",\"EvEff\",\"eff\",\"weight\",\"reweight\",\"manifest\"); names=sorted(os.listdir(base)); matches=[n for n in names if any(k.lower() in n.lower() for k in keys)]; print(json.dumps({\"base\":base,\"n_entries\":len(names),\"matches\":matches[:250]}, indent=2))'"
```

Result:

```json
{
  "base": "/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb",
  "n_entries": 13,
  "matches": [
    "Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2",
    "Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root",
    "Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2_Dsize.root",
    "Dzero_260311-ydiffmva_HiForest_260218_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2",
    "Dzero_260311-ydiffmva_HiForest_260218_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root",
    "Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2",
    "Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root",
    "Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2_Dpt-2",
    "Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2_Dpt-2.root",
    "Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2_Dpt-2_Dsize.root",
    "Dzero_260426-yrefmva_HiForest_260328_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_trkpt0p1_Drej-genmatched_Dpt-2",
    "Dzero_260426-yrefmva_HiForest_260328_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_trkpt0p1_Drej-genmatched_Dpt-2.root"
  ]
}
```

Search the already named group areas for pThat 2/5/8, efficiency, weight, reweighting, or manifest products:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch "python3 -c 'import os,json; bases=[\"/eos/cms/store/group/phys_heavyions/wangj\",\"/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb\",\"/eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb\"]; needles=(\"Pthat2\",\"Pthat5\",\"Pthat8\",\"pthat2\",\"pthat5\",\"pthat8\",\"EvEff\",\"event_eff\",\"eventEfficiency\",\"pthat_weight\",\"reweight\",\"manifest\"); out={};
for base in bases:
    try:
        names=sorted(os.listdir(base)); out[base]=[n for n in names if any(x.lower() in n.lower() for x in needles)][:200]
    except Exception as e:
        out[base]=\"ERROR: \"+repr(e)
print(json.dumps(out, indent=2))'"
```

Result:

```json
{
  "/eos/cms/store/group/phys_heavyions/wangj": [],
  "/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb": [],
  "/eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb": []
}
```

Try a bounded DAS query for official prompt PhotonBeamA pThat wildcard datasets:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch "dasgoclient --query='dataset dataset=/prompt-GNucleusToD0-PhotonBeamA_Bin-Pthat*_Fil-Kpi_UPC_5p36TeV_pythia8-evtgen/HINPbPbWinter24MiniAOD-NoPU_UPC_UPC_141X_mcRun3_2024_realistic_HI_v14-v2/MINIAODSIM' --limit=20"
```

Result:

```text
Neither X509_USER_PROXY or X509_USER_KEY/X509_USER_CERT are set
In order to run please obtain valid proxy via "voms-proxy-init -voms cms -rfc"
and setup X509_USER_PROXY or setup X509_USER_KEY/X509_USER_CERT in your environment
```

## Decision

No maker script, PNG, PDF, CSV, or JSON plot sidecar was generated. A faithful Figure 020 requires the validated generated-D0 denominator/numerator efficiency inputs after pThat stitching and D0 reweighting. The local workspace and checked readable CERN group paths expose only pThat0 skims and no complete event-efficiency product, so producing a plot would require a proxy.
