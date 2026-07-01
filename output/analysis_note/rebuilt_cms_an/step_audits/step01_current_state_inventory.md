# Step 1 current-state inventory and gap map

Date: 2026-06-30

Scope: current long rebuilt note at
`output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.

## Inputs inspected

- `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`
- `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.toc`
- `output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex`
- `output/analysis_note/rebuilt_cms_an/sections/*.tex`
- `output/analysis_note/rebuilt_cms_an/tables/*.tex`
- `output/analysis_note/cmsan_24_063_reviewer_agent_run_20260629.md`
- `output/analysis_note/cmsan_24_063_original_an_plot_coverage.md`
- `output/analysis_note/cmsan_24_063_paper_outline.md`
- `output/analysis_note/cmsan_24_063_non_theory_freeze_manifest.md`

## Current build snapshot

- PDF title metadata: `CMS AN-24-063 analysis note`
- PDF author metadata: `CMS Heavy Ion analysis`
- Page count: 65
- Paper size: letter
- Main body pages: 1--20, plus title/TOC page
- Appendices: A--L, pages 21--65
- Current scope in note: populated 18-bin measurement chain with explicit
  analysis choices and diagnostic theory comparison.

## Section map

| Section | Starts on page | Current role |
|---|---:|---|
| Title/TOC | roman page | Title, abstract, status box, contents |
| 1 Introduction and Physics Motivation | 1 | Physics motivation and topology schematic |
| 2 Analysis Overview | 2 | Flow, readiness table, explicit analysis policies |
| 3 Data Samples and Certification | 3 | Good-ZDC JSON, run range, Twiki-primary sample |
| 4 Trigger, ZDC, and HF Gap Selection | 4 | Topology branches, HLT/ZDC/HF, normalization fields |
| 5 D0 Reconstruction and Candidate Selection | 6 | `DpassCutNominal`, cuts, final binning |
| 6 Signal MC and Efficiency Corrections | 7 | Official 2024 MC, pThat, correction maps |
| 7 Raw-Yield Extraction | 9 | Twiki-primary frozen constrained-shape policy |
| 8 Prompt Fraction and DLS3D Treatment | 12 | DLS3D prompt fraction, AN-style merged validation |
| 9 Other Corrections | 15 | EMD, HYDJET, branching, particle/antiparticle |
| 10 Systematic Uncertainties | 15 | AN-total baseline plus component raises |
| 11 Cross-Section Calculation | 17 | Equation and propagation convention |
| 12 Final Results and Diagnostics | 18 | Final cross sections, reflected ratio, diagnostic theory |
| A Original AN Figure Coverage | 21 | Functional coverage map |
| B Topology and Process References | 21 | Process/topology references |
| C Trigger, ZDC, HF, and Rapidity-Gap Validation | 22 | Trigger/ZDC/HF validation appendices |
| D Event Selection, HYDJET, and MC Efficiency | 33 | HYDJET and official-MC efficiency evidence |
| E D0 Reconstruction and Selection Checks | 38 | D0 cut and mass-stability validation |
| F MC pThat, Sample Identity, and Reweighting Validation | 44 | MC manifest/pThat/reweighting checks |
| G Raw-Yield Validation and Full Mass-Fit Pages | 47 | Raw-yield dashboards and 18 nominal fit panels |
| H DLS3D Prompt-Fraction Validation | 53 | DLS3D fit/template validation |
| I Systematics Validation | 56 | Systematic component dashboards |
| J Theory, Interpretation, and Provenance | 58 | Diagnostic theory/reference material |
| K Run-Period and Monitoring Provenance | 60 | Operational provenance |
| L Review Checklist Summary | 62 | Scoped review status |

## Main-body figure inventory

Current main-body figures:

1. Topology schematic.
2. Analysis-chain flow.
3. Certification JSON coverage.
4. Normalization summary.
5. Final binning map.
6. Correction-factor maps.
7. MC-efficiency closure.
8. Mass-fit examples.
9. Raw-yield summary.
10. Raw-yield systematic variations.
11. Prompt-fraction validation and propagation.
12. DLS3D prompt-fraction fit examples.
13. Small-correction policies.
14. Systematics breakdown.
15. HF-threshold response.
16. Final corrected cross sections.
17. Reflected-topology diagnostic ratio.
18. Diagnostic data/theory comparison.

Assessment: the main figure set is coherent and result-focused.  It is not a
one-for-one recreation of the original 75-figure AN; the one-for-one burden is
handled, where possible, by appendices and coverage mapping.

## Main-body table inventory

Current main-body tables and included source files:

- Readiness summary: `tables/readiness_table.tex`
- Explicit analysis conventions table: inline in Section 2
- Certification JSON summary: `tables/certification_table.tex`
- Event-selection and trigger branch convention:
  `tables/event_selection_table.tex`
- HLT path mapping: inline in Section 4
- Trigger/luminosity fields: `tables/normalization_table.tex`
- D0 candidate selection: inline in Section 5
- Final binning: `tables/binning_table.tex`
- Raw-yield inputs: `tables/raw_yield_table.tex`
- AN-style DLS3D validation: `tables/an_style_dls3d_validation_table.tex`
- Prompt-fraction inputs: `tables/prompt_fraction_table.tex`
- Small corrections: `tables/small_corrections_table.tex`
- Systematics mapping: `tables/systematics_table.tex`
- Final cross sections: `tables/cross_section_table.tex`

Assessment: the table set is now close to reviewer-auditable.  The next weak
point is not table count; it is source-of-truth traceability for each central
table and whether some appendix-only validation evidence should be promoted to
compact audit tables.

## Current strengths

1. The long note is the active main AN, not the 15-page compact note.
2. The PDF is 65 pages and has a coherent main-body/appendix split.
3. The main body contains a clear measurement chain and final result table.
4. All 18 final cross-section bins are populated.
5. The current title/status/overview language is much less blocker-like than
   earlier drafts.
6. Raw-yield evidence has moved to the Twiki-primary 18-bin frozen-policy
   package with mass-fit panels in Appendix G.
7. DLS3D prompt-fraction treatment now includes AN-style merged-bin validation
   and final-bin boundary/profile uncertainty language.
8. Official 2024 MC is treated as the nominal MC source.
9. Trigger/luminosity and HF-threshold information is present in both main text
   and appendices.
10. The note explicitly states that theory is diagnostic unless fresh theory
    tables are supplied or a scope waiver is accepted.

## Current gaps and caveats

The gaps below are ranked by importance for making the note more reviewable.

### P0: Scope decision for theory equivalence

The strict reviewer-agent verdict remains `PASS WITH REQUIRED FIXES` because
the current theory material is diagnostic rather than original-AN equivalent.
This is not a hidden problem in the note: Section 12 and Appendix J say theory
is diagnostic.  However, the project needs a clear decision:

- either keep the note as a scoped non-theory measurement note; or
- build the full original-AN theory-validation/comparison chain.

Near-term recommendation: keep the current non-theory scope explicit unless the
user asks to invest in theory.  Do not spend the next step on theory, because
the user already said not to worry about theory earlier.

### P1: Source-of-truth traceability

The note has many tables and figures, but the main text does not yet provide a
single concise map from central numbers to upstream CSV/JSON/plot-generation
scripts.  The freeze manifest contains hashes and source files, but this is not
integrated into the current step-by-step improvement state.

Why it matters: source traceability is the fastest way to make the note feel
reproducible rather than hand-assembled.

Recommended next step: Step 2, source-of-truth and artifact map.

### P1: D0 selection-variable visual coverage

Appendix E contains useful D0 cut-quality, selection-ranking, and mass-stability
validation.  The strict original-AN reviewer still flagged missing one-for-one
topological-variable distributions from original Figures 23--31.

Decision needed later:

- add original-style before/after and data/MC variable distributions; or
- strengthen the explicit replacement-policy statement.

Recommended timing: after source-of-truth map, because plot production needs
to know which data/MC artifacts are authoritative.

### P1: Trigger original-style visual coverage

Section 4 and Appendix C now contain strong trigger-sidecar provenance and
final-bin correction matrices.  The strict reviewer still wanted original-style
leading-track 2D trigger-efficiency maps and closure/variation visuals, or an
explicit replacement sign-off.

Decision needed later:

- produce original-style trigger maps if source sidecars support them; or
- add a compact replacement-policy table and reviewer sign-off wording.

### P1: Event-efficiency original-style visual coverage

Appendix D contains official 2024 MC stage matrices and projections, but the
strict reviewer noted these are not exact original-style Figures 20--22.

Decision needed later:

- produce original-style map/projection pages; or
- label the current official-MC stage/projection figures as accepted functional
  replacements.

### P1: Raw-yield policy and goodness summary

The raw-yield central policy is now strong: all 18 final bins converge with
covariance quality 3, and systematic variations are documented.  The remaining
reviewer issue is policy sign-off on the constrained global shape, no central
swapped component, and large edge-bin model envelopes.

Possible improvement:

- add a compact goodness/pull/toy summary table in Section 7 or Appendix G so
  the policy is easier to review without reading dashboards.

### P1: Prompt-fraction policy sign-off

The DLS3D section is improved, but final prompt fractions include boundary
and profile treatments, including low values that differ sharply from the
original AN expectation.  The current note explains this as a strict-bin
statistics/policy treatment.

Possible improvement:

- add a compact policy table that separates direct constraining fits, boundary
  fits, pT-merged/profile rows, and assigned uncertainty type.

### P2: Appendix readability

The appendices are comprehensive but still dense and dashboard-heavy.  Each
appendix has an opening sentence, but many pages still read as evidence
attachments rather than a guided validation narrative.

Possible improvement:

- add short "what this appendix proves" paragraphs and reduce repeated
  dashboard vocabulary.

### P2: Main-body figure/table source captions

Captions are mostly clear.  The next improvement is to make captions more
self-contained about whether a plot is central, diagnostic, or validation-only.

Possible improvement:

- run a caption-by-caption pass after the source-of-truth map is written.

## Section-by-section gap map

| Section | State | Main gap |
|---|---|---|
| Title/status | Good | Needs final scope decision only if theory becomes in-scope |
| Introduction | Good | Could add one sentence on why direct/resolved are not separated |
| Overview | Good | Needs source-of-truth map reference later |
| Data/certification | Good | Could cite exact input JSON paths more explicitly |
| Trigger/ZDC/HF | Good, caveated | Original-style trigger visual replacement not fully closed |
| D0 reconstruction | Good, caveated | Missing original-style selection-variable distributions |
| Signal MC/efficiency | Good, caveated | Original-style efficiency-map replacement not fully closed |
| Raw yields | Strong, caveated | Add compact goodness/pull/toy/policy summary |
| DLS3D prompt fraction | Good, caveated | Add compact row-policy summary or sign-off language |
| Other corrections | Good | Source traceability could be clearer |
| Systematics | Good | Component-source map would strengthen reproducibility |
| Cross-section calc | Good | Needs source-of-truth map tie-in |
| Results | Good | Theory remains diagnostic by scope |
| Appendices | Comprehensive | Need readability/source-map polish |
| Reviewer checklist | Honest scoped summary | Update after any new replacement/sign-off decisions |

## Recommended execution order from here

1. Step 2: source-of-truth and artifact map.
2. Step 13: raw-yield goodness/policy compact table decision.
3. Step 15: DLS3D policy compact table decision.
4. Step 8: D0 selection visual-coverage decision.
5. Step 11: event-efficiency replacement decision.
6. Step 6 or Step 20: trigger appendix readability/replacement decision.
7. Step 23/24: language and caption polish.
8. Step 25: full PDF visual QA.
9. Step 26: final reproducibility manifest.

## Next single step

Proceed to Step 2: build the source-of-truth and artifact map.

This is the highest-value next step because it supports every later decision:
raw-yield tables, prompt fractions, correction maps, systematics, and final
cross sections all become easier to review once the note has a single map from
each central artifact to its upstream source.
