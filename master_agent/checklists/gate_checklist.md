# Gate Checklist

Use this checklist before declaring the analysis rebuild workflow ready to execute or before accepting a freshly written note.

## Source And Scope

- [ ] PDF checksum recorded.
- [ ] Text extraction checksum recorded.
- [ ] PDF declared as a requirements reference, not a prose source.
- [ ] `STANDALONE_ANALYSIS_BLUEPRINT.md` and `analysis_contract.yaml` contain enough detail to execute without opening the PDF.
- [ ] Figure inventory complete, expected 75 figures.
- [ ] Table inventory complete, expected 21 tables.
- [ ] Plot/check matrix complete.
- [ ] All equations/formulae inventoried.
- [ ] Ambiguity log created and assigned.
- [ ] Justification ledger created and assigned.

## External Inputs

- [ ] Data forests available and versioned.
- [ ] CMSSW releases and global tag pinned.
- [ ] Golden JSON and good-ZDC JSON available.
- [ ] brilcalc commands and normtags available.
- [ ] ZDC calibration constants available.
- [ ] Trigger bit names and L1 emulation code available.
- [ ] Official MC DAS paths resolved.
- [ ] Private MC samples resolved or declared unnecessary.
- [ ] FONLL code and input PDFs available.

## Forest To Skim

- [ ] `FOREST_TO_SKIM_WORKFLOW.md` acknowledged before any forest-derived analysis.
- [ ] `forest_to_skim_contract.yaml` loaded by the skimming agent.
- [ ] Source forest manifest created for data, control, signal MC, and HYDJET families.
- [ ] All `HIForward0` through `HIForward19` primary data forests accounted for or explicitly excluded.
- [ ] Obsolete `20260201Forest` and `Trig-2` products rejected.
- [ ] Skim configuration frozen before bulk production.
- [ ] Per-file job manifest records command, input, output, counts, logs, and status.
- [ ] Canonical data/control skims produced or blocked with precise reasons.
- [ ] Canonical signal-MC and HYDJET skims produced or blocked with precise reasons.
- [ ] Branch schema report covers trigger, ZDC, HF/PF gap, charged-particle, D0-candidate, and MC-truth groups.
- [ ] Generated-D0 denominator availability checked for MC event-efficiency tasks.
- [ ] Charged-hadron or selected-track `pT`/`eta` validation inputs checked for data/MC event-shape tasks.
- [ ] Online ZDC count and monitoring-bit availability checked for trigger turn-on tasks.
- [ ] Per-file skim validation passes before merging.
- [ ] Merged skim counts equal the sum of accepted per-file outputs.
- [ ] Optional micro-skims list accepted canonical parents and dropped branch groups.
- [ ] Output skim manifest marks every product as accepted canonical, accepted limited, candidate, or rejected.
- [ ] Limited products list downstream tasks allowed and blocked.

## Data And Luminosity

- [ ] Run range `374804-375746` reproduced.
- [ ] Runs before `374804` excluded for L1 jet threshold reason.
- [ ] Runs after `375746` excluded for ZDC monitoring/trigger reason.
- [ ] Final luminosity `1.34 nb^-1` reproduced.
- [ ] Luminosity uncertainty `6.4%` assigned.
- [ ] Trigger path luminosities and prescales reproduced.

## Trigger And Event Selection

- [ ] HLT paths match pT bins.
- [ ] ZDC online threshold validation reproduced.
- [ ] Leading-track trigger efficiency maps reproduced.
- [ ] Trigger correction variations reproduced.
- [ ] Trigger closure test passes.
- [ ] Offline ZDC signal formula reproduced.
- [ ] ZDC plus/minus thresholds reproduced.
- [ ] HF gap thresholds reproduced.
- [ ] HF gap threshold systematic variations reproduced.
- [ ] Hadronic contamination estimate reproduced.
- [ ] Added trigger, ZDC, HF-noise, and run-stability checks completed or explicitly deferred.
- [ ] Threshold and trigger choices have written justifications.

## D0 Yields

- [ ] Track selection reproduced.
- [ ] D0 topological cuts reproduced.
- [ ] Candidate mass preselection reproduced.
- [ ] Nominal fit model reproduced.
- [ ] Raw yield tables frozen.
- [ ] Fit p-value tables reproduced.
- [ ] Fit variation outputs available for systematics.
- [ ] Fit model and D0 selection choices have written justifications.
- [ ] Fit stability checks beyond the nominal postfit plots completed where needed.

## Efficiencies And Corrections

- [ ] Event selection efficiency maps reproduced.
- [ ] Acceptance times D0 efficiency maps reproduced.
- [ ] pthat stitching weights reproduced.
- [ ] FONLL/SoftQCD reweighting factors reproduced.
- [ ] Direct/resolved efficiency comparison reproduced.
- [ ] Prompt/non-prompt efficiency comparison reproduced.
- [ ] EM pileup correction reproduced.
- [ ] Efficiency and reweighting choices have written justifications.

## Cross Sections And Systematics

- [ ] Cross-section formula implemented from a single shared config.
- [ ] Branching fraction `3.947%` applied.
- [ ] Track uncertainty `4.6%` applied.
- [ ] Trigger uncertainty variations included.
- [ ] D0 selection variations included.
- [ ] MC reweighting variations included.
- [ ] Signal extraction variations included.
- [ ] `KK`/`pipi` reflection uncertainty `13%` included.
- [ ] Prompt fraction systematic included.
- [ ] Total systematics match quadrature of components.
- [ ] Results plots match frozen cross-section table.
- [ ] Every systematic source has a generated variation artifact or a documented external basis.
- [ ] Numbers registry complete for every scalar in the draft note.

## Theory And Note Assembly

- [ ] FONLL HERA validation reproduced.
- [ ] FONLL pp validation reproduced.
- [ ] UPC prediction tables produced.
- [ ] EMD correction applied to theory.
- [ ] Final data/theory comparison produced from frozen data table.
- [ ] Every final note figure/table comes from artifact registry.
- [ ] Every prose number verified against numbers registry.
- [ ] Captions audited for bin-label and trigger-label consistency.
- [ ] Final note written in original prose from generated artifacts.
- [ ] Prose originality audit passes against the PDF text extraction.
- [ ] Every major analysis choice has an explicit justification in the note.
