# Figure 006 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Generate all Figure 006 outputs:

```text
python3 plots/figure_006/make_figure_006.py
```

The script reads compact histograms from CERN through delegated credentials:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

No ROOT input file is copied locally.
