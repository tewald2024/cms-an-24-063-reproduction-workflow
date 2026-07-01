#!/usr/bin/env python3
"""Build a candidate Ngamma/HF-minus raw-yield threshold scan."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

import awkward as ak
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import uproot
from scipy.optimize import curve_fit


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_011_012"
DATA_ROOT = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "produced_skims" / "data_merged_d0_candidate_events.root"
PLUS_SCAN = DERIVED_DIR / "raw_yield_threshold_scan_summary.csv"
EMPTYBX_CUMULATIVE = WORKDIR / "plots" / "figure_009" / "figure_009_emptybx_hf_emax_cumulative.csv"

OUT_SCAN = DERIVED_DIR / "ngamma_hfminus_raw_yield_threshold_scan_summary.csv"
OUT_HIST = DERIVED_DIR / "ngamma_hfminus_raw_yield_threshold_scan_mass_histograms.csv"
OUT_METRICS = DERIVED_DIR / "ngamma_hfminus_threshold_scan_metrics.csv"
OUT_SUMMARY = DERIVED_DIR / "ngamma_hfminus_threshold_scan_summary.json"
OUT_DASHBOARD = PLOT_DIR / "ngamma_hfminus_threshold_scan_readiness_dashboard.png"

MASS_LOW = 1.70
MASS_HIGH = 2.00
MASS_BIN_WIDTH = 0.005
D0_MASS = 1.86484
HF_PLATEAU_FRACTION = 0.95
HF_MAX_EMPTYBX_TAIL_FRACTION = 0.015
NOMINAL_HF_MINUS_GEV = 8.6

SCAN_COLUMNS = [
    "figure_id",
    "derived_dataset",
    "source_root_url",
    "topology",
    "trigger_family",
    "trigger_branch",
    "hf_threshold_GeV",
    "pt_low_GeV",
    "pt_high_GeV",
    "y_low",
    "y_high",
    "selection_base",
    "mass_range_low_GeV",
    "mass_range_high_GeV",
    "mass_bin_width_GeV",
    "draw_candidates_no_hf_threshold",
    "selected_candidates_below_threshold",
    "signal_window_1p82_1p91_count",
    "fit_model",
    "fit_status",
    "fit_chi2_ndf",
    "fit_mean_GeV",
    "fit_sigma_GeV",
    "raw_yield_gaus",
    "raw_yield_gaus_unc_approx",
    "acceptance_status",
    "missing_for_cross_section",
]

HIST_COLUMNS = [
    "figure_id",
    "trigger_family",
    "hf_threshold_GeV",
    "pt_low_GeV",
    "pt_high_GeV",
    "y_low",
    "y_high",
    "mass_bin_low_GeV",
    "mass_bin_high_GeV",
    "raw_count",
]

METRIC_COLUMNS = [
    "component",
    "side",
    "pt_low_GeV",
    "pt_high_GeV",
    "y_low",
    "y_high",
    "hf_threshold_GeV",
    "fit_status",
    "fit_ok_for_decision",
    "raw_yield_gaus",
    "raw_yield_gaus_unc_approx",
    "raw_yield_significance",
    "max_fit_ok_raw_yield_in_bin",
    "raw_yield_fraction_of_bin_max",
    "selected_candidates_below_threshold",
    "draw_candidates_no_hf_threshold",
    "selected_fraction_vs_no_hf_threshold",
    "emptybx_tail_fraction_at_or_above_threshold",
    "passes_plateau_and_noise_guardrail",
]

REQUIRED_BRANCHES = [
    "selectedVtxFilter",
    "cscTightHalo2015Filter",
    "nVtx",
    "ZDCNgamma",
    "DpassCutNominal",
    "Dmass",
    "Dpt",
    "Dy",
    "isL1ZDCOr",
    "isL1ZDCXORJet8",
    "HFEMaxMinus",
]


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


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def fmt(value: object) -> object:
    if value is None:
        return ""
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return ""
    return value


def scan_configs() -> list[dict[str, object]]:
    rows = read_csv(PLUS_SCAN)
    seen: dict[tuple[str, str, str, str, str, str], dict[str, object]] = {}
    for row in rows:
        key = (
            row["figure_id"],
            row["trigger_family"],
            row["trigger_branch"],
            row["pt_low_GeV"],
            row["pt_high_GeV"],
            row["y_low"],
            row["y_high"],
        )
        seen[key] = {
            "figure_id": row["figure_id"],
            "trigger_family": row["trigger_family"],
            "trigger_branch": row["trigger_branch"],
            "pt_low_GeV": float(row["pt_low_GeV"]),
            "pt_high_GeV": float(row["pt_high_GeV"]),
            "y_low": float(row["y_low"]),
            "y_high": float(row["y_high"]),
        }
    return [seen[key] for key in sorted(seen)]


def scan_thresholds() -> list[float]:
    rows = read_csv(PLUS_SCAN)
    return sorted({float(row["hf_threshold_GeV"]) for row in rows})


def model_counts(x: np.ndarray, raw_yield: float, mean: float, sigma: float, log_bkg: float, slope: float) -> np.ndarray:
    gaussian_density = raw_yield / (sigma * math.sqrt(2.0 * math.pi)) * np.exp(-0.5 * ((x - mean) / sigma) ** 2)
    background_density = np.exp(log_bkg + slope * (x - D0_MASS))
    return (gaussian_density + background_density) * MASS_BIN_WIDTH


def fit_mass_hist(counts: np.ndarray, centers: np.ndarray) -> dict[str, object]:
    total = int(np.sum(counts))
    if total < 25:
        return {
            "fit_status": "-999",
            "fit_chi2_ndf": None,
            "fit_mean_GeV": None,
            "fit_sigma_GeV": None,
            "raw_yield_gaus": None,
            "raw_yield_gaus_unc_approx": None,
        }

    signal = counts[(centers >= 1.82) & (centers <= 1.91)].sum()
    side = counts[((centers >= 1.70) & (centers < 1.78)) | ((centers > 1.94) & (centers <= 2.00))].sum()
    seed_yield = max(1.0, float(signal - 0.6 * side))
    bkg_density = max(1.0, float(np.median(counts) / MASS_BIN_WIDTH))
    p0 = [seed_yield, D0_MASS, 0.012, math.log(bkg_density), -1.0]
    bounds = ([0.0, 1.84, 0.004, -8.0, -40.0], [max(10.0, total * 3.0), 1.89, 0.045, 14.0, 40.0])
    sigma_y = np.sqrt(counts + 1.0)
    try:
        popt, pcov = curve_fit(
            model_counts,
            centers,
            counts.astype(float),
            p0=p0,
            sigma=sigma_y,
            absolute_sigma=True,
            bounds=bounds,
            maxfev=50000,
        )
        expected = model_counts(centers, *popt)
        chi2 = float(np.sum(((counts - expected) / sigma_y) ** 2))
        ndf = max(1, len(counts) - len(popt))
        unc = float(math.sqrt(max(0.0, pcov[0, 0]))) if pcov.shape == (5, 5) else math.nan
        status = "0"
        if not np.isfinite(unc) or popt[0] <= 0 or popt[2] <= 0:
            status = "1"
        return {
            "fit_status": status,
            "fit_chi2_ndf": chi2 / ndf,
            "fit_mean_GeV": float(popt[1]),
            "fit_sigma_GeV": float(popt[2]),
            "raw_yield_gaus": float(popt[0]) if status == "0" else None,
            "raw_yield_gaus_unc_approx": unc if status == "0" else None,
        }
    except (RuntimeError, ValueError, FloatingPointError):
        return {
            "fit_status": "1",
            "fit_chi2_ndf": None,
            "fit_mean_GeV": None,
            "fit_sigma_GeV": None,
            "raw_yield_gaus": None,
            "raw_yield_gaus_unc_approx": None,
        }


def flatten_candidates() -> dict[str, np.ndarray]:
    root_file = uproot.open(DATA_ROOT)
    tree = root_file["Tree"]
    missing = [branch for branch in REQUIRED_BRANCHES if branch not in tree.keys()]
    if missing:
        raise ValueError(f"{rel(DATA_ROOT)} missing required branches: {missing}")
    arrays = tree.arrays(REQUIRED_BRANCHES, library="ak")
    event_base = arrays["selectedVtxFilter"] & arrays["cscTightHalo2015Filter"] & (arrays["nVtx"] <= 3)
    out: dict[str, np.ndarray] = {}
    for name in ["ZDCNgamma", "isL1ZDCOr", "isL1ZDCXORJet8", "HFEMaxMinus"]:
        broadcasted, _ = ak.broadcast_arrays(arrays[name], arrays["Dmass"])
        out[name] = ak.to_numpy(ak.flatten(broadcasted, axis=None))
    base_broadcasted, _ = ak.broadcast_arrays(event_base, arrays["Dmass"])
    out["event_base"] = ak.to_numpy(ak.flatten(base_broadcasted, axis=None))
    for name in ["DpassCutNominal", "Dmass", "Dpt", "Dy"]:
        out[name] = ak.to_numpy(ak.flatten(arrays[name], axis=None))
    out["tree_entries"] = np.array([tree.num_entries])
    return out


def selection_base_text(config: dict[str, object]) -> str:
    return (
        "(selectedVtxFilter && cscTightHalo2015Filter && nVtx<=3 && ZDCNgamma "
        "&& DpassCutNominal && Dmass>=1.70 && Dmass<=2.00) && "
        f"{config['trigger_branch']} && Dpt>={config['pt_low_GeV']:.1f} "
        f"&& Dpt<{config['pt_high_GeV']:.1f} && Dy>={config['y_low']:.1f} "
        f"&& Dy<{config['y_high']:.1f}"
    )


def build_scan() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    candidates = flatten_candidates()
    bins = np.arange(MASS_LOW, MASS_HIGH + MASS_BIN_WIDTH * 0.5, MASS_BIN_WIDTH)
    centers = 0.5 * (bins[:-1] + bins[1:])
    rows: list[dict[str, object]] = []
    hist_rows: list[dict[str, object]] = []
    thresholds = scan_thresholds()
    for config in scan_configs():
        base = (
            candidates["event_base"].astype(bool)
            & candidates["ZDCNgamma"].astype(bool)
            & candidates[str(config["trigger_branch"])].astype(bool)
            & candidates["DpassCutNominal"].astype(bool)
            & (candidates["Dmass"] >= MASS_LOW)
            & (candidates["Dmass"] <= MASS_HIGH)
            & (candidates["Dpt"] >= float(config["pt_low_GeV"]))
            & (candidates["Dpt"] < float(config["pt_high_GeV"]))
            & (candidates["Dy"] >= float(config["y_low"]))
            & (candidates["Dy"] < float(config["y_high"]))
        )
        no_hf = int(np.sum(base))
        for threshold in thresholds:
            selected = base & (candidates["HFEMaxMinus"] < threshold)
            masses = candidates["Dmass"][selected]
            counts, edges = np.histogram(masses, bins=bins)
            fit = fit_mass_hist(counts, centers)
            signal_window = int(np.sum((masses >= 1.82) & (masses <= 1.91)))
            for low, high, count in zip(edges[:-1], edges[1:], counts):
                hist_rows.append(
                    {
                        "figure_id": config["figure_id"],
                        "trigger_family": config["trigger_family"],
                        "hf_threshold_GeV": threshold,
                        "pt_low_GeV": config["pt_low_GeV"],
                        "pt_high_GeV": config["pt_high_GeV"],
                        "y_low": config["y_low"],
                        "y_high": config["y_high"],
                        "mass_bin_low_GeV": low,
                        "mass_bin_high_GeV": high,
                        "raw_count": int(count),
                    }
                )
            rows.append(
                {
                    "figure_id": config["figure_id"],
                    "derived_dataset": "ngamma_hfminus_raw_yield_threshold_scan_real_data",
                    "source_root_url": rel(DATA_ROOT),
                    "topology": "Ngamma",
                    "trigger_family": config["trigger_family"],
                    "trigger_branch": config["trigger_branch"],
                    "hf_threshold_GeV": threshold,
                    "pt_low_GeV": config["pt_low_GeV"],
                    "pt_high_GeV": config["pt_high_GeV"],
                    "y_low": config["y_low"],
                    "y_high": config["y_high"],
                    "selection_base": selection_base_text(config),
                    "mass_range_low_GeV": MASS_LOW,
                    "mass_range_high_GeV": MASS_HIGH,
                    "mass_bin_width_GeV": MASS_BIN_WIDTH,
                    "draw_candidates_no_hf_threshold": no_hf,
                    "selected_candidates_below_threshold": int(np.sum(selected)),
                    "signal_window_1p82_1p91_count": signal_window,
                    "fit_model": "gaus_plus_expo",
                    "fit_status": fit["fit_status"],
                    "fit_chi2_ndf": fmt(fit["fit_chi2_ndf"]),
                    "fit_mean_GeV": fmt(fit["fit_mean_GeV"]),
                    "fit_sigma_GeV": fmt(fit["fit_sigma_GeV"]),
                    "raw_yield_gaus": fmt(fit["raw_yield_gaus"]),
                    "raw_yield_gaus_unc_approx": fmt(fit["raw_yield_gaus_unc_approx"]),
                    "acceptance_status": "candidate_raw_yield_only_not_corrected_cross_section",
                    "missing_for_cross_section": (
                        "event_efficiency,d0_efficiency,trigger_correction,prescale_lumi_audit,"
                        "EMD_pileup,systematic_uncertainties"
                    ),
                }
            )
    return rows, hist_rows


def fnum(value: object) -> float:
    if value is None:
        return math.nan
    text = str(value).strip()
    if text == "":
        return math.nan
    return float(text)


def emptybx_minus_tail(threshold: float) -> float:
    rows = [
        row
        for row in read_csv(EMPTYBX_CUMULATIVE)
        if row["branch"] == "HFEMaxMinus" and float(row["bin_edge_threshold_GeV"]) <= threshold
    ]
    if not rows:
        return math.nan
    return float(rows[-1]["fraction_at_or_above"])


def build_metrics(scan_rows: list[dict[str, object]]) -> list[dict[str, object]]:
    grouped: dict[tuple[object, object, object, object], list[dict[str, object]]] = defaultdict(list)
    for row in scan_rows:
        grouped[(row["pt_low_GeV"], row["pt_high_GeV"], row["y_low"], row["y_high"])].append(row)
    metric_rows: list[dict[str, object]] = []
    for key, rows in sorted(grouped.items()):
        ok_yields = [fnum(row["raw_yield_gaus"]) for row in rows if str(row["fit_status"]) == "0" and fnum(row["raw_yield_gaus"]) > 0]
        max_yield = max(ok_yields) if ok_yields else math.nan
        for row in sorted(rows, key=lambda r: fnum(r["hf_threshold_GeV"])):
            raw_yield = fnum(row["raw_yield_gaus"])
            raw_unc = fnum(row["raw_yield_gaus_unc_approx"])
            fit_ok = str(row["fit_status"]) == "0" and raw_yield > 0
            fraction = raw_yield / max_yield if fit_ok and max_yield > 0 else math.nan
            selected = fnum(row["selected_candidates_below_threshold"])
            no_hf = fnum(row["draw_candidates_no_hf_threshold"])
            tail = emptybx_minus_tail(fnum(row["hf_threshold_GeV"]))
            metric_rows.append(
                {
                    "component": "hf_gap",
                    "side": "minus",
                    "pt_low_GeV": key[0],
                    "pt_high_GeV": key[1],
                    "y_low": key[2],
                    "y_high": key[3],
                    "hf_threshold_GeV": row["hf_threshold_GeV"],
                    "fit_status": row["fit_status"],
                    "fit_ok_for_decision": bool(fit_ok),
                    "raw_yield_gaus": raw_yield if fit_ok else "",
                    "raw_yield_gaus_unc_approx": raw_unc if fit_ok else "",
                    "raw_yield_significance": raw_yield / raw_unc if fit_ok and raw_unc > 0 else "",
                    "max_fit_ok_raw_yield_in_bin": max_yield if not math.isnan(max_yield) else "",
                    "raw_yield_fraction_of_bin_max": fraction if not math.isnan(fraction) else "",
                    "selected_candidates_below_threshold": selected,
                    "draw_candidates_no_hf_threshold": no_hf,
                    "selected_fraction_vs_no_hf_threshold": selected / no_hf if no_hf > 0 else "",
                    "emptybx_tail_fraction_at_or_above_threshold": tail,
                    "passes_plateau_and_noise_guardrail": bool(
                        fit_ok and fraction >= HF_PLATEAU_FRACTION and tail <= HF_MAX_EMPTYBX_TAIL_FRACTION
                    ),
                }
            )
    return metric_rows


def bin_label(row: dict[str, object]) -> str:
    return f"{float(row['pt_low_GeV']):g}-{float(row['pt_high_GeV']):g} GeV, y {float(row['y_low']):g} to {float(row['y_high']):g}"


def make_dashboard(scan_rows: list[dict[str, object]], metric_rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(14, 9), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 0.95])
    ax_low = fig.add_subplot(gs[0, 0])
    ax_high = fig.add_subplot(gs[0, 1])
    ax_counts = fig.add_subplot(gs[1, 0])
    ax_text = fig.add_subplot(gs[1, 1])

    low = sorted(
        [row for row in scan_rows if row["figure_id"] == "011"],
        key=lambda row: fnum(row["hf_threshold_GeV"]),
    )
    x_low = np.array([fnum(row["hf_threshold_GeV"]) for row in low])
    y_low = np.array([fnum(row["raw_yield_gaus"]) for row in low])
    e_low = np.array([fnum(row["raw_yield_gaus_unc_approx"]) for row in low])
    mask_low = np.isfinite(y_low)
    ax_low.errorbar(
        x_low[mask_low],
        y_low[mask_low],
        yerr=e_low[mask_low],
        marker="o",
        color="#287c8e",
        ecolor="#95c2cc",
        linewidth=2,
        capsize=3,
    )
    ax_low.axvline(NOMINAL_HF_MINUS_GEV, color="#333333", linestyle="--", linewidth=1.1, label="nominal 8.6 GeV")
    ax_low.axvspan(5.5, 15.0, color="#e9c46a", alpha=0.16, label="stored systematic span")
    ax_low.set_title("Mirror Figure 011 Ngamma/HF-minus raw-yield scan")
    ax_low.set_xlabel("HF-minus threshold [GeV]")
    ax_low.set_ylabel("diagnostic D0 yield")
    ax_low.grid(alpha=0.25)
    ax_low.legend(frameon=False, fontsize=8)

    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in metric_rows:
        if float(row["pt_low_GeV"]) >= 5.0:
            grouped[bin_label(row)].append(row)
    colors = plt.cm.tab10(np.linspace(0, 1, max(1, len(grouped))))
    for color, (label, rows) in zip(colors, sorted(grouped.items())):
        rows.sort(key=lambda row: fnum(row["hf_threshold_GeV"]))
        xs = np.array([fnum(row["hf_threshold_GeV"]) for row in rows])
        ys = np.array([fnum(row["raw_yield_fraction_of_bin_max"]) for row in rows])
        mask = np.isfinite(ys)
        if mask.any():
            ax_high.plot(xs[mask], ys[mask], marker="o", linewidth=1.5, markersize=4, label=label, color=color)
    ax_high.axhline(HF_PLATEAU_FRACTION, color="#333333", linestyle="--", linewidth=1.0, label="plateau guardrail")
    ax_high.axvline(NOMINAL_HF_MINUS_GEV, color="#333333", linestyle=":", linewidth=1.1)
    ax_high.set_ylim(0.45, 1.08)
    ax_high.set_title("Mirror Figure 012 fitted-bin plateau diagnostic")
    ax_high.set_xlabel("HF-minus threshold [GeV]")
    ax_high.set_ylabel("raw yield / fitted-bin max")
    ax_high.grid(alpha=0.25)
    ax_high.legend(frameon=False, fontsize=7)

    labels = ["scan rows", "fit-ok rows", "guardrail-pass", "low-pT rows", "high-pT rows"]
    values = [
        summary["scan_rows"],
        summary["fit_ok_rows"],
        summary["guardrail_pass_rows"],
        summary["figure011_rows"],
        summary["figure012_rows"],
    ]
    ax_counts.bar(np.arange(len(labels)), values, color=["#4c9f70", "#4c9f70", "#d6a23a", "#5b7fa3", "#5b7fa3"])
    ax_counts.set_title("Mirror-scan coverage")
    ax_counts.set_xticks(np.arange(len(labels)), labels, rotation=20, ha="right")
    ax_counts.set_ylabel("rows")
    ax_counts.grid(axis="y", alpha=0.25)
    for idx, value in enumerate(values):
        ax_counts.text(idx, value + 1.0, str(value), ha="center", va="bottom", fontsize=9)

    ax_text.axis("off")
    lines = [
        "Ngamma/HF-minus threshold scan",
        "",
        f"Source entries: {summary['data_tree_entries']}",
        f"Threshold points: {summary['unique_thresholds']}",
        f"Scan rows: {summary['scan_rows']}",
        f"Mass histogram rows: {summary['mass_histogram_rows']}",
        f"Fit-ok rows: {summary['fit_ok_rows']}",
        f"Guardrail-pass rows: {summary['guardrail_pass_rows']}",
        f"Nominal 8.6 GeV fit-ok rows: {summary['nominal_fit_ok_rows']}",
        "",
        "Interpretation:",
        "- Mirror raw-yield sidecar now exists locally.",
        "- This is still candidate raw-yield only.",
        "- Corrected cross-section propagation remains blocked.",
        "",
        "Still needed:",
        "- final efficiencies and trigger/lumi",
        "- prompt fraction, EMD, systematic refits",
        "- corrected threshold-point propagation",
    ]
    ax_text.text(0.02, 0.98, "\n".join(lines), va="top", ha="left", fontsize=10, family="monospace", linespacing=1.25)

    fig.suptitle("Ngamma/HF-minus Threshold-Scan Readiness", fontsize=18, fontweight="bold")
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def build_summary(scan_rows: list[dict[str, object]], hist_rows: list[dict[str, object]], metric_rows: list[dict[str, object]]) -> dict[str, object]:
    fit_ok_rows = [row for row in metric_rows if str(row["fit_ok_for_decision"]) == "True"]
    guardrail_rows = [row for row in metric_rows if str(row["passes_plateau_and_noise_guardrail"]) == "True"]
    nominal_rows = [row for row in metric_rows if abs(float(row["hf_threshold_GeV"]) - NOMINAL_HF_MINUS_GEV) < 1.0e-9]
    return {
        "accepted_scope_requested": (
            "Candidate Ngamma/HF-minus raw-yield threshold scan; not a corrected "
            "cross-section threshold scan or final systematic."
        ),
        "scan_csv": rel(OUT_SCAN),
        "mass_histogram_csv": rel(OUT_HIST),
        "metrics_csv": rel(OUT_METRICS),
        "dashboard_png": rel(OUT_DASHBOARD),
        "source_data_root": rel(DATA_ROOT),
        "source_plus_scan_template": rel(PLUS_SCAN),
        "source_emptybx_cumulative": rel(EMPTYBX_CUMULATIVE),
        "data_root_sha256": sha256(DATA_ROOT),
        "plus_scan_sha256": sha256(PLUS_SCAN),
        "emptybx_cumulative_sha256": sha256(EMPTYBX_CUMULATIVE),
        "data_tree_entries": int(flatten_candidates()["tree_entries"][0]),
        "scan_rows": len(scan_rows),
        "mass_histogram_rows": len(hist_rows),
        "metric_rows": len(metric_rows),
        "figure011_rows": sum(row["figure_id"] == "011" for row in scan_rows),
        "figure012_rows": sum(row["figure_id"] == "012" for row in scan_rows),
        "unique_thresholds": len({float(row["hf_threshold_GeV"]) for row in scan_rows}),
        "thresholds_GeV": sorted({float(row["hf_threshold_GeV"]) for row in scan_rows}),
        "fit_ok_rows": len(fit_ok_rows),
        "guardrail_pass_rows": len(guardrail_rows),
        "nominal_threshold_GeV": NOMINAL_HF_MINUS_GEV,
        "nominal_fit_ok_rows": sum(str(row["fit_ok_for_decision"]) == "True" for row in nominal_rows),
        "nominal_guardrail_pass_rows": sum(str(row["passes_plateau_and_noise_guardrail"]) == "True" for row in nominal_rows),
        "promotion_status": "candidate_raw_yield_sidecar_not_corrected_cross_section",
        "remaining_blockers": [
            "final event and D0 efficiencies for threshold variants",
            "trigger and luminosity/prescale propagation",
            "prompt fraction, EMD pileup, and systematic refit propagation",
            "corrected cross-section stack for all threshold points",
        ],
    }


def main() -> None:
    scan_rows, hist_rows = build_scan()
    metric_rows = build_metrics(scan_rows)
    write_csv(OUT_SCAN, SCAN_COLUMNS, scan_rows)
    write_csv(OUT_HIST, HIST_COLUMNS, hist_rows)
    write_csv(OUT_METRICS, METRIC_COLUMNS, metric_rows)
    summary = build_summary(scan_rows, hist_rows, metric_rows)
    make_dashboard(scan_rows, metric_rows, summary)
    summary["scan_csv_sha256"] = sha256(OUT_SCAN)
    summary["mass_histogram_csv_sha256"] = sha256(OUT_HIST)
    summary["metrics_csv_sha256"] = sha256(OUT_METRICS)
    summary["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
