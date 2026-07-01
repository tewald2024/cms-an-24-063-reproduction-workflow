# Figure 005 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Original-document requirement check:

```text
sed -n '486,536p' D0_analysis_note_extracted.txt
```

Branch audit of the reduced D0 and ZeroBias skims:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch 'python3 - <<PY
import ROOT
ROOT.gROOT.SetBatch(True)
paths=[
("D0Reduced", "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root"),
("ZeroBias", "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIPhysicsRawPrime0-5_HIRun2023A_ZB_374970.root"),
]
patterns=["lead","Lead","trk","Trk","track","Track","jet","Jet","eta","Eta","pt","Pt","L1","l1","emul","Emul","pass","Pass"]
for label,path in paths:
    print("===", label)
    f=ROOT.TFile.Open(path)
    print("open", bool(f and not f.IsZombie()))
    if not f or f.IsZombie():
        continue
    t=f.Get("Tree")
    print("entries", int(t.GetEntries()))
    for b in t.GetListOfBranches():
        n=b.GetName()
        if any(p in n for p in patterns):
            print(n, b.GetClassName(), b.GetTitle())
PY'
```

