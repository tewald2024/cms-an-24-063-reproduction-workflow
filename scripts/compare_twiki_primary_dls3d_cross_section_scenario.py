#!/usr/bin/env python3
"""Compare default and Twiki-primary DLS3D prompt-fraction cross-section scenarios."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
DEFAULT_TABLE = NOTE_DIR / "final_cross_sections.csv"
SCENARIO_TABLE = NOTE_DIR / "final_cross_sections_twiki_primary_dls3d_prompt_fraction.csv"
COMPARISON_TABLE = NOTE_DIR / "final_cross_sections_twiki_primary_dls3d_prompt_fraction_comparison.csv"
COMPARISON_SUMMARY = NOTE_DIR / "final_cross_sections_twiki_primary_dls3d_prompt_fraction_comparison_summary.json"

COMPARISON_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "default_prompt_fraction",
    "scenario_prompt_fraction",
    "prompt_fraction_ratio_scenario_over_default",
    "default_d2sigma_dpTdy_nb_per_GeV",
    "scenario_d2sigma_dpTdy_nb_per_GeV",
    "cross_section_ratio_scenario_over_default",
    "default_total_unc_nb_per_GeV",
    "scenario_total_unc_nb_per_GeV",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COMPARISON_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def as_float(row: dict[str, str], field: str) -> float:
    return float(row[field])


def ratio(num: float, den: float) -> float:
    if den == 0 or not math.isfinite(den):
        return math.nan
    return num / den


def fmt(value: float) -> str:
    return "" if not math.isfinite(value) else f"{value:.10g}"


def main() -> int:
    default_rows = {row["bin_id"]: row for row in read_csv(DEFAULT_TABLE)}
    scenario_rows = {row["bin_id"]: row for row in read_csv(SCENARIO_TABLE)}
    if set(default_rows) != set(scenario_rows):
        raise ValueError("default and scenario cross-section tables do not contain the same bins")

    comparison_rows: list[dict[str, object]] = []
    xsec_ratios: list[float] = []
    prompt_ratios: list[float] = []
    for bin_id in sorted(default_rows):
        default = default_rows[bin_id]
        scenario = scenario_rows[bin_id]
        default_prompt = as_float(default, "prompt_fraction")
        scenario_prompt = as_float(scenario, "prompt_fraction")
        default_xsec = as_float(default, "d2sigma_dpTdy_nb_per_GeV")
        scenario_xsec = as_float(scenario, "d2sigma_dpTdy_nb_per_GeV")
        prompt_ratio = ratio(scenario_prompt, default_prompt)
        xsec_ratio = ratio(scenario_xsec, default_xsec)
        if math.isfinite(prompt_ratio):
            prompt_ratios.append(prompt_ratio)
        if math.isfinite(xsec_ratio):
            xsec_ratios.append(xsec_ratio)
        comparison_rows.append(
            {
                "bin_id": bin_id,
                "topology": scenario["topology"],
                "photon_direction_label": scenario["photon_direction_label"],
                "pt_min_GeV": scenario["pt_min_GeV"],
                "pt_max_GeV": scenario["pt_max_GeV"],
                "y_min": scenario["y_min"],
                "y_max": scenario["y_max"],
                "default_prompt_fraction": default["prompt_fraction"],
                "scenario_prompt_fraction": scenario["prompt_fraction"],
                "prompt_fraction_ratio_scenario_over_default": fmt(prompt_ratio),
                "default_d2sigma_dpTdy_nb_per_GeV": default["d2sigma_dpTdy_nb_per_GeV"],
                "scenario_d2sigma_dpTdy_nb_per_GeV": scenario["d2sigma_dpTdy_nb_per_GeV"],
                "cross_section_ratio_scenario_over_default": fmt(xsec_ratio),
                "default_total_unc_nb_per_GeV": default["total_unc_nb_per_GeV"],
                "scenario_total_unc_nb_per_GeV": scenario["total_unc_nb_per_GeV"],
            }
        )

    write_csv(COMPARISON_TABLE, comparison_rows)
    summary = {
        "status": "comparison_ready",
        "default_table": str(DEFAULT_TABLE.relative_to(WORKDIR)),
        "scenario_table": str(SCENARIO_TABLE.relative_to(WORKDIR)),
        "comparison_table": str(COMPARISON_TABLE.relative_to(WORKDIR)),
        "rows": len(comparison_rows),
        "prompt_fraction_ratio_min": min(prompt_ratios),
        "prompt_fraction_ratio_max": max(prompt_ratios),
        "cross_section_ratio_min": min(xsec_ratios),
        "cross_section_ratio_max": max(xsec_ratios),
        "largest_cross_section_ratio_bins": [
            row["bin_id"]
            for row in sorted(
                comparison_rows,
                key=lambda item: float(item["cross_section_ratio_scenario_over_default"] or "nan"),
                reverse=True,
            )[:3]
        ],
        "smallest_cross_section_ratio_bins": [
            row["bin_id"]
            for row in sorted(
                comparison_rows,
                key=lambda item: float(item["cross_section_ratio_scenario_over_default"] or "nan"),
            )[:3]
        ],
    }
    COMPARISON_SUMMARY.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
