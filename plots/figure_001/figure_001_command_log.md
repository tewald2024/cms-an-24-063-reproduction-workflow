# Figure 001 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Generate all Figure 001 outputs:

```text
python3 plots/figure_001/make_figure_001.py
```

The script verifies and reads the MC skim through delegated CERN credentials:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote ROOT open statement:

```python
ROOT.TFile.Open("root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root", "READ")
```

No ROOT file is copied locally.
