#!/usr/bin/env python3
"""Make Figure 009: EmptyBX HF Emax noise and cumulative tails."""

from __future__ import annotations

import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[2]
OUTDIR = WORKDIR / "plots" / "figure_009"
CONTRACT_PATH = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"

SAMPLE = {
    "key": "emptybx",
    "label": "HIEmptyBX PromptReco-v2 control skim",
    "root_url": (
        "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
        "Dzero_260212-hfle_HiForest_260218_HIEmptyBX_HIRun2023A_PromptReco_v2.root"
    ),
}

TREE_NAME = "Tree"
BRANCHES = ["HFEMaxPlus", "HFEMaxMinus"]
X_MIN = 0.0
X_MAX = 40.0
BIN_WIDTH = 0.5
NBINS = int((X_MAX - X_MIN) / BIN_WIDTH)
PNG_NAME = "figure_009_emptybx_hf_emax_noise.png"
PDF_NAME = "figure_009_emptybx_hf_emax_noise.pdf"


def read_hf_thresholds() -> dict[str, float]:
    text = CONTRACT_PATH.read_text()
    plus = re.search(r"nominal_HF_plus_threshold_GeV:\s*([0-9.]+)", text)
    minus = re.search(r"nominal_HF_minus_threshold_GeV:\s*([0-9.]+)", text)
    if not plus or not minus:
        raise RuntimeError("Could not read HF gap thresholds from analysis contract")
    return {"HFEMaxPlus": float(plus.group(1)), "HFEMaxMinus": float(minus.group(1))}


REMOTE_SCRIPT = f"""
import json
import ROOT

ROOT.gROOT.SetBatch(True)
sample = {json.dumps(SAMPLE)}
tree_name = "{TREE_NAME}"
branches = {json.dumps(BRANCHES)}
thresholds = json.loads(r'''{json.dumps(read_hf_thresholds())}''')
x_min = {X_MIN}
x_max = {X_MAX}
nbins = {NBINS}

result = {{"ok": True, "sample": sample, "tree_name": tree_name, "histograms": {{}}}}

f = ROOT.TFile.Open(sample["root_url"], "READ")
if not f or f.IsZombie():
    result.update({{"ok": False, "failure": "open_failed"}})
else:
    t = f.Get(tree_name)
    if not t:
        result.update({{"ok": False, "failure": "missing_tree"}})
    else:
        result["entries"] = int(t.GetEntries())
        branch_names = [b.GetName() for b in t.GetListOfBranches()]
        missing = [b for b in branches if b not in branch_names]
        if missing:
            result.update({{"ok": False, "failure": "missing_branches", "missing": missing}})
        else:
            t.SetBranchStatus("*", 0)
            for branch in branches:
                t.SetBranchStatus(branch, 1)
            for branch in branches:
                hname = "h_" + branch
                hist = ROOT.TH1D(hname, "", nbins, x_min, x_max)
                draw_return = int(t.Draw(branch + ">>" + hname, "", "goff"))
                exact_above = int(t.GetEntries(branch + ">=%g" % thresholds[branch]))
                counts = [int(round(hist.GetBinContent(i))) for i in range(1, hist.GetNbinsX() + 1)]
                result["histograms"][branch] = {{
                    "draw_return": draw_return,
                    "counts": counts,
                    "exact_threshold_GeV": thresholds[branch],
                    "exact_above_threshold": exact_above,
                    "underflow": int(round(hist.GetBinContent(0))),
                    "overflow": int(round(hist.GetBinContent(hist.GetNbinsX() + 1))),
                    "minimum": float(t.GetMinimum(branch)),
                    "maximum": float(t.GetMaximum(branch)),
                    "mean_in_plot_range": float(hist.GetMean()),
                    "rms_in_plot_range": float(hist.GetRMS()),
                }}

print("JSON_RESULT_START")
print(json.dumps(result, sort_keys=True))
print("JSON_RESULT_END")
"""


def run_remote_extraction() -> tuple[dict, str]:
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
        timeout=1200,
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
    return json.loads(payload), proc.stderr


def add_tail_summaries(result: dict, thresholds: dict[str, float]) -> None:
    for branch in BRANCHES:
        hist = result["histograms"][branch]
        counts = hist["counts"]
        threshold = thresholds[branch]
        binned_above = hist["overflow"]
        entries_in_plot_range = 0
        for idx, count in enumerate(counts):
            low = X_MIN + idx * BIN_WIDTH
            if low >= threshold:
                binned_above += count
            entries_in_plot_range += count
        hist["entries_in_plot_range"] = entries_in_plot_range
        hist["binned_above_threshold"] = binned_above
        hist["binned_above_threshold_fraction"] = binned_above / result["entries"] if result.get("entries") else 0.0
        hist["above_threshold"] = int(hist["exact_above_threshold"])
        hist["above_threshold_fraction"] = hist["above_threshold"] / result["entries"] if result.get("entries") else 0.0
        cumulative = []
        running = hist["overflow"]
        for idx in range(len(counts) - 1, -1, -1):
            running += counts[idx]
            low = X_MIN + idx * BIN_WIDTH
            cumulative.append(
                {
                    "threshold_GeV": low,
                    "events_at_or_above": running,
                    "fraction_at_or_above": running / result["entries"] if result.get("entries") else 0.0,
                }
            )
        cumulative.reverse()
        hist["cumulative"] = cumulative


def hist_from_counts(ROOT, name: str, counts: list[int], color: int):
    hist = ROOT.TH1D(name, "", NBINS, X_MIN, X_MAX)
    for idx, value in enumerate(counts, start=1):
        hist.SetBinContent(idx, value)
        hist.SetBinError(idx, math.sqrt(value) if value > 0 else 0.0)
    hist.SetLineColor(color)
    hist.SetLineWidth(2)
    hist.SetMarkerColor(color)
    return hist


def cumulative_hist(ROOT, name: str, cumulative: list[dict], color: int):
    hist = ROOT.TH1D(name, "", NBINS, X_MIN, X_MAX)
    for idx, row in enumerate(cumulative, start=1):
        hist.SetBinContent(idx, row["fraction_at_or_above"])
    hist.SetLineColor(color)
    hist.SetLineWidth(2)
    hist.SetMarkerColor(color)
    return hist


def render(result: dict, thresholds: dict[str, float]) -> None:
    import ROOT

    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)

    colors = {"HFEMaxPlus": ROOT.kRed + 1, "HFEMaxMinus": ROOT.kBlue + 1}
    labels = {"HFEMaxPlus": "HF Plus", "HFEMaxMinus": "HF Minus"}
    keepalive = []

    canvas = ROOT.TCanvas("c_figure_009", "c_figure_009", 1300, 650)
    canvas.Divide(2, 1, 0.02, 0.0)

    dist_pad = canvas.cd(1)
    dist_pad.SetLogy(True)
    dist_pad.SetLeftMargin(0.13)
    dist_pad.SetRightMargin(0.05)
    dist_pad.SetTopMargin(0.16)
    dist_pad.SetBottomMargin(0.13)

    hists = {}
    for branch in BRANCHES:
        hists[branch] = hist_from_counts(
            ROOT,
            "h_" + branch + "_local",
            result["histograms"][branch]["counts"],
            colors[branch],
        )
        keepalive.append(hists[branch])

    ymax = max(h.GetMaximum() for h in hists.values())
    first = hists["HFEMaxPlus"]
    first.SetMinimum(0.5)
    first.SetMaximum(ymax * 30.0)
    first.SetTitle("")
    first.GetXaxis().SetTitle("EmptyBX HF E_{max} [GeV]")
    first.GetYaxis().SetTitle("Events / 0.5 GeV")
    first.GetXaxis().SetTitleSize(0.045)
    first.GetYaxis().SetTitleSize(0.045)
    first.GetXaxis().SetLabelSize(0.038)
    first.GetYaxis().SetLabelSize(0.038)
    first.GetYaxis().SetTitleOffset(1.2)
    first.Draw("HIST")
    hists["HFEMaxMinus"].Draw("HIST SAME")

    for branch in BRANCHES:
        line = ROOT.TLine(thresholds[branch], 0.5, thresholds[branch], ymax * 10.0)
        line.SetLineColor(colors[branch])
        line.SetLineStyle(7)
        line.SetLineWidth(2)
        line.Draw("SAME")
        keepalive.append(line)

    legend = ROOT.TLegend(0.58, 0.68, 0.90, 0.84)
    legend.SetBorderSize(0)
    legend.SetFillStyle(0)
    legend.SetTextFont(42)
    legend.SetTextSize(0.032)
    for branch in BRANCHES:
        legend.AddEntry(hists[branch], labels[branch], "l")
    legend.Draw()
    keepalive.append(legend)

    latex = ROOT.TLatex()
    latex.SetNDC(True)
    latex.SetTextFont(42)
    latex.SetTextSize(0.038)
    latex.DrawLatex(0.14, 0.93, "CMS Internal")
    latex.SetTextSize(0.030)
    latex.DrawLatex(0.14, 0.875, "HIEmptyBX PromptReco-v2")
    latex.DrawLatex(0.14, 0.825, "HF E_{max} noise")
    keepalive.append(latex)

    cum_pad = canvas.cd(2)
    cum_pad.SetLogy(True)
    cum_pad.SetLeftMargin(0.13)
    cum_pad.SetRightMargin(0.05)
    cum_pad.SetTopMargin(0.16)
    cum_pad.SetBottomMargin(0.13)

    cum_hists = {}
    for branch in BRANCHES:
        cum_hists[branch] = cumulative_hist(
            ROOT,
            "cumulative_" + branch + "_local",
            result["histograms"][branch]["cumulative"],
            colors[branch],
        )
        keepalive.append(cum_hists[branch])

    first_cum = cum_hists["HFEMaxPlus"]
    first_cum.SetMinimum(1e-7)
    first_cum.SetMaximum(1.5)
    first_cum.SetTitle("")
    first_cum.GetXaxis().SetTitle("E_{max} threshold [GeV]")
    first_cum.GetYaxis().SetTitle("Fraction with E_{max} #geq threshold")
    first_cum.GetXaxis().SetTitleSize(0.045)
    first_cum.GetYaxis().SetTitleSize(0.045)
    first_cum.GetXaxis().SetLabelSize(0.038)
    first_cum.GetYaxis().SetLabelSize(0.038)
    first_cum.GetYaxis().SetTitleOffset(1.25)
    first_cum.Draw("HIST")
    cum_hists["HFEMaxMinus"].Draw("HIST SAME")

    for branch in BRANCHES:
        line = ROOT.TLine(thresholds[branch], 1e-7, thresholds[branch], 1.0)
        line.SetLineColor(colors[branch])
        line.SetLineStyle(7)
        line.SetLineWidth(2)
        line.Draw("SAME")
        keepalive.append(line)

    legend2 = ROOT.TLegend(0.54, 0.68, 0.90, 0.84)
    legend2.SetBorderSize(0)
    legend2.SetFillStyle(0)
    legend2.SetTextFont(42)
    legend2.SetTextSize(0.032)
    for branch in BRANCHES:
        tail = result["histograms"][branch]["above_threshold_fraction"]
        legend2.AddEntry(cum_hists[branch], f"{labels[branch]} exact tail {tail:.2e}", "l")
    legend2.Draw()
    keepalive.append(legend2)

    latex2 = ROOT.TLatex()
    latex2.SetNDC(True)
    latex2.SetTextFont(42)
    latex2.SetTextSize(0.038)
    latex2.DrawLatex(0.14, 0.93, "CMS Internal")
    latex2.SetTextSize(0.030)
    latex2.DrawLatex(0.14, 0.875, "Cumulative EmptyBX tail")
    keepalive.append(latex2)

    canvas._figure_009_keepalive = keepalive
    canvas.Update()
    canvas.SaveAs(str(OUTDIR / PNG_NAME))
    canvas.SaveAs(str(OUTDIR / PDF_NAME))


def write_csvs(result: dict, thresholds: dict[str, float]) -> None:
    with (OUTDIR / "figure_009_emptybx_hf_emax_histograms.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["branch", "bin_low_GeV", "bin_high_GeV", "events"])
        for branch in BRANCHES:
            for idx, value in enumerate(result["histograms"][branch]["counts"]):
                writer.writerow([branch, X_MIN + idx * BIN_WIDTH, X_MIN + (idx + 1) * BIN_WIDTH, value])

    with (OUTDIR / "figure_009_emptybx_hf_emax_cumulative.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["branch", "bin_edge_threshold_GeV", "events_at_or_above", "fraction_at_or_above"])
        for branch in BRANCHES:
            for row in result["histograms"][branch]["cumulative"]:
                writer.writerow(
                    [
                        branch,
                        row["threshold_GeV"],
                        row["events_at_or_above"],
                        row["fraction_at_or_above"],
                    ]
                )

    with (OUTDIR / "figure_009_emptybx_hf_emax_tail_summary.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "branch",
                "threshold_GeV",
                "entries",
                "draw_return",
                "entries_in_plot_range",
                "underflow",
                "overflow",
                "minimum_GeV",
                "maximum_GeV",
                "mean_in_plot_range_GeV",
                "rms_in_plot_range_GeV",
                "above_threshold",
                "above_threshold_fraction",
                "binned_above_threshold",
                "binned_above_threshold_fraction",
            ]
        )
        for branch in BRANCHES:
            hist = result["histograms"][branch]
            writer.writerow(
                [
                    branch,
                    thresholds[branch],
                    result["entries"],
                    hist["draw_return"],
                    hist["entries_in_plot_range"],
                    hist["underflow"],
                    hist["overflow"],
                    hist["minimum"],
                    hist["maximum"],
                    hist["mean_in_plot_range"],
                    hist["rms_in_plot_range"],
                    hist["above_threshold"],
                    hist["above_threshold_fraction"],
                    hist["binned_above_threshold"],
                    hist["binned_above_threshold_fraction"],
                ]
            )


def write_command_log() -> None:
    text = f"""# Figure 009 Command Log

Working directory:

```text
{WORKDIR}
```

Generate all Figure 009 outputs:

```text
python3 plots/figure_009/make_figure_009.py
```

The script reads compact histograms from CERN through delegated credentials:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote ROOT input:

```python
ROOT.TFile.Open("{SAMPLE['root_url']}", "READ")
```

No ROOT input file is copied locally.
"""
    (OUTDIR / "figure_009_command_log.md").write_text(text)


def write_config(thresholds: dict[str, float]) -> None:
    config = {
        "figure": "figure_009",
        "intent": "EmptyBX HF Emax noise distribution and cumulative tail",
        "input": {
            "sample": SAMPLE,
            "tree": TREE_NAME,
            "branches": BRANCHES,
        },
        "histogram": {
            "x_min_GeV": X_MIN,
            "x_max_GeV": X_MAX,
            "bin_width_GeV": BIN_WIDTH,
        },
        "thresholds_from_contract": {
            "nominal_HF_plus_threshold_GeV": thresholds["HFEMaxPlus"],
            "nominal_HF_minus_threshold_GeV": thresholds["HFEMaxMinus"],
        },
        "outputs": {
            "png": f"plots/figure_009/{PNG_NAME}",
            "pdf": f"plots/figure_009/{PDF_NAME}",
        },
    }
    (OUTDIR / "figure_009_plot_config.json").write_text(json.dumps(config, indent=2, sort_keys=True))


def write_validation(result: dict, stderr: str, thresholds: dict[str, float]) -> None:
    summary = {
        "entries": result["entries"],
        "HFEMaxPlus": {
            "threshold_GeV": thresholds["HFEMaxPlus"],
            "above_threshold": result["histograms"]["HFEMaxPlus"]["above_threshold"],
            "above_threshold_fraction": result["histograms"]["HFEMaxPlus"]["above_threshold_fraction"],
            "binned_above_threshold": result["histograms"]["HFEMaxPlus"]["binned_above_threshold"],
            "binned_above_threshold_fraction": result["histograms"]["HFEMaxPlus"]["binned_above_threshold_fraction"],
            "underflow": result["histograms"]["HFEMaxPlus"]["underflow"],
            "overflow": result["histograms"]["HFEMaxPlus"]["overflow"],
            "minimum_GeV": result["histograms"]["HFEMaxPlus"]["minimum"],
            "maximum_GeV": result["histograms"]["HFEMaxPlus"]["maximum"],
        },
        "HFEMaxMinus": {
            "threshold_GeV": thresholds["HFEMaxMinus"],
            "above_threshold": result["histograms"]["HFEMaxMinus"]["above_threshold"],
            "above_threshold_fraction": result["histograms"]["HFEMaxMinus"]["above_threshold_fraction"],
            "binned_above_threshold": result["histograms"]["HFEMaxMinus"]["binned_above_threshold"],
            "binned_above_threshold_fraction": result["histograms"]["HFEMaxMinus"]["binned_above_threshold_fraction"],
            "underflow": result["histograms"]["HFEMaxMinus"]["underflow"],
            "overflow": result["histograms"]["HFEMaxMinus"]["overflow"],
            "minimum_GeV": result["histograms"]["HFEMaxMinus"]["minimum"],
            "maximum_GeV": result["histograms"]["HFEMaxMinus"]["maximum"],
        },
    }
    text = f"""# Figure 009 Validation

Date: 2026-06-15

## Output Status

PASS: `{PNG_NAME}` and `{PDF_NAME}` were generated from real EmptyBX HF `Emax` branches and ROOT graphics.

No source-document raster image or prose was copied.

## Input

Sample:

```text
{SAMPLE['root_url']}
```

Tree:

```text
{TREE_NAME}
```

Branches used:

```text
{', '.join(BRANCHES)}
```

## Histogram And Cumulative Tail

Binning:

```text
{NBINS} bins from {X_MIN:.0f} to {X_MAX:.0f} GeV, width {BIN_WIDTH:.1f} GeV
```

Nominal HF rapidity-gap thresholds from `master_agent/contracts/analysis_contract.yaml`:

```text
HF plus threshold = {thresholds['HFEMaxPlus']} GeV
HF minus threshold = {thresholds['HFEMaxMinus']} GeV
```

Summary:

```json
{json.dumps(summary, indent=2, sort_keys=True)}
```

The left panel shows the EmptyBX `Emax` distributions for HF plus and HF minus. The right panel shows binned cumulative fractions evaluated at histogram bin edges. The nominal threshold tail counts in the legend and summary are exact ROOT selection counts at `HFEMaxPlus >= 9.2` and `HFEMaxMinus >= 8.6`, not rounded to the nearest histogram bin. Raw histograms, binned cumulative tails, exact threshold tails, underflow, and overflow are archived in CSV/JSON sidecars.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_009/make_figure_009.py
```

Remote extraction command used inside the script:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote stderr:

```text
{stderr.strip() or "(empty)"}
```
"""
    (OUTDIR / "figure_009_validation.md").write_text(text)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    thresholds = read_hf_thresholds()
    cache_path = OUTDIR / "figure_009_emptybx_hf_emax_data.json"
    if "--use-cache" in sys.argv:
        if not cache_path.exists():
            raise RuntimeError("--use-cache was requested, but no HF Emax sidecar exists")
        result = json.loads(cache_path.read_text())
        stderr = "Rerendered from existing real-data HF Emax sidecar; no remote command was run for this render."
    else:
        result, stderr = run_remote_extraction()
        cache_path.write_text(json.dumps(result, indent=2, sort_keys=True))
    if not result.get("ok"):
        raise RuntimeError("Figure 009 extraction failed: %s" % result)
    add_tail_summaries(result, thresholds)
    cache_path.write_text(json.dumps(result, indent=2, sort_keys=True))
    render(result, thresholds)
    write_csvs(result, thresholds)
    write_command_log()
    write_config(thresholds)
    write_validation(result, stderr, thresholds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
