# Figure 008 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Local requirements files inspected before implementation:

```text
master_agent/PLOT_AND_CHECK_MATRIX.md
master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
master_agent/TWIKI_DATASET_INVENTORY.md
master_agent/contracts/analysis_contract.yaml
plots/figure_006/make_figure_006.py
plots/figure_007/make_figure_007.py
plots/figure_001/figure_001_process_id_data.json
```

Attempted source-PDF text helper:

```text
pdftotext master_agent/D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf -
```

Result: `pdftotext` was not installed. The Figure 008 intent was resolved from the local matrix and blueprint instead: gap pass/fail event-shape checks.

Generate all Figure 008 outputs:

```text
python3 plots/figure_008/make_figure_008.py
```

The script reads compact histograms from CERN through delegated credentials:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote ROOT input:

```python
ROOT.TFile.Open("root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root", "READ")
```

No ROOT input file is copied locally.
