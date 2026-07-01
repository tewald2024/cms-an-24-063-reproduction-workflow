#!/usr/bin/env python3
"""Compare final cross sections before/after Twiki-primary raw-yield promotion."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"

BEFORE = NOTE_DIR / "final_cross_sections_before_twiki_primary_raw_yield_promotion.csv"
AFTER = NOTE_DIR / "final_cross_sections.csv"
PROMOTION_SUMMARY = NOTE_DIR / "final_raw_yield_input_promotion_twiki_primary_summary.json"
OUT_CSV = NOTE_DIR / "twiki_primary_raw_yield_promotion_cross_section_comparison.csv"
OUT_JSON = NOTE_DIR / "twiki_primary_raw_yield_promotion_cross_section_comparison_summary.json"

COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "raw_yield_before",
    "raw_yield_after",
    "raw_yield_ratio_after_over_before",
    "raw_yield_stat_rel_before",
    "raw_yield_stat_rel_after",
    "cross_section_before_nb_per_GeV",
    "cross_section_after_nb_per_GeV",
    "cross_section_ratio_after_over_before",
    "stat_rel_before",
    "stat_rel_after",
    "syst_rel_before",
    "syst_rel_after",
    "total_rel_before",
    "total_rel_after",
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


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def f(value: str) -> float:
    out = float(value)
    if not math.isfinite(out):
        raise ValueError(f"non-finite value: {value}")
    return out


def fmt(value: float) -> str:
    if not math.isfinite(value):
        return ""
    return f"{value:.12g}"


def ratio(num: float, den: float) -> float:
    if den == 0.0:
        return math.nan
    return num / den


def rel_unc(abs_unc: float, central: float) -> float:
    return ratio(abs_unc, abs(central))


def pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}"


def y_range(row: dict[str, str]) -> str:
    return f"{float(row['y_min']):g} to {float(row['y_max']):g}"


def summarize(values: list[float]) -> dict[str, float]:
    finite = sorted(value for value in values if math.isfinite(value))
    if not finite:
        return {"min": math.nan, "median": math.nan, "max": math.nan}
    return {"min": finite[0], "median": median(finite), "max": finite[-1]}


def main() -> int:
    for path in [BEFORE, AFTER, PROMOTION_SUMMARY]:
        if not path.exists():
            raise FileNotFoundError(path)

    before_rows = read_csv(BEFORE)
    after_rows = read_csv(AFTER)
    before_by_bin = {row["bin_id"]: row for row in before_rows}
    after_by_bin = {row["bin_id"]: row for row in after_rows}
    if set(before_by_bin) != set(after_by_bin):
        raise ValueError("before/after final cross-section bin sets differ")

    comparison_rows: list[dict[str, Any]] = []
    raw_ratios: list[float] = []
    xs_ratios: list[float] = []
    stat_rel_before: list[float] = []
    stat_rel_after: list[float] = []
    syst_rel_before: list[float] = []
    syst_rel_after: list[float] = []
    total_rel_before: list[float] = []
    total_rel_after: list[float] = []

    for bin_id in sorted(after_by_bin):
        before = before_by_bin[bin_id]
        after = after_by_bin[bin_id]
        raw_before = f(before["raw_yield"])
        raw_after = f(after["raw_yield"])
        raw_unc_before = f(before["raw_yield_stat_unc"])
        raw_unc_after = f(after["raw_yield_stat_unc"])
        xs_before = f(before["d2sigma_dpTdy_nb_per_GeV"])
        xs_after = f(after["d2sigma_dpTdy_nb_per_GeV"])
        stat_before = rel_unc(f(before["stat_unc_nb_per_GeV"]), xs_before)
        stat_after = rel_unc(f(after["stat_unc_nb_per_GeV"]), xs_after)
        syst_before = f(before["syst_rel_unc"])
        syst_after = f(after["syst_rel_unc"])
        total_before = rel_unc(f(before["total_unc_nb_per_GeV"]), xs_before)
        total_after = rel_unc(f(after["total_unc_nb_per_GeV"]), xs_after)
        raw_ratio = ratio(raw_after, raw_before)
        xs_ratio = ratio(xs_after, xs_before)

        raw_ratios.append(raw_ratio)
        xs_ratios.append(xs_ratio)
        stat_rel_before.append(stat_before)
        stat_rel_after.append(stat_after)
        syst_rel_before.append(syst_before)
        syst_rel_after.append(syst_after)
        total_rel_before.append(total_before)
        total_rel_after.append(total_after)

        comparison_rows.append(
            {
                "bin_id": bin_id,
                "topology": after["topology"],
                "photon_direction_label": after["photon_direction_label"],
                "pt_range_GeV": pt_range(after),
                "y_range": y_range(after),
                "raw_yield_before": fmt(raw_before),
                "raw_yield_after": fmt(raw_after),
                "raw_yield_ratio_after_over_before": fmt(raw_ratio),
                "raw_yield_stat_rel_before": fmt(rel_unc(raw_unc_before, raw_before)),
                "raw_yield_stat_rel_after": fmt(rel_unc(raw_unc_after, raw_after)),
                "cross_section_before_nb_per_GeV": fmt(xs_before),
                "cross_section_after_nb_per_GeV": fmt(xs_after),
                "cross_section_ratio_after_over_before": fmt(xs_ratio),
                "stat_rel_before": fmt(stat_before),
                "stat_rel_after": fmt(stat_after),
                "syst_rel_before": fmt(syst_before),
                "syst_rel_after": fmt(syst_after),
                "total_rel_before": fmt(total_before),
                "total_rel_after": fmt(total_after),
            }
        )

    write_csv(OUT_CSV, comparison_rows)
    payload = {
        "comparison_status": "complete",
        "compared_bins": len(comparison_rows),
        "before_final_cross_sections": rel(BEFORE),
        "before_final_cross_sections_sha256": sha256(BEFORE),
        "after_final_cross_sections": rel(AFTER),
        "after_final_cross_sections_sha256": sha256(AFTER),
        "promotion_summary": rel(PROMOTION_SUMMARY),
        "promotion_summary_sha256": sha256(PROMOTION_SUMMARY),
        "raw_yield_ratio_after_over_before": summarize(raw_ratios),
        "cross_section_ratio_after_over_before": summarize(xs_ratios),
        "stat_rel_before": summarize(stat_rel_before),
        "stat_rel_after": summarize(stat_rel_after),
        "syst_rel_before": summarize(syst_rel_before),
        "syst_rel_after": summarize(syst_rel_after),
        "total_rel_before": summarize(total_rel_before),
        "total_rel_after": summarize(total_rel_after),
        "largest_cross_section_ratio_bins": [
            row["bin_id"]
            for row in sorted(
                comparison_rows,
                key=lambda item: float(item["cross_section_ratio_after_over_before"] or "nan"),
                reverse=True,
            )[:5]
        ],
        "smallest_cross_section_ratio_bins": [
            row["bin_id"]
            for row in sorted(
                comparison_rows,
                key=lambda item: float(item["cross_section_ratio_after_over_before"] or "inf"),
            )[:5]
        ],
        "outputs": {
            "comparison_csv": rel(OUT_CSV),
            "comparison_csv_sha256": sha256(OUT_CSV),
            "summary_json": rel(OUT_JSON),
        },
    }
    write_json(OUT_JSON, payload)
    payload["outputs"]["summary_json_sha256"] = sha256(OUT_JSON)
    write_json(OUT_JSON, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
