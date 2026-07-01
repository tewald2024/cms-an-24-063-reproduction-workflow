# Figure 010 Command Log

Date: 2026-06-15

Working directory:

```text
/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis
```

## Requirement Discovery

Local workflow search:

```text
rg -n "Figure 010|Figure 10|Fig\\. 10|figure_010|Emax|direct|resolved|event-shape|gap|EBX|noise" master_agent/PLOT_AND_CHECK_MATRIX.md master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md master_agent/TWIKI_DATASET_INVENTORY.md master_agent/contracts/analysis_contract.yaml
```

Result: `master_agent/PLOT_AND_CHECK_MATRIX.md` assigns Figures 008-010 to gap pass/fail event-shape checks, EBX HF noise, and direct/resolved MC `Emax` distributions.

PDF text tools attempted:

```text
pdftotext master_agent/D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf - | rg -n -C 3 "Figure 10|Fig\\. 10|Emax|E_max|E_{max}|HF.*max|max.*HF|direct|resolved"
```

Result: failed because `pdftotext` was not installed; the regex also treated `{max}` as a quantifier.

```text
pdfinfo master_agent/D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf
```

Result: failed because `pdfinfo` was not installed.

```text
python3 -c 'import re, sys; from pypdf import PdfReader; p="master_agent/D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf"; r=PdfReader(p); pat=re.compile(r"Figure 10|Fig\. 10|Emax|E_max|E\\s*max|HF.*max|max.*HF|direct|resolved", re.I); ...'
```

Result: failed with `ModuleNotFoundError: No module named 'pypdf'`.

Fallback PDF string search:

```text
strings -n 5 master_agent/D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf | rg -n -i "figure 10|fig\\. 10|emax|e_max|direct|resolved|hf|max"
```

Result: found embedded plot/source names in the Figure 008-010 region, including `canvasPFHFMax.pdf`, `canvasPFHFMaxCum.pdf`, and HF systematic plot paths.

Fallback compressed-stream inspection:

```text
python3 -c 'import re,zlib; data=open("master_agent/D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf","rb").read(); ...'
```

Result: recovered the requirements-level identity of Section 5.3.2 and Figure 010 as an `Emax` comparison for direct and resolved signal MC in gamma-N events. No source raster image was copied.

## Verified D0-Filtered MC Check

Input path checked:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

Initial exploratory command:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python attempted multiple `TTree.GetEntries(...)` queries, including:

```python
t.GetEntries("ProcessID==281||ProcessID==282||ProcessID==283||ProcessID==284")
t.GetEntries("ProcessID==113")
t.GetEntries("ZDCgammaN&&(ProcessID==281||ProcessID==282||ProcessID==283||ProcessID==284)")
t.GetEntries("ZDCgammaN&&ProcessID==113")
t.GetEntries("ZDCgammaN&&(ProcessID==281||ProcessID==282||ProcessID==283||ProcessID==284)&&Sum$(Dpt>5&&Dpt<8&&Dy>-1&&Dy<0)>0")
t.GetEntries("ZDCgammaN&&ProcessID==113&&Sum$(Dpt>5&&Dpt<8&&Dy>-1&&Dy<0)>0")
```

Result: stopped after the D0-vector scans ran too long.

Faster process-ID check:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python:

```python
import json
import ROOT
ROOT.gROOT.SetBatch(True)
ROOT.EnableImplicitMT(4)
path = "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root"
df = ROOT.RDataFrame("Tree", path)
direct = "(ProcessID==281||ProcessID==282||ProcessID==283||ProcessID==284)"
result = {
    "entries": int(df.Count().GetValue()),
    "direct": int(df.Filter(direct).Count().GetValue()),
    "resolved": int(df.Filter("ProcessID==113").Count().GetValue()),
}
print(json.dumps(result, sort_keys=True))
```

Output:

```json
{"direct": 19781274, "entries": 48043545, "resolved": 0}
```

Conclusion: the verified D0-filtered PhotonBeamA MC input is direct-only for the Figure 010 process-ID categories.

## Unverified Inclusive/QCD MC Probe

Candidate paths from `master_agent/TWIKI_DATASET_INVENTORY.md`:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_prompt_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
```

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260311-ydiffmva_HiForest_260218_GNucleus-QCD-PhotonBeamA_Bin-Pthat0_Dpt-2.root
```

Command started:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python attempted to open each path, verify required branches, and count direct/resolved process IDs with ROOT RDataFrame.

Result: no output before the status checkpoint. The remote process was interrupted with Ctrl-C and no Figure 010 plot was produced from these unverified inputs.

## Main-Lane QCD Verification

After `lxplus.cern.ch` was confirmed reachable again, a focused read-only retry was run on the same two QCD candidates:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python attempted to:

```python
for path in qcd_candidate_paths:
    f = ROOT.TFile.Open(path, "READ")
    t = f.Get("Tree")
    check required branches: ProcessID, HFEMaxPlus, HFEMaxMinus, ZDCgammaN, ZDCNgamma, Dpt, Dy
    fill TH1D("ProcessID") and count IDs 281-284 and 113
```

Initial capped scan over the first `2,000,000` entries per QCD file:

```json
[
  {
    "key": "prompt_qcd",
    "entries": 391875820,
    "scan_entries": 2000000,
    "direct_281_284": 816743,
    "resolved_113": 0,
    "gammaN_direct_d0bin": 457,
    "gammaN_resolved_d0bin": 0
  },
  {
    "key": "inclusive_qcd",
    "entries": 199929265,
    "scan_entries": 2000000,
    "direct_281_284": 39087,
    "resolved_113": 0,
    "gammaN_direct_d0bin": 23,
    "gammaN_resolved_d0bin": 0
  }
]
```

Full-file scalar `ProcessID` count:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -u -
```

Remote Python used `ROOT.RDataFrame` with implicit MT and counted:

```python
df.Filter("ProcessID==113").Count()
df.Filter("ProcessID==281||ProcessID==282||ProcessID==283||ProcessID==284").Count()
```

Output:

```json
{"direct_281_284": 160067274, "entries": 391875820, "key": "prompt_qcd", "resolved_113": 0, "seconds": 386.655}
{"direct_281_284": 3924847, "entries": 199929265, "key": "inclusive_qcd", "resolved_113": 0, "seconds": 230.452}
```

Conclusion: both QCD candidates are readable and have the required branches, but both have zero entries with the nominal resolved-process ID `113`.
