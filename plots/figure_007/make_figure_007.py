#!/usr/bin/env python3
"""Make Figure 007: EmptyBX ZDC plus/minus noise distributions."""

from __future__ import annotations

import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[2]
OUTDIR = WORKDIR / "plots" / "figure_007"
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
BRANCHES = ["ZDCsumPlus", "ZDCsumMinus"]
X_MIN = -1000.0
X_MAX = 3000.0
BIN_WIDTH = 50.0
NBINS = int((X_MAX - X_MIN) / BIN_WIDTH)
CORRELATION_X_BRANCH = "ZDCsumPlus"
CORRELATION_Y_BRANCH = "ZDCsumMinus"
PNG_NAME = "figure_007_emptybx_zdc_noise.png"
PDF_NAME = "figure_007_emptybx_zdc_noise.pdf"


def read_thresholds() -> tuple[int, int]:
    text = CONTRACT_PATH.read_text()
    plus = re.search(r"zdc_plus_xn_threshold_GeV:\s*([0-9]+)", text)
    minus = re.search(r"zdc_minus_xn_threshold_GeV:\s*([0-9]+)", text)
    if not plus or not minus:
        raise RuntimeError("Could not read ZDC thresholds from analysis contract")
    return int(plus.group(1)), int(minus.group(1))


REMOTE_SCRIPT = f"""
import json
import ROOT

ROOT.gROOT.SetBatch(True)
sample = {json.dumps(SAMPLE)}
tree_name = "{TREE_NAME}"
branches = {json.dumps(BRANCHES)}
x_min = {X_MIN}
x_max = {X_MAX}
nbins = {NBINS}

result = {{"ok": True, "sample": sample, "tree_name": tree_name, "histograms": {{}}, "correlation": {{}}}}

f = ROOT.TFile.Open(sample["root_url"], "READ")
if not f or f.IsZombie():
    result.update({{"ok": False, "failure": "open_failed"}})
else:
    t = f.Get(tree_name)
    if not t:
        result.update({{"ok": False, "failure": "missing_tree"}})
    else:
        branch_names = [b.GetName() for b in t.GetListOfBranches()]
        missing = [b for b in branches if b not in branch_names]
        if missing:
            result.update({{"ok": False, "failure": "missing_branches", "missing": missing, "branches": branch_names}})
        else:
            t.SetBranchStatus("*", 0)
            for branch in branches:
                t.SetBranchStatus(branch, 1)
            result["entries"] = int(t.GetEntries())
            for branch in branches:
                hname = "h_" + branch
                hist = ROOT.TH1D(hname, "", nbins, x_min, x_max)
                draw_return = int(t.Draw(branch + ">>" + hname, "", "goff"))
                counts = [int(round(hist.GetBinContent(i))) for i in range(1, hist.GetNbinsX() + 1)]
                result["histograms"][branch] = {{
                    "draw_return": draw_return,
                    "counts": counts,
                    "underflow": int(round(hist.GetBinContent(0))),
                    "overflow": int(round(hist.GetBinContent(hist.GetNbinsX() + 1))),
                    "minimum": float(t.GetMinimum(branch)),
                    "maximum": float(t.GetMaximum(branch)),
                    "mean_in_plot_range": float(hist.GetMean()),
                    "rms_in_plot_range": float(hist.GetRMS()),
                }}
            h2 = ROOT.TH2D("h2_zdc_minus_vs_plus", "", nbins, x_min, x_max, nbins, x_min, x_max)
            draw_return_2d = int(t.Draw("ZDCsumMinus:ZDCsumPlus>>h2_zdc_minus_vs_plus", "", "goff"))
            matrix = []
            entries_in_range = 0
            for y_idx in range(1, h2.GetNbinsY() + 1):
                row = []
                for x_idx in range(1, h2.GetNbinsX() + 1):
                    value = int(round(h2.GetBinContent(x_idx, y_idx)))
                    row.append(value)
                    entries_in_range += value
                matrix.append(row)
            result["correlation"] = {{
                "draw_return": draw_return_2d,
                "x_branch": "ZDCsumPlus",
                "y_branch": "ZDCsumMinus",
                "x_min": x_min,
                "x_max": x_max,
                "y_min": x_min,
                "y_max": x_max,
                "bin_width": (x_max - x_min) / nbins,
                "nbins_x": nbins,
                "nbins_y": nbins,
                "entries_in_plot_range": entries_in_range,
                "entries_outside_plot_range": int(t.GetEntries()) - entries_in_range,
                "counts_by_y_then_x": matrix,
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
    return json.loads(payload), proc.stderr


def add_tail_summaries(result: dict, plus_threshold: int, minus_threshold: int) -> None:
    for branch, threshold in [("ZDCsumPlus", plus_threshold), ("ZDCsumMinus", minus_threshold)]:
        hist = result["histograms"][branch]
        counts = hist["counts"]
        above = 0
        in_window = 0
        negative = 0
        for idx, count in enumerate(counts):
            low = X_MIN + idx * BIN_WIDTH
            high = low + BIN_WIDTH
            if high <= 0:
                negative += count
            if low >= threshold:
                above += count
            if low >= X_MIN and high <= X_MAX:
                in_window += count
        # Add overflow to the conservative above-threshold count.
        above += hist["overflow"]
        hist["entries_in_plot_range"] = in_window
        hist["negative_in_plot_range"] = negative
        hist["above_threshold"] = above
        hist["above_threshold_fraction"] = above / result["entries"] if result.get("entries") else 0.0


def hist_from_counts(ROOT, name: str, counts: list[int], color: int):
    hist = ROOT.TH1D(name, "", NBINS, X_MIN, X_MAX)
    for idx, value in enumerate(counts, start=1):
        hist.SetBinContent(idx, value)
        hist.SetBinError(idx, math.sqrt(value) if value > 0 else 0.0)
    hist.SetLineColor(color)
    hist.SetLineWidth(2)
    hist.SetMarkerColor(color)
    return hist


def hist2_from_counts(ROOT, result: dict):
    corr = result["correlation"]
    hist = ROOT.TH2D(
        "h_emptybx_zdc_minus_vs_plus_local",
        "",
        int(corr["nbins_x"]),
        float(corr["x_min"]),
        float(corr["x_max"]),
        int(corr["nbins_y"]),
        float(corr["y_min"]),
        float(corr["y_max"]),
    )
    for y_idx, row in enumerate(corr["counts_by_y_then_x"], start=1):
        for x_idx, value in enumerate(row, start=1):
            hist.SetBinContent(x_idx, y_idx, value)
    return hist


def render(result: dict, plus_threshold: int, minus_threshold: int) -> None:
    import ROOT

    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)

    colors = {"ZDCsumPlus": ROOT.kRed + 1, "ZDCsumMinus": ROOT.kBlue + 1}
    draw_objects = []

    canvas = ROOT.TCanvas("c_figure_007", "c_figure_007", 1500, 650)
    canvas.Divide(2, 1, 0.02, 0.0)

    corr_pad = canvas.cd(1)
    corr_pad.SetLogz(True)
    corr_pad.SetLeftMargin(0.13)
    corr_pad.SetRightMargin(0.17)
    corr_pad.SetTopMargin(0.18)
    corr_pad.SetBottomMargin(0.13)

    h_corr = hist2_from_counts(ROOT, result)
    h_corr.SetTitle("")
    h_corr.SetContour(60)
    h_corr.SetMinimum(0.5)
    h_corr.GetXaxis().SetTitle("ZDC plus offline energy sum [GeV]")
    h_corr.GetYaxis().SetTitle("ZDC minus offline energy sum [GeV]")
    h_corr.GetZaxis().SetTitle("Events / (50 GeV)^{2}")
    h_corr.GetXaxis().SetTitleSize(0.043)
    h_corr.GetYaxis().SetTitleSize(0.043)
    h_corr.GetZaxis().SetTitleSize(0.033)
    h_corr.GetXaxis().SetLabelSize(0.036)
    h_corr.GetYaxis().SetLabelSize(0.036)
    h_corr.GetZaxis().SetLabelSize(0.030)
    h_corr.GetYaxis().SetTitleOffset(1.25)
    h_corr.Draw("COLZ")
    draw_objects.append(h_corr)

    vline = ROOT.TLine(plus_threshold, X_MIN, plus_threshold, X_MAX)
    vline.SetLineColor(colors["ZDCsumPlus"])
    vline.SetLineStyle(7)
    vline.SetLineWidth(2)
    vline.Draw("SAME")
    hline = ROOT.TLine(X_MIN, minus_threshold, X_MAX, minus_threshold)
    hline.SetLineColor(colors["ZDCsumMinus"])
    hline.SetLineStyle(7)
    hline.SetLineWidth(2)
    hline.Draw("SAME")
    draw_objects.extend([vline, hline])

    latex_corr = ROOT.TLatex()
    latex_corr.SetNDC(True)
    latex_corr.SetTextFont(42)
    latex_corr.SetTextSize(0.038)
    latex_corr.DrawLatex(0.14, 0.93, "CMS Internal")
    latex_corr.SetTextSize(0.030)
    latex_corr.DrawLatex(0.14, 0.875, "HIEmptyBX PromptReco-v2")
    latex_corr.DrawLatex(0.14, 0.835, "ZDC minus vs plus noise")
    draw_objects.append(latex_corr)

    dist_pad = canvas.cd(2)
    dist_pad.SetLogy(True)
    dist_pad.SetLeftMargin(0.12)
    dist_pad.SetRightMargin(0.05)
    dist_pad.SetTopMargin(0.18)
    dist_pad.SetBottomMargin(0.13)

    h_plus = hist_from_counts(
        ROOT,
        "h_emptybx_plus_local",
        result["histograms"]["ZDCsumPlus"]["counts"],
        colors["ZDCsumPlus"],
    )
    h_minus = hist_from_counts(
        ROOT,
        "h_emptybx_minus_local",
        result["histograms"]["ZDCsumMinus"]["counts"],
        colors["ZDCsumMinus"],
    )
    draw_objects.extend([h_plus, h_minus])

    ymax = max(h_plus.GetMaximum(), h_minus.GetMaximum(), 10.0)
    h_plus.SetMaximum(ymax * 20.0)
    h_plus.SetMinimum(0.5)
    h_plus.SetTitle("")
    h_plus.GetXaxis().SetTitle("EmptyBX ZDC offline energy sum [GeV]")
    h_plus.GetYaxis().SetTitle("Events / 50 GeV")
    h_plus.GetXaxis().SetTitleSize(0.045)
    h_plus.GetYaxis().SetTitleSize(0.045)
    h_plus.GetXaxis().SetLabelSize(0.038)
    h_plus.GetYaxis().SetLabelSize(0.038)
    h_plus.GetYaxis().SetTitleOffset(1.15)
    h_plus.Draw("HIST")
    h_minus.Draw("HIST SAME")

    for x, color in [(plus_threshold, colors["ZDCsumPlus"]), (minus_threshold, colors["ZDCsumMinus"])]:
        line = ROOT.TLine(x, 0.5, x, ymax * 10.0)
        line.SetLineColor(color)
        line.SetLineStyle(7)
        line.SetLineWidth(2)
        line.Draw("SAME")
        draw_objects.append(line)

    legend = ROOT.TLegend(0.62, 0.68, 0.91, 0.84)
    legend.SetBorderSize(0)
    legend.SetFillStyle(0)
    legend.SetTextFont(42)
    legend.SetTextSize(0.032)
    legend.AddEntry(h_plus, "ZDC Plus", "l")
    legend.AddEntry(h_minus, "ZDC Minus", "l")
    legend.Draw()
    draw_objects.append(legend)

    plus_tail = result["histograms"]["ZDCsumPlus"]["above_threshold"]
    minus_tail = result["histograms"]["ZDCsumMinus"]["above_threshold"]
    entries = result["entries"]
    latex = ROOT.TLatex()
    latex.SetNDC(True)
    latex.SetTextFont(42)
    latex.SetTextSize(0.038)
    latex.DrawLatex(0.13, 0.93, "CMS Internal")
    latex.SetTextSize(0.030)
    latex.DrawLatex(0.13, 0.875, "HIEmptyBX PromptReco-v2")
    latex.DrawLatex(0.13, 0.835, "TS2 - TS1 offline signal")
    latex.DrawLatex(0.13, 0.735, f"Entries: {entries:,}")
    latex.DrawLatex(0.13, 0.685, f"Above Xn threshold: plus {plus_tail}, minus {minus_tail}")
    draw_objects.append(latex)

    canvas.Update()
    canvas.SaveAs(str(OUTDIR / PNG_NAME))
    canvas.SaveAs(str(OUTDIR / PDF_NAME))


def write_csvs(result: dict, plus_threshold: int, minus_threshold: int) -> None:
    with (OUTDIR / "figure_007_emptybx_zdc_histograms.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["branch", "bin_low_GeV", "bin_high_GeV", "events"])
        for branch in BRANCHES:
            counts = result["histograms"][branch]["counts"]
            for idx, value in enumerate(counts):
                writer.writerow([branch, X_MIN + idx * BIN_WIDTH, X_MIN + (idx + 1) * BIN_WIDTH, value])

    with (OUTDIR / "figure_007_emptybx_zdc_correlation.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "zdc_plus_bin_low_GeV",
                "zdc_plus_bin_high_GeV",
                "zdc_minus_bin_low_GeV",
                "zdc_minus_bin_high_GeV",
                "events",
            ]
        )
        for y_idx, row in enumerate(result["correlation"]["counts_by_y_then_x"]):
            y_low = X_MIN + y_idx * BIN_WIDTH
            y_high = y_low + BIN_WIDTH
            for x_idx, value in enumerate(row):
                x_low = X_MIN + x_idx * BIN_WIDTH
                x_high = x_low + BIN_WIDTH
                writer.writerow([x_low, x_high, y_low, y_high, value])

    with (OUTDIR / "figure_007_emptybx_zdc_tail_summary.csv").open("w", newline="") as f:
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
                "negative_in_plot_range",
            ]
        )
        for branch, threshold in [("ZDCsumPlus", plus_threshold), ("ZDCsumMinus", minus_threshold)]:
            hist = result["histograms"][branch]
            writer.writerow(
                [
                    branch,
                    threshold,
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
                    hist["negative_in_plot_range"],
                ]
            )


def write_command_log() -> None:
    text = f"""# Figure 007 Command Log

Working directory:

```text
{WORKDIR}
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
"""
    (OUTDIR / "figure_007_command_log.md").write_text(text)


def write_config(plus_threshold: int, minus_threshold: int) -> None:
    text = f"""figure: figure_007
input:
  sample:
    key: "{SAMPLE['key']}"
    root_url: "{SAMPLE['root_url']}"
    label: "{SAMPLE['label']}"
  tree: "{TREE_NAME}"
  branches: {BRANCHES}
histogram:
  x_min_GeV: {X_MIN}
  x_max_GeV: {X_MAX}
  bin_width_GeV: {BIN_WIDTH}
correlation:
  x_branch: "{CORRELATION_X_BRANCH}"
  y_branch: "{CORRELATION_Y_BRANCH}"
  x_min_GeV: {X_MIN}
  x_max_GeV: {X_MAX}
  y_min_GeV: {X_MIN}
  y_max_GeV: {X_MAX}
  bin_width_GeV: {BIN_WIDTH}
thresholds_from_contract:
  zdc_plus_xn_threshold_GeV: {plus_threshold}
  zdc_minus_xn_threshold_GeV: {minus_threshold}
outputs:
  png: "plots/figure_007/{PNG_NAME}"
  pdf: "plots/figure_007/{PDF_NAME}"
"""
    (OUTDIR / "figure_007_plot_config.yaml").write_text(text)


def write_validation(result: dict, stderr: str, plus_threshold: int, minus_threshold: int, data_source: str) -> None:
    plus_hist = result["histograms"]["ZDCsumPlus"]
    minus_hist = result["histograms"]["ZDCsumMinus"]
    summary = {
        "entries": result["entries"],
        "correlation": {
            "x_branch": result["correlation"]["x_branch"],
            "y_branch": result["correlation"]["y_branch"],
            "entries_in_plot_range": result["correlation"]["entries_in_plot_range"],
            "entries_outside_plot_range": result["correlation"]["entries_outside_plot_range"],
        },
        "ZDCsumPlus": {
            "threshold_GeV": plus_threshold,
            "above_threshold": plus_hist["above_threshold"],
            "above_threshold_fraction": plus_hist["above_threshold_fraction"],
            "underflow": plus_hist["underflow"],
            "overflow": plus_hist["overflow"],
            "minimum_GeV": plus_hist["minimum"],
            "maximum_GeV": plus_hist["maximum"],
            "mean_in_plot_range_GeV": plus_hist["mean_in_plot_range"],
            "rms_in_plot_range_GeV": plus_hist["rms_in_plot_range"],
        },
        "ZDCsumMinus": {
            "threshold_GeV": minus_threshold,
            "above_threshold": minus_hist["above_threshold"],
            "above_threshold_fraction": minus_hist["above_threshold_fraction"],
            "underflow": minus_hist["underflow"],
            "overflow": minus_hist["overflow"],
            "minimum_GeV": minus_hist["minimum"],
            "maximum_GeV": minus_hist["maximum"],
            "mean_in_plot_range_GeV": minus_hist["mean_in_plot_range"],
            "rms_in_plot_range_GeV": minus_hist["rms_in_plot_range"],
        },
    }
    text = f"""# Figure 007 Validation

Date: 2026-06-15

## Output Status

PASS: `{PNG_NAME}` and `{PDF_NAME}` were generated from real EmptyBX ZDC branches and ROOT graphics.

No source-document raster image or prose was copied.

## Inputs

Data source for this render:

```text
{data_source}
```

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

## Noise Histograms

Binning:

```text
{NBINS} bins from {X_MIN:.0f} to {X_MAX:.0f} GeV, width {BIN_WIDTH:.0f} GeV
```

Threshold markers from `master_agent/contracts/analysis_contract.yaml`:

```text
ZDC plus Xn threshold = {plus_threshold} GeV
ZDC minus Xn threshold = {minus_threshold} GeV
```

Summary:

```json
{json.dumps(summary, indent=2, sort_keys=True)}
```

The histogram range is a zoom around the EmptyBX noise core and the offline Xn thresholds. Underflow and overflow counts are recorded so rare large outliers are not hidden.

The left panel is a two-dimensional EmptyBX correlation plot of `ZDCsumMinus` versus `ZDCsumPlus` in the same plotted energy range. The full 2D bin-count matrix is archived in `figure_007_emptybx_zdc_correlation.csv` and `figure_007_emptybx_zdc_histogram_data.json`.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_007/make_figure_007.py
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
    (OUTDIR / "figure_007_validation.md").write_text(text)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    plus_threshold, minus_threshold = read_thresholds()
    cache_path = OUTDIR / "figure_007_emptybx_zdc_histogram_data.json"
    if "--use-cache" in sys.argv:
        if not cache_path.exists():
            raise RuntimeError("--use-cache was requested, but no histogram sidecar exists")
        result = json.loads(cache_path.read_text())
        stderr = "Rerendered from existing real-data histogram sidecar; no remote command was run for this render."
        data_source = "cached histogram sidecar from a previous successful CERN remote extraction"
    else:
        result, stderr = run_remote_extraction()
        cache_path.write_text(json.dumps(result, indent=2, sort_keys=True))
        data_source = "fresh CERN remote extraction through lxplus"
    if not result.get("ok"):
        raise RuntimeError("EmptyBX extraction failed: %s" % result)
    add_tail_summaries(result, plus_threshold, minus_threshold)
    cache_path.write_text(json.dumps(result, indent=2, sort_keys=True))
    render(result, plus_threshold, minus_threshold)
    write_csvs(result, plus_threshold, minus_threshold)
    write_command_log()
    write_config(plus_threshold, minus_threshold)
    write_validation(result, stderr, plus_threshold, minus_threshold, data_source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
