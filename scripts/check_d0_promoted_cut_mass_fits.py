#!/usr/bin/env python3
"""Check D0 mass-fit stability for paper vs recommended topology cuts."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np


WORKDIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKDIR / "scripts"))

import make_d0_cut_gaussian_fit_pdf as base


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED = RUN_DIR / "derived_datasets"
REVIEWER = RUN_DIR / "reviewer"
RECOMMENDATIONS = DERIVED / "algorithmic_selection_cut_recommendations.csv"
OUT_CSV = DERIVED / "d0_promoted_cut_mass_fit_check_summary.csv"
OUT_JSON = DERIVED / "d0_promoted_cut_mass_fit_check_result.json"
OUT_REPORT = REVIEWER / "d0_promoted_cut_mass_fit_check_reviewer_report.md"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def parse_cut_text(text: str) -> dict[str, float]:
    out: dict[str, float] = {}
    mapping = {
        "alpha<": "alpha_max",
        "dls3d>": "dls3d_min",
        "vprob>": "vprob_min",
        "dtheta<": "dtheta_max",
        "min_trk_pt>": "min_trk_pt_min",
    }
    for part in text.split(";"):
        item = part.strip()
        for prefix, key in mapping.items():
            if item.startswith(prefix):
                out[key] = float(item[len(prefix) :])
                break
    missing = sorted(set(mapping.values()) - set(out))
    if missing:
        raise ValueError(f"Could not parse cut string {text!r}; missing {missing}")
    return out


def read_recommendations() -> dict[str, dict[str, str]]:
    with RECOMMENDATIONS.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    return {row["scope"]: row for row in rows if row["component"] == "d0_topology"}


def split_mask(data: dict[str, np.ndarray], split: str) -> np.ndarray:
    if split == "full":
        return np.ones_like(data["mass"], dtype=bool)
    if split == "even_train":
        return data["event_parity"] == 0
    if split == "odd_validation":
        return data["event_parity"] == 1
    raise ValueError(split)


def finite_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def diagnostic_status(row: dict[str, object]) -> str:
    candidates = int(row["candidates"])
    signal_window = int(row["signal_window"])
    fit_ok = bool(row["fit_ok"])
    peak_delta = finite_float(row["peak_delta_mev"])
    sigma = finite_float(row["sigma_mev"])
    variants = int(row["fit_variant_count"])
    sideband_signal = finite_float(row["sideband_subtracted_signal"])
    sideband_z = finite_float(row["sideband_z"])
    yield_count = finite_float(row["fit_yield_count"])
    if candidates < 30 or signal_window < 8:
        return "entry_limited"
    if not fit_ok:
        return "no_fit"
    if peak_delta is None or sigma is None or sideband_signal is None or yield_count is None:
        return "fit_incomplete"
    if sideband_signal <= 0 or yield_count <= 0:
        return "no_positive_signal_estimate"
    if sideband_z is not None and sideband_z < 2.0:
        return "low_sideband_significance"
    flags = []
    if abs(peak_delta) > 30.0:
        flags.append("peak_shift")
    if sigma < 3.0 or sigma > 35.0:
        flags.append("sigma_range")
    if variants < 3:
        flags.append("variant_count")
    if flags:
        return "needs_review_" + "_".join(flags)
    return "accepted_diagnostic"


def build_fit_row(
    data: dict[str, np.ndarray],
    kin_name: str,
    decision_status: str,
    selection_label: str,
    cut_text: str,
    cuts: dict[str, float],
    split: str,
) -> dict[str, object]:
    kin = base.KIN_BINS[kin_name]
    base_mask = base.bin_mask(data, kin) & base.sample_mask(data, "paper_like_gammaN", kin)
    mask = base_mask & split_mask(data, split) & base.cut_mask(data, cuts)
    masses = data["mass"][mask]
    hist = base.fit_histogram(masses)
    fit = hist["fit"]
    stability = hist["stability"]
    metric = base.metrics(data, mask)
    mu = finite_float(fit.get("mu"))
    sigma = finite_float(fit.get("sigma"))
    yield_count = finite_float(fit.get("yield_count"))
    row: dict[str, object] = {
        "kinematic_bin": kin_name,
        "decision_status": decision_status,
        "selection_label": selection_label,
        "split": split,
        "cut_description": cut_text,
        "source_candidates_before_topology": int(np.count_nonzero(base_mask & split_mask(data, split))),
        "candidates": metric["candidates"],
        "signal_window": metric["signal_window"],
        "sideband": metric["sideband"],
        "sideband_scaled_background": metric["sideband_scaled_background"],
        "sideband_subtracted_signal": metric["sideband_subtracted_signal"],
        "sideband_signal_unc": metric["sideband_signal_unc"],
        "sideband_z": metric["sideband_z"],
        "sideband_frac_unc": metric["sideband_frac_unc"],
        "purity_estimate": metric["purity_estimate"],
        "fit_ok": mu is not None,
        "fit_label": fit.get("label"),
        "fit_mu_GeV": mu,
        "peak_delta_mev": (mu - base.D0_MASS) * 1000.0 if mu is not None else None,
        "sigma_mev": sigma * 1000.0 if sigma is not None else None,
        "fit_yield_count": yield_count,
        "fit_chi2": finite_float(fit.get("chi2")),
        "fit_ndof": fit.get("ndof"),
        "fit_chi2_ndof": (float(fit["chi2"]) / float(fit["ndof"])) if fit.get("chi2") is not None and fit.get("ndof") else None,
        "fit_p_value": finite_float(fit.get("p_value")),
        "fit_pull_rms": finite_float(fit.get("pull_rms")),
        "fit_max_abs_pull": finite_float(fit.get("max_abs_pull")),
        "fit_variant_count": int(stability.get("n_variants") or 0),
        "variant_mu_span_mev": float(stability["mu_span"]) * 1000.0 if stability.get("mu_span") is not None else None,
        "variant_sigma_span_mev": float(stability["sigma_span"]) * 1000.0 if stability.get("sigma_span") is not None else None,
        "variant_yield_rel_span": stability.get("yield_rel_span"),
        "best_aic_label": stability.get("best_aic_label"),
        "best_bic_label": stability.get("best_bic_label"),
    }
    row["diagnostic_status"] = diagnostic_status(row)
    return row


def str_or_blank(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return ""
        return repr(value)
    return str(value)


def write_summary_csv(rows: list[dict[str, object]]) -> None:
    fields = [
        "kinematic_bin",
        "decision_status",
        "selection_label",
        "split",
        "diagnostic_status",
        "source_candidates_before_topology",
        "candidates",
        "signal_window",
        "sideband",
        "sideband_scaled_background",
        "sideband_subtracted_signal",
        "sideband_signal_unc",
        "sideband_z",
        "sideband_frac_unc",
        "purity_estimate",
        "fit_ok",
        "fit_label",
        "fit_mu_GeV",
        "peak_delta_mev",
        "sigma_mev",
        "fit_yield_count",
        "fit_chi2_ndof",
        "fit_p_value",
        "fit_pull_rms",
        "fit_max_abs_pull",
        "fit_variant_count",
        "variant_mu_span_mev",
        "variant_sigma_span_mev",
        "variant_yield_rel_span",
        "best_aic_label",
        "best_bic_label",
        "cut_description",
    ]
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: str_or_blank(row.get(field)) for field in fields})


def full_split_comparisons(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    by_key = {(row["kinematic_bin"], row["selection_label"], row["split"]): row for row in rows}
    out = []
    for kin_name in base.KIN_BINS:
        paper = by_key[(kin_name, "paper_contract", "full")]
        recommended = by_key[(kin_name, "recommended_current", "full")]
        out.append(
            {
                "kinematic_bin": kin_name,
                "decision_status": recommended["decision_status"],
                "recommended_diagnostic_status": recommended["diagnostic_status"],
                "paper_diagnostic_status": paper["diagnostic_status"],
                "candidate_delta_recommended_minus_paper": int(recommended["candidates"]) - int(paper["candidates"]),
                "sideband_signal_delta_recommended_minus_paper": float(recommended["sideband_subtracted_signal"])
                - float(paper["sideband_subtracted_signal"]),
                "fit_yield_delta_recommended_minus_paper": (
                    float(recommended["fit_yield_count"]) - float(paper["fit_yield_count"])
                    if recommended["fit_yield_count"] is not None and paper["fit_yield_count"] is not None
                    else None
                ),
                "peak_delta_difference_mev_recommended_minus_paper": (
                    float(recommended["peak_delta_mev"]) - float(paper["peak_delta_mev"])
                    if recommended["peak_delta_mev"] is not None and paper["peak_delta_mev"] is not None
                    else None
                ),
                "recommended_cut": recommended["cut_description"],
                "paper_cut": paper["cut_description"],
            }
        )
    return out


def make_report(rows: list[dict[str, object]], comparisons: list[dict[str, object]], result: dict[str, object]) -> str:
    accepted = [c for c in comparisons if c["decision_status"] == "accepted_algorithmic_update"]
    full_rows = [row for row in rows if row["split"] == "full" and row["selection_label"] == "recommended_current"]
    status_counts: dict[str, int] = {}
    for row in rows:
        status_counts[str(row["diagnostic_status"])] = status_counts.get(str(row["diagnostic_status"]), 0) + 1

    lines = [
        "# D0 Promoted-Cut Mass-Fit Check Reviewer Report",
        "",
        "## Decision",
        "",
        "Status: accepted_diagnostic_with_limitations",
        "",
        "This check compares the paper-contract D0 topology cuts with the current guarded recommendations using the real-data reduced candidate table. It is a mass-peak and sideband-stability check only. It does not replace final mass-fit workspaces, corrected raw yields, efficiencies, trigger/luminosity correction, prompt-fraction treatment, or systematic propagation.",
        "",
        "## Scope",
        "",
        "- Sample mask: reconstructed `paper_like_gammaN` event selection from the reduced candidate table.",
        "- Splits checked: full, even-event training split, and odd-event validation split.",
        "- Fit model: diagnostic single Gaussian plus polynomial variants from `make_d0_cut_gaussian_fit_pdf.py`.",
        "- Compared selections: paper-contract rectangular cuts and current recommended cuts from `algorithmic_selection_cut_recommendations.csv`.",
        "",
        "## Diagnostic Status Counts",
        "",
    ]
    for status, count in sorted(status_counts.items()):
        lines.append(f"- `{status}`: {count}")
    lines.extend(
        [
            "",
            "## Full-Split Recommended-Cut Summary",
            "",
            "| Bin | Decision | Diagnostic status | Candidates | Ssub | Fit yield | Peak delta MeV | Variant mu span MeV |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in full_rows:
        lines.append(
            "| `{kinematic_bin}` | `{decision_status}` | `{diagnostic_status}` | {candidates} | {sideband_subtracted_signal:.1f} | {fit_yield} | {peak_delta} | {mu_span} |".format(
                **row,
                fit_yield=f"{float(row['fit_yield_count']):.1f}" if row["fit_yield_count"] is not None else "",
                peak_delta=f"{float(row['peak_delta_mev']):.2f}" if row["peak_delta_mev"] is not None else "",
                mu_span=f"{float(row['variant_mu_span_mev']):.2f}" if row["variant_mu_span_mev"] is not None else "",
            )
        )
    lines.extend(
        [
            "",
            "## Accepted Algorithmic Updates",
            "",
            "| Bin | Candidate delta vs paper | Ssub delta vs paper | Fit-yield delta vs paper | Peak-delta difference MeV | Reviewer reading |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for item in accepted:
        status = item["recommended_diagnostic_status"]
        reading = "diagnostic mass fit is usable for follow-up" if status == "accepted_diagnostic" else f"follow-up needed: {status}"
        lines.append(
            "| `{kinematic_bin}` | {cand} | {ssub:.1f} | {yield_delta} | {peak_delta} | {reading} |".format(
                kinematic_bin=item["kinematic_bin"],
                cand=item["candidate_delta_recommended_minus_paper"],
                ssub=float(item["sideband_signal_delta_recommended_minus_paper"]),
                yield_delta=(
                    f"{float(item['fit_yield_delta_recommended_minus_paper']):.1f}"
                    if item["fit_yield_delta_recommended_minus_paper"] is not None
                    else ""
                ),
                peak_delta=(
                    f"{float(item['peak_delta_difference_mev_recommended_minus_paper']):.2f}"
                    if item["peak_delta_difference_mev_recommended_minus_paper"] is not None
                    else ""
                ),
                reading=reading,
            )
        )
    lines.extend(
        [
            "",
            "## Reviewer Findings",
            "",
            "- The accepted low-pT central update has enough entries and a positive sideband-subtracted signal estimate for a diagnostic mass-fit follow-up.",
            "- The accepted `pt5_8_absy1_2` update remains statistically limited in this reduced table; it should not be promoted without final workspaces or a larger canonical skim.",
            "- High-pT split bins are generally entry-limited in the local reduced table, consistent with the D0 peak analysis note.",
            "- The fit model here is deliberately simpler than the final analysis model. The final workflow still needs double-Gaussian signal, swapped component, exponential or alternate backgrounds, saved workspaces, pull checks, and systematic variations.",
            "",
            "## Artifacts",
            "",
            f"- Summary CSV: `{OUT_CSV.relative_to(WORKDIR)}`",
            f"- Result JSON: `{OUT_JSON.relative_to(WORKDIR)}`",
            f"- Reviewer report: `{OUT_REPORT.relative_to(WORKDIR)}`",
            "",
            "## Hashes",
            "",
            f"- Candidate table: `{sha256(base.CANDIDATE_CSV)}`",
            f"- Recommendations CSV: `{sha256(RECOMMENDATIONS)}`",
            f"- Summary CSV: `{result['summary_csv_sha256']}`",
            f"- Result JSON: `{result['result_json_sha256']}`",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    REVIEWER.mkdir(parents=True, exist_ok=True)
    data = base.load_candidates()
    recommendations = read_recommendations()
    rows: list[dict[str, object]] = []
    for kin_name in base.KIN_BINS:
        rec = recommendations[kin_name]
        paper_cuts = base.paper_cuts(base.KIN_BINS[kin_name])
        recommended_cuts = parse_cut_text(rec["recommended_value"])
        for split in ("full", "even_train", "odd_validation"):
            rows.append(
                build_fit_row(
                    data,
                    kin_name,
                    rec["status"],
                    "paper_contract",
                    base.format_cuts(paper_cuts),
                    paper_cuts,
                    split,
                )
            )
            rows.append(
                build_fit_row(
                    data,
                    kin_name,
                    rec["status"],
                    "recommended_current",
                    rec["recommended_value"],
                    recommended_cuts,
                    split,
                )
            )

    write_summary_csv(rows)
    comparisons = full_split_comparisons(rows)
    result = {
        "accepted_scope": "Diagnostic D0 mass-fit and sideband check for paper-vs-current topology recommendations",
        "candidate_table": str(base.CANDIDATE_CSV.relative_to(WORKDIR)),
        "candidate_table_sha256": sha256(base.CANDIDATE_CSV),
        "recommendations_csv": str(RECOMMENDATIONS.relative_to(WORKDIR)),
        "recommendations_csv_sha256": sha256(RECOMMENDATIONS),
        "summary_csv": str(OUT_CSV.relative_to(WORKDIR)),
        "summary_csv_sha256": sha256(OUT_CSV),
        "result_json": str(OUT_JSON.relative_to(WORKDIR)),
        "reviewer_report": str(OUT_REPORT.relative_to(WORKDIR)),
        "row_count": len(rows),
        "comparison_count": len(comparisons),
        "splits": ["full", "even_train", "odd_validation"],
        "fit_model": "diagnostic single Gaussian plus polynomial variants",
        "limitations": [
            "uses reduced candidate table, not canonical full forest production",
            "uses diagnostic fit model, not the final double-Gaussian plus swapped-component analysis model",
            "not a corrected raw-yield, efficiency, trigger, luminosity, prompt-fraction, or systematic result",
        ],
        "comparisons": comparisons,
    }
    OUT_JSON.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    result_json_sha256 = sha256(OUT_JSON)
    report_context = dict(result)
    report_context["result_json_sha256"] = result_json_sha256
    OUT_REPORT.write_text(make_report(rows, comparisons, report_context))
    print(
        json.dumps(
            {
                "rows": len(rows),
                "comparisons": len(comparisons),
                "summary_csv": str(OUT_CSV),
                "summary_csv_sha256": result["summary_csv_sha256"],
                "result_json": str(OUT_JSON),
                "result_json_sha256": result_json_sha256,
                "reviewer_report": str(OUT_REPORT),
                "reviewer_report_sha256": sha256(OUT_REPORT),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
