#!/usr/bin/env python3
"""Build AN-style merged-bin DLS3D validation artifacts.

The correction-input table is still populated in the 18 final analysis bins.
This builder adds the coarser validation view used by the source AN: one
2--5 GeV rapidity-integrated bin, four 5--8 GeV rapidity bins, and one
8--12 GeV rapidity-integrated bin.  Counts are topology-combined.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTE_DIR = ROOT / "output" / "analysis_note"
PROBE_COUNTS = (
    ROOT
    / "master_agent"
    / "twiki_primary_dls3d_probe_2026-06-26"
    / "remote_outputs"
    / "full_20files"
    / "twiki_primary_dls3d_prompt_fraction_probe_counts.csv"
)
FINAL_FITS = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_fit_results.csv"
PROMOTION_AUDIT = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_strict_input_promotion_audit.csv"
OUT_CSV = NOTE_DIR / "twiki_primary_dls3d_an_style_validation.csv"
OUT_TEX = NOTE_DIR / "twiki_primary_dls3d_an_style_validation_table.tex"
OUT_JSON = NOTE_DIR / "twiki_primary_dls3d_an_style_validation_summary.json"


AN_BINS = [
    {
        "an_bin_id": "an_pt2_5_yneg1_pos1",
        "pt_range_GeV": "2-5",
        "y_range": "[-1,1]",
        "display_label": r"$2<p_{\mathrm{T}}<5$, $-1<y<1$",
    },
    {
        "an_bin_id": "an_pt5_8_yneg2_neg1",
        "pt_range_GeV": "5-8",
        "y_range": "[-2,-1]",
        "display_label": r"$5<p_{\mathrm{T}}<8$, $-2<y<-1$",
    },
    {
        "an_bin_id": "an_pt5_8_yneg1_0",
        "pt_range_GeV": "5-8",
        "y_range": "[-1,0]",
        "display_label": r"$5<p_{\mathrm{T}}<8$, $-1<y<0$",
    },
    {
        "an_bin_id": "an_pt5_8_y0_pos1",
        "pt_range_GeV": "5-8",
        "y_range": "[0,1]",
        "display_label": r"$5<p_{\mathrm{T}}<8$, $0<y<1$",
    },
    {
        "an_bin_id": "an_pt5_8_ypos1_pos2",
        "pt_range_GeV": "5-8",
        "y_range": "[1,2]",
        "display_label": r"$5<p_{\mathrm{T}}<8$, $1<y<2$",
    },
    {
        "an_bin_id": "an_pt8_12_yneg2_pos2",
        "pt_range_GeV": "8-12",
        "y_range": "[-2,2]",
        "display_label": r"$8<p_{\mathrm{T}}<12$, $-2<y<2$",
    },
]

POLICIES = ["DpassCutNominal", "paper_reconstructed_pre_dls3d", "DpassCutLoose"]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def f(row: dict[str, str], key: str, default: float = math.nan) -> float:
    value = row.get(key, "")
    if value in ("", "nan", "NaN", None):
        return default
    try:
        return float(value)
    except ValueError:
        return default


def an_key(pt_range: str, y_range: str) -> tuple[str, str] | None:
    if pt_range == "8-12":
        return ("8-12", "[-2,2]")
    for spec in AN_BINS:
        if spec["pt_range_GeV"] == pt_range and spec["y_range"] == y_range:
            return (pt_range, y_range)
    return None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def tex_escape(text: str) -> str:
    return (
        text.replace("\\", r"\textbackslash{}")
        .replace("_", r"\_")
        .replace("%", r"\%")
        .replace("&", r"\&")
        .replace("#", r"\#")
    )


def build_rows() -> list[dict[str, object]]:
    probe_rows = read_csv(PROBE_COUNTS)
    fit_rows = read_csv(FINAL_FITS)
    promotion_rows = read_csv(PROMOTION_AUDIT)

    counts: dict[tuple[str, str, str], dict[str, float]] = defaultdict(lambda: defaultdict(float))
    final_bin_ids: dict[tuple[str, str], set[str]] = defaultdict(set)

    for row in probe_rows:
        policy = row["policy"]
        if policy not in POLICIES:
            continue
        key = an_key(row["pt_range_GeV"], row["y_range"])
        if key is None:
            continue
        bucket = counts[(policy, key[0], key[1])]
        bucket["signal_entries"] += f(row, "signal_entries", 0.0)
        bucket["sideband_scaled_entries"] += f(row, "sideband_scaled_entries", 0.0)
        bucket["sideband_subtracted_entries"] += f(row, "sideband_subtracted_entries", 0.0)
        bucket["mass_range_entries"] += f(row, "mass_range_entries", 0.0)
        bucket["finite_dls3d_signal_entries"] += f(row, "finite_dls3d_signal_entries", 0.0)
        final_bin_ids[key].add(row["bin_id"])

    fits_by_key: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in fit_rows:
        if row.get("observable") != "log10_dls3d":
            continue
        key = an_key(row["pt_range_GeV"], row["y_range"])
        if key is not None:
            fits_by_key[key].append(row)

    promotion_by_key: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in promotion_rows:
        key = an_key(row["pt_range_GeV"], row["y_range"])
        if key is not None:
            promotion_by_key[key].append(row)

    rows: list[dict[str, object]] = []
    for spec in AN_BINS:
        key = (spec["pt_range_GeV"], spec["y_range"])
        nominal = counts[("DpassCutNominal", key[0], key[1])]
        pre = counts[("paper_reconstructed_pre_dls3d", key[0], key[1])]
        loose = counts[("DpassCutLoose", key[0], key[1])]
        fits = fits_by_key[key]
        promotions = promotion_by_key[key]
        direct_rows = sum(1 for row in fits if row.get("fit_status") == "final_source_prompt_fraction_fit_available")
        boundary_rows = sum(1 for row in fits if row.get("fit_status") == "boundary_statistics_limited_final_source_fit")
        prompt_values = [f(row, "new_prompt_fraction") for row in promotions if math.isfinite(f(row, "new_prompt_fraction"))]
        prompt_unc = [f(row, "new_prompt_fraction_rel_unc") for row in promotions if math.isfinite(f(row, "new_prompt_fraction_rel_unc"))]
        final_bins = sorted({row["bin_id"] for row in promotions} | final_bin_ids.get(key, set()))

        rows.append(
            {
                "an_bin_id": spec["an_bin_id"],
                "display_label_tex": spec["display_label"],
                "pt_range_GeV": spec["pt_range_GeV"],
                "y_range": spec["y_range"],
                "topology_combination": "gammaN_plus_Ngamma",
                "final_bins_represented": len(final_bins),
                "final_bin_ids": ";".join(final_bins),
                "nominal_signal_entries": round(nominal["signal_entries"], 6),
                "nominal_sideband_subtracted_entries": round(nominal["sideband_subtracted_entries"], 6),
                "nominal_mass_range_entries": round(nominal["mass_range_entries"], 6),
                "pre_dls3d_signal_entries": round(pre["signal_entries"], 6),
                "pre_dls3d_sideband_subtracted_entries": round(pre["sideband_subtracted_entries"], 6),
                "loose_signal_entries": round(loose["signal_entries"], 6),
                "loose_sideband_subtracted_entries": round(loose["sideband_subtracted_entries"], 6),
                "pre_dls3d_over_nominal": round(pre["signal_entries"] / nominal["signal_entries"], 6)
                if nominal["signal_entries"]
                else "",
                "loose_over_nominal": round(loose["signal_entries"] / nominal["signal_entries"], 6)
                if nominal["signal_entries"]
                else "",
                "direct_final_bin_fit_rows": direct_rows,
                "boundary_profile_final_bin_rows": boundary_rows,
                "strict_prompt_fraction_min": round(min(prompt_values), 6) if prompt_values else "",
                "strict_prompt_fraction_max": round(max(prompt_values), 6) if prompt_values else "",
                "strict_prompt_fraction_rel_unc_max": round(max(prompt_unc), 6) if prompt_unc else "",
                "validation_role": "AN-style topology-combined statistics anchor; correction inputs remain final-bin propagated",
            }
        )
    return rows


def write_tex_table(rows: list[dict[str, object]]) -> None:
    lines = [
        r"\begin{table}[!htbp]",
        r"\centering",
        r"\caption{AN-style DLS3D validation statistics.  Counts are topology-combined, matching the coarser prompt-fraction validation layout of the source AN; the cross-section calculator uses the 18 final-bin propagated prompt-fraction inputs.}",
        r"\label{tab:an-style-dls3d-validation}",
        r"\footnotesize",
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        r"Validation bin & Final & Nominal & pre-DLS3D & pre/nom. & Boundary \\",
        r"\midrule",
    ]
    for row in rows:
        lines.append(
            "{} & {} & {:,.0f} & {:,.0f} & {:.2f} & {} \\\\".format(
                row["display_label_tex"],
                int(row["final_bins_represented"]),
                float(row["nominal_signal_entries"]),
                float(row["pre_dls3d_signal_entries"]),
                float(row["pre_dls3d_over_nominal"]),
                int(row["boundary_profile_final_bin_rows"]),
            )
        )
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\end{table}", ""])
    OUT_TEX.write_text("\n".join(lines))


def main() -> None:
    rows = build_rows()
    fieldnames = list(rows[0].keys())
    write_csv(OUT_CSV, rows, fieldnames)
    write_tex_table(rows)

    totals = {
        policy: {
            "signal_entries": 0.0,
            "sideband_subtracted_entries": 0.0,
        }
        for policy in POLICIES
    }
    for row in rows:
        totals["DpassCutNominal"]["signal_entries"] += float(row["nominal_signal_entries"])
        totals["DpassCutNominal"]["sideband_subtracted_entries"] += float(row["nominal_sideband_subtracted_entries"])
        totals["paper_reconstructed_pre_dls3d"]["signal_entries"] += float(row["pre_dls3d_signal_entries"])
        totals["paper_reconstructed_pre_dls3d"]["sideband_subtracted_entries"] += float(row["pre_dls3d_sideband_subtracted_entries"])
        totals["DpassCutLoose"]["signal_entries"] += float(row["loose_signal_entries"])
        totals["DpassCutLoose"]["sideband_subtracted_entries"] += float(row["loose_sideband_subtracted_entries"])

    summary = {
        "status": "an_style_dls3d_validation_ready",
        "source_probe_counts": str(PROBE_COUNTS.relative_to(ROOT)),
        "source_probe_counts_sha256": sha256(PROBE_COUNTS),
        "source_final_fits": str(FINAL_FITS.relative_to(ROOT)),
        "source_final_fits_sha256": sha256(FINAL_FITS),
        "source_promotion_audit": str(PROMOTION_AUDIT.relative_to(ROOT)),
        "source_promotion_audit_sha256": sha256(PROMOTION_AUDIT),
        "an_style_bins": len(rows),
        "topology_combination": "gammaN_plus_Ngamma",
        "nominal_signal_entries_total": totals["DpassCutNominal"]["signal_entries"],
        "pre_dls3d_signal_entries_total": totals["paper_reconstructed_pre_dls3d"]["signal_entries"],
        "loose_signal_entries_total": totals["DpassCutLoose"]["signal_entries"],
        "nominal_sideband_subtracted_entries_total": totals["DpassCutNominal"]["sideband_subtracted_entries"],
        "pre_dls3d_sideband_subtracted_entries_total": totals["paper_reconstructed_pre_dls3d"][
            "sideband_subtracted_entries"
        ],
        "pre_dls3d_total_gain_fraction": totals["paper_reconstructed_pre_dls3d"]["signal_entries"]
        / totals["DpassCutNominal"]["signal_entries"]
        - 1.0,
        "min_nominal_signal_entries_an_bin": min(float(row["nominal_signal_entries"]) for row in rows),
        "min_pre_dls3d_signal_entries_an_bin": min(float(row["pre_dls3d_signal_entries"]) for row in rows),
        "max_strict_prompt_fraction_rel_unc": max(float(row["strict_prompt_fraction_rel_unc_max"]) for row in rows),
        "strict_final_bins_represented": sum(int(row["final_bins_represented"]) for row in rows),
        "policy": (
            "Use AN-style merged DLS3D statistics as validation evidence.  Keep final "
            "18-bin prompt-fraction inputs and their boundary/profile or pT-merged "
            "uncertainties for the cross-section calculator."
        ),
        "outputs": {
            "csv": str(OUT_CSV.relative_to(ROOT)),
            "tex": str(OUT_TEX.relative_to(ROOT)),
            "json": str(OUT_JSON.relative_to(ROOT)),
        },
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
