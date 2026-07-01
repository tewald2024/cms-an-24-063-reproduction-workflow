# Figure 007 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Generate all Figure 007 outputs:

```text
python3 plots/figure_007/make_figure_007.py
```

Rerender from an existing real-data histogram sidecar when CERN remote access is temporarily unavailable:

```text
python3 plots/figure_007/make_figure_007.py --use-cache
```

The script reads compact histograms from CERN through delegated credentials:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

No ROOT input file is copied locally.
