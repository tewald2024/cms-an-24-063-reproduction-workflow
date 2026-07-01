# Figure 022 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 022 plot was not produced.

Figure 022 is the all-event-selection signal-MC efficiency map/projection companion to the stage-by-stage Figure 020 and alternate-gap Figure 021 studies. The intended artifact is:

- a 2D efficiency map in generated leading-D0 kinematics, `(D pT,gen, D y,gen)`;
- a projection versus `D pT,gen`;
- a projection versus `D y,gen`;
- numerator after all offline event selections;
- denominator before event selections, in the same generated-D0 signal-MC population.

No source-document raster image, digitized curve, schematic substitute, or copied prose was used.

## Requirement Interpreted For Reproduction

A faithful regeneration needs a weighted signal-MC efficiency:

```text
e_evt(pT_gen, y_gen) =
  weighted selected generated-D0 count after all event selections in the gen bin
  /
  weighted generated-D0 count before event selections in the same gen bin
```

The source note describes this as a signal-MC study using direct and resolved photon events, prompt and nonprompt D0 mesons, evaluated in a pT-reweighted sample combining minimum-pthat samples. The local contract names pthat minima `2`, `5`, and `8 GeV` for the official D0-filtered samples, and the workflow requires pthat stitching, D0 kinematic reweighting, and MC statistical uncertainties for efficiency maps.

The selected numerator must use the documented offline event-selection chain, including the vertex/PV requirement, vertex-count requirement, cluster-compatibility filter, ZDC topology/signal requirement, nominal HF rapidity-gap requirement, and event-quality/MET filter. The exact numerator logic must be tied to the same MC manifest and denominator definition.

## Verified Local Evidence

The required local references were inspected first:

- `master_agent/PLOT_AND_CHECK_MATRIX.md` places Figures 020-022 in the event-selection efficiency map/projection block.
- `master_agent/contracts/analysis_contract.yaml` defines the analysis D0 bins, event-selection ingredients, direct/resolved process IDs, official D0-filtered pthat samples, and reweighting/systematic requirements.
- `D0_analysis_note_extracted.txt` around Figure 022 identifies the plot as efficiency after all event selections in 2D generated-D0 kinematics with pT and y projections.
- `master_agent/TWIKI_DATASET_INVENTORY.md` lists accessible local-inventory MC skims, but only pthat0 D0/QCD skims are named there.
- Adjacent Figure 013-016 reports already found no local generated-D0 event-efficiency denominator product, no pthat stitching output, no D0 pT/y reweighting factors, and no threshold-dependent event-efficiency tables.
- Figure 010 verified that the checked pthat0 D0/QCD candidates have no entries with the nominal resolved-process label `ProcessID == 113`.
- Figure 018 records the same missing upstream products by canonical names: `mc_manifest.yaml`, `dataset_manifest.yaml`, `pthat_weights.csv`, `pthat_weight_table.csv`, `event_efficiency.csv`, `d0_efficiency.csv`, and reweighting sidecars.

The accessible Figure 001 MC sidecar confirms one readable signal-MC candidate:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

That file has `Tree` entries and useful branches such as `Gpt`, `Gy`, `Dgen`, `ProcessID`, `ZDCgammaN`, `ZDCNgamma`, `gapgammaN`, `gapNgamma`, `selectedVtxFilter`, `ClusterCompatibilityFilter`, `cscTightHalo2015Filter`, `nVtx`, `HFEMaxPlus`, and `HFEMaxMinus`. It is still not sufficient for Figure 022 because it is a single pthat0 prompt PhotonBeamA skim, not the stitched/reweighted pthat2/5/8 signal-MC population required by the note and workflow.

## CERN Availability Check

A bounded read-only `lxplus` check was run through:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

No ROOT files were copied locally.

The EOS group directory named by the local Twiki inventory was listed:

```text
/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb
```

Result summary:

- 13 top-level entries were returned.
- 12 names matched D0/GNucleus pthat naming.
- all matched names were `Pthat0`;
- no `Pthat2`, `Pthat5`, or `Pthat8` names were found.

Readable pthat0 files checked remotely included:

```text
Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2_Dpt-2.root
Dzero_260426-yrefmva_HiForest_260328_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_trkpt0p1_Drej-genmatched_Dpt-2.root
Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
Dzero_260311-ydiffmva_HiForest_260218_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
```

All readable checked files lacked explicit `eventWeight`, `weight`, `pthat`, and `Pthat` branches. The BeamB prompt and nonprompt pthat0 paths listed in the local inventory failed to open from the checked EOS URLs. A Vanderbilt parent-directory listing failed with authentication, so it did not provide a usable pthat2/5/8 manifest.

## Missing Requirement

The workspace and bounded CERN checks did not provide the real inputs needed for Figure 022:

- no verified signal-MC manifest resolving the pthat2/5/8 samples, beam directions, prompt/nonprompt categories, direct/resolved composition, event counts, cross sections, filter efficiencies, and file locations;
- no pthat stitching table or event weights for the official D0-filtered signal-MC samples;
- no nominal D0 pT/y reweighting factors for the pT-reweighted sample described by the note;
- no all-event-selection `event_efficiency.csv` or equivalent table containing weighted generated-D0 numerators and denominators by `(pT_gen, y_gen)`;
- no documented generated-D0 denominator product for the full no-selection signal-MC population;
- no documented all-selection numerator expression tied to the same denominator and MC manifest;
- no MC statistical uncertainty sidecar for the 2D map or projections;
- no verified complete prompt/nonprompt and beam-A/beam-B sample set.

## Why A Proxy Would Be Misleading

A plot built from only the accessible pthat0 PhotonBeamA skim would be an unstitched, unreweighted, single-sample result. It would not represent the pT-reweighted pthat2/5/8 signal-MC mixture described by the source note.

A plot built from reconstructed-candidate branches such as `Dpt`, `Dy`, or `Dgen` would mix event selection with D0 reconstruction, candidate preselection, generator matching, and skim filtering. Figure 022 requires an event-selection efficiency over generated leading-D0 kinematics, not a selected-candidate efficiency.

A plot built from `Gpt` and `Gy` in one selected skim would still omit the manifest, pthat stitching, normalization, beam-direction coverage, prompt/nonprompt mixture, resolved component, and reweighting definitions. It would be a useful exploratory check only after the official inputs exist, not a PASS-ready Figure 022 reproduction.

No proxy plot, maker script, PNG, PDF, CSV, or JSON sidecar was produced.

## Required To Complete

To make Figure 022 PASS-ready, provide or locate a real signal-MC efficiency input set with:

- a verified MC manifest for all signal samples used in the event-selection efficiency, including pthat2/5/8 files, prompt/nonprompt labels, photon-beam labels, process labels, generated/filtered event counts, cross sections, and filter efficiencies;
- pthat stitching weights and the nominal D0 pT/y reweighting factors;
- generated leading-D0 `pT` and `y` denominator information before event selections;
- selected-generated-D0 numerators after the full offline event-selection chain;
- bin definitions matching the Figure 022 map and projections;
- weighted numerator, weighted denominator, efficiency, and MC statistical uncertainty for every displayed 2D bin and projection bin;
- provenance showing numerator and denominator are drawn from the same stitched/reweighted signal-MC population.

Once those inputs exist, Figure 022 can be regenerated as a three-panel all-event-selection efficiency artifact with PNG/PDF outputs and CSV/JSON sidecars.
