#!/usr/bin/env python3
"""Build a fixed-correction HF-threshold propagation sidecar.

The input HF-threshold scans are raw-yield sidecars, not the final raw-yield
workspaces. This script therefore keeps the result as a proxy: it applies the
promoted final-bin correction denominator to each scan point and quotes
threshold envelopes relative to the sidecar nominal threshold.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor/python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "tmp/matplotlib-cache"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


DERIVED = ROOT / "master_agent/real_cern_derivation_run_2026-06-15/derived_datasets"
NOTE_DIR = ROOT / "output/analysis_note"
PLOT_DIR = ROOT / "plots/figure_011_012"

PLUS_SCAN = DERIVED / "raw_yield_threshold_scan_summary.csv"
PLUS_METRICS = DERIVED / "algorithmic_hf_threshold_scan_metrics.csv"
MINUS_SCAN = DERIVED / "ngamma_hfminus_raw_yield_threshold_scan_summary.csv"
MINUS_METRICS = DERIVED / "ngamma_hfminus_threshold_scan_metrics.csv"
FINAL_XSEC = NOTE_DIR / "final_cross_sections.csv"

OUT_SCAN = NOTE_DIR / "hf_threshold_fixed_correction_scan.csv"
OUT_ENVELOPE = NOTE_DIR / "hf_threshold_fixed_correction_envelope.csv"
OUT_NOTE_TABLE = NOTE_DIR / "hf_threshold_fixed_correction_note_table.csv"
OUT_SUMMARY = NOTE_DIR / "hf_threshold_fixed_correction_summary.json"
OUT_DASHBOARD = PLOT_DIR / "hf_threshold_fixed_correction_propagation_dashboard.png"

NOMINAL_THRESHOLDS = {
    "gammaN": 9.2,  # HF plus
    "Ngamma": 8.6,  # HF minus
}

PROMOTION_STATUS = "fixed_correction_proxy_ready_not_final_systematic"
POLICY = "policy:hf_threshold_fixed_correction_proxy_not_final_systematic"
REMAINING_BLOCKERS = [
    "threshold-dependent event and D0 efficiencies",
    "threshold-dependent trigger/luminosity/prescale propagation",
    "threshold-dependent prompt fraction and EMD-pileup propagation",
    "final raw-yield workspace refits at each threshold point",
    "component-level systematic refit assignment",
]

SCAN_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "hf_side",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "hf_threshold_GeV",
    "nominal_hf_threshold_GeV",
    "is_nominal_threshold",
    "is_near_nominal_threshold",
    "fit_status",
    "fit_ok_for_decision",
    "passes_plateau_and_noise_guardrail",
    "raw_yield_gaus",
    "raw_yield_gaus_unc_approx",
    "nominal_raw_yield_gaus",
    "raw_yield_ratio_to_nominal",
    "relative_shift_vs_nominal",
    "selected_candidates_below_threshold",
    "draw_candidates_no_hf_threshold",
    "selected_fraction_vs_no_hf_threshold",
    "emptybx_tail_fraction_at_or_above_threshold",
    "final_prompt_fraction",
    "final_denominator",
    "fixed_correction_proxy_d2sigma_nb_per_GeV",
    "fixed_correction_proxy_stat_unc_nb_per_GeV",
    "nominal_fixed_correction_proxy_d2sigma_nb_per_GeV",
    "strict_final_d2sigma_nb_per_GeV",
    "strict_final_stat_unc_nb_per_GeV",
    "proxy_status",
    "policy_marker",
]

ENVELOPE_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "hf_side",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "nominal_hf_threshold_GeV",
    "thresholds_total",
    "fit_ok_thresholds",
    "guardrail_pass_thresholds",
    "near_nominal_thresholds",
    "nominal_raw_yield_gaus",
    "nominal_fixed_correction_proxy_d2sigma_nb_per_GeV",
    "strict_final_d2sigma_nb_per_GeV",
    "strict_final_stat_unc_nb_per_GeV",
    "max_abs_relative_shift_all",
    "threshold_at_max_abs_relative_shift_all_GeV",
    "max_abs_relative_shift_fit_ok",
    "threshold_at_max_abs_relative_shift_fit_ok_GeV",
    "max_abs_relative_shift_guardrail_pass",
    "threshold_at_max_abs_relative_shift_guardrail_pass_GeV",
    "max_abs_relative_shift_near_nominal",
    "threshold_at_max_abs_relative_shift_near_nominal_GeV",
    "recommended_proxy_envelope_rel",
    "recommended_proxy_envelope_source",
    "fixed_correction_proxy_status",
    "remaining_blocker",
    "policy_marker",
]

NOTE_COLUMNS = ["item", "value", "meaning"]


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def fnum(value: Any, default: float = math.nan) -> float:
    if value in ("", None):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def bstr(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def bin_key(row: dict[str, Any], label: str | None = None) -> tuple[str, float, float, float, float]:
    return (
        label or str(row["photon_direction_label"]),
        round(fnum(row.get("pt_min_GeV", row.get("pt_low_GeV"))), 6),
        round(fnum(row.get("pt_max_GeV", row.get("pt_high_GeV"))), 6),
        round(fnum(row.get("y_min", row.get("y_low"))), 6),
        round(fnum(row.get("y_max", row.get("y_high"))), 6),
    )


def metric_key(row: dict[str, Any]) -> tuple[str, float, float, float, float, float]:
    return (
        str(row["side"]),
        round(fnum(row["pt_low_GeV"]), 6),
        round(fnum(row["pt_high_GeV"]), 6),
        round(fnum(row["y_low"]), 6),
        round(fnum(row["y_high"]), 6),
        round(fnum(row["hf_threshold_GeV"]), 6),
    )


def scan_key(row: dict[str, Any], side: str) -> tuple[str, float, float, float, float, float]:
    return (
        side,
        round(fnum(row["pt_low_GeV"]), 6),
        round(fnum(row["pt_high_GeV"]), 6),
        round(fnum(row["y_low"]), 6),
        round(fnum(row["y_high"]), 6),
        round(fnum(row["hf_threshold_GeV"]), 6),
    )


def threshold_neighbors(thresholds: list[float], nominal: float) -> set[float]:
    below = [t for t in thresholds if t < nominal]
    above = [t for t in thresholds if t > nominal]
    out = {nominal}
    if below:
        out.add(max(below))
    if above:
        out.add(min(above))
    return out


def finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def max_abs_shift(rows: list[dict[str, Any]]) -> tuple[float | None, float | None]:
    candidates: list[tuple[float, float]] = []
    for row in rows:
        shift = row.get("relative_shift_vs_nominal")
        threshold = row.get("hf_threshold_GeV")
        if finite(shift) and finite(threshold):
            candidates.append((abs(float(shift)), float(threshold)))
    if not candidates:
        return None, None
    return max(candidates, key=lambda item: item[0])


def fmt(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return f"{value:.12g}"
    return value


def build_scan_rows() -> list[dict[str, Any]]:
    final_rows = {bin_key(row): row for row in read_csv(FINAL_XSEC)}
    metric_rows = {
        metric_key(row): row
        for row in read_csv(PLUS_METRICS) + read_csv(MINUS_METRICS)
    }
    scan_inputs = [
        ("plus", "gammaN", "Xn0n", PLUS_SCAN),
        ("minus", "Ngamma", "0nXn", MINUS_SCAN),
    ]

    grouped_scan: dict[tuple[str, float, float, float, float], list[dict[str, str]]] = {}
    for side, label, _topology, path in scan_inputs:
        for row in read_csv(path):
            key = (
                label,
                round(fnum(row["pt_low_GeV"]), 6),
                round(fnum(row["pt_high_GeV"]), 6),
                round(fnum(row["y_low"]), 6),
                round(fnum(row["y_high"]), 6),
            )
            row = dict(row)
            row["_hf_side"] = side
            row["_photon_direction_label"] = label
            grouped_scan.setdefault(key, []).append(row)

    out: list[dict[str, Any]] = []
    for group_key, rows in sorted(grouped_scan.items()):
        label, pt_min, pt_max, y_min, y_max = group_key
        nominal_threshold = NOMINAL_THRESHOLDS[label]
        thresholds = sorted({fnum(row["hf_threshold_GeV"]) for row in rows})
        near_thresholds = threshold_neighbors(thresholds, nominal_threshold)
        nominal_candidates = [
            row for row in rows if abs(fnum(row["hf_threshold_GeV"]) - nominal_threshold) < 1.0e-9
        ]
        nominal_raw = fnum(nominal_candidates[0]["raw_yield_gaus"]) if nominal_candidates else math.nan

        final = final_rows.get(group_key)
        if final is None:
            raise KeyError(f"No final cross-section row for {group_key}")
        topology = final["topology"]
        final_prompt = fnum(final["prompt_fraction"])
        final_denominator = fnum(final["denominator"])
        strict_final = fnum(final["d2sigma_dpTdy_nb_per_GeV"])
        strict_final_stat = fnum(final["stat_unc_nb_per_GeV"])
        nominal_proxy = (
            nominal_raw * final_prompt / final_denominator
            if nominal_raw > 0 and final_denominator > 0
            else math.nan
        )

        for row in sorted(rows, key=lambda item: fnum(item["hf_threshold_GeV"])):
            side = row["_hf_side"]
            threshold = fnum(row["hf_threshold_GeV"])
            metric = metric_rows.get(scan_key(row, side), {})
            raw = fnum(row["raw_yield_gaus"])
            raw_unc = fnum(row["raw_yield_gaus_unc_approx"])
            ratio = raw / nominal_raw if nominal_raw > 0 else math.nan
            proxy = raw * final_prompt / final_denominator if final_denominator > 0 else math.nan
            proxy_unc = raw_unc * final_prompt / final_denominator if final_denominator > 0 else math.nan
            out.append(
                {
                    "topology": topology,
                    "photon_direction_label": label,
                    "bin_id": final["bin_id"],
                    "hf_side": side,
                    "pt_min_GeV": pt_min,
                    "pt_max_GeV": pt_max,
                    "y_min": y_min,
                    "y_max": y_max,
                    "hf_threshold_GeV": threshold,
                    "nominal_hf_threshold_GeV": nominal_threshold,
                    "is_nominal_threshold": abs(threshold - nominal_threshold) < 1.0e-9,
                    "is_near_nominal_threshold": threshold in near_thresholds,
                    "fit_status": row.get("fit_status", ""),
                    "fit_ok_for_decision": metric.get("fit_ok_for_decision", ""),
                    "passes_plateau_and_noise_guardrail": metric.get(
                        "passes_plateau_and_noise_guardrail", ""
                    ),
                    "raw_yield_gaus": raw,
                    "raw_yield_gaus_unc_approx": raw_unc,
                    "nominal_raw_yield_gaus": nominal_raw,
                    "raw_yield_ratio_to_nominal": ratio,
                    "relative_shift_vs_nominal": ratio - 1.0 if finite(ratio) else math.nan,
                    "selected_candidates_below_threshold": fnum(row["selected_candidates_below_threshold"]),
                    "draw_candidates_no_hf_threshold": fnum(row["draw_candidates_no_hf_threshold"]),
                    "selected_fraction_vs_no_hf_threshold": fnum(
                        metric.get("selected_fraction_vs_no_hf_threshold", "")
                    ),
                    "emptybx_tail_fraction_at_or_above_threshold": fnum(
                        metric.get("emptybx_tail_fraction_at_or_above_threshold", "")
                    ),
                    "final_prompt_fraction": final_prompt,
                    "final_denominator": final_denominator,
                    "fixed_correction_proxy_d2sigma_nb_per_GeV": proxy,
                    "fixed_correction_proxy_stat_unc_nb_per_GeV": proxy_unc,
                    "nominal_fixed_correction_proxy_d2sigma_nb_per_GeV": nominal_proxy,
                    "strict_final_d2sigma_nb_per_GeV": strict_final,
                    "strict_final_stat_unc_nb_per_GeV": strict_final_stat,
                    "proxy_status": PROMOTION_STATUS,
                    "policy_marker": POLICY,
                }
            )
    return out


def build_envelope_rows(scan_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_bin: dict[str, list[dict[str, Any]]] = {}
    for row in scan_rows:
        by_bin.setdefault(str(row["bin_id"]), []).append(row)

    out: list[dict[str, Any]] = []
    for bin_id, rows in sorted(by_bin.items()):
        fit_rows = [row for row in rows if bstr(row["fit_ok_for_decision"])]
        guard_rows = [row for row in rows if bstr(row["passes_plateau_and_noise_guardrail"])]
        near_rows = [row for row in rows if bstr(row["is_near_nominal_threshold"])]
        near_fit_rows = [row for row in near_rows if bstr(row["fit_ok_for_decision"])]

        all_max, all_thr = max_abs_shift(rows)
        fit_max, fit_thr = max_abs_shift(fit_rows)
        guard_max, guard_thr = max_abs_shift(guard_rows)
        near_max, near_thr = max_abs_shift(near_fit_rows or near_rows)

        if near_max is not None:
            recommended, source = near_max, "near_nominal_fit_ok_or_available_thresholds"
        elif guard_max is not None:
            recommended, source = guard_max, "guardrail_pass_thresholds"
        elif fit_max is not None:
            recommended, source = fit_max, "fit_ok_thresholds"
        else:
            recommended, source = all_max, "all_thresholds_no_fitok_available"

        nominal = next(row for row in rows if bstr(row["is_nominal_threshold"]))
        out.append(
            {
                "topology": nominal["topology"],
                "photon_direction_label": nominal["photon_direction_label"],
                "bin_id": bin_id,
                "hf_side": nominal["hf_side"],
                "pt_min_GeV": nominal["pt_min_GeV"],
                "pt_max_GeV": nominal["pt_max_GeV"],
                "y_min": nominal["y_min"],
                "y_max": nominal["y_max"],
                "nominal_hf_threshold_GeV": nominal["nominal_hf_threshold_GeV"],
                "thresholds_total": len(rows),
                "fit_ok_thresholds": len(fit_rows),
                "guardrail_pass_thresholds": len(guard_rows),
                "near_nominal_thresholds": len(near_rows),
                "nominal_raw_yield_gaus": nominal["nominal_raw_yield_gaus"],
                "nominal_fixed_correction_proxy_d2sigma_nb_per_GeV": nominal[
                    "nominal_fixed_correction_proxy_d2sigma_nb_per_GeV"
                ],
                "strict_final_d2sigma_nb_per_GeV": nominal["strict_final_d2sigma_nb_per_GeV"],
                "strict_final_stat_unc_nb_per_GeV": nominal["strict_final_stat_unc_nb_per_GeV"],
                "max_abs_relative_shift_all": all_max,
                "threshold_at_max_abs_relative_shift_all_GeV": all_thr,
                "max_abs_relative_shift_fit_ok": fit_max,
                "threshold_at_max_abs_relative_shift_fit_ok_GeV": fit_thr,
                "max_abs_relative_shift_guardrail_pass": guard_max,
                "threshold_at_max_abs_relative_shift_guardrail_pass_GeV": guard_thr,
                "max_abs_relative_shift_near_nominal": near_max,
                "threshold_at_max_abs_relative_shift_near_nominal_GeV": near_thr,
                "recommended_proxy_envelope_rel": recommended,
                "recommended_proxy_envelope_source": source,
                "fixed_correction_proxy_status": PROMOTION_STATUS,
                "remaining_blocker": "; ".join(REMAINING_BLOCKERS),
                "policy_marker": POLICY,
            }
        )
    return out


def make_dashboard(scan_rows: list[dict[str, Any]], envelope_rows: list[dict[str, Any]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    fig.patch.set_facecolor("white")

    bin_order = [
        (2.0, 5.0, -1.0, 1.0),
        (5.0, 8.0, -2.0, -1.0),
        (5.0, 8.0, -1.0, 0.0),
        (5.0, 8.0, 0.0, 1.0),
        (5.0, 8.0, 1.0, 2.0),
        (8.0, 12.0, -2.0, -1.0),
        (8.0, 12.0, -1.0, 0.0),
        (8.0, 12.0, 0.0, 1.0),
        (8.0, 12.0, 1.0, 2.0),
    ]
    labels = [f"{pt0:g}-{pt1:g}\ny {y0:g},{y1:g}" for pt0, pt1, y0, y1 in bin_order]
    col_index = {key: idx for idx, key in enumerate(bin_order)}
    matrix = np.full((2, 9), np.nan)
    for row in envelope_rows:
        row_idx = 0 if row["photon_direction_label"] == "gammaN" else 1
        key = (
            float(row["pt_min_GeV"]),
            float(row["pt_max_GeV"]),
            float(row["y_min"]),
            float(row["y_max"]),
        )
        col_idx = col_index[key]
        matrix[row_idx, col_idx] = fnum(row["recommended_proxy_envelope_rel"])
    ax = axes[0, 0]
    im = ax.imshow(matrix * 100.0, aspect="auto", cmap="YlGnBu", vmin=0)
    ax.set_title("Recommended Fixed-Correction Envelope")
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Xn0n / gammaN", "0nXn / Ngamma"])
    ax.set_xticks(range(9))
    ax.set_xticklabels(labels, rotation=55, ha="right", fontsize=7)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            if math.isfinite(matrix[i, j]):
                ax.text(j, i, f"{matrix[i, j] * 100:.0f}%", ha="center", va="center", fontsize=8)
            else:
                ax.text(j, i, "n/a", ha="center", va="center", fontsize=7, color="#777777")
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cb.set_label("relative envelope [%]")

    ax = axes[0, 1]
    cats = [
        ("all", "max_abs_relative_shift_all"),
        ("fit-ok", "max_abs_relative_shift_fit_ok"),
        ("guardrail", "max_abs_relative_shift_guardrail_pass"),
        ("near nominal", "max_abs_relative_shift_near_nominal"),
        ("recommended", "recommended_proxy_envelope_rel"),
    ]
    values = [
        max((fnum(row[col]) for row in envelope_rows if finite(fnum(row[col]))), default=math.nan)
        for _, col in cats
    ]
    ax.bar([name for name, _ in cats], [v * 100 if finite(v) else 0 for v in values], color="#4e79a7")
    ax.set_ylabel("max relative envelope [%]")
    ax.set_title("Largest Bin Envelope by Selection")
    ax.grid(True, axis="y", alpha=0.25)
    for idx, value in enumerate(values):
        if finite(value):
            ax.text(idx, value * 100 + 1.0, f"{value * 100:.0f}%", ha="center", fontsize=8)

    ax = axes[1, 0]
    for label, color in [("gammaN", "#2f7d63"), ("Ngamma", "#b85f63")]:
        thresholds = sorted({fnum(row["hf_threshold_GeV"]) for row in scan_rows if row["photon_direction_label"] == label})
        means: list[float] = []
        for threshold in thresholds:
            vals = [
                fnum(row["raw_yield_ratio_to_nominal"])
                for row in scan_rows
                if row["photon_direction_label"] == label
                and abs(fnum(row["hf_threshold_GeV"]) - threshold) < 1e-9
                and finite(fnum(row["raw_yield_ratio_to_nominal"]))
            ]
            means.append(float(np.mean(vals)) if vals else math.nan)
        ax.plot(thresholds, means, marker="o", linewidth=1.6, color=color, label=label)
        ax.axvline(NOMINAL_THRESHOLDS[label], color=color, linestyle="--", alpha=0.45)
    ax.axhline(1.0, color="#333333", linestyle=":", linewidth=1)
    ax.set_xlabel("HF threshold [GeV]")
    ax.set_ylabel("mean raw-yield ratio to nominal")
    ax.set_title("Average Threshold Response")
    ax.legend(frameon=False)
    ax.grid(True, alpha=0.25)

    ax = axes[1, 1]
    ax.axis("off")
    rec_vals = [fnum(row["recommended_proxy_envelope_rel"]) for row in envelope_rows]
    max_idx = int(np.nanargmax(rec_vals)) if any(finite(v) for v in rec_vals) else 0
    max_row = envelope_rows[max_idx]
    lines = [
        "Package result",
        f"- scan rows: {len(scan_rows)}",
        f"- final-bin envelopes: {len(envelope_rows)}",
        f"- nominal thresholds: gammaN {NOMINAL_THRESHOLDS['gammaN']} GeV, Ngamma {NOMINAL_THRESHOLDS['Ngamma']} GeV",
        f"- max recommended envelope: {fnum(max_row['recommended_proxy_envelope_rel']) * 100:.1f}%",
        f"  {max_row['bin_id']}",
        "",
        "Policy",
        "Fixed final corrections are reused for each threshold point.",
        "This is a threshold-sensitivity proxy, not a final systematic.",
        "",
        "Remaining blockers",
        "- threshold-dependent efficiencies and trigger/lumi",
        "- prompt/EMD propagation",
        "- final raw-yield workspace refits",
    ]
    ax.text(0.02, 0.98, "\n".join(lines), va="top", ha="left", family="DejaVu Sans Mono", fontsize=10)

    fig.suptitle("HF Threshold Fixed-Correction Propagation Proxy", fontsize=15, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def main() -> None:
    scan_rows = build_scan_rows()
    envelope_rows = build_envelope_rows(scan_rows)
    write_csv(OUT_SCAN, SCAN_COLUMNS, [{k: fmt(v) for k, v in row.items()} for row in scan_rows])
    write_csv(OUT_ENVELOPE, ENVELOPE_COLUMNS, [{k: fmt(v) for k, v in row.items()} for row in envelope_rows])

    rec_vals = [fnum(row["recommended_proxy_envelope_rel"]) for row in envelope_rows]
    max_idx = int(np.nanargmax(rec_vals)) if any(finite(v) for v in rec_vals) else 0
    max_row = envelope_rows[max_idx]
    note_rows = [
        {
            "item": "Scan rows",
            "value": len(scan_rows),
            "meaning": "HF-plus gammaN and HF-minus Ngamma raw-yield threshold points propagated with fixed final corrections.",
        },
        {
            "item": "Envelope rows",
            "value": len(envelope_rows),
            "meaning": "One fixed-correction threshold envelope for each final analysis bin.",
        },
        {
            "item": "Maximum recommended proxy envelope",
            "value": f"{fnum(max_row['recommended_proxy_envelope_rel']) * 100:.1f}%",
            "meaning": f"Largest near-nominal proxy envelope appears in {max_row['bin_id']}.",
        },
        {
            "item": "Promotion status",
            "value": PROMOTION_STATUS,
            "meaning": "Useful threshold sensitivity sidecar; not a final threshold systematic assignment.",
        },
    ]
    write_csv(OUT_NOTE_TABLE, NOTE_COLUMNS, note_rows)
    make_dashboard(scan_rows, envelope_rows)

    summary = {
        "status": "hf_threshold_fixed_correction_proxy_written",
        "promotion_status": PROMOTION_STATUS,
        "policy_marker": POLICY,
        "scan_rows": len(scan_rows),
        "envelope_rows": len(envelope_rows),
        "topologies": sorted({row["topology"] for row in scan_rows}),
        "nominal_thresholds_GeV": NOMINAL_THRESHOLDS,
        "bins_with_nominal_proxy": sum(
            1 for row in envelope_rows if finite(fnum(row["nominal_fixed_correction_proxy_d2sigma_nb_per_GeV"]))
        ),
        "bins_with_near_nominal_envelope": sum(
            1 for row in envelope_rows if finite(fnum(row["max_abs_relative_shift_near_nominal"]))
        ),
        "max_recommended_proxy_envelope_rel": fnum(max_row["recommended_proxy_envelope_rel"]),
        "max_recommended_proxy_envelope_bin_id": max_row["bin_id"],
        "max_recommended_proxy_envelope_topology": max_row["topology"],
        "validation_scope": (
            "Fixed-correction propagation of the existing HF threshold raw-yield scans. "
            "Final correction denominators and prompt fractions are reused for each threshold point, "
            "so this quantifies threshold sensitivity but does not replace threshold-dependent "
            "efficiency, trigger/lumi, prompt, EMD, and raw-yield refit propagation."
        ),
        "remaining_blockers": REMAINING_BLOCKERS,
        "inputs": {
            "plus_scan_csv": rel(PLUS_SCAN),
            "plus_scan_csv_sha256": sha256(PLUS_SCAN),
            "plus_metrics_csv": rel(PLUS_METRICS),
            "plus_metrics_csv_sha256": sha256(PLUS_METRICS),
            "minus_scan_csv": rel(MINUS_SCAN),
            "minus_scan_csv_sha256": sha256(MINUS_SCAN),
            "minus_metrics_csv": rel(MINUS_METRICS),
            "minus_metrics_csv_sha256": sha256(MINUS_METRICS),
            "final_cross_sections_csv": rel(FINAL_XSEC),
            "final_cross_sections_csv_sha256": sha256(FINAL_XSEC),
        },
        "outputs": {
            "scan_csv": rel(OUT_SCAN),
            "scan_csv_sha256": sha256(OUT_SCAN),
            "envelope_csv": rel(OUT_ENVELOPE),
            "envelope_csv_sha256": sha256(OUT_ENVELOPE),
            "note_table_csv": rel(OUT_NOTE_TABLE),
            "note_table_csv_sha256": sha256(OUT_NOTE_TABLE),
            "dashboard_png": rel(OUT_DASHBOARD),
            "dashboard_png_sha256": sha256(OUT_DASHBOARD),
            "summary_json": rel(OUT_SUMMARY),
        },
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
