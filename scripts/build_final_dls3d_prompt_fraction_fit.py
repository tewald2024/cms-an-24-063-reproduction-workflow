#!/usr/bin/env python3
"""Fit final-source DLS3D prompt fractions from merged template histograms.

The merged histogram package contains signal-window data, scaled sideband
background, and official-2024-MC prompt/feeddown templates.  This script fits
the signal-window data with the sideband shape fixed as background and a
prompt/feeddown signal mixture:

    N_i = B_i(sideband scaled) + S * (f_prompt P_i + (1 - f_prompt) F_i)

The primary correction-table observable is log10(DLS3D); raw DLS3D is retained
as a cross-check row set.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_050_052"

TEMPLATE_HIST_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_template_histograms.csv"
TEMPLATE_AUDIT_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_template_audit.csv"
TEMPLATE_SUMMARY_JSON = NOTE_DIR / "final_dls3d_prompt_fraction_template_summary.json"

OUT_FIT_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_fit_results.csv"
OUT_NOTE_TABLE_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_primary_note_table.csv"
OUT_OVERLAY_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_fit_overlay_histograms.csv"
OUT_SUMMARY_JSON = NOTE_DIR / "final_dls3d_prompt_fraction_fit_summary.json"
OUT_DASHBOARD = PLOT_DIR / "final_dls3d_prompt_fraction_fit_dashboard.png"

PRIMARY_OBSERVABLE = "log10_dls3d"
CROSSCHECK_OBSERVABLE = "dls3d"
OBSERVABLES = [CROSSCHECK_OBSERVABLE, PRIMARY_OBSERVABLE]

DATA_SIGNAL = "data_signal"
BACKGROUND = "data_sideband_scaled"
PROMPT_TEMPLATE = "mc_prompt_signal"
FEEDDOWN_TEMPLATE = "mc_feeddown_signal"

F_GRID_POINTS = 2001
DELTA_NLL_1SIGMA = 0.5
EPS = 1.0e-12

FIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "observable",
    "primary_observable",
    "data_signal_entries",
    "data_sideband_scaled_entries",
    "data_sideband_subtracted_entries",
    "mc_prompt_entries",
    "mc_feeddown_entries",
    "fitted_signal_yield",
    "prompt_fraction",
    "prompt_fraction_unc_low",
    "prompt_fraction_unc_high",
    "prompt_fraction_interval_low",
    "prompt_fraction_interval_high",
    "profile_nll_min",
    "poisson_deviance",
    "ndf",
    "deviance_per_ndf",
    "profile_interval_touches_zero",
    "profile_interval_touches_one",
    "fit_status",
    "promotion_recommendation",
    "zero_data_treatment",
    "source_template_status",
    "blocking_reason",
]

OVERLAY_COLUMNS = [
    "bin_id",
    "observable",
    "bin_index",
    "x_low",
    "x_high",
    "data_signal",
    "sideband_scaled_background",
    "fitted_total",
    "fitted_signal",
    "fitted_prompt_component",
    "fitted_feeddown_component",
    "prompt_template_probability",
    "feeddown_template_probability",
    "fit_status",
]

NOTE_TABLE_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "selected_signal_window_entries",
    "sideband_scaled_entries",
    "fitted_signal_yield",
    "prompt_fraction",
    "prompt_fraction_profile_interval",
    "fit_state",
    "table_treatment",
]


@dataclass(frozen=True)
class Hist:
    x_low: np.ndarray
    x_high: np.ndarray
    content: np.ndarray
    error: np.ndarray


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: fmt(row.get(column, "")) for column in columns})


def fmt(value: Any) -> Any:
    if isinstance(value, (np.floating, float)):
        if not math.isfinite(float(value)):
            return ""
        return f"{float(value):.10g}"
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, bool):
        return str(value).lower()
    return value


def load_histograms(path: Path) -> dict[tuple[str, str, str], Hist]:
    grouped: dict[tuple[str, str, str], list[dict[str, str]]] = {}
    for row in read_csv(path):
        key = (row["category"], row["bin_id"], row["observable"])
        grouped.setdefault(key, []).append(row)

    output: dict[tuple[str, str, str], Hist] = {}
    for key, rows in grouped.items():
        rows.sort(key=lambda item: int(item["bin_index"]))
        output[key] = Hist(
            x_low=np.asarray([float(row["x_low"]) for row in rows], dtype=float),
            x_high=np.asarray([float(row["x_high"]) for row in rows], dtype=float),
            content=np.asarray([float(row["content"]) for row in rows], dtype=float),
            error=np.asarray([float(row["error"]) for row in rows], dtype=float),
        )
    return output


def normalize_template(counts: np.ndarray) -> np.ndarray:
    clean = np.maximum(counts.astype(float), 0.0)
    total = float(np.sum(clean))
    if total <= 0.0:
        raise ValueError("empty template")
    return clean / total


def poisson_nll(n: np.ndarray, background: np.ndarray, signal_yield: float, shape: np.ndarray) -> float:
    mu = np.maximum(background + signal_yield * shape, EPS)
    return float(np.sum(mu - n * np.log(mu)))


def poisson_deviance(n: np.ndarray, mu: np.ndarray) -> float:
    mu = np.maximum(mu, EPS)
    terms = np.zeros_like(mu, dtype=float)
    positive = n > 0.0
    terms[positive] = n[positive] * np.log(n[positive] / mu[positive]) - n[positive] + mu[positive]
    terms[~positive] = mu[~positive]
    return float(2.0 * np.sum(terms))


def derivative_signal_yield(
    n: np.ndarray,
    background: np.ndarray,
    signal_yield: float,
    shape: np.ndarray,
) -> float:
    mu = np.maximum(background + signal_yield * shape, EPS)
    return float(np.sum(shape * (1.0 - n / mu)))


def profile_signal_yield(n: np.ndarray, background: np.ndarray, shape: np.ndarray) -> tuple[float, float]:
    if derivative_signal_yield(n, background, 0.0, shape) >= 0.0:
        signal_yield = 0.0
        return signal_yield, poisson_nll(n, background, signal_yield, shape)

    high = max(float(np.sum(n) - np.sum(background)), 0.0) + 10.0 * math.sqrt(float(np.sum(n)) + 1.0) + 10.0
    high = max(high, 1.0)
    while derivative_signal_yield(n, background, high, shape) < 0.0 and high < 1.0e9:
        high *= 2.0

    low = 0.0
    for _ in range(80):
        mid = 0.5 * (low + high)
        if derivative_signal_yield(n, background, mid, shape) < 0.0:
            low = mid
        else:
            high = mid
    signal_yield = 0.5 * (low + high)
    return signal_yield, poisson_nll(n, background, signal_yield, shape)


def fit_fraction(
    data_signal: np.ndarray,
    sideband_scaled: np.ndarray,
    prompt_counts: np.ndarray,
    feeddown_counts: np.ndarray,
) -> dict[str, Any]:
    prompt_prob = normalize_template(prompt_counts)
    feeddown_prob = normalize_template(feeddown_counts)
    fractions = np.linspace(0.0, 1.0, F_GRID_POINTS)
    nll = np.empty_like(fractions)
    yields = np.empty_like(fractions)

    n = np.maximum(data_signal.astype(float), 0.0)
    background = np.maximum(sideband_scaled.astype(float), 0.0)
    for index, fraction in enumerate(fractions):
        shape = fraction * prompt_prob + (1.0 - fraction) * feeddown_prob
        fitted_yield, fit_nll = profile_signal_yield(n, background, shape)
        yields[index] = fitted_yield
        nll[index] = fit_nll

    best_index = int(np.argmin(nll))
    best_fraction = float(fractions[best_index])
    best_yield = float(yields[best_index])
    best_nll = float(nll[best_index])
    allowed = fractions[(nll - best_nll) <= DELTA_NLL_1SIGMA + 1.0e-12]
    interval_low = float(np.min(allowed)) if allowed.size else best_fraction
    interval_high = float(np.max(allowed)) if allowed.size else best_fraction
    best_shape = best_fraction * prompt_prob + (1.0 - best_fraction) * feeddown_prob
    fitted_signal = best_yield * best_shape
    fitted_total = np.maximum(background + fitted_signal, EPS)
    active_bins = int(np.count_nonzero((n > 0.0) | (background > 0.0) | (fitted_signal > 1.0e-9)))
    ndf = max(active_bins - 2, 1)
    deviance = poisson_deviance(n, fitted_total)
    return {
        "prompt_fraction": best_fraction,
        "prompt_fraction_interval_low": interval_low,
        "prompt_fraction_interval_high": interval_high,
        "prompt_fraction_unc_low": max(best_fraction - interval_low, 0.0),
        "prompt_fraction_unc_high": max(interval_high - best_fraction, 0.0),
        "fitted_signal_yield": best_yield,
        "profile_nll_min": best_nll,
        "poisson_deviance": deviance,
        "ndf": ndf,
        "deviance_per_ndf": deviance / ndf,
        "profile_interval_touches_zero": interval_low <= 0.0005,
        "profile_interval_touches_one": interval_high >= 0.9995,
        "prompt_prob": prompt_prob,
        "feeddown_prob": feeddown_prob,
        "fitted_signal": fitted_signal,
        "fitted_total": fitted_total,
        "fitted_prompt_component": best_yield * best_fraction * prompt_prob,
        "fitted_feeddown_component": best_yield * (1.0 - best_fraction) * feeddown_prob,
    }


def classify_fit(
    audit_row: dict[str, str],
    fit: dict[str, Any] | None,
) -> tuple[str, str, str]:
    if audit_row["template_status"] != "ready_for_prompt_fraction_fit":
        return (
            "blocked_no_selected_data_signal_entries",
            "do_not_promote_no_prompt_fraction_assigned",
            "Do not assign a prompt fraction; report a zero-yield/upper-limit bin or combine with an adjacent bin before correction-stack promotion.",
        )
    if fit is None:
        return (
            "blocked_fit_failed",
            "do_not_promote_fit_failed",
            "",
        )
    data_signal = float(audit_row["data_signal_entries"])
    touches_zero = bool(fit["profile_interval_touches_zero"])
    touches_one = bool(fit["profile_interval_touches_one"])
    weak = touches_zero and touches_one
    boundary = float(fit["prompt_fraction"]) <= 0.0005 or float(fit["prompt_fraction"]) >= 0.9995
    if weak:
        return (
            "weakly_constrained_statistics_limited_final_source_fit",
            "promote_only_with_large_profile_uncertainty_or_use_as_systematic_input",
            "",
        )
    if boundary:
        return (
            "boundary_statistics_limited_final_source_fit",
            "promote_with_boundary_flag_after_physics_review",
            "",
        )
    if data_signal < 20.0:
        return (
            "statistics_limited_final_source_fit_available",
            "promote_as_statistics_limited_final_source_prompt_fraction_after_review",
            "",
        )
    return (
        "final_source_prompt_fraction_fit_available",
        "promote_as_final_source_prompt_fraction_after_review",
        "",
    )


def build_outputs() -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    template_summary = json.loads(TEMPLATE_SUMMARY_JSON.read_text())
    audit_rows = read_csv(TEMPLATE_AUDIT_CSV)
    audit_by_key = {(row["bin_id"], row["observable"]): row for row in audit_rows}
    histograms = load_histograms(TEMPLATE_HIST_CSV)

    fit_rows: list[dict[str, Any]] = []
    overlay_rows: list[dict[str, Any]] = []
    for audit_row in audit_rows:
        bin_id = audit_row["bin_id"]
        observable = audit_row["observable"]
        primary = observable == PRIMARY_OBSERVABLE
        data_signal = histograms[(DATA_SIGNAL, bin_id, observable)]
        background = histograms[(BACKGROUND, bin_id, observable)]
        prompt = histograms[(PROMPT_TEMPLATE, bin_id, observable)]
        feeddown = histograms[(FEEDDOWN_TEMPLATE, bin_id, observable)]
        source_status = audit_row["template_status"]
        fit: dict[str, Any] | None = None
        if source_status == "ready_for_prompt_fraction_fit":
            fit = fit_fraction(data_signal.content, background.content, prompt.content, feeddown.content)
        status, recommendation, zero_treatment = classify_fit(audit_row, fit)
        row: dict[str, Any] = {
            "bin_id": bin_id,
            "topology": audit_row["topology"],
            "photon_direction_label": audit_row["photon_direction_label"],
            "pt_range_GeV": audit_row["pt_range_GeV"],
            "y_range": audit_row["y_range"],
            "observable": observable,
            "primary_observable": primary,
            "data_signal_entries": float(audit_row["data_signal_entries"]),
            "data_sideband_scaled_entries": float(audit_row["data_sideband_scaled_entries"]),
            "data_sideband_subtracted_entries": float(audit_row["data_sideband_subtracted_entries"]),
            "mc_prompt_entries": float(audit_row["mc_prompt_entries"]),
            "mc_feeddown_entries": float(audit_row["mc_feeddown_entries"]),
            "source_template_status": source_status,
            "blocking_reason": audit_row["blocking_reason"],
            "fit_status": status,
            "promotion_recommendation": recommendation,
            "zero_data_treatment": zero_treatment,
        }
        if fit is not None:
            for key in [
                "fitted_signal_yield",
                "prompt_fraction",
                "prompt_fraction_unc_low",
                "prompt_fraction_unc_high",
                "prompt_fraction_interval_low",
                "prompt_fraction_interval_high",
                "profile_nll_min",
                "poisson_deviance",
                "ndf",
                "deviance_per_ndf",
                "profile_interval_touches_zero",
                "profile_interval_touches_one",
            ]:
                row[key] = fit[key]
            for index, (x_low, x_high) in enumerate(zip(data_signal.x_low, data_signal.x_high, strict=True)):
                overlay_rows.append(
                    {
                        "bin_id": bin_id,
                        "observable": observable,
                        "bin_index": index + 1,
                        "x_low": float(x_low),
                        "x_high": float(x_high),
                        "data_signal": float(data_signal.content[index]),
                        "sideband_scaled_background": float(background.content[index]),
                        "fitted_total": float(fit["fitted_total"][index]),
                        "fitted_signal": float(fit["fitted_signal"][index]),
                        "fitted_prompt_component": float(fit["fitted_prompt_component"][index]),
                        "fitted_feeddown_component": float(fit["fitted_feeddown_component"][index]),
                        "prompt_template_probability": float(fit["prompt_prob"][index]),
                        "feeddown_template_probability": float(fit["feeddown_prob"][index]),
                        "fit_status": status,
                    }
                )
        fit_rows.append(row)

    primary_rows = [row for row in fit_rows if row["observable"] == PRIMARY_OBSERVABLE]
    primary_fit_rows = [row for row in primary_rows if str(row["fit_status"]).endswith("fit_available") or "final_source_fit" in str(row["fit_status"])]
    primary_prompt_values = [
        float(row["prompt_fraction"])
        for row in primary_fit_rows
        if row.get("prompt_fraction", "") != ""
    ]
    zero_rows = [
        row["bin_id"]
        for row in primary_rows
        if row["fit_status"] == "blocked_no_selected_data_signal_entries"
    ]
    summary = {
        "status": "final_dls3d_prompt_fraction_fit_package_ready_with_zero_signal_bins",
        "primary_observable": PRIMARY_OBSERVABLE,
        "crosscheck_observable": CROSSCHECK_OBSERVABLE,
        "fit_csv": rel(OUT_FIT_CSV),
        "primary_note_table_csv": rel(OUT_NOTE_TABLE_CSV),
        "overlay_csv": rel(OUT_OVERLAY_CSV),
        "summary_json": rel(OUT_SUMMARY_JSON),
        "dashboard_png": rel(OUT_DASHBOARD),
        "source_template_summary": rel(TEMPLATE_SUMMARY_JSON),
        "source_template_summary_sha256": sha256(TEMPLATE_SUMMARY_JSON),
        "source_template_audit": rel(TEMPLATE_AUDIT_CSV),
        "source_template_audit_sha256": sha256(TEMPLATE_AUDIT_CSV),
        "source_template_histograms_csv": rel(TEMPLATE_HIST_CSV),
        "source_template_histograms_csv_sha256": sha256(TEMPLATE_HIST_CSV),
        "template_merge_status": template_summary.get("status", ""),
        "template_source_chunk_roots": template_summary.get("source_chunk_roots", 0),
        "fit_rows": len(fit_rows),
        "primary_rows": len(primary_rows),
        "primary_fit_rows": len(primary_fit_rows),
        "candidate_final_source_prompt_fraction_rows": len(primary_fit_rows),
        "promoted_final_prompt_fraction_rows": 0,
        "primary_zero_signal_rows": len(zero_rows),
        "blocked_without_prompt_fraction_rows": len(zero_rows),
        "primary_zero_signal_bins": zero_rows,
        "primary_prompt_fraction_min": min(primary_prompt_values) if primary_prompt_values else None,
        "primary_prompt_fraction_max": max(primary_prompt_values) if primary_prompt_values else None,
        "primary_weakly_constrained_rows": sum(
            row["fit_status"] == "weakly_constrained_statistics_limited_final_source_fit"
            for row in primary_rows
        ),
        "primary_boundary_rows": sum(
            row["fit_status"] == "boundary_statistics_limited_final_source_fit"
            for row in primary_rows
        ),
        "fit_model": (
            "Poisson binned signal-window fit with sideband-scaled background fixed and "
            "official-2024-MC prompt/feeddown signal templates mixed by f_prompt."
        ),
        "zero_data_bin_policy": (
            "No prompt fraction is assigned to bins with zero selected signal-window data; "
            "carry them as zero-yield/upper-limit or combine-before-promotion bins."
        ),
        "promotion_note": (
            "The 14 primary rows with selected signal-window data are final-source fit "
            "candidates but remain statistics-limited and should be reviewed before writing "
            "strict correction-stack prompt_fraction fields."
        ),
    }
    return fit_rows, overlay_rows, summary


def build_note_table(fit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [row for row in fit_rows if row["observable"] == PRIMARY_OBSERVABLE]
    output: list[dict[str, Any]] = []
    for row in rows:
        if row.get("prompt_fraction", "") == "":
            interval = ""
            treatment = "no prompt fraction assigned; use zero-yield/upper-limit or combine-before-promotion treatment"
        else:
            interval = (
                f"[{float(row['prompt_fraction_interval_low']):.3f}, "
                f"{float(row['prompt_fraction_interval_high']):.3f}]"
            )
            treatment = str(row["promotion_recommendation"])
        output.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "selected_signal_window_entries": row["data_signal_entries"],
                "sideband_scaled_entries": row["data_sideband_scaled_entries"],
                "fitted_signal_yield": row.get("fitted_signal_yield", ""),
                "prompt_fraction": row.get("prompt_fraction", ""),
                "prompt_fraction_profile_interval": interval,
                "fit_state": row["fit_status"],
                "table_treatment": treatment,
            }
        )
    return output


def draw_dashboard(fit_rows: list[dict[str, Any]]) -> None:
    try:
        import ROOT  # type: ignore
    except Exception as exc:  # pragma: no cover - optional plotting backend
        print(f"Skipping dashboard plot because ROOT import failed: {exc}", file=sys.stderr)
        return

    ROOT.gROOT.SetBatch(True)
    ROOT.gStyle.SetOptStat(0)
    rows = [row for row in fit_rows if row["observable"] == PRIMARY_OBSERVABLE]
    rows.sort(key=lambda row: (row["photon_direction_label"], row["pt_range_GeV"], row["y_range"]))
    n_bins = len(rows)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    canvas = ROOT.TCanvas("c_final_dls3d_prompt_fraction", "final DLS3D prompt fraction", 1800, 1300)
    canvas.SetLeftMargin(0.07)
    canvas.SetRightMargin(0.05)
    canvas.SetTopMargin(0.12)
    canvas.SetBottomMargin(0.08)
    frame = ROOT.TH2D(
        "frame",
        ";f_{prompt};",
        10,
        -0.62,
        1.38,
        n_bins + 2,
        0.0,
        n_bins + 2.0,
    )
    frame.GetYaxis().SetLabelSize(0.0)
    frame.GetYaxis().SetTickLength(0.0)
    frame.GetXaxis().SetTitleSize(0.035)
    frame.GetXaxis().SetLabelSize(0.032)
    frame.Draw()

    objects: list[Any] = []
    for x_value, style in [(0.0, 2), (1.0, 2)]:
        line = ROOT.TLine(x_value, 0.4, x_value, n_bins + 0.6)
        line.SetLineColor(ROOT.kGray + 2)
        line.SetLineStyle(style)
        line.Draw("SAME")
        objects.append(line)

    text = ROOT.TLatex()
    text.SetTextFont(42)
    text.SetTextSize(0.017)
    text.SetTextAlign(12)
    header = ROOT.TLatex()
    header.SetTextFont(42)
    header.SetTextSize(0.019)
    header.SetTextAlign(12)
    header.DrawLatex(-0.60, n_bins + 1.15, "Final bin")
    header.DrawLatex(1.05, n_bins + 1.15, "N sig")
    header.DrawLatex(1.19, n_bins + 1.15, "fit state")
    objects.extend([text, header])

    status_short = {
        "blocked_no_selected_data_signal_entries": "zero data",
        "weakly_constrained_statistics_limited_final_source_fit": "weak",
        "boundary_statistics_limited_final_source_fit": "boundary",
        "statistics_limited_final_source_fit_available": "stat-limited",
        "final_source_prompt_fraction_fit_available": "fit",
    }
    status_color = {
        "blocked_no_selected_data_signal_entries": ROOT.kGray,
        "weakly_constrained_statistics_limited_final_source_fit": ROOT.kOrange - 2,
        "boundary_statistics_limited_final_source_fit": ROOT.kAzure - 9,
        "statistics_limited_final_source_fit_available": ROOT.kTeal - 7,
        "final_source_prompt_fraction_fit_available": ROOT.kTeal - 7,
    }

    for index, row in enumerate(rows):
        y = n_bins - index
        status = str(row["fit_status"])
        color = status_color.get(status, ROOT.kAzure - 9)
        label = str(row["bin_id"])
        text.SetTextColor(ROOT.kBlack)
        text.DrawLatex(-0.60, y, label)
        text.DrawLatex(1.06, y, f"{float(row['data_signal_entries']):.0f}")
        text.DrawLatex(1.19, y, status_short.get(status, status.replace("_", " ")))

        if row.get("prompt_fraction", "") == "":
            box = ROOT.TBox(-0.045, y - 0.27, 0.0, y + 0.27)
            box.SetFillColor(color)
            box.SetLineColor(ROOT.kGray + 2)
            box.Draw("SAME")
            objects.append(box)
            continue

        fraction = float(row["prompt_fraction"])
        interval_low = float(row["prompt_fraction_interval_low"])
        interval_high = float(row["prompt_fraction_interval_high"])
        box = ROOT.TBox(0.0, y - 0.27, fraction, y + 0.27)
        box.SetFillColor(color)
        box.SetLineColor(ROOT.kBlue + 2)
        box.Draw("SAME")
        err_line = ROOT.TLine(interval_low, y, interval_high, y)
        err_line.SetLineColor(ROOT.kBlack)
        err_line.SetLineWidth(2)
        err_line.Draw("SAME")
        for x_value in (interval_low, interval_high):
            cap = ROOT.TLine(x_value, y - 0.12, x_value, y + 0.12)
            cap.SetLineColor(ROOT.kBlack)
            cap.SetLineWidth(2)
            cap.Draw("SAME")
            objects.append(cap)
        marker = ROOT.TMarker(fraction, y, 20)
        marker.SetMarkerSize(0.8)
        marker.SetMarkerColor(ROOT.kBlack)
        marker.Draw("SAME")
        objects.extend([box, err_line, marker])

    title = ROOT.TLatex()
    title.SetNDC(True)
    title.SetTextFont(42)
    title.SetTextSize(0.028)
    title.SetTextAlign(22)
    title.DrawLatex(0.50, 0.965, "Final-source DLS3D prompt-fraction fits")
    subtitle = ROOT.TLatex()
    subtitle.SetNDC(True)
    subtitle.SetTextFont(42)
    subtitle.SetTextSize(0.018)
    subtitle.SetTextAlign(22)
    subtitle.DrawLatex(0.50, 0.935, "Primary observable: log_{10}(DLS3D); sideband-scaled background fixed in the signal-window fit")
    objects.extend([title, subtitle])

    canvas.SaveAs(str(OUT_DASHBOARD))


def main() -> None:
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fit_rows, overlay_rows, summary = build_outputs()
    note_table_rows = build_note_table(fit_rows)
    write_csv(OUT_FIT_CSV, FIT_COLUMNS, fit_rows)
    write_csv(OUT_NOTE_TABLE_CSV, NOTE_TABLE_COLUMNS, note_table_rows)
    write_csv(OUT_OVERLAY_CSV, OVERLAY_COLUMNS, overlay_rows)
    draw_dashboard(fit_rows)
    if OUT_DASHBOARD.exists():
        summary["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    summary["fit_csv_sha256"] = sha256(OUT_FIT_CSV)
    summary["primary_note_table_csv_sha256"] = sha256(OUT_NOTE_TABLE_CSV)
    summary["overlay_csv_sha256"] = sha256(OUT_OVERLAY_CSV)
    OUT_SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
