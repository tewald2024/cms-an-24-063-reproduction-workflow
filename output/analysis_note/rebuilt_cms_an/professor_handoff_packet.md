# CMS AN-24-063 Rebuilt Note: Professor Handoff Packet

## Status

The rebuilt analysis note is ready for professor-level physics review.  The compiled PDF, TeX sources, generated figures, generated tables, strict input sidecars, source scripts, and audit trail are frozen by the rebuilt-note manifest.  The current result package has all 18 final cross-section rows populated and no manifest-missing artifacts; the latest freeze manifest tracks 261 files with zero missing.

Primary PDF:

- `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`

Primary review companion files:

- `output/analysis_note/rebuilt_cms_an/reviewer_signoff_packet.md`
- `output/analysis_note/rebuilt_cms_an/freeze_manifest.md`
- `output/analysis_note/rebuilt_cms_an/step_audits/step31_professor_readiness_pass.md`

## What This Note Reports

The note reports the 18-bin prompt-corrected \(\Dzero+\Dzerobar\) differential cross section in UPC PbPb collisions at \(\sqrt{s_{\mathrm{NN}}}=5.36~\mathrm{TeV}\), for the \(Xn0n/\gamma N\) and \(0nXn/N\gamma\) single-sided neutron-tag topologies.

The central values include the DLS3D prompt-fraction correction.  An inclusive-equivalent table with \(f_{\mathrm{prompt}}=1\) is included only as a bridge to the source-AN convention.

## What Is Ready

- The data route, Good-ZDC certification, topology assignment, trigger/luminosity convention, and high-\(p_{\mathrm{T}}\) trigger algebra are documented.
- The official 2024 forced-\(\Dzero\) MC efficiency inputs are used as the nominal efficiency source.
- The Twiki-primary frozen constrained-shape RooFit raw-yield package is used for all 18 bins, with edge-bin model envelopes propagated as uncertainty.
- The DLS3D prompt-fraction treatment is documented with final-bin, merged-bin, boundary/profile, and stress-test evidence.
- The systematic uncertainty model includes source-AN total assignments, auxiliary envelope checks, and a new covariance/correlation sidecar package.
- The PDF compiles cleanly and the high-risk pages from the latest passes have been rendered and visually checked.

## Main Sign-Off Choices

- Whether to approve the constrained-shape raw-yield policy and carry large edge-bin model envelopes as uncertainties.
- Whether to approve the DLS3D sparse-bin policy, including boundary/profile and \(p_{\mathrm{T}}\)-merged prompt-fraction uncertainties.
- Whether to keep the DLS3D profile interval as a separate asymmetric stress/profile uncertainty rather than promoting it into the printed systematic column.
- Whether the diagnostic-only theory treatment is acceptable for the current measurement-scope note.

## Suggested Review Path

1. Read the title page, abstract, and scope box.
2. Read Section 2 for the source-AN bridge and input/readiness map.
3. Read Sections 7, 8, 10, and 12 for the main policy choices: raw yields, prompt fraction, systematics, and final result.
4. Inspect Appendix G for raw-yield fit evidence, Appendix H for DLS3D evidence, and Appendix I for systematic/covariance evidence.
5. Use the reviewer sign-off packet to record approval or requested revisions.

## Not Claimed

- No separated direct/resolved final cross sections.
- No independent prompt/nonprompt cross-section measurement.
- No theory-constrained final observable and no final theory-agreement claim.
- No central HYDJET hadronic-contamination subtraction; it remains a zero-central upper-bound nuisance.

## Revision Rule

If a sign-off choice changes a numerical input, update the upstream input sidecar and rerun the table/plot/PDF/manifest chain.  Do not edit the final cross-section table by hand.
