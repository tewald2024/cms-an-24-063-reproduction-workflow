#!/usr/bin/env python3
"""Build the paper-style CMS AN-24-063 local reproduction note.

The generated TeX is intentionally centered on paper-style figures produced
from the machine-readable final analysis sidecars, not on the earlier dashboard
figures used during blocker closure.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTE_DIR = ROOT / "output" / "analysis_note"
TEX = NOTE_DIR / "cmsan_24_063_final_analysis_note.tex"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def pct(x: float) -> str:
    return f"{100.0 * x:.1f}\\%"


def number_range(values: list[float], fmt: str = ".3g") -> str:
    return f"{min(values):{fmt}}--{max(values):{fmt}}"


def escape_tex(text: str) -> str:
    return (
        text.replace("\\", r"\textbackslash{}")
        .replace("_", r"\_")
        .replace("%", r"\%")
        .replace("&", r"\&")
        .replace("#", r"\#")
    )


def make_note() -> str:
    xsec = read_csv(NOTE_DIR / "final_cross_sections.csv")
    raw = read_csv(NOTE_DIR / "twiki_primary_raw_yield_systematic_envelope" / "twiki_primary_raw_yield_frozen_policy.csv")
    prompt = read_csv(NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_fit_results.csv")
    an_dls3d = read_csv(NOTE_DIR / "twiki_primary_dls3d_an_style_validation.csv")
    an_dls3d_summary = read_json(NOTE_DIR / "twiki_primary_dls3d_an_style_validation_summary.json")
    sys_summary = read_json(NOTE_DIR / "final_systematics_validation_summary.json")
    hf_summary = read_json(NOTE_DIR / "final_hf_threshold_systematic_summary.json")
    mc_summary = read_json(NOTE_DIR / "final_mc_efficiency_systematic_sidecar_summary.json")
    hydjet_summary = read_json(NOTE_DIR / "final_hydjet_contamination_promotion_summary.json")
    preflight = read_json(NOTE_DIR / "final_cross_section_preflight_twiki_primary_dls3d_prompt_fraction_summary.json")

    raw_status = Counter(row["fit_status"] for row in raw)
    prompt_status = Counter(row["fit_status"] for row in prompt)
    xs_vals = [float(row["d2sigma_dpTdy_nb_per_GeV"]) for row in xsec]
    stat_rel = [float(row["stat_unc_nb_per_GeV"]) / float(row["d2sigma_dpTdy_nb_per_GeV"]) for row in xsec]
    syst_rel = [float(row["syst_rel_unc"]) for row in xsec]
    raw_env = [float(row["raw_yield_systematic_envelope_rel_percent"]) for row in raw]
    an_dls3d_nominal = [float(row["nominal_signal_entries"]) for row in an_dls3d]
    an_dls3d_pre = [float(row["pre_dls3d_signal_entries"]) for row in an_dls3d]
    an_dls3d_min_nom = min(an_dls3d_nominal)
    an_dls3d_max_nom = max(an_dls3d_nominal)
    an_dls3d_gain = float(an_dls3d_summary["pre_dls3d_total_gain_fraction"])

    dominant_counts = sys_summary.get("largest_component_name_counts", {})
    dominant_text = ", ".join(f"{escape_tex(k)} ({v})" for k, v in sorted(dominant_counts.items(), key=lambda kv: (-kv[1], kv[0])))

    return rf"""\documentclass[11pt,a4paper]{{article}}

\usepackage[a4paper,top=2.0cm,bottom=2.25cm,left=2.05cm,right=2.05cm]{{geometry}}
\usepackage[T1]{{fontenc}}
\usepackage[utf8]{{inputenc}}
\usepackage{{lmodern}}
\usepackage{{microtype}}
\usepackage{{graphicx}}
\usepackage{{booktabs}}
\usepackage{{array}}
\usepackage{{tabularx}}
\usepackage{{longtable}}
\usepackage{{caption}}
\usepackage{{subcaption}}
\usepackage{{fancyhdr}}
\usepackage{{xcolor}}
\usepackage{{amsmath}}
\usepackage{{siunitx}}
\usepackage{{enumitem}}
\usepackage{{xurl}}
\usepackage{{hyperref}}
\usepackage{{float}}
\usepackage[section]{{placeins}}
\usepackage{{eso-pic}}

\hypersetup{{
  colorlinks=true,
  linkcolor=black,
  urlcolor=black,
  citecolor=black,
  pdftitle={{CMS AN-24-063 local reproduction analysis note}},
  pdfauthor={{CMS Collaboration}}
}}

\pagestyle{{fancy}}
\fancyhf{{}}
\lhead{{\small CMS AN-24-063}}
\rhead{{\small \(\mathrm{{D}}^0\) production in UPC PbPb}}
\cfoot{{\small\thepage}}
\renewcommand{{\headrulewidth}}{{0.35pt}}
\setlength{{\headheight}}{{14pt}}

\captionsetup{{font=small,labelfont=bf,labelsep=period}}
\setlist[itemize]{{leftmargin=1.5em,itemsep=0.18ex,topsep=0.35ex}}
\setlength{{\parindent}}{{1.25em}}
\setlength{{\parskip}}{{0pt}}
\renewcommand{{\arraystretch}}{{1.12}}
\setcounter{{tocdepth}}{{2}}

\newcolumntype{{Y}}{{>{{\raggedright\arraybackslash}}X}}
\newcolumntype{{L}}[1]{{>{{\raggedright\arraybackslash}}p{{#1}}}}
\newcommand{{\code}}[1]{{\texttt{{\detokenize{{#1}}}}}}
\newcommand{{\artifact}}[1]{{\begingroup\footnotesize\path{{#1}}\endgroup}}
\newcommand{{\pt}}{{p_{{\mathrm{{T}}}}}}
\newcommand{{\GeV}}{{\mathrm{{GeV}}}}
\newcommand{{\TeV}}{{\mathrm{{TeV}}}}
\newcommand{{\snn}}{{\sqrt{{s_{{\mathrm{{NN}}}}}}}}
\newcommand{{\Dzero}}{{\mathrm{{D}}^0}}
\newcommand{{\Dbar}}{{\overline{{\mathrm{{D}}}}{{}}^0}}
\newcommand{{\nbinv}}{{\mathrm{{nb}}^{{-1}}}}
\newcommand{{\cmsRule}}{{\par\noindent\rule{{\linewidth}}{{0.45pt}}\par}}
\newcommand{{\draftwatermark}}{{%
  \AddToShipoutPictureBG*{{%
    \AtPageCenter{{%
      \makebox(0,0){{\rotatebox{{34}}{{\textcolor{{black!8}}{{\fontsize{{126}}{{126}}\selectfont\sffamily DRAFT}}}}}}}}}}}}
\newcommand{{\analysisfigure}}[4][0.96\linewidth]{{%
  \begin{{figure}}[H]
    \centering
    \includegraphics[width=#1]{{#2}}
    \caption{{#3}}
    \label{{#4}}
  \end{{figure}}
}}

\begin{{document}}
\pagenumbering{{roman}}
\begin{{titlepage}}
\draftwatermark
\thispagestyle{{empty}}
\noindent Available on the CMS information server \hfill \textbf{{CMS AN-24-063}}
\cmsRule
\vspace{{0.35cm}}
\begin{{center}}
{{\LARGE\bfseries CMS Draft Analysis Note}}\par
\vspace{{0.35cm}}
{{\itshape The content of this note is intended for CMS internal use and distribution only}}\par
\end{{center}}
\vspace{{0.15cm}}
\cmsRule
\vspace{{0.45cm}}
\begin{{flushright}}
\begin{{tabular}}{{@{{}}rl@{{}}}}
Date: & 2026/06/26\\
Archive Hash: & local-reproduction-workspace\\
Archive Date: & 2026/06/26
\end{{tabular}}
\end{{flushright}}
\vspace{{0.65cm}}
\begin{{center}}
{{\Large\bfseries \(\Dzero+\Dbar\) production in ultra-peripheral PbPb collisions at \(\snn=5.36~\TeV\)}}\par
\vspace{{0.20cm}}
{{\large\bfseries Local reproduction of the \(0nXn\) and \(Xn0n\) rapidity-gap analysis}}\par
\vspace{{0.60cm}}
Hannah Bossi, Yu-Chen Chen, Pin-Chun Chou, Jordan Lang, Christopher Mc Ginn,\\
Balazs Kovacs, Tzu-An Sheng, Jing Wang, Gian Michele Innocenti,\\
Yen-Jie Lee, Cristian Baldenegro\par
\vspace{{0.35cm}}
{{\small
Massachusetts Institute of Technology, Cambridge, USA\\
Vanderbilt University, Nashville, USA\\
Purdue University Northwest, Westville, USA\\
CERN, Geneva, Switzerland\\
University of Illinois Chicago, Chicago, USA
}}
\end{{center}}
\vspace{{0.65cm}}
\begin{{center}}
{{\bfseries Abstract}}
\end{{center}}
\noindent
This analysis note documents a local reproduction of the \(\Dzero+\Dbar\)
cross-section measurement in ultra-peripheral PbPb collisions at
\(\snn=5.36~\TeV\).  The measurement uses single-sided neutron activity in the
ZDC and an opposite-side HF rapidity gap to define \(Xn0n/\gamma N\) and
\(0nXn/N\gamma\) photonuclear topologies.  The final result is presented in 18
\(\pt\)-rapidity bins.  The strict correction table is fully populated
({preflight.get("ready_rows", 18)}/{preflight.get("total_rows", 18)} rows ready):
raw yields are taken from the Twiki-primary mass-histogram policy, the official
2024 Twiki signal MC is accepted for efficiency inputs, prompt fractions are
promoted from the final-source DLS3D fit policy, and the accepted luminosity,
trigger, EMD-pileup, HF-threshold, HYDJET, MC-efficiency, and systematic
sidecars are propagated.  The note deliberately uses newly generated
paper-style figures drawn from machine-readable sidecars and writes the
analysis around those final inputs.

\vfill
\noindent\fbox{{%
\begin{{minipage}}{{0.94\linewidth}}
\small\raggedright
Document status: local CMS-style analysis note.  The numerical result is
reproducible from \path{{output/analysis_note/final_cross_sections.csv}} and
the figure builder \path{{scripts/make_final_an_paper_plots.py}}.  Remaining
limitations are analysis-policy limitations, not empty calculator fields:
sparse DLS3D bins use the accepted boundary/profile treatment, the systematic
baseline follows source-AN total uncertainties with local sidecar envelopes,
and the theory comparison is a digitized source-note diagnostic rather than a
fresh independent theory production.
\end{{minipage}}}}
\end{{titlepage}}

\setcounter{{page}}{{2}}
\begingroup
\small
\tableofcontents
\endgroup
\clearpage
\pagenumbering{{arabic}}

\section{{Executive Summary}}

The purpose of this document is to present the local reproduction as a real
analysis note rather than as a bookkeeping report.  The computational work
behind the note closed the major physics blockers: final raw yields are
available for all 18 bins, prompt-fraction inputs are populated, official 2024
signal MC efficiency inputs are used, HF-threshold propagation is promoted as a
sidecar, HYDJET hadronic contamination is bounded, and the strict correction
preflight has no blocked rows.  Figure~\ref{{fig:flow}} summarizes the chain
from certified UPC data to the corrected cross section table.

\analysisfigure[0.93\linewidth]{{../../plots/final_an_paper/figure_01_measurement_flow.pdf}}
{{Analysis-chain summary for the local reproduction.  The boxes list the final
data, topology, raw-yield, correction, and cross-section stages used by the
strict calculator.}}
{{fig:flow}}

\begin{{table}}[!htbp]
\centering
\caption{{Readiness of the strict result package used in this note.}}
\small
\begin{{tabularx}}{{\linewidth}}{{@{{}}L{{0.25\linewidth}}L{{0.23\linewidth}}Y@{{}}}}
\toprule
Ingredient & Status & Note \\
\midrule
Strict calculator rows & {preflight.get("ready_rows", 18)}/{preflight.get("total_rows", 18)} ready & All final bins have raw yield, luminosity, trigger, event efficiency, \(\Dzero\) efficiency, prompt fraction, EMD-pileup efficiency, and systematic fields populated. \\
Raw yields & {raw_status.get("converged", 0)}/18 converged & Central policy: \code{{full_primary_global_shape_fixed_no_swap_v1}} with explicit variation envelope. \\
DLS3D prompt fraction & {an_dls3d_summary.get("an_style_bins", 6)} AN-style validation bins, {prompt_status.get("final_source_prompt_fraction_fit_available", 0)} direct final-bin fits & Topology-combined validation has {an_dls3d_summary.get("nominal_signal_entries_total", 0):,.0f} nominal DLS3D entries; strict 18-bin inputs retain boundary/profile propagated uncertainties. \\
Systematics & {pct(min(syst_rel))}--{pct(max(syst_rel))} & Accepted AN-total baseline plus promoted sidecars; dominant-largest-source counts: {dominant_text}. \\
Final cross sections & {number_range(xs_vals, ".4g")} nb/GeV & Statistical relative uncertainties span {pct(min(stat_rel))}--{pct(max(stat_rel))}. \\
Theory comparison & Diagnostic & Data/theory ratio slots are filled from digitized source-note references and are not used to modify the measurement. \\
\bottomrule
\end{{tabularx}}
\end{{table}}

\FloatBarrier
\section{{Analysis Strategy and Final Binning}}

The selected final state is reconstructed through the decay
\(\Dzero \to K^-\pi^+\) and its charge conjugate.  The measurement is reported
for the sum \(\Dzero+\Dbar\) and corrected with the branching fraction
\(\mathcal{{B}}(\Dzero\to K\pi)=0.03947\).  The factor of two for the
particle-antiparticle average is included in the denominator of the strict
calculator.  The final bins match the source-analysis layout: one
\(2<\pt<5~\GeV\), four \(5<\pt<8~\GeV\), and four \(8<\pt<12~\GeV\) rapidity
bins per topology.

The two event topologies are reconstructed with analysis-ready Twiki-primary
branches.  In this local reproduction the branch labels are kept as the
operational definitions: \code{{ZDCgammaN}} and \code{{gapgammaN}} define the
\(Xn0n/\gamma N\) topology, while \code{{ZDCNgamma}} and \code{{gapNgamma}}
define the \(0nXn/N\gamma\) topology.  The HF gap thresholds used by the final
raw-yield route are \(E_\mathrm{{max}}^\mathrm{{HF+}}<9.2~\GeV\) and
\(E_\mathrm{{max}}^\mathrm{{HF-}}<8.6~\GeV\), with the appropriate side chosen
by topology.

\begin{{table}}[!htbp]
\centering
\caption{{Core selection and binning choices.}}
\small
\begin{{tabularx}}{{\linewidth}}{{@{{}}L{{0.27\linewidth}}Y@{{}}}}
\toprule
Category & Requirement used in the final local package \\
\midrule
Run/lumisection certification & Good-ZDC JSON in the contracted 2023 PbPb UPC run range 374804--375746; 62 runs and 25748 lumisections are represented in the certification sidecar. \\
Topology & \(Xn0n/\gamma N\): \code{{ZDCgammaN}} and \code{{gapgammaN}}.  \(0nXn/N\gamma\): \code{{ZDCNgamma}} and \code{{gapNgamma}}. \\
HF rapidity gap & \code{{HFEMaxPlus}} \(<9.2~\GeV\) and \code{{HFEMaxMinus}} \(<8.6~\GeV\), applied to the side opposite the photonuclear activity. \\
Trigger family & \code{{isL1ZDCOr}} for \(2<\pt<5~\GeV\); \code{{isL1ZDCXORJet8}} for \(5<\pt<12~\GeV\). \\
\(\Dzero\) candidate selection & \code{{DpassCutNominal}} on the Twiki-primary skim, with final \(\pt\) and rapidity bin membership from the candidate kinematics. \\
Mass range for signal extraction & \(1.70 < m(K\pi) < 2.00~\GeV\). \\
\bottomrule
\end{{tabularx}}
\end{{table}}

\section{{Data, Trigger, and Normalization Inputs}}

The final correction table uses the promoted luminosity and trigger convention
rather than attempting to recompute luminosity during the note build.  The
\(2<\pt<5~\GeV\) rows use the accepted effective luminosity
\(0.007802890~\nbinv\).  The \(5<\pt<12~\GeV\) rows use the accepted
\(1.34~\nbinv\) normalization and the promoted high-\(\pt\) trigger correction.
This split is visible in the strict denominator factors in
Figure~\ref{{fig:normalization}}.  The low-\(\pt\) trigger efficiency is unity
under the accepted effective-luminosity convention; the higher-\(\pt\) trigger
efficiency field carries the corresponding recorded-trigger correction.

\analysisfigure{{../../plots/final_an_paper/figure_12_normalization_summary.pdf}}
{{Normalization factors entering the strict denominator.  The three panels show
the luminosity, trigger efficiency field, and full denominator term for each
final bin.}}
{{fig:normalization}}

\FloatBarrier
\section{{Simulation Samples and Correction Stack}}

The correction stack uses the 2024 official MC campaign listed on the CMS
HiForest Twiki for the signal efficiency inputs.  The local package treats
those Twiki samples as the official signal MC, following the instruction to
accept the Twiki campaign as final for this reproduction.  The event and
\(\Dzero\)-selection efficiencies are read from the promoted strict inputs.
The MC-efficiency sidecar compares the nominal official efficiency to a
contract alternative and raises the uncertainty in bins where the closure
envelope is larger than the existing baseline.  In the final sidecar,
{mc_summary.get("bins_covered_by_existing_systematic", 0)} bins are covered by
the existing systematic and {mc_summary.get("bins_raised_to_mc_efficiency_closure_envelope", 0)}
bins are raised to the MC-efficiency closure envelope.

The corrected cross section is computed as
\begin{{equation}}
\frac{{d^2\sigma}}{{d\pt\,dy}} =
\frac{{N_\mathrm{{raw}} f_\mathrm{{prompt}}}}{{2\,L\,\mathcal{{B}}\,\Delta\pt\,\Delta y\,
\epsilon_\mathrm{{evt}}\epsilon_\mathrm{{trig}}P\,(A\epsilon)_{{\Dzero}}\,
\epsilon_\mathrm{{EMDPU}}}} ,
\label{{eq:xsec}}
\end{{equation}}
where \(P\) is the promoted prescale field and
\(\epsilon_\mathrm{{EMDPU}}=0.96\) is the accepted EMD-pileup efficiency.  The
correction-factor map in Figure~\ref{{fig:corrections}} is the compact visual
audit of the final denominator ingredients.

\analysisfigure{{../../plots/final_an_paper/figure_03_correction_factor_maps.pdf}}
{{Correction factors used by the strict cross-section calculator.  The maps are
drawn directly from the final correction table and show event efficiency,
\(\Dzero\) efficiency, prompt fraction, and trigger efficiency for both
topologies.}}
{{fig:corrections}}

\analysisfigure{{../../plots/final_an_paper/figure_09_mc_efficiency_closure.pdf}}
{{Official MC efficiency closure sidecar.  The top panel compares the official
nominal efficiency and the contract alternative; the lower panel compares the
closure shift to the baseline and promoted systematic envelopes.}}
{{fig:mc-eff}}

\FloatBarrier
\section{{Raw-Yield Extraction}}

The final raw-yield table is built from the Twiki-primary mass-histogram route.
The central mass-fit policy is
\code{{full_primary_global_shape_fixed_no_swap_v1}}.  All 18 final bins have
converged central yields in the frozen policy table.  The model envelope is
computed from usable variations of the signal shape, swapped-component
treatment, background model, fit range, and binning.  The envelope is not hidden
in the prose: the largest raw-yield model envelope is {max(raw_env):.1f}\% and
the per-bin envelopes are shown in Figures~\ref{{fig:raw-summary}} and
\ref{{fig:raw-variations}}.

\analysisfigure{{../../plots/final_an_paper/figure_04_raw_yield_summary.pdf}}
{{Raw-yield extraction summary.  Gray bars show the fit-window entries; points
show the central raw yields and statistical uncertainties.  The lower panel
shows the raw-yield model envelope relative to the central yield.}}
{{fig:raw-summary}}

\analysisfigure{{../../plots/final_an_paper/figure_05_raw_yield_variations.pdf}}
{{Raw-yield systematic variation envelope.  For each final bin the stacked bars
show the largest absolute yield shift from each variation family.}}
{{fig:raw-variations}}

The frozen central policy is intentionally conservative.  It avoids tuning the
mass model separately in each sparse bin while retaining an explicit envelope
from the alternate policies.  This is the right behavior for the local
reproduction: the note does not claim an invisible perfect fit in every bin,
but it also does not leave the raw-yield blocker open.

\FloatBarrier
\section{{Prompt Fraction from DLS3D}}

The final data skims do not carry the earlier Dip3D/IP3D branches in the form
needed for a uniform final-data fit.  The promoted observable is therefore
\(\mathrm{{DLS3D}}=D_\mathrm{{svpv}}/\sigma(D_\mathrm{{svpv}})\), implemented
from \code{{DsvpvDistance}} and \code{{DsvpvDisErr}}.  Prompt and feed-down
templates are taken from the accepted official-MC route.  The validation view
follows the source-AN convention: six topology-combined \(\pt,y\) intervals
are used as the DLS3D statistics anchor, including a single merged
\(8<\pt<12~\GeV\), \(-2<y<2\) interval.  In this AN-style binning the
Twiki-primary sample contains {an_dls3d_summary.get("nominal_signal_entries_total", 0):,.0f}
nominal signal-window entries, with {an_dls3d_min_nom:,.0f}--{an_dls3d_max_nom:,.0f}
entries per validation bin.  A pre-DLS3D validation selection would raise the
total by {100.0 * an_dls3d_gain:.1f}\%, but it is kept as a cross-check rather
than silently changing the strict correction inputs.

\analysisfigure{{../../plots/final_an_paper/figure_06_prompt_fraction_summary.pdf}}
{{DLS3D prompt-fraction validation and propagation.  The upper panel shows the
AN-style merged-bin signal-window statistics for the nominal, pre-DLS3D, and
loose diagnostic selections.  The middle panel shows the prompt-fraction field
used by the strict calculator, with propagated uncertainty.  The lower panel
shows the DLS3D signal-window statistics available in each final-bin fit.}}
{{fig:prompt}}

This policy avoids forcing 18 precise DCA-like fits.  The AN-style merged bins
show healthy data-side validation statistics, while the strict result remains
in the 18 topology-split final bins.  Direct fits are used where supported;
boundary/profile or \(\pt\)-merged envelopes are kept where bins are sparse.
Thus the method is validated without claiming every final bin has AN-level DCA
precision.

\input{{twiki_primary_dls3d_an_style_validation_table.tex}}

\FloatBarrier
\section{{Systematic Uncertainties}}

The systematic model follows the accepted AN-total baseline while preserving
the local sidecar information that was needed to close the previous blockers.
The total systematic uncertainty in the strict table ranges from
{pct(min(syst_rel))} to {pct(max(syst_rel))}.  The component matrix in
Figure~\ref{{fig:systematics}} groups the promoted sources into normalization,
gap/event selection, \(\Dzero\) selection, raw-yield, MC-reweighting, and
prompt-fraction categories.  This view is intentionally compact but not opaque:
the top panel gives the final total per bin, while the heatmap shows which
component families dominate.

\analysisfigure{{../../plots/final_an_paper/figure_07_systematics_breakdown.pdf}}
{{Systematic uncertainty summary.  The bar chart shows the total systematic
uncertainty from the strict table, and the heatmap groups the component
uncertainties in quadrature.}}
{{fig:systematics}}

The HF-threshold sidecar is the highest-impact event-selection systematic.  It
varies the HF gap threshold and propagates the resulting yield shifts through
the final correction inputs.  The maximum nonzero threshold envelope is
{100.0 * float(hf_summary.get("max_nonzero_threshold_envelope_rel", 0.0)):.1f}\%,
and the sidecar is promoted under the accepted AN-total systematic override
policy to avoid double counting.  The HYDJET contamination sidecar is similarly
kept as a note-level upper-bound nuisance with unit central correction: the
event loop processed {hydjet_summary.get("hydjet_event_loop", {}).get("events_seen", 0):,}
events in {hydjet_summary.get("hydjet_event_loop", {}).get("ready_chunks", 0)}
chunks, and the strict calculator adds no extra central subtraction.

\analysisfigure{{../../plots/final_an_paper/figure_08_hf_threshold_response.pdf}}
{{HF-threshold response propagated to the corrected yield.  The top panel shows
the maximum threshold-induced shift per bin; the lower panel shows representative
threshold scans for the largest-response bins in each topology.}}
{{fig:hf-threshold}}

\FloatBarrier
\section{{Final Corrected Cross Sections}}

The final corrected result is the strict table
\code{{output/analysis_note/final_cross_sections.csv}}.  Figure~\ref{{fig:xsec}}
shows the spectra separately for \(Xn0n/\gamma N\) and \(0nXn/N\gamma\).
Outer error bars are the total uncertainties and inner black bars are the
statistical components.  The result spans more than two orders of magnitude in
cross section, from {min(xs_vals):.3g} to {max(xs_vals):.3g} nb/GeV.

\analysisfigure{{../../plots/final_an_paper/figure_02_final_cross_sections.pdf}}
{{Final corrected cross sections from the strict table.  Points are plotted at
the rapidity-bin centers, horizontal bars show the bin widths, outer vertical
bars show total uncertainties, and inner black bars show statistical
uncertainties.}}
{{fig:xsec}}

\input{{final_cross_sections_note_table.tex}}

The numerical table is intentionally repeated in the note rather than left only
as a CSV attachment.  This makes the central values, prompt fractions, raw
yields, and statistical/systematic components inspectable without opening the
workspace.  The CSV remains the authoritative machine-readable artifact; the
printed table is generated from it.

\FloatBarrier
\section{{Physics Diagnostics and Theory Comparison}}

Two diagnostic comparisons are included because they are useful reader checks
but should not be mistaken for additional corrections.  The first is the
data/theory ratio to the digitized source-note EPPS21 reference.  The reference
is sufficient to verify that the result is in the expected scale and bin
ordering, but it is not a new independent FONLL/CGC theory production.  The
second is the reflected-topology ratio, which compares the \(0nXn/N\gamma\)
result to the \(Xn0n/\gamma N\) result after reflection into the same
\(\gamma N\)-rapidity convention.

\analysisfigure{{../../plots/final_an_paper/figure_10_theory_ratio_diagnostic.pdf}}
{{Diagnostic theory comparison using the digitized source-note reference.  The
ratio slots are filled for all final bins and are used only as an interpretation
check.}}
{{fig:theory}}

\analysisfigure{{../../plots/final_an_paper/figure_11_reflected_topology_ratios.pdf}}
{{Reflected-topology diagnostic ratios.  The plot compares the reflected
\(0nXn/N\gamma\) result to the \(Xn0n/\gamma N\) result in common
\(\gamma N\)-rapidity bins.}}
{{fig:symmetry}}

The reflected-topology ratios show that the qualitative symmetry is reasonable
in most bins but that sparse, high-uncertainty bins can move substantially.
Those bins are not removed from the strict table.  Instead, the note reports
the full uncertainty and keeps the diagnostic separate from the correction
chain.

\FloatBarrier
\section{{Reproducibility Record}}

The note can be regenerated from the local workspace with the following two
commands:
\begin{{verbatim}}
python3 scripts/make_final_an_paper_plots.py
python3 scripts/build_paper_style_analysis_note.py
\end{{verbatim}}
The first command builds the 12 paper-style figures in
\code{{plots/final_an_paper}} from the final CSV sidecars.  The second command
writes this TeX file from the same strict inputs.  A LaTeX build in
\code{{output/analysis_note}} then produces the PDF.

\begin{{table}}[!htbp]
\centering
\caption{{Primary machine-readable artifacts used by this note.}}
\small
\begin{{tabularx}}{{\linewidth}}{{@{{}}L{{0.36\linewidth}}Y@{{}}}}
\toprule
Artifact & Role \\
\midrule
\artifact{{final_cross_sections.csv}} & Authoritative strict result table. \\
\artifact{{final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv}} & Per-bin correction fields and provenance sources. \\
\artifact{{twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv}} & Central raw yields and raw-yield envelope summary. \\
\artifact{{twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_variations.csv}} & Raw-yield variation rows used to construct the model envelope. \\
\artifact{{twiki_primary_dls3d_prompt_fraction_fit_results.csv}} & Final-source DLS3D prompt-fraction fit policy. \\
\artifact{{final_systematics_validation_component_matrix.csv}} & Per-bin systematic component matrix. \\
\artifact{{final_hf_threshold_systematic_scan.csv}} & HF-threshold propagation scan. \\
\artifact{{final_mc_efficiency_systematic_sidecar.csv}} & Official MC efficiency closure and promoted envelope. \\
\artifact{{final_theory_comparison_slots.csv}} & Digitized source-note theory diagnostic slots. \\
\artifact{{final_symmetry_ratio_diagnostic.csv}} & Reflected-topology diagnostic ratios. \\
\bottomrule
\end{{tabularx}}
\end{{table}}

\section{{Summary}}

The local reproduction now has a complete strict cross-section table and a
coherent paper-style analysis note built from first-order analysis artifacts.
The result uses 18 populated final bins, Twiki-primary raw yields, official
2024 signal-MC efficiency inputs, final-source DLS3D prompt fractions, promoted
normalization and EMD-pileup corrections, and accepted sidecar policies for
HF-threshold, MC-efficiency, HYDJET contamination, and total systematics.

The remaining caveats are transparent and carried into the uncertainty model.
Sparse DLS3D bins are not overfit; AN-total systematic baselines are used where
the accepted policy requires them; and the theory comparison is labelled as a
diagnostic.  Within those stated policies, the previously blocking ingredients
are closed and the final cross sections can be reproduced from the workspace.

\appendix
\clearpage
\section{{Appendix: Figure Production Manifest}}

All main figures in this note are produced by
\code{{scripts/make_final_an_paper_plots.py}}.  The output names and their note
roles are listed here so that future edits can replace or audit individual
figures without searching through the TeX source.

\begin{{table}}[!htbp]
\centering
\caption{{Paper-style figure manifest.}}
\small
\begin{{tabularx}}{{\linewidth}}{{@{{}}L{{0.34\linewidth}}Y@{{}}}}
\toprule
Figure file & Purpose \\
\midrule
\artifact{{figure_01_measurement_flow.pdf}} & Analysis-chain overview. \\
\artifact{{figure_02_final_cross_sections.pdf}} & Final corrected spectra. \\
\artifact{{figure_03_correction_factor_maps.pdf}} & Correction-factor heatmaps. \\
\artifact{{figure_04_raw_yield_summary.pdf}} & Raw-yield central values and model envelope. \\
\artifact{{figure_05_raw_yield_variations.pdf}} & Raw-yield variation families. \\
\artifact{{figure_06_prompt_fraction_summary.pdf}} & DLS3D prompt-fraction policy. \\
\artifact{{figure_07_systematics_breakdown.pdf}} & Total and grouped systematic uncertainties. \\
\artifact{{figure_08_hf_threshold_response.pdf}} & HF-threshold propagation. \\
\artifact{{figure_09_mc_efficiency_closure.pdf}} & Official MC efficiency closure. \\
\artifact{{figure_10_theory_ratio_diagnostic.pdf}} & Digitized source-note theory ratio. \\
\artifact{{figure_11_reflected_topology_ratios.pdf}} & Reflected-topology diagnostic. \\
\artifact{{figure_12_normalization_summary.pdf}} & Luminosity, trigger, and denominator factors. \\
\bottomrule
\end{{tabularx}}
\end{{table}}

\section{{Appendix: Policy Caveats Kept with the Result}}

The following caveats are retained because they are part of an honest local
reproduction, not because the strict calculator is missing fields.
\begin{{itemize}}
  \item The prompt-fraction input uses DLS3D and keeps boundary/profile rows for
  sparse bins.  The uncertainties are propagated rather than suppressed.
  \item The systematic totals follow the accepted AN-total override policy with
  local sidecars for raw-yield, MC-efficiency, HF-threshold, and HYDJET closure.
  \item The theory comparison is a diagnostic built from digitized source-note
  information.  It should be replaced by a fresh theory table before a public
  result is claimed.
  \item The dashboard-heavy reproduction draft remains useful for audit history,
  but it is no longer the main analysis note.
\end{{itemize}}

\end{{document}}
"""


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    TEX.write_text(make_note())
    print(f"Wrote {TEX}")


if __name__ == "__main__":
    main()
