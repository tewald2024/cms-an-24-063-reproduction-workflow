# Figure 011 Command Log

Date: 2026-06-15

Workspace:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

## Commands Run

Confirm workspace:

```text
pwd
```

Search local workflow files and nearby PASS plots for Figure 011 and HF-gap requirements:

```text
rg -n "Figure 011|figure_011|Fig(ure)?\.? ?11|011|HF gap|gap threshold|threshold scan|event-selection efficiency|direct/resolved|multiplicity|track" master_agent/PLOT_AND_CHECK_MATRIX.md master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md master_agent/TWIKI_DATASET_INVENTORY.md master_agent/contracts/analysis_contract.yaml plots/figure_008 plots/figure_009
```

List nearby PASS figure artifacts for style and validation conventions:

```text
find plots/figure_008 plots/figure_009 -maxdepth 2 -type f
```

Check whether Figure 011 artifacts already exist:

```text
find plots/figure_011 -maxdepth 2 -type f
```

Result:

```text
find: plots/figure_011: No such file or directory
```

Read the plot matrix and event-selection workflow sections:

```text
sed -n '1,120p' master_agent/PLOT_AND_CHECK_MATRIX.md
sed -n '130,180p' master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
sed -n '280,330p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '1,230p' master_agent/contracts/analysis_contract.yaml
```

Search the local source-text extraction only as requirements context:

```text
rg -n "Figure 11|Fig\. 11|Fig 11|figure 11|figure_011|HF threshold|HF gap threshold|thresholds? .*HF|rapidity gap threshold|gap threshold scan" .
```

Read the local requirements-only context around the Figure 011-014 HF threshold scans:

```text
sed -n '730,805p' D0_analysis_note_extracted.txt
sed -n '805,900p' D0_analysis_note_extracted.txt
sed -n '900,980p' D0_analysis_note_extracted.txt
```

Read the local dataset inventory and existing data/plot validation files:

```text
sed -n '1,180p' master_agent/TWIKI_DATASET_INVENTORY.md
sed -n '1,220p' plots/figure_008/make_figure_008.py
sed -n '1,180p' plots/figure_009/make_figure_009.py
sed -n '1,220p' plots/figure_010/figure_010_missing_inputs.md
sed -n '1,220p' plots/data_plot_001/data_plot_001_validation.md
```

Search for local upstream corrected-cross-section ingredients:

```text
rg -n "corrected cross section|cross section|event efficiency|Event Efficiency|threshold|raw yield|Nraw|alpha_times|acceptance|efficiency" master_agent D0_analysis_note_extracted.txt plots/figure_0*
```

Read the workflow's raw-yield, efficiency, and cross-section formula sections:

```text
sed -n '360,430p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '440,480p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
sed -n '780,825p' master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
```

Check for expected local correction/yield/cross-section sidecars:

```text
find . -path './plots/figure_011' -prune -o -type f \( -name '*eff*.csv' -o -name '*eff*.json' -o -name '*yield*.csv' -o -name '*yield*.json' -o -name '*cross*.csv' -o -name '*cross*.json' -o -name '*trigger*.csv' -o -name '*trigger*.json' -o -name '*lumi*.csv' -o -name '*lumi*.json' \) -print
```

Result:

```text
(no files found)
```

Check all existing structured plot sidecars:

```text
find . -path './plots/figure_011' -prune -o -maxdepth 4 -type f \( -name '*.csv' -o -name '*.json' -o -name '*.yaml' -o -name '*.yml' \) -print
```

Result: only contract files and existing artifacts for other figures were found; no raw-yield, efficiency, trigger-correction, EM-pileup, final-cross-section, or numbers-registry sidecar needed for Figure 011 was present.

Create the Figure 011 output directory:

```text
mkdir -p plots/figure_011
```

## CERN Data Access

No CERN ROOT extraction command was run specifically for Figure 011 after the missing corrected-cross-section ingredient check, because local PASS artifacts had already verified that the reduced data skim is readable and contains D0 candidate and HF `Emax` branches. Reading the ROOT file again would only support an event-count or candidate-count threshold proxy, which is not a faithful corrected-cross-section scan.

The exact accessible data path documented by nearby PASS artifacts is:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

## Decision

Figure 011 was marked missing-input because the workspace lacks the threshold-dependent raw-yield fits and correction tables needed to compute the corrected cross section. No proxy plot was made.
