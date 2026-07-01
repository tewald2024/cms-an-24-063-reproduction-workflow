# Figure 009 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Generate all Figure 009 outputs:

```text
python3 plots/figure_009/make_figure_009.py
```

The script reads compact histograms from CERN through delegated credentials:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote ROOT input:

```python
ROOT.TFile.Open("root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIEmptyBX_HIRun2023A_PromptReco_v2.root", "READ")
```

No ROOT input file is copied locally.
