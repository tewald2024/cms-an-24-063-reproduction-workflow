#!/usr/bin/env python3
"""Make Figure 008: rapidity-gap pass/fail event-shape checks."""

from __future__ import annotations

import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[2]
OUTDIR = WORKDIR / "plots" / "figure_008"
CONTRACT_PATH = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"

SAMPLE = {
    "key": "data",
    "label": "2023 UPC D0 reduced skim",
    "root_url": (
        "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
        "Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_"
        "HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root"
    ),
    "note": "Available merged/reduced 2023 D0 skim from the local Twiki inventory.",
}

TREE_NAME = "Tree"
PNG_NAME = "figure_008_gap_pass_fail_event_shape.png"
PDF_NAME = "figure_008_gap_pass_fail_event_shape.pdf"

BASELINE_SELECTION = (
    "selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && "
    "(isL1ZDCOr || isL1ZDCXORJet8)"
)

SELECTIONS = [
    {
        "category": "gammaN",
        "label": "Xn0n / gammaN",
        "side": "HF plus gap side",
        "status": "pass",
        "selection": f"({BASELINE_SELECTION}) && ZDCgammaN && gapgammaN",
    },
    {
        "category": "gammaN",
        "label": "Xn0n / gammaN",
        "side": "HF plus gap side",
        "status": "fail",
        "selection": f"({BASELINE_SELECTION}) && ZDCgammaN && !gapgammaN",
    },
    {
        "category": "Ngamma",
        "label": "0nXn / Ngamma",
        "side": "HF minus gap side",
        "status": "pass",
        "selection": f"({BASELINE_SELECTION}) && ZDCNgamma && gapNgamma",
    },
    {
        "category": "Ngamma",
        "label": "0nXn / Ngamma",
        "side": "HF minus gap side",
        "status": "fail",
        "selection": f"({BASELINE_SELECTION}) && ZDCNgamma && !gapNgamma",
    },
    {
        "category": "combined",
        "label": "Both topologies",
        "side": "side-dependent gap",
        "status": "pass",
        "selection": (
            f"({BASELINE_SELECTION}) && "
            "((ZDCgammaN && gapgammaN) || (ZDCNgamma && gapNgamma))"
        ),
    },
    {
        "category": "combined",
        "label": "Both topologies",
        "side": "side-dependent gap",
        "status": "fail",
        "selection": (
            f"({BASELINE_SELECTION}) && "
            "((ZDCgammaN && !gapgammaN) || (ZDCNgamma && !gapNgamma))"
        ),
    },
]

HISTOGRAMS = [
    {
        "key": "gammaN_hfemax",
        "panel": True,
        "category": "gammaN",
        "title": "Xn0n: HF plus gap variable",
        "expression": "HFEMaxPlus",
        "x_title": "Max PF-candidate energy on HF plus side [GeV]",
        "x_min": 0.0,
        "x_max": 40.0,
        "bin_width": 0.5,
        "threshold_name": "hf_plus",
    },
    {
        "key": "Ngamma_hfemax",
        "panel": True,
        "category": "Ngamma",
        "title": "0nXn: HF minus gap variable",
        "expression": "HFEMaxMinus",
        "x_title": "Max PF-candidate energy on HF minus side [GeV]",
        "x_min": 0.0,
        "x_max": 40.0,
        "bin_width": 0.5,
        "threshold_name": "hf_minus",
    },
    {
        "key": "combined_ntrack",
        "panel": True,
        "category": "combined",
        "title": "Track activity",
        "expression": "nTrackInAcceptanceHP",
        "x_title": "High-purity tracks in acceptance",
        "x_min": 0.0,
        "x_max": 80.0,
        "bin_width": 1.0,
        "threshold_name": None,
    },
    {
        "key": "combined_nvertex",
        "panel": True,
        "category": "combined",
        "title": "Vertex multiplicity",
        "expression": "nVtx",
        "x_title": "Reconstructed vertices",
        "x_min": 0.0,
        "x_max": 4.0,
        "bin_width": 1.0,
        "threshold_name": None,
    },
    {
        "key": "combined_clus_npixels",
        "panel": False,
        "category": "combined",
        "title": "Pixel-hit occupancy",
        "expression": "clusComp_nPixHits",
        "x_title": "Pixel hits entering cluster compatibility",
        "x_min": 0.0,
        "x_max": 10000.0,
        "bin_width": 100.0,
        "threshold_name": None,
    },
]


def read_gap_thresholds() -> dict[str, float]:
    text = CONTRACT_PATH.read_text()
    plus = re.search(r"nominal_HF_plus_threshold_GeV:\s*([0-9.]+)", text)
    minus = re.search(r"nominal_HF_minus_threshold_GeV:\s*([0-9.]+)", text)
    if not plus or not minus:
        raise RuntimeError("Could not read HF rapidity-gap thresholds from analysis contract")
    return {"hf_plus": float(plus.group(1)), "hf_minus": float(minus.group(1))}


def required_branches() -> list[str]:
    branch_names = {
        "selectedVtxFilter",
        "cscTightHalo2015Filter",
        "nVtx",
        "isL1ZDCOr",
        "isL1ZDCXORJet8",
        "ZDCgammaN",
        "ZDCNgamma",
        "gapgammaN",
        "gapNgamma",
    }
    for hist in HISTOGRAMS:
        branch_names.add(hist["expression"])
    return sorted(branch_names)


REMOTE_SCRIPT = f"""
import json
import ROOT

ROOT.gROOT.SetBatch(True)
ROOT.EnableImplicitMT(8)
sample = json.loads(r'''{json.dumps(SAMPLE)}''')
tree_name = "{TREE_NAME}"
selections = json.loads(r'''{json.dumps(SELECTIONS)}''')
histograms = json.loads(r'''{json.dumps(HISTOGRAMS)}''')
required_branches = json.loads(r'''{json.dumps(required_branches())}''')

result = {{
    "ok": True,
    "sample": sample,
    "tree_name": tree_name,
    "required_branches": required_branches,
    "branches": [],
    "histograms": [],
    "selection_counts": [],
}}

f = ROOT.TFile.Open(sample["root_url"], "READ")
if not f or f.IsZombie():
    result.update({{"ok": False, "failure": "open_failed"}})
else:
    t = f.Get(tree_name)
    if not t:
        result.update({{"ok": False, "failure": "missing_tree"}})
    else:
        result["entries"] = int(t.GetEntries())
        branch_names = []
        for br in t.GetListOfBranches():
            name = br.GetName()
            branch_names.append(name)
            result["branches"].append({{
                "name": name,
                "class": br.GetClassName(),
                "title": br.GetTitle(),
            }})
        missing = [name for name in required_branches if name not in branch_names]
        if missing:
            result.update({{
                "ok": False,
                "failure": "missing_branches",
                "missing": missing,
            }})
        else:
            # Book every action before touching any result. RDataFrame then
            # executes one shared event loop for all counts and histograms.
            df = ROOT.RDataFrame(t)
            count_actions = []
            count_by_category_status = {{}}
            for selection in selections:
                action = df.Filter(selection["selection"]).Count()
                count_actions.append((selection, action))
                count_by_category_status[(selection["category"], selection["status"])] = action

            hist_actions = []
            for hist in histograms:
                nbins = int(round((hist["x_max"] - hist["x_min"]) / hist["bin_width"]))
                matching_selections = [s for s in selections if s["category"] == hist["category"]]
                for selection in matching_selections:
                    hname = "h_" + hist["key"] + "_" + selection["status"]
                    action = df.Filter(selection["selection"]).Histo1D(
                        (hname, "", nbins, hist["x_min"], hist["x_max"]),
                        hist["expression"],
                    )
                    hist_actions.append((hist, selection, action))

            if count_actions:
                count_actions[0][1].GetValue()

            for selection, action in count_actions:
                count = int(action.GetValue())
                result["selection_counts"].append({{
                    "category": selection["category"],
                    "status": selection["status"],
                    "label": selection["label"],
                    "side": selection["side"],
                    "selection": selection["selection"],
                    "entries": count,
                }})

            for hist, selection, action in hist_actions:
                root_hist = action.GetValue()
                counts = [
                    int(round(root_hist.GetBinContent(i)))
                    for i in range(1, root_hist.GetNbinsX() + 1)
                ]
                selected_count = int(count_by_category_status[(selection["category"], selection["status"])].GetValue())
                result["histograms"].append({{
                    "histogram_key": hist["key"],
                    "panel": hist["panel"],
                    "category": hist["category"],
                    "title": hist["title"],
                    "expression": hist["expression"],
                    "x_title": hist["x_title"],
                    "x_min": hist["x_min"],
                    "x_max": hist["x_max"],
                    "bin_width": hist["bin_width"],
                    "threshold_name": hist["threshold_name"],
                    "status": selection["status"],
                    "selection_label": selection["label"],
                    "selection_side": selection["side"],
                    "selection": selection["selection"],
                    "draw_return": selected_count,
                    "counts": counts,
                    "underflow": int(round(root_hist.GetBinContent(0))),
                    "overflow": int(round(root_hist.GetBinContent(root_hist.GetNbinsX() + 1))),
                    "entries_in_plot_range": int(sum(counts)),
                    "mean_in_plot_range": float(root_hist.GetMean()),
                    "rms_in_plot_range": float(root_hist.GetRMS()),
                    "minimum": None,
                    "maximum": None,
                }})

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


def hist_from_counts(ROOT, row: dict, color: int, linestyle: int):
    nbins = int(round((row["x_max"] - row["x_min"]) / row["bin_width"]))
    hist = ROOT.TH1D("local_" + row["histogram_key"] + "_" + row["status"], "", nbins, row["x_min"], row["x_max"])
    total = sum(row["counts"])
    for idx, value in enumerate(row["counts"], start=1):
        scaled = float(value) / total if total else 0.0
        hist.SetBinContent(idx, scaled)
        hist.SetBinError(idx, math.sqrt(value) / total if value > 0 and total else 0.0)
    hist.SetLineColor(color)
    hist.SetMarkerColor(color)
    hist.SetLineStyle(linestyle)
    hist.SetLineWidth(3)
    return hist


def render(result: dict, thresholds: dict[str, float]) -> None:
    import ROOT

    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)

    panel_keys = [hist["key"] for hist in HISTOGRAMS if hist["panel"]]
    rows_by_key_status = {
        (row["histogram_key"], row["status"]): row
        for row in result["histograms"]
        if row["histogram_key"] in panel_keys
    }

    canvas = ROOT.TCanvas("c_figure_008", "c_figure_008", 1300, 1000)
    canvas.Divide(2, 2, 0.02, 0.02)
    keepalive = []

    colors = {"pass": ROOT.kGreen + 2, "fail": ROOT.kRed + 1}
    styles = {"pass": 1, "fail": 2}

    for pad_idx, key in enumerate(panel_keys, start=1):
        pass_row = rows_by_key_status[(key, "pass")]
        fail_row = rows_by_key_status[(key, "fail")]

        pad = canvas.cd(pad_idx)
        pad.SetLeftMargin(0.13)
        pad.SetRightMargin(0.05)
        pad.SetTopMargin(0.14)
        pad.SetBottomMargin(0.13)
        if key.endswith("hfemax"):
            pad.SetLogy(True)

        h_pass = hist_from_counts(ROOT, pass_row, colors["pass"], styles["pass"])
        h_fail = hist_from_counts(ROOT, fail_row, colors["fail"], styles["fail"])
        keepalive.extend([h_pass, h_fail])

        ymax = max(h_pass.GetMaximum(), h_fail.GetMaximum(), 1e-5)
        ymin = 2e-6 if key.endswith("hfemax") else 0.0
        h_pass.SetMinimum(ymin)
        h_pass.SetMaximum(ymax * (30.0 if key.endswith("hfemax") else 1.45))
        h_pass.SetTitle("")
        h_pass.GetXaxis().SetTitle(pass_row["x_title"])
        h_pass.GetYaxis().SetTitle("Unit-normalized events")
        h_pass.GetXaxis().SetTitleSize(0.044)
        h_pass.GetYaxis().SetTitleSize(0.044)
        h_pass.GetXaxis().SetLabelSize(0.036)
        h_pass.GetYaxis().SetLabelSize(0.036)
        h_pass.GetYaxis().SetTitleOffset(1.25)
        h_pass.Draw("HIST")
        h_fail.Draw("HIST SAME")

        threshold_name = pass_row.get("threshold_name")
        if threshold_name:
            threshold = thresholds[threshold_name]
            line = ROOT.TLine(threshold, ymin if ymin > 0 else 0.0, threshold, h_pass.GetMaximum() * 0.75)
            line.SetLineColor(ROOT.kGray + 2)
            line.SetLineStyle(7)
            line.SetLineWidth(2)
            line.Draw("SAME")
            keepalive.append(line)

        legend = ROOT.TLegend(0.56, 0.70, 0.91, 0.85)
        legend.SetBorderSize(0)
        legend.SetFillStyle(0)
        legend.SetTextFont(42)
        legend.SetTextSize(0.031)
        legend.AddEntry(h_pass, "Gap pass", "l")
        legend.AddEntry(h_fail, "Gap fail", "l")
        if threshold_name:
            legend.AddEntry(0, f"threshold = {thresholds[threshold_name]:.1f} GeV", "")
        legend.Draw()
        keepalive.append(legend)

        latex = ROOT.TLatex()
        latex.SetNDC(True)
        latex.SetTextFont(42)
        latex.SetTextSize(0.040)
        latex.DrawLatex(0.15, 0.93, "CMS Internal")
        latex.SetTextSize(0.032)
        latex.DrawLatex(0.15, 0.875, pass_row["title"])
        latex.SetTextSize(0.028)
        latex.DrawLatex(
            0.15,
            0.825,
            f"pass {pass_row['draw_return']:,}, fail {fail_row['draw_return']:,}",
        )
        keepalive.append(latex)

    canvas._figure_008_keepalive = keepalive
    canvas.Update()
    canvas.SaveAs(str(OUTDIR / PNG_NAME))
    canvas.SaveAs(str(OUTDIR / PDF_NAME))


def write_csvs(result: dict, thresholds: dict[str, float]) -> None:
    with (OUTDIR / "figure_008_gap_event_shape_histograms.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "histogram_key",
                "category",
                "status",
                "expression",
                "bin_low",
                "bin_high",
                "events",
                "unit_normalized_events",
            ]
        )
        for row in result["histograms"]:
            total = sum(row["counts"])
            for idx, value in enumerate(row["counts"]):
                low = row["x_min"] + idx * row["bin_width"]
                high = low + row["bin_width"]
                scaled = float(value) / total if total else 0.0
                writer.writerow(
                    [
                        row["histogram_key"],
                        row["category"],
                        row["status"],
                        row["expression"],
                        low,
                        high,
                        value,
                        scaled,
                    ]
                )

    with (OUTDIR / "figure_008_gap_event_shape_summary.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "histogram_key",
                "category",
                "status",
                "expression",
                "draw_return",
                "entries_in_plot_range",
                "underflow",
                "overflow",
                "mean_in_plot_range",
                "rms_in_plot_range",
                "minimum",
                "maximum",
                "threshold_name",
                "threshold_value",
                "selection",
            ]
        )
        for row in result["histograms"]:
            threshold_name = row.get("threshold_name")
            writer.writerow(
                [
                    row["histogram_key"],
                    row["category"],
                    row["status"],
                    row["expression"],
                    row["draw_return"],
                    row["entries_in_plot_range"],
                    row["underflow"],
                    row["overflow"],
                    row["mean_in_plot_range"],
                    row["rms_in_plot_range"],
                    row["minimum"],
                    row["maximum"],
                    threshold_name or "",
                    thresholds.get(threshold_name, "") if threshold_name else "",
                    row["selection"],
                ]
            )

    with (OUTDIR / "figure_008_gap_event_shape_selection_counts.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["category", "status", "label", "side", "selection", "entries"],
        )
        writer.writeheader()
        for row in result["selection_counts"]:
            writer.writerow(row)


def write_command_log() -> None:
    text = f"""# Figure 008 Command Log

Working directory:

```text
{WORKDIR}
```

Local requirements files inspected before implementation:

```text
master_agent/PLOT_AND_CHECK_MATRIX.md
master_agent/STANDALONE_ANALYSIS_BLUEPRINT.md
master_agent/ANALYSIS_REPRODUCTION_WORKFLOW.md
master_agent/TWIKI_DATASET_INVENTORY.md
master_agent/contracts/analysis_contract.yaml
plots/figure_006/make_figure_006.py
plots/figure_007/make_figure_007.py
plots/figure_001/figure_001_process_id_data.json
```

Attempted source-PDF text helper:

```text
pdftotext master_agent/D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf -
```

Result: `pdftotext` was not installed. The Figure 008 intent was resolved from the local matrix and blueprint instead: gap pass/fail event-shape checks.

Generate all Figure 008 outputs:

```text
python3 plots/figure_008/make_figure_008.py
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
    (OUTDIR / "figure_008_command_log.md").write_text(text)


def write_config(thresholds: dict[str, float]) -> None:
    text = {
        "figure": "figure_008",
        "intent": "gap pass/fail event-shape checks",
        "input": {
            "sample": SAMPLE,
            "tree": TREE_NAME,
            "required_branches": required_branches(),
        },
        "baseline_selection": BASELINE_SELECTION,
        "selections": SELECTIONS,
        "histograms": HISTOGRAMS,
        "thresholds_from_contract": {
            "nominal_HF_plus_threshold_GeV": thresholds["hf_plus"],
            "nominal_HF_minus_threshold_GeV": thresholds["hf_minus"],
        },
        "outputs": {
            "png": f"plots/figure_008/{PNG_NAME}",
            "pdf": f"plots/figure_008/{PDF_NAME}",
        },
    }
    (OUTDIR / "figure_008_plot_config.json").write_text(json.dumps(text, indent=2, sort_keys=True))


def write_validation(result: dict, stderr: str, thresholds: dict[str, float]) -> None:
    branch_count = len(result.get("branches", []))
    selection_counts = json.dumps(result["selection_counts"], indent=2, sort_keys=True)
    plotted_summary = [
        {
            "histogram_key": row["histogram_key"],
            "category": row["category"],
            "status": row["status"],
            "expression": row["expression"],
            "draw_return": row["draw_return"],
            "entries_in_plot_range": row["entries_in_plot_range"],
            "underflow": row["underflow"],
            "overflow": row["overflow"],
            "mean_in_plot_range": round(row["mean_in_plot_range"], 6),
            "rms_in_plot_range": round(row["rms_in_plot_range"], 6),
        }
        for row in result["histograms"]
    ]
    text = f"""# Figure 008 Validation

Date: 2026-06-15

## Output Status

PASS: `{PNG_NAME}` and `{PDF_NAME}` were generated from real 2023 UPC data-skim branches and ROOT graphics.

No source-document raster image or prose was copied.

## Figure Intent

The local plot matrix assigns Figure 008-010 to rapidity-gap and HF event-selection validation. Figure 008 is implemented as the gap pass/fail event-shape check: events are split by the side-dependent nominal HF rapidity-gap flags, then compared in the HF gap variable and independent event-shape observables.

## Input

Sample:

```text
{SAMPLE['root_url']}
```

Tree:

```text
{TREE_NAME}
```

Tree entries:

```text
{result.get('entries')}
```

Branches discovered:

```text
{branch_count}
```

Required branches:

```text
{', '.join(required_branches())}
```

## Selection

Baseline applied before the gap pass/fail split:

```text
{BASELINE_SELECTION}
```

Nominal HF gap thresholds from `master_agent/contracts/analysis_contract.yaml`:

```text
HF plus = {thresholds['hf_plus']} GeV
HF minus = {thresholds['hf_minus']} GeV
```

Selection counts:

```json
{selection_counts}
```

## Histogram Checks

The rendered panels are unit-normalized so pass/fail shapes can be compared despite different yields. Raw counts, underflow, and overflow are preserved in the CSV and JSON sidecars.

Histogram summary:

```json
{json.dumps(plotted_summary, indent=2, sort_keys=True)}
```

The `combined_clus_npixels` histogram is written to the sidecar files as an additional occupancy check but is not drawn in the four-panel figure.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_008/make_figure_008.py
```

Remote extraction command used inside the script:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

Remote stderr:

```text
{stderr.strip() or "(empty)"}
```

## Limitations

The input is the accessible merged/reduced D0 skim listed in the local dataset inventory, not a freshly rebuilt full HIForward primary forest. This is adequate for the Figure 008 gap pass/fail diagnostic because the required derived gap, topology, trigger, vertex/filter, HF-maximum, track, and cluster-compatibility branches are present and were checked before plotting.
"""
    (OUTDIR / "figure_008_validation.md").write_text(text)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    thresholds = read_gap_thresholds()
    cache_path = OUTDIR / "figure_008_gap_event_shape_data.json"
    if "--use-cache" in sys.argv:
        if not cache_path.exists():
            raise RuntimeError("--use-cache was requested, but no event-shape sidecar exists")
        result = json.loads(cache_path.read_text())
        stderr = "Rerendered from existing real-data event-shape sidecar; no remote command was run for this render."
    else:
        result, stderr = run_remote_extraction()
        cache_path.write_text(json.dumps(result, indent=2, sort_keys=True))
    if not result.get("ok"):
        raise RuntimeError("Figure 008 extraction failed: %s" % result)
    render(result, thresholds)
    write_csvs(result, thresholds)
    write_command_log()
    write_config(thresholds)
    write_validation(result, stderr, thresholds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
