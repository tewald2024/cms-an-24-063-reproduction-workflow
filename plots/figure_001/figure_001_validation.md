# Figure 001 Validation

Date: 2026-06-15

## Output Status

PASS: `figure_001_direct_photoproduction_process_id.png` and `figure_001_direct_photoproduction_process_id.pdf` were generated from code.

The schematic panel was drawn from ROOT primitives. No source-document raster image, caption, or prose was copied.

## MC Input

MC sample path:

```text
root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root
```

DAS name:

```text
/prompt-GNucleusToD0-PhotonBeamA_Bin-Pthat0_Fil-Kpi_UPC_5p36TeV_pythia8-evtgen/HINPbPbWinter24MiniAOD-NoPU_UPC_UPC_141X_mcRun3_2024_realistic_HI_v14-v2/MINIAODSIM
```

Generator campaign:

```text
HINPbPbWinter24MiniAOD-NoPU_UPC_UPC_141X_mcRun3_2024_realistic_HI_v14-v2
```

Sample label:

```text
prompt-GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2
```

Generator hard-scale setting used in this available sample:

```text
pThatMin = 0 GeV/c
```

The prompt preferred `pThatMin = 50 GeV/c` if available. No verified pThatMin=50 local/manifest input was present in this workspace, so the accessible official `PhotonBeamA_Bin-Pthat0` direct-photon sample from the Twiki inventory was used and the difference is stated on the figure.

Beam direction:

```text
PhotonBeamA
```

## Branch Discovery

Tree name:

```text
Tree
```

Event count read from tree:

```text
48043545
```

Process-ID branch used:

```text
ProcessID
```

Number of branches discovered:

```text
107
```

## Process-ID Histogram

Visible process-ID range:

```text
270 to 300, one process-ID unit per bin
```

Events in plotted range:

```text
19781274
```

Nonzero process IDs in plotted range:

```json
{"281": 122985, "282": 18031677, "283": 5481, "284": 1621131}
```

Direct beam-A IDs from the analysis contract:

```text
[281, 282, 283, 284]
```

Direct beam-B IDs from the analysis contract:

```text
[271, 272, 273, 274]
```

Resolved nominal process ID from the analysis contract:

```text
113
```

Process-ID definition source:

```text
master_agent/contracts/analysis_contract.yaml
```

Fraction of plotted-range events in beam-A direct IDs `281-284`:

```text
1.000000
```

Fraction of all tree entries in beam-A direct IDs `281-284` within the plotted range:

```text
0.411736
```

At least one expected direct-process ID is populated. The populated IDs are all within the beam-A direct set `281-284`.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_001/make_figure_001.py
```

Remote extraction command used inside the script:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote ROOT open statement:

```python
ROOT.TFile.Open("root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root", "READ")
```

Remote stderr:

```text
Rerendered from existing process-ID sidecar; no remote command was run for this render.
```
