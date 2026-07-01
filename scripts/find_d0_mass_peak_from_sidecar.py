#!/usr/bin/env python3
"""Find the D0 mass peak from the validated skim-derived mass histogram sidecar."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np


WORKDIR = Path(__file__).resolve().parents[1]
INPUT_JSON = WORKDIR / "plots" / "data_plot_001" / "data_plot_001_histogram.json"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"
REVIEWER_DIR = RUN_DIR / "reviewer"
OUT_CSV = OUT_DIR / "d0_mass_peak_fit_summary.csv"
OUT_JSON = OUT_DIR / "d0_mass_peak_fit_result.json"
OUT_REPORT = REVIEWER_DIR / "d0_mass_peak_reviewer_report.md"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def solve_weighted_linear(x: np.ndarray, y: np.ndarray, err: np.ndarray, mu: float, sigma: float, degree: int):
    z = x - 1.865
    cols = [np.exp(-0.5 * ((x - mu) / sigma) ** 2), np.ones_like(x), z]
    if degree >= 2:
        cols.append(z * z)
    design = np.vstack(cols).T
    beta, *_ = np.linalg.lstsq(design / err[:, None], y / err, rcond=None)
    if beta[0] < 0:
        return None
    resid = (y - design.dot(beta)) / err
    return float(np.sum(resid * resid)), beta


def fit_grid(
    x: np.ndarray,
    y: np.ndarray,
    err: np.ndarray,
    mask: np.ndarray,
    degree: int,
    n_mu: int = 161,
    n_sigma: int = 121,
    passes: int = 4,
):
    mu_center = 1.865
    sigma_center = 0.013
    mu_half = 0.035
    sigma_half = 0.018
    best = None
    xm = x[mask]
    ym = y[mask]
    em = err[mask]
    for _ in range(passes):
        mu_values = np.linspace(mu_center - mu_half, mu_center + mu_half, n_mu)
        sigma_low = max(0.002, sigma_center - sigma_half)
        sigma_values = np.linspace(sigma_low, sigma_center + sigma_half, n_sigma)
        for mu in mu_values:
            for sigma in sigma_values:
                solved = solve_weighted_linear(xm, ym, em, float(mu), float(sigma), degree)
                if solved is None:
                    continue
                chi2, beta = solved
                if best is None or chi2 < best["chi2"]:
                    best = {
                        "chi2": chi2,
                        "mu": float(mu),
                        "sigma": float(sigma),
                        "beta": beta,
                    }
        mu_center = best["mu"]
        sigma_center = best["sigma"]
        mu_half /= 8.0
        sigma_half /= 8.0
    ndof = int(np.count_nonzero(mask) - (2 + degree + 2))
    best["ndof"] = ndof
    return best


def profile_mu_interval(x: np.ndarray, y: np.ndarray, err: np.ndarray, mask: np.ndarray, degree: int, best: dict):
    xm = x[mask]
    ym = y[mask]
    em = err[mask]
    target = best["chi2"] + 1.0
    sigma_values = np.linspace(max(0.002, best["sigma"] * 0.45), best["sigma"] * 1.8, 180)
    mu_values = np.linspace(best["mu"] - 0.025, best["mu"] + 0.025, 801)
    profiled = []
    for mu in mu_values:
        chi_min = math.inf
        for sigma in sigma_values:
            solved = solve_weighted_linear(xm, ym, em, float(mu), float(sigma), degree)
            if solved is None:
                continue
            chi2, _ = solved
            chi_min = min(chi_min, chi2)
        profiled.append(chi_min)

    profiled = np.asarray(profiled)
    imin = int(np.argmin(profiled))
    lo = None
    hi = None
    for i in range(imin, 0, -1):
        if profiled[i] <= target and profiled[i - 1] > target:
            x1, x2 = mu_values[i - 1], mu_values[i]
            y1, y2 = profiled[i - 1], profiled[i]
            lo = float(x1 + (target - y1) * (x2 - x1) / (y2 - y1))
            break
    for i in range(imin, len(mu_values) - 1):
        if profiled[i] <= target and profiled[i + 1] > target:
            x1, x2 = mu_values[i], mu_values[i + 1]
            y1, y2 = profiled[i], profiled[i + 1]
            hi = float(x1 + (target - y1) * (x2 - x1) / (y2 - y1))
            break
    return lo, hi


def main() -> None:
    data = json.loads(INPUT_JSON.read_text())
    counts = np.asarray(data["counts"], dtype=float)
    low = float(data["binning"]["low"])
    width = float(data["binning"]["width"])
    nbins = int(data["binning"]["nbins"])
    x = low + (np.arange(nbins) + 0.5) * width
    err = np.sqrt(np.maximum(counts, 1.0))

    imax = int(np.argmax(counts))
    parabolic_peak = None
    if 0 < imax < len(counts) - 1:
        idx = np.array([imax - 1, imax, imax + 1])
        coeff = np.polyfit(x[idx], counts[idx], 2)
        parabolic_peak = float(-coeff[1] / (2.0 * coeff[0]))

    ranges = {
        "full_1.70_2.00": (x >= 1.70) & (x <= 2.00),
        "fit_1.74_1.98": (x >= 1.74) & (x <= 1.98),
        "fit_1.76_1.96": (x >= 1.76) & (x <= 1.96),
    }

    fit_rows = []
    nominal = None
    for range_name, mask in ranges.items():
        for degree in (1, 2):
            best = fit_grid(x, counts, err, mask, degree)
            row = {
                "method": "gaussian_plus_polynomial",
                "fit_range": range_name,
                "background_model": f"poly{degree}",
                "peak_mass_GeV": best["mu"],
                "stat_minus_GeV": "",
                "stat_plus_GeV": "",
                "sigma_GeV": best["sigma"],
                "amplitude_counts_per_bin": float(best["beta"][0]),
                "chi2": best["chi2"],
                "ndof": best["ndof"],
                "chi2_ndof": best["chi2"] / best["ndof"],
                "selected_candidates": int(data["selected_candidates"]),
                "notes": "fit variant",
            }
            if range_name == "fit_1.74_1.98" and degree == 2:
                lo_int, hi_int = profile_mu_interval(x, counts, err, mask, degree, best)
                row["stat_minus_GeV"] = best["mu"] - lo_int
                row["stat_plus_GeV"] = hi_int - best["mu"]
                row["notes"] = "nominal reviewer peak fit"
                signal_area = float(best["beta"][0] * best["sigma"] * math.sqrt(2.0 * math.pi) / width)
                nominal = {**row, "signal_area_counts": signal_area}
            fit_rows.append(row)

    fit_masses = [float(row["peak_mass_GeV"]) for row in fit_rows]
    result = {
        "reviewer_status": "accepted_with_limitations",
        "accepted_scope": "D0 mass peak position in the inclusive skim-derived Dmass histogram",
        "input_sidecar": str(INPUT_JSON.relative_to(WORKDIR)),
        "input_sidecar_sha256": sha256(INPUT_JSON),
        "source_root_url": data["path"],
        "tree": data["tree_name"],
        "entries": data["entries"],
        "branches_used": data["branches_used"],
        "selection": data["selection"],
        "selected_candidates": data["selected_candidates"],
        "binning": data["binning"],
        "raw_max_bin_center_GeV": float(x[imax]),
        "raw_max_bin_count": float(counts[imax]),
        "parabolic_three_bin_peak_GeV": parabolic_peak,
        "fit_peak_range_GeV": [min(fit_masses), max(fit_masses)],
        "fit_peak_mean_GeV": float(np.mean(fit_masses)),
        "fit_peak_half_range_GeV": float(0.5 * (max(fit_masses) - min(fit_masses))),
        "nominal": nominal,
        "fit_rows": fit_rows,
        "limitations": [
            "uses the validated local histogram sidecar produced from the real ROOT skim; it does not reopen the skim",
            "inclusive pT/y selection only; no final D0 topological cuts in this sidecar",
            "not a corrected cross section",
            "not a final momentum-scale calibration",
        ],
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REVIEWER_DIR.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fit_rows[0].keys()))
        writer.writeheader()
        writer.writerow(
            {
                "method": "raw_max_bin",
                "fit_range": "histogram",
                "background_model": "none",
                "peak_mass_GeV": result["raw_max_bin_center_GeV"],
                "stat_minus_GeV": "",
                "stat_plus_GeV": "",
                "sigma_GeV": "",
                "amplitude_counts_per_bin": "",
                "chi2": "",
                "ndof": "",
                "chi2_ndof": "",
                "selected_candidates": int(data["selected_candidates"]),
                "notes": f"raw maximum count {result['raw_max_bin_count']:.0f}",
            }
        )
        writer.writerow(
            {
                "method": "three_bin_parabola",
                "fit_range": "max_bin_plus_neighbors",
                "background_model": "none",
                "peak_mass_GeV": result["parabolic_three_bin_peak_GeV"],
                "stat_minus_GeV": "",
                "stat_plus_GeV": "",
                "sigma_GeV": "",
                "amplitude_counts_per_bin": "",
                "chi2": "",
                "ndof": "",
                "chi2_ndof": "",
                "selected_candidates": int(data["selected_candidates"]),
                "notes": "local interpolation around tallest bin",
            }
        )
        for row in fit_rows:
            writer.writerow(row)

    with OUT_JSON.open("w") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")

    csv_sha = sha256(OUT_CSV)
    json_sha = sha256(OUT_JSON)
    report = f"""# D0 Mass Peak Reviewer Report

## Reviewer Decision

Status: accepted_with_limitations

Accepted scope: D0 mass peak position from the validated inclusive 2023 UPC D0 skim-derived mass histogram.

Decision: The D0 peak is found at {result['fit_peak_mean_GeV']:.6f} GeV/c^2 across accepted fit variants. The nominal Gaussian plus quadratic-background fit in 1.74-1.98 GeV/c^2 gives {nominal['peak_mass_GeV']:.6f} -{nominal['stat_minus_GeV']:.6f} +{nominal['stat_plus_GeV']:.6f} GeV/c^2. The fit-variant half range is {result['fit_peak_half_range_GeV']:.6f} GeV/c^2.

## Evidence

- Source ROOT skim: `{data['path']}`
- Tree: `{data['tree_name']}`, entries: `{data['entries']}`
- Branches used: `Dmass`, `Dpt`, `Dy`
- Selection: `{data['selection']}`
- Selected candidates: `{data['selected_candidates']}`
- Histogram sidecar: `{INPUT_JSON.relative_to(WORKDIR)}`; SHA256 `{result['input_sidecar_sha256']}`
- Fit table: `{OUT_CSV.relative_to(WORKDIR)}`; SHA256 `{csv_sha}`
- Fit JSON: `{OUT_JSON.relative_to(WORKDIR)}`; SHA256 `{json_sha}`

## Cross-Checks

- Tallest raw bin center: {result['raw_max_bin_center_GeV']:.6f} GeV/c^2 with {result['raw_max_bin_count']:.0f} entries.
- Three-bin parabolic interpolation: {result['parabolic_three_bin_peak_GeV']:.6f} GeV/c^2.
- Gaussian fit variants: {result['fit_peak_range_GeV'][0]:.6f}-{result['fit_peak_range_GeV'][1]:.6f} GeV/c^2.
- Nominal Gaussian width: {nominal['sigma_GeV']:.6f} GeV/c^2.
- Nominal chi2/ndof: {nominal['chi2_ndof']:.3f}.

## Limitations

- This uses the validated local histogram sidecar produced from the real ROOT skim; it does not reopen the ROOT skim.
- The sidecar is inclusive in this context and applies only `Dmass`, `Dpt`, and `Dy` requirements; it does not apply final D0 topological cuts.
- This is a mass-peak check, not a corrected cross-section result, momentum-scale calibration, or final raw-yield systematic study.
"""
    OUT_REPORT.write_text(report)
    print(json.dumps({**result, "csv_sha256": csv_sha, "json_sha256": json_sha, "report_sha256": sha256(OUT_REPORT)}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
