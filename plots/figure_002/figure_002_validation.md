# Figure 002 Validation

Date: 2026-06-15

## Output Status

PASS: `figure_002_resolved_photoproduction.png` and `figure_002_resolved_photoproduction.pdf` were generated from code.

The schematic was drawn from ROOT primitives. No source-document raster image, caption, or prose was copied.

## Contract Input

Analysis contract:

```text
master_agent/contracts/analysis_contract.yaml
```

Resolved process ID used:

```text
113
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
