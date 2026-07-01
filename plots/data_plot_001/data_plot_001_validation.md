# Data Plot 001 Validation

Date: 2026-06-15

## Output Status

PASS: `data_plot_001_inclusive_d0_mass.png` and `data_plot_001_inclusive_d0_mass.pdf` were produced from values read from a real ROOT input file.

No source-document image or source-document plot was copied. No source PDF or extracted source text was opened or used.

## Input

Exact input path:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root
```

Input kind:

```text
preferred merged/reduced skim
```

The obsolete `20260201Forest` and `Trig-2` candidates were not used.

## Access Commands

Command used to verify the preferred file:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch 'eos root://eoscms.cern.ch stat /eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root'
```

Command used to open the file:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python open statement:

```python
ROOT.TFile.Open("root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root", "READ")
```

Exact command used to produce the plot:

```text
python3 plots/data_plot_001/make_data_plot_001.py
```

The plotting driver runs this remote extraction command without copying the ROOT file:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

## Tree And Branch Discovery

ROOT tree name:

```text
Tree
```

Tree entries:

```text
54386911
```

Tree metadata from ROOT key listing:

```text
{"entries": 54386911, "name": "Tree", "title": "Tree for UPC Dzero analysis (V8)"}
```

Mass branch used:

```text
Dmass
```

pT branch used:

```text
Dpt
```

Rapidity branch used:

```text
Dy
```

Eta branch availability:

```text
None
```

Discovered branches:

- `Run`: `Run/I`
- `Event`: `Event/L`
- `Lumi`: `Lumi/I`
- `ProcessID`: `ProcessID/I`
- `clusComp_nPixHits`: `clusComp_nPixHits/I`
- `clusComp_quality`: `clusComp_quality/D`
- `VX`: `VX/F`
- `VY`: `VY/F`
- `VZ`: `VZ/F`
- `nVtx`: `nVtx/I`
- `isL1ZDCOr`: `isL1ZDCOr/O`
- `isL1ZDCXORJet8`: `isL1ZDCXORJet8/O`
- `isL1ZDCXORJet12`: `isL1ZDCXORJet12/O`
- `isL1ZDCXORJet16`: `isL1ZDCXORJet16/O`
- `isZeroBias`: `isZeroBias/O`
- `selectedBkgFilter`: `selectedBkgFilter/O`
- `selectedVtxFilter`: `selectedVtxFilter/O`
- `ClusterCompatibilityFilter`: `ClusterCompatibilityFilter/O`
- `cscTightHalo2015Filter`: `cscTightHalo2015Filter/O`
- `ZDCgammaN`: `ZDCgammaN/O`
- `ZDCNgamma`: `ZDCNgamma/O`
- `gapgammaN`: `gapgammaN/O`
- `gapNgamma`: `gapNgamma/O`
- `gammaN`: `vector<bool>` (`gammaN`)
- `Ngamma`: `vector<bool>` (`Ngamma`)
- `ZDCsumPlus`: `ZDCsumPlus/F`
- `ZDCsumMinus`: `ZDCsumMinus/F`
- `HFEMaxPlus`: `HFEMaxPlus/F`
- `HFEMaxPlus_forest`: `HFEMaxPlus_forest/F`
- `HFEMaxPlus_eta5`: `HFEMaxPlus_eta5/F`
- `HFEMaxPlus_pt0p1`: `HFEMaxPlus_pt0p1/F`
- `HFEMaxMinus`: `HFEMaxMinus/F`
- `HFEMaxMinus_forest`: `HFEMaxMinus_forest/F`
- `HFEMaxMinus_eta5`: `HFEMaxMinus_eta5/F`
- `HFEMaxMinus_pt0p1`: `HFEMaxMinus_pt0p1/F`
- `nTrackInAcceptanceHP`: `nTrackInAcceptanceHP/I`
- `Dsize`: `Dsize/I`
- `Dpt`: `vector<float>` (`Dpt`)
- `Dy`: `vector<float>` (`Dy`)
- `Dmass`: `vector<float>` (`Dmass`)
- `Dtrk1Pt`: `vector<float>` (`Dtrk1Pt`)
- `Dtrk1PtErr`: `vector<float>` (`Dtrk1PtErr`)
- `Dtrk1Eta`: `vector<float>` (`Dtrk1Eta`)
- `Dtrk1MassHypo`: `vector<float>` (`Dtrk1MassHypo`)
- `Dtrk1PixelHit`: `vector<float>` (`Dtrk1PixelHit`)
- `Dtrk1StripHit`: `vector<float>` (`Dtrk1StripHit`)
- `Dtrk1P`: `vector<float>` (`Dtrk1P`)
- `Dtrk2Pt`: `vector<float>` (`Dtrk2Pt`)
- `Dtrk2PtErr`: `vector<float>` (`Dtrk2PtErr`)
- `Dtrk2Eta`: `vector<float>` (`Dtrk2Eta`)
- `Dtrk2MassHypo`: `vector<float>` (`Dtrk2MassHypo`)
- `Dtrk2PixelHit`: `vector<float>` (`Dtrk2PixelHit`)
- `Dtrk2StripHit`: `vector<float>` (`Dtrk2StripHit`)
- `Dtrk2P`: `vector<float>` (`Dtrk2P`)
- `Dchi2cl`: `vector<float>` (`Dchi2cl`)
- `DsvpvDistance`: `vector<float>` (`DsvpvDistance`)
- `DsvpvDisErr`: `vector<float>` (`DsvpvDisErr`)
- `DsvpvDistance_2D`: `vector<float>` (`DsvpvDistance_2D`)
- `DsvpvDisErr_2D`: `vector<float>` (`DsvpvDisErr_2D`)
- `Dip3D`: `vector<float>` (`Dip3D`)
- `Dip3derr`: `vector<float>` (`Dip3derr`)
- `Dalpha`: `vector<float>` (`Dalpha`)
- `Ddtheta`: `vector<float>` (`Ddtheta`)
- `DpassCut23PAS`: `vector<bool>` (`DpassCut23PAS`)
- `DpassCut23LowPt`: `vector<bool>` (`DpassCut23LowPt`)
- `DpassCut23PASSystDsvpvSig`: `vector<bool>` (`DpassCut23PASSystDsvpvSig`)
- `DpassCut23PASSystDtrkPt`: `vector<bool>` (`DpassCut23PASSystDtrkPt`)
- `DpassCut23PASSystDalpha`: `vector<bool>` (`DpassCut23PASSystDalpha`)
- `DpassCut23PASSystDchi2cl`: `vector<bool>` (`DpassCut23PASSystDchi2cl`)
- `DpassCutNominal`: `vector<bool>` (`DpassCutNominal`)
- `DpassCutLoose`: `vector<bool>` (`DpassCutLoose`)
- `DpassCutSystDsvpvSig`: `vector<bool>` (`DpassCutSystDsvpvSig`)
- `DpassCutSystDtrkPt`: `vector<bool>` (`DpassCutSystDtrkPt`)
- `DpassCutSystDalpha`: `vector<bool>` (`DpassCutSystDalpha`)
- `DpassCutSystDalphaDdtheta`: `vector<bool>` (`DpassCutSystDalphaDdtheta`)
- `DpassCutSystDdtheta`: `vector<bool>` (`DpassCutSystDdtheta`)
- `DpassCutSystDchi2cl`: `vector<bool>` (`DpassCutSystDchi2cl`)
- `DisSignalCalc`: `vector<bool>` (`DisSignalCalc`)
- `DisSignalCalcPrompt`: `vector<bool>` (`DisSignalCalcPrompt`)
- `DisSignalCalcFeeddown`: `vector<bool>` (`DisSignalCalcFeeddown`)

## Candidate Reading And Selection

Total entries in the tree:

```text
54386911
```

Number of D0 candidates read:

```text
332828
```

Number of candidates passing the plotted selection:

```text
65497
```

TTree::Draw return value:

```text
65497
```

Selection expression:

```text
(Dmass >= 1.7) && (Dmass <= 2) && (Dpt >= 2.0) && (Dpt < 12.0) && (abs(Dy) < 2.0)
```

Applied cuts:

```text
1.70 <= Dmass <= 2.00 GeV
2 <= Dpt < 12 GeV
|Dy| < 2
```

No final D0 topological cuts were applied by this plotting driver. The plot uses the existing skim content as the baseline plus only the mass, pT, and rapidity requirements above.

## Histogram

Binning:

```text
60 bins from 1.70 to 2.00 GeV, width 0.005 GeV
```

Vertical guide marker:

```text
m(D0) = 1.86484 GeV
```

Histogram bin counts:

```json
[1278.0, 1223.0, 1239.0, 1248.0, 1288.0, 1245.0, 1201.0, 1219.0, 1169.0, 1221.0, 1140.0, 1152.0, 1176.0, 1174.0, 1121.0, 1081.0, 1145.0, 1228.0, 1149.0, 1073.0, 1130.0, 1092.0, 1089.0, 1075.0, 1110.0, 1087.0, 1116.0, 1114.0, 1229.0, 1197.0, 1268.0, 1283.0, 1407.0, 1343.0, 1258.0, 1188.0, 1127.0, 1096.0, 1093.0, 1025.0, 993.0, 1014.0, 911.0, 963.0, 984.0, 942.0, 957.0, 934.0, 900.0, 906.0, 940.0, 912.0, 944.0, 927.0, 852.0, 868.0, 886.0, 867.0, 817.0, 883.0]
```

## Remote Command Output Notes

The CERN SSH shell prints this startup warning before command output:

```text
bash: /afs/cern.ch/user/t/tewaldjr/.bashrc: Permission denied
```

The warning is unrelated to the ROOT file read; the EOS stat and ROOT open commands succeeded after Kerberos authentication.

Remote extraction stdout was captured and parsed using `JSON_RESULT_START` / `JSON_RESULT_END` markers. Remote stderr:

```text
(empty)
```
