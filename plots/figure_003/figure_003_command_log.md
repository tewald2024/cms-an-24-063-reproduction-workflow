# Figure 003 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Branch audit of the preferred 2023 D0 skim:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch 'python3 - <<PY
import ROOT
ROOT.gROOT.SetBatch(True)
path="root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root"
f=ROOT.TFile.Open(path)
t=f.Get("Tree")
patterns=["ZDC","zdc","L1","l1","Trig","trig","HLT","hlt","bit","Bit","sum","Sum","online","Online","ZDCP","ZDCM"]
for b in t.GetListOfBranches():
    n=b.GetName()
    if any(p in n for p in patterns):
        print(n, b.GetClassName(), b.GetTitle())
PY'
```

Branch audit of the ZeroBias and EmptyBX control skims:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch 'python3 - <<PY
import ROOT
ROOT.gROOT.SetBatch(True)
paths=[
("ZeroBias", "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIPhysicsRawPrime0-5_HIRun2023A_ZB_374970.root"),
("EmptyBX", "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_HiForest_260218_HIEmptyBX_HIRun2023A_PromptReco_v2.root"),
]
patterns=["ZDC","zdc","L1","l1","Trig","trig","HLT","hlt","bit","Bit","sum","Sum","online","Online","ZDCP","ZDCM"]
for label,path in paths:
    print("===", label, path)
    f=ROOT.TFile.Open(path)
    print("open", bool(f and not f.IsZombie()))
    if not f or f.IsZombie():
        continue
    for key in f.GetListOfKeys():
        obj=key.ReadObj()
        if obj.InheritsFrom("TTree"):
            print("TREE", obj.GetName(), int(obj.GetEntries()))
            for b in obj.GetListOfBranches():
                n=b.GetName()
                if any(p in n for p in patterns):
                    print(n, b.GetClassName(), b.GetTitle())
PY'
```

Local workspace search for candidate L1 monitoring inputs:

```text
rg -n "375002|Trigger Bit 448|Trigger Bit 450|ZDCP22|ZDCM22|monitoring seeds|L1Ntuple|uGT|L1 ntuple|ZDC Plus 22|ZDC Minus 22" . -g '!D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf' -g '!plots/**'
```

