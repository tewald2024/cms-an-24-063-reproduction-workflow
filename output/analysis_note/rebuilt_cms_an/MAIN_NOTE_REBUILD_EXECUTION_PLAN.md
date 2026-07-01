# CMS AN-24-063 main-note rebuild execution plan

Date: 2026-06-30

This plan is for improving the long rebuilt analysis note in
`output/analysis_note/rebuilt_cms_an/`.  The operating rule is to do one
step at a time: complete the step, rebuild or audit if relevant, record the
result, and only then move to the next step.

## Target

Produce a long CMS-style internal analysis note that can be read as a coherent
measurement note, not as a blocker log.  The note should:

- keep the central measurement chain clear in the main body;
- keep provenance, full plot coverage, and validation dashboards in appendices;
- make every nonstandard policy explicit as an analysis choice;
- separate nominal inputs from diagnostics and historical sidecars;
- compile cleanly and render cleanly after each material pass;
- preserve enough original-AN coverage that a reviewer can map old figures,
  methods, and tables to the rebuilt note.

## Global execution rules

1. Change one category of content per step.
2. Before editing a section, read the relevant current TeX and available source
   sidecars.
3. After editing TeX, compile the rebuilt note and scan the LaTeX log.
4. For layout-sensitive edits, render the affected PDF pages and inspect them.
5. Keep a short audit note for each completed step under
   `output/analysis_note/rebuilt_cms_an/step_audits/`.
6. Do not hide caveats.  Convert them into either nominal-input statements,
   uncertainty treatments, diagnostics, or explicit analysis choices.
7. Do not add page count for its own sake.  Add content only when it makes the
   note easier to review, reproduce, or trust.

## Definition of done

The rebuild is in a strong state when all of these are true:

- the PDF compiles with no LaTeX warning, overfull, underfull, undefined,
  or multiply-defined-reference hits in the targeted log scan;
- title, abstract, status box, and Section 2 state the exact analysis scope;
- each main-body section has a clear narrative: input, method, validation,
  result, and how it feeds the cross-section table;
- every figure in the main body has a reason to be there and is referenced in
  nearby prose;
- every table is readable and tied to either a calculation input or a review
  decision;
- Appendix A maps the original AN figure set to the rebuilt note;
- the reviewer-checklist appendix agrees with the main-body scope;
- the final result table, correction inputs, raw-yield inputs, prompt-fraction
  inputs, and systematic inputs are mutually consistent;
- diagnostics and theory comparisons are clearly marked as diagnostics if they
  are not final measurement inputs.

## Phase 0: current-state control

### Step 1: Current-state inventory and gap map

Goal: create a concise but complete map of what the current rebuilt AN contains,
what supporting artifacts exist, and what gaps remain relative to a stronger
reviewable note.

Inputs:
- current rebuilt TeX and PDF;
- reviewer-agent report;
- original AN reviewer checklist;
- original AN figure coverage file;
- section build spec and paper outline;
- non-theory closure/freeze manifests.

Deliverables:
- `step_audits/step01_current_state_inventory.md`
- list of current page count, sections, tables, and main-body figures;
- gap map by section;
- ranking of next steps by value and risk.

Acceptance criteria:
- no TeX edits required;
- inventory must identify the next single step with enough specificity to act.

### Step 2: Source-of-truth and artifact map

Goal: make a single source map for all numerical inputs and plots used in the
main note.

Deliverables:
- `step_audits/step02_source_of_truth_map.md`
- table mapping each main-body number/table/plot to CSV/JSON/ROOT/plot source;
- list of stale or duplicate artifacts that should not be cited as nominal.

Acceptance criteria:
- every central input in Eq. (cross-section calculation) has an upstream file;
- every diagnostic-only input is labeled diagnostic.

## Phase 1: front matter and scope

### Step 3: Title, abstract, and status box hardening

Goal: make the first page read like an internal CMS AN with an honest but
confident scope statement.

Actions:
- revise title/subtitle if needed;
- tighten abstract to state observable, sample, binning, topology, correction
  strategy, and diagnostic-only theory scope;
- ensure the status box has no blocker language and no vague promises.

Acceptance criteria:
- first page fits cleanly;
- no "draft blocker" tone;
- all caveats are stated as scope or policy.

### Step 4: Section 2 analysis overview rewrite

Goal: make Section 2 the reader's roadmap.

Actions:
- clarify measurement flow;
- define nominal vs validation-only inputs;
- polish policy table;
- cross-reference calculation and appendix map.

Acceptance criteria:
- a reviewer can understand the full chain from Section 2 alone;
- policy table is readable and log-clean.

## Phase 2: data, trigger, topology, and normalization

### Step 5: Data certification and luminosity section

Goal: make the data sample and normalization boundary auditable.

Actions:
- state run range, JSON choice, LS counts, reconstruction/forest context;
- distinguish Good-ZDC result sample from broader validation streams;
- cite the luminosity convention and uncertainty.

Acceptance criteria:
- no ambiguity about what data enter the measurement;
- normalization convention is tied to the final correction table.

### Step 6: Trigger, ZDC, and HF gap section

Goal: turn the forward-detector and trigger material into a clear selection
definition plus validation summary.

Actions:
- state online/offline ZDC definitions;
- state low-pT and high-pT trigger families;
- state HF thresholds and variations;
- connect trigger/lumi fields to per-bin correction inputs.

Acceptance criteria:
- topology assignment order is explicit;
- trigger/lumi treatment cannot be mistaken for a global post-scale;
- appendix coverage is referenced where detailed plots live.

## Phase 3: D0 reconstruction and selection

### Step 7: D0 reconstruction section expansion

Goal: make object selection reproducible without drowning the main text in
appendix plots.

Actions:
- define track cuts, candidate variables, mass window, and `DpassCutNominal`;
- explain why diagnostic cut studies are not alternate final selections;
- connect selection to binning and efficiency corrections.

Acceptance criteria:
- a reviewer can reproduce the nominal branch choice;
- no hidden alternate cut optimization is implied.

### Step 8: D0 selection visual-coverage decision

Goal: decide whether current appendix summaries are enough or whether to add
more one-for-one original-AN selection-variable plots.

Actions:
- compare Appendix E to reviewer-agent P1 D0 selection comments;
- identify missing topological-variable before/after distributions;
- either add a scoped justification or plan plot production.

Acceptance criteria:
- explicit decision: accepted replacement, or plot-production task list.

## Phase 4: official MC and efficiencies

### Step 9: Signal-MC manifest and generator narrative

Goal: make official 2024 MC usage clear and unambiguous.

Actions:
- state beam directions, pThat bins, generator settings, EvtGen forced decays;
- label private/capped samples as diagnostics only;
- cite appendix manifest plots.

Acceptance criteria:
- no reader can mistake local pThat0 diagnostics for nominal MC.

### Step 10: Efficiency correction narrative and closure

Goal: make event efficiency, D0 acceptance-times-efficiency, trigger efficiency,
and pThat/reweighting treatment clear.

Actions:
- explain bin-by-bin denominator;
- explain closure/reweighting uncertainty promotion;
- align Section 6 with systematics section.

Acceptance criteria:
- central correction and uncertainty envelope are separated.

### Step 11: Original-style efficiency figure decision

Goal: address reviewer-agent concern that current official-MC stage/projection
figures may not be exact original-style remakes.

Actions:
- compare current figures to original Figures 20-22;
- decide whether to add one-for-one remakes or carry an explicit replacement
  justification.

Acceptance criteria:
- reviewer-facing decision is recorded.

## Phase 5: raw-yield extraction

### Step 12: Raw-yield section fit-policy hardening

Goal: make the frozen constrained-shape policy defensible in prose.

Actions:
- state central model and variations;
- state convergence/goodness/toy/bootstrap coverage;
- explain large edge-bin envelopes;
- ensure "no sparse sideband rows" is consistently stated.

Acceptance criteria:
- raw-yield central values and model-envelope uncertainty are clearly coupled.

### Step 13: Raw-yield appendix and goodness-table decision

Goal: address reviewer-agent request for either sign-off or one-for-one goodness
remake.

Actions:
- inventory current mass-fit panels and goodness/toy artifacts;
- decide whether to add a compact goodness/pull/toy table to main or appendix.

Acceptance criteria:
- next action is either a table insertion or an explicit reviewer-policy note.

## Phase 6: prompt fraction / DLS3D

### Step 14: Prompt-fraction section consistency pass

Goal: make DLS3D/prompt-fraction treatment internally consistent.

Actions:
- align Section 8, prompt-fraction table, DLS3D validation figure, and reviewer
  appendix wording;
- ensure AN-style merged-bin validation and strict 18-bin correction inputs are
  both clear.

Acceptance criteria:
- no stale "sparse-only" language;
- boundary/profile treatment is visible in main text and tables.

### Step 15: DLS3D visual-evidence decision

Goal: address reviewer-agent concern about prompt-fraction policy sign-off.

Actions:
- compare current DLS3D evidence to original DCA figures;
- decide whether to add more fit examples, closure plots, or a concise policy
  table.

Acceptance criteria:
- clear next action: add plots/table or record accepted replacement policy.

## Phase 7: small corrections and systematics

### Step 16: Small corrections and nuisance model pass

Goal: make EMD pileup, HYDJET, branching fraction, and particle/antiparticle
factor transparent.

Actions:
- verify each is in Eq. denominator or uncertainty model as intended;
- ensure no double counting with AN-total systematic baseline.

Acceptance criteria:
- correction table, prose, and systematics agree.

### Step 17: Systematic uncertainty section expansion

Goal: make the systematic construction readable enough for a reviewer.

Actions:
- explain baseline mapping and component raises;
- clarify normalization uncertainties;
- ensure HF-threshold, MC closure, raw-yield, prompt-fraction, HYDJET entries are
  all traceable.

Acceptance criteria:
- no "trust the table" gap for systematic totals.

## Phase 8: cross-section result and diagnostics

### Step 18: Cross-section calculation audit

Goal: confirm Eq. terms, units, bin widths, and per-bin fields match final CSVs.

Actions:
- compare table values against `final_cross_sections*.csv`;
- verify nb/GeV vs mb/GeV convention;
- verify statistical/systematic uncertainties and prompt fractions.

Acceptance criteria:
- result table can be regenerated from source inputs without manual edits.

### Step 19: Final-results narrative and layout polish

Goal: make Section 12 read like a result section, not an artifact dump.

Actions:
- state salient features of the result;
- clarify diagnostic topology ratio and theory-ratio scope;
- ensure result table and plots lay out cleanly.

Acceptance criteria:
- no stranded paragraphs or float-order confusion.

## Phase 9: appendices and original-AN coverage

### Step 20: Appendix organization pass

Goal: make appendices navigable.

Actions:
- check Appendix A-L order;
- ensure each appendix starts with a sentence saying what it proves;
- reduce repeated "dashboard" phrasing where it obscures purpose.

Acceptance criteria:
- appendix is a validation supplement, not a plot dump.

### Step 21: Original AN figure coverage audit

Goal: reconcile Appendix A with the external original-AN coverage file.

Actions:
- compare original Figures 1-75 categories against current appendix mapping;
- identify exact missing, functional-replacement, and diagnostic-only entries.

Acceptance criteria:
- coverage map is accurate and reviewable.

### Step 22: Reviewer checklist appendix alignment

Goal: make Appendix L agree with current scope and known reviewer-agent report.

Actions:
- update status labels;
- remove stale claims;
- ensure any non-full-original-AN-equivalence caveat is explicit.

Acceptance criteria:
- Appendix L does not overclaim.

## Phase 10: publication-readiness polish

### Step 23: Language and style pass

Goal: make the prose more official and less operational.

Actions:
- remove leftover "dashboard/gate/blocker" idioms from main body unless naming
  an artifact;
- tighten long paragraphs;
- standardize terminology for topologies, prompt fraction, DLS3D, pThat, and
  systematics.

Acceptance criteria:
- main body reads as a physics note.

### Step 24: Figure-caption and table-caption pass

Goal: make every visual self-contained.

Actions:
- ensure captions say what is plotted and how it is used;
- avoid captions that imply diagnostic plots are central corrections;
- ensure labels and references are stable.

Acceptance criteria:
- a reviewer can skim figures/tables and understand their role.

### Step 25: Full PDF visual QA

Goal: find and fix layout defects across the whole PDF.

Actions:
- render the full PDF or representative contact sheets;
- inspect title, all section starts, dense tables, appendix plot pages, and final
  result pages;
- fix page breaks, orphan paragraphs, cramped tables, and broken floats.

Acceptance criteria:
- no visible layout defects in inspected pages.

### Step 26: Final reproducibility manifest

Goal: write a manifest for the final long note state.

Actions:
- record PDF path, page count, compile command, hashes of key TeX/source tables,
  and known scope caveats;
- list step-audit files.

Acceptance criteria:
- another reviewer can identify exactly what build was reviewed.

### Step 27: Final scoped reviewer run

Goal: run or prepare a reviewer-style check against the agreed scope.

Actions:
- use the original reviewer checklist;
- mark full-pass items, explicit policy items, diagnostic-only theory items, and
  any remaining required fixes;
- record findings.

Acceptance criteria:
- final status is honest: full original-AN equivalent, or scoped non-theory AN
  with explicit policy caveats.

## Next step after this plan

Execute Step 1 only: current-state inventory and gap map.
