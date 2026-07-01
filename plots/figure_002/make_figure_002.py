#!/usr/bin/env python3
"""Make Figure 002: resolved photoproduction schematic."""

from __future__ import annotations

import re
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[2]
OUTDIR = WORKDIR / "plots" / "figure_002"
CONTRACT_PATH = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"

PNG_NAME = "figure_002_resolved_photoproduction.png"
PDF_NAME = "figure_002_resolved_photoproduction.pdf"


def read_resolved_process_id() -> int:
    text = CONTRACT_PATH.read_text()
    match = re.search(r"^\s*resolved_process_id_nominal:\s*([0-9]+)\s*$", text, re.MULTILINE)
    if not match:
        raise RuntimeError("resolved_process_id_nominal was not found in analysis_contract.yaml")
    return int(match.group(1))


def draw_resolved_schematic(resolved_process_id: int) -> None:
    import ROOT

    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)

    canvas = ROOT.TCanvas("c_figure_002", "c_figure_002", 1100, 760)
    canvas.SetFillColor(ROOT.kWhite)
    canvas.SetLeftMargin(0.02)
    canvas.SetRightMargin(0.02)
    canvas.SetTopMargin(0.02)
    canvas.SetBottomMargin(0.02)
    canvas.Range(0, 0, 1, 1)

    keepalive = []

    def arrow(x1, y1, x2, y2, color=ROOT.kBlack, style=1, width=3, size=0.023):
        item = ROOT.TArrow(x1, y1, x2, y2, size, "|>")
        item.SetLineColor(color)
        item.SetFillColor(color)
        item.SetLineStyle(style)
        item.SetLineWidth(width)
        item.Draw()
        keepalive.append(item)
        return item

    def ellipse(x, y, rx, ry, line, fill=None, style=1, width=2):
        item = ROOT.TEllipse(x, y, rx, ry)
        item.SetLineColor(line)
        item.SetLineStyle(style)
        item.SetLineWidth(width)
        if fill is None:
            item.SetFillStyle(0)
        else:
            item.SetFillColor(fill)
        item.Draw()
        keepalive.append(item)
        return item

    def box(x1, y1, x2, y2, line, fill=None, style=1, width=2):
        item = ROOT.TBox(x1, y1, x2, y2)
        item.SetLineColor(line)
        item.SetLineStyle(style)
        item.SetLineWidth(width)
        if fill is None:
            item.SetFillStyle(0)
        else:
            item.SetFillColor(fill)
        item.Draw()
        keepalive.append(item)
        return item

    latex = ROOT.TLatex()
    latex.SetNDC(True)
    latex.SetTextFont(42)
    latex.SetTextColor(ROOT.kBlack)
    keepalive.append(latex)

    blue = ROOT.kAzure + 2
    blue_fill = ROOT.kAzure - 9
    photon = ROOT.kOrange + 7
    parton = ROOT.kGreen + 2
    hard = ROOT.kRed + 1
    remnant = ROOT.kGray + 2
    resolved_box = ROOT.kViolet + 1

    # Incoming ions and outgoing nuclear remnants.
    arrow(0.08, 0.72, 0.25, 0.72, blue, 1, 5)
    arrow(0.92, 0.28, 0.73, 0.28, blue, 1, 5)
    arrow(0.25, 0.72, 0.12, 0.90, blue, 2, 2, 0.020)
    arrow(0.73, 0.28, 0.88, 0.11, blue, 2, 2, 0.020)
    ellipse(0.08, 0.72, 0.035, 0.035, blue, blue_fill, 1, 2)
    ellipse(0.92, 0.28, 0.035, 0.035, blue, blue_fill, 1, 2)

    # Photon emission and resolved photon structure.
    arrow(0.25, 0.72, 0.39, 0.61, photon, 2, 4)
    box(0.36, 0.47, 0.57, 0.73, resolved_box, None, 2, 2)
    ellipse(0.43, 0.60, 0.045, 0.033, resolved_box, None, 1, 2)
    arrow(0.43, 0.60, 0.57, 0.51, parton, 1, 3, 0.020)
    arrow(0.43, 0.60, 0.63, 0.71, remnant, 2, 3, 0.020)
    arrow(0.43, 0.60, 0.52, 0.66, remnant, 2, 2, 0.016)

    # Target-parton leg and hard scattering.
    arrow(0.73, 0.28, 0.59, 0.49, parton, 1, 3, 0.020)
    ellipse(0.59, 0.49, 0.036, 0.036, hard, hard, 1, 2)
    arrow(0.59, 0.49, 0.82, 0.64, hard, 1, 4)
    arrow(0.59, 0.49, 0.83, 0.40, hard, 1, 4)

    # A few short strokes convey the resolved photon as a parton system without copying
    # any source-document diagram.
    arrow(0.395, 0.635, 0.470, 0.670, resolved_box, 1, 2, 0.012)
    arrow(0.390, 0.565, 0.475, 0.535, resolved_box, 1, 2, 0.012)
    arrow(0.455, 0.612, 0.515, 0.600, resolved_box, 1, 2, 0.012)

    latex.SetTextSize(0.045)
    latex.DrawLatex(0.055, 0.935, "Resolved photoproduction")

    latex.SetTextSize(0.030)
    latex.DrawLatex(0.055, 0.775, "photon emitter ion")
    latex.DrawLatex(0.120, 0.655, "outgoing ion")
    latex.DrawLatex(0.235, 0.590, "quasi-real #gamma")
    latex.DrawLatex(0.375, 0.765, "resolved photon")
    latex.DrawLatex(0.395, 0.680, "#gamma #rightarrow q#bar{q}, g, ...")
    latex.DrawLatex(0.335, 0.430, "photon parton")
    latex.DrawLatex(0.635, 0.738, "photon remnant")
    latex.DrawLatex(0.695, 0.235, "target ion")
    latex.DrawLatex(0.655, 0.335, "target parton")
    latex.DrawLatex(0.500, 0.440, "hard")
    latex.DrawLatex(0.482, 0.405, "scattering")
    latex.DrawLatex(0.745, 0.675, "Q#bar{Q} / jets")
    latex.DrawLatex(0.755, 0.365, "D^{0} final state")
    latex.DrawLatex(0.725, 0.070, "nuclear remnants")

    latex.SetTextSize(0.028)
    latex.DrawLatex(
        0.055,
        0.055,
        "PYTHIA8 nominal resolved label from contract: process ID %d, q + g #rightarrow q + g"
        % resolved_process_id,
    )

    canvas.RedrawAxis()
    canvas.SaveAs(str(OUTDIR / PNG_NAME))
    canvas.SaveAs(str(OUTDIR / PDF_NAME))
    canvas._figure_002_keepalive = keepalive


def write_plot_config(resolved_process_id: int) -> None:
    config = f"""figure: figure_002
input:
  analysis_contract: "master_agent/contracts/analysis_contract.yaml"
  source_fields:
    - "mc.resolved_process_id_nominal"
content:
  artifact_type: "conceptual schematic"
  photoproduction_mode: "resolved"
  resolved_process_id_nominal: {resolved_process_id}
  process_label: "q + g -> q + g"
  drawing_backend: "ROOT primitives"
  source_document_raster_used: false
outputs:
  png: "plots/figure_002/{PNG_NAME}"
  pdf: "plots/figure_002/{PDF_NAME}"
"""
    (OUTDIR / "figure_002_plot_config.yaml").write_text(config)


def write_command_log() -> None:
    command_log = f"""# Figure 002 Command Log

Working directory:

```text
{WORKDIR}
```

Generate all Figure 002 outputs:

```text
python3 plots/figure_002/make_figure_002.py
```

The script reads only the local analysis contract for the nominal resolved-process label and draws the schematic using ROOT graphics primitives.
"""
    (OUTDIR / "figure_002_command_log.md").write_text(command_log)


def write_validation(resolved_process_id: int) -> None:
    validation = f"""# Figure 002 Validation

Date: 2026-06-15

## Output Status

PASS: `{PNG_NAME}` and `{PDF_NAME}` were generated from code.

The schematic was drawn from ROOT primitives. No source-document raster image, caption, or prose was copied.

## Contract Input

Analysis contract:

```text
{CONTRACT_PATH.relative_to(WORKDIR)}
```

Resolved process ID used:

```text
{resolved_process_id}
```

The process label shown on the figure is the nominal resolved-selection label `q + g -> q + g`.

## Figure Content

The drawing shows:

- a photon-emitting ion;
- a quasi-real photon;
- the resolved photon as a partonic system;
- one photon-side parton entering the hard scattering;
- a photon remnant;
- a target-side parton entering the same hard scattering;
- outgoing heavy-quark or jet final-state objects and nuclear remnants.

This figure is a conceptual schematic, so no event histogram or MC count is attached to Figure 002. The process-ID validation histogram for the Figure 001/002 schematic group is archived with Figure 001.

## Command

Exact command used to produce the figure:

```text
python3 plots/figure_002/make_figure_002.py
```
"""
    (OUTDIR / "figure_002_validation.md").write_text(validation)


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    resolved_process_id = read_resolved_process_id()
    draw_resolved_schematic(resolved_process_id)
    write_plot_config(resolved_process_id)
    write_command_log()
    write_validation(resolved_process_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
