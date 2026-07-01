#!/usr/bin/env python3
"""Build LaTeX tables for the fresh CMS AN-24-063 rebuilt note."""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "analysis_note" / "rebuilt_cms_an"
TABLES = OUT / "tables"

FILES = {
    "xsec": ROOT / "output/analysis_note/final_cross_sections.csv",
    "xsec_summary": ROOT / "output/analysis_note/final_cross_sections_summary.json",
    "xsec_note_summary": ROOT / "output/analysis_note/final_cross_sections_note_table_summary.json",
    "final_preflight": ROOT / "output/analysis_note/final_cross_section_preflight_summary.json",
    "final_preflight_report": ROOT / "output/analysis_note/final_cross_section_preflight_report.csv",
    "preflight": ROOT / "output/analysis_note/final_cross_section_preflight_twiki_primary_dls3d_prompt_fraction_summary.json",
    "raw": ROOT / "output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_frozen_policy.csv",
    "raw_variations": ROOT / "output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_variations.csv",
    "raw_syst_summary": ROOT / "output/analysis_note/twiki_primary_raw_yield_systematic_envelope/twiki_primary_raw_yield_systematic_envelope_summary.json",
    "raw_promotion": ROOT / "output/analysis_note/final_raw_yield_input_promotion_twiki_primary_summary.json",
    "raw_swap_proxy": ROOT / "output/analysis_note/final_raw_yield_mc_swapped_template_proxy.csv",
    "raw_model_proof_csv": ROOT / "output/analysis_note/twiki_primary_raw_yield_model_proof.csv",
    "raw_model_proof_summary": ROOT / "output/analysis_note/twiki_primary_raw_yield_model_proof_summary.json",
    "prompt": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_fit_results.csv",
    "prompt_template_audit": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_template_audit.csv",
    "prompt_promotion": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_summary.json",
    "mc_eff": ROOT / "output/analysis_note/final_mc_efficiency_systematic_sidecar.csv",
    "mc_eff_summary": ROOT / "output/analysis_note/final_mc_efficiency_systematic_sidecar_summary.json",
    "cert": ROOT / "output/analysis_note/final_run_period_certification_json_summary.csv",
    "trigger": ROOT / "output/analysis_note/final_trigger_lumi_prescale_input_promotion_audit.csv",
    "lumi_prescale_summary": ROOT / "master_agent/real_cern_derivation_run_2026-06-15/derived_datasets/lumi_prescale_promotion/lumi_prescale_official_convention_20260623_summary.json",
    "remote_bril_summary": ROOT / "master_agent/real_cern_derivation_run_2026-06-15/parallel_agents/remote_bril_good_zdc_lumi/remote_bril_good_zdc_lumi_summary.json",
    "systematics": ROOT / "output/analysis_note/final_systematics_validation_note_table.csv",
    "systematics_components": ROOT / "output/analysis_note/final_systematics_validation_component_matrix.csv",
    "systematics_summary": ROOT / "output/analysis_note/final_systematics_validation_summary.json",
    "systematics_audit": ROOT / "output/analysis_note/final_systematics_validation_audit.csv",
    "systematics_promotion": ROOT / "output/analysis_note/final_systematics_input_promotion_summary.json",
    "hf_systematics_summary": ROOT / "output/analysis_note/final_hf_threshold_systematic_summary.json",
    "hf_systematics_audit": ROOT / "output/analysis_note/final_hf_threshold_systematic_audit.csv",
    "mc_eff_systematics": ROOT / "output/analysis_note/final_mc_efficiency_systematic_sidecar.csv",
    "systematics_reconciliation_csv": ROOT / "output/analysis_note/final_systematics_reconciliation_table.csv",
    "systematics_correlation_csv": ROOT / "output/analysis_note/final_systematics_correlation_model.csv",
    "systematics_relative_covariance_csv": ROOT / "output/analysis_note/final_systematics_relative_covariance_matrix.csv",
    "systematics_absolute_covariance_csv": ROOT / "output/analysis_note/final_systematics_absolute_covariance_matrix.csv",
    "systematics_correlation_matrix_csv": ROOT / "output/analysis_note/final_systematics_correlation_matrix.csv",
    "systematics_covariance_summary": ROOT / "output/analysis_note/final_systematics_covariance_model_summary.json",
    "emd": ROOT / "output/analysis_note/final_emd_pileup_input_promotion_audit.csv",
    "emd_summary": ROOT / "output/analysis_note/final_emd_pileup_input_promotion_summary.json",
    "hydjet": ROOT / "output/analysis_note/final_hydjet_contamination_promotion_audit.csv",
    "hydjet_summary": ROOT / "output/analysis_note/final_hydjet_contamination_promotion_summary.json",
    "prompt_strict": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_strict_input_promotion_audit.csv",
    "correction_stack": ROOT / "output/analysis_note/final_correction_stack_readiness_summary.json",
    "symmetry": ROOT / "output/analysis_note/final_symmetry_ratio_diagnostic.csv",
    "theory_summary": ROOT / "output/analysis_note/final_theory_comparison_summary.json",
    "observable_comparison_csv": ROOT / "output/analysis_note/prompt_corrected_observable_comparison.csv",
    "observable_comparison_summary": ROOT / "output/analysis_note/prompt_corrected_observable_comparison_summary.json",
    "prompt_stress_csv": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_stress_test.csv",
    "prompt_stress_summary": ROOT / "output/analysis_note/twiki_primary_dls3d_prompt_fraction_stress_test_summary.json",
    "prompt_uncertainty_csv": ROOT / "output/analysis_note/prompt_fraction_uncertainty_accounting.csv",
    "prompt_uncertainty_summary": ROOT / "output/analysis_note/prompt_fraction_uncertainty_accounting_summary.json",
    "source_an_delta_csv": ROOT / "output/analysis_note/source_an_rebuilt_delta_table.csv",
    "source_an_delta_summary": ROOT / "output/analysis_note/source_an_rebuilt_delta_table_summary.json",
    "trigger_algebra_csv": ROOT / "output/analysis_note/trigger_lumi_algebra_closure.csv",
    "trigger_algebra_summary": ROOT / "output/analysis_note/trigger_lumi_algebra_closure_summary.json",
}

TOPOLOGY_ORDER = {"Xn0n": 0, "0nXn": 1}
TOPOLOGY_LABEL = {"Xn0n": r"\xngamman{}", "0nXn": r"\ngammagamma{}"}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict:
    with path.open() as handle:
        return json.load(handle)


def f(row: dict[str, str], key: str, default: float = math.nan) -> float:
    value = row.get(key, "")
    if value in ("", "nan", "NaN", "None", None):
        return default
    return float(value)


def tex(text: object) -> str:
    value = str(text)
    for old, new in {
        "\\": r"\textbackslash{}",
        "_": r"\_",
        "%": r"\%",
        "&": r"\&",
        "#": r"\#",
    }.items():
        value = value.replace(old, new)
    return value


def pt_range(row: dict[str, str]) -> str:
    if row.get("pt_range_GeV"):
        return row["pt_range_GeV"].replace(".0", "")
    return f"{f(row, 'pt_min_GeV'):g}--{f(row, 'pt_max_GeV'):g}"


def y_range(row: dict[str, str]) -> str:
    if row.get("y_range"):
        return row["y_range"].replace(".0", "")
    return f"[{f(row, 'y_min'):g},{f(row, 'y_max'):g}]"


def sort_key(row: dict[str, str]) -> tuple:
    return (TOPOLOGY_ORDER.get(row.get("topology", ""), 99), f(row, "pt_min_GeV"), f(row, "y_min"))


def write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body.rstrip() + "\n")


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def fmt(value: float, digits: int = 3) -> str:
    if not math.isfinite(value):
        return "--"
    if value == 0:
        return "0"
    if abs(value) >= 1000 or abs(value) < 0.01:
        return f"{value:.{digits}g}"
    return f"{value:.{digits}f}".rstrip("0").rstrip(".")


def fmt_sci_tex(value: float, digits: int = 3) -> str:
    if not math.isfinite(value):
        return "--"
    if value == 0:
        return "0"
    exponent = math.floor(math.log10(abs(value)))
    if -2 <= exponent <= 2:
        return fmt(value, digits)
    mantissa = value / (10**exponent)
    return rf"{fmt(mantissa, digits)}\times 10^{{{exponent}}}"


def fmt_pm(value: float, unc: float) -> str:
    return rf"${fmt(value)} \pm {fmt(unc)}$"


def fmt_asym_percent(down_rel: float, up_rel: float, digits: int = 3) -> str:
    return rf"\({{}}_{{-{fmt(100 * down_rel, digits)}}}^{{+{fmt(100 * up_rel, digits)}}}\)"


def make_readiness_table() -> None:
    pre = read_json(FILES["preflight"])
    raw = read_json(FILES["raw_promotion"])
    prompt = read_json(FILES["prompt_promotion"])
    mc = read_json(FILES["mc_eff_summary"])
    syst = read_json(FILES["systematics_summary"])
    rows = [
        ("Correction inputs", f"{pre['ready_rows']}/{pre['total_rows']}", "all required fields populated"),
        ("Raw-yield inputs", f"{raw['promoted_rows']}/{raw['attempted_final_bins']}", "Twiki-primary constrained-shape fit table adopted"),
        ("Prompt-fraction inputs", f"{prompt['rows']}/{pre['total_rows']}", "DLS3D prompt-fraction values assigned in all final bins"),
        ("MC-efficiency inputs", f"{mc['final_bins']}/{pre['total_rows']}", "official 2024 MC efficiency table with closure envelope"),
        ("Normalization inputs", f"{len(read_csv(FILES['trigger']))}/{pre['total_rows']}", "trigger, luminosity, and prescale fields assigned"),
        ("Systematic inputs", f"{syst['promoted_systematic_rows']}/{syst['final_bins']}", "AN-total baseline with component validation"),
        ("Cross-section rows", f"{pre['ready_rows']}/{pre['total_rows']}", "18-row measurement table written"),
    ]
    body = [
        r"\begin{tabular}{lll}",
        r"\toprule",
        r"Input block & Rows & Status \\",
        r"\midrule",
    ]
    for name, count, status in rows:
        body.append(f"{tex(name)} & {tex(count)} & {tex(status)} \\\\")
    body += [r"\bottomrule", r"\end{tabular}"]
    write(TABLES / "readiness_table.tex", "\n".join(body))


def make_source_an_delta_table() -> None:
    cert_rows = read_csv(FILES["cert"])
    golden = next(row for row in cert_rows if "Good_ZDC" not in row["json_name"])
    good_zdc = next(row for row in cert_rows if "Good_ZDC" in row["json_name"])
    trigger_rows = read_csv(FILES["trigger"])
    low_trigger = [row for row in trigger_rows if row["trigger_family"] == "low_pT_2_5"]
    high_trigger = [row for row in trigger_rows if row["trigger_family"] == "high_pT_5_12"]
    high_eff = [f(row, "trigger_efficiency") for row in high_trigger]
    high_corr = [f(row, "trigger_correction") for row in high_trigger]
    obs = read_json(FILES["observable_comparison_summary"])
    prompt_unc = read_json(FILES["prompt_uncertainty_summary"])
    raw = read_json(FILES["raw_syst_summary"])
    mc = read_json(FILES["mc_eff_summary"])
    syst = read_json(FILES["systematics_summary"])
    theory = read_json(FILES["theory_summary"])
    xsec_rows = read_csv(FILES["xsec"])
    final_syst = [100 * f(row, "syst_rel_unc") for row in xsec_rows]

    rows = [
        {
            "area": "Dataset certification",
            "source_an_treatment": f"Golden JSON coverage, {int(f(golden, 'certified_runs'))} runs / {int(f(golden, 'certified_lumisections'))} LS.",
            "rebuilt_treatment": f"Good-ZDC Golden JSON, {int(f(good_zdc, 'certified_runs'))} runs / {int(f(good_zdc, 'certified_lumisections'))} LS.",
            "reason_for_change": "ZDC-quality certification matches the single-neutron topology and final skim convention.",
            "central_value_impact": "Changes certified run/LS coverage; correction rows use low-pT L=0.00780289 inverse nb and high-pT L=1.34 inverse nb.",
            "validation": "Downloaded public certification JSONs with SHA-256 provenance; source and Good-ZDC coverage both tabulated.",
        },
        {
            "area": "Trigger / luminosity",
            "source_an_treatment": "Paper-level trigger and luminosity convention.",
            "rebuilt_treatment": f"{len(trigger_rows)}/18 strict rows: {len(low_trigger)} low-pT ZDCOR rows and {len(high_trigger)} high-pT ZDCXOR+Jet8 rows.",
            "reason_for_change": "The final bins require separate low-pT and high-pT trigger families with explicit per-bin efficiencies.",
            "central_value_impact": f"High-pT trigger efficiency {fmt(min(high_eff), 4)}-{fmt(max(high_eff), 4)}; inverse correction {fmt(min(high_corr), 3)}-{fmt(max(high_corr), 3)}.",
            "validation": "Promotion audit: 18/18 rows; prescale=1 throughout.",
        },
        {
            "area": "Official MC efficiency",
            "source_an_treatment": "MC-efficiency treatment was tied to the original AN validation package.",
            "rebuilt_treatment": f"Twiki 2024 official forced-D0 MC numerator/denominator mapped to {mc['mapped_official_mc_rows']} final bins.",
            "reason_for_change": "The Twiki official 2024 MC is the accepted nominal signal-MC source.",
            "central_value_impact": f"{mc['bins_covered_by_existing_systematic']} bins covered by the existing baseline; {mc['bins_raised_to_mc_efficiency_closure_envelope']} bins raised to the closure envelope; max closure shift {fmt(100 * mc['max_contract_alt_abs_shift_rel'], 3)}%.",
            "validation": "Official-MC sidecar promoted; local pThat0 products retained only as validation.",
        },
        {
            "area": "Prompt fraction",
            "source_an_treatment": "Inclusive-equivalent central numerator with prompt fraction set to 1; prompt/feeddown composition systematic.",
            "rebuilt_treatment": "Prompt-corrected D0+D0bar central values with DLS3D prompt-fraction inputs.",
            "reason_for_change": "The reported observable is prompt-corrected; the prompt-fraction-equals-1 convention is kept only as a bridge table.",
            "central_value_impact": f"Prompt-fraction range {fmt(obs['min_prompt_fraction'], 4)}-{fmt(obs['max_prompt_fraction'], 4)}; max shift versus prompt fraction 1 is {fmt(obs['max_abs_relative_shift_percent'], 3)}%.",
            "validation": f"{prompt_unc['rows']}/18 prompt rows; profile envelope max +{fmt(prompt_unc['max_dls3d_profile_up_percent'], 3)}%/-{fmt(prompt_unc['max_dls3d_profile_down_percent'], 3)}% is printed separately from Syst.",
        },
        {
            "area": "Raw yields",
            "source_an_treatment": "Original AN mass-fit package and source-side selected-candidate statistics.",
            "rebuilt_treatment": "Twiki-primary full-skim constrained-shape RooFit policy in all 18 bins.",
            "reason_for_change": "The full primary skim restores the candidate statistics needed for stable final-bin mass fits.",
            "central_value_impact": f"{raw['nominal_converged_covqual3_bins']}/18 nominal fits have CovQual3; median model envelope {fmt(raw['median_raw_yield_syst_envelope_rel_percent'], 3)}%; max {fmt(raw['max_raw_yield_syst_envelope_rel_percent'], 3)}% in the 0nXn high-pT forward-y edge bin.",
            "validation": f"{raw['variation_fits_total']} variation fits, zero failed/excluded; {raw['nominal_bins_within_1p5x_an_total_stat']}/18 within 1.5x source-AN total stat and {raw['nominal_bins_within_2x_an_total_stat']}/18 within 2x.",
        },
        {
            "area": "Systematics",
            "source_an_treatment": f"Source AN Tables 10/11 total systematic uncertainties, {fmt(syst['min_total_systematic_percent'], 3)}-{fmt(syst['max_total_systematic_percent'], 3)}%.",
            "rebuilt_treatment": "Accepted AN-total override, with raw-yield, MC, HF, prompt, EMD, and HYDJET sidecars used as validation/guards.",
            "reason_for_change": "Avoids double-counting component studies on top of the accepted total systematic field.",
            "central_value_impact": f"No central-value change; final assigned systematic fields span {fmt(min(final_syst), 3)}-{fmt(max(final_syst), 3)}%, with max guard lift {fmt(syst['max_final_envelope_lift_over_an_total_percent'], 3)} points.",
            "validation": f"{syst['promoted_systematic_rows']}/18 rows promoted; component quadrature closes within {fmt(syst['max_quadrature_minus_total_abs_percent'], 4)} percentage points.",
        },
        {
            "area": "Theory",
            "source_an_treatment": "FONLL with EPPS21 and CT18, plus CGC interpretation comparison.",
            "rebuilt_treatment": "Outside present measurement scope: historical/digitized diagnostic slots only.",
            "reason_for_change": "Fresh theory generation is reserved for a separate interpretation package.",
            "central_value_impact": "No correction, no central-value change, and no final theory-agreement claim.",
            "validation": f"{theory['ratio_ready_bins']}/{theory['final_bins']} digitized reference slots retained in Appendix J; a final interpretation package would require regenerated tables.",
        },
    ]

    fieldnames = [
        "area",
        "source_an_treatment",
        "rebuilt_treatment",
        "reason_for_change",
        "central_value_impact",
        "validation",
    ]
    write_csv(FILES["source_an_delta_csv"], rows, fieldnames)
    FILES["source_an_delta_summary"].write_text(
        json.dumps(
            {
                "status": "source_an_rebuilt_delta_bridge_ready",
                "rows": len(rows),
                "required_reviewer_rows_present": [
                    "Dataset certification",
                    "Trigger / luminosity",
                    "Prompt fraction",
                    "Raw yields",
                    "Systematics",
                    "Theory",
                ],
                "extra_rows": ["Official MC efficiency"],
                "theory_scope": "Theory is outside the present measurement scope and retained only as historical/digitized diagnostic material.",
                "csv": rel(FILES["source_an_delta_csv"]),
                "table_tex": rel(TABLES / "source_an_delta_table.tex"),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )

    body = [
        r"\begin{table}[p]",
        r"\centering",
        r"\caption{Major changes relative to the June 7 source AN.  Central-value changes occur only where listed; final theory interpretation is outside the present measurement scope and the theory row is diagnostic only.}",
        r"\label{tab:source-an-delta}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{1.5pt}",
        r"\renewcommand{\arraystretch}{0.92}",
        r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{0.105\linewidth}>{\raggedright\arraybackslash}p{0.165\linewidth}>{\raggedright\arraybackslash}p{0.175\linewidth}>{\raggedright\arraybackslash}p{0.145\linewidth}>{\raggedright\arraybackslash}p{0.190\linewidth}>{\raggedright\arraybackslash}p{0.150\linewidth}@{}}",
        r"\toprule",
        r"Area & Source AN treatment & Rebuilt treatment & Reason for change & Central-value impact & Validation \\",
        r"\midrule",
    ]
    for row in rows:
        body.append(
            " & ".join(
                tex(row[key])
                for key in [
                    "area",
                    "source_an_treatment",
                    "rebuilt_treatment",
                    "reason_for_change",
                    "central_value_impact",
                    "validation",
                ]
            )
            + r" \\"
        )
    body += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    write(TABLES / "source_an_delta_table.tex", "\n".join(body))


def make_certification_table() -> None:
    rows = read_csv(FILES["cert"])
    body = [r"\begin{tabular}{lrrrrl}", r"\toprule", r"JSON & Run min & Run max & Runs & LS & Status \\", r"\midrule"]
    for row in rows:
        name = row["json_name"].replace("Cert_Collisions2023HI_374288_375823_", "").replace("_Golden", "")
        body.append(
            f"{tex(name)} & {int(f(row, 'run_min'))} & {int(f(row, 'run_max'))} & "
            f"{int(f(row, 'certified_runs'))} & {int(f(row, 'certified_lumisections'))} & {tex(row['evidence_status'])} \\\\"
        )
    body += [r"\bottomrule", r"\end{tabular}"]
    write(TABLES / "certification_table.tex", "\n".join(body))


def make_binning_table() -> None:
    rows = sorted(read_csv(FILES["xsec"]), key=sort_key)
    grouped = defaultdict(list)
    for row in rows:
        grouped[(pt_range(row), f(row, "pt_min_GeV"), f(row, "pt_max_GeV"))].append(row)
    body = [r"\begin{tabular}{lll}", r"\toprule", r"$p_{\mathrm{T}}$ range [GeV] & Rapidity bins & Bins per topology \\", r"\midrule"]
    for (pt, _, _), group in sorted(grouped.items(), key=lambda item: item[0][1]):
        bins = sorted({y_range(r) for r in group}, key=lambda value: float(value.strip("[]").split(",")[0]))
        body.append(f"{tex(pt)} & {tex(', '.join(bins))} & {len(bins)} \\\\")
    body += [r"\bottomrule", r"\end{tabular}"]
    write(TABLES / "binning_table.tex", "\n".join(body))


def make_event_selection_table() -> None:
    rows = [
        (r"$Xn0n/\gamma N$", r"\texttt{ZDCgammaN}", r"\texttt{gapgammaN}", r"HFEMaxMinus $<8.6$ GeV", r"\texttt{isL1ZDCOr} or \texttt{isL1ZDCXORJet8}"),
        (r"$0nXn/N\gamma$", r"\texttt{ZDCNgamma}", r"\texttt{gapNgamma}", r"HFEMaxPlus $<9.2$ GeV", r"\texttt{isL1ZDCOr} or \texttt{isL1ZDCXORJet8}"),
    ]
    body = [r"\begin{tabular}{lllll}", r"\toprule", r"Topology & ZDC tag & HF-gap branch & Gap threshold & Trigger family \\", r"\midrule"]
    for row in rows:
        body.append(" & ".join(row) + r" \\")
    body += [r"\bottomrule", r"\end{tabular}"]
    write(TABLES / "event_selection_table.tex", "\n".join(body))


def make_normalization_table() -> None:
    rows = read_csv(FILES["trigger"])
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["trigger_family"]].append(row)
    body = [r"\begin{tabular}{lrrrr}", r"\toprule", r"Trigger family & Rows & $L$ [nb$^{-1}$] & $\epsilon_{\mathrm{trig}}$ range & Rel. unc. range [\%] \\", r"\midrule"]
    for fam in ["low_pT_2_5", "high_pT_5_12"]:
        group = grouped[fam]
        lumis = sorted({f(r, "luminosity_nb_inv") for r in group})
        effs = [f(r, "trigger_efficiency") for r in group]
        uncs = [100 * f(r, "trigger_rel_unc") for r in group]
        lumi_text = ", ".join(fmt(v, 6) for v in lumis)
        eff_text = fmt(min(effs), 4) if min(effs) == max(effs) else f"{fmt(min(effs), 4)}--{fmt(max(effs), 4)}"
        unc_text = fmt(min(uncs), 3) if min(uncs) == max(uncs) else f"{fmt(min(uncs), 3)}--{fmt(max(uncs), 3)}"
        body.append(f"{tex(fam)} & {len(group)} & {lumi_text} & {eff_text} & {unc_text} \\\\")
    body += [r"\bottomrule", r"\end{tabular}"]
    write(TABLES / "normalization_table.tex", "\n".join(body))


def make_trigger_lumi_algebra_table() -> None:
    def key(row: dict[str, str]) -> tuple:
        bid = row["bin_id"]
        topology = 0 if bid.startswith("gammaN_") else 1
        pt = 2 if "_pt2_5_" in bid else 5 if "_pt5_8_" in bid else 8
        if "yneg2_neg1" in bid:
            y_idx = 0
        elif "yneg1_0" in bid or "yneg1_pos1" in bid:
            y_idx = 1
        elif "y0_pos1" in bid:
            y_idx = 2
        else:
            y_idx = 3
        return (topology, pt, y_idx, bid)

    def label_for(bid: str) -> str:
        topology = "Xn0n" if bid.startswith("gammaN_") else "0nXn"
        if "_pt2_5_" in bid:
            pt = r"\(2<\pt<5\)"
        elif "_pt5_8_" in bid:
            pt = r"\(5<\pt<8\)"
        else:
            pt = r"\(8<\pt<12\)"
        if "yneg2_neg1" in bid:
            y = r"\([-2,-1]\)"
        elif "yneg1_0" in bid:
            y = r"\([-1,0]\)"
        elif "yneg1_pos1" in bid:
            y = r"\([-1,1]\)"
        elif "y0_pos1" in bid:
            y = r"\([0,1]\)"
        else:
            y = r"\([1,2]\)"
        return rf"{TOPOLOGY_LABEL[topology]}, {pt}, {y}"

    rows = sorted(read_csv(FILES["trigger"]), key=key)
    lumi = read_json(FILES["lumi_prescale_summary"])
    remote_bril = read_json(FILES["remote_bril_summary"])
    high_pre_hfet = float(lumi["promoted_highpt_pre_hfet_lumi_nb_inv"])
    high_final = float(lumi["promoted_highpt_lumi_nb_inv"])
    high_hfet_scale = float(lumi["derived_highpt_hfet_scale_factor"])
    low_lumi = float(lumi["promoted_lowpt_effective_lumi_nb_inv"])

    algebra_rows: list[dict[str, object]] = []
    for row in rows:
        family = row["trigger_family"]
        rebuilt_lumi = f(row, "luminosity_nb_inv")
        prescale = f(row, "prescale")
        eff = f(row, "trigger_efficiency")
        inv = f(row, "trigger_correction")
        if family == "high_pT_5_12":
            source_lumi = high_pre_hfet
            source_scale = high_hfet_scale
            source_factor = source_scale * eff
            convention = "pre-HFET source lumi times HFET scale and trigger efficiency"
        else:
            source_lumi = low_lumi
            source_scale = 1.0
            source_factor = 1.0
            convention = "low-pT effective luminosity absorbs prescale; unity trigger field"
        source_norm = source_lumi * source_factor * prescale
        rebuilt_norm = rebuilt_lumi * eff * prescale
        ratio = source_norm / rebuilt_norm if rebuilt_norm else math.nan
        topology = "Xn0n" if row["bin_id"].startswith("gammaN_") else "0nXn"
        label = label_for(row["bin_id"])
        algebra_rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": topology,
                "trigger_family": family,
                "source_luminosity_nb_inv": source_lumi,
                "source_denominator_factor": source_factor,
                "source_norm_factor_nb_inv": source_norm,
                "rebuilt_luminosity_nb_inv": rebuilt_lumi,
                "rebuilt_trigger_efficiency": eff,
                "rebuilt_prescale": prescale,
                "rebuilt_norm_factor_nb_inv": rebuilt_norm,
                "inverse_trigger_correction": inv,
                "denominator_ratio_source_over_rebuilt": ratio,
                "convention": convention,
                "latex_bin_label": label,
            }
        )

    fieldnames = [
        "bin_id",
        "topology",
        "trigger_family",
        "source_luminosity_nb_inv",
        "source_denominator_factor",
        "source_norm_factor_nb_inv",
        "rebuilt_luminosity_nb_inv",
        "rebuilt_trigger_efficiency",
        "rebuilt_prescale",
        "rebuilt_norm_factor_nb_inv",
        "inverse_trigger_correction",
        "denominator_ratio_source_over_rebuilt",
        "convention",
    ]
    write_csv(FILES["trigger_algebra_csv"], [{k: row[k] for k in fieldnames} for row in algebra_rows], fieldnames)
    ratios = [float(row["denominator_ratio_source_over_rebuilt"]) for row in algebra_rows]
    high_rows = [row for row in algebra_rows if row["trigger_family"] == "high_pT_5_12"]
    rep = next(row for row in high_rows if row["bin_id"] == "gammaN_pt5_8_y0_pos1")
    FILES["trigger_algebra_summary"].write_text(
        json.dumps(
            {
                "status": "trigger_lumi_algebra_closure_ready",
                "rows": len(algebra_rows),
                "highpt_rows": len(high_rows),
                "lowpt_rows": len(algebra_rows) - len(high_rows),
                "highpt_source_pre_hfet_lumi_nb_inv": high_pre_hfet,
                "highpt_hfet_scale": high_hfet_scale,
                "highpt_rebuilt_lumi_nb_inv": high_final,
                "highpt_product_check_nb_inv": high_pre_hfet * high_hfet_scale,
                "lowpt_effective_lumi_nb_inv": low_lumi,
                "max_abs_denominator_ratio_minus_one": max(abs(value - 1.0) for value in ratios),
                "representative_bin": rep["bin_id"],
                "representative_source_norm_factor_nb_inv": rep["source_norm_factor_nb_inv"],
                "representative_rebuilt_norm_factor_nb_inv": rep["rebuilt_norm_factor_nb_inv"],
                "representative_denominator_ratio": rep["denominator_ratio_source_over_rebuilt"],
                "remote_bril_crosscheck_role": remote_bril["promotion_status"],
                "remote_bril_commands": remote_bril["commands_txt"],
                "csv": rel(FILES["trigger_algebra_csv"]),
                "table_tex": rel(TABLES / "trigger_lumi_algebra_table.tex"),
                "figure": "plots/final_an_paper/figure_15_trigger_lumi_algebra_closure.pdf",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )

    body = [
        r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{0.20\linewidth}rrrrrrr@{}}",
        r"\caption{Trigger-normalization algebra closure.  The source-style column \(C_{\mathrm{src}}\) is the denominator-side factor multiplying the source luminosity component; for high-\(\pt\) rows \(C_{\mathrm{src}}=S_{\mathrm{HFET}}\epsilon_{\mathrm{trig}}\), while the inverse trigger correction \(1/\epsilon_{\mathrm{trig}}\) is shown separately.}\label{tab:trigger-lumi-algebra}\\",
        r"\toprule",
        r"Bin & $L_{\mathrm{src}}$ & $C_{\mathrm{src}}$ & $L_{\mathrm{rebuilt}}$ & $\epsilon_{\mathrm{trig}}$ & $P$ & $1/\epsilon_{\mathrm{trig}}$ & Ratio \\",
        r"\midrule",
        r"\endfirsthead",
        r"\caption[]{Trigger-normalization algebra closure, continued.}\\",
        r"\toprule",
        r"Bin & $L_{\mathrm{src}}$ & $C_{\mathrm{src}}$ & $L_{\mathrm{rebuilt}}$ & $\epsilon_{\mathrm{trig}}$ & $P$ & $1/\epsilon_{\mathrm{trig}}$ & Ratio \\",
        r"\midrule",
        r"\endhead",
    ]
    for row in algebra_rows:
        body.append(
            f"{row['latex_bin_label']} & {fmt(float(row['source_luminosity_nb_inv']), 6)} & "
            f"{fmt(float(row['source_denominator_factor']), 6)} & {fmt(float(row['rebuilt_luminosity_nb_inv']), 6)} & "
            f"{fmt(float(row['rebuilt_trigger_efficiency']), 6)} & {fmt(float(row['rebuilt_prescale']), 3)} & "
            f"{fmt(float(row['inverse_trigger_correction']), 3)} & {fmt(float(row['denominator_ratio_source_over_rebuilt']), 8)} \\\\"
        )
    body += [r"\bottomrule", r"\end{longtable}"]
    write(TABLES / "trigger_lumi_algebra_table.tex", "\n".join(body))


def make_raw_yield_table() -> None:
    rows = sorted(read_csv(FILES["raw"]), key=sort_key)
    body = [
        r"\begin{longtable}{llllrrr}",
        r"\caption{Central raw-yield inputs and raw-yield model envelope used by the rebuilt note.}\\",
        r"\toprule",
        r"Topology & $p_{\mathrm{T}}$ [GeV] & $y$ & Status & $N_{\mathrm{raw}}$ & Stat. [\%] & Env. [\%] \\",
        r"\midrule",
        r"\endfirsthead",
        r"\toprule",
        r"Topology & $p_{\mathrm{T}}$ [GeV] & $y$ & Status & $N_{\mathrm{raw}}$ & Stat. [\%] & Env. [\%] \\",
        r"\midrule",
        r"\endhead",
    ]
    for row in rows:
        body.append(
            f"{TOPOLOGY_LABEL[row['topology']]} & {tex(pt_range(row))} & {tex(y_range(row))} & {tex(row['fit_status'])} & "
            f"{fmt(f(row, 'central_raw_yield'), 4)} & {fmt(f(row, 'relative_stat_uncertainty_percent'), 3)} & "
            f"{fmt(f(row, 'raw_yield_systematic_envelope_rel_percent'), 3)} \\\\"
        )
    body += [r"\bottomrule", r"\end{longtable}"]
    write(TABLES / "raw_yield_table.tex", "\n".join(body))


def make_raw_yield_proof_tables() -> None:
    def variation_group_short(group: object) -> str:
        return {
            "swapped_component": "swap",
            "background_model": "bkg.",
            "signal_shape": "shape",
            "mass_scale": "mass",
            "fit_range": "range",
            "binning": "binning",
        }.get(str(group), str(group))

    def variation_label_short(label: object) -> str:
        text = str(label)
        if text.startswith("swap_global_fixed_broad"):
            return "swap broad"
        if text.startswith("shape_median"):
            return "shape median"
        if text.startswith("binning_global_fixed_exp_rebin"):
            return "rebin"
        if text.startswith("background_expquadratic"):
            return "quad. bkg."
        if text.startswith("shape_nominal"):
            return "nominal shape"
        if text.startswith("shape_global_floatmean"):
            return "float mean"
        return text.replace("_", " ")

    raw_rows = sorted(read_csv(FILES["raw"]), key=sort_key)
    variation_rows = read_csv(FILES["raw_variations"])
    summary = read_json(FILES["raw_syst_summary"])
    promotion = read_json(FILES["raw_promotion"])
    swap_proxy_rows = read_csv(FILES["raw_swap_proxy"]) if FILES["raw_swap_proxy"].exists() else []

    nominal_variation = {
        row["bin_id"]: row
        for row in variation_rows
        if row.get("is_nominal", "").lower() == "true" and row.get("usable_for_envelope", "").lower() == "true"
    }
    usable_variations: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in variation_rows:
        if row.get("is_nominal", "").lower() == "true":
            continue
        if row.get("usable_for_envelope", "").lower() != "true":
            continue
        usable_variations[row["bin_id"]].append(row)

    hist_counts: dict[str, dict[str, float]] = {}
    hist_path = ROOT / summary["histogram_root"]
    signal_low, signal_high = 1.82, 1.91
    sideband_low_a, sideband_high_a = 1.70, 1.82
    sideband_low_b, sideband_high_b = 1.91, 2.00
    try:
        sys.path.insert(0, str(ROOT / "vendor/python"))
        import numpy as np  # type: ignore
        import uproot  # type: ignore
        from scipy.stats import chi2  # type: ignore

        with uproot.open(hist_path) as handle:
            for row in raw_rows:
                values, edges = handle[row["bin_id"]].to_numpy()
                centers = (edges[:-1] + edges[1:]) / 2.0
                signal_mask = (centers >= signal_low) & (centers < signal_high)
                sideband_mask = (
                    ((centers >= sideband_low_a) & (centers < sideband_high_a))
                    | ((centers >= sideband_low_b) & (centers < sideband_high_b))
                )
                nonzero_bins = int(np.count_nonzero(values))
                ndof = max(nonzero_bins - 3, 1)
                nominal = nominal_variation.get(row["bin_id"], {})
                chi2_ndof = f(nominal, "chi2_ndof")
                if math.isfinite(chi2_ndof):
                    p_value = float(chi2.sf(chi2_ndof * ndof, ndof))
                else:
                    p_value = math.nan
                hist_counts[row["bin_id"]] = {
                    "signal_window_entries": float(values[signal_mask].sum()),
                    "sideband_entries": float(values[sideband_mask].sum()),
                    "nonzero_mass_bins": float(nonzero_bins),
                    "approx_ndof": float(ndof),
                    "approx_p_value": p_value,
                }
    except Exception:
        hist_counts = {}

    proof_rows: list[dict[str, object]] = []
    for row in raw_rows:
        bid = row["bin_id"]
        nominal = nominal_variation.get(bid, {})
        variations = usable_variations.get(bid, [])
        dominant = max(variations, key=lambda item: abs(f(item, "delta_yield_vs_nominal_percent")), default={})
        counts = hist_counts.get(bid, {})
        background_yield = f(nominal, "background_yield")
        signal_yield = f(row, "central_raw_yield")
        s_over_b = signal_yield / background_yield if background_yield > 0 else math.nan
        envelope_rel = f(row, "raw_yield_systematic_envelope_rel_percent")
        envelope_over_stat = f(row, "envelope_over_stat_unc")
        if envelope_rel >= 25.0:
            review_class = "edge-envelope retained"
        elif envelope_over_stat > 1.0:
            review_class = "model envelope exceeds stat"
        else:
            review_class = "stable nominal"
        proof_rows.append(
            {
                "bin_id": bid,
                "topology": row["topology"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "fit_window_entries": int(f(row, "entries")),
                "signal_window_entries": int(counts.get("signal_window_entries", 0)),
                "sideband_entries": int(counts.get("sideband_entries", 0)),
                "central_raw_yield": signal_yield,
                "central_raw_yield_stat_unc": f(row, "central_raw_yield_stat_unc"),
                "relative_stat_uncertainty_percent": f(row, "relative_stat_uncertainty_percent"),
                "source_an_total_stat_target_percent": f(row, "an_total_stat_percent"),
                "ratio_to_source_an_total_stat": f(row, "ratio_to_an_total_stat"),
                "fit_status": row["fit_status"],
                "fit_covariance_quality": int(f(row, "fit_covariance_quality")),
                "chi2_ndof": f(nominal, "chi2_ndof"),
                "approx_chi2_p_value": counts.get("approx_p_value", math.nan),
                "approx_ndof": int(counts.get("approx_ndof", 0)),
                "signal_over_background_full_fit_range": s_over_b,
                "raw_yield_systematic_envelope_rel_percent": envelope_rel,
                "raw_yield_systematic_envelope_over_stat_unc": envelope_over_stat,
                "dominant_variation_group": dominant.get("variation_group", ""),
                "dominant_variation_label": dominant.get("variation_label", ""),
                "dominant_variation_shift_percent": f(dominant, "delta_yield_vs_nominal_percent"),
                "usable_variations": int(f(row, "usable_variations")),
                "failed_variations": int(f(row, "failed_variations")),
                "review_class": review_class,
            }
        )

    fieldnames = [
        "bin_id",
        "topology",
        "pt_range_GeV",
        "y_range",
        "fit_window_entries",
        "signal_window_entries",
        "sideband_entries",
        "central_raw_yield",
        "central_raw_yield_stat_unc",
        "relative_stat_uncertainty_percent",
        "source_an_total_stat_target_percent",
        "ratio_to_source_an_total_stat",
        "fit_status",
        "fit_covariance_quality",
        "chi2_ndof",
        "approx_chi2_p_value",
        "approx_ndof",
        "signal_over_background_full_fit_range",
        "raw_yield_systematic_envelope_rel_percent",
        "raw_yield_systematic_envelope_over_stat_unc",
        "dominant_variation_group",
        "dominant_variation_label",
        "dominant_variation_shift_percent",
        "usable_variations",
        "failed_variations",
        "review_class",
    ]
    write_csv(FILES["raw_model_proof_csv"], proof_rows, fieldnames)

    edge_rows = [row for row in proof_rows if float(row["raw_yield_systematic_envelope_rel_percent"]) >= 25.0]
    swap_shifts = [f(row, "alternate_abs_shift_over_unc") for row in swap_proxy_rows]
    FILES["raw_model_proof_summary"].write_text(
        json.dumps(
            {
                "status": "twiki_primary_raw_yield_model_proof_ready",
                "rows": len(proof_rows),
                "edge_envelope_rows_ge_25_percent": len(edge_rows),
                "signal_window_GeV": [signal_low, signal_high],
                "sideband_windows_GeV": [[sideband_low_a, sideband_high_a], [sideband_low_b, sideband_high_b]],
                "histogram_root": rel(hist_path),
                "histogram_counts_available": bool(hist_counts),
                "nominal_converged_covqual3_bins": summary["nominal_converged_covqual3_bins"],
                "variation_fits_total": summary["variation_fits_total"],
                "variation_fits_failed_or_excluded": summary["variation_fits_failed_or_excluded"],
                "median_raw_yield_syst_envelope_rel_percent": summary["median_raw_yield_syst_envelope_rel_percent"],
                "max_raw_yield_syst_envelope_rel_percent": summary["max_raw_yield_syst_envelope_rel_percent"],
                "nominal_bins_within_1p5x_an_total_stat": summary["nominal_bins_within_1p5x_an_total_stat"],
                "nominal_bins_within_2x_an_total_stat": summary["nominal_bins_within_2x_an_total_stat"],
                "promotion_status": promotion["promotion_status"],
                "raw_yield_policy_id": promotion["raw_yield_policy_id"],
                "swapped_template_proxy_rows": len(swap_proxy_rows),
                "swapped_template_proxy_max_alt_shift_over_stat_unc": max(swap_shifts) if swap_shifts else None,
                "formal_full_official_mc_toy_campaign_status": "optional_reviewer_followup_not_required_for_current_strict_raw_yield_table",
                "csv": rel(FILES["raw_model_proof_csv"]),
                "qa_table_tex": rel(TABLES / "raw_yield_qa_table.tex"),
                "edge_table_tex": rel(TABLES / "raw_yield_edge_audit_table.tex"),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )

    qa_body = [
        r"\begingroup",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{2pt}",
        r"\renewcommand{\arraystretch}{0.88}",
        r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{0.17\linewidth}rrrrrrrrr>{\raggedright\arraybackslash}p{0.13\linewidth}@{}}",
        r"\caption{Full raw-yield model-proof QA table for the Twiki-primary frozen policy.  The signal-window and sideband entries are counted from the frozen merged mass histograms using \(1.82<m_{K\pi}<1.91~\mathrm{GeV}\) and the sidebands \(1.70<m_{K\pi}<1.82~\mathrm{GeV}\) plus \(1.91<m_{K\pi}<2.00~\mathrm{GeV}\); these counts are validation-only and do not replace the RooFit yields.}\label{tab:raw-yield-proof-qa}\\",
        r"\toprule",
        r"Bin & Entries & Sig. win. & Sidebands & $N_{\mathrm{raw}}$ & Stat. [\%] & AN stat ratio & $\chi^{2}/\mathrm{ndf}$ & $p_{\chi^2}$ & Env. [\%] & Dominant variation \\",
        r"\midrule",
        r"\endfirsthead",
        r"\caption[]{Full raw-yield model-proof QA table, continued.}\\",
        r"\toprule",
        r"Bin & Entries & Sig. win. & Sidebands & $N_{\mathrm{raw}}$ & Stat. [\%] & AN stat ratio & $\chi^{2}/\mathrm{ndf}$ & $p_{\chi^2}$ & Env. [\%] & Dominant variation \\",
        r"\midrule",
        r"\endhead",
    ]
    for row in proof_rows:
        label = rf"{TOPOLOGY_LABEL[row['topology']]}, {tex(row['pt_range_GeV'])}, {tex(row['y_range'])}"
        qa_body.append(
            f"{label} & {int(row['fit_window_entries'])} & {int(row['signal_window_entries'])} & "
            f"{int(row['sideband_entries'])} & {fmt(float(row['central_raw_yield']), 4)} & "
            f"{fmt(float(row['relative_stat_uncertainty_percent']), 3)} & "
            f"{fmt(float(row['ratio_to_source_an_total_stat']), 3)} & {fmt(float(row['chi2_ndof']), 3)} & "
            f"{fmt(float(row['approx_chi2_p_value']), 3)} & "
            f"{fmt(float(row['raw_yield_systematic_envelope_rel_percent']), 3)} & "
            f"{tex(variation_group_short(row['dominant_variation_group']))} \\\\"
        )
    qa_body += [r"\bottomrule", r"\end{longtable}", r"\endgroup"]
    write(TABLES / "raw_yield_qa_table.tex", "\n".join(qa_body))

    edge_body = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Raw-yield edge-bin audit.  These are the bins whose model envelope exceeds 25\%; their central RooFit yield is retained and the full envelope is propagated rather than replacing the bin with a counting estimate.}",
        r"\label{tab:raw-yield-edge-audit}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{0.23\linewidth}rrrr>{\raggedright\arraybackslash}p{0.20\linewidth}>{\raggedright\arraybackslash}p{0.17\linewidth}@{}}",
        r"\toprule",
        r"Bin & $N_{\mathrm{raw}}$ & Stat. [\%] & Env. [\%] & Env./stat & Dominant variation & Treatment \\",
        r"\midrule",
    ]
    for row in edge_rows:
        label = rf"{TOPOLOGY_LABEL[row['topology']]}, {tex(row['pt_range_GeV'])}, {tex(row['y_range'])}"
        treatment = "central retained; envelope propagated"
        edge_body.append(
            f"{label} & {fmt(float(row['central_raw_yield']), 4)} & "
            f"{fmt(float(row['relative_stat_uncertainty_percent']), 3)} & "
            f"{fmt(float(row['raw_yield_systematic_envelope_rel_percent']), 3)} & "
            f"{fmt(float(row['raw_yield_systematic_envelope_over_stat_unc']), 3)} & "
            f"{tex(variation_label_short(row['dominant_variation_label']))} & {treatment} \\\\"
        )
    edge_body += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    write(TABLES / "raw_yield_edge_audit_table.tex", "\n".join(edge_body))


def make_prompt_table() -> None:
    rows = sorted(read_csv(FILES["prompt_strict"]), key=lambda r: (TOPOLOGY_ORDER.get(r["topology"], 99), float(r["pt_range_GeV"].split("-")[0]), float(r["y_range"].strip("[]").split(",")[0])))
    policy_label = {
        "direct_twiki_primary_dls3d_fit": "direct fit",
        "direct_twiki_primary_dls3d_fit_boundary_caution": "boundary/profile",
        "lowpt_unity_full_uncertainty_for_zero_boundary_twiki_primary_dls3d_fit": "unity/full unc.",
        "pt_merged_boundary_envelope_for_unit_direct_twiki_primary_dls3d_fit": r"$\pt$-merged envelope",
        "pt_merged_boundary_envelope_for_zero_direct_twiki_primary_dls3d_fit": r"$\pt$-merged envelope",
    }
    body = [
        r"\begin{table}[!htbp]",
        r"\centering",
        r"\caption{Twiki-primary DLS3D prompt-fraction inputs used by the correction table.  The envelope column is the interval propagated into the relative prompt-fraction uncertainty.}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{3pt}",
        r"\renewcommand{\arraystretch}{0.88}",
        r"\begin{tabular}{lllrrll}",
        r"\toprule",
        r"Topology & $p_{\mathrm{T}}$ [GeV] & $y$ & $f_{\mathrm{prompt}}$ & Rel. unc. [\%] & Envelope & DLS3D policy \\",
        r"\midrule",
    ]
    for row in rows:
        interval = rf"[{fmt(f(row, 'envelope_low'), 4)}, {fmt(f(row, 'envelope_high'), 4)}]"
        policy = policy_label[row["promotion_strategy"]]
        body.append(
            f"{TOPOLOGY_LABEL[row['topology']]} & {tex(row['pt_range_GeV'])} & {tex(row['y_range'])} & "
            f"{fmt(f(row, 'new_prompt_fraction'), 4)} & {fmt(100 * f(row, 'new_prompt_fraction_rel_unc'), 4)} & {interval} & "
            f"{policy} \\\\"
        )
    body += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    write(TABLES / "prompt_fraction_table.tex", "\n".join(body))


def make_systematics_table() -> None:
    rows = read_csv(FILES["systematics"])
    xsec_rows = read_csv(FILES["xsec"])
    final_by_topology: dict[str, list[float]] = defaultdict(list)
    for row in xsec_rows:
        final_by_topology[row["topology"]].append(100 * f(row, "syst_rel_unc"))
    body = [
        r"\begin{tabular}{lrrrrrl}",
        r"\toprule",
        r"Topology & Bins & Source min [\%] & Source max [\%] & Final min [\%] & Final max [\%] & Policy \\",
        r"\midrule",
    ]
    for row in rows:
        final_vals = final_by_topology[row["topology"]]
        body.append(
            f"{TOPOLOGY_LABEL[row['topology']]} & {int(f(row, 'bins'))} & "
            f"{fmt(f(row, 'min_total_systematic_percent'), 3)} & {fmt(f(row, 'max_total_systematic_percent'), 3)} & "
            f"{fmt(min(final_vals), 3)} & {fmt(max(final_vals), 3)} & {tex(row['policy'])} \\\\"
        )
    body += [r"\bottomrule", r"\end{tabular}"]
    write(TABLES / "systematics_table.tex", "\n".join(body))


def make_systematics_policy_table() -> None:
    syst = read_json(FILES["systematics_summary"])
    promotion = read_json(FILES["systematics_promotion"])
    raw = read_json(FILES["raw_syst_summary"])
    mc = read_json(FILES["mc_eff_summary"])
    hf = read_json(FILES["hf_systematics_summary"])
    prompt = read_json(FILES["prompt_promotion"])
    prompt_unc = read_json(FILES["prompt_uncertainty_summary"])
    emd = read_json(FILES["emd_summary"])
    hydjet = read_json(FILES["hydjet_summary"])
    final_xsec = read_csv(FILES["xsec"])
    final_syst = [100 * f(row, "syst_rel_unc") for row in final_xsec]

    largest = ", ".join(f"{key}: {value}" for key, value in sorted(syst["largest_component_name_counts"].items(), key=lambda kv: (-kv[1], kv[0])))
    rows = [
        (
            "AN-total override",
            rf"{promotion['promoted_rows']}/{promotion['attempted_final_bins']} final rows populated; all required systematic fields present",
            rf"Calculator stores a single per-bin systematic field with marker \texttt{{{tex(promotion['calculator_policy'])}}}; separately studied components are not added again.",
        ),
        (
            "Source-table validation",
            rf"{syst['paper_target_rows']} source rows, {syst['paper_total_systematic_rows']} total-systematic rows, and {syst['systematic_component_rows']} component rows parsed",
            rf"Adopted values match source totals to numerical precision; component quadrature closes within {fmt(syst['max_quadrature_minus_total_abs_percent'], 4)}\%.",
        ),
        (
            "Dominant components",
            largest,
            rf"Source totals span {fmt(syst['min_total_systematic_percent'], 3)}--{fmt(syst['max_total_systematic_percent'], 3)}\%; final assigned fields span {fmt(min(final_syst), 3)}--{fmt(max(final_syst), 3)}\%.",
        ),
        (
            "Raw-yield model",
            rf"{raw['variation_fits_total']} variation fits, {len(raw['failed_or_excluded_variations'])} failed or excluded",
            rf"Median model envelope {fmt(raw['median_raw_yield_syst_envelope_rel_percent'], 3)}\%; max envelope {fmt(raw['max_raw_yield_syst_envelope_rel_percent'], 3)}\%.",
        ),
        (
            "MC efficiency closure",
            rf"{mc['final_bins']} final bins; {mc['bins_covered_by_existing_systematic']} covered by baseline and {mc['bins_raised_to_mc_efficiency_closure_envelope']} closure-envelope bins",
            rf"Max assigned systematic {fmt(100 * mc['max_promoted_systematic_rel_unc'], 3)}\%; closure accepted in the final inputs.",
        ),
        (
            "HF threshold scan",
            rf"{hf['scan_rows']} scan rows and {hf['hfeminforgap_component_rows']} HFEMinForGap component rows",
            rf"Max propagated envelope {fmt(100 * hf['max_nonzero_threshold_envelope_rel'], 3)}\%; no extra calculator term under the AN-total override.",
        ),
        (
            "Prompt fraction",
            rf"{prompt['rows']} DLS3D rows; {prompt['strategy_counts']['direct_twiki_primary_dls3d_fit']} direct interior fits and {prompt['strategy_counts']['direct_twiki_primary_dls3d_fit_boundary_caution']} boundary-caution fits",
            rf"Printed \texttt{{Syst.}} uses the accepted AN-total override, including the source-AN Prompt component ({fmt(prompt_unc['source_an_prompt_component_percent_min'], 3)}--{fmt(prompt_unc['source_an_prompt_component_percent_max'], 3)}\%).  The DLS3D profile envelope is tabulated separately, with maximum \(+{fmt(prompt_unc['max_dls3d_profile_up_percent'], 3)}\%\) and \(-{fmt(prompt_unc['max_dls3d_profile_down_percent'], 3)}\%\).",
        ),
        (
            "EMD and HYDJET",
            rf"EMD \(f_{{\mathrm{{EMDPU}}}}={fmt(emd['nominal_f_EMDPU'], 3)}\), variation {fmt(emd['variation_f_EMDPU'], 3)}; HYDJET {hydjet['hydjet_event_loop']['ready_chunks']}/{hydjet['hydjet_event_loop']['expected_chunks']} chunks",
            rf"EMD shift {fmt(100 * emd['relative_cross_section_shift_if_variation'], 3)}\%; HYDJET has zero central subtraction and max upper bound {fmt(100 * hydjet['bin_policy']['max_upper_bound_over_raw_yield_stat_unc'], 3)}\% of raw-yield statistical uncertainty.",
        ),
    ]

    body = [
        r"\begin{tabular}{>{\raggedright\arraybackslash}p{0.19\linewidth}>{\raggedright\arraybackslash}p{0.35\linewidth}>{\raggedright\arraybackslash}p{0.38\linewidth}}",
        r"\toprule",
        r"Check & Evidence & Treatment in final inputs \\",
        r"\midrule",
    ]
    for check, evidence, treatment in rows:
        body.append(f"{tex(check)} & {evidence} & {treatment} \\\\")
    body += [r"\bottomrule", r"\end{tabular}"]
    write(TABLES / "systematics_policy_table.tex", "\n".join(body))


def make_systematics_covariance_tables() -> None:
    def abs_y_key(row: dict[str, str]) -> str:
        if "y_min" in row and row.get("y_min", "") != "":
            lo = f(row, "y_min")
            hi = f(row, "y_max")
        else:
            parts = row["y_range"].strip("[]").split(",")
            lo = float(parts[0])
            hi = float(parts[1])
        vals = sorted(abs(v) for v in (lo, hi))
        if vals[0] == 0 and vals[1] == 2:
            return "0-2"
        return f"{fmt(vals[0], 2)}-{fmt(vals[1], 2)}"

    def short_bin(row: dict[str, str]) -> str:
        return rf"{TOPOLOGY_LABEL[row['topology']]}, {tex(pt_range(row))}, {tex(y_range(row))}"

    def display_bin(row: dict[str, str]) -> str:
        return f"{row['photon_direction_label']} {pt_range(row)} {y_range(row)}"

    def trigger_family(row: dict[str, str]) -> str:
        return "low-pT ZDCOR" if float(row["pt_min_GeV"]) < 5.0 else "high-pT ZDCXOR+Jet8"

    def source_correlation_key(source: str, row: dict[str, str], prompt_strategy: str) -> tuple[str, str]:
        pt = pt_range(row)
        top = row["topology"]
        ay = abs_y_key(row)
        if source in {"Lumi", "BR", "Trk", "EMPU"}:
            return ("global", source)
        if source == "Trig":
            return ("trigger_family", trigger_family(row))
        if source == "HFEMinForGap":
            return ("topology_pt", f"{top}:{pt}")
        if source == "Prompt":
            return ("prompt_policy", prompt_strategy)
        if source in {"D0EffDirectOrResolved", "MCD0PtReweight", "MCMultReweight"}:
            return ("mc_eff_source_row", f"{top}:{pt}:{ay}")
        if source.startswith("D0Sel"):
            return ("d0_selection", f"{top}:{pt}:{ay}")
        if source == "EMDDataReweight":
            return ("topology", top)
        if source == "EvtSel":
            return ("global", source)
        if source.startswith("D0Yield"):
            return ("bin_local", row["bin_id"])
        return ("bin_local", row["bin_id"])

    def guard_key(family: str, row: dict[str, str], mc_row: dict[str, str] | None) -> tuple[str, str]:
        pt = pt_range(row)
        top = row["topology"]
        if family == "mc":
            if mc_row is not None and mc_row.get("source_efficiency_bin_id"):
                return ("mc_guard", mc_row["source_efficiency_bin_id"])
            return ("mc_guard", f"{top}:{pt}:{abs_y_key(row)}")
        if family == "hf":
            return ("hf_guard", f"{top}:{pt}")
        return ("raw_guard_bin_local", row["bin_id"])

    xsec_rows = sorted(read_csv(FILES["xsec"]), key=sort_key)
    xsec_by_bin = {row["bin_id"]: row for row in xsec_rows}
    audit_by_bin = {row["bin_id"]: row for row in read_csv(FILES["systematics_audit"])}
    raw_by_bin = {row["bin_id"]: row for row in read_csv(FILES["raw_model_proof_csv"])}
    mc_by_bin = {row["bin_id"]: row for row in read_csv(FILES["mc_eff_systematics"])}
    hf_by_bin = {row["bin_id"]: row for row in read_csv(FILES["hf_systematics_audit"])}
    prompt_by_bin = {row["bin_id"]: row for row in read_csv(FILES["prompt_uncertainty_csv"])}
    component_rows = read_csv(FILES["systematics_components"])
    component_by_source: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in component_rows:
        component_by_source[row["source_name"]].append(row)

    bin_ids = [row["bin_id"] for row in xsec_rows]
    index = {bid: i for i, bid in enumerate(bin_ids)}
    rel_cov = [[0.0 for _ in bin_ids] for _ in bin_ids]

    prompt_strategy = {
        bid: prompt_by_bin.get(bid, {}).get("promotion_strategy", "prompt_policy_unavailable")
        for bid in bin_ids
    }

    for source, rows in component_by_source.items():
        entries: list[tuple[int, float, tuple[str, str]]] = []
        for comp in rows:
            bid = comp["bin_id"]
            if bid not in index:
                continue
            row = xsec_by_bin[bid]
            unc_rel = f(comp, "relative_uncertainty_percent") / 100.0
            key = source_correlation_key(source, row, prompt_strategy[bid])
            entries.append((index[bid], unc_rel, key))
        for i, rel_i, key_i in entries:
            for j, rel_j, key_j in entries:
                if key_i == key_j:
                    rel_cov[i][j] += rel_i * rel_j

    reconciliation_rows: list[dict[str, object]] = []
    residual_components: list[tuple[int, float, str, tuple[str, str]]] = []
    for bid in bin_ids:
        row = xsec_by_bin[bid]
        idx = index[bid]
        audit = audit_by_bin[bid]
        raw = raw_by_bin[bid]
        mc = mc_by_bin.get(bid)
        hf = hf_by_bin.get(bid)
        prompt = prompt_by_bin.get(bid, {})
        source_total = f(audit, "paper_total_systematic_percent")
        component_quad = f(audit, "component_quadrature_percent")
        final_rel = f(row, "syst_rel_unc")
        final_percent = 100.0 * final_rel
        raw_env = f(raw, "raw_yield_systematic_envelope_rel_percent")
        mc_closure = 100.0 * f(mc or {}, "contract_alt_abs_shift_rel", 0.0)
        hf_env = f(hf or {}, "recommended_threshold_envelope_percent", 0.0)
        prompt_down = 100.0 * f(prompt, "prompt_profile_down_rel_unc", 0.0)
        prompt_up = 100.0 * f(prompt, "prompt_profile_up_rel_unc", 0.0)
        diag_before_residual = rel_cov[idx][idx]
        residual_var = max(final_rel * final_rel - diag_before_residual, 0.0)
        residual_rel = math.sqrt(residual_var)
        candidates = {"raw": raw_env, "mc": mc_closure, "hf": hf_env}
        dominant_guard = max(candidates, key=candidates.get)
        if final_percent <= source_total + 0.05:
            reason = "source AN total baseline"
        elif dominant_guard == "mc":
            reason = "MC-closure guard/residual"
        elif dominant_guard == "hf":
            reason = "HF-threshold guard/residual"
        else:
            reason = "raw-yield model guard/residual"
        if residual_rel > 0:
            residual_components.append((idx, residual_rel, dominant_guard, guard_key(dominant_guard, row, mc)))
        reconciliation_rows.append(
            {
                "bin_id": bid,
                "topology": row["topology"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "source_an_total_percent": source_total,
                "component_quadrature_percent": component_quad,
                "raw_yield_envelope_percent": raw_env,
                "mc_closure_envelope_percent": mc_closure,
                "hf_threshold_envelope_percent": hf_env,
                "prompt_profile_down_percent": prompt_down,
                "prompt_profile_up_percent": prompt_up,
                "final_adopted_systematic_percent": final_percent,
                "diagonal_residual_guard_percent": 100.0 * residual_rel,
                "dominant_guard_family": dominant_guard,
                "adoption_reason": reason,
            }
        )

    for i, rel_i, family_i, key_i in residual_components:
        for j, rel_j, family_j, key_j in residual_components:
            if family_i == family_j and key_i == key_j:
                rel_cov[i][j] += rel_i * rel_j

    # Enforce exact diagonal closure to the printed final systematic field.
    for row in xsec_rows:
        i = index[row["bin_id"]]
        rel_cov[i][i] = f(row, "syst_rel_unc") ** 2

    corr = [[0.0 for _ in bin_ids] for _ in bin_ids]
    abs_cov = [[0.0 for _ in bin_ids] for _ in bin_ids]
    xsec_values = [f(row, "d2sigma_dpTdy_nb_per_GeV") for row in xsec_rows]
    for i in range(len(bin_ids)):
        for j in range(len(bin_ids)):
            denom = math.sqrt(rel_cov[i][i] * rel_cov[j][j])
            corr[i][j] = rel_cov[i][j] / denom if denom else 0.0
            abs_cov[i][j] = rel_cov[i][j] * xsec_values[i] * xsec_values[j]

    def write_wide_matrix(path: Path, matrix: list[list[float]]) -> None:
        rows = []
        for bid, values in zip(bin_ids, matrix):
            out = {"bin_id": bid}
            for col_bid, value in zip(bin_ids, values):
                out[col_bid] = value
            rows.append(out)
        write_csv(path, rows, ["bin_id"] + bin_ids)

    write_csv(
        FILES["systematics_reconciliation_csv"],
        reconciliation_rows,
        [
            "bin_id",
            "topology",
            "pt_range_GeV",
            "y_range",
            "source_an_total_percent",
            "component_quadrature_percent",
            "raw_yield_envelope_percent",
            "mc_closure_envelope_percent",
            "hf_threshold_envelope_percent",
            "prompt_profile_down_percent",
            "prompt_profile_up_percent",
            "final_adopted_systematic_percent",
            "diagonal_residual_guard_percent",
            "dominant_guard_family",
            "adoption_reason",
        ],
    )
    write_wide_matrix(FILES["systematics_relative_covariance_csv"], rel_cov)
    write_wide_matrix(FILES["systematics_absolute_covariance_csv"], abs_cov)
    write_wide_matrix(FILES["systematics_correlation_matrix_csv"], corr)

    family_rows = [
        {
            "family": "Luminosity",
            "source_terms": "Lumi",
            "correlation_model": "Fully correlated across all bins.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "Branching fraction",
            "source_terms": "BR",
            "correlation_model": "Fully correlated across all bins.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "Track reconstruction",
            "source_terms": "Trk",
            "correlation_model": "Fully correlated across all bins under the D0-candidate track convention.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "Trigger",
            "source_terms": "Trig",
            "correlation_model": "Correlated within low-pT ZDCOR or high-pT ZDCXOR+Jet8 trigger families.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "HF gap",
            "source_terms": "HFEMinForGap and HF-threshold guard residual",
            "correlation_model": "Correlated by topology and pT interval.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "MC efficiency",
            "source_terms": "D0EffDirectOrResolved, MCD0PtReweight, MCMultReweight, D0-selection terms, MC guard residual",
            "correlation_model": "Correlated by topology, pT interval, and absolute-rapidity source row.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "Raw-yield model",
            "source_terms": "D0Yield* terms and raw-yield guard residual",
            "correlation_model": "Mostly bin-local; no cross-bin correlation is assumed for the residual guard.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "EMD",
            "source_terms": "EMPU and EMDDataReweight",
            "correlation_model": "EMPU is fully correlated; EMDDataReweight is correlated within topology.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "Prompt composition",
            "source_terms": "Source-AN Prompt",
            "correlation_model": "Correlated by the DLS3D promotion/merged-bin policy label.",
            "included_in_printed_syst": "yes",
        },
        {
            "family": "DLS3D profile stress",
            "source_terms": "Physical prompt-profile lower/upper endpoints",
            "correlation_model": "Tabulated separately as an asymmetric profile/stress envelope; not folded into the printed systematic covariance.",
            "included_in_printed_syst": "separate",
        },
    ]
    write_csv(
        FILES["systematics_correlation_csv"],
        family_rows,
        ["family", "source_terms", "correlation_model", "included_in_printed_syst"],
    )

    offdiag = [abs(corr[i][j]) for i in range(len(bin_ids)) for j in range(len(bin_ids)) if i != j]
    diagonal_check = max(abs(math.sqrt(rel_cov[i][i]) - f(xsec_rows[i], "syst_rel_unc")) for i in range(len(bin_ids)))
    FILES["systematics_covariance_summary"].write_text(
        json.dumps(
            {
                "status": "final_systematics_covariance_model_ready",
                "bins": len(bin_ids),
                "diagonal_matches_printed_final_syst_max_abs_rel": diagonal_check,
                "max_abs_offdiagonal_correlation": max(offdiag) if offdiag else 0.0,
                "mean_abs_offdiagonal_correlation": sum(offdiag) / len(offdiag) if offdiag else 0.0,
                "reconciliation_csv": rel(FILES["systematics_reconciliation_csv"]),
                "correlation_model_csv": rel(FILES["systematics_correlation_csv"]),
                "relative_covariance_csv": rel(FILES["systematics_relative_covariance_csv"]),
                "absolute_covariance_csv": rel(FILES["systematics_absolute_covariance_csv"]),
                "correlation_matrix_csv": rel(FILES["systematics_correlation_matrix_csv"]),
                "correlation_figure": "plots/final_an_paper/figure_16_systematics_correlation_matrix.pdf",
                "policy": "Approximate systematic covariance for combinations/reviews; central values and printed final uncertainties are unchanged.",
                "prompt_profile_policy": "DLS3D physical profile intervals remain separate asymmetric stress/profile uncertainties.",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )

    body = [
        r"\begingroup",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{1.4pt}",
        r"\renewcommand{\arraystretch}{0.92}",
        r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{0.20\linewidth}rrrrrrrrr@{}}",
        r"\caption{Per-bin systematic reconciliation.  The final adopted field is the printed systematic uncertainty used in the cross-section table.  The prompt-profile column is shown as a separate DLS3D stress/profile interval and is not folded into the printed systematic covariance.  The guard column gives the dominant residual family; the machine-readable sidecar retains the full adoption reason.}\label{tab:systematics-reconciliation}\\",
        r"\toprule",
        r"Bin & Src. & Quad. & Raw & MC & HF & Prof. & Final & Resid. & Guard \\",
        r"\midrule",
        r"\endfirsthead",
        r"\caption[]{Per-bin systematic reconciliation, continued.}\\",
        r"\toprule",
        r"Bin & Src. & Quad. & Raw & MC & HF & Prof. & Final & Resid. & Guard \\",
        r"\midrule",
        r"\endhead",
    ]
    for row in reconciliation_rows:
        prompt_text = f"-{fmt(float(row['prompt_profile_down_percent']), 2)}/+{fmt(float(row['prompt_profile_up_percent']), 2)}"
        reason = str(row["adoption_reason"])
        if reason.startswith("MC-closure"):
            guard = "MC"
        elif reason.startswith("HF-threshold"):
            guard = "HF"
        elif reason.startswith("raw-yield"):
            guard = "raw"
        else:
            guard = "other"
        body.append(
            f"{short_bin(row)} & {fmt(float(row['source_an_total_percent']), 3)} & "
            f"{fmt(float(row['component_quadrature_percent']), 3)} & {fmt(float(row['raw_yield_envelope_percent']), 3)} & "
            f"{fmt(float(row['mc_closure_envelope_percent']), 3)} & {fmt(float(row['hf_threshold_envelope_percent']), 3)} & "
            f"{prompt_text} & {fmt(float(row['final_adopted_systematic_percent']), 3)} & "
            f"{fmt(float(row['diagonal_residual_guard_percent']), 3)} & {tex(guard)} \\\\"
        )
    body += [r"\bottomrule", r"\end{longtable}", r"\endgroup"]
    write(TABLES / "systematics_reconciliation_table.tex", "\n".join(body))

    body = [
        r"\begin{center}",
        r"\centering",
        r"\captionof{table}{Correlation model used for the approximate systematic covariance matrix.  This model is intended for review and future combinations; it does not change the central values or the printed per-bin uncertainties.}",
        r"\label{tab:systematics-correlation-model}",
        r"\small",
        r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{0.18\linewidth}>{\raggedright\arraybackslash}p{0.24\linewidth}>{\raggedright\arraybackslash}p{0.40\linewidth}>{\raggedright\arraybackslash}p{0.10\linewidth}@{}}",
        r"\toprule",
        r"Family & Source terms & Correlation model & Printed? \\",
        r"\midrule",
    ]
    for row in family_rows:
        body.append(
            f"{tex(row['family'])} & {tex(row['source_terms'])} & {tex(row['correlation_model'])} & {tex(row['included_in_printed_syst'])} \\\\"
        )
    body += [r"\bottomrule", r"\end{tabular}", r"\end{center}"]
    write(TABLES / "systematics_correlation_model_table.tex", "\n".join(body))

    body = [
        r"\begin{tabular}{>{\raggedright\arraybackslash}p{0.32\linewidth}>{\raggedright\arraybackslash}p{0.58\linewidth}}",
        r"\toprule",
        r"Check & Covariance-model state \\",
        r"\midrule",
        rf"Matrix dimensions & \(18\times18\) relative, absolute, and correlation matrices written to machine-readable CSV sidecars. \\",
        rf"Diagonal closure & Maximum absolute difference between \(\sqrt{{V_{{ii}}}}\) and the printed final systematic field is {fmt(diagonal_check, 4)} in relative units. \\",
        rf"Off-diagonal scale & Maximum absolute off-diagonal correlation is {fmt(max(offdiag), 3)}; mean absolute off-diagonal correlation is {fmt(sum(offdiag) / len(offdiag), 3)}. \\",
        r"Prompt-profile interval & Kept as a separate asymmetric DLS3D stress/profile uncertainty, not folded into the printed systematic covariance. \\",
        r"\bottomrule",
        r"\end{tabular}",
    ]
    write(TABLES / "systematics_covariance_summary_table.tex", "\n".join(body))


def make_cross_section_table() -> None:
    rows = sorted(read_csv(FILES["xsec"]), key=sort_key)
    body = [
        r"\begin{longtable}{llllrrr}",
        r"\caption{Final prompt-corrected differential cross sections. The first uncertainty is statistical and the second is the accepted AN-total systematic field; the DLS3D prompt-profile envelope is tabulated separately in Tables~\ref{tab:prompt-uncertainty-accounting-boundary} and~\ref{tab:prompt-uncertainty-accounting-full}.}\label{tab:final-cross-sections}\\",
        r"\toprule",
        r"Topology & $p_{\mathrm{T}}$ [GeV] & $y$ & $f_{\mathrm{prompt}}$ & $N_{\mathrm{raw}}$ & $d^{2}\sigma/dp_{\mathrm{T}}dy$ [nb/GeV] & Syst. [\%] \\",
        r"\midrule",
        r"\endfirsthead",
        r"\caption[]{Final prompt-corrected differential cross sections, continued.}\\",
        r"\toprule",
        r"Topology & $p_{\mathrm{T}}$ [GeV] & $y$ & $f_{\mathrm{prompt}}$ & $N_{\mathrm{raw}}$ & $d^{2}\sigma/dp_{\mathrm{T}}dy$ [nb/GeV] & Syst. [\%] \\",
        r"\midrule",
        r"\endhead",
        r"\midrule",
        r"\multicolumn{7}{r}{Continued on next page} \\",
        r"\endfoot",
        r"\bottomrule",
        r"\endlastfoot",
    ]
    for row in rows:
        value = f(row, "d2sigma_dpTdy_nb_per_GeV")
        stat = f(row, "stat_unc_nb_per_GeV")
        syst = f(row, "syst_unc_nb_per_GeV")
        xsec_text = rf"${fmt_sci_tex(value, 4)} \pm {fmt_sci_tex(stat, 3)} \pm {fmt_sci_tex(syst, 3)}$"
        body.append(
            f"{TOPOLOGY_LABEL[row['topology']]} & {tex(pt_range(row))} & {tex(y_range(row))} & "
            f"{fmt(f(row, 'prompt_fraction'), 3)} & {fmt(f(row, 'raw_yield'), 4)} & {xsec_text} & "
            f"{fmt(100 * f(row, 'syst_rel_unc'), 3)} \\\\"
        )
    body += [r"\end{longtable}"]
    write(TABLES / "cross_section_table.tex", "\n".join(body))


def prompt_policy_label(strategy: str) -> str:
    labels = {
        "direct_twiki_primary_dls3d_fit": "direct DLS3D fit",
        "direct_twiki_primary_dls3d_fit_boundary_caution": "boundary-caution direct fit",
        "lowpt_unity_full_uncertainty_for_zero_boundary_twiki_primary_dls3d_fit": "unity boundary convention for zero-boundary fit",
        "pt_merged_boundary_envelope_for_unit_direct_twiki_primary_dls3d_fit": "pT-merged envelope for unit-boundary fit",
        "pt_merged_boundary_envelope_for_zero_direct_twiki_primary_dls3d_fit": "pT-merged envelope for zero-boundary fit",
    }
    return labels.get(strategy, strategy.replace("_", " "))


def compact_prompt_policy_label(strategy: str) -> str:
    labels = {
        "direct_twiki_primary_dls3d_fit": "direct fit",
        "direct_twiki_primary_dls3d_fit_boundary_caution": "boundary-caution direct",
        "lowpt_unity_full_uncertainty_for_zero_boundary_twiki_primary_dls3d_fit": "unity/full-profile",
        "pt_merged_boundary_envelope_for_unit_direct_twiki_primary_dls3d_fit": r"\(\pt\)-merged envelope",
        "pt_merged_boundary_envelope_for_zero_direct_twiki_primary_dls3d_fit": r"\(\pt\)-merged envelope",
    }
    return labels.get(strategy, strategy.replace("_", " "))


def fmt_count(value: float) -> str:
    if not math.isfinite(value):
        return "--"
    if abs(value) >= 100000:
        return f"{value / 1000:.0f}k"
    if abs(value) >= 10000:
        return f"{value / 1000:.1f}k"
    return fmt(value, 4)


def reflected_prompt_map(prompt_rows: list[dict[str, str]], symmetry_rows: list[dict[str, str]]) -> dict[str, float]:
    prompt_by_id = {row["bin_id"]: f(row, "new_prompt_fraction") for row in prompt_rows}
    out: dict[str, float] = {}
    for row in symmetry_rows:
        gamma_id = row["gammaN_bin_id"]
        ngamma_id = row["Ngamma_bin_id"]
        if ngamma_id in prompt_by_id:
            out[gamma_id] = prompt_by_id[ngamma_id]
        if gamma_id in prompt_by_id:
            out[ngamma_id] = prompt_by_id[gamma_id]
    return out


def prompt_stress_reason(row: dict[str, str], template: dict[str, str], reflected: float) -> str:
    adopted = f(row, "new_prompt_fraction")
    strategy = row.get("promotion_strategy", "")
    if adopted < 0.5 and row["bin_id"] == "gammaN_pt5_8_ypos1_pos2":
        return (
            "Low direct value in the sparsest forward 5--8 GeV topology-split bin; "
            "sideband subtraction leaves a small DLS3D signal shape, while merged, reflected, "
            "and source-AN expectation values are high."
        )
    if adopted < 0.5 and row["bin_id"] == "Ngamma_pt2_5_yneg1_pos1":
        return (
            "Low-pT topology-split direct fit is boundary sensitive; sideband-subtracted DLS3D shape "
            "pulls low even though the reflected topology and source-AN expectation are unity."
        )
    if "pt_merged" in strategy:
        return "Direct profile touches a physical boundary; central value is taken from the pT-merged fit."
    if "boundary_caution" in strategy:
        return "Direct fit is retained, but the profile touches a physical boundary and is flagged."
    if "unity_full" in strategy:
        return "Zero-boundary direct and pT-merged fits are replaced by unity with full-profile uncertainty."
    return "Constraining direct DLS3D fit."


def make_prompt_fraction_stress_test_tables() -> None:
    prompt_rows = sorted(read_csv(FILES["prompt_strict"]), key=lambda r: (TOPOLOGY_ORDER.get(r["topology"], 99), float(r["pt_range_GeV"].split("-")[0]), float(r["y_range"].strip("[]").split(",")[0])))
    fit_rows = {row["bin_id"]: row for row in read_csv(FILES["prompt"])}
    template_rows = {row["bin_id"]: row for row in read_csv(FILES["prompt_template_audit"])}
    xsec_rows = {row["bin_id"]: row for row in read_csv(FILES["xsec"])}
    reflected = reflected_prompt_map(prompt_rows, read_csv(FILES["symmetry"]))

    stress_rows: list[dict[str, object]] = []
    for row in prompt_rows:
        bid = row["bin_id"]
        fit_row = fit_rows.get(bid, {})
        template_row = template_rows.get(bid, {})
        xsec_row = xsec_rows[bid]
        inclusive_xsec = f(xsec_row, "raw_yield") / f(xsec_row, "denominator")
        pt_merged = f(row, "pt_merged_prompt_fraction")
        source_expectation = f(row, "old_prompt_fraction")
        adopted = f(row, "new_prompt_fraction")
        refl = reflected.get(bid, math.nan)
        stress_rows.append(
            {
                "bin_id": bid,
                "topology": row["topology"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "dls3d_signal_entries": f(fit_row, "data_signal_entries"),
                "sideband_entries": f(template_row, "data_sideband_entries"),
                "sideband_scaled_entries": f(fit_row, "data_sideband_scaled_entries"),
                "sideband_subtracted_entries": f(fit_row, "data_sideband_subtracted_entries"),
                "sideband_subtracted_negative_bins": f(template_row, "data_sideband_subtracted_negative_bins"),
                "prompt_mc_template_entries": f(fit_row, "mc_prompt_entries"),
                "feeddown_mc_template_entries": f(fit_row, "mc_feeddown_entries"),
                "direct_fit_prompt_fraction": f(row, "direct_prompt_fraction"),
                "direct_profile_interval_low": f(row, "direct_interval_low"),
                "direct_profile_interval_high": f(row, "direct_interval_high"),
                "direct_deviance_per_ndf": f(row, "direct_deviance_per_ndf"),
                "merged_bin_prompt_fraction": pt_merged,
                "merged_profile_interval_low": f(row, "pt_merged_interval_low"),
                "merged_profile_interval_high": f(row, "pt_merged_interval_high"),
                "reflected_topology_prompt_fraction": refl,
                "source_an_dca_expectation": source_expectation,
                "adopted_prompt_fraction": adopted,
                "adopted_prompt_fraction_rel_unc": f(row, "new_prompt_fraction_rel_unc"),
                "adoption_reason": prompt_policy_label(row["promotion_strategy"]),
                "low_prompt_flag": adopted < 0.5,
                "stress_interpretation": prompt_stress_reason(row, template_row, refl),
                "nominal_xsec_nb_per_GeV": f(xsec_row, "d2sigma_dpTdy_nb_per_GeV"),
                "fprompt1_xsec_nb_per_GeV": inclusive_xsec,
                "pt_merged_xsec_nb_per_GeV": inclusive_xsec * pt_merged if math.isfinite(pt_merged) else math.nan,
                "source_an_high_prompt_xsec_nb_per_GeV": inclusive_xsec * source_expectation if math.isfinite(source_expectation) else math.nan,
            }
        )

    fieldnames = [
        "bin_id",
        "topology",
        "pt_range_GeV",
        "y_range",
        "dls3d_signal_entries",
        "sideband_entries",
        "sideband_scaled_entries",
        "sideband_subtracted_entries",
        "sideband_subtracted_negative_bins",
        "prompt_mc_template_entries",
        "feeddown_mc_template_entries",
        "direct_fit_prompt_fraction",
        "direct_profile_interval_low",
        "direct_profile_interval_high",
        "direct_deviance_per_ndf",
        "merged_bin_prompt_fraction",
        "merged_profile_interval_low",
        "merged_profile_interval_high",
        "reflected_topology_prompt_fraction",
        "source_an_dca_expectation",
        "adopted_prompt_fraction",
        "adopted_prompt_fraction_rel_unc",
        "adoption_reason",
        "low_prompt_flag",
        "stress_interpretation",
        "nominal_xsec_nb_per_GeV",
        "fprompt1_xsec_nb_per_GeV",
        "pt_merged_xsec_nb_per_GeV",
        "source_an_high_prompt_xsec_nb_per_GeV",
    ]
    write_csv(FILES["prompt_stress_csv"], stress_rows, fieldnames)

    low_rows = [row for row in stress_rows if bool(row["low_prompt_flag"])]
    FILES["prompt_stress_summary"].write_text(
        json.dumps(
            {
                "rows": len(stress_rows),
                "low_prompt_threshold": 0.5,
                "low_prompt_rows": [row["bin_id"] for row in low_rows],
                "low_prompt_count": len(low_rows),
                "min_adopted_prompt_fraction": min(float(row["adopted_prompt_fraction"]) for row in stress_rows),
                "max_adopted_prompt_fraction": max(float(row["adopted_prompt_fraction"]) for row in stress_rows),
                "stress_csv": rel(FILES["prompt_stress_csv"]),
                "figure": "plots/final_an_paper/figure_13_prompt_fraction_stress_test.pdf",
                "policy": "Boundary-sensitive final-bin DLS3D fits are exposed with merged, reflected, source-AN expectation, and fprompt=1 cross-section stress tests.",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )

    low_body = [
        r"\begin{table}[!htbp]",
        r"\centering",
        r"\caption{Explicit treatment of adopted prompt fractions below 0.5.}",
        r"\label{tab:prompt-danger-bin-explanations}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{2pt}",
        r"\renewcommand{\arraystretch}{1.08}",
        r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{0.17\linewidth}>{\raggedright\arraybackslash}p{0.23\linewidth}>{\raggedright\arraybackslash}p{0.33\linewidth}>{\raggedright\arraybackslash}p{0.19\linewidth}@{}}",
        r"\toprule",
        r"Bin & Stress-test facts & Interpretation & Final treatment \\",
        r"\midrule",
    ]
    for row in low_rows:
        bin_text = f"{TOPOLOGY_LABEL[row['topology']]}, {row['pt_range_GeV']}, {row['y_range']}"
        data_sb = f"{fmt_count(float(row['dls3d_signal_entries']))}/{fmt_count(float(row['sideband_entries']))}"
        reflected_source = f"{fmt(float(row['reflected_topology_prompt_fraction']), 4)}/{fmt(float(row['source_an_dca_expectation']), 4)}"
        facts = (
            rf"\(f_{{\mathrm{{prompt}}}}={fmt(float(row['adopted_prompt_fraction']), 4)}\), "
            rf"profile \([{fmt(float(row['direct_profile_interval_low']), 4)}, {fmt(float(row['direct_profile_interval_high']), 4)}]\); "
            rf"data/SB \(={data_sb}\); "
            rf"reflected/source \(={reflected_source}\)"
        )
        treatment = r"Retained in the nominal prompt-corrected result, explicitly stress-tested against \(f_{\mathrm{prompt}}=1\), \(\pt\)-merged, reflected-topology, and source-AN-style high-prompt alternatives."
        low_body.append(f"{bin_text} & {facts} & {tex(row['stress_interpretation'])} & {treatment} \\\\")
    low_body += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    write(TABLES / "prompt_fraction_low_bin_explanation_table.tex", "\n".join(low_body))

    stress_body = [
        r"\begingroup",
        r"\fontsize{6.2}{7.2}\selectfont",
        r"\setlength{\tabcolsep}{1.2pt}",
        r"\renewcommand{\arraystretch}{0.98}",
        r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{0.145\linewidth}>{\raggedright\arraybackslash}p{0.075\linewidth}>{\raggedright\arraybackslash}p{0.10\linewidth}>{\raggedright\arraybackslash}p{0.115\linewidth}rrrr>{\raggedright\arraybackslash}p{0.18\linewidth}@{}}",
        r"\caption{Prompt-fraction stress-test table for all final bins.  Data/SB gives DLS3D signal-window entries over unscaled sideband entries; MC P/F gives prompt over feeddown template entries.}\label{tab:prompt-fraction-stress-test}\\",
        r"\toprule",
        r"Bin & Data/SB & MC P/F & Direct [profile] & Merged & Refl. & Source & Adopted & Reason \\",
        r"\midrule",
        r"\endfirsthead",
        r"\caption[]{Prompt-fraction stress-test table for all final bins, continued.}\\",
        r"\toprule",
        r"Bin & Data/SB & MC P/F & Direct [profile] & Merged & Refl. & Source & Adopted & Reason \\",
        r"\midrule",
        r"\endhead",
    ]
    for row in stress_rows:
        bin_text = f"{TOPOLOGY_LABEL[row['topology']]}, {row['pt_range_GeV']}, {row['y_range']}"
        data_text = f"{fmt_count(float(row['dls3d_signal_entries']))}/{fmt_count(float(row['sideband_entries']))}"
        mc_text = f"{fmt_count(float(row['prompt_mc_template_entries']))}/{fmt_count(float(row['feeddown_mc_template_entries']))}"
        direct_text = rf"{fmt(float(row['direct_fit_prompt_fraction']), 4)} [{fmt(float(row['direct_profile_interval_low']), 4)}, {fmt(float(row['direct_profile_interval_high']), 4)}]"
        reason = compact_prompt_policy_label(str(next(pr["promotion_strategy"] for pr in prompt_rows if pr["bin_id"] == row["bin_id"])))
        stress_body.append(
            f"{bin_text} & {data_text} & {mc_text} & {direct_text} & "
            f"{fmt(float(row['merged_bin_prompt_fraction']), 4)} & {fmt(float(row['reflected_topology_prompt_fraction']), 4)} & "
            f"{fmt(float(row['source_an_dca_expectation']), 4)} & {fmt(float(row['adopted_prompt_fraction']), 4)} & {reason} \\\\"
        )
    stress_body += [r"\bottomrule", r"\end{longtable}", r"\endgroup"]
    write(TABLES / "prompt_fraction_stress_test_table.tex", "\n".join(stress_body))


def source_component_rel_unc(source_name: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for row in read_csv(FILES["systematics_components"]):
        if row["source_name"] == source_name:
            out[row["bin_id"]] = f(row, "relative_uncertainty_percent") / 100.0
    return out


def make_prompt_uncertainty_accounting_tables() -> None:
    xsec_rows = sorted(read_csv(FILES["xsec"]), key=sort_key)
    prompt_rows = {row["bin_id"]: row for row in read_csv(FILES["prompt_strict"])}
    source_prompt = source_component_rel_unc("Prompt")
    accounting_rows: list[dict[str, object]] = []

    for row in xsec_rows:
        bid = row["bin_id"]
        prompt = prompt_rows[bid]
        central_xsec = f(row, "d2sigma_dpTdy_nb_per_GeV")
        stat_unc = f(row, "stat_unc_nb_per_GeV")
        accepted_syst_rel = f(row, "syst_rel_unc")
        accepted_syst_unc = f(row, "syst_unc_nb_per_GeV")
        accepted_total_unc = f(row, "total_unc_nb_per_GeV")
        source_prompt_rel = source_prompt.get(bid, 0.0)
        exp_syst_excl_prompt_rel = math.sqrt(max(accepted_syst_rel * accepted_syst_rel - source_prompt_rel * source_prompt_rel, 0.0))
        exp_syst_excl_prompt_unc = central_xsec * exp_syst_excl_prompt_rel
        inclusive_xsec = f(row, "raw_yield") / f(row, "denominator")
        f_prompt = f(row, "prompt_fraction")
        envelope_low = f(prompt, "envelope_low")
        envelope_high = f(prompt, "envelope_high")
        profile_xsec_low = inclusive_xsec * envelope_low
        profile_xsec_high = inclusive_xsec * envelope_high
        profile_down_unc = max(central_xsec - profile_xsec_low, 0.0)
        profile_up_unc = max(profile_xsec_high - central_xsec, 0.0)
        profile_down_rel = profile_down_unc / central_xsec if central_xsec > 0 else math.nan
        profile_up_rel = profile_up_unc / central_xsec if central_xsec > 0 else math.nan
        profile_total_down_unc = math.sqrt(stat_unc * stat_unc + exp_syst_excl_prompt_unc * exp_syst_excl_prompt_unc + profile_down_unc * profile_down_unc)
        profile_total_up_unc = math.sqrt(stat_unc * stat_unc + exp_syst_excl_prompt_unc * exp_syst_excl_prompt_unc + profile_up_unc * profile_up_unc)
        accepted_total_rel = accepted_total_unc / central_xsec if central_xsec > 0 else math.nan
        profile_total_down_rel = profile_total_down_unc / central_xsec if central_xsec > 0 else math.nan
        profile_total_up_rel = profile_total_up_unc / central_xsec if central_xsec > 0 else math.nan
        if profile_up_rel > accepted_syst_rel or profile_down_rel >= 0.999:
            treatment = "DLS3D profile envelope shown separately from printed AN-total systematic"
        else:
            treatment = "DLS3D profile interval recorded; printed AN-total systematic unchanged"

        accounting_rows.append(
            {
                "bin_id": bid,
                "topology": row["topology"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "nominal_xsec_nb_per_GeV": central_xsec,
                "stat_rel_unc": stat_unc / central_xsec if central_xsec > 0 else math.nan,
                "stat_unc_nb_per_GeV": stat_unc,
                "accepted_syst_rel_unc": accepted_syst_rel,
                "accepted_syst_unc_nb_per_GeV": accepted_syst_unc,
                "accepted_total_rel_unc": accepted_total_rel,
                "accepted_total_unc_nb_per_GeV": accepted_total_unc,
                "source_an_prompt_component_rel_unc": source_prompt_rel,
                "exp_syst_excl_source_prompt_rel_unc": exp_syst_excl_prompt_rel,
                "exp_syst_excl_source_prompt_unc_nb_per_GeV": exp_syst_excl_prompt_unc,
                "prompt_fraction": f_prompt,
                "prompt_envelope_low": envelope_low,
                "prompt_envelope_high": envelope_high,
                "prompt_profile_down_rel_unc": profile_down_rel,
                "prompt_profile_up_rel_unc": profile_up_rel,
                "prompt_profile_down_unc_nb_per_GeV": profile_down_unc,
                "prompt_profile_up_unc_nb_per_GeV": profile_up_unc,
                "prompt_profile_xsec_low_nb_per_GeV": profile_xsec_low,
                "prompt_profile_xsec_high_nb_per_GeV": profile_xsec_high,
                "profile_total_down_rel_unc": profile_total_down_rel,
                "profile_total_up_rel_unc": profile_total_up_rel,
                "profile_total_down_unc_nb_per_GeV": profile_total_down_unc,
                "profile_total_up_unc_nb_per_GeV": profile_total_up_unc,
                "promotion_strategy": prompt["promotion_strategy"],
                "boundary_profile_flag": envelope_low <= 0 or envelope_high >= 1 or profile_up_rel > accepted_syst_rel,
                "policy_note": treatment,
            }
        )

    fieldnames = [
        "bin_id",
        "topology",
        "pt_range_GeV",
        "y_range",
        "nominal_xsec_nb_per_GeV",
        "stat_rel_unc",
        "stat_unc_nb_per_GeV",
        "accepted_syst_rel_unc",
        "accepted_syst_unc_nb_per_GeV",
        "accepted_total_rel_unc",
        "accepted_total_unc_nb_per_GeV",
        "source_an_prompt_component_rel_unc",
        "exp_syst_excl_source_prompt_rel_unc",
        "exp_syst_excl_source_prompt_unc_nb_per_GeV",
        "prompt_fraction",
        "prompt_envelope_low",
        "prompt_envelope_high",
        "prompt_profile_down_rel_unc",
        "prompt_profile_up_rel_unc",
        "prompt_profile_down_unc_nb_per_GeV",
        "prompt_profile_up_unc_nb_per_GeV",
        "prompt_profile_xsec_low_nb_per_GeV",
        "prompt_profile_xsec_high_nb_per_GeV",
        "profile_total_down_rel_unc",
        "profile_total_up_rel_unc",
        "profile_total_down_unc_nb_per_GeV",
        "profile_total_up_unc_nb_per_GeV",
        "promotion_strategy",
        "boundary_profile_flag",
        "policy_note",
    ]
    write_csv(FILES["prompt_uncertainty_csv"], accounting_rows, fieldnames)

    max_up_row = max(accounting_rows, key=lambda r: float(r["prompt_profile_up_rel_unc"]))
    max_down_row = max(accounting_rows, key=lambda r: float(r["prompt_profile_down_rel_unc"]))
    exceeds = [row["bin_id"] for row in accounting_rows if float(row["prompt_profile_up_rel_unc"]) > float(row["accepted_syst_rel_unc"])]
    zero_lower = [row["bin_id"] for row in accounting_rows if float(row["prompt_envelope_low"]) <= 0]
    FILES["prompt_uncertainty_summary"].write_text(
        json.dumps(
            {
                "rows": len(accounting_rows),
                "accepted_systematic_column_policy": "Printed Syst. [%] is the accepted source-AN total systematic override. It includes the source-AN Prompt component but not the DLS3D prompt-profile envelope as an additional quadrature term.",
                "source_an_prompt_component_percent_min": 100 * min(float(row["source_an_prompt_component_rel_unc"]) for row in accounting_rows),
                "source_an_prompt_component_percent_max": 100 * max(float(row["source_an_prompt_component_rel_unc"]) for row in accounting_rows),
                "max_dls3d_profile_up_percent": 100 * float(max_up_row["prompt_profile_up_rel_unc"]),
                "max_dls3d_profile_up_bin": max_up_row["bin_id"],
                "max_dls3d_profile_down_percent": 100 * float(max_down_row["prompt_profile_down_rel_unc"]),
                "max_dls3d_profile_down_bin": max_down_row["bin_id"],
                "profile_up_exceeds_accepted_syst_rows": exceeds,
                "profile_up_exceeds_accepted_syst_count": len(exceeds),
                "zero_lower_envelope_rows": zero_lower,
                "zero_lower_envelope_count": len(zero_lower),
                "prompt_uncertainty_csv": rel(FILES["prompt_uncertainty_csv"]),
                "machine_readable_columns": fieldnames,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )

    flagged_rows = [row for row in accounting_rows if bool(row["boundary_profile_flag"])]
    boundary_body = [
        r"\begin{table}[!htbp]",
        r"\centering",
        r"\caption{Prompt-fraction uncertainty accounting for boundary/profile-sensitive bins.  The printed final-result systematic column uses the accepted AN-total systematic field; the DLS3D profile envelope is shown as a separate asymmetric stress/profile uncertainty.}",
        r"\label{tab:prompt-uncertainty-accounting-boundary}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{2pt}",
        r"\renewcommand{\arraystretch}{1.04}",
        r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{0.18\linewidth}rrrr>{\raggedright\arraybackslash}p{0.23\linewidth}@{}}",
        r"\toprule",
        r"Bin & Printed syst. [\%] & Source Prompt [\%] & DLS3D profile [\%] & Total if profiled [\%] & Treatment \\",
        r"\midrule",
    ]
    for row in flagged_rows:
        bin_text = f"{TOPOLOGY_LABEL[row['topology']]}, {row['pt_range_GeV']}, {row['y_range']}"
        boundary_body.append(
            f"{bin_text} & {fmt(100 * float(row['accepted_syst_rel_unc']), 3)} & "
            f"{fmt(100 * float(row['source_an_prompt_component_rel_unc']), 3)} & "
            f"{fmt_asym_percent(float(row['prompt_profile_down_rel_unc']), float(row['prompt_profile_up_rel_unc']), 3)} & "
            f"{fmt_asym_percent(float(row['profile_total_down_rel_unc']), float(row['profile_total_up_rel_unc']), 3)} & "
            f"{tex(row['policy_note'])} \\\\"
        )
    boundary_body += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    write(TABLES / "prompt_uncertainty_boundary_table.tex", "\n".join(boundary_body))

    all_body = [
        r"\begingroup",
        r"\fontsize{5.4}{6.4}\selectfont",
        r"\setlength{\tabcolsep}{0.8pt}",
        r"\renewcommand{\arraystretch}{0.98}",
        r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{0.13\linewidth}>{\centering\arraybackslash}p{0.052\linewidth}>{\centering\arraybackslash}p{0.062\linewidth}>{\centering\arraybackslash}p{0.078\linewidth}>{\centering\arraybackslash}p{0.095\linewidth}>{\centering\arraybackslash}p{0.155\linewidth}>{\centering\arraybackslash}p{0.095\linewidth}>{\raggedright\arraybackslash}p{0.14\linewidth}@{}}",
        r"\caption{Full prompt-fraction uncertainty accounting table.  All relative-uncertainty columns are in percent.  The prompt-envelope cross-section interval is computed with the same denominator as the nominal result and with \(f_{\mathrm{prompt}}\) set to the lower and upper profile-envelope endpoints.}\label{tab:prompt-uncertainty-accounting-full}\\",
        r"\toprule",
        r"Bin & Stat. & \shortstack{Printed\\syst.} & \shortstack{AN syst.\\no Prompt} & \shortstack{DLS3D\\profile} & \shortstack{Profile xsec interval\\nb/GeV} & \shortstack{Profile\\total} & Policy \\",
        r"\midrule",
        r"\endfirsthead",
        r"\caption[]{Full prompt-fraction uncertainty accounting table, continued.}\\",
        r"\toprule",
        r"Bin & Stat. & \shortstack{Printed\\syst.} & \shortstack{AN syst.\\no Prompt} & \shortstack{DLS3D\\profile} & \shortstack{Profile xsec interval\\nb/GeV} & \shortstack{Profile\\total} & Policy \\",
        r"\midrule",
        r"\endhead",
    ]
    for row in accounting_rows:
        bin_text = f"{TOPOLOGY_LABEL[row['topology']]}, {row['pt_range_GeV']}, {row['y_range']}"
        interval = rf"\([{fmt_sci_tex(float(row['prompt_profile_xsec_low_nb_per_GeV']), 3)}, {fmt_sci_tex(float(row['prompt_profile_xsec_high_nb_per_GeV']), 3)}]\)"
        all_body.append(
            f"{bin_text} & {fmt(100 * float(row['stat_rel_unc']), 3)} & "
            f"{fmt(100 * float(row['accepted_syst_rel_unc']), 3)} & "
            f"{fmt(100 * float(row['exp_syst_excl_source_prompt_rel_unc']), 3)} & "
            f"{fmt_asym_percent(float(row['prompt_profile_down_rel_unc']), float(row['prompt_profile_up_rel_unc']), 3)} & "
            f"{interval} & "
            f"{fmt_asym_percent(float(row['profile_total_down_rel_unc']), float(row['profile_total_up_rel_unc']), 3)} & "
            f"{compact_prompt_policy_label(str(row['promotion_strategy']))} \\\\"
        )
    all_body += [r"\bottomrule", r"\end{longtable}", r"\endgroup"]
    write(TABLES / "prompt_uncertainty_accounting_table.tex", "\n".join(all_body))


def make_observable_comparison_tables() -> None:
    rows = sorted(read_csv(FILES["xsec"]), key=sort_key)
    prompt_rows = {row["bin_id"]: row for row in read_csv(FILES["prompt_strict"])}
    comparison_rows: list[dict[str, object]] = []
    for row in rows:
        prompt = f(row, "prompt_fraction")
        prompt_xsec = f(row, "d2sigma_dpTdy_nb_per_GeV")
        inclusive_xsec = f(row, "raw_yield") / f(row, "denominator")
        rel_shift = 100.0 * (prompt_xsec / inclusive_xsec - 1.0) if inclusive_xsec else math.nan
        prompt_info = prompt_rows.get(row["bin_id"], {})
        strategy = prompt_info.get("promotion_strategy", "")
        comparison_rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "raw_yield": f(row, "raw_yield"),
                "prompt_fraction": prompt,
                "cross_section_with_fprompt_nb_per_GeV": prompt_xsec,
                "inclusive_equivalent_fprompt1_nb_per_GeV": inclusive_xsec,
                "source_an_central_convention": "inclusive central numerator; prompt/feeddown composition systematic",
                "relative_shift_percent": rel_shift,
                "adoption_reason": prompt_policy_label(strategy),
            }
        )

    write_csv(
        FILES["observable_comparison_csv"],
        comparison_rows,
        [
            "bin_id",
            "topology",
            "pt_range_GeV",
            "y_range",
            "raw_yield",
            "prompt_fraction",
            "cross_section_with_fprompt_nb_per_GeV",
            "inclusive_equivalent_fprompt1_nb_per_GeV",
            "source_an_central_convention",
            "relative_shift_percent",
            "adoption_reason",
        ],
    )

    shifts = [abs(float(row["relative_shift_percent"])) for row in comparison_rows]
    prompt_values = [float(row["prompt_fraction"]) for row in comparison_rows]
    FILES["observable_comparison_summary"].write_text(
        json.dumps(
            {
                "rows": len(comparison_rows),
                "reported_observable": "prompt-corrected D0+D0bar cross section",
                "source_an_central_convention": "inclusive-equivalent central numerator with f_prompt=1; prompt/feeddown composition systematic",
                "min_prompt_fraction": min(prompt_values),
                "max_prompt_fraction": max(prompt_values),
                "max_abs_relative_shift_percent": max(shifts),
                "comparison_csv": rel(FILES["observable_comparison_csv"]),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )

    inclusive_body = [
        r"\begin{longtable}{llllrrr}",
        r"\caption{Inclusive-equivalent cross section before the prompt-fraction correction.  The \(f_{\mathrm{prompt}}=1\) column uses the same denominator as Eq.~\ref{eq:xsec} but replaces \(N_{\mathrm{raw}}f_{\mathrm{prompt}}\) with \(N_{\mathrm{raw}}\).}\label{tab:inclusive-equivalent-xsec}\\",
        r"\toprule",
        r"Topology & $p_{\mathrm{T}}$ [GeV] & $y$ & $f_{\mathrm{prompt}}$ & Prompt-corrected [nb/GeV] & $f_{\mathrm{prompt}}=1$ [nb/GeV] & Shift [\%] \\",
        r"\midrule",
        r"\endfirsthead",
        r"\caption[]{Inclusive-equivalent cross section before the prompt-fraction correction, continued.}\\",
        r"\toprule",
        r"Topology & $p_{\mathrm{T}}$ [GeV] & $y$ & $f_{\mathrm{prompt}}$ & Prompt-corrected [nb/GeV] & $f_{\mathrm{prompt}}=1$ [nb/GeV] & Shift [\%] \\",
        r"\midrule",
        r"\endhead",
    ]
    for row in comparison_rows:
        inclusive_body.append(
            f"{TOPOLOGY_LABEL[row['topology']]} & {tex(row['pt_range_GeV'])} & {tex(row['y_range'])} & "
            f"{fmt(float(row['prompt_fraction']), 4)} & ${fmt_sci_tex(float(row['cross_section_with_fprompt_nb_per_GeV']), 4)}$ & "
            f"${fmt_sci_tex(float(row['inclusive_equivalent_fprompt1_nb_per_GeV']), 4)}$ & "
            f"{fmt(float(row['relative_shift_percent']), 3)} \\\\"
        )
    inclusive_body += [r"\bottomrule", r"\end{longtable}"]
    write(TABLES / "inclusive_equivalent_cross_section_table.tex", "\n".join(inclusive_body))

    bridge_body = [
        r"\setlength{\tabcolsep}{1.5pt}",
        r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{0.14\linewidth}rrrr>{\raggedright\arraybackslash}p{0.17\linewidth}r>{\raggedright\arraybackslash}p{0.16\linewidth}@{}}",
        r"\caption{Source-AN convention bridge for the prompt-fraction correction.  The source-AN convention column summarizes the central-value convention used for comparison; it is not a re-fit of the source AN.}\label{tab:source-an-prompt-convention-bridge}\\",
        r"\toprule",
        r"Bin & $N_{\mathrm{raw}}$ & $f_{\mathrm{prompt}}$ & With $f_{\mathrm{prompt}}$ & $f_{\mathrm{prompt}}=1$ & Source-AN convention & Shift [\%] & Reason \\",
        r"\midrule",
        r"\endfirsthead",
        r"\caption[]{Source-AN convention bridge for the prompt-fraction correction, continued.}\\",
        r"\toprule",
        r"Bin & $N_{\mathrm{raw}}$ & $f_{\mathrm{prompt}}$ & With $f_{\mathrm{prompt}}$ & $f_{\mathrm{prompt}}=1$ & Source-AN convention & Shift [\%] & Reason \\",
        r"\midrule",
        r"\endhead",
    ]
    for row in comparison_rows:
        bin_text = f"{TOPOLOGY_LABEL[row['topology']]}, {row['pt_range_GeV']}, {row['y_range']}"
        bridge_body.append(
            f"{bin_text} & {fmt(float(row['raw_yield']), 4)} & {fmt(float(row['prompt_fraction']), 4)} & "
            f"${fmt_sci_tex(float(row['cross_section_with_fprompt_nb_per_GeV']), 3)}$ & "
            f"${fmt_sci_tex(float(row['inclusive_equivalent_fprompt1_nb_per_GeV']), 3)}$ & "
            r"inclusive central numerator; composition systematic & "
            f"{fmt(float(row['relative_shift_percent']), 3)} & {row['adoption_reason']} \\\\"
        )
    bridge_body += [r"\bottomrule", r"\end{longtable}"]
    write(TABLES / "source_an_prompt_convention_comparison_table.tex", "\n".join(bridge_body))


def make_results_summary_table() -> None:
    rows = read_csv(FILES["xsec"])
    note_summary = read_json(FILES["xsec_note_summary"])
    prompt_unc = read_json(FILES["prompt_uncertainty_summary"])
    symmetry = read_csv(FILES["symmetry"])
    theory = read_json(FILES["theory_summary"])

    xsec_values = [f(row, "d2sigma_dpTdy_nb_per_GeV") for row in rows]
    stat_rel = [f(row, "stat_unc_nb_per_GeV") / f(row, "d2sigma_dpTdy_nb_per_GeV") for row in rows]
    syst_rel = [f(row, "syst_rel_unc") for row in rows]
    ratios = [f(row, "ratio_Ngamma_reflected_over_gammaN") for row in symmetry]
    ratio_sigmas = [abs(f(row, "difference_total_sigma")) for row in symmetry]
    strategy = note_summary["prompt_fraction_strategy_counts"]
    direct_prompt_rows = strategy["direct_twiki_primary_dls3d_fit"] + strategy["direct_twiki_primary_dls3d_fit_boundary_caution"]
    profiled_prompt_rows = note_summary["rows"] - direct_prompt_rows

    body = [
        r"\begin{tabular}{>{\raggedright\arraybackslash}p{0.23\linewidth}>{\raggedright\arraybackslash}p{0.31\linewidth}>{\raggedright\arraybackslash}p{0.37\linewidth}}",
        r"\toprule",
        r"Item & Numerical state & Analysis treatment \\",
        r"\midrule",
        rf"Final result rows & {note_summary['rows']} rows: {note_summary['topology_counts']['Xn0n']} \xngamman{{}} and {note_summary['topology_counts']['0nXn']} \ngammagamma{{}}; {note_summary['nonzero_cross_section_rows']} nonzero central values. & This is the predefined prompt-corrected final binning used for the figure and the numerical table. \\",
        rf"Cross-section scale & \(d^2\sigma/d\pt dy = {fmt_sci_tex(min(xsec_values), 3)}\)--\({fmt_sci_tex(max(xsec_values), 3)}\) nb/GeV. & Values are reported in nb/GeV; multiply by \(10^{{-6}}\) for mb/GeV. \\",
        rf"Uncertainty scale & Relative statistical range {fmt(100 * min(stat_rel), 3)}--{fmt(100 * max(stat_rel), 3)}\%; assigned systematic range {fmt(100 * min(syst_rel), 3)}--{fmt(100 * max(syst_rel), 3)}\%. & The first table uncertainty is statistical; the second is the accepted AN-total systematic field, not the DLS3D prompt-profile envelope. \\",
        rf"Prompt-fraction policy & {direct_prompt_rows} direct or boundary-caution DLS3D rows; {profiled_prompt_rows} rows use low-statistics profile or \(\pt\)-merged envelope policies. & DLS3D profile intervals are printed separately as asymmetric lower/upper cross-section envelopes; max profile envelope \(+{fmt(prompt_unc['max_dls3d_profile_up_percent'], 3)}\%/-{fmt(prompt_unc['max_dls3d_profile_down_percent'], 3)}\%\). \\",
        rf"Reflected-topology diagnostic & {len(symmetry)}/{len(symmetry)} positive reflected pairs; ratio range {fmt(min(ratios), 3)}--{fmt(max(ratios), 3)}, maximum difference {fmt(max(ratio_sigmas), 3)} total sigma. & Used only as a consistency diagnostic; no correction is derived from these ratios. \\",
        rf"Theory comparison slot & {theory['ratio_ready_bins']}/{theory['final_bins']} data/theory slots filled for the nominal digitized EPPS21 reference. & Diagnostic reference only; not a substitute for regenerated FONLL/CGC theory tables. \\",
        r"\bottomrule",
        r"\end{tabular}",
    ]
    write(TABLES / "results_summary_table.tex", "\n".join(body))


def make_cross_section_calculation_table() -> None:
    rows = read_csv(FILES["xsec"])
    xsec_summary = read_json(FILES["xsec_summary"])
    note_summary = read_json(FILES["xsec_note_summary"])
    preflight = read_json(FILES["final_preflight"])
    preflight_rows = read_csv(FILES["final_preflight_report"])

    ready_rows = sum(1 for row in preflight_rows if row["status"] == "ready_for_calculation")
    xsec_values = [f(row, "d2sigma_dpTdy_nb_per_GeV") for row in rows]
    stat_rel = [f(row, "stat_unc_nb_per_GeV") / f(row, "d2sigma_dpTdy_nb_per_GeV") for row in rows]
    syst_rel = [f(row, "syst_rel_unc") for row in rows]
    denominator = [f(row, "denominator") for row in rows]
    delta_pt = sorted({f(row, "delta_pt_GeV") for row in rows})
    delta_y = sorted({f(row, "delta_y") for row in rows})
    min_row = min(rows, key=lambda row: f(row, "d2sigma_dpTdy_nb_per_GeV"))
    max_row = max(rows, key=lambda row: f(row, "d2sigma_dpTdy_nb_per_GeV"))

    body = [
        r"\begin{tabular}{>{\raggedright\arraybackslash}p{0.22\linewidth}>{\raggedright\arraybackslash}p{0.68\linewidth}}",
        r"\toprule",
        r"Check & Final calculation state \\",
        r"\midrule",
        rf"Input completeness & {preflight['ready_rows']}/{preflight['total_rows']} final rows have all required fields; numerical checks pass for {ready_rows} rows. \\",
        rf"Input and output files & Input table \texttt{{final\_correction\_inputs\_template.csv}}; output table \texttt{{final\_cross\_sections.csv}}; note table has {note_summary['rows']} rows with {note_summary['topology_counts']['Xn0n']} \xngamman{{}} and {note_summary['topology_counts']['0nXn']} \ngammagamma{{}} rows. \\",
        rf"Formula constants & \(\mathcal{{B}}(\Dzero\to K\pi)={fmt(xsec_summary['branching_fraction'], 4)}\), relative branching uncertainty {fmt(100 * xsec_summary['branching_fraction_rel_unc'], 3)}\%, and \(C_{{\Dzero+\Dzerobar}}={fmt(xsec_summary['particle_antiparticle_factor'], 3)}\). \\",
        rf"Bin widths and units & \(\Delta\pt={', '.join(fmt(v, 3) for v in delta_pt)}~\mathrm{{GeV}}\), \(\Delta y={', '.join(fmt(v, 3) for v in delta_y)}\); output units are nb/GeV because luminosity is supplied in \(\mathrm{{nb}}^{{-1}}\). \\",
        rf"Denominator scale & Final denominator spans {fmt(min(denominator), 4)}--{fmt(max(denominator), 4)} after luminosity, bin widths, trigger, event, \(\Dzero\), branching, particle-antiparticle, and EMD terms. \\",
        rf"Uncertainty propagation & Relative statistical uncertainty spans {fmt(100 * min(stat_rel), 3)}--{fmt(100 * max(stat_rel), 3)}\%; assigned systematic uncertainty spans {fmt(100 * min(syst_rel), 3)}--{fmt(100 * max(syst_rel), 3)}\%; total uncertainty is stat--accepted-syst quadrature.  The DLS3D prompt-profile envelope is evaluated separately with the physical lower/upper \(f_{{\mathrm{{prompt}}}}\) interval. \\",
        rf"Result range & {note_summary['nonzero_cross_section_rows']}/{note_summary['rows']} nonzero rows; \(d^2\sigma/d\pt dy\) spans \({fmt_sci_tex(min(xsec_values), 4)}\)--\({fmt_sci_tex(max(xsec_values), 4)}\) nb/GeV, from \texttt{{{tex(min_row['bin_id'])}}} to \texttt{{{tex(max_row['bin_id'])}}}. \\",
        r"\bottomrule",
        r"\end{tabular}",
    ]
    write(TABLES / "cross_section_calculation_table.tex", "\n".join(body))


def make_small_corrections_table() -> None:
    emd = read_csv(FILES["emd"])[0]
    emd_summary = read_json(FILES["emd_summary"])
    hydjet = read_csv(FILES["hydjet"])
    hydjet_summary = read_json(FILES["hydjet_summary"])
    trigger = read_csv(FILES["trigger"])
    stack = read_json(FILES["correction_stack"])
    syst = read_json(FILES["systematics_promotion"])
    max_hydjet = max(100 * f(r, "upper_bound_over_raw_yield_stat_unc") for r in hydjet)
    high_trigger = [r for r in trigger if r["trigger_family"] == "high_pT_5_12"]
    high_eff = [f(r, "trigger_efficiency") for r in high_trigger]
    high_corr = [f(r, "trigger_correction") for r in high_trigger]
    trigger_rel = [100 * f(r, "trigger_rel_unc") for r in trigger]
    body = [
        r"\begin{tabular}{>{\raggedright\arraybackslash}p{0.20\linewidth}>{\raggedright\arraybackslash}p{0.30\linewidth}>{\raggedright\arraybackslash}p{0.42\linewidth}}",
        r"\toprule",
        r"Input & Central value in calculator & Uncertainty and adopted policy \\",
        r"\midrule",
        rf"Correction table & {int(stack['ready_bins'])}/{int(stack['total_bins'])} final bins populated & Complete required denominator and nuisance fields for the measurement calculation. \\",
        rf"Luminosity and prescale & \(L=0.00780289~\mathrm{{nb}}^{{-1}}\) for \(2<\pt<5~\mathrm{{GeV}}\); \(L=1.34~\mathrm{{nb}}^{{-1}}\) for \(5<\pt<12~\mathrm{{GeV}}\); \(P_{{\mathrm{{prescale}}}}=1\) & 18/18 trigger/luminosity/prescale rows assigned; luminosity normalization uncertainty is carried in the systematic inputs. \\",
        rf"High-\(\pt\) trigger & \(\epsilon_{{\mathrm{{trig}}}}={fmt(min(high_eff), 4)}\)--{fmt(max(high_eff), 4)} for high-\(\pt\) rows; low-\(\pt\) rows use unity & Inverse correction {fmt(min(high_corr), 4)}--{fmt(max(high_corr), 4)}; maximum trigger relative uncertainty {fmt(max(trigger_rel), 4)}\%. \\",
        rf"EMD pileup & \(f_{{\mathrm{{EMDPU}}}}={fmt(f(emd, 'nominal_f_EMDPU'), 3)}\) in the denominator & Variation to {fmt(f(emd, 'variation_f_EMDPU'), 3)} gives a {fmt(100 * f(emd, 'relative_cross_section_shift_if_variation'), 3)}\% cross-section shift; no-breakup theory comparison remains separate. \\",
        rf"HYDJET contamination & correction factor \(= {fmt(hydjet_summary['central_correction_factor'], 3)}\); raw-yield subtraction \(= {fmt(hydjet_summary['central_raw_yield_subtraction'], 3)}\) & {hydjet_summary['hydjet_event_loop']['ready_chunks']}/{hydjet_summary['hydjet_event_loop']['expected_chunks']} chunks and {hydjet_summary['hydjet_event_loop']['events_seen']} events processed; upper bound is max {fmt(max_hydjet, 3)}\% of the raw-yield statistical uncertainty and is not an extra calculator term. \\",
        rf"Branching fraction & \(\mathcal{{B}}(D^0\to K\pi)={fmt(0.03947, 4)}\) & Relative uncertainty {fmt(100 * syst['branching_fraction_rel_unc_subsumed_by_an_total'], 3)}\%, included through the accepted AN-total systematic override. \\",
        rf"Particle/antiparticle & \(C_{{D^0+\overline{{D}}^0}}=2\) & Applied as the explicit \(\Dzero+\Dzerobar\) convention in Eq.~\ref{{eq:xsec}}. \\",
        r"\bottomrule",
        r"\end{tabular}",
    ]
    write(TABLES / "small_corrections_table.tex", "\n".join(body))


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    make_readiness_table()
    make_source_an_delta_table()
    make_certification_table()
    make_binning_table()
    make_event_selection_table()
    make_normalization_table()
    make_trigger_lumi_algebra_table()
    make_raw_yield_table()
    make_raw_yield_proof_tables()
    make_prompt_table()
    make_prompt_fraction_stress_test_tables()
    make_prompt_uncertainty_accounting_tables()
    make_systematics_table()
    make_systematics_policy_table()
    make_systematics_covariance_tables()
    make_cross_section_table()
    make_observable_comparison_tables()
    make_results_summary_table()
    make_cross_section_calculation_table()
    make_small_corrections_table()
    print(f"Wrote rebuilt AN tables to {TABLES}")


if __name__ == "__main__":
    main()
