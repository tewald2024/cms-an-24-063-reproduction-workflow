# Step 18: Reviewer-Readiness Pass

Date: 2026-06-30

## Scope

This pass reviewed the rebuilt 74-page CMS AN-24-063 package against the freeze manifest.  The goal was to check that the major final-note claims are backed by frozen TeX, generated tables, generated figures, strict CSV/JSON inputs, or explicit policy decisions in the audit trail.

## Mechanical Review Gates

- Full LaTeX compile: passed with TeX Live.
- PDF length: 74 pages.
- Compile-log scan: no warning/error/undefined-reference/overfull/underfull hits from the configured scan.
- PDF text extraction: 74 pages extracted with the bundled Python `pypdf` runtime for token scans.
- Risk-token scan: no active `TODO`, `TBD`, `FIXME`, placeholder, unresolved, undefined, or draft-language hits after edits.
- Freeze manifest: regenerated after this pass; all tracked files present.

## Fixes Made During This Pass

- Extended `scripts/build_rebuilt_an_freeze_manifest.py` so the freeze manifest captures graphics referenced through the rebuilt note's `\appplot` and `\apptwoplot` appendix macros, not only raw `\includegraphics` calls.
- Regenerated the freeze manifest.  The manifest now tracks the appendix validation figures as source inputs rather than leaving them implicit.
- Reworded the title-page scope box from "requiring explicit review" to "made explicit for review".
- Reworded the appendix artifact statement from "this draft" to "this rebuilt note".
- Reworded the generated cross-section calculation preflight row from the debug-like "all-ready flag true" to "all-ready check passed".
- Regenerated rebuilt-note tables and recompiled the PDF after the wording fixes.

## Claim-to-Evidence Review

| Claim area | Reviewer-readiness status | Evidence in frozen package |
|---|---|---|
| Scope, topology, and binning | Ready for review | Title page, Sections 1--2, generated binning table, final 18-row result table. |
| Dataset, JSON, and luminosity | Ready for review | Section 3, certification table, normalization table, `final_run_period_certification_json_summary.csv`, trigger/luminosity strict-input audits. |
| Trigger, ZDC, and HF gap | Ready for review | Section 4, event-selection table, normalization table, Appendix C validation figures, HF-threshold sidecars. |
| Official MC and efficiency | Ready for review | Section 6, final paper MC-efficiency figures, `final_mc_efficiency_systematic_sidecar.csv`, official-MC appendix figures. |
| Raw yields | Ready for review with explicit policy | Section 7, raw-yield tables, representative and full-bin fit figures, Twiki-primary frozen-policy CSV/JSON files. |
| Prompt fraction / DLS3D | Ready for review with explicit policy | Section 8, prompt-fraction table, DLS3D figures, Twiki-primary DLS3D fit and strict-input promotion files. |
| EMD, HYDJET, branching, particle-antiparticle convention | Ready for review with explicit policy | Section 9, small-corrections table, EMD/HYDJET promotion audits. |
| Systematics | Ready for review with explicit policy | Section 10, systematics policy table, component matrix, HF-threshold scan, AN-total override sidecar. |
| Final cross sections | Ready for review | Sections 11--12, final cross-section CSV/summary, cross-section calculation table, final cross-section figure and numerical table. |
| Reflection and theory figures | Diagnostic only | Section 12 and Appendix J explicitly state these do not change the reported observable. |
| Rebuild provenance | Ready for review | Step audit trail, freeze manifest, source scripts, generated tables, and strict input files. |

## Remaining Human Review Focus

These are not mechanical blockers, but they are the choices most likely to deserve human sign-off:

- The final observable is \(\Dzero+\Dzerobar\) only; the note does not report separated prompt/nonprompt or direct/resolved cross sections.
- The raw-yield central policy is the frozen constrained-shape RooFit extraction, with large edge-bin model envelopes carried as uncertainty.
- The prompt-fraction policy uses AN-style merged-bin validation and boundary/profile or \(\pt\)-merged uncertainties for weak final bins.
- The systematic model uses the accepted AN-total override with sidecar-driven upward assignments and avoids re-summing component studies on top of the assigned total.
- HYDJET is treated as a zero-central upper-bound nuisance, not as a central subtraction.
- Theory comparison remains diagnostic only; fresh final theory tables and EMD no-breakup maps are outside the current non-theory closure scope.
- Original AN figure coverage is functional rather than one-to-one where summary dashboards replace historical screenshots.

## Visual QA

Rendered and inspected representative pages touched by this pass:

- front matter/title/status page;
- cross-section calculation page;
- appendix audit-manifest page;
- appendix review-checklist pages.

No clipping, broken table layout, or unreadable text was observed on those rendered pages.

## Outcome

The rebuilt AN package is now mechanically reviewer-ready: it compiles cleanly, has a complete zero-missing freeze manifest, and states the central measurement and policy choices explicitly.  The remaining work is human physics review and sign-off on the explicit policy choices above, not recovery from unresolved production blockers.
