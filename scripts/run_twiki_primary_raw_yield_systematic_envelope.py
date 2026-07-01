#!/usr/bin/env python3
"""Freeze the full-primary constrained raw-yield policy and run refit variations.

Nominal policy:
  - full Twiki primary D0 skim merged mass histograms
  - global D0 double-Gaussian shape from the stabilization audit
  - fixed signal mean/widths/fraction in every final bin
  - no explicit swapped component in the central value
  - exponential combinatorial background over 1.70-2.00 GeV

The script writes a frozen central raw-yield table plus a systematic envelope
from shape, mass-range, binning, swapped-component, and background variations.
It does not modify the final correction stack by itself.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)
ROOT.gErrorIgnoreLevel = ROOT.kWarning
ROOT.RooMsgService.instance().setGlobalKillBelow(ROOT.RooFit.WARNING)


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PRIMARY_DIR = (
    WORKDIR
    / "master_agent"
    / "twiki_primary_skim_probe_2026-06-26"
    / "remote_outputs"
    / "primary_rdf_nominal_full20"
)
DEFAULT_HIST_ROOT = PRIMARY_DIR / "raw_yield_merged_mass_histograms.root"
DEFAULT_BASELINE_CSV = PRIMARY_DIR / "raw_yield_roofit_workspace_summary.csv"
DEFAULT_STABILIZATION_SUMMARY = (
    NOTE_DIR
    / "twiki_primary_raw_yield_fit_stabilization"
    / "twiki_primary_raw_yield_fit_stabilization_summary.json"
)
DEFAULT_AN_TARGETS = NOTE_DIR / "paper_systematic_uncertainty_targets.csv"
DEFAULT_OUTPUT_DIR = NOTE_DIR / "twiki_primary_raw_yield_systematic_envelope"

D0_MASS = 1.86484
FULL_MASS_LOW = 1.70
FULL_MASS_HIGH = 2.00

VARIATION_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "variation_label",
    "variation_group",
    "is_nominal",
    "mass_low_GeV",
    "mass_high_GeV",
    "rebin_factor",
    "background_model",
    "shape_source",
    "mean_mode",
    "include_swapped_component",
    "entries",
    "fit_status",
    "fit_covariance_quality",
    "usable_for_envelope",
    "signal_yield",
    "signal_yield_stat_unc",
    "relative_stat_uncertainty_percent",
    "an_total_stat_percent",
    "ratio_to_an_total_stat",
    "swapped_yield",
    "background_yield",
    "signal_mean_GeV",
    "sigma1_MeV",
    "sigma2_MeV",
    "signal_fraction",
    "background_parameter_1",
    "background_parameter_2",
    "chi2_ndof",
    "delta_yield_vs_nominal",
    "delta_yield_vs_nominal_percent",
    "delta_yield_vs_nominal_stat",
    "plot_path",
    "notes",
]

POLICY_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "entries",
    "frozen_policy_label",
    "central_raw_yield",
    "central_raw_yield_stat_unc",
    "relative_stat_uncertainty_percent",
    "an_total_stat_percent",
    "ratio_to_an_total_stat",
    "raw_yield_systematic_envelope_abs",
    "raw_yield_systematic_envelope_rel_percent",
    "envelope_over_stat_unc",
    "max_up_variation_label",
    "max_down_variation_label",
    "usable_variations",
    "failed_variations",
    "fit_status",
    "fit_covariance_quality",
    "promotion_status",
    "next_required_action",
]


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR))
    except ValueError:
        return str(path)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: csv_value(row.get(key, "")) for key in columns})


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def csv_value(value: Any) -> Any:
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return f"{value:.12g}"
    if isinstance(value, bool):
        return str(value).lower()
    return value


def as_float(value: Any, default: float = math.nan) -> float:
    try:
        out = float(value)
    except Exception:
        return default
    return out if math.isfinite(out) else default


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def arglist(*items: Any) -> Any:
    out = ROOT.RooArgList()
    for item in items:
        out.add(item)
    return out


def safe_ratio(numerator: float, denominator: float) -> float:
    if not math.isfinite(numerator) or not math.isfinite(denominator) or denominator == 0.0:
        return math.nan
    return numerator / denominator


def relative_stat_percent(yield_value: float, stat_unc: float) -> float:
    if yield_value <= 0.0 or not math.isfinite(yield_value) or not math.isfinite(stat_unc):
        return math.nan
    return 100.0 * stat_unc / yield_value


def load_baseline(path: Path) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for row in read_csv(path):
        enriched: dict[str, Any] = dict(row)
        for key in [
            "selected_candidates",
            "fit_covariance_quality",
            "signal_yield",
            "signal_yield_stat_unc",
            "swapped_yield",
            "background_yield",
        ]:
            if key in enriched:
                enriched[key] = as_float(enriched[key])
        rows[row["bin_id"]] = enriched
    return rows


def load_an_total_stat(path: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    for row in read_csv(path):
        if row.get("source_name") == "Total Stat":
            out[row["bin_id"]] = as_float(row.get("relative_uncertainty_percent"))
    return out


def load_histograms(path: Path) -> dict[str, Any]:
    root_file = ROOT.TFile.Open(str(path))
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open histogram ROOT file: {path}")
    out: dict[str, Any] = {}
    for key in root_file.GetListOfKeys():
        name = key.GetName()
        if name == "metadata_json":
            continue
        hist = root_file.Get(name)
        if hist:
            clone = hist.Clone(name)
            clone.SetDirectory(0)
            out[name] = clone
    root_file.Close()
    if not out:
        raise ValueError(f"no mass histograms found in {path}")
    return out


def load_shape_policy(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    shape = payload["shape_summary"]["global_shape"]
    median = payload["shape_summary"]["median_stable_baseline_shape"]
    return {
        "policy_id": "full_primary_global_shape_fixed_no_swap_v1",
        "policy_status": "frozen_for_systematic_envelope_not_promoted",
        "source_summary": rel(path),
        "global_shape": {
            "mean": float(shape["mean"]),
            "sigma1": float(shape["sigma1"]),
            "sigma2": float(shape["sigma2"]),
            "frac1": float(shape["frac1"]),
            "fit_status": shape["status"],
            "fit_covariance_quality": int(shape["covQual"]),
        },
        "median_shape": {
            "mean": float(median["mean"]),
            "sigma1": float(median["sigma1"]),
            "sigma2": float(median["sigma2"]),
            "frac1": float(median["frac1"]),
        },
        "nominal_shape": {"mean": D0_MASS, "sigma1": 0.010, "sigma2": 0.025, "frac1": 0.70},
        "central_model": {
            "shape_source": "global_shape",
            "mean_mode": "fixed",
            "include_swapped_component": False,
            "background_model": "exponential",
            "mass_low_GeV": FULL_MASS_LOW,
            "mass_high_GeV": FULL_MASS_HIGH,
            "rebin_factor": 1,
        },
    }


def make_variations(policy: dict[str, Any]) -> list[dict[str, Any]]:
    global_shape = policy["global_shape"]
    median_shape = policy["median_shape"]
    nominal_shape = policy["nominal_shape"]
    common = {
        "shape": global_shape,
        "shape_source": "global_shape",
        "mean_mode": "fixed",
        "include_swap": False,
        "swap_sigma": 0.040,
        "background": "exponential",
        "mass_low": FULL_MASS_LOW,
        "mass_high": FULL_MASS_HIGH,
        "rebin": 1,
    }
    variations = [
        {
            **common,
            "label": "nominal_global_fixed_exp_fullrange_rebin1",
            "group": "nominal",
            "is_nominal": True,
        },
        {
            **common,
            "label": "shape_global_floatmean_exp_fullrange",
            "group": "mass_scale",
            "is_nominal": False,
            "mean_mode": "narrow_float",
        },
        {
            **common,
            "label": "shape_median_fixed_exp_fullrange",
            "group": "signal_shape",
            "is_nominal": False,
            "shape": median_shape,
            "shape_source": "median_stable_baseline_shape",
        },
        {
            **common,
            "label": "shape_nominal_fixed_exp_fullrange",
            "group": "signal_shape",
            "is_nominal": False,
            "shape": nominal_shape,
            "shape_source": "nominal_d0_shape",
        },
        {
            **common,
            "label": "swap_global_fixed_broad_exp_fullrange",
            "group": "swapped_component",
            "is_nominal": False,
            "include_swap": True,
        },
        {
            **common,
            "label": "background_expquadratic_fullrange",
            "group": "background_model",
            "is_nominal": False,
            "background": "exp_quadratic",
        },
        {
            **common,
            "label": "range_global_fixed_exp_1p72_1p98",
            "group": "fit_range",
            "is_nominal": False,
            "mass_low": 1.72,
            "mass_high": 1.98,
        },
        {
            **common,
            "label": "range_global_fixed_exp_1p74_1p96",
            "group": "fit_range",
            "is_nominal": False,
            "mass_low": 1.74,
            "mass_high": 1.96,
        },
        {
            **common,
            "label": "binning_global_fixed_exp_rebin2",
            "group": "binning",
            "is_nominal": False,
            "rebin": 2,
        },
        {
            **common,
            "label": "binning_global_fixed_exp_rebin3",
            "group": "binning",
            "is_nominal": False,
            "rebin": 3,
        },
        {
            **common,
            "label": "binning_global_fixed_exp_rebin4",
            "group": "binning",
            "is_nominal": False,
            "rebin": 4,
        },
    ]
    return variations


def prepared_histogram(source: Any, variation: dict[str, Any], name: str) -> Any:
    hist = source.Clone(name + "_working")
    hist.SetDirectory(0)
    rebin = int(variation["rebin"])
    if rebin > 1:
        hist = hist.Rebin(rebin, name + "_rebinned")
        hist.SetDirectory(0)

    mass_low = float(variation["mass_low"])
    mass_high = float(variation["mass_high"])
    if abs(mass_low - hist.GetXaxis().GetXmin()) < 1.0e-9 and abs(mass_high - hist.GetXaxis().GetXmax()) < 1.0e-9:
        return hist

    width = float(hist.GetXaxis().GetBinWidth(1))
    bins = int(round((mass_high - mass_low) / width))
    if bins <= 0:
        raise ValueError(f"invalid mass range for {name}: {mass_low}-{mass_high}")
    cropped = ROOT.TH1D(name + "_cropped", hist.GetTitle(), bins, mass_low, mass_high)
    cropped.Sumw2()
    for index in range(1, cropped.GetNbinsX() + 1):
        center = float(cropped.GetXaxis().GetBinCenter(index))
        source_bin = int(hist.FindBin(center))
        cropped.SetBinContent(index, hist.GetBinContent(source_bin))
        cropped.SetBinError(index, hist.GetBinError(source_bin))
    cropped.SetDirectory(0)
    return cropped


def make_background(
    *,
    suffix: str,
    mass: Any,
    kind: str,
) -> tuple[Any, list[Any]]:
    if kind == "exponential":
        tau = ROOT.RooRealVar(f"tau_{suffix}", "exponential background slope", -3.0, -50.0, 50.0)
        return ROOT.RooExponential(f"background_{suffix}", "exponential background", mass, tau), [tau]
    if kind == "exp_quadratic":
        c1 = ROOT.RooRealVar(f"bg_c1_{suffix}", "positive background linear exponent", -1.0, -20.0, 20.0)
        c2 = ROOT.RooRealVar(f"bg_c2_{suffix}", "positive background quadratic exponent", 0.0, -20.0, 20.0)
        formula = (
            "exp(@1*((@0-1.86484)/0.15)"
            " + @2*((@0-1.86484)/0.15)*((@0-1.86484)/0.15))"
        )
        return ROOT.RooGenericPdf(
            f"background_{suffix}",
            "positive exponentiated quadratic background",
            formula,
            arglist(mass, c1, c2),
        ), [c1, c2]
    raise ValueError(f"unknown background model: {kind}")


def fit_one(
    *,
    bin_id: str,
    source_hist: Any,
    variation: dict[str, Any],
    baseline: dict[str, Any],
    an_stat: float,
    plot_dir: Path,
) -> dict[str, Any]:
    suffix = f"{bin_id}_{variation['label']}".replace("-", "_").replace(".", "p")
    hist = prepared_histogram(source_hist, variation, suffix)
    mass_low = float(variation["mass_low"])
    mass_high = float(variation["mass_high"])
    mass = ROOT.RooRealVar(f"mass_{suffix}", "m_{K#pi}", mass_low, mass_high, "GeV")
    data = ROOT.RooDataHist(f"data_obs_{suffix}", "Selected candidates", arglist(mass), hist)

    shape = variation["shape"]
    mean_value = float(shape["mean"])
    if variation["mean_mode"] == "narrow_float":
        mean = ROOT.RooRealVar(
            f"mean_{suffix}",
            "signal mean",
            mean_value,
            max(mass_low, mean_value - 0.008),
            min(mass_high, mean_value + 0.008),
        )
    else:
        mean = ROOT.RooRealVar(f"mean_{suffix}", "signal mean", mean_value)
        mean.setConstant(True)

    sigma1 = ROOT.RooRealVar(f"sigma1_{suffix}", "narrow width", float(shape["sigma1"]), 0.001, 0.100)
    sigma2 = ROOT.RooRealVar(f"sigma2_{suffix}", "wide width", float(shape["sigma2"]), 0.001, 0.200)
    frac1 = ROOT.RooRealVar(f"frac1_{suffix}", "narrow fraction", float(shape["frac1"]), 0.0, 1.0)
    sigma1.setConstant(True)
    sigma2.setConstant(True)
    frac1.setConstant(True)
    sig1 = ROOT.RooGaussian(f"signal_gaus1_{suffix}", "signal Gaussian 1", mass, mean, sigma1)
    sig2 = ROOT.RooGaussian(f"signal_gaus2_{suffix}", "signal Gaussian 2", mass, mean, sigma2)
    signal = ROOT.RooAddPdf(f"signal_{suffix}", "double Gaussian signal", arglist(sig1, sig2), arglist(frac1))
    background, bg_params = make_background(suffix=suffix, mass=mass, kind=str(variation["background"]))

    total = max(float(hist.Integral()), 1.0)
    max_yield = max(3.0 * total, 30.0)
    baseline_yield = as_float(baseline.get("signal_yield"), 0.25 * total)
    baseline_background = as_float(baseline.get("background_yield"), 0.70 * total)
    n_signal = ROOT.RooRealVar(
        f"n_signal_{suffix}",
        "signal yield",
        min(max(baseline_yield, 0.1), max_yield),
        0.0,
        max_yield,
    )
    n_background = ROOT.RooRealVar(
        f"n_background_{suffix}",
        "background yield",
        min(max(baseline_background, 0.1), max_yield),
        0.0,
        max_yield,
    )
    pdfs = arglist(signal, background)
    yields = arglist(n_signal, n_background)
    n_swapped = None
    swapped = None
    if variation["include_swap"]:
        swap_mean = ROOT.RooRealVar(f"swap_mean_{suffix}", "swapped mean", D0_MASS)
        swap_sigma = ROOT.RooRealVar(f"swap_sigma_{suffix}", "swapped width", float(variation["swap_sigma"]), 0.001, 0.200)
        swap_mean.setConstant(True)
        swap_sigma.setConstant(True)
        swapped = ROOT.RooGaussian(f"swapped_{suffix}", "fixed broad swapped component", mass, swap_mean, swap_sigma)
        baseline_swapped = as_float(baseline.get("swapped_yield"), 0.05 * total)
        n_swapped = ROOT.RooRealVar(
            f"n_swapped_{suffix}",
            "swapped yield",
            min(max(baseline_swapped, 0.0), max_yield),
            0.0,
            max_yield,
        )
        pdfs.add(swapped)
        yields.add(n_swapped)

    model = ROOT.RooAddPdf(f"model_{suffix}", "raw-yield model", pdfs, yields)
    fit_result = model.fitTo(
        data,
        ROOT.RooFit.Save(True),
        ROOT.RooFit.Extended(True),
        ROOT.RooFit.PrintLevel(-1),
        ROOT.RooFit.Warnings(False),
        ROOT.RooFit.Strategy(2),
        ROOT.RooFit.Minimizer("Minuit2", "migrad"),
    )
    status_code = int(fit_result.status()) if fit_result else 999
    fit_status = "converged" if status_code == 0 else f"fit_status_{status_code}"
    cov_quality = int(fit_result.covQual()) if fit_result else 0

    frame = mass.frame(ROOT.RooFit.Title(f"{bin_id} {variation['label']}"))
    data.plotOn(frame, ROOT.RooFit.Name(f"data_obs_plot_{suffix}"))
    model.plotOn(frame, ROOT.RooFit.Name(f"model_curve_{suffix}"))
    n_float = int(fit_result.floatParsFinal().getSize()) if fit_result else 0
    try:
        chi2_ndof = float(frame.chiSquare(f"model_curve_{suffix}", f"data_obs_plot_{suffix}", n_float))
    except Exception:
        chi2_ndof = math.nan

    plot_path = ""
    if variation["is_nominal"]:
        model.plotOn(
            frame,
            ROOT.RooFit.Components(f"background_{suffix}"),
            ROOT.RooFit.LineStyle(ROOT.kDashed),
            ROOT.RooFit.LineColor(ROOT.kGreen + 2),
        )
        if swapped is not None:
            model.plotOn(
                frame,
                ROOT.RooFit.Components(f"swapped_{suffix}"),
                ROOT.RooFit.LineStyle(ROOT.kDotted),
                ROOT.RooFit.LineColor(ROOT.kOrange + 7),
            )
        canvas = ROOT.TCanvas(f"c_{suffix}", f"c_{suffix}", 900, 700)
        frame.Draw()
        label = ROOT.TLatex()
        label.SetNDC(True)
        label.SetTextFont(42)
        label.SetTextSize(0.030)
        rel_stat = relative_stat_percent(float(n_signal.getVal()), float(n_signal.getError()))
        label.DrawLatex(0.14, 0.86, f"N_{{raw}} = {n_signal.getVal():.1f} #pm {n_signal.getError():.1f}")
        if math.isfinite(rel_stat):
            label.DrawLatex(0.14, 0.82, f"rel. stat = {rel_stat:.2f}%")
        label.DrawLatex(0.14, 0.78, f"status/covQual = {fit_status}/{cov_quality}")
        plot_dir.mkdir(parents=True, exist_ok=True)
        out = plot_dir / f"{bin_id}.frozen_policy_nominal.png"
        canvas.SaveAs(str(out))
        plot_path = rel(out)

    yield_value = float(n_signal.getVal())
    stat_unc = float(n_signal.getError())
    rel_stat = relative_stat_percent(yield_value, stat_unc)
    usable = (
        fit_status == "converged"
        and cov_quality >= 2
        and math.isfinite(yield_value)
        and yield_value > 0.0
        and math.isfinite(stat_unc)
        and stat_unc >= 0.0
    )
    return {
        "bin_id": bin_id,
        "topology": baseline.get("topology", ""),
        "photon_direction_label": baseline.get("photon_direction_label", ""),
        "pt_range_GeV": baseline.get("pt_range_GeV", ""),
        "y_range": baseline.get("y_range", ""),
        "variation_label": variation["label"],
        "variation_group": variation["group"],
        "is_nominal": bool(variation["is_nominal"]),
        "mass_low_GeV": mass_low,
        "mass_high_GeV": mass_high,
        "rebin_factor": int(variation["rebin"]),
        "background_model": variation["background"],
        "shape_source": variation["shape_source"],
        "mean_mode": variation["mean_mode"],
        "include_swapped_component": bool(variation["include_swap"]),
        "entries": float(hist.Integral()),
        "fit_status": fit_status,
        "fit_covariance_quality": cov_quality,
        "usable_for_envelope": usable,
        "signal_yield": yield_value,
        "signal_yield_stat_unc": stat_unc,
        "relative_stat_uncertainty_percent": rel_stat,
        "an_total_stat_percent": an_stat,
        "ratio_to_an_total_stat": safe_ratio(rel_stat, an_stat),
        "swapped_yield": float(n_swapped.getVal()) if n_swapped is not None else 0.0,
        "background_yield": float(n_background.getVal()),
        "signal_mean_GeV": float(mean.getVal()),
        "sigma1_MeV": 1000.0 * float(sigma1.getVal()),
        "sigma2_MeV": 1000.0 * float(sigma2.getVal()),
        "signal_fraction": float(frac1.getVal()),
        "background_parameter_1": float(bg_params[0].getVal()) if bg_params else "",
        "background_parameter_2": float(bg_params[1].getVal()) if len(bg_params) > 1 else "",
        "chi2_ndof": chi2_ndof,
        "delta_yield_vs_nominal": "",
        "delta_yield_vs_nominal_percent": "",
        "delta_yield_vs_nominal_stat": "",
        "plot_path": plot_path,
        "notes": "",
    }


def annotate_variation_deltas(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_bin: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_bin.setdefault(str(row["bin_id"]), []).append(row)
    for bin_rows in by_bin.values():
        nominal = next(row for row in bin_rows if row["is_nominal"])
        nominal_yield = as_float(nominal["signal_yield"])
        nominal_stat = as_float(nominal["signal_yield_stat_unc"])
        for row in bin_rows:
            delta = as_float(row["signal_yield"]) - nominal_yield
            row["delta_yield_vs_nominal"] = delta
            row["delta_yield_vs_nominal_percent"] = 100.0 * delta / nominal_yield if nominal_yield > 0.0 else math.nan
            row["delta_yield_vs_nominal_stat"] = safe_ratio(delta, nominal_stat)
    return rows


def build_policy_rows(rows: list[dict[str, Any]], policy_id: str) -> list[dict[str, Any]]:
    by_bin: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_bin.setdefault(str(row["bin_id"]), []).append(row)
    out = []
    for bin_id, bin_rows in by_bin.items():
        nominal = next(row for row in bin_rows if row["is_nominal"])
        nominal_yield = as_float(nominal["signal_yield"])
        nominal_stat = as_float(nominal["signal_yield_stat_unc"])
        usable_variations = [row for row in bin_rows if not row["is_nominal"] and row.get("usable_for_envelope") is True]
        failed_variations = [
            row
            for row in bin_rows
            if not row["is_nominal"] and not (row.get("usable_for_envelope") is True)
        ]
        deltas = [as_float(row["delta_yield_vs_nominal"]) for row in usable_variations]
        max_up = max([0.0] + deltas)
        max_down = min([0.0] + deltas)
        envelope_abs = max(abs(max_up), abs(max_down))
        up_label = ""
        down_label = ""
        if usable_variations:
            up_row = max(usable_variations, key=lambda row: as_float(row["delta_yield_vs_nominal"], -1.0e100))
            down_row = min(usable_variations, key=lambda row: as_float(row["delta_yield_vs_nominal"], 1.0e100))
            up_label = str(up_row["variation_label"]) if as_float(up_row["delta_yield_vs_nominal"]) > 0.0 else ""
            down_label = str(down_row["variation_label"]) if as_float(down_row["delta_yield_vs_nominal"]) < 0.0 else ""
        promotion_status = (
            "frozen_policy_ready_for_raw_yield_promotion_review"
            if nominal.get("fit_status") == "converged"
            and as_int(nominal.get("fit_covariance_quality"), 0) >= 3
            and len(failed_variations) == 0
            else "needs_manual_review_before_raw_yield_promotion"
        )
        out.append(
            {
                "bin_id": bin_id,
                "topology": nominal.get("topology", ""),
                "photon_direction_label": nominal.get("photon_direction_label", ""),
                "pt_range_GeV": nominal.get("pt_range_GeV", ""),
                "y_range": nominal.get("y_range", ""),
                "entries": nominal.get("entries", ""),
                "frozen_policy_label": policy_id,
                "central_raw_yield": nominal_yield,
                "central_raw_yield_stat_unc": nominal_stat,
                "relative_stat_uncertainty_percent": nominal.get("relative_stat_uncertainty_percent", ""),
                "an_total_stat_percent": nominal.get("an_total_stat_percent", ""),
                "ratio_to_an_total_stat": nominal.get("ratio_to_an_total_stat", ""),
                "raw_yield_systematic_envelope_abs": envelope_abs,
                "raw_yield_systematic_envelope_rel_percent": 100.0 * envelope_abs / nominal_yield if nominal_yield > 0.0 else math.nan,
                "envelope_over_stat_unc": safe_ratio(envelope_abs, nominal_stat),
                "max_up_variation_label": up_label,
                "max_down_variation_label": down_label,
                "usable_variations": len(usable_variations),
                "failed_variations": len(failed_variations),
                "fit_status": nominal.get("fit_status", ""),
                "fit_covariance_quality": nominal.get("fit_covariance_quality", ""),
                "promotion_status": promotion_status,
                "next_required_action": (
                    "Inspect nominal fit plots and envelope outliers, then promote central raw yield plus raw-yield model systematic."
                    if promotion_status.startswith("frozen_policy_ready")
                    else "Review failed or low-quality variations before promotion."
                ),
            }
        )
    return out


def median_finite(values: list[float]) -> float:
    finite = [value for value in values if math.isfinite(value)]
    return statistics.median(finite) if finite else math.nan


def summarize(policy_rows: list[dict[str, Any]], variation_rows: list[dict[str, Any]], args: argparse.Namespace, policy: dict[str, Any]) -> dict[str, Any]:
    rel_stats = [as_float(row["relative_stat_uncertainty_percent"]) for row in policy_rows]
    ratios = [as_float(row["ratio_to_an_total_stat"]) for row in policy_rows]
    envelopes = [as_float(row["raw_yield_systematic_envelope_rel_percent"]) for row in policy_rows]
    envelope_over_stat = [as_float(row["envelope_over_stat_unc"]) for row in policy_rows]
    nominal_ready = [
        row
        for row in policy_rows
        if row["fit_status"] == "converged" and as_int(row["fit_covariance_quality"], 0) >= 3
    ]
    failed_variation_rows = [
        row
        for row in variation_rows
        if not row["is_nominal"] and not (row.get("usable_for_envelope") is True)
    ]
    return {
        "status": "frozen_constrained_policy_systematic_envelope_complete_not_promoted",
        "policy": policy,
        "histogram_root": rel(args.hist_root),
        "histogram_root_sha256": sha256(args.hist_root),
        "baseline_csv": rel(args.baseline_csv),
        "baseline_csv_sha256": sha256(args.baseline_csv),
        "stabilization_summary": rel(args.stabilization_summary),
        "stabilization_summary_sha256": sha256(args.stabilization_summary),
        "an_targets": rel(args.an_targets),
        "an_targets_sha256": sha256(args.an_targets),
        "bins_total": len(policy_rows),
        "nominal_converged_covqual3_bins": len(nominal_ready),
        "nominal_bins_within_2x_an_total_stat": sum(1 for row in policy_rows if as_float(row["ratio_to_an_total_stat"]) <= 2.0),
        "nominal_bins_within_1p5x_an_total_stat": sum(1 for row in policy_rows if as_float(row["ratio_to_an_total_stat"]) <= 1.5),
        "nominal_median_relative_stat_percent": median_finite(rel_stats),
        "nominal_median_ratio_to_an_total_stat": median_finite(ratios),
        "median_raw_yield_syst_envelope_rel_percent": median_finite(envelopes),
        "max_raw_yield_syst_envelope_rel_percent": max([value for value in envelopes if math.isfinite(value)] or [math.nan]),
        "median_envelope_over_stat_unc": median_finite(envelope_over_stat),
        "max_envelope_over_stat_unc": max([value for value in envelope_over_stat if math.isfinite(value)] or [math.nan]),
        "variation_fits_total": len(variation_rows),
        "variation_fits_failed_or_excluded": len(failed_variation_rows),
        "failed_or_excluded_variations": [
            {
                "bin_id": row["bin_id"],
                "variation_label": row["variation_label"],
                "fit_status": row["fit_status"],
                "fit_covariance_quality": row["fit_covariance_quality"],
            }
            for row in failed_variation_rows
        ],
        "largest_envelope_bins": sorted(
            [
                {
                    "bin_id": row["bin_id"],
                    "central_raw_yield": as_float(row["central_raw_yield"]),
                    "raw_yield_systematic_envelope_rel_percent": as_float(row["raw_yield_systematic_envelope_rel_percent"]),
                    "envelope_over_stat_unc": as_float(row["envelope_over_stat_unc"]),
                    "max_up_variation_label": row["max_up_variation_label"],
                    "max_down_variation_label": row["max_down_variation_label"],
                }
                for row in policy_rows
            ],
            key=lambda row: row["raw_yield_systematic_envelope_rel_percent"],
            reverse=True,
        )[:6],
        "promotion_recommendation": (
            "Central raw yields are now frozen under a uniform constrained-shape policy. "
            "Review the nominal plots and largest envelope bins, then promote these yields "
            "with the raw-yield model envelope as the model systematic."
        ),
    }


def write_note(path: Path, summary: dict[str, Any], policy_rows: list[dict[str, Any]]) -> None:
    lines = [
        "# Frozen Full-Primary Raw-Yield Policy And Systematic Envelope",
        "",
        "Date: 2026-06-26",
        "",
        "## Frozen Policy",
        "",
        "The nominal raw-yield policy is `full_primary_global_shape_fixed_no_swap_v1`: a common",
        "double-Gaussian D0 shape from the combined full-primary histogram, fixed in every",
        "analysis bin, with a free exponential background and no explicit swapped component.",
        "",
        f"- mean: {summary['policy']['global_shape']['mean']:.6f} GeV",
        f"- sigma1: {1000.0 * summary['policy']['global_shape']['sigma1']:.3f} MeV",
        f"- sigma2: {1000.0 * summary['policy']['global_shape']['sigma2']:.3f} MeV",
        f"- narrow fraction: {summary['policy']['global_shape']['frac1']:.3f}",
        "",
        "## Envelope Result",
        "",
        f"- nominal converged/covQual 3 bins: {summary['nominal_converged_covqual3_bins']} / {summary['bins_total']}",
        f"- nominal bins within 2x AN Total Stat: {summary['nominal_bins_within_2x_an_total_stat']} / {summary['bins_total']}",
        f"- nominal median relative stat: {summary['nominal_median_relative_stat_percent']:.3g}%",
        f"- nominal median ratio to AN Total Stat: {summary['nominal_median_ratio_to_an_total_stat']:.3g}",
        f"- median raw-yield model envelope: {summary['median_raw_yield_syst_envelope_rel_percent']:.3g}%",
        f"- max raw-yield model envelope: {summary['max_raw_yield_syst_envelope_rel_percent']:.3g}%",
        f"- failed/excluded variation fits: {summary['variation_fits_failed_or_excluded']}",
        "",
        "## Largest Envelope Bins",
        "",
        "| bin | central yield | envelope | envelope/stat | up variation | down variation |",
        "|---|---:|---:|---:|---|---|",
    ]
    for row in summary["largest_envelope_bins"]:
        lines.append(
            "| `{bin_id}` | {yield_value:.4g} | {env:.3g}% | {env_stat:.3g} | `{up}` | `{down}` |".format(
                bin_id=row["bin_id"],
                yield_value=row["central_raw_yield"],
                env=row["raw_yield_systematic_envelope_rel_percent"],
                env_stat=row["envelope_over_stat_unc"],
                up=row["max_up_variation_label"],
                down=row["max_down_variation_label"],
            )
        )
    lines.extend(
        [
            "",
            "## Central Frozen Raw Yields",
            "",
            "| bin | yield | stat unc | rel stat | model envelope | status |",
            "|---|---:|---:|---:|---:|---|",
        ]
    )
    for row in policy_rows:
        lines.append(
            "| `{bin_id}` | {yield_value:.4g} | {stat:.3g} | {rel_stat:.3g}% | {env:.3g}% | {status} |".format(
                bin_id=row["bin_id"],
                yield_value=as_float(row["central_raw_yield"]),
                stat=as_float(row["central_raw_yield_stat_unc"]),
                rel_stat=as_float(row["relative_stat_uncertainty_percent"]),
                env=as_float(row["raw_yield_systematic_envelope_rel_percent"]),
                status=row["promotion_status"],
            )
        )
    lines.extend(
        [
            "",
            "## Promotion Interpretation",
            "",
            summary["promotion_recommendation"],
            "",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hist-root", type=Path, default=DEFAULT_HIST_ROOT)
    parser.add_argument("--baseline-csv", type=Path, default=DEFAULT_BASELINE_CSV)
    parser.add_argument("--stabilization-summary", type=Path, default=DEFAULT_STABILIZATION_SUMMARY)
    parser.add_argument("--an-targets", type=Path, default=DEFAULT_AN_TARGETS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    args.hist_root = args.hist_root if args.hist_root.is_absolute() else WORKDIR / args.hist_root
    args.baseline_csv = args.baseline_csv if args.baseline_csv.is_absolute() else WORKDIR / args.baseline_csv
    args.stabilization_summary = (
        args.stabilization_summary
        if args.stabilization_summary.is_absolute()
        else WORKDIR / args.stabilization_summary
    )
    args.an_targets = args.an_targets if args.an_targets.is_absolute() else WORKDIR / args.an_targets
    output_dir = args.output_dir if args.output_dir.is_absolute() else WORKDIR / args.output_dir

    baseline = load_baseline(args.baseline_csv)
    an_total_stat = load_an_total_stat(args.an_targets)
    histograms = load_histograms(args.hist_root)
    policy = load_shape_policy(args.stabilization_summary)
    variations = make_variations(policy)

    missing = sorted(set(histograms) - set(baseline))
    if missing:
        raise ValueError(f"histograms missing baseline rows: {missing}")

    plot_dir = output_dir / "plots"
    variation_rows: list[dict[str, Any]] = []
    bin_order = list(baseline)
    for bin_id in sorted(histograms, key=lambda name: bin_order.index(name) if name in baseline else name):
        hist = histograms[bin_id]
        base = baseline[bin_id]
        an_stat = an_total_stat.get(bin_id, math.nan)
        for variation in variations:
            variation_rows.append(
                fit_one(
                    bin_id=bin_id,
                    source_hist=hist,
                    variation=variation,
                    baseline=base,
                    an_stat=an_stat,
                    plot_dir=plot_dir,
                )
            )
    variation_rows = annotate_variation_deltas(variation_rows)
    policy_rows = build_policy_rows(variation_rows, policy["policy_id"])
    summary = summarize(policy_rows, variation_rows, args, policy)

    variation_csv = output_dir / "twiki_primary_raw_yield_systematic_variations.csv"
    policy_csv = output_dir / "twiki_primary_raw_yield_frozen_policy.csv"
    policy_json = output_dir / "twiki_primary_raw_yield_frozen_policy.json"
    summary_json = output_dir / "twiki_primary_raw_yield_systematic_envelope_summary.json"
    note_md = output_dir / "twiki_primary_raw_yield_systematic_envelope_note.md"

    write_csv(variation_csv, variation_rows, VARIATION_COLUMNS)
    write_csv(policy_csv, policy_rows, POLICY_COLUMNS)
    write_json(policy_json, policy)
    summary.update(
        {
            "variation_csv": rel(variation_csv),
            "variation_csv_sha256": sha256(variation_csv),
            "policy_csv": rel(policy_csv),
            "policy_csv_sha256": sha256(policy_csv),
            "policy_json": rel(policy_json),
            "policy_json_sha256": sha256(policy_json),
            "note_md": rel(note_md),
        }
    )
    write_note(note_md, summary, policy_rows)
    summary["note_md_sha256"] = sha256(note_md)
    summary["summary_json"] = rel(summary_json)
    write_json(summary_json, summary)
    summary["summary_json_sha256"] = sha256(summary_json)
    write_json(summary_json, summary)

    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
