# Figure 004 Command Log

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

Original-document requirement check:

```text
sed -n '460,486p' D0_analysis_note_extracted.txt
```

Contract threshold check:

```text
sed -n '50,76p' master_agent/contracts/analysis_contract.yaml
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

