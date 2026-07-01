# Figure 022 Command Log

Date: 2026-06-15

## Boundary And Ownership

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Ownership/write scope for this maker:

```text
plots/figure_022/
```

Containment helper:

```text
./scripts/check_codex_containment.sh
```

Result:

```text
FAIL: this session can access paths outside the workspace.
```

Because the OS-level probe reported broader read access, all local reads and writes were kept inside the workspace by instruction. The only files written for this task are under `plots/figure_022/`.

## Requirement Discovery

Initial inventory:

```text
rg --files master_agent plots D0_analysis_note_extracted.txt
find plots -maxdepth 2 -type f \( -name '*figure_020*' -o -name '*figure_021*' -o -name '*figure_019*' -o -name '*figure_018*' \) -print
```

Result summary:

- no `plots/figure_020/` or `plots/figure_021/` artifacts were present;
- adjacent available reports included Figures 018 and 019;
- Figure 013-016 reports were present and relevant to event-selection efficiencies.

Local workflow and contract searches:

```text
rg -n "Figure 0?22|Fig\. 0?22|figure_022|022|efficiency|D pT|pT,gen|y,gen|stage-by-stage|Figure 020|Figure 021|alternate-gap" master_agent/PLOT_AND_CHECK_MATRIX.md
rg -n "Figure 0?22|Fig\. 0?22|figure_022|022|efficiency|D pT|pT,gen|y,gen|MC|manifest|pthat|stitch|weight|all event" master_agent/contracts/analysis_contract.yaml
rg -n "Figure 22|Figure 022|Fig\. 22|Fig\. 022|Fig 22|efficiency|pT,gen|y,gen|selection|all event|all-event" D0_analysis_note_extracted.txt
```

Key result:

- the plot matrix assigns Figures 020-022 to event-selection efficiency maps and projections;
- the contract defines event selections, official D0-filtered pthat samples, process labels, and reweighting requirements;
- the extracted note identifies Figure 022 as efficiency after all event selections in 2D generated-D0 kinematics with pT and y projections.

Line-oriented reads:

```text
sed -n '1,120p' master_agent/PLOT_AND_CHECK_MATRIX.md
sed -n '1,260p' master_agent/contracts/analysis_contract.yaml
sed -n '1138,1354p' D0_analysis_note_extracted.txt
sed -n '1,230p' master_agent/TWIKI_DATASET_INVENTORY.md
```

Interpretation:

- Figure 022 is not a reconstructed-candidate plot.
- It needs a generated-D0 denominator before event selections.
- It needs an all-event-selection numerator in the same MC population.
- The note describes a pT-reweighted sample combining minimum-pthat samples; the contract names pthat minima `2`, `5`, and `8 GeV`.

## Adjacent Report Review

Reports read:

```text
sed -n '1,240p' plots/figure_013/figure_013_missing_inputs.md
sed -n '1,260p' plots/figure_014/figure_014_missing_inputs.md
sed -n '1,260p' plots/figure_015/figure_015_missing_inputs.md
sed -n '1,260p' plots/figure_016/figure_016_missing_inputs.md
sed -n '1,220p' plots/figure_018/figure_018_missing_inputs.md
sed -n '1,260p' plots/figure_010/figure_010_missing_inputs.md
sed -n '1,260p' plots/figure_010/figure_010_command_log.md
```

Key adjacent findings:

- Figures 013-016 found no local generated-D0 event-efficiency denominator product.
- They also found no pthat stitching table, no D0 pT/y reweighting factors, and no event-efficiency tables.
- Figure 010 found no checked file with nonzero nominal resolved-process ID `113`.
- Figure 018 identified the absence of canonical products such as `mc_manifest.yaml`, `pthat_weight_table.csv`, `event_efficiency.csv`, and reweighting sidecars.

## Local Input Search

Manifest and efficiency-product search:

```text
rg -n "mc_manifest|dataset_manifest|pthat|stitch|weight|event_eff|efficiency|Dgen|Gpt|Gy|selected/generated|generated D|generated-D|denominator|numerator|PhotonBeam|D0|prompt|nonprompt|official_large|official_D0" master_agent plots README.md scripts
rg --files master_agent plots scripts README.md | rg -i '(^|/)(mc_manifest|dataset_manifest|pthat|weight|reweight|event_eff|event.?selection.?eff|efficiency|denominator|numerator|generated|gen_d0|gend0|figure_020|figure_021|figure_022)'
```

Result summary:

- no local `mc_manifest.yaml` or `dataset_manifest.yaml`;
- no local `pthat_weights.csv` or `pthat_weight_table.csv`;
- no local `event_efficiency.csv`;
- no local all-event-selection generated-D0 numerator/denominator sidecar;
- no existing Figure 020-022 artifact directory.

Figure 001 branch sidecar read:

```text
sed -n '450,640p' plots/figure_001/figure_001_process_id_data.json
sed -n '1,220p' plots/figure_001/figure_001_command_log.md
```

Key result:

- one accessible prompt PhotonBeamA `Pthat0` MC skim was audited previously;
- it contains generated-D0-like branches `Gpt` and `Gy`, event-selection branches, and process IDs;
- it is still a single pthat0 prompt BeamA skim, not the required stitched/reweighted signal-MC population.

## CERN Read-Only Checks

All CERN checks used:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

No ROOT files were copied locally.

### EOS And XRootD Listing

Remote actions:

```text
xrdfs root://eoscms.cern.ch ls /eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb
xrdfs root://xrootd-vanderbilt.sites.opensciencegrid.org ls /store/user/wangj
```

Output summary:

```json
{
  "eos_forest2024": {
    "total_entries": 13,
    "d0_or_gnucleus_name_count": 12,
    "pthat_name_count": 12,
    "pthat_2_5_8_names": []
  },
  "vanderbilt_user_wangj_error": {
    "returncode": 52,
    "stdout": "[FATAL] Auth failed: No protocols left to try"
  }
}
```

The EOS names found were all `Pthat0`, including the known prompt D0 and QCD PhotonBeamA skims. No `Pthat2`, `Pthat5`, or `Pthat8` file/directory names were found in that checked EOS location.

### ROOT Metadata Probe

Remote ROOT checked these paths:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2_Dpt-2.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260426-yrefmva_HiForest_260328_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_trkpt0p1_Drej-genmatched_Dpt-2.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_prompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260203_HiForest_260120_nonprompt_GNucleusToD0-PhotonBeamB_Bin-Pthat0_Kpi_Dpt1_PF0p1.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
```

Readable path summary:

```text
prompt_beamA_pthat0: open, Tree entries 48043545
prompt_beamA_pthat0_dpt2: open, Tree entries 48043545
prompt_beamA_pthat0_genmatched_dpt2: open, Tree entries 48043545
prompt_qcd_beamA_pthat0: open, Tree entries 391875820
inclusive_qcd_beamA_pthat0: open, Tree entries 199929265
```

For all readable checked files, present branches included:

```text
Gpt
Gy
GisSignalCalc
GisSignalCalcPrompt
GisSignalCalcFeeddown
Dgen
Dpt
Dy
ProcessID
ZDCgammaN
ZDCNgamma
gapgammaN
gapNgamma
selectedVtxFilter
ClusterCompatibilityFilter
cscTightHalo2015Filter
nVtx
HFEMaxPlus
HFEMaxMinus
```

For all readable checked files, absent branches included:

```text
eventWeight
weight
pthat
Pthat
```

Inventory BeamB paths failed:

```text
prompt_beamB_pthat0_inventory: OSError, no such file at checked EOS URL
nonprompt_beamB_pthat0_inventory: OSError, no such file at checked EOS URL
```

## Output Decision

No faithful Figure 022 plot can be made from the available inputs. The missing products are the MC manifest, pthat2/5/8 stitched and reweighted signal-MC population, generated-D0 denominator, all-event-selection numerator, and uncertainty sidecars.

No maker script, PNG, PDF, CSV, or JSON plot sidecar was generated. The delivered outcome is:

```text
plots/figure_022/figure_022_missing_inputs.md
plots/figure_022/figure_022_command_log.md
```
