# Figure 020 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 020 plot was not produced.

No source-document prose, raster image, or digitized curve was copied. The local PDF/extracted text was used only as a requirements reference.

## Requirement Interpreted For Reproduction

Figure 020 requires event-selection efficiencies in generated-D0 kinematic bins. For each bin in two-dimensional `(D pT,gen, D y,gen)`, plus the corresponding one-dimensional projections, the needed object is:

```text
e_stage(pT_gen, y_gen) =
  weighted selected generated-D0 count after the named event-selection stage
  /
  weighted generated-D0 count before event selection
```

The required stages are:

- vertex requirements: primary-vertex requirement and `nVtx <= 3`;
- cluster compatibility filter;
- rapidity-gap selection;
- MET/halo selection, represented in the workflow by `cscTightHalo2015Filter`.

The source-note text further specifies that the efficiency is evaluated from signal MC containing direct and resolved photon events, prompt and nonprompt D0 mesons, using the leading generated D0, and with a pT-reweighted combination of the `pThatMin = 2, 5, 8 GeV` MC samples over the full displayed generated-D0 kinematic range.

## Verified Local Evidence

The required workflow files were inspected first:

- `master_agent/PLOT_AND_CHECK_MATRIX.md` assigns Figures 020-022 to event-selection efficiency maps and projections, including alternate rapidity-gap definitions.
- `master_agent/contracts/analysis_contract.yaml` defines the offline event-selection ingredients, signal-MC process categories, official D0-filtered pThat-min samples, large D0 sample metadata, and the unresolved cluster-compatibility details requirement.
- `D0_analysis_note_extracted.txt` around Figure 020 identifies the four displayed stages and the generated-D0 efficiency definition.
- `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md` and `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md` require an MC manifest, pThat stitching weights, D0 pT/y reweighting, generated-D0 event-efficiency maps, and MC statistical uncertainties before the efficiency phase is analysis-ready.

Adjacent reports were also checked because they target the same upstream ingredient class:

- `plots/figure_013/figure_013_missing_inputs.md` found no local generated-D0 denominator artifact, event-efficiency table, pThat weights, or MC manifest for the event-selection efficiency scan.
- `plots/figure_014/figure_014_missing_inputs.md` reached the same conclusion for the multi-bin threshold scan.
- `plots/figure_015/figure_015_missing_inputs.md` and `plots/figure_016/figure_016_missing_inputs.md` document that direct/resolved event-efficiency maps are missing and that selected-event or selected-candidate heatmaps would be proxies.
- `plots/figure_018/figure_018_missing_inputs.md` documents missing matched MC/reweighting products for a neighboring MC/data validation figure.
- `plots/figure_019/figure_019_missing_inputs.md` documents that the accessible signal-MC sidecars are not substitutes for generator-level efficiency products.

The local `plots/figure_001/figure_001_process_id_data.json` sidecar confirms that one audited prompt PhotonBeamA pThat0 skim contains useful branches:

```text
selectedVtxFilter
cscTightHalo2015Filter
ClusterCompatibilityFilter
nVtx
ZDCgammaN, ZDCNgamma
gapgammaN, gapNgamma
Gsize, Gpt, Gy
Dpt, Dy, Dgen
```

However, that sidecar describes a single prompt PhotonBeamA `Bin-Pthat0` candidate skim. It is not a verified multi-sample signal-MC manifest, and it does not provide the required pThat 2/5/8 combined, D0-reweighted, prompt plus nonprompt, direct plus resolved generated-D0 event-efficiency inputs.

## CERN Read-Only Checks

Bounded checks were run through:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch ...
```

No ROOT files were copied locally.

The checked group area was:

```text
/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb
```

It contained only pThat0 D0/QCD-style files among the D0-related matches:

```text
Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
Dzero_260311-ydiffmva_HiForest_260218_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2_Dpt-2.root
Dzero_260426-yrefmva_HiForest_260328_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_trkpt0p1_Drej-genmatched_Dpt-2.root
```

A broader read-only listing under these already named group locations found no entries matching pThat 2, pThat 5, pThat 8, event-efficiency products, pThat-weight products, reweighting products, or manifests:

```text
/eos/cms/store/group/phys_heavyions/wangj
/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb
/eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb
```

A DAS query for official prompt PhotonBeamA pThat wildcard datasets could not be completed in this lxplus session because no valid CMS proxy was available:

```text
Neither X509_USER_PROXY or X509_USER_KEY/X509_USER_CERT are set
```

This does not prove that no official pThat 2/5/8 datasets exist anywhere in CMS. It does show that the local workspace and the already inventoried/readable CERN group areas do not expose the complete, verified inputs needed to make Figure 020.

## Missing Requirement

The following are missing from the workspace and from the checked readable CERN locations:

- a verified `mc_manifest.yaml` or equivalent manifest resolving all signal-MC files used for Figure 020, including pThat bin, photon beam, prompt/nonprompt category, process category, event counts, cross sections, and filter efficiencies;
- the `pThatMin = 2, 5, 8 GeV` signal-MC inputs or validated derived tables corresponding to their combination;
- pThat stitching weights and the nominal D0 pT/y reweighting factors used before event-efficiency evaluation;
- a generated-D0 denominator table for the leading generated D0 in `(pT_gen, y_gen)` bins;
- selected generated-D0 numerator tables for the four displayed stages;
- documented handling of direct/resolved and prompt/nonprompt components in the combined signal-MC efficiency;
- per-bin numerator, denominator, weighted numerator, weighted denominator, efficiency, and MC statistical uncertainty for the two-dimensional maps and one-dimensional projections.

## Why A Proxy Would Be Misleading

A plot made from the single accessible pThat0 prompt PhotonBeamA skim would not satisfy the requirement. Even if it used `Gpt` and `Gy`, it would omit the pThat 2/5/8 combination, pThat stitching, D0 reweighting, nonprompt component, BeamB component, and resolved contribution required by the note/workflow.

A plot made from reconstructed-candidate branches such as `Dpt`, `Dy`, or `Dgen` would be worse: it would mix event-selection efficiency with reconstruction, D0 candidate preselection, generator matching, and skim filtering. That would not be the requested selected-generated-D0 over generated-D0 efficiency.

For the rapidity-gap stage, a fixed boolean such as `gapgammaN` or `gapNgamma` may encode one analysis decision, but it is not a substitute for a documented stage-wise generated-D0 numerator tied to the same denominator and weighting scheme as the other panels.

No selected-event, selected-candidate, pThat0-only, data, EmptyBX, or schematic substitute was made.

## Required To Complete

To make Figure 020 PASS-ready, provide or locate a real signal-MC efficiency input set with:

- verified prompt and nonprompt signal MC, direct and resolved photon-process coverage, and both photon-beam directions as required by the analysis convention;
- pThat-min 2, 5, and 8 GeV samples, or validated derived tables from those samples;
- pThat stitching weights, D0 pT/y reweighting factors, and their provenance;
- a generated-D0 denominator using the leading generated D0 before event selection;
- stage-specific selected-generated-D0 numerators for vertex requirements, cluster compatibility, rapidity gap, and MET/halo filter;
- the exact generated-D0 binning, projection definitions, weighted counts, efficiencies, and MC statistical uncertainties.

Once those inputs are available, Figure 020 can be regenerated as four rows of 2D efficiency maps with pT and rapidity projections, plus CSV/JSON sidecars preserving every numerator and denominator.
