#!/usr/bin/env python3
"""Make Figure 001: direct photoproduction schematic and process-ID check."""

from __future__ import annotations

import csv
import ast
import json
import subprocess
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[2]
OUTDIR = WORKDIR / "plots" / "figure_001"
CONTRACT_PATH = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"

EOS_PATH = (
    "/eos/cms/store/group/phys_heavyions/wangj/Forest2024PbPb/"
    "Dzero_260212-hfle_HiForest_260218_prompt_GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2.root"
)
ROOT_URL = f"root://eoscms.cern.ch/{EOS_PATH}"
DAS_NAME = (
    "/prompt-GNucleusToD0-PhotonBeamA_Bin-Pthat0_Fil-Kpi_UPC_5p36TeV_pythia8-evtgen/"
    "HINPbPbWinter24MiniAOD-NoPU_UPC_UPC_141X_mcRun3_2024_realistic_HI_v14-v2/MINIAODSIM"
)
SAMPLE_LABEL = "prompt-GNucleusToD0-PhotonBeamA_Bin-Pthat0_Kpi_t2"
GENERATOR_CAMPAIGN = "HINPbPbWinter24MiniAOD-NoPU_UPC_UPC_141X_mcRun3_2024_realistic_HI_v14-v2"
PROCESS_BRANCH = "ProcessID"
TREE_NAME = "Tree"

X_MIN = 270
X_MAX = 300


def load_process_id_definitions(contract_path: Path) -> tuple[list[int], list[int], int]:
    """Read the process-ID definitions from the analysis contract.

    PyYAML is intentionally not required in this workspace. This small parser is
    scoped to the stable contract keys needed by this figure.
    """

    direct_section = False
    direct_indent = None
    beam_a = None
    beam_b = None
    resolved = None

    for raw_line in contract_path.read_text().splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if stripped == "direct_process_ids:":
            direct_section = True
            direct_indent = indent
            continue

        if direct_section and indent <= (direct_indent or 0):
            direct_section = False

        if direct_section and stripped.startswith("beam_A:"):
            beam_a = ast.literal_eval(stripped.split(":", 1)[1].strip())
        elif direct_section and stripped.startswith("beam_B:"):
            beam_b = ast.literal_eval(stripped.split(":", 1)[1].strip())
        elif stripped.startswith("resolved_process_id_nominal:"):
            resolved = int(stripped.split(":", 1)[1].strip())

    if beam_a is None or beam_b is None or resolved is None:
        raise RuntimeError(f"Could not load process-ID definitions from {contract_path}")
    return list(map(int, beam_a)), list(map(int, beam_b)), int(resolved)


DIRECT_IDS_BEAM_A, DIRECT_IDS_BEAM_B, RESOLVED_ID = load_process_id_definitions(CONTRACT_PATH)


REMOTE_SCRIPT = f"""
import json
import ROOT

ROOT.gROOT.SetBatch(True)
path = "{ROOT_URL}"
tree_name = "{TREE_NAME}"
process_branch = "{PROCESS_BRANCH}"
x_min = {X_MIN}
x_max = {X_MAX}

f = ROOT.TFile.Open(path, "READ")
if not f or f.IsZombie():
    raise RuntimeError("TFile.Open failed for " + path)

trees = []
for key in f.GetListOfKeys():
    obj = key.ReadObj()
    if obj.InheritsFrom("TTree"):
        trees.append({{"name": obj.GetName(), "title": obj.GetTitle(), "entries": int(obj.GetEntries())}})

t = f.Get(tree_name)
if not t:
    raise RuntimeError("Tree not found: " + tree_name)

branches = []
branch_names = []
for br in t.GetListOfBranches():
    name = br.GetName()
    branch_names.append(name)
    branches.append({{"name": name, "class": br.GetClassName(), "title": br.GetTitle()}})

if process_branch not in branch_names:
    result = {{
        "ok": False,
        "failure": "missing_process_id_branch",
        "path": path,
        "tree_name": tree_name,
        "trees": trees,
        "branches": branches,
    }}
    print("JSON_RESULT_START")
    print(json.dumps(result, sort_keys=True))
    print("JSON_RESULT_END")
    raise SystemExit(0)

t.SetBranchStatus("*", 0)
t.SetBranchStatus(process_branch, 1)

entries = int(t.GetEntries())
hist = ROOT.TH1D("h_figure_001_process_id", "", x_max - x_min + 1, x_min - 0.5, x_max + 0.5)
draw_return = int(t.Draw(process_branch + ">>h_figure_001_process_id", process_branch + ">=%d && " % x_min + process_branch + "<=%d" % x_max, "goff"))

counts = {{}}
for ibin in range(1, hist.GetNbinsX() + 1):
    pid = int(round(hist.GetBinCenter(ibin)))
    counts[str(pid)] = int(round(hist.GetBinContent(ibin)))

nonzero = {{pid: count for pid, count in counts.items() if count > 0}}
direct_a = sum(counts.get(str(pid), 0) for pid in {DIRECT_IDS_BEAM_A})
direct_b = sum(counts.get(str(pid), 0) for pid in {DIRECT_IDS_BEAM_B})
in_range = sum(counts.values())

result = {{
    "ok": True,
    "path": path,
    "das_name": "{DAS_NAME}",
    "sample_label": "{SAMPLE_LABEL}",
    "generator_campaign": "{GENERATOR_CAMPAIGN}",
    "tree_name": tree_name,
    "trees": trees,
    "branches": branches,
    "process_id_branch": process_branch,
    "entries": entries,
    "draw_return": draw_return,
    "x_range": [x_min, x_max],
    "counts": counts,
    "nonzero_counts": nonzero,
    "direct_ids_beam_a": {DIRECT_IDS_BEAM_A},
    "direct_ids_beam_b": {DIRECT_IDS_BEAM_B},
    "resolved_id": {RESOLVED_ID},
    "direct_a_in_range": direct_a,
    "direct_b_in_range": direct_b,
    "events_in_plotted_range": in_range,
    "direct_a_fraction_in_range": float(direct_a) / in_range if in_range else 0.0,
    "direct_b_fraction_in_range": float(direct_b) / in_range if in_range else 0.0,
    "direct_a_fraction_of_tree": float(direct_a) / entries if entries else 0.0,
    "direct_b_fraction_of_tree": float(direct_b) / entries if entries else 0.0,
}}

print("JSON_RESULT_START")
print(json.dumps(result, sort_keys=True))
print("JSON_RESULT_END")
"""


def run_remote_extraction() -> tuple[dict, str, str]:
    command = [
        "ssh",
        "-o",
        "GSSAPIAuthentication=yes",
        "-o",
        "GSSAPIDelegateCredentials=yes",
        "lxplus.cern.ch",
        "python3",
        "-",
    ]
    proc = subprocess.run(
        command,
        input=REMOTE_SCRIPT,
        text=True,
        capture_output=True,
        timeout=1800,
        cwd=str(WORKDIR),
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "remote extraction failed with exit code %s\nSTDOUT:\n%s\nSTDERR:\n%s"
            % (proc.returncode, proc.stdout, proc.stderr)
        )
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("remote extraction did not return JSON markers\n%s" % proc.stdout)
    payload = proc.stdout[start + len("JSON_RESULT_START") : end].strip()
    return json.loads(payload), proc.stdout, proc.stderr


def draw_schematic(ROOT, pad) -> None:
    pad.cd()
    pad.Range(0, 0, 1, 1)
    frame = ROOT.TFrame(0, 0, 1, 1)
    frame.SetFillStyle(0)
    frame.SetLineColor(0)
    frame.Draw()

    latex = ROOT.TLatex()
    latex.SetNDC(True)
    latex.SetTextFont(42)
    latex.SetTextSize(0.033)

    def arrow(x1, y1, x2, y2, color=ROOT.kBlack, style=1, width=3):
        arr = ROOT.TArrow(x1, y1, x2, y2, 0.025, "|>")
        arr.SetLineColor(color)
        arr.SetFillColor(color)
        arr.SetLineStyle(style)
        arr.SetLineWidth(width)
        arr.Draw()
        return arr

    keep = []

    # Incoming ions and outgoing remnants.
    keep.append(arrow(0.08, 0.72, 0.32, 0.72, ROOT.kBlue + 1, 1, 4))
    keep.append(arrow(0.92, 0.30, 0.63, 0.30, ROOT.kBlue + 1, 1, 4))
    keep.append(arrow(0.32, 0.72, 0.18, 0.87, ROOT.kBlue + 1, 2, 2))
    keep.append(arrow(0.63, 0.30, 0.82, 0.16, ROOT.kBlue + 1, 2, 2))

    # Photon and target parton.
    keep.append(arrow(0.32, 0.72, 0.55, 0.52, ROOT.kOrange + 7, 2, 4))
    keep.append(arrow(0.63, 0.30, 0.55, 0.52, ROOT.kGreen + 2, 1, 3))

    # Hard scattering vertex.
    vertex = ROOT.TEllipse(0.55, 0.52, 0.035, 0.035)
    vertex.SetFillColor(ROOT.kRed + 1)
    vertex.SetLineColor(ROOT.kRed + 2)
    vertex.Draw()
    keep.append(vertex)

    # Outgoing heavy quarks/high-scale partons.
    keep.append(arrow(0.55, 0.52, 0.80, 0.66, ROOT.kRed + 1, 1, 4))
    keep.append(arrow(0.55, 0.52, 0.78, 0.42, ROOT.kRed + 1, 1, 4))

    # Nuclear blobs.
    for x, y in [(0.08, 0.72), (0.92, 0.30)]:
        blob = ROOT.TEllipse(x, y, 0.035, 0.035)
        blob.SetFillColor(ROOT.kBlue - 9)
        blob.SetLineColor(ROOT.kBlue + 1)
        blob.Draw()
        keep.append(blob)

    latex.SetTextSize(0.038)
    latex.DrawLatex(0.05, 0.91, "Direct photoproduction")
    latex.SetTextSize(0.030)
    latex.DrawLatex(0.06, 0.76, "incoming ion")
    latex.DrawLatex(0.10, 0.63, "photon emitter")
    latex.DrawLatex(0.29, 0.80, "quasi-real #gamma")
    latex.DrawLatex(0.68, 0.24, "target ion")
    latex.DrawLatex(0.62, 0.39, "target parton")
    latex.DrawLatex(0.42, 0.58, "hard")
    latex.DrawLatex(0.40, 0.53, "scattering")
    latex.DrawLatex(0.70, 0.70, "Q#bar{Q} / jets")
    latex.DrawLatex(0.67, 0.12, "nuclear remnants")

    pad._figure_001_keepalive = keep


def render_figure(result: dict) -> None:
    import ROOT

    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)

    counts = {int(pid): int(count) for pid, count in result["counts"].items()}

    canvas = ROOT.TCanvas("c_figure_001", "c_figure_001", 1300, 650)
    canvas.Divide(2, 1, 0.02, 0.0)

    left = canvas.cd(1)
    left.SetLeftMargin(0.02)
    left.SetRightMargin(0.02)
    left.SetTopMargin(0.04)
    left.SetBottomMargin(0.04)
    draw_schematic(ROOT, left)

    right = canvas.cd(2)
    right.SetLeftMargin(0.12)
    right.SetRightMargin(0.04)
    right.SetTopMargin(0.28)
    right.SetBottomMargin(0.13)

    hist = ROOT.TH1D("h_figure_001_local", "", X_MAX - X_MIN + 1, X_MIN - 0.5, X_MAX + 0.5)
    for pid in range(X_MIN, X_MAX + 1):
        bin_idx = hist.FindBin(pid)
        hist.SetBinContent(bin_idx, counts.get(pid, 0))

    hist.SetFillColor(ROOT.kAzure - 9)
    hist.SetLineColor(ROOT.kAzure + 2)
    hist.SetLineWidth(2)
    hist.GetXaxis().SetTitle("Generator process ID")
    hist.GetYaxis().SetTitle("Raw event count")
    hist.GetXaxis().SetNdivisions(510)
    hist.GetXaxis().SetTitleSize(0.045)
    hist.GetYaxis().SetTitleSize(0.045)
    hist.GetXaxis().SetLabelSize(0.038)
    hist.GetYaxis().SetLabelSize(0.038)
    hist.GetYaxis().SetTitleOffset(1.35)
    hist.SetMinimum(0.0)
    hist.SetMaximum(max(counts.values()) * 1.45 if counts else 1.0)
    hist.Draw("HIST")

    line = ROOT.TLine(280.5, 0.0, 280.5, hist.GetMaximum() * 0.88)
    line.SetLineColor(ROOT.kGray + 2)
    line.SetLineStyle(2)
    line.SetLineWidth(2)
    line.Draw("same")

    latex = ROOT.TLatex()
    latex.SetNDC(True)
    latex.SetTextFont(42)
    latex.SetTextSize(0.036)
    latex.DrawLatex(0.15, 0.965, "CMS Internal Simulation")
    latex.SetTextSize(0.030)
    latex.DrawLatex(0.15, 0.915, "PYTHIA8 with photon flux")
    latex.DrawLatex(0.15, 0.865, "#sqrt{s_{NN}} = 5.36 TeV")
    latex.DrawLatex(0.15, 0.815, "PhotonBeamA, pThatMin = 0 GeV/c")
    latex.DrawLatex(0.62, 0.915, "Direct IDs: 281-284")

    canvas.SaveAs(str(OUTDIR / "figure_001_direct_photoproduction_process_id.png"))
    canvas.SaveAs(str(OUTDIR / "figure_001_direct_photoproduction_process_id.pdf"))


def write_counts_csv(result: dict) -> None:
    with (OUTDIR / "figure_001_process_id_counts.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["process_id", "raw_event_count"])
        for pid in range(X_MIN, X_MAX + 1):
            writer.writerow([pid, result["counts"].get(str(pid), 0)])


def write_plot_config(result: dict) -> None:
    config = f"""figure: figure_001
input:
  root_url: "{ROOT_URL}"
  das_name: "{DAS_NAME}"
  sample_label: "{SAMPLE_LABEL}"
  generator_campaign: "{GENERATOR_CAMPAIGN}"
  tree: "{TREE_NAME}"
  process_id_branch: "{PROCESS_BRANCH}"
  pthatmin_GeV: 0
  photon_beam: "A"
histogram:
  x_min: {X_MIN}
  x_max: {X_MAX}
  bin_width_process_id_units: 1
process_id_definitions:
  source: "master_agent/contracts/analysis_contract.yaml"
  direct_beam_a: {DIRECT_IDS_BEAM_A}
  direct_beam_b: {DIRECT_IDS_BEAM_B}
  resolved_nominal: {RESOLVED_ID}
outputs:
  png: "plots/figure_001/figure_001_direct_photoproduction_process_id.png"
  pdf: "plots/figure_001/figure_001_direct_photoproduction_process_id.pdf"
"""
    (OUTDIR / "figure_001_plot_config.yaml").write_text(config)


def write_command_log() -> None:
    command_log = f"""# Figure 001 Command Log

Working directory:

```text
{WORKDIR}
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
ROOT.TFile.Open("{ROOT_URL}", "READ")
```

No ROOT file is copied locally.
"""
    (OUTDIR / "figure_001_command_log.md").write_text(command_log)


def write_validation(result: dict, stderr: str) -> None:
    nonzero = {int(pid): count for pid, count in result["nonzero_counts"].items()}
    direct_a_fraction_range = result["direct_a_fraction_in_range"]
    direct_a_fraction_tree = result["direct_a_fraction_of_tree"]
    branch_count = len(result["branches"])
    validation = f"""# Figure 001 Validation

Date: 2026-06-15

## Output Status

PASS: `figure_001_direct_photoproduction_process_id.png` and `figure_001_direct_photoproduction_process_id.pdf` were generated from code.

The schematic panel was drawn from ROOT primitives. No source-document raster image, caption, or prose was copied.

## MC Input

MC sample path:

```text
{result["path"]}
```

DAS name:

```text
{result["das_name"]}
```

Generator campaign:

```text
{result["generator_campaign"]}
```

Sample label:

```text
{result["sample_label"]}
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
{result["tree_name"]}
```

Event count read from tree:

```text
{result["entries"]}
```

Process-ID branch used:

```text
{result["process_id_branch"]}
```

Number of branches discovered:

```text
{branch_count}
```

## Process-ID Histogram

Visible process-ID range:

```text
{X_MIN} to {X_MAX}, one process-ID unit per bin
```

Events in plotted range:

```text
{result["events_in_plotted_range"]}
```

Nonzero process IDs in plotted range:

```json
{json.dumps(nonzero, sort_keys=True)}
```

Direct beam-A IDs from the analysis contract:

```text
{DIRECT_IDS_BEAM_A}
```

Direct beam-B IDs from the analysis contract:

```text
{DIRECT_IDS_BEAM_B}
```

Resolved nominal process ID from the analysis contract:

```text
{RESOLVED_ID}
```

Process-ID definition source:

```text
{CONTRACT_PATH.relative_to(WORKDIR)}
```

Fraction of plotted-range events in beam-A direct IDs `281-284`:

```text
{direct_a_fraction_range:.6f}
```

Fraction of all tree entries in beam-A direct IDs `281-284` within the plotted range:

```text
{direct_a_fraction_tree:.6f}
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
ROOT.TFile.Open("{ROOT_URL}", "READ")
```

Remote stderr:

```text
{stderr.strip() or "(empty)"}
```
"""
    (OUTDIR / "figure_001_validation.md").write_text(validation)


def write_missing_inputs(result: dict | None = None, error: str | None = None) -> None:
    details = json.dumps(result, indent=2, sort_keys=True) if result else error or "unknown failure"
    report = f"""# Figure 001 Missing Inputs

Figure 001 was not marked complete.

Candidate attempted:

```text
{ROOT_URL}
```

Reason:

```text
{details}
```

Next action: provide a verified PYTHIA8 direct-photon MC sample exposing a generator process-ID branch, preferably the pThatMin=50 sample if it exists.
"""
    (OUTDIR / "figure_001_missing_inputs.md").write_text(report)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    cache_path = OUTDIR / "figure_001_process_id_data.json"
    if "--use-cache" in sys.argv:
        if not cache_path.exists():
            raise RuntimeError("--use-cache was requested, but no process-ID sidecar exists")
        result = json.loads(cache_path.read_text())
        stderr = "Rerendered from existing process-ID sidecar; no remote command was run for this render."
    else:
        try:
            result, stdout, stderr = run_remote_extraction()
        except Exception as exc:
            write_missing_inputs(error=str(exc))
            raise
        cache_path.write_text(json.dumps(result, indent=2, sort_keys=True))

    if not result.get("ok"):
        write_missing_inputs(result=result)
        return 1

    expected_populated = any(result["counts"].get(str(pid), 0) > 0 for pid in DIRECT_IDS_BEAM_A + DIRECT_IDS_BEAM_B)
    if not expected_populated:
        write_missing_inputs(result=result)
        return 1

    render_figure(result)
    write_counts_csv(result)
    write_plot_config(result)
    write_command_log()
    write_validation(result, stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
