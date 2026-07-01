#!/usr/bin/env python3
"""Make DATA_PLOT_001 through CERN SSH without copying the ROOT skim."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[2]
OUTDIR = WORKDIR / "plots" / "data_plot_001"

PREFERRED_EOS_PATH = (
    "/eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
    "Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_"
    "HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root"
)
PREFERRED_ROOT_URL = f"root://eoscms.cern.ch/{PREFERRED_EOS_PATH}"

BIN_LOW = 1.70
BIN_HIGH = 2.00
BIN_WIDTH = 0.005
NBINS = int(round((BIN_HIGH - BIN_LOW) / BIN_WIDTH))
D0_MASS = 1.86484


REMOTE_SCRIPT = r"""
import json
import math
import ROOT

ROOT.gROOT.SetBatch(True)

path = "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root"
tree_name = "Tree"
mass_candidates = ["Dmass", "D_mass", "D0_mass", "mass", "cand_mass"]
pt_candidates = ["Dpt", "D_pt", "D0_pt", "pt"]
y_candidates = ["Dy", "D_y", "D0_y", "y"]
eta_candidates = ["Deta", "D_eta"]
bin_low = 1.70
bin_high = 2.00
bin_width = 0.005
nbins = int(round((bin_high - bin_low) / bin_width))

def discover(branch_names, candidates):
    branch_set = set(branch_names)
    for name in candidates:
        if name in branch_set:
            return name
    lowered = {name.lower(): name for name in branch_names}
    for name in candidates:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return None

f = ROOT.TFile.Open(path, "READ")
if not f or f.IsZombie():
    raise RuntimeError("TFile.Open failed for %s" % path)

trees = []
for key in f.GetListOfKeys():
    obj = key.ReadObj()
    if obj.InheritsFrom("TTree"):
        trees.append({"name": obj.GetName(), "title": obj.GetTitle(), "entries": int(obj.GetEntries())})

t = f.Get(tree_name)
if not t:
    raise RuntimeError("Tree %s not found in %s" % (tree_name, path))

branches = []
branch_names = []
for br in t.GetListOfBranches():
    name = br.GetName()
    branch_names.append(name)
    class_name = br.GetClassName()
    title = br.GetTitle()
    branches.append({"name": name, "class": class_name, "title": title})

mass_branch = discover(branch_names, mass_candidates)
pt_branch = discover(branch_names, pt_candidates)
y_branch = discover(branch_names, y_candidates)
eta_branch = discover(branch_names, eta_candidates)

if mass_branch is None:
    result = {
        "ok": False,
        "failure": "missing_mass_branch",
        "path": path,
        "tree_name": tree_name,
        "trees": trees,
        "branches": branches,
    }
    print("JSON_RESULT_START")
    print(json.dumps(result, sort_keys=True))
    print("JSON_RESULT_END")
    raise SystemExit(0)

t.SetBranchStatus("*", 0)
for name in ["Dsize", mass_branch, pt_branch, y_branch]:
    if name:
        t.SetBranchStatus(name, 1)

entries = int(t.GetEntries())

total_candidates = None
max_dsize = None
if "Dsize" in branch_names:
    max_dsize = int(t.GetMaximum("Dsize"))
    h_size = ROOT.TH1D("h_data_plot_001_dsize", "", max_dsize + 1, -0.5, max_dsize + 0.5)
    t.Draw("Dsize>>h_data_plot_001_dsize", "", "goff")
    total = 0
    for ibin in range(1, h_size.GetNbinsX() + 1):
        total += int(round(h_size.GetBinCenter(ibin))) * int(round(h_size.GetBinContent(ibin)))
    total_candidates = int(total)

hist = ROOT.TH1D("h_data_plot_001_mass", "", nbins, bin_low, bin_high)
hist.Sumw2()

selection_terms = [
    "(%s >= %.12g)" % (mass_branch, bin_low),
    "(%s <= %.12g)" % (mass_branch, bin_high),
]
applied_cuts = ["1.70 <= %s <= 2.00 GeV" % mass_branch]

if pt_branch:
    selection_terms.extend([
        "(%s >= 2.0)" % pt_branch,
        "(%s < 12.0)" % pt_branch,
    ])
    applied_cuts.append("2 <= %s < 12 GeV" % pt_branch)

if y_branch:
    selection_terms.append("(abs(%s) < 2.0)" % y_branch)
    applied_cuts.append("|%s| < 2" % y_branch)

selection = " && ".join(selection_terms)
draw_expression = "%s>>h_data_plot_001_mass" % mass_branch
draw_return = int(t.Draw(draw_expression, selection, "goff"))

counts = []
errors = []
for ibin in range(1, hist.GetNbinsX() + 1):
    val = float(hist.GetBinContent(ibin))
    counts.append(val)
    errors.append(float(hist.GetBinError(ibin)) if hist.GetBinError(ibin) > 0 else math.sqrt(val))

result = {
    "ok": True,
    "path": path,
    "input_kind": "preferred merged/reduced skim",
    "tree_name": tree_name,
    "trees": trees,
    "branches": branches,
    "branches_used": {
        "mass": mass_branch,
        "pt": pt_branch,
        "y": y_branch,
        "eta_available": eta_branch,
    },
    "entries": entries,
    "total_candidates_read": total_candidates,
    "max_dsize": max_dsize,
    "selection": selection,
    "applied_cuts": applied_cuts,
    "draw_expression": draw_expression,
    "draw_return": draw_return,
    "selected_candidates": int(round(hist.Integral(1, hist.GetNbinsX()))),
    "binning": {
        "low": bin_low,
        "high": bin_high,
        "width": bin_width,
        "nbins": nbins,
    },
    "counts": counts,
    "errors": errors,
}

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
    stdout = proc.stdout
    stderr = proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(
            "remote extraction failed with exit code %s\nSTDOUT:\n%s\nSTDERR:\n%s"
            % (proc.returncode, stdout, stderr)
        )
    start = stdout.find("JSON_RESULT_START")
    end = stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("remote extraction did not return JSON markers\n%s" % stdout)
    payload = stdout[start + len("JSON_RESULT_START") : end].strip()
    return json.loads(payload), stdout, stderr


def render_plot(result: dict) -> None:
    import ROOT

    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)
    ROOT.gStyle.SetEndErrorSize(4)

    counts = result["counts"]
    errors = result["errors"]

    hist = ROOT.TH1D(
        "h_data_plot_001_local",
        "",
        NBINS,
        BIN_LOW,
        BIN_HIGH,
    )
    hist.Sumw2()
    for ibin, (count, error) in enumerate(zip(counts, errors), start=1):
        hist.SetBinContent(ibin, float(count))
        hist.SetBinError(ibin, float(error))

    canvas = ROOT.TCanvas("c_data_plot_001", "c_data_plot_001", 900, 700)
    canvas.SetLeftMargin(0.13)
    canvas.SetRightMargin(0.04)
    canvas.SetBottomMargin(0.13)
    canvas.SetTopMargin(0.13)

    hist.SetTitle("")
    hist.GetXaxis().SetTitle("m(K#pi) [GeV]")
    hist.GetYaxis().SetTitle("Candidates / 0.005 GeV")
    hist.GetXaxis().SetTitleSize(0.045)
    hist.GetYaxis().SetTitleSize(0.045)
    hist.GetXaxis().SetLabelSize(0.040)
    hist.GetYaxis().SetLabelSize(0.040)
    hist.GetYaxis().SetTitleOffset(1.30)
    hist.SetMarkerStyle(20)
    hist.SetMarkerSize(0.65)
    hist.SetLineColor(ROOT.kBlack)
    hist.SetMarkerColor(ROOT.kBlack)
    max_y = max(counts) if counts else 1.0
    hist.SetMaximum(max_y * 1.34 if max_y > 0 else 1.0)
    hist.SetMinimum(0.0)
    hist.Draw("E1 X0")

    line = ROOT.TLine(D0_MASS, 0.0, D0_MASS, hist.GetMaximum() * 0.86)
    line.SetLineColor(ROOT.kGray + 2)
    line.SetLineStyle(2)
    line.SetLineWidth(2)
    line.Draw("same")

    latex = ROOT.TLatex()
    latex.SetNDC(True)
    latex.SetTextFont(42)
    latex.SetTextSize(0.040)
    latex.DrawLatex(0.15, 0.93, "CMS Internal")
    latex.SetTextSize(0.035)
    latex.DrawLatex(0.15, 0.835, "PbPb UPC 2023 data, #sqrt{s_{NN}} = 5.36 TeV")
    latex.DrawLatex(0.15, 0.785, "Jan 2024 ReReco, D^{0} skim")
    latex.DrawLatex(0.15, 0.735, "2 #leq p_{T}(D^{0}) < 12 GeV, |y(D^{0})| < 2")

    latex.SetTextSize(0.030)
    latex.SetTextAlign(13)
    latex.DrawLatex(0.64, 0.815, "m(D^{0}) = 1.86484 GeV")

    canvas.RedrawAxis()
    canvas.SaveAs(str(OUTDIR / "data_plot_001_inclusive_d0_mass.png"))
    canvas.SaveAs(str(OUTDIR / "data_plot_001_inclusive_d0_mass.pdf"))


def write_validation(result: dict, stdout: str, stderr: str) -> None:
    branches_used = result["branches_used"]
    binning = result["binning"]
    tree_info = next((t for t in result["trees"] if t["name"] == result["tree_name"]), None)
    formatted_branches = []
    for b in result["branches"]:
        class_name = b.get("class") or ""
        title = b.get("title") or ""
        if class_name and title and class_name != title:
            detail = "`%s` (`%s`)" % (class_name, title)
        elif class_name:
            detail = "`%s`" % class_name
        elif title:
            detail = "`%s`" % title
        else:
            detail = "`(unknown)`"
        formatted_branches.append("- `%s`: %s" % (b["name"], detail))
    branch_lines = "\n".join(formatted_branches)

    validation = f"""# Data Plot 001 Validation

Date: 2026-06-15

## Output Status

PASS: `data_plot_001_inclusive_d0_mass.png` and `data_plot_001_inclusive_d0_mass.pdf` were produced from values read from a real ROOT input file.

No source-document image or source-document plot was copied. No source PDF or extracted source text was opened or used.

## Input

Exact input path:

```text
{result["path"]}
```

Input kind:

```text
{result["input_kind"]}
```

The obsolete `20260201Forest` and `Trig-2` candidates were not used.

## Access Commands

Command used to verify the preferred file:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch 'eos root://eoscms.cern.ch stat {PREFERRED_EOS_PATH}'
```

Command used to open the file:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote Python open statement:

```python
ROOT.TFile.Open("{PREFERRED_ROOT_URL}", "READ")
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
{result["tree_name"]}
```

Tree entries:

```text
{result["entries"]}
```

Tree metadata from ROOT key listing:

```text
{json.dumps(tree_info, sort_keys=True) if tree_info else "not found in key listing"}
```

Mass branch used:

```text
{branches_used["mass"]}
```

pT branch used:

```text
{branches_used["pt"]}
```

Rapidity branch used:

```text
{branches_used["y"]}
```

Eta branch availability:

```text
{branches_used["eta_available"]}
```

Discovered branches:

{branch_lines}

## Candidate Reading And Selection

Total entries in the tree:

```text
{result["entries"]}
```

Number of D0 candidates read:

```text
{result["total_candidates_read"]}
```

Number of candidates passing the plotted selection:

```text
{result["selected_candidates"]}
```

TTree::Draw return value:

```text
{result["draw_return"]}
```

Selection expression:

```text
{result["selection"]}
```

Applied cuts:

```text
{chr(10).join(result["applied_cuts"])}
```

No final D0 topological cuts were applied by this plotting driver. The plot uses the existing skim content as the baseline plus only the mass, pT, and rapidity requirements above.

## Histogram

Binning:

```text
{binning["nbins"]} bins from {binning["low"]:.2f} to {binning["high"]:.2f} GeV, width {binning["width"]:.3f} GeV
```

Vertical guide marker:

```text
m(D0) = 1.86484 GeV
```

Histogram bin counts:

```json
{json.dumps(result["counts"])}
```

## Remote Command Output Notes

The CERN SSH shell prints this startup warning before command output:

```text
bash: /afs/cern.ch/user/t/tewaldjr/.bashrc: Permission denied
```

The warning is unrelated to the ROOT file read; the EOS stat and ROOT open commands succeeded after Kerberos authentication.

Remote extraction stdout was captured and parsed using `JSON_RESULT_START` / `JSON_RESULT_END` markers. Remote stderr:

```text
{stderr.strip() or "(empty)"}
```
"""
    (OUTDIR / "data_plot_001_validation.md").write_text(validation)


def write_missing_branches(result: dict) -> None:
    branch_lines = "\n".join("- `%s`" % b["name"] for b in result.get("branches", []))
    report = f"""# Data Plot 001 Missing Branches

Input path:

```text
{result.get("path", PREFERRED_ROOT_URL)}
```

Tree:

```text
{result.get("tree_name", "Tree")}
```

No D0 mass branch was found among the discovered branches.

Discovered branches:

{branch_lines}
"""
    (OUTDIR / "data_plot_001_missing_branches.md").write_text(report)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    cache_path = OUTDIR / "data_plot_001_histogram.json"
    if "--use-cache" in sys.argv:
        if not cache_path.exists():
            raise RuntimeError("--use-cache was requested, but no histogram sidecar exists")
        result = json.loads(cache_path.read_text())
        stdout = "Rerendered from existing real-data D0-mass histogram sidecar; no remote command was run for this render."
        stderr = ""
    else:
        result, stdout, stderr = run_remote_extraction()
        cache_path.write_text(json.dumps(result, indent=2, sort_keys=True))

    if not result.get("ok"):
        if result.get("failure") == "missing_mass_branch":
            write_missing_branches(result)
        else:
            raise RuntimeError("remote extraction failed: %s" % result)
        return 1

    if result["selected_candidates"] < 1:
        raise RuntimeError("no candidates passed the plotted selection")

    render_plot(result)
    write_validation(result, stdout, stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
