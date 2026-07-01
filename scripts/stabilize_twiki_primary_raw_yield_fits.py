#!/usr/bin/env python3
"""Audit stabilized raw-yield fits for the full Twiki primary D0 skim package.

The full-primary RDataFrame pass fixed the candidate-statistics problem, but the
per-bin analytic RooFit model still floats too many shape parameters in a few
bins.  This script refits the already merged mass histograms with constrained
shape variants, compares their statistical precision to the AN Total Stat rows,
and writes a review package.  It deliberately does not promote any raw yields.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)
ROOT.RooMsgService.instance().setGlobalKillBelow(ROOT.RooFit.WARNING)


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
DEFAULT_PRIMARY_DIR = (
    WORKDIR
    / "master_agent"
    / "twiki_primary_skim_probe_2026-06-26"
    / "remote_outputs"
    / "primary_rdf_nominal_full20"
)
DEFAULT_HIST_ROOT = DEFAULT_PRIMARY_DIR / "raw_yield_merged_mass_histograms.root"
DEFAULT_BASELINE_CSV = DEFAULT_PRIMARY_DIR / "raw_yield_roofit_workspace_summary.csv"
DEFAULT_AN_TARGETS = NOTE_DIR / "paper_systematic_uncertainty_targets.csv"
DEFAULT_OUTPUT_DIR = NOTE_DIR / "twiki_primary_raw_yield_fit_stabilization"

MASS_LOW = 1.70
MASS_HIGH = 2.00
D0_MASS = 1.86484
SIGNAL_HALF_WIDTH = 0.025
SIDEBAND_GAP = 0.015

AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "entries",
    "variant_label",
    "variant_role",
    "fit_status",
    "fit_covariance_quality",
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
    "tau",
    "chi2_ndof",
    "sideband_yield",
    "sideband_stat_unc",
    "delta_yield_vs_baseline",
    "delta_yield_vs_baseline_stat",
    "delta_yield_vs_sideband",
    "delta_yield_vs_sideband_stat",
    "plot_path",
    "recommendation",
    "notes",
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


def load_baseline(path: Path) -> dict[str, dict[str, Any]]:
    rows = {}
    for row in read_csv(path):
        enriched: dict[str, Any] = dict(row)
        for key in [
            "selected_candidates",
            "fit_covariance_quality",
            "signal_yield",
            "signal_yield_stat_unc",
            "swapped_yield",
            "background_yield",
            "signal_mean_GeV",
            "sigma1_MeV",
            "sigma2_MeV",
            "signal_fraction",
            "chi2_ndof",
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


def root_histograms(path: Path) -> dict[str, Any]:
    root_file = ROOT.TFile.Open(str(path))
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open histogram ROOT file: {path}")
    out: dict[str, Any] = {}
    for key in root_file.GetListOfKeys():
        name = key.GetName()
        if name == "metadata_json":
            continue
        hist = root_file.Get(name)
        if not hist:
            continue
        cloned = hist.Clone(name)
        cloned.SetDirectory(0)
        out[name] = cloned
    root_file.Close()
    if not out:
        raise ValueError(f"no mass histograms found in {path}")
    return out


def safe_ratio(numerator: float, denominator: float) -> float:
    if not math.isfinite(numerator) or not math.isfinite(denominator) or denominator == 0.0:
        return math.nan
    return numerator / denominator


def relative_stat_percent(yield_value: float, stat_unc: float) -> float:
    if not math.isfinite(yield_value) or yield_value <= 0.0 or not math.isfinite(stat_unc):
        return math.nan
    return 100.0 * stat_unc / yield_value


def sideband_counting(hist: Any) -> dict[str, float]:
    signal_low = D0_MASS - SIGNAL_HALF_WIDTH
    signal_high = D0_MASS + SIGNAL_HALF_WIDTH
    sideband_inner_low = signal_low - SIDEBAND_GAP
    sideband_inner_high = signal_high + SIDEBAND_GAP
    signal_count = 0.0
    sideband_count = 0.0
    for index in range(1, hist.GetNbinsX() + 1):
        center = float(hist.GetXaxis().GetBinCenter(index))
        content = float(hist.GetBinContent(index))
        if signal_low <= center < signal_high:
            signal_count += content
        elif MASS_LOW <= center < sideband_inner_low or sideband_inner_high <= center <= MASS_HIGH:
            sideband_count += content
    signal_width = signal_high - signal_low
    sideband_width = max((sideband_inner_low - MASS_LOW) + (MASS_HIGH - sideband_inner_high), 1.0e-12)
    scale = signal_width / sideband_width
    background = scale * sideband_count
    raw_yield = max(signal_count - background, 0.0)
    stat_unc = math.sqrt(signal_count + scale * scale * sideband_count)
    return {
        "signal_window_count": signal_count,
        "sideband_count": sideband_count,
        "sideband_scale": scale,
        "sideband_background": background,
        "yield": raw_yield,
        "stat_unc": stat_unc,
    }


def stable_baseline_shape(baseline: dict[str, dict[str, Any]]) -> dict[str, float]:
    selected = []
    for row in baseline.values():
        yield_value = as_float(row.get("signal_yield"))
        stat_unc = as_float(row.get("signal_yield_stat_unc"))
        rel_unc = safe_ratio(stat_unc, yield_value)
        if (
            row.get("fit_status") == "converged"
            and as_int(row.get("fit_covariance_quality"), 0) >= 3
            and math.isfinite(rel_unc)
            and rel_unc < 0.25
        ):
            selected.append(row)
    if not selected:
        return {"mean": D0_MASS, "sigma1": 0.010, "sigma2": 0.025, "frac1": 0.70}
    return {
        "mean": statistics.median(as_float(row["signal_mean_GeV"]) for row in selected),
        "sigma1": statistics.median(as_float(row["sigma1_MeV"]) for row in selected) / 1000.0,
        "sigma2": statistics.median(as_float(row["sigma2_MeV"]) for row in selected) / 1000.0,
        "frac1": statistics.median(as_float(row["signal_fraction"]) for row in selected),
    }


def fit_combined_shape(histograms: dict[str, Any], fallback: dict[str, float]) -> dict[str, Any]:
    combined = None
    for hist in histograms.values():
        if combined is None:
            combined = hist.Clone("combined_full_primary_mass")
            combined.SetDirectory(0)
        else:
            combined.Add(hist)
    if combined is None:
        return {"status": "missing_histograms", "covQual": 0, **fallback}

    mass = ROOT.RooRealVar("global_mass", "m_{K#pi}", MASS_LOW, MASS_HIGH, "GeV")
    data = ROOT.RooDataHist("global_data_obs", "combined selected candidates", arglist(mass), combined)
    mean = ROOT.RooRealVar("global_mean", "shared signal mean", fallback["mean"], 1.84, 1.89)
    sigma1 = ROOT.RooRealVar("global_sigma1", "narrow width", fallback["sigma1"], 0.003, 0.035)
    sigma2 = ROOT.RooRealVar("global_sigma2", "wide width", fallback["sigma2"], 0.006, 0.080)
    frac1 = ROOT.RooRealVar("global_frac1", "narrow fraction", fallback["frac1"], 0.05, 0.95)
    sig1 = ROOT.RooGaussian("global_signal_gaus1", "signal Gaussian 1", mass, mean, sigma1)
    sig2 = ROOT.RooGaussian("global_signal_gaus2", "signal Gaussian 2", mass, mean, sigma2)
    signal = ROOT.RooAddPdf("global_signal", "double Gaussian signal", arglist(sig1, sig2), arglist(frac1))
    tau = ROOT.RooRealVar("global_tau", "background slope", -3.0, -50.0, 50.0)
    background = ROOT.RooExponential("global_background", "combinatorial background", mass, tau)
    total = max(float(combined.Integral()), 1.0)
    n_signal = ROOT.RooRealVar("global_n_signal", "signal yield", 0.2 * total, 0.0, 2.0 * total)
    n_background = ROOT.RooRealVar("global_n_background", "background yield", 0.8 * total, 0.0, 2.0 * total)
    model = ROOT.RooAddPdf(
        "global_model",
        "global signal plus exponential background",
        arglist(signal, background),
        arglist(n_signal, n_background),
    )
    result = model.fitTo(
        data,
        ROOT.RooFit.Save(True),
        ROOT.RooFit.Extended(True),
        ROOT.RooFit.PrintLevel(-1),
        ROOT.RooFit.Warnings(False),
        ROOT.RooFit.Strategy(2),
        ROOT.RooFit.Minimizer("Minuit2", "migrad"),
    )
    status = int(result.status()) if result else 999
    cov_quality = int(result.covQual()) if result else 0
    if status != 0 or cov_quality < 2:
        return {
            "status": f"fallback_global_status_{status}",
            "covQual": cov_quality,
            **fallback,
        }
    return {
        "status": "converged",
        "covQual": cov_quality,
        "mean": float(mean.getVal()),
        "sigma1": float(sigma1.getVal()),
        "sigma2": float(sigma2.getVal()),
        "frac1": float(frac1.getVal()),
        "signal_yield": float(n_signal.getVal()),
        "signal_yield_stat_unc": float(n_signal.getError()),
        "entries": float(combined.Integral()),
    }


def make_variants(global_shape: dict[str, float], median_shape: dict[str, float]) -> list[dict[str, Any]]:
    return [
        {
            "label": "global_shape_fixed_no_swap",
            "role": "primary_stabilized_candidate",
            "shape": global_shape,
            "mean_mode": "fixed",
            "include_swap": False,
            "swap_sigma": 0.040,
        },
        {
            "label": "global_shape_float_mean_no_swap",
            "role": "mass_scale_crosscheck",
            "shape": global_shape,
            "mean_mode": "narrow_float",
            "include_swap": False,
            "swap_sigma": 0.040,
        },
        {
            "label": "global_shape_fixed_broad_swap",
            "role": "swapped_component_crosscheck",
            "shape": global_shape,
            "mean_mode": "fixed",
            "include_swap": True,
            "swap_sigma": 0.040,
        },
        {
            "label": "median_shape_fixed_no_swap",
            "role": "baseline_median_shape_crosscheck",
            "shape": median_shape,
            "mean_mode": "fixed",
            "include_swap": False,
            "swap_sigma": 0.040,
        },
        {
            "label": "nominal_shape_fixed_no_swap",
            "role": "nominal_d0_shape_crosscheck",
            "shape": {"mean": D0_MASS, "sigma1": 0.010, "sigma2": 0.025, "frac1": 0.70},
            "mean_mode": "fixed",
            "include_swap": False,
            "swap_sigma": 0.040,
        },
    ]


def fit_variant(
    hist: Any,
    *,
    bin_id: str,
    variant: dict[str, Any],
    plot_dir: Path,
    baseline: dict[str, Any],
    sideband: dict[str, float],
    an_stat: float,
) -> dict[str, Any]:
    suffix = f"{bin_id}_{variant['label']}".replace("-", "_").replace(".", "p")
    mass = ROOT.RooRealVar(f"mass_{suffix}", "m_{K#pi}", MASS_LOW, MASS_HIGH, "GeV")
    data = ROOT.RooDataHist(f"data_obs_{suffix}", "Selected candidates", arglist(mass), hist)
    shape = variant["shape"]

    mean_value = float(shape["mean"])
    if variant["mean_mode"] == "narrow_float":
        mean = ROOT.RooRealVar(
            f"mean_{suffix}",
            "signal mean",
            mean_value,
            max(1.84, mean_value - 0.008),
            min(1.89, mean_value + 0.008),
        )
    else:
        mean = ROOT.RooRealVar(f"mean_{suffix}", "signal mean", mean_value)
        mean.setConstant(True)

    sigma1 = ROOT.RooRealVar(
        f"sigma1_{suffix}",
        "narrow Gaussian width",
        float(shape["sigma1"]),
        0.001,
        0.100,
    )
    sigma2 = ROOT.RooRealVar(
        f"sigma2_{suffix}",
        "wide Gaussian width",
        float(shape["sigma2"]),
        0.001,
        0.200,
    )
    frac1 = ROOT.RooRealVar(
        f"frac1_{suffix}",
        "narrow Gaussian fraction",
        float(shape["frac1"]),
        0.0,
        1.0,
    )
    sigma1.setConstant(True)
    sigma2.setConstant(True)
    frac1.setConstant(True)

    sig1 = ROOT.RooGaussian(f"signal_gaus1_{suffix}", "signal Gaussian 1", mass, mean, sigma1)
    sig2 = ROOT.RooGaussian(f"signal_gaus2_{suffix}", "signal Gaussian 2", mass, mean, sigma2)
    signal = ROOT.RooAddPdf(f"signal_{suffix}", "double Gaussian signal", arglist(sig1, sig2), arglist(frac1))

    tau = ROOT.RooRealVar(f"tau_{suffix}", "exponential background slope", -3.0, -50.0, 50.0)
    background = ROOT.RooExponential(f"background_{suffix}", "combinatorial background", mass, tau)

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
    if variant["include_swap"]:
        swap_mean = ROOT.RooRealVar(f"swap_mean_{suffix}", "swapped mean", D0_MASS)
        swap_sigma = ROOT.RooRealVar(
            f"swap_sigma_{suffix}",
            "swapped width",
            float(variant["swap_sigma"]),
            0.001,
            0.200,
        )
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

    model = ROOT.RooAddPdf(
        f"model_{suffix}",
        "stabilized signal plus exponential background",
        pdfs,
        yields,
    )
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

    frame = mass.frame(ROOT.RooFit.Title(f"{bin_id} {variant['label']}"))
    data.plotOn(frame, ROOT.RooFit.Name(f"data_obs_plot_{suffix}"))
    model.plotOn(frame, ROOT.RooFit.Name(f"model_curve_{suffix}"))
    n_float = int(fit_result.floatParsFinal().getSize()) if fit_result else 0
    try:
        chi2_ndof = float(frame.chiSquare(f"model_curve_{suffix}", f"data_obs_plot_{suffix}", n_float))
    except Exception:
        chi2_ndof = math.nan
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
    plot_path = plot_dir / f"{bin_id}.{variant['label']}.png"
    canvas.SaveAs(str(plot_path))

    yield_value = float(n_signal.getVal())
    stat_unc = float(n_signal.getError())
    baseline_yield = as_float(baseline.get("signal_yield"))
    baseline_unc = as_float(baseline.get("signal_yield_stat_unc"))
    side_yield = sideband["yield"]
    side_unc = sideband["stat_unc"]
    rel_percent = relative_stat_percent(yield_value, stat_unc)
    return {
        "bin_id": bin_id,
        "topology": baseline.get("topology", ""),
        "photon_direction_label": baseline.get("photon_direction_label", ""),
        "pt_range_GeV": baseline.get("pt_range_GeV", ""),
        "y_range": baseline.get("y_range", ""),
        "entries": float(hist.Integral()),
        "variant_label": variant["label"],
        "variant_role": variant["role"],
        "fit_status": fit_status,
        "fit_covariance_quality": cov_quality,
        "signal_yield": yield_value,
        "signal_yield_stat_unc": stat_unc,
        "relative_stat_uncertainty_percent": rel_percent,
        "an_total_stat_percent": an_stat,
        "ratio_to_an_total_stat": safe_ratio(rel_percent, an_stat),
        "swapped_yield": float(n_swapped.getVal()) if n_swapped is not None else 0.0,
        "background_yield": float(n_background.getVal()),
        "signal_mean_GeV": float(mean.getVal()),
        "sigma1_MeV": 1000.0 * float(sigma1.getVal()),
        "sigma2_MeV": 1000.0 * float(sigma2.getVal()),
        "signal_fraction": float(frac1.getVal()),
        "tau": float(tau.getVal()),
        "chi2_ndof": chi2_ndof,
        "sideband_yield": side_yield,
        "sideband_stat_unc": side_unc,
        "delta_yield_vs_baseline": yield_value - baseline_yield,
        "delta_yield_vs_baseline_stat": safe_ratio(yield_value - baseline_yield, math.hypot(stat_unc, baseline_unc)),
        "delta_yield_vs_sideband": yield_value - side_yield,
        "delta_yield_vs_sideband_stat": safe_ratio(yield_value - side_yield, math.hypot(stat_unc, side_unc)),
        "plot_path": rel(plot_path),
        "recommendation": "",
        "notes": "",
    }


def baseline_audit_row(
    bin_id: str,
    baseline: dict[str, Any],
    hist: Any,
    sideband: dict[str, float],
    an_stat: float,
) -> dict[str, Any]:
    yield_value = as_float(baseline.get("signal_yield"))
    stat_unc = as_float(baseline.get("signal_yield_stat_unc"))
    rel_percent = relative_stat_percent(yield_value, stat_unc)
    return {
        "bin_id": bin_id,
        "topology": baseline.get("topology", ""),
        "photon_direction_label": baseline.get("photon_direction_label", ""),
        "pt_range_GeV": baseline.get("pt_range_GeV", ""),
        "y_range": baseline.get("y_range", ""),
        "entries": float(hist.Integral()),
        "variant_label": "baseline_free_shape_with_swap",
        "variant_role": "current_full_primary_reference",
        "fit_status": baseline.get("fit_status", ""),
        "fit_covariance_quality": baseline.get("fit_covariance_quality", ""),
        "signal_yield": yield_value,
        "signal_yield_stat_unc": stat_unc,
        "relative_stat_uncertainty_percent": rel_percent,
        "an_total_stat_percent": an_stat,
        "ratio_to_an_total_stat": safe_ratio(rel_percent, an_stat),
        "swapped_yield": baseline.get("swapped_yield", ""),
        "background_yield": baseline.get("background_yield", ""),
        "signal_mean_GeV": baseline.get("signal_mean_GeV", ""),
        "sigma1_MeV": baseline.get("sigma1_MeV", ""),
        "sigma2_MeV": baseline.get("sigma2_MeV", ""),
        "signal_fraction": baseline.get("signal_fraction", ""),
        "tau": "",
        "chi2_ndof": baseline.get("chi2_ndof", ""),
        "sideband_yield": sideband["yield"],
        "sideband_stat_unc": sideband["stat_unc"],
        "delta_yield_vs_baseline": 0.0,
        "delta_yield_vs_baseline_stat": 0.0,
        "delta_yield_vs_sideband": yield_value - sideband["yield"],
        "delta_yield_vs_sideband_stat": safe_ratio(
            yield_value - sideband["yield"], math.hypot(stat_unc, sideband["stat_unc"])
        ),
        "plot_path": baseline.get("plot_path", ""),
        "recommendation": "",
        "notes": "Original full-primary independent RooFit model.",
    }


def sideband_audit_row(
    bin_id: str,
    baseline: dict[str, Any],
    hist: Any,
    sideband: dict[str, float],
    an_stat: float,
) -> dict[str, Any]:
    yield_value = sideband["yield"]
    stat_unc = sideband["stat_unc"]
    rel_percent = relative_stat_percent(yield_value, stat_unc)
    baseline_yield = as_float(baseline.get("signal_yield"))
    baseline_unc = as_float(baseline.get("signal_yield_stat_unc"))
    return {
        "bin_id": bin_id,
        "topology": baseline.get("topology", ""),
        "photon_direction_label": baseline.get("photon_direction_label", ""),
        "pt_range_GeV": baseline.get("pt_range_GeV", ""),
        "y_range": baseline.get("y_range", ""),
        "entries": float(hist.Integral()),
        "variant_label": "sideband_counting_xcheck",
        "variant_role": "nonparametric_crosscheck",
        "fit_status": "counting",
        "fit_covariance_quality": "",
        "signal_yield": yield_value,
        "signal_yield_stat_unc": stat_unc,
        "relative_stat_uncertainty_percent": rel_percent,
        "an_total_stat_percent": an_stat,
        "ratio_to_an_total_stat": safe_ratio(rel_percent, an_stat),
        "swapped_yield": 0.0,
        "background_yield": sideband["sideband_background"],
        "signal_mean_GeV": D0_MASS,
        "sigma1_MeV": "",
        "sigma2_MeV": "",
        "signal_fraction": "",
        "tau": "",
        "chi2_ndof": "",
        "sideband_yield": yield_value,
        "sideband_stat_unc": stat_unc,
        "delta_yield_vs_baseline": yield_value - baseline_yield,
        "delta_yield_vs_baseline_stat": safe_ratio(yield_value - baseline_yield, math.hypot(stat_unc, baseline_unc)),
        "delta_yield_vs_sideband": 0.0,
        "delta_yield_vs_sideband_stat": 0.0,
        "plot_path": "",
        "recommendation": "",
        "notes": (
            f"Signal window +/-{1000.0 * SIGNAL_HALF_WIDTH:.0f} MeV, "
            f"sideband gap {1000.0 * SIDEBAND_GAP:.0f} MeV."
        ),
    }


def recommended_row(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    candidates = []
    for row in rows:
        if row["variant_label"] in {"baseline_free_shape_with_swap", "sideband_counting_xcheck"}:
            continue
        if row.get("fit_status") != "converged":
            continue
        if as_int(row.get("fit_covariance_quality"), 0) < 2:
            continue
        rel_stat = as_float(row.get("relative_stat_uncertainty_percent"))
        chi2 = as_float(row.get("chi2_ndof"))
        if not math.isfinite(rel_stat) or rel_stat <= 0.0:
            continue
        if math.isfinite(chi2) and chi2 > 2.5:
            continue
        candidates.append(row)
    if not candidates:
        return None

    role_rank = {
        "primary_stabilized_candidate": 0,
        "mass_scale_crosscheck": 1,
        "swapped_component_crosscheck": 2,
        "baseline_median_shape_crosscheck": 3,
        "nominal_d0_shape_crosscheck": 4,
    }

    def key(row: dict[str, Any]) -> tuple[float, float, float]:
        ratio = as_float(row.get("ratio_to_an_total_stat"), 999.0)
        role = float(role_rank.get(str(row.get("variant_role")), 9))
        delta_side = abs(as_float(row.get("delta_yield_vs_sideband_stat"), 0.0))
        return (max(ratio, 0.0), role, delta_side)

    return sorted(candidates, key=key)[0]


def annotate_recommendations(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_bin: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_bin.setdefault(str(row["bin_id"]), []).append(row)
    for bin_rows in by_bin.values():
        chosen = recommended_row(bin_rows)
        if chosen is None:
            for row in bin_rows:
                row["recommendation"] = "needs_manual_review_no_constrained_fit_candidate"
            continue
        for row in bin_rows:
            if row is chosen:
                row["recommendation"] = "recommended_stabilized_fit_for_review"
                row["notes"] = "Best converged constrained-shape candidate by AN-stat ratio and fit quality."
            elif row["variant_label"] == "baseline_free_shape_with_swap":
                row["recommendation"] = "baseline_reference_not_recommended_if_warning_or_loose"
            elif row["variant_label"] == "sideband_counting_xcheck":
                row["recommendation"] = "crosscheck_only"
            else:
                row["recommendation"] = "alternative_stabilized_fit_crosscheck"
    return rows


def median_finite(values: list[float]) -> float:
    finite = [value for value in values if math.isfinite(value)]
    return statistics.median(finite) if finite else math.nan


def summarize(rows: list[dict[str, Any]], shape_summary: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    baseline_rows = [row for row in rows if row["variant_label"] == "baseline_free_shape_with_swap"]
    recommended = [row for row in rows if row.get("recommendation") == "recommended_stabilized_fit_for_review"]
    warning_bins = [
        row["bin_id"]
        for row in baseline_rows
        if row.get("fit_status") != "converged" or as_int(row.get("fit_covariance_quality"), 0) < 3
    ]
    recommended_warning_bins = [row for row in recommended if row["bin_id"] in warning_bins]
    baseline_ratios = [as_float(row.get("ratio_to_an_total_stat")) for row in baseline_rows]
    recommended_ratios = [as_float(row.get("ratio_to_an_total_stat")) for row in recommended]
    baseline_rel = [as_float(row.get("relative_stat_uncertainty_percent")) for row in baseline_rows]
    recommended_rel = [as_float(row.get("relative_stat_uncertainty_percent")) for row in recommended]
    return {
        "status": "fit_stabilization_audit_complete_not_promoted",
        "histogram_root": rel(args.hist_root),
        "histogram_root_sha256": sha256(args.hist_root),
        "baseline_summary_csv": rel(args.baseline_csv),
        "baseline_summary_csv_sha256": sha256(args.baseline_csv),
        "an_targets_csv": rel(args.an_targets),
        "an_targets_csv_sha256": sha256(args.an_targets),
        "shape_summary": shape_summary,
        "bins_total": len(baseline_rows),
        "baseline_fit_warning_or_covqual_bins": warning_bins,
        "baseline_fit_warning_or_covqual_bins_count": len(warning_bins),
        "warning_bins_with_recommended_constrained_fit": len(recommended_warning_bins),
        "recommended_bins": len(recommended),
        "baseline_median_relative_stat_percent": median_finite(baseline_rel),
        "recommended_median_relative_stat_percent": median_finite(recommended_rel),
        "baseline_median_ratio_to_an_total_stat": median_finite(baseline_ratios),
        "recommended_median_ratio_to_an_total_stat": median_finite(recommended_ratios),
        "baseline_bins_within_2x_an_total_stat": sum(1 for row in baseline_rows if as_float(row.get("ratio_to_an_total_stat")) <= 2.0),
        "recommended_bins_within_2x_an_total_stat": sum(1 for row in recommended if as_float(row.get("ratio_to_an_total_stat")) <= 2.0),
        "baseline_bins_within_1p5x_an_total_stat": sum(1 for row in baseline_rows if as_float(row.get("ratio_to_an_total_stat")) <= 1.5),
        "recommended_bins_within_1p5x_an_total_stat": sum(1 for row in recommended if as_float(row.get("ratio_to_an_total_stat")) <= 1.5),
        "remaining_recommended_bins_above_2x_an": [
            {
                "bin_id": row["bin_id"],
                "variant_label": row["variant_label"],
                "relative_stat_uncertainty_percent": as_float(row.get("relative_stat_uncertainty_percent")),
                "an_total_stat_percent": as_float(row.get("an_total_stat_percent")),
                "ratio_to_an_total_stat": as_float(row.get("ratio_to_an_total_stat")),
                "entries": as_float(row.get("entries")),
            }
            for row in recommended
            if as_float(row.get("ratio_to_an_total_stat")) > 2.0
        ],
        "promotion_recommendation": (
            "Do not auto-promote. Use this package as the model-stability review layer, "
            "then freeze a chosen constrained-shape policy and rerun systematic fit variations."
        ),
    }


def write_note(path: Path, summary: dict[str, Any], recommended_rows: list[dict[str, Any]]) -> None:
    lines = [
        "# Full-Primary Raw-Yield Fit Stabilization Audit",
        "",
        "Date: 2026-06-26",
        "",
        "## Result",
        "",
        "The full-primary histograms were refit with constrained D0 peak-shape variants.",
        "This is a review package, not a raw-yield promotion.",
        "",
        "Key numbers:",
        "",
        f"- baseline warning/covQual bins: {summary['baseline_fit_warning_or_covqual_bins_count']} / {summary['bins_total']}",
        (
            "- warning bins with a recommended constrained fit: "
            f"{summary['warning_bins_with_recommended_constrained_fit']} / "
            f"{summary['baseline_fit_warning_or_covqual_bins_count']}"
        ),
        f"- baseline median rel. stat: {summary['baseline_median_relative_stat_percent']:.3g}%",
        f"- recommended median rel. stat: {summary['recommended_median_relative_stat_percent']:.3g}%",
        f"- baseline median ratio to AN Total Stat: {summary['baseline_median_ratio_to_an_total_stat']:.3g}",
        f"- recommended median ratio to AN Total Stat: {summary['recommended_median_ratio_to_an_total_stat']:.3g}",
        (
            "- recommended bins within 2x AN Total Stat: "
            f"{summary['recommended_bins_within_2x_an_total_stat']} / {summary['recommended_bins']}"
        ),
        "",
        "## Common Shape",
        "",
        f"- global fit status: {summary['shape_summary']['global_shape']['status']}",
        f"- global covQual: {summary['shape_summary']['global_shape']['covQual']}",
        f"- mean: {summary['shape_summary']['global_shape']['mean']:.6f} GeV",
        f"- sigma1: {1000.0 * summary['shape_summary']['global_shape']['sigma1']:.3f} MeV",
        f"- sigma2: {1000.0 * summary['shape_summary']['global_shape']['sigma2']:.3f} MeV",
        f"- fraction: {summary['shape_summary']['global_shape']['frac1']:.3f}",
        "",
        "## Recommended Constrained-Fit Candidates",
        "",
        "| bin | entries | variant | yield | stat unc | rel stat | AN Total Stat | ratio | status |",
        "|---|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in recommended_rows:
        lines.append(
            "| `{bin_id}` | {entries:.0f} | `{variant}` | {yield_value:.3g} | {stat:.3g} | "
            "{rel:.3g}% | {an:.3g}% | {ratio:.3g} | {status}/{cov} |".format(
                bin_id=row["bin_id"],
                entries=as_float(row.get("entries")),
                variant=row["variant_label"],
                yield_value=as_float(row.get("signal_yield")),
                stat=as_float(row.get("signal_yield_stat_unc")),
                rel=as_float(row.get("relative_stat_uncertainty_percent")),
                an=as_float(row.get("an_total_stat_percent")),
                ratio=as_float(row.get("ratio_to_an_total_stat")),
                status=row.get("fit_status", ""),
                cov=row.get("fit_covariance_quality", ""),
            )
        )
    if summary["remaining_recommended_bins_above_2x_an"]:
        lines.extend(
            [
                "",
                "## Still Above 2x AN Total Stat",
                "",
            ]
        )
        for item in summary["remaining_recommended_bins_above_2x_an"]:
            lines.append(
                "- `{bin_id}`: {rel:.3g}% vs AN {an:.3g}% "
                "(ratio {ratio:.3g}, entries {entries:.0f})".format(
                    bin_id=item["bin_id"],
                    rel=item["relative_stat_uncertainty_percent"],
                    an=item["an_total_stat_percent"],
                    ratio=item["ratio_to_an_total_stat"],
                    entries=item["entries"],
                )
            )
    lines.extend(
        [
            "",
            "## Promotion Interpretation",
            "",
            summary["promotion_recommendation"],
            "",
            "The next promotion gate is to freeze the constrained-shape policy, inspect the",
            "plots for the recommended rows, and then run the raw-yield systematic refit",
            "envelope around that policy.",
            "",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hist-root", type=Path, default=DEFAULT_HIST_ROOT)
    parser.add_argument("--baseline-csv", type=Path, default=DEFAULT_BASELINE_CSV)
    parser.add_argument("--an-targets", type=Path, default=DEFAULT_AN_TARGETS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    args.hist_root = args.hist_root if args.hist_root.is_absolute() else WORKDIR / args.hist_root
    args.baseline_csv = args.baseline_csv if args.baseline_csv.is_absolute() else WORKDIR / args.baseline_csv
    args.an_targets = args.an_targets if args.an_targets.is_absolute() else WORKDIR / args.an_targets
    output_dir = args.output_dir if args.output_dir.is_absolute() else WORKDIR / args.output_dir

    baseline = load_baseline(args.baseline_csv)
    an_total_stat = load_an_total_stat(args.an_targets)
    histograms = root_histograms(args.hist_root)

    missing_baseline = sorted(set(histograms) - set(baseline))
    if missing_baseline:
        raise ValueError(f"histograms missing baseline rows: {missing_baseline}")

    median_shape = stable_baseline_shape(baseline)
    global_shape = fit_combined_shape(histograms, median_shape)
    variants = make_variants(global_shape, median_shape)
    shape_summary = {
        "median_stable_baseline_shape": median_shape,
        "global_shape": global_shape,
        "variants": [
            {
                "label": row["label"],
                "role": row["role"],
                "include_swap": row["include_swap"],
                "mean_mode": row["mean_mode"],
            }
            for row in variants
        ],
    }

    rows: list[dict[str, Any]] = []
    plot_dir = output_dir / "plots"
    for bin_id in sorted(histograms, key=lambda name: list(baseline).index(name) if name in baseline else name):
        hist = histograms[bin_id]
        base = baseline[bin_id]
        an_stat = an_total_stat.get(bin_id, math.nan)
        sideband = sideband_counting(hist)
        rows.append(baseline_audit_row(bin_id, base, hist, sideband, an_stat))
        rows.append(sideband_audit_row(bin_id, base, hist, sideband, an_stat))
        for variant in variants:
            rows.append(
                fit_variant(
                    hist,
                    bin_id=bin_id,
                    variant=variant,
                    plot_dir=plot_dir,
                    baseline=base,
                    sideband=sideband,
                    an_stat=an_stat,
                )
            )

    rows = annotate_recommendations(rows)
    summary = summarize(rows, shape_summary, args)

    audit_csv = output_dir / "twiki_primary_raw_yield_fit_stabilization_audit.csv"
    recommended_csv = output_dir / "twiki_primary_raw_yield_fit_stabilization_recommended.csv"
    summary_json = output_dir / "twiki_primary_raw_yield_fit_stabilization_summary.json"
    note_md = output_dir / "twiki_primary_raw_yield_fit_stabilization_note.md"
    write_csv(audit_csv, rows, AUDIT_COLUMNS)
    recommended_rows = [row for row in rows if row.get("recommendation") == "recommended_stabilized_fit_for_review"]
    write_csv(recommended_csv, recommended_rows, AUDIT_COLUMNS)
    summary["audit_csv"] = rel(audit_csv)
    summary["audit_csv_sha256"] = sha256(audit_csv)
    summary["recommended_csv"] = rel(recommended_csv)
    summary["recommended_csv_sha256"] = sha256(recommended_csv)
    summary["note_md"] = rel(note_md)
    write_json(summary_json, summary)
    write_note(note_md, summary, recommended_rows)
    summary["summary_json"] = rel(summary_json)
    write_json(summary_json, summary)

    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
