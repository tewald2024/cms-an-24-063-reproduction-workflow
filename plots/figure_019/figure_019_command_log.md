# Figure 019 Command Log

Date: 2026-06-15

## Boundary Check

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Containment helper:

```text
./scripts/check_codex_containment.sh
```

Result:

```text
FAIL: this session can access paths outside the workspace.
```

Because the OS sandbox reported broader read access, all subsequent local reads and writes were kept inside the workspace by instruction. The only files written for this task are under `plots/figure_019/`.

## Requirement Discovery

Broad local workflow search:

```text
rg -n -S "Figure 019|Figure 19|Fig\\. 19|Fig 19|hadronic contamination|HYDJET|impact parameter|Ncoll|N_\\{coll\\}|N_coll|D0 embedding|selection efficiency" master_agent plots
```

Key evidence:

```text
master_agent/PLOT_AND_CHECK_MATRIX.md:14: Figure 19 is HYDJET or equivalent hadronic-contamination selection efficiency versus impact parameter and Ncoll.
master_agent/PLOT_AND_CHECK_MATRIX.md:68: HYDJET contamination estimate with uncertainty from impact-parameter spectrum and D0 cross-section assumptions.
master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md:62: HYDJET peripheral MC for hadronic contamination.
master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md:143: Estimate hadronic contamination with HYDJET peripheral MC.
```

Line-numbered requirement reads:

```text
nl -ba master_agent/PLOT_AND_CHECK_MATRIX.md | sed -n '1,75p'
nl -ba master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md | sed -n '140,160p;288,305p;556,568p;660,668p'
nl -ba master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md | sed -n '56,66p;106,116p;136,172p'
```

Interpreted result:

- Figure 019 must be computed from HYDJET or equivalent hadronic MC.
- The sample should be peripheral and preferably impact-parameter biased.
- The plotted quantities require generator impact parameter `b` and `Ncoll`.
- The contamination estimate is gated as a hadronic-MC event-selection/cutflow result, not a data or photonuclear-MC proxy.

Source-text reference, used only after local workflow files:

```text
nl -ba D0_analysis_note_extracted.txt | sed -n '1072,1140p'
```

Interpreted result:

- The two panels are selection efficiency versus impact parameter and versus `Ncoll`.
- The source reference describes a peripheral, impact-parameter-biased HYDJET setup and sequential selection stages through the final ZDC plus rapidity-gap condition.

No source prose or raster image was copied into the delivered artifact.

## Local Input Search

Search for HYDJET, hadronic-contamination, impact-parameter, and `Ncoll` inputs:

```text
rg -n -S "HYDJET|Hydjet|hydjet|hadronic.contamination|contamination|impact.?parameter|\\bb\\b|Ncoll|Npart|hiBin|hiNcoll|ncoll|collisions" .
```

Result summary:

- Matches were requirements text, prior notes, and the source-text extraction.
- No HYDJET sample path, manifest, cutflow table, `b` sidecar, or `Ncoll` sidecar was found.

Search for candidate files:

```text
rg --files . | rg -i '(hydjet|contamination|ncoll|impact|figure_019|mc_manifest|pthat|event_efficiency|efficiency|branch|skim|root|json|yaml|csv)$'
```

Result summary:

- Existing sidecars are for other figures, e.g. Figures 001, 006, 007, 008, and 009.
- No Figure 019 input table, HYDJET manifest, HYDJET sidecar, or hadronic-contamination efficiency product was found.

Search the audited signal-MC branch sidecar:

```text
rg -n -i "hydjet|impact|ncoll|npart|hibin|gen.*b|bgen|b_mc|ncollision|collision|event selection|ZDCgammaN|gapgammaN" plots/figure_001/figure_001_process_id_data.json plots/figure_001 plots/figure_00* master_agent
```

Result summary:

- The Figure 001 sidecar documents a prompt photonuclear D0 signal-MC skim.
- It contains selection/candidate branches such as `ZDCgammaN`, `gapgammaN`, `HFEMaxPlus`, `Dpt`, `Dy`, and `Dgen`.
- It does not document HYDJET, generator impact parameter `b`, or `Ncoll`.

## CERN-Side Availability Check

Command:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python actions:

```text
xrdfs root://eoscms.cern.ch ls /eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb
xrdfs root://eoscms.cern.ch ls /eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb
dasgoclient -query='dataset dataset=/*Hydjet*PbPb*5360*/*/*' -limit=20
dasgoclient -query='dataset dataset=/*HYDJET*PbPb*5360*/*/*' -limit=20
```

Output:

```text
== eos_forest2024_hydjet ==
NO_MATCHING_NAMES_IN_LISTING
RETURN_CODE: 0

== eos_forest2023_hydjet ==
NO_MATCHING_NAMES_IN_LISTING
RETURN_CODE: 0

== das_hydjet_5360 ==
Neither X509_USER_PROXY or X509_USER_KEY/X509_USER_CERT are set
In order to run please obtain valid proxy via "voms-proxy-init -voms cms -rfc"
and setup X509_USER_PROXY or setup X509_USER_KEY/X509_USER_CERT in your environment
RETURN_CODE: 15

== das_hydjet_5360_altcase ==
Neither X509_USER_PROXY or X509_USER_KEY/X509_USER_CERT are set
In order to run please obtain valid proxy via "voms-proxy-init -voms cms -rfc"
and setup X509_USER_PROXY or setup X509_USER_KEY/X509_USER_CERT in your environment
RETURN_CODE: 15
```

Interpretation:

- The EOS group directories named by the local Twiki inventory did not expose an immediately usable HYDJET-like input by name.
- DAS could not be queried in this session because a valid CMS proxy was unavailable.
- No ROOT file was copied locally.

## Output Decision

No PNG/PDF or maker script was produced because the required hadronic-MC geometry and selection-efficiency inputs are unavailable. The generated artifact is therefore the missing-input report:

```text
plots/figure_019/figure_019_missing_inputs.md
plots/figure_019/figure_019_command_log.md
```
