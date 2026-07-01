# Figure 013 Missing Inputs

Date: 2026-06-15

## Outcome

MISSING INPUT: a faithful Figure 013 plot was not produced.

The local workflow files place Figures 011-018 in the trigger/event-selection block covering HF gap threshold scans, event-selection efficiency scans, direct/resolved gap efficiency, and data/MC multiplicity or track checks. The user-provided requirements context from the local source-PDF text extraction identifies Figure 013 specifically as an event-selection efficiency scan versus the HF Plus `Emax` rapidity-gap threshold for `gammaN` events, with the displayed generated-D0 bin around `2 < pT < 5 GeV/c` and `-1 < y < 1`.

## Requirement Interpreted For Reproduction

A faithful Figure 013 needs an MC efficiency, not a raw event-count scan. The required object is:

```text
efficiency(threshold) =
  selected generated-D0 count in the displayed gen pT/y bin and gammaN category
  /
  generated-D0 count in the same displayed gen pT/y bin and gammaN category
```

The scanned event-selection numerator must include the threshold-dependent HF Plus gap requirement, equivalent to requiring the event-side gap observable to be below each trial threshold. The local analysis contract gives the nominal HF Plus threshold as `9.2 GeV`, with low/high systematic thresholds `5.5 GeV` and `15.0 GeV`, and the standalone blueprint states that event-selection efficiency is computed from generated D0 pT/y bins after applying the MC pthat stitching and D0 reweighting machinery.

## Verified Local Inputs

The workspace contains enough information to identify the target and nearby style conventions:

- `master_agent/PLOT_AND_CHECK_MATRIX.md`
- `master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md`
- `master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md`
- `master_agent/TWIKI_DATASET_INVENTORY.md`
- `master_agent/contracts/analysis_contract.yaml`
- `plots/figure_008/`
- `plots/figure_009/`
- `plots/figure_001/figure_001_process_id_data.json`
- `plots/figure_010/figure_010_missing_inputs.md`
- `plots/figure_010/figure_010_command_log.md`

The accessible PhotonBeamA signal-MC skim already audited by Figure 001 is:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

The local Figure 001 branch-audit sidecar confirms that this skim contains event and reconstructed/matched-candidate branches useful for selected-candidate studies, including:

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

`Dgen` is recorded as `vector<int>`, consistent with a candidate-level generator-match indicator. The local branch sidecar does not show a documented generated-D0 denominator tree or standalone generated-D0 kinematic branches that would define the denominator for event-selection efficiency.

## Missing Requirement

The workspace does not contain the inputs or derived machinery needed to compute the Figure 013 efficiency:

- no verified `mc_manifest.yaml` or equivalent sample manifest resolving all signal-MC files, pthat bins, beam direction labels, event counts, cross sections, and filter efficiencies;
- no `pthat_weights.csv`, pthat stitching output, or D0 reweighting factors required by the workflow before efficiency scans;
- no `event_efficiency.csv` or derived event-efficiency table from which this one-bin threshold scan could be reproduced;
- no documented generator-level denominator definition for the displayed `2 < pT < 5 GeV/c`, `-1 < y < 1`, `gammaN` bin;
- no documented numerator expression tying generated D0s to threshold-dependent event selection without substituting reconstructed-candidate counts.

## Why A Proxy Would Be Misleading

A threshold scan such as:

```text
ZDCgammaN && HFEMaxPlus < threshold && Sum$(Dpt>2 && Dpt<5 && Dy>-1 && Dy<1) > 0
```

would use selected reconstructed D0 candidates or selected events from the skim. That is not the requested event-selection efficiency. It would conflate event-selection efficiency with reconstruction, candidate preselection, generator matching, trigger choices, and the skim's existing filtering. It would also omit the required generated-D0 denominator and the pthat/reweighting machinery called out by the local workflow.

Using the accessible `gapgammaN` boolean is also insufficient for this figure because it encodes one threshold choice, while Figure 013 scans the HF Plus `Emax` threshold continuously or in several trial values.

No raw event-count, data, EBX, or selected-candidate proxy was made.

## Required To Complete

To make Figure 013 PASS-ready, provide or locate real MC efficiency inputs with all of the following:

- a verified signal-MC manifest covering the relevant prompt/direct samples and any required pthat bins for the `2 < pT < 5 GeV/c`, `-1 < y < 1` gammaN bin;
- generator-level D0 pT and y branches or a documented generated-D0 denominator artifact;
- threshold-dependent event-selection numerator logic using `HFEMaxPlus` or equivalent PF-candidate gap variable, not only a fixed-threshold boolean;
- pthat stitching weights and any D0 pT/y reweighting factors used by the event-efficiency workflow;
- enough provenance to show that numerator and denominator are counted from the same MC population.

Once those inputs are available, Figure 013 can be regenerated as an efficiency-versus-HF-Plus-threshold curve with statistical uncertainties and the nominal `9.2 GeV` threshold marked.
