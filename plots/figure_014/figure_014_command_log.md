# Figure 014 Command Log

Date: 2026-06-15

All commands were run from:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Only files under `plots/figure_014/` were written.

## Requirement Discovery

Search the specified workflow files and adjacent Figure 013 artifacts:

```text
rg -n "Figure 014|Figure 14|Fig\. 14|fig(?:ure)?_014|gammaN|HF Plus|Emax|gap threshold|event-selection|event selection|pthat|stitch|generated-D0|generated D0" master_agent/PLOT_AND_CHECK_MATRIX.md master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md master_agent/TWIKI_DATASET_INVENTORY.md master_agent/contracts/analysis_contract.yaml plots/figure_013
```

Key results:

- `master_agent/PLOT_AND_CHECK_MATRIX.md` assigns Figures 011-018 to the trigger/event-selection group containing HF gap threshold scans and event-selection efficiency scans.
- `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md` requires pthat stitching and defines event-selection efficiency as selected generated-D0 count divided by generated-D0 count.
- `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md` requires event-selection efficiency in generated D0 pT/y bins and D0 pT/y reweighting of pthat-stitched MC.
- `plots/figure_013/figure_013_command_log.md` records the adjacent Figure 013 one-bin scan and its missing-input outcome.

Read the local workflow sections that define event selection, efficiency, and pthat products:

```text
sed -n '1,120p' master_agent/PLOT_AND_CHECK_MATRIX.md
sed -n '130,175p' master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
sed -n '205,220p' master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
sed -n '380,410p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '135,160p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '220,240p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
```

Key results:

- nominal event selection includes the side-dependent HF rapidity-gap requirement;
- Phase 6 requires event-selection efficiency in generated D0 pT/y bins;
- the standalone blueprint requires an `mc_manifest.yaml`, `pthat_weights.csv`, and `event_efficiency.csv`;
- the event-selection efficiency formula is selected generated-D0 count over generated-D0 count.

Read the local binning and threshold contract:

```text
sed -n '28,45p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '30,45p' master_agent/contracts/analysis_contract.yaml
sed -n '90,105p' master_agent/contracts/analysis_contract.yaml
sed -n '100,145p' master_agent/contracts/analysis_contract.yaml
```

Key results:

- nominal bins are `2-5` with `-1<y<1`, plus `5-8` and `8-12` with four high-pT rapidity intervals each;
- the HF Plus nominal, low, and high thresholds are `9.2`, `5.5`, and `15.0 GeV`;
- the contract contains pthat/cross-section metadata but not a verified local manifest resolving all usable files and event counts.

Consult the source-text extraction as requirements reference only:

```text
sed -n '860,930p' D0_analysis_note_extracted.txt
sed -n '930,1005p' D0_analysis_note_extracted.txt
```

Result:

- Figure 014 is the high-pT multi-panel event-selection efficiency scan versus HF Plus threshold for `gammaN` events, following Figure 013's single low-pT scan.
- No original prose, raster image, or digitized points were copied.

## Existing Artifact And Input Checks

Check adjacent Figure 013 artifacts:

```text
find plots/figure_013 -maxdepth 2 -type f
sed -n '1,130p' plots/figure_013/figure_013_missing_inputs.md
sed -n '70,155p' plots/figure_013/figure_013_command_log.md
```

Result:

```text
plots/figure_013/figure_013_missing_inputs.md
plots/figure_013/figure_013_command_log.md
```

The adjacent audit concluded that the one-bin event-efficiency scan lacked the derived generated-D0 numerator/denominator and pthat/reweighting machinery required by the workflow.

Check for existing Figure 014 artifacts before writing:

```text
find plots/figure_014 -maxdepth 2 -type f
```

Result:

```text
find: plots/figure_014: No such file or directory
```

Search for derived efficiency/stitching products and generator-denominator evidence:

```text
rg --files -g '*manifest*' -g '*efficien*' -g '*efficiency*' -g '*pthat*' -g '*weight*' -g '*reweight*' -g '*gen*' -g '*Gen*' -g '*figure_014*'
rg -n "event_efficiency|event selection efficiency|selected generated D0|generated D0 count|generated-D0|D0 pT/y|pthat_weights|mc_manifest|Dgen|genD|gen.*D0|D0.*gen|GenD|Gen.*D0|event-selection efficiency|HFEMaxPlus|HF Plus|gapgammaN|gammaN" .
rg -n "event_efficiency.csv|pthat_weights.csv|mc_manifest.yaml|d0_efficiency.csv|dataset_manifest|generated-D0|generated D0|selected generated" plots master_agent D0_analysis_note_extracted.txt
```

Key results:

- no actual local `event_efficiency.csv`, `d0_efficiency.csv`, `mc_manifest.yaml`, `pthat_weights.csv`, or `dataset_manifest.yaml` product was found;
- occurrences of those product names are requirements text or prior missing-input reports, not usable derived artifacts;
- existing local sidecars contain branch evidence but no stitched/reweighted threshold-scan table.

Read the relevant MC inventory excerpt:

```text
sed -n '100,125p' master_agent/TWIKI_DATASET_INVENTORY.md
sed -n '120,190p' master_agent/TWIKI_DATASET_INVENTORY.md
```

Key results:

- the inventory identifies the official MC block and the primary pthat0 D0 skim paths;
- it does not provide a verified local manifest covering all pthat samples and weights required for Figure 014.

Inspect branch evidence from the audited Figure 001 sample:

```text
sed -n '1,40p' plots/figure_001/figure_001_plot_config.yaml
sed -n '150,235p' plots/figure_001/figure_001_process_id_data.json
sed -n '480,500p' plots/figure_001/figure_001_process_id_data.json
sed -n '505,548p' plots/figure_001/figure_001_process_id_data.json
sed -n '560,585p' plots/figure_001/figure_001_process_id_data.json
rg -n "\"name\": \".*(gen|Gen|Dgen|Gpt|Gy|Dg|D0|Pt|Rap|rap|y).*\"" plots/figure_001/figure_001_process_id_data.json
```

Key results:

- the audited sample is `prompt-GNucleusToD0-PhotonBeamA_Bin-Pthat0`;
- branches include `ZDCgammaN`, `gapgammaN`, `HFEMaxPlus`, `Dpt`, `Dy`, `Dgen`, `Gsize`, `Gpt`, `Gy`, and generator signal flags;
- this is branch evidence for one pthat0 PhotonBeamA skim, not a complete stitched/reweighted Figure 014 efficiency input.

## Decision

No maker script was written and no PNG/PDF was generated. Producing Figure 014 from the available local branches would require a selected-event, selected-candidate, or single-sample pthat0 proxy. The user request and local workflow explicitly require generated-D0 event-selection efficiencies with pthat stitching and D0 pT/y reweighting, so the PASS-ready output for this maker slot is a missing-input report.

Files written:

```text
plots/figure_014/figure_014_missing_inputs.md
plots/figure_014/figure_014_command_log.md
```
