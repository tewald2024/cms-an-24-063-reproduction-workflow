# Step 4 Section 2 roadmap rewrite

Date: 2026-06-30

Scope: `output/analysis_note/rebuilt_cms_an/sections/02_analysis_overview.tex`.

## Purpose

Make Section 2 work as the reader's roadmap for the full analysis note.  The
section should connect the front-page scope to the measurement flow, central
numerical inputs, nominal-versus-validation boundary, explicit policy choices,
and appendix review map.

## Changes

- Rewrote Section 2 around the measured object: the 18-bin
  \(\Dzero+\Dzerobar\) differential cross section in the \xngamman{} and
  \ngammagamma{} topologies.
- Clarified the calculation flow from Good-ZDC certified data through topology
  assignment, \(\Dzero\) reconstruction, mass fits, correction stack, and
  Eq.~\ref{eq:xsec}.
- Added a compact roadmap table mapping each analysis step to:
  - nominal input or decision;
  - main-body review location;
  - appendix review location.
- Strengthened the nominal-versus-validation distinction:
  - nominal inputs enter Eq.~\ref{eq:xsec} and the strict correction table;
  - validation products support provenance, closure, stability, and original-AN
    figure coverage;
  - validation products do not change the result unless promoted into the
    correction table or systematic assignment.
- Kept the readiness table but placed it in the overview narrative as the
  completeness check for the 18-bin correction/result chain.
- Reworked the explicit policy table so it now points to review locations for:
  - direct/resolved treatment;
  - prompt/nonprompt treatment;
  - raw-yield frozen policy;
  - DLS3D prompt-fraction policy;
  - HYDJET contamination policy;
  - theory and reflected-topology diagnostic status.
- Added float barriers and then compacted the roadmap table to preserve reading
  order without creating a large blank page.

## Verification

- Rebuilt the AN PDF with the LaTeX compile wrapper using TeX Live.
- Output PDF is now 66 pages.
- Targeted log scan found no real `Warning`, `Undefined`, `Overfull`,
  `Underfull`, `Rerun`, or error diagnostics.  The only matched line was the
  package-identification line for `rerunfilecheck`.
- Rendered and visually checked physical PDF pages 4--6:
  - Section 2 begins cleanly;
  - analysis-flow figure is correctly placed;
  - roadmap table is compact and readable;
  - readiness table and policy table are readable;
  - Section 3 starts cleanly after the overview.

## Result

Step 4 is complete.  A reviewer can now understand the measurement chain,
nominal inputs, validation boundary, policy choices, and appendix review path
from Section 2 alone.

## Next recommended step

Proceed to Step 5: strengthen the data certification and luminosity section so
the Good-ZDC JSON, Twiki-primary data source, run/LS counts, and normalization
boundary are auditable without needing to infer them from later sections.
