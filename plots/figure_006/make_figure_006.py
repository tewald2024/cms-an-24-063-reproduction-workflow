#!/usr/bin/env python3
"""Make Figure 006: offline ZDC energy-sum distributions and peak fits."""

from __future__ import annotations

import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[2]
OUTDIR = WORKDIR / "plots" / "figure_006"
CONTRACT_PATH = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"

SAMPLES = [
    {
        "key": "zerobias",
        "label": "ZeroBias control skim",
        "short_label": "ZeroBias",
        "root_url": (
            "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
            "Dzero_260212-hfle_HiForest_260218_HIPhysicsRawPrime0-5_HIRun2023A_ZB_374970.root"
        ),
        "note": "Available ZeroBias control skim, run 374970",
    },
    {
        "key": "data",
        "label": "2023 UPC D0 reduced skim",
        "short_label": "D0 skim",
        "root_url": (
            "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
            "Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_"
            "HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root"
        ),
        "note": "Available merged/reduced D0 skim, not the full 64M-event HIForward primary sample",
    },
]

TREE_NAME = "Tree"
BRANCHES = ["ZDCsumPlus", "ZDCsumMinus"]
X_MIN = 0.0
X_MAX = 14000.0
BIN_WIDTH = 100.0
NBINS = int((X_MAX - X_MIN) / BIN_WIDTH)
PNG_NAME = "figure_006_zdc_offline_energy_sums.png"
PDF_NAME = "figure_006_zdc_offline_energy_sums.pdf"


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
samples = {json.dumps(SAMPLES)}
tree_name = "{TREE_NAME}"
branches = {json.dumps(BRANCHES)}
x_min = {X_MIN}
x_max = {X_MAX}
nbins = {NBINS}

result = {{"ok": True, "samples": []}}

for sample in samples:
    f = ROOT.TFile.Open(sample["root_url"], "READ")
    if not f or f.IsZombie():
        result["samples"].append({{"ok": False, "sample": sample, "failure": "open_failed"}})
        continue
    t = f.Get(tree_name)
    if not t:
        result["samples"].append({{"ok": False, "sample": sample, "failure": "missing_tree"}})
        continue
    branch_names = [b.GetName() for b in t.GetListOfBranches()]
    missing = [b for b in branches if b not in branch_names]
    if missing:
        result["samples"].append({{"ok": False, "sample": sample, "failure": "missing_branches", "missing": missing, "branches": branch_names}})
        continue
    t.SetBranchStatus("*", 0)
    for branch in branches:
        t.SetBranchStatus(branch, 1)
    sample_result = {{
        "ok": True,
        "sample": sample,
        "entries": int(t.GetEntries()),
        "tree_name": tree_name,
        "branches_used": branches,
        "histograms": {{}},
    }}
    for branch in branches:
        hname = "h_" + sample["key"] + "_" + branch
        hist = ROOT.TH1D(hname, "", nbins, x_min, x_max)
        draw_return = int(t.Draw(branch + ">>" + hname, branch + ">=%g && " % x_min + branch + "<%g" % x_max, "goff"))
        counts = [int(round(hist.GetBinContent(i))) for i in range(1, hist.GetNbinsX() + 1)]
        sample_result["histograms"][branch] = {{
            "draw_return": draw_return,
            "counts": counts,
            "underflow": int(round(hist.GetBinContent(0))),
            "overflow": int(round(hist.GetBinContent(hist.GetNbinsX() + 1))),
        }}
    result["samples"].append(sample_result)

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


def hist_from_counts(ROOT, name: str, counts: list[int], color: int):
    hist = ROOT.TH1D(name, "", NBINS, X_MIN, X_MAX)
    for idx, value in enumerate(counts, start=1):
        hist.SetBinContent(idx, value)
        hist.SetBinError(idx, math.sqrt(value) if value > 0 else 0.0)
    hist.SetLineColor(color)
    hist.SetLineWidth(2)
    hist.SetMarkerColor(color)
    return hist


def fit_peaks(ROOT, hist, side: str, sample_key: str, color: int):
    windows = {
        "ZDCsumPlus": [(1400, 3400), (3500, 6000), (5600, 8800)],
        "ZDCsumMinus": [(1400, 3800), (3900, 6800), (6000, 10200)],
    }[side]
    expected = {
        "ZDCsumPlus": [2500, 4700, 7000],
        "ZDCsumMinus": [2600, 5200, 7300],
    }[side]
    fits = []
    for idx, ((lo, hi), mean0) in enumerate(zip(windows, expected), start=1):
        amp0 = max(hist.GetBinContent(hist.FindBin(x)) for x in range(int(lo), int(hi), 100))
        func = ROOT.TF1(f"fit_{sample_key}_{side}_{idx}n", "gaus", lo, hi)
        func.SetParameters(max(amp0, 1.0), mean0, 700.0 if idx == 1 else 1400.0)
        func.SetParLimits(0, 0.1, max(amp0 * 10.0, 1.0))
        func.SetParLimits(1, lo, hi)
        func.SetParLimits(2, 100.0, max(hi - lo, 100.0))
        func.SetLineColor(color)
        func.SetLineStyle(2 + idx)
        func.SetLineWidth(2)
        status = int(hist.Fit(func, "QNRB", "", lo, hi))
        mean = float(func.GetParameter(1))
        sigma = abs(float(func.GetParameter(2)))
        sigma_upper = hi - lo
        touches_boundary = (
            (mean - lo) < 1.0
            or (hi - mean) < 1.0
            or (sigma - 100.0) < 1.0
            or (sigma_upper - sigma) < 1.0
        )
        valid_overlay = status == 0 and lo <= mean <= hi and 100.0 <= sigma <= (hi - lo) and not touches_boundary
        fits.append(
            {
                "peak": f"{idx}n",
                "side": "plus" if side == "ZDCsumPlus" else "minus",
                "fit_range_GeV": [lo, hi],
                "status": status,
                "amplitude": float(func.GetParameter(0)),
                "mean_GeV": mean,
                "sigma_GeV": sigma,
                "overlay_drawn": valid_overlay,
                "diagnostic_status": "ok" if valid_overlay else "limited_or_not_converged",
                "function": func,
            }
        )
    return fits


def render(result: dict, plus_threshold: int, minus_threshold: int) -> list[dict]:
    import ROOT

    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)

    colors = {"ZDCsumPlus": ROOT.kRed + 1, "ZDCsumMinus": ROOT.kBlue + 1}
    fit_rows = []
    draw_objects = []

    canvas = ROOT.TCanvas("c_figure_006", "c_figure_006", 1300, 650)
    canvas.Divide(2, 1, 0.02, 0.0)

    for pad_idx, sample_result in enumerate(result["samples"], start=1):
        if not sample_result.get("ok"):
            continue
        sample = sample_result["sample"]
        pad = canvas.cd(pad_idx)
        pad.SetLogy(True)
        pad.SetLeftMargin(0.12)
        pad.SetRightMargin(0.07)
        pad.SetTopMargin(0.16)
        pad.SetBottomMargin(0.13)

        h_plus = hist_from_counts(
            ROOT,
            f"h_{sample['key']}_plus_local",
            sample_result["histograms"]["ZDCsumPlus"]["counts"],
            colors["ZDCsumPlus"],
        )
        h_minus = hist_from_counts(
            ROOT,
            f"h_{sample['key']}_minus_local",
            sample_result["histograms"]["ZDCsumMinus"]["counts"],
            colors["ZDCsumMinus"],
        )

        ymax = max(h_plus.GetMaximum(), h_minus.GetMaximum(), 10.0)
        h_plus.SetMaximum(ymax * 20.0)
        h_plus.SetMinimum(0.5)
        h_plus.SetTitle("")
        h_plus.GetXaxis().SetTitle("ZDC offline energy sum [GeV]")
        h_plus.GetYaxis().SetTitle("Events / 100 GeV")
        h_plus.GetXaxis().SetTitleSize(0.045)
        h_plus.GetYaxis().SetTitleSize(0.045)
        h_plus.GetXaxis().SetLabelSize(0.038)
        h_plus.GetYaxis().SetLabelSize(0.038)
        h_plus.GetYaxis().SetTitleOffset(1.25)
        h_plus.Draw("HIST")
        h_minus.Draw("HIST SAME")
        draw_objects.extend([h_plus, h_minus])

        for hist, branch in [(h_plus, "ZDCsumPlus"), (h_minus, "ZDCsumMinus")]:
            fits = fit_peaks(ROOT, hist, branch, sample["key"], colors[branch])
            for fit in fits:
                draw_objects.append(fit["function"])
                if fit["overlay_drawn"]:
                    fit["function"].Draw("SAME")
                fit_rows.append({k: v for k, v in fit.items() if k != "function"} | {"sample": sample["key"]})

        for x, color in [(plus_threshold, colors["ZDCsumPlus"]), (minus_threshold, colors["ZDCsumMinus"])]:
            line = ROOT.TLine(x, 0.5, x, ymax * 10.0)
            line.SetLineColor(color)
            line.SetLineStyle(7)
            line.SetLineWidth(2)
            line.Draw("SAME")
            draw_objects.append(line)

        legend = ROOT.TLegend(0.58, 0.66, 0.88, 0.82)
        legend.SetBorderSize(0)
        legend.SetFillStyle(0)
        legend.SetTextFont(42)
        legend.SetTextSize(0.032)
        legend.AddEntry(h_plus, "ZDC Plus", "l")
        legend.AddEntry(h_minus, "ZDC Minus", "l")
        legend.Draw()
        draw_objects.append(legend)

        latex = ROOT.TLatex()
        latex.SetNDC(True)
        latex.SetTextFont(42)
        latex.SetTextSize(0.038)
        latex.DrawLatex(0.15, 0.93, "CMS Internal")
        latex.SetTextSize(0.031)
        latex.DrawLatex(0.15, 0.875, sample["short_label"])
        latex.DrawLatex(0.23, 0.785, "TS2 - TS1 offline signal")
        draw_objects.append(latex)

    canvas.Update()
    canvas.SaveAs(str(OUTDIR / PNG_NAME))
    canvas.SaveAs(str(OUTDIR / PDF_NAME))
    return fit_rows


def write_csvs(result: dict, fit_rows: list[dict]) -> None:
    with (OUTDIR / "figure_006_zdc_histograms.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["sample", "branch", "bin_low_GeV", "bin_high_GeV", "events"])
        for sample_result in result["samples"]:
            if not sample_result.get("ok"):
                continue
            sample = sample_result["sample"]["key"]
            for branch in BRANCHES:
                counts = sample_result["histograms"][branch]["counts"]
                for idx, value in enumerate(counts):
                    writer.writerow([sample, branch, X_MIN + idx * BIN_WIDTH, X_MIN + (idx + 1) * BIN_WIDTH, value])

    with (OUTDIR / "figure_006_zdc_peak_fits.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "sample",
                "side",
                "peak",
                "fit_range_GeV",
                "status",
                "diagnostic_status",
                "overlay_drawn",
                "amplitude",
                "mean_GeV",
                "sigma_GeV",
            ],
        )
        writer.writeheader()
        for row in fit_rows:
            writer.writerow(row)


def write_command_log() -> None:
    text = f"""# Figure 006 Command Log

Working directory:

```text
{WORKDIR}
```

Generate all Figure 006 outputs:

```text
python3 plots/figure_006/make_figure_006.py
```

The script reads compact histograms from CERN through delegated credentials:

```text
ssh -o GSSAPIAuthentication=yes -o GSSAPIDelegateCredentials=yes lxplus.cern.ch python3 -
```

No ROOT input file is copied locally.
"""
    (OUTDIR / "figure_006_command_log.md").write_text(text)


def write_config(plus_threshold: int, minus_threshold: int) -> None:
    text = f"""figure: figure_006
input:
  samples:
    - key: zerobias
      root_url: "{SAMPLES[0]['root_url']}"
      label: "{SAMPLES[0]['label']}"
    - key: data
      root_url: "{SAMPLES[1]['root_url']}"
      label: "{SAMPLES[1]['label']}"
  tree: "{TREE_NAME}"
  branches: {BRANCHES}
histogram:
  x_min_GeV: {X_MIN}
  x_max_GeV: {X_MAX}
  bin_width_GeV: {BIN_WIDTH}
thresholds_from_contract:
  zdc_plus_xn_threshold_GeV: {plus_threshold}
  zdc_minus_xn_threshold_GeV: {minus_threshold}
outputs:
  png: "plots/figure_006/{PNG_NAME}"
  pdf: "plots/figure_006/{PDF_NAME}"
"""
    (OUTDIR / "figure_006_plot_config.yaml").write_text(text)


def write_validation(result: dict, fit_rows: list[dict], stderr: str, plus_threshold: int, minus_threshold: int) -> None:
    sample_lines = []
    for sample_result in result["samples"]:
        sample = sample_result["sample"]
        sample_lines.append(
            f"- `{sample['key']}`: `{sample['root_url']}`, entries `{sample_result.get('entries')}`, note: {sample['note']}"
        )

    fit_json = json.dumps(
        [
            {
                "sample": row["sample"],
                "side": row["side"],
                "peak": row["peak"],
                "mean_GeV": round(row["mean_GeV"], 3),
                "sigma_GeV": round(row["sigma_GeV"], 3),
                "fit_range_GeV": row["fit_range_GeV"],
                "status": row["status"],
                "diagnostic_status": row["diagnostic_status"],
                "overlay_drawn": row["overlay_drawn"],
            }
            for row in fit_rows
        ],
        indent=2,
    )
    text = f"""# Figure 006 Validation

Date: 2026-06-15

## Output Status

PASS: `{PNG_NAME}` and `{PDF_NAME}` were generated from real data branches and ROOT graphics.

No source-document raster image or prose was copied.

## Inputs

{chr(10).join(sample_lines)}

Tree:

```text
{TREE_NAME}
```

Branches used:

```text
{', '.join(BRANCHES)}
```

The available samples differ from the original-document example sizes: the ZeroBias control skim has about 2.35M entries rather than the quoted approximate 3M example, and the data-side panel uses the accessible merged/reduced 2023 D0 skim rather than the full HIForward primary sample. The figure labels and this validation report state the actual inputs used.

## Histogram And Fits

Binning:

```text
{NBINS} bins from {X_MIN:.0f} to {X_MAX:.0f} GeV, width {BIN_WIDTH:.0f} GeV
```

Threshold markers from `master_agent/contracts/analysis_contract.yaml`:

```text
ZDC plus Xn threshold = {plus_threshold} GeV
ZDC minus Xn threshold = {minus_threshold} GeV
```

Gaussian peak-fit summaries:

```json
{fit_json}
```

The fits are diagnostic Gaussian fits over fixed ranges around the expected 1n, 2n, and 3n peak regions; they are not used as final calibration constants. Fits are overlaid only when the constrained Gaussian converges away from parameter boundaries. Boundary-limited or non-converged fits are still reported in the table as diagnostics for the accessible samples.

## Commands

Exact command used to produce the figure:

```text
python3 plots/figure_006/make_figure_006.py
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
    (OUTDIR / "figure_006_validation.md").write_text(text)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    plus_threshold, minus_threshold = read_thresholds()
    cache_path = OUTDIR / "figure_006_zdc_histogram_data.json"
    if "--use-cache" in sys.argv:
        if not cache_path.exists():
            raise RuntimeError("--use-cache was requested, but no histogram sidecar exists")
        result = json.loads(cache_path.read_text())
        stderr = "Rerendered from existing real-data histogram sidecar; no remote command was run for this render."
    else:
        result, stderr = run_remote_extraction()
        cache_path.write_text(json.dumps(result, indent=2, sort_keys=True))
    failures = [s for s in result["samples"] if not s.get("ok")]
    if failures:
        raise RuntimeError("One or more samples failed: %s" % failures)
    fit_rows = render(result, plus_threshold, minus_threshold)
    write_csvs(result, fit_rows)
    write_command_log()
    write_config(plus_threshold, minus_threshold)
    write_validation(result, fit_rows, stderr, plus_threshold, minus_threshold)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
