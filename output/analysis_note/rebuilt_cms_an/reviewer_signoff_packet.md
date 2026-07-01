# CMS AN-24-063 Rebuilt Note: Reviewer Sign-Off Packet

This packet lists the policy choices that should be explicitly approved during professor and reviewer sign-off.  The note package is ready for review: the PDF compiles, the manifest has zero missing files, and all 18 final rows have the inputs needed for the cross-section calculation.

## Sign-Off Items

| Item | Proposed final treatment | Where documented | Reviewer decision |
|---|---|---|---|
| Reported observable and source-AN convention | Report the prompt-corrected \(\Dzero+\Dzerobar\) differential cross section as the central result; provide an \(f_{\mathrm{prompt}}=1\) inclusive-equivalent table only as the source-AN convention bridge. | Sections 1, 11--12; Appendix H | Approve / revise |
| Data source and certification | Use the Good-ZDC JSON and the Twiki-primary HiForward/HIPhysicsRawPrime UPC skim as the nominal data source. | Sections 3--4; Appendix K | Approve / revise |
| Trigger and luminosity convention | Use low-pT ZDCOR effective luminosity for 2--5 GeV and high-pT ZDCXOR+Jet8 luminosity with the leading-track trigger-efficiency map for 5--12 GeV.  The source-style and rebuilt denominator conventions are algebraically closed in the note, including the \(1.230180259\times1.089271259392=1.34~\mathrm{nb}^{-1}\) high-pT luminosity bridge and the large \(1/\epsilon_{\mathrm{trig}}\) factor. | Sections 3--4; Table 7; Figure 4; Appendix C and K | Approve / revise |
| Raw-yield extraction | Use the full Twiki-primary frozen constrained-shape RooFit package for all 18 bins; carry large edge-bin model envelopes as uncertainty rather than replacing bins with sideband counts.  The proof table now shows fit-window entries, validation signal/sideband counts, covariance quality, \(\chi^2/\mathrm{ndf}\), approximate \(p_{\chi^2}\), source-AN stat-target ratios, and dominant model variations. | Section 7; Table 14; Appendix G, Table 28 | Approve / revise |
| Prompt fraction / DLS3D | Use DLS3D final-source fits with AN-style merged-bin validation; expose the two low-\(f_{\mathrm{prompt}}\) danger bins with explicit stress tests, and use boundary/profile and pT-merged envelopes where individual final bins are weakly constrained.  Treat the DLS3D profile envelope as a separate asymmetric stress/profile uncertainty rather than hiding it in the printed AN-total systematic column. | Sections 8 and 10; Appendix H | Approve / revise |
| Official MC efficiency | Use the Twiki 2024 official forced-D0 MC denominator/numerator as the nominal efficiency source; retain local capped-pThat0 studies only as validation. | Section 6; Appendices D and F | Approve / revise |
| HYDJET contamination | Use zero central subtraction with an upper-bound nuisance; do not add an extra calculator uncertainty on top of the accepted AN-total systematic assignment. | Section 9; Appendix D | Approve / revise |
| Systematic-uncertainty convention | Use the accepted source-AN total systematic baseline with auxiliary upward envelope checks; avoid double-counting component studies on top of the assigned total.  The printed `Syst. [%]` column includes the source-AN Prompt component but excludes the separately tabulated DLS3D profile envelope unless reviewers choose a different promotion policy.  The covariance sidecar now provides a per-bin reconciliation table, correlation-family policy, relative/absolute covariance matrices, and correlation matrix for review or future combinations without changing the printed result. | Section 10; Table 22; Figure 16; Appendix I, Tables 34--35 | Approve / revise |
| Reflected topology and theory | Keep reflected-topology ratios and digitized theory ratios as diagnostics only; do not use them as correction factors or final theory interpretation.  A regenerated theory-interpretation package is outside the present measurement scope. | Section 12; Appendix J | Approve / revise |

## Mechanical Checks Already Completed

- Rebuilt PDF: `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- Freeze manifest: `output/analysis_note/rebuilt_cms_an/freeze_manifest.json`.
- Current manifest status: 261 tracked files, zero missing.
- Latest stale-status cleanup audit: Step 19 in the rebuilt-note audit trail.
- Latest editorial/sign-off pass audit: `output/analysis_note/rebuilt_cms_an/step_audits/step20_editorial_signoff_polish.md`.
- Latest PDF text and image-level stale-status review: `output/analysis_note/rebuilt_cms_an/step_audits/step21_pdf_text_visual_review.md`.
- Latest handoff-language and appendix image-label polish: `output/analysis_note/rebuilt_cms_an/step_audits/step22_handoff_language_polish.md`.
- Latest professor-facing wording polish: `output/analysis_note/rebuilt_cms_an/step_audits/step23_professor_facing_wording.md`.
- Latest reported-observable/source-AN convention pass: `output/analysis_note/rebuilt_cms_an/step_audits/step24_reported_observable_definition.md`.
- Latest prompt-fraction stress-test pass: `output/analysis_note/rebuilt_cms_an/step_audits/step25_prompt_fraction_stress_test.md`.
- Latest prompt-fraction uncertainty-accounting pass: `output/analysis_note/rebuilt_cms_an/step_audits/step26_prompt_uncertainty_accounting.md`.
- Latest source-AN delta bridge and theory-scope pass: `output/analysis_note/rebuilt_cms_an/step_audits/step27_source_an_delta_bridge.md`.
- Latest trigger/luminosity algebra proof pass: `output/analysis_note/rebuilt_cms_an/step_audits/step28_trigger_lumi_algebra.md`.
- Latest raw-yield model proof pass: `output/analysis_note/rebuilt_cms_an/step_audits/step29_raw_yield_model_proof.md`.
- Latest systematics covariance/correlation model pass: `output/analysis_note/rebuilt_cms_an/step_audits/step30_systematics_covariance_model.md`.

## Notes For Reviewers

- The note deliberately does not claim a final regenerated theory interpretation; theory material is retained only as historical/digitized diagnostic material.
- The primary sign-off choices are the DLS3D sparse-bin policy, the raw-yield edge-bin envelopes, and whether to keep the DLS3D profile envelope as a separate stress/profile uncertainty or promote it into the final systematic convention.
- If any item is revised, the corresponding input table should be changed upstream and the cross-section calculator rerun rather than editing the final result table by hand.
