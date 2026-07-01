#!/usr/bin/env python3
"""Make D0 invariant-mass peak plots from the local limited skim set."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from pathlib import Path

import ROOT


WORKDIR = Path(__file__).resolve().parents[2]
OUTDIR = WORKDIR / "plots" / "d0_peak_plots"
SKIM_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "produced_skims"

TREE_NAME = "Tree"
D0_MASS = 1.86484
MASS_LOW = 1.70
MASS_HIGH = 2.00
BIN_WIDTH = 0.005
NBINS = int(round((MASS_HIGH - MASS_LOW) / BIN_WIDTH))
FIT_LOW = 1.74
FIT_HIGH = 1.98

DATA_SAMPLE = {
    "key": "data",
    "label": "2023 UPC data",
    "path": SKIM_DIR / "data_merged_d0_candidate_events.root",
}

MC_SAMPLES = [
    {
        "key": "mc_prompt_beamA",
        "label": "prompt BeamA pThat0",
        "path": SKIM_DIR / "mc_prompt_beamA_pthat0_candidate_events.root",
        "color": ROOT.kAzure + 1,
    },
    {
        "key": "mc_nonprompt_beamA",
        "label": "nonprompt BeamA pThat0",
        "path": SKIM_DIR / "mc_nonprompt_beamA_pthat0_candidate_events.root",
        "color": ROOT.kOrange + 7,
    },
    {
        "key": "mc_prompt_beamB",
        "label": "prompt BeamB pThat0",
        "path": SKIM_DIR / "mc_prompt_beamB_pthat0_candidate_events.root",
        "color": ROOT.kGreen + 2,
    },
    {
        "key": "mc_nonprompt_beamB",
        "label": "nonprompt BeamB pThat0",
        "path": SKIM_DIR / "mc_nonprompt_beamB_pthat0_candidate_events.root",
        "color": ROOT.kMagenta + 1,
    },
]

ANALYSIS_BINS = [
    {"key": "pt2_5_yneg1_pos1", "label": "2 < p_{T} < 5, -1 < y < 1", "pt": (2, 5), "y": (-1, 1)},
    {"key": "pt5_8_yneg2_neg1", "label": "5 < p_{T} < 8, -2 < y < -1", "pt": (5, 8), "y": (-2, -1)},
    {"key": "pt5_8_yneg1_0", "label": "5 < p_{T} < 8, -1 < y < 0", "pt": (5, 8), "y": (-1, 0)},
    {"key": "pt5_8_y0_pos1", "label": "5 < p_{T} < 8, 0 < y < 1", "pt": (5, 8), "y": (0, 1)},
    {"key": "pt5_8_ypos1_pos2", "label": "5 < p_{T} < 8, 1 < y < 2", "pt": (5, 8), "y": (1, 2)},
    {"key": "pt8_12_yneg2_neg1", "label": "8 < p_{T} < 12, -2 < y < -1", "pt": (8, 12), "y": (-2, -1)},
    {"key": "pt8_12_yneg1_0", "label": "8 < p_{T} < 12, -1 < y < 0", "pt": (8, 12), "y": (-1, 0)},
    {"key": "pt8_12_y0_pos1", "label": "8 < p_{T} < 12, 0 < y < 1", "pt": (8, 12), "y": (0, 1)},
    {"key": "pt8_12_ypos1_pos2", "label": "8 < p_{T} < 12, 1 < y < 2", "pt": (8, 12), "y": (1, 2)},
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]+", "_", text).strip("_")


def base_selection(pt: tuple[float, float], y: tuple[float, float], require_nominal: bool = True) -> str:
    terms = [
        f"Dmass >= {MASS_LOW}",
        f"Dmass <= {MASS_HIGH}",
        f"Dpt >= {pt[0]}",
        f"Dpt < {pt[1]}",
        f"Dy >= {y[0]}",
        f"Dy < {y[1]}",
    ]
    if require_nominal:
        terms.append("DpassCutNominal")
    return " && ".join(terms)


def inclusive_selection(require_nominal: bool = True) -> str:
    return base_selection((2, 12), (-2, 2), require_nominal=require_nominal)


def open_tree(path: Path):
    root_file = ROOT.TFile.Open(str(path), "READ")
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open {path}")
    tree = root_file.Get(TREE_NAME)
    if not tree:
        raise OSError(f"missing {TREE_NAME} in {path}")
    return root_file, tree


def branch_names(path: Path) -> list[str]:
    root_file, tree = open_tree(path)
    names = [branch.GetName() for branch in tree.GetListOfBranches()]
    root_file.Close()
    return names


def make_hist(path: Path, hist_name: str, selection: str):
    root_file, tree = open_tree(path)
    hist = ROOT.TH1D(hist_name, "", NBINS, MASS_LOW, MASS_HIGH)
    hist.Sumw2()
    draw_return = int(tree.Draw(f"Dmass>>{hist_name}", selection, "goff"))
    entries = int(tree.GetEntries())
    hist.SetDirectory(0)
    root_file.Close()
    return hist, draw_return, entries


def clone_normalized(hist, name: str, color: int, marker_style: int | None = None):
    clone = hist.Clone(name)
    clone.SetDirectory(0)
    integral = clone.Integral(1, clone.GetNbinsX())
    if integral > 0:
        clone.Scale(1.0 / integral)
    clone.SetLineColor(color)
    clone.SetMarkerColor(color)
    clone.SetLineWidth(2)
    if marker_style is not None:
        clone.SetMarkerStyle(marker_style)
        clone.SetMarkerSize(0.75)
    return clone


def hist_counts(hist) -> list[float]:
    return [float(hist.GetBinContent(i)) for i in range(1, hist.GetNbinsX() + 1)]


def fit_peak(hist, name: str):
    entries = hist.Integral(1, hist.GetNbinsX())
    if entries < 150:
        return None, {
            "fit_status": "skipped_low_entries",
            "peak_mass_GeV": "",
            "sigma_GeV": "",
            "signal_area_counts": "",
            "chi2": "",
            "ndof": "",
            "chi2_ndof": "",
        }

    max_bin = hist.GetMaximumBin()
    max_count = float(hist.GetBinContent(max_bin))
    side_bins = [
        i
        for i in range(1, hist.GetNbinsX() + 1)
        if hist.GetBinCenter(i) < 1.78 or hist.GetBinCenter(i) > 1.95
    ]
    background0 = sum(float(hist.GetBinContent(i)) for i in side_bins) / max(1, len(side_bins))
    amplitude0 = max(max_count - background0, 1.0)

    func = ROOT.TF1(
        name,
        "[0]*TMath::Gaus(x,[1],[2],0)+[3]+[4]*(x-1.865)+[5]*(x-1.865)*(x-1.865)",
        FIT_LOW,
        FIT_HIGH,
    )
    func.SetParameters(amplitude0, D0_MASS, 0.015, background0, 0.0, 0.0)
    func.SetParLimits(0, 0.0, max(10.0, max_count * 10.0))
    func.SetParLimits(1, 1.830, 1.895)
    func.SetParLimits(2, 0.004, 0.045)
    status = int(hist.Fit(func, "QNR", "", FIT_LOW, FIT_HIGH))
    ndof = int(func.GetNDF())
    chi2 = float(func.GetChisquare())
    mean = float(func.GetParameter(1))
    sigma = abs(float(func.GetParameter(2)))
    area = float(func.GetParameter(0) * sigma * math.sqrt(2.0 * math.pi) / BIN_WIDTH)
    touches_boundary = (
        mean <= 1.832
        or mean >= 1.893
        or sigma <= 0.0045
        or sigma >= 0.040
    )
    ok = status == 0 and ndof > 0 and not touches_boundary
    fit_status = "ok" if ok else f"limited_status_{status}"
    summary = {
        "fit_status": fit_status,
        "peak_mass_GeV": mean,
        "sigma_GeV": sigma,
        "signal_area_counts": area,
        "chi2": chi2,
        "ndof": ndof,
        "chi2_ndof": chi2 / ndof if ndof > 0 else "",
    }
    return func, summary


def style_hist(hist, title: str, marker_size: float = 0.65) -> None:
    hist.SetTitle(title)
    hist.GetXaxis().SetTitle("m(K#pi) [GeV]")
    hist.GetYaxis().SetTitle(f"Candidates / {BIN_WIDTH:.3f} GeV")
    hist.GetXaxis().SetTitleSize(0.045)
    hist.GetYaxis().SetTitleSize(0.045)
    hist.GetXaxis().SetLabelSize(0.040)
    hist.GetYaxis().SetLabelSize(0.040)
    hist.GetYaxis().SetTitleOffset(1.30)
    hist.SetMarkerStyle(20)
    hist.SetMarkerSize(marker_size)
    hist.SetLineColor(ROOT.kBlack)
    hist.SetMarkerColor(ROOT.kBlack)
    hist.SetMinimum(0.0)


def draw_cms_label(latex, x: float = 0.14, y: float = 0.93, size: float = 0.038) -> None:
    latex.SetNDC(True)
    latex.SetTextFont(42)
    latex.SetTextSize(size)
    latex.DrawLatex(x, y, "CMS Internal")


def render_inclusive(hist, fit_func, fit_summary: dict) -> None:
    canvas = ROOT.TCanvas("c_d0_peak_inclusive", "c_d0_peak_inclusive", 900, 700)
    canvas.SetLeftMargin(0.13)
    canvas.SetRightMargin(0.04)
    canvas.SetBottomMargin(0.13)
    canvas.SetTopMargin(0.13)

    style_hist(hist, "")
    hist.SetMaximum(max(1.0, hist.GetMaximum() * 1.38))
    hist.Draw("E1 X0")

    line = ROOT.TLine(D0_MASS, 0.0, D0_MASS, hist.GetMaximum() * 0.82)
    line.SetLineColor(ROOT.kGray + 2)
    line.SetLineStyle(2)
    line.SetLineWidth(2)
    line.Draw("same")

    if fit_func and str(fit_summary["fit_status"]).startswith("ok"):
        fit_func.SetLineColor(ROOT.kRed + 1)
        fit_func.SetLineWidth(2)
        fit_func.Draw("same")

    latex = ROOT.TLatex()
    draw_cms_label(latex)
    latex.SetTextSize(0.034)
    latex.DrawLatex(0.14, 0.84, "PbPb UPC 2023 data, #sqrt{s_{NN}} = 5.36 TeV")
    latex.DrawLatex(0.14, 0.79, "local limited D^{0} skim, DpassCutNominal")
    latex.DrawLatex(0.14, 0.74, "2 < p_{T}(D^{0}) < 12 GeV, |y(D^{0})| < 2")
    latex.SetTextSize(0.030)
    latex.DrawLatex(0.58, 0.84, f"N = {hist.Integral(1, hist.GetNbinsX()):.0f}")
    if fit_summary.get("peak_mass_GeV") != "":
        latex.DrawLatex(0.58, 0.79, f"#mu = {fit_summary['peak_mass_GeV']:.5f} GeV")
        latex.DrawLatex(0.58, 0.74, f"#sigma = {fit_summary['sigma_GeV']:.5f} GeV")

    canvas.RedrawAxis()
    canvas.SaveAs(str(OUTDIR / "d0_peak_data_nominal_inclusive.png"))
    canvas.SaveAs(str(OUTDIR / "d0_peak_data_nominal_inclusive.pdf"))


def render_analysis_bins(bin_results: list[dict]) -> None:
    canvas = ROOT.TCanvas("c_d0_peak_bins", "c_d0_peak_bins", 1500, 1200)
    canvas.Divide(3, 3, 0.001, 0.001)
    keepalive = []

    for idx, row in enumerate(bin_results, start=1):
        pad = canvas.cd(idx)
        pad.SetLeftMargin(0.14)
        pad.SetRightMargin(0.04)
        pad.SetBottomMargin(0.13)
        pad.SetTopMargin(0.12)
        hist = row["hist"]
        fit_func = row["fit_func"]
        fit_summary = row["fit_summary"]
        style_hist(hist, "", marker_size=0.50)
        hist.GetXaxis().SetTitleSize(0.048)
        hist.GetYaxis().SetTitleSize(0.048)
        hist.GetXaxis().SetLabelSize(0.040)
        hist.GetYaxis().SetLabelSize(0.040)
        hist.SetMaximum(max(1.0, hist.GetMaximum() * 1.55))
        hist.Draw("E1 X0")

        line = ROOT.TLine(D0_MASS, 0.0, D0_MASS, hist.GetMaximum() * 0.78)
        line.SetLineColor(ROOT.kGray + 2)
        line.SetLineStyle(2)
        line.Draw("same")
        keepalive.append(line)

        if fit_func and str(fit_summary["fit_status"]).startswith("ok"):
            fit_func.SetLineColor(ROOT.kRed + 1)
            fit_func.SetLineWidth(2)
            fit_func.Draw("same")
            keepalive.append(fit_func)

        latex = ROOT.TLatex()
        latex.SetNDC(True)
        latex.SetTextFont(42)
        latex.SetTextSize(0.052)
        latex.DrawLatex(0.17, 0.86, row["label"])
        latex.SetTextSize(0.044)
        latex.DrawLatex(0.17, 0.79, f"N = {hist.Integral(1, hist.GetNbinsX()):.0f}")
        if fit_summary.get("peak_mass_GeV") != "":
            latex.DrawLatex(0.17, 0.72, f"#mu = {fit_summary['peak_mass_GeV']:.4f}")
        keepalive.append(latex)
        pad.RedrawAxis()

    canvas.cd()
    canvas.SaveAs(str(OUTDIR / "d0_peak_data_nominal_analysis_bins.png"))
    canvas.SaveAs(str(OUTDIR / "d0_peak_data_nominal_analysis_bins.pdf"))


def render_mc_overlay(data_hist, mc_hists: list[dict], combined_mc_hist, mc_fit_func, mc_fit_summary: dict) -> None:
    canvas = ROOT.TCanvas("c_d0_peak_mc_overlay", "c_d0_peak_mc_overlay", 950, 720)
    canvas.SetLeftMargin(0.13)
    canvas.SetRightMargin(0.04)
    canvas.SetBottomMargin(0.13)
    canvas.SetTopMargin(0.13)

    data_norm = clone_normalized(data_hist, "h_data_norm", ROOT.kBlack, marker_style=20)
    combined_norm = clone_normalized(combined_mc_hist, "h_mc_combined_norm", ROOT.kRed + 1)
    combined_norm.SetLineWidth(3)
    combined_norm.SetMarkerSize(0.0)

    y_max = max(data_norm.GetMaximum(), combined_norm.GetMaximum())
    for row in mc_hists:
        row["norm"] = clone_normalized(row["hist"], "h_norm_" + row["key"], row["color"])
        y_max = max(y_max, row["norm"].GetMaximum())

    data_norm.SetTitle("")
    data_norm.GetXaxis().SetTitle("m(K#pi) [GeV]")
    data_norm.GetYaxis().SetTitle(f"Normalized candidates / {BIN_WIDTH:.3f} GeV")
    data_norm.GetXaxis().SetTitleSize(0.045)
    data_norm.GetYaxis().SetTitleSize(0.045)
    data_norm.GetXaxis().SetLabelSize(0.040)
    data_norm.GetYaxis().SetLabelSize(0.040)
    data_norm.GetYaxis().SetTitleOffset(1.30)
    data_norm.SetMinimum(0.0)
    data_norm.SetMaximum(y_max * 1.45 if y_max > 0 else 1.0)
    data_norm.Draw("E1 X0")

    combined_norm.Draw("hist same")
    for row in mc_hists:
        row["norm"].SetLineStyle(2)
        row["norm"].Draw("hist same")
    data_norm.Draw("E1 X0 same")

    line = ROOT.TLine(D0_MASS, 0.0, D0_MASS, data_norm.GetMaximum() * 0.80)
    line.SetLineColor(ROOT.kGray + 2)
    line.SetLineStyle(2)
    line.SetLineWidth(2)
    line.Draw("same")

    legend = ROOT.TLegend(0.50, 0.53, 0.93, 0.84)
    legend.SetBorderSize(0)
    legend.SetFillStyle(0)
    legend.SetTextSize(0.028)
    legend.AddEntry(data_norm, "data, DpassCutNominal", "lep")
    legend.AddEntry(combined_norm, "combined capped pThat0 MC", "l")
    for row in mc_hists:
        legend.AddEntry(row["norm"], row["label"], "l")
    legend.Draw()

    latex = ROOT.TLatex()
    draw_cms_label(latex)
    latex.SetTextSize(0.032)
    latex.DrawLatex(0.14, 0.84, "local limited skims")
    latex.DrawLatex(0.14, 0.79, "2 < p_{T}(D^{0}) < 12 GeV, |y(D^{0})| < 2")
    if mc_fit_summary.get("peak_mass_GeV") != "":
        latex.DrawLatex(0.14, 0.74, f"MC #mu = {mc_fit_summary['peak_mass_GeV']:.5f} GeV")

    canvas.RedrawAxis()
    canvas.SaveAs(str(OUTDIR / "d0_peak_data_mc_nominal_overlay.png"))
    canvas.SaveAs(str(OUTDIR / "d0_peak_data_mc_nominal_overlay.pdf"))


def write_summary(rows: list[dict]) -> None:
    fieldnames = [
        "sample",
        "bin",
        "selection",
        "path",
        "tree_entries",
        "draw_return",
        "hist_integral",
        "fit_status",
        "peak_mass_GeV",
        "sigma_GeV",
        "signal_area_counts",
        "chi2",
        "ndof",
        "chi2_ndof",
    ]
    with (OUTDIR / "d0_peak_fit_summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def write_hist_json(rows: list[dict]) -> None:
    payload = {
        "binning": {
            "low": MASS_LOW,
            "high": MASS_HIGH,
            "width": BIN_WIDTH,
            "nbins": NBINS,
        },
        "nominal_mass_GeV": D0_MASS,
        "histograms": [],
    }
    for row in rows:
        hist = row["hist"]
        payload["histograms"].append(
            {
                "sample": row["sample"],
                "bin": row["bin"],
                "selection": row["selection"],
                "path": row["path"],
                "tree_entries": row["tree_entries"],
                "draw_return": row["draw_return"],
                "hist_integral": float(hist.Integral(1, hist.GetNbinsX())),
                "counts": hist_counts(hist),
            }
        )
    (OUTDIR / "d0_peak_histograms.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def write_validation(summary_rows: list[dict], branch_report: dict[str, list[str]]) -> None:
    outputs = [
        "d0_peak_data_nominal_inclusive.png",
        "d0_peak_data_nominal_inclusive.pdf",
        "d0_peak_data_nominal_analysis_bins.png",
        "d0_peak_data_nominal_analysis_bins.pdf",
        "d0_peak_data_mc_nominal_overlay.png",
        "d0_peak_data_mc_nominal_overlay.pdf",
        "d0_peak_fit_summary.csv",
        "d0_peak_histograms.json",
    ]
    output_lines = "\n".join(f"- `{name}`" for name in outputs)
    sample_lines = "\n".join(
        f"- `{row['sample']}` `{row['bin']}`: {row['hist_integral']:.0f} candidates, fit `{row['fit_status']}`"
        for row in summary_rows
        if row["bin"] in {"inclusive", "combined_mc_inclusive"} or row["bin"].startswith("pt")
    )
    branch_lines = "\n".join(
        f"- `{sample}`: {', '.join(names)}" for sample, names in branch_report.items()
    )
    validation = f"""# D0 Peak Plot Validation

Date: 2026-06-16

## Status

PASS: D0 invariant-mass peak plots were made from the local limited skim set produced in `master_agent/forest_to_skim_run_2026-06-16/produced_skims`.

## Outputs

{output_lines}

## Command

```text
python3 plots/d0_peak_plots/make_d0_peak_plots.py
```

## Inputs

- Data skim: `{rel(DATA_SAMPLE['path'])}`; SHA256 `{sha256(DATA_SAMPLE['path'])}`
- MC skims: four capped pThat0 prompt/nonprompt BeamA/BeamB files from `{rel(SKIM_DIR)}`

## Selection

The data peak plots use `DpassCutNominal` plus the plotted mass and kinematic requirements.

Inclusive selection:

```text
{inclusive_selection(require_nominal=True)}
```

Analysis-bin plots use the contract pT/y binning: `2-5 GeV` with `-1 < y < 1`, and `5-8` plus `8-12 GeV` split into four rapidity bins from `-2` to `2`.

## Branches Required

{branch_lines}

## Fit Model

Gaussian signal plus quadratic polynomial background over `{FIT_LOW:.2f} < m(Kpi) < {FIT_HIGH:.2f} GeV`.

## Summary

{sample_lines}

## Limitations

- These plots are diagnostic peak plots from limited local derivative skims, not final raw-yield fits.
- The MC overlay uses only capped pThat0 samples and is area-normalized; it is not pThat-stitched or efficiency-reweighted.
- No trigger correction, luminosity correction, EMD pileup correction, or final systematic variation is applied.
"""
    (OUTDIR / "d0_peak_validation.md").write_text(validation)


def main() -> int:
    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)
    ROOT.gStyle.SetEndErrorSize(4)
    OUTDIR.mkdir(parents=True, exist_ok=True)

    required = ["Dmass", "Dpt", "Dy", "DpassCutNominal"]
    branch_report: dict[str, list[str]] = {}
    for sample in [DATA_SAMPLE, *MC_SAMPLES]:
        names = branch_names(sample["path"])
        missing = [name for name in required if name not in names]
        if missing:
            raise RuntimeError(f"{sample['path']} missing required branches: {missing}")
        branch_report[sample["key"]] = required

    summary_rows: list[dict] = []
    hist_rows: list[dict] = []

    data_hist, data_draw, data_entries = make_hist(
        DATA_SAMPLE["path"],
        "h_data_inclusive_nominal",
        inclusive_selection(require_nominal=True),
    )
    data_fit, data_fit_summary = fit_peak(data_hist, "fit_data_inclusive")
    data_row = {
        "sample": DATA_SAMPLE["key"],
        "bin": "inclusive",
        "selection": inclusive_selection(require_nominal=True),
        "path": rel(DATA_SAMPLE["path"]),
        "tree_entries": data_entries,
        "draw_return": data_draw,
        "hist_integral": float(data_hist.Integral(1, data_hist.GetNbinsX())),
        "hist": data_hist,
        **data_fit_summary,
    }
    summary_rows.append(data_row)
    hist_rows.append(data_row)

    bin_results = []
    for item in ANALYSIS_BINS:
        selection = base_selection(item["pt"], item["y"], require_nominal=True)
        hist, draw_return, entries = make_hist(DATA_SAMPLE["path"], "h_data_" + safe_name(item["key"]), selection)
        fit_func, fit_summary = fit_peak(hist, "fit_data_" + safe_name(item["key"]))
        row = {
            "sample": DATA_SAMPLE["key"],
            "bin": item["key"],
            "label": item["label"],
            "selection": selection,
            "path": rel(DATA_SAMPLE["path"]),
            "tree_entries": entries,
            "draw_return": draw_return,
            "hist_integral": float(hist.Integral(1, hist.GetNbinsX())),
            "hist": hist,
            "fit_func": fit_func,
            "fit_summary": fit_summary,
            **fit_summary,
        }
        bin_results.append(row)
        summary_rows.append(row)
        hist_rows.append(row)

    mc_rows = []
    combined_mc_hist = None
    for sample in MC_SAMPLES:
        hist, draw_return, entries = make_hist(
            sample["path"],
            "h_" + sample["key"] + "_inclusive_nominal",
            inclusive_selection(require_nominal=True),
        )
        if combined_mc_hist is None:
            combined_mc_hist = hist.Clone("h_mc_combined_inclusive_nominal")
            combined_mc_hist.SetDirectory(0)
        else:
            combined_mc_hist.Add(hist)
        fit_func, fit_summary = fit_peak(hist, "fit_" + sample["key"] + "_inclusive")
        row = {
            "sample": sample["key"],
            "label": sample["label"],
            "bin": "inclusive",
            "selection": inclusive_selection(require_nominal=True),
            "path": rel(sample["path"]),
            "tree_entries": entries,
            "draw_return": draw_return,
            "hist_integral": float(hist.Integral(1, hist.GetNbinsX())),
            "hist": hist,
            "fit_func": fit_func,
            "fit_summary": fit_summary,
            "color": sample["color"],
            "key": sample["key"],
            **fit_summary,
        }
        mc_rows.append(row)
        summary_rows.append(row)
        hist_rows.append(row)

    assert combined_mc_hist is not None
    mc_fit, mc_fit_summary = fit_peak(combined_mc_hist, "fit_mc_combined_inclusive")
    combined_row = {
        "sample": "mc_combined_pthat0",
        "bin": "combined_mc_inclusive",
        "selection": inclusive_selection(require_nominal=True),
        "path": ";".join(rel(sample["path"]) for sample in MC_SAMPLES),
        "tree_entries": sum(row["tree_entries"] for row in mc_rows),
        "draw_return": sum(row["draw_return"] for row in mc_rows),
        "hist_integral": float(combined_mc_hist.Integral(1, combined_mc_hist.GetNbinsX())),
        "hist": combined_mc_hist,
        **mc_fit_summary,
    }
    summary_rows.append(combined_row)
    hist_rows.append(combined_row)

    render_inclusive(data_hist, data_fit, data_fit_summary)
    render_analysis_bins(bin_results)
    render_mc_overlay(data_hist, mc_rows, combined_mc_hist, mc_fit, mc_fit_summary)

    write_summary(summary_rows)
    write_hist_json(hist_rows)
    write_validation(summary_rows, branch_report)

    print(
        json.dumps(
            {
                "status": "ok",
                "outdir": rel(OUTDIR),
                "data_inclusive_candidates": data_row["hist_integral"],
                "data_inclusive_peak_mass_GeV": data_fit_summary.get("peak_mass_GeV"),
                "combined_mc_candidates": combined_row["hist_integral"],
                "combined_mc_peak_mass_GeV": mc_fit_summary.get("peak_mass_GeV"),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
