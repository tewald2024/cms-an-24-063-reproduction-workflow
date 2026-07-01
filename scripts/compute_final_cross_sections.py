#!/usr/bin/env python3
"""Preflight and compute final D0 cross sections from promoted inputs."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR_SITE = WORKDIR / "vendor" / "python_site"
VENDOR = WORKDIR / "vendor" / "python"
VENDOR_CANDIDATES = [VENDOR_SITE, VENDOR] if sys.version_info[:2] == (3, 12) else [VENDOR, VENDOR_SITE]
for vendor in reversed(VENDOR_CANDIDATES):
    if vendor.exists():
        sys.path.insert(0, str(vendor))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("MPLBACKEND", "Agg")

NOTE_DIR = WORKDIR / "output" / "analysis_note"
SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
TEMPLATE = NOTE_DIR / "final_correction_inputs_template.csv"
PREFLIGHT_REPORT = NOTE_DIR / "final_cross_section_preflight_report.csv"
PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"
FINAL_TABLE = NOTE_DIR / "final_cross_sections.csv"
FINAL_SUMMARY = NOTE_DIR / "final_cross_sections_summary.json"
FINAL_PLOT = NOTE_DIR / "final_cross_sections_by_topology.png"

BRANCHING_FRACTION = 0.03947
BRANCHING_FRACTION_REL_UNC = 0.0076
PARTICLE_ANTIPARTICLE_FACTOR = 2.0
AN_TOTAL_SYSTEMATIC_POLICY_MARKER = "policy:an_total_systematic_override"

SCAFFOLD_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield_input",
    "raw_yield_status",
    "luminosity_input",
    "luminosity_status",
    "prescale_input",
    "trigger_correction_input",
    "event_efficiency_input",
    "d0_efficiency_input",
    "prompt_fraction_input",
    "emd_pileup_input",
    "systematics_input",
    "cross_section_status",
    "next_required_action",
]

INPUT_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield",
    "raw_yield_stat_unc",
    "raw_yield_source",
    "raw_yield_sha256",
    "luminosity_nb_inv",
    "luminosity_rel_unc",
    "luminosity_source",
    "luminosity_sha256",
    "prescale",
    "prescale_rel_unc",
    "prescale_source",
    "prescale_sha256",
    "trigger_efficiency",
    "trigger_rel_unc",
    "trigger_source",
    "trigger_sha256",
    "event_efficiency",
    "event_efficiency_rel_unc",
    "event_efficiency_source",
    "event_efficiency_sha256",
    "d0_efficiency",
    "d0_efficiency_rel_unc",
    "d0_efficiency_source",
    "d0_efficiency_sha256",
    "prompt_fraction",
    "prompt_fraction_rel_unc",
    "prompt_fraction_source",
    "prompt_fraction_sha256",
    "emd_pileup_efficiency",
    "emd_pileup_rel_unc",
    "emd_pileup_source",
    "emd_pileup_sha256",
    "other_syst_rel_unc",
    "other_syst_source",
    "other_syst_sha256",
    "notes",
]

OUTPUT_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "delta_pt_GeV",
    "delta_y",
    "raw_yield",
    "raw_yield_stat_unc",
    "prompt_corrected_yield",
    "luminosity_nb_inv",
    "branching_fraction",
    "particle_antiparticle_factor",
    "prescale",
    "trigger_efficiency",
    "event_efficiency",
    "d0_efficiency",
    "prompt_fraction",
    "emd_pileup_efficiency",
    "denominator",
    "d2sigma_dpTdy_nb_per_GeV",
    "stat_unc_nb_per_GeV",
    "syst_rel_unc",
    "syst_unc_nb_per_GeV",
    "total_unc_nb_per_GeV",
]

NUMERIC_FIELDS = [
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield",
    "raw_yield_stat_unc",
    "luminosity_nb_inv",
    "luminosity_rel_unc",
    "prescale",
    "prescale_rel_unc",
    "trigger_efficiency",
    "trigger_rel_unc",
    "event_efficiency",
    "event_efficiency_rel_unc",
    "d0_efficiency",
    "d0_efficiency_rel_unc",
    "prompt_fraction",
    "prompt_fraction_rel_unc",
    "emd_pileup_efficiency",
    "emd_pileup_rel_unc",
    "other_syst_rel_unc",
]

POSITIVE_FIELDS = [
    "pt_max_GeV",
    "luminosity_nb_inv",
    "prescale",
    "trigger_efficiency",
    "event_efficiency",
    "d0_efficiency",
    "prompt_fraction",
    "emd_pileup_efficiency",
]

NONNEGATIVE_FIELDS = [
    "raw_yield",
    "raw_yield_stat_unc",
    "luminosity_rel_unc",
    "prescale_rel_unc",
    "trigger_rel_unc",
    "event_efficiency_rel_unc",
    "d0_efficiency_rel_unc",
    "prompt_fraction_rel_unc",
    "emd_pileup_rel_unc",
    "other_syst_rel_unc",
]

FRACTION_FIELDS = [
    "trigger_efficiency",
    "event_efficiency",
    "d0_efficiency",
    "prompt_fraction",
    "emd_pileup_efficiency",
]

PROVENANCE_PAIRS = [
    ("raw_yield_source", "raw_yield_sha256"),
    ("luminosity_source", "luminosity_sha256"),
    ("prescale_source", "prescale_sha256"),
    ("trigger_source", "trigger_sha256"),
    ("event_efficiency_source", "event_efficiency_sha256"),
    ("d0_efficiency_source", "d0_efficiency_sha256"),
    ("prompt_fraction_source", "prompt_fraction_sha256"),
    ("emd_pileup_source", "emd_pileup_sha256"),
    ("other_syst_source", "other_syst_sha256"),
]


def read_csv(path: Path, columns: list[str]) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            raise ValueError(
                f"{path.relative_to(WORKDIR)} has columns {reader.fieldnames}; expected {columns}"
            )
        rows = list(reader)
    if not rows:
        raise ValueError(f"{path.relative_to(WORKDIR)} has no rows")
    return rows


def write_csv(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def as_float(row: dict[str, str], field: str) -> float:
    value = row.get(field, "").strip()
    if value == "":
        raise ValueError("empty")
    return float(value)


def make_template(scaffold_rows: list[dict[str, str]], path: Path) -> None:
    rows: list[dict[str, object]] = []
    for scaffold in scaffold_rows:
        row = {column: "" for column in INPUT_COLUMNS}
        for column in ["topology", "photon_direction_label", "bin_id", "pt_min_GeV", "pt_max_GeV", "y_min", "y_max"]:
            row[column] = scaffold[column]
        row["notes"] = scaffold["next_required_action"]
        rows.append(row)
    write_csv(path, INPUT_COLUMNS, rows)


def validate_input_rows(
    rows: list[dict[str, str]],
    scaffold_by_bin: dict[str, dict[str, str]],
) -> tuple[list[dict[str, object]], bool]:
    report: list[dict[str, object]] = []
    all_ready = True
    seen_bins: set[str] = set()

    for row in rows:
        bin_id = row["bin_id"]
        seen_bins.add(bin_id)
        missing: list[str] = []

        if bin_id not in scaffold_by_bin:
            missing.append("bin_id_not_in_scaffold")
        else:
            scaffold = scaffold_by_bin[bin_id]
            for field in ["topology", "photon_direction_label", "pt_min_GeV", "pt_max_GeV", "y_min", "y_max"]:
                if row[field] != scaffold[field]:
                    missing.append(f"{field}_differs_from_scaffold")

        parsed: dict[str, float] = {}
        for field in NUMERIC_FIELDS:
            try:
                parsed[field] = as_float(row, field)
            except Exception:
                missing.append(field)

        for field in POSITIVE_FIELDS:
            if field in parsed and parsed[field] <= 0:
                missing.append(f"{field}_must_be_positive")

        for field in NONNEGATIVE_FIELDS:
            if field in parsed and parsed[field] < 0:
                missing.append(f"{field}_must_be_nonnegative")

        if "pt_min_GeV" in parsed and "pt_max_GeV" in parsed and parsed["pt_max_GeV"] <= parsed["pt_min_GeV"]:
            missing.append("pt_bin_width_must_be_positive")

        if "y_min" in parsed and "y_max" in parsed and parsed["y_max"] <= parsed["y_min"]:
            missing.append("rapidity_bin_width_must_be_positive")

        for field in FRACTION_FIELDS:
            if field in parsed and not (0 < parsed[field] <= 1):
                missing.append(f"{field}_must_be_in_0_1")

        for source_field, sha_field in PROVENANCE_PAIRS:
            if not row.get(source_field, "").strip():
                missing.append(source_field)
            if not row.get(sha_field, "").strip():
                missing.append(sha_field)

        if missing:
            all_ready = False

        scaffold_row = scaffold_by_bin.get(bin_id, {})
        report.append(
            {
                "bin_id": bin_id,
                "topology": row.get("topology", ""),
                "status": "ready_for_calculation" if not missing else "blocked",
                "missing_or_invalid_fields": ";".join(sorted(set(missing))),
                "scaffold_cross_section_status": scaffold_row.get("cross_section_status", ""),
                "scaffold_next_required_action": scaffold_row.get("next_required_action", ""),
            }
        )

    missing_bins = sorted(set(scaffold_by_bin) - seen_bins)
    for bin_id in missing_bins:
        all_ready = False
        scaffold_row = scaffold_by_bin[bin_id]
        report.append(
            {
                "bin_id": bin_id,
                "topology": scaffold_row["topology"],
                "status": "blocked",
                "missing_or_invalid_fields": "row_missing_from_input",
                "scaffold_cross_section_status": scaffold_row["cross_section_status"],
                "scaffold_next_required_action": scaffold_row["next_required_action"],
            }
        )

    return report, all_ready


def quadrature(values: list[float]) -> float:
    return math.sqrt(sum(value * value for value in values))


def uses_an_total_systematic_override(row: dict[str, str]) -> bool:
    return AN_TOTAL_SYSTEMATIC_POLICY_MARKER in row.get("other_syst_source", "")


def compute_rows(
    rows: list[dict[str, str]],
    branching_fraction: float,
    branching_fraction_rel_unc: float,
    particle_antiparticle_factor: float,
) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for row in rows:
        values = {field: as_float(row, field) for field in NUMERIC_FIELDS}
        delta_pt = values["pt_max_GeV"] - values["pt_min_GeV"]
        delta_y = values["y_max"] - values["y_min"]
        prompt_corrected_yield = values["raw_yield"] * values["prompt_fraction"]
        denominator = (
            particle_antiparticle_factor
            * values["luminosity_nb_inv"]
            * branching_fraction
            * delta_pt
            * delta_y
            * values["event_efficiency"]
            * values["trigger_efficiency"]
            * values["prescale"]
            * values["d0_efficiency"]
            * values["emd_pileup_efficiency"]
        )
        cross_section = prompt_corrected_yield / denominator
        stat_unc = values["raw_yield_stat_unc"] * values["prompt_fraction"] / denominator
        component_syst_rel = quadrature(
            [
                values["luminosity_rel_unc"],
                branching_fraction_rel_unc,
                values["prescale_rel_unc"],
                values["trigger_rel_unc"],
                values["event_efficiency_rel_unc"],
                values["d0_efficiency_rel_unc"],
                values["prompt_fraction_rel_unc"],
                values["emd_pileup_rel_unc"],
            ]
        )
        if uses_an_total_systematic_override(row):
            syst_rel = values["other_syst_rel_unc"]
        else:
            syst_rel = quadrature([component_syst_rel, values["other_syst_rel_unc"]])
        syst_unc = cross_section * syst_rel
        total_unc = quadrature([stat_unc, syst_unc])

        output.append(
            {
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "bin_id": row["bin_id"],
                "pt_min_GeV": values["pt_min_GeV"],
                "pt_max_GeV": values["pt_max_GeV"],
                "y_min": values["y_min"],
                "y_max": values["y_max"],
                "delta_pt_GeV": delta_pt,
                "delta_y": delta_y,
                "raw_yield": values["raw_yield"],
                "raw_yield_stat_unc": values["raw_yield_stat_unc"],
                "prompt_corrected_yield": prompt_corrected_yield,
                "luminosity_nb_inv": values["luminosity_nb_inv"],
                "branching_fraction": branching_fraction,
                "particle_antiparticle_factor": particle_antiparticle_factor,
                "prescale": values["prescale"],
                "trigger_efficiency": values["trigger_efficiency"],
                "event_efficiency": values["event_efficiency"],
                "d0_efficiency": values["d0_efficiency"],
                "prompt_fraction": values["prompt_fraction"],
                "emd_pileup_efficiency": values["emd_pileup_efficiency"],
                "denominator": denominator,
                "d2sigma_dpTdy_nb_per_GeV": cross_section,
                "stat_unc_nb_per_GeV": stat_unc,
                "syst_rel_unc": syst_rel,
                "syst_unc_nb_per_GeV": syst_unc,
                "total_unc_nb_per_GeV": total_unc,
            }
        )
    return output


def make_plot(rows: list[dict[str, object]], path: Path) -> None:
    import matplotlib.pyplot as plt

    topologies = ["Xn0n", "0nXn"]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), sharey=False)
    for axis, topology in zip(axes, topologies, strict=True):
        subset = [row for row in rows if row["topology"] == topology]
        finite_upper_values: list[float] = []
        for pt_range in sorted({(row["pt_min_GeV"], row["pt_max_GeV"]) for row in subset}):
            pt_min, pt_max = pt_range
            pts = [row for row in subset if row["pt_min_GeV"] == pt_min and row["pt_max_GeV"] == pt_max]
            pts = sorted(pts, key=lambda item: (item["y_min"], item["y_max"]))
            pts = [
                row
                for row in pts
                if math.isfinite(float(row["d2sigma_dpTdy_nb_per_GeV"]))
                and math.isfinite(float(row["total_unc_nb_per_GeV"]))
            ]
            if not pts:
                continue
            x = [(row["y_min"] + row["y_max"]) / 2 for row in pts]
            y = [row["d2sigma_dpTdy_nb_per_GeV"] for row in pts]
            yerr = [row["total_unc_nb_per_GeV"] for row in pts]
            finite_upper_values.extend(float(value) + float(error) for value, error in zip(y, yerr, strict=True))
            axis.errorbar(x, y, yerr=yerr, marker="o", capsize=3, linewidth=1.3, label=f"{pt_min:g}-{pt_max:g} GeV")
        if finite_upper_values:
            axis.set_ylim(bottom=0.0, top=1.15 * max(finite_upper_values))
        axis.set_title(f"{topology} ({subset[0]['photon_direction_label'] if subset else ''})")
        axis.set_xlabel("D0 rapidity bin center")
        axis.grid(True, alpha=0.25)
        if axis.get_legend_handles_labels()[0]:
            axis.legend(fontsize=8)
    axes[0].set_ylabel(r"$d^2\sigma/(dp_T\,dy)$ [nb/GeV]")
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.15, top=0.88, wspace=0.25)
    fig.savefig(path, dpi=180)
    plt.close(fig)


def write_summary(
    path: Path,
    input_path: Path,
    final_table: Path,
    final_plot: Path,
    rows: list[dict[str, object]],
    branching_fraction: float,
    branching_fraction_rel_unc: float,
    particle_antiparticle_factor: float,
) -> None:
    summary = {
        "input": str(input_path.relative_to(WORKDIR)),
        "final_table": str(final_table.relative_to(WORKDIR)),
        "final_plot": str(final_plot.relative_to(WORKDIR)),
        "rows": len(rows),
        "formula": (
            "d2sigma_dpTdy = raw_yield * prompt_fraction / "
            "(particle_antiparticle_factor * L * BR * delta_pt * delta_y * "
            "event_efficiency * trigger_efficiency * prescale * d0_efficiency * emd_pileup_efficiency)"
        ),
        "systematic_policy": (
            "Default: quadrature of promoted component uncertainties plus other_syst_rel_unc. "
            f"If other_syst_source contains {AN_TOTAL_SYSTEMATIC_POLICY_MARKER}, "
            "other_syst_rel_unc is an accepted AN total systematic override and is used directly."
        ),
        "branching_fraction": branching_fraction,
        "branching_fraction_rel_unc": branching_fraction_rel_unc,
        "particle_antiparticle_factor": particle_antiparticle_factor,
        "units": "nb/GeV when luminosity is supplied in nb^-1",
    }
    path.write_text(json.dumps(summary, indent=2) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scaffold", type=Path, default=SCAFFOLD)
    parser.add_argument("--input", type=Path, default=TEMPLATE)
    parser.add_argument("--template", type=Path, default=TEMPLATE)
    parser.add_argument("--preflight-report", type=Path, default=PREFLIGHT_REPORT)
    parser.add_argument("--preflight-summary", type=Path, default=PREFLIGHT_SUMMARY)
    parser.add_argument("--final-table", type=Path, default=FINAL_TABLE)
    parser.add_argument("--final-summary", type=Path, default=FINAL_SUMMARY)
    parser.add_argument("--final-plot", type=Path, default=FINAL_PLOT)
    parser.add_argument("--compute", action="store_true", help="write final table and plot; fails if preflight blocks")
    parser.add_argument("--branching-fraction", type=float, default=BRANCHING_FRACTION)
    parser.add_argument("--branching-fraction-rel-unc", type=float, default=BRANCHING_FRACTION_REL_UNC)
    parser.add_argument("--particle-antiparticle-factor", type=float, default=PARTICLE_ANTIPARTICLE_FACTOR)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    scaffold_rows = read_csv(args.scaffold, SCAFFOLD_COLUMNS)
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}

    if not args.template.exists():
        make_template(scaffold_rows, args.template)

    input_path = args.input
    if not input_path.exists():
        input_path = args.template

    input_rows = read_csv(input_path, INPUT_COLUMNS)
    report, all_ready = validate_input_rows(input_rows, scaffold_by_bin)
    write_csv(
        args.preflight_report,
        [
            "bin_id",
            "topology",
            "status",
            "missing_or_invalid_fields",
            "scaffold_cross_section_status",
            "scaffold_next_required_action",
        ],
        report,
    )

    blocked_rows = [row for row in report if row["status"] != "ready_for_calculation"]
    summary = {
        "input": str(input_path.relative_to(WORKDIR)),
        "template": str(args.template.relative_to(WORKDIR)),
        "preflight_report": str(args.preflight_report.relative_to(WORKDIR)),
        "total_rows": len(report),
        "ready_rows": len(report) - len(blocked_rows),
        "blocked_rows": len(blocked_rows),
        "all_ready": all_ready,
        "compute_requested": args.compute,
    }
    args.preflight_summary.write_text(json.dumps(summary, indent=2) + "\n")

    if args.compute:
        if not all_ready:
            print(json.dumps(summary, indent=2))
            print("Final cross sections were not written because preflight found blocked rows.", file=sys.stderr)
            return 2
        output_rows = compute_rows(
            input_rows,
            args.branching_fraction,
            args.branching_fraction_rel_unc,
            args.particle_antiparticle_factor,
        )
        write_csv(args.final_table, OUTPUT_COLUMNS, output_rows)
        make_plot(output_rows, args.final_plot)
        write_summary(
            args.final_summary,
            input_path,
            args.final_table,
            args.final_plot,
            output_rows,
            args.branching_fraction,
            args.branching_fraction_rel_unc,
            args.particle_antiparticle_factor,
        )
        summary["final_table"] = str(args.final_table.relative_to(WORKDIR))
        summary["final_plot"] = str(args.final_plot.relative_to(WORKDIR))

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
