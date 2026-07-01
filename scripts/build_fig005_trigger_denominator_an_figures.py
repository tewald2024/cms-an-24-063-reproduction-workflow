#!/usr/bin/env python3
"""Build AN-facing trigger-denominator sidecar figures.

The inputs are the promoted full trigger-denominator sidecar aggregate and the
explicitly promoted high-pT trigger-correction scaffold.  The outputs are
appendix-quality figures that make the trigger-correction provenance visible in
the rebuilt analysis note.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
DERIVED_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15" / "derived_datasets"
AGGREGATE_DIR = (
    DERIVED_DIR
    / "trigger_denominator_sidecar"
    / "crab_20260623_mit"
    / "merged_aggregated_20260624_final_condor"
)
SCAFFOLD_CSV = (
    DERIVED_DIR
    / "highpt_trigger_correction_scaffold"
    / "highpt_trigger_correction_scaffold_20260624_full_triggerdenom_condor_leading_track_y_overlap_recorded_hlt_highpt.csv"
)
PLOT_DIR = WORKDIR / "plots" / "figure_005"
NOTE_DIR = WORKDIR / "output" / "analysis_note"

SOURCE_CSV = AGGREGATE_DIR / "trigger_denominator_sidecar_source_summary.csv"
BIN_CSV = AGGREGATE_DIR / "trigger_denominator_sidecar_leading_track_bins.csv"
PATH_CSV = AGGREGATE_DIR / "trigger_denominator_sidecar_trigger_path_counts.csv"
SUMMARY_JSON = AGGREGATE_DIR / "trigger_denominator_sidecar_aggregation_summary.json"

OUT_PROVENANCE = PLOT_DIR / "figure005_highpt_trigger_sidecar_provenance.png"
OUT_MATRIX = PLOT_DIR / "figure005_highpt_trigger_correction_matrix.png"
OUT_SUMMARY = NOTE_DIR / "figure005_highpt_trigger_denominator_an_figures_summary.json"

TARGET_PATHS = [
    "HLT_HIUPC_SingleJet8_ZDC1nXOR_MaxPixelCluster50000_v2",
    "HLT_HIUPC_SingleJet8_ZDC1nAsymXOR_MaxPixelCluster50000_v1",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def i(row: dict[str, str], field: str) -> int:
    return int(float(row.get(field, "0") or 0))


def f(row: dict[str, str], field: str) -> float:
    return float(row.get(field, "0") or 0.0)


def ratio(num: float, den: float) -> float:
    return num / den if den else 0.0


def short_path_name(path: str) -> str:
    return (
        path.replace("HLT_HIUPC_", "")
        .replace("_MaxPixelCluster50000", "")
        .replace("SingleJet8_", "Jet8 ")
        .replace("ZDC1nAsymXOR", "ZDC1n asym-XOR")
        .replace("ZDC1nXOR", "ZDC1n XOR")
    )


def setup_matplotlib() -> Any:
    os.environ.setdefault("MPLCONFIGDIR", str(WORKDIR / "tmp" / "matplotlib-config"))
    os.environ.setdefault("XDG_CACHE_HOME", str(WORKDIR / "tmp" / "font-cache"))
    os.environ.setdefault("FC_CACHEDIR", str(WORKDIR / "tmp" / "font-cache"))
    Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
    Path(os.environ["XDG_CACHE_HOME"]).mkdir(parents=True, exist_ok=True)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.labelsize": 10,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "legend.fontsize": 9,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )
    return plt


def flatten_png(path: Path) -> None:
    from PIL import Image

    image = Image.open(path)
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.getchannel("A"))
        background.save(path)
    elif image.mode != "RGB":
        image.convert("RGB").save(path)


def draw_provenance(
    plt: Any,
    source_rows: list[dict[str, str]],
    path_rows: list[dict[str, str]],
    scaffold_rows: list[dict[str, str]],
    aggregate_summary: dict[str, Any],
) -> None:
    import numpy as np

    source_labels = [row["source_id"].replace("rawprime", "RP") for row in source_rows]
    zdc_frac = [ratio(i(row, "zdcAccept"), i(row, "events")) for row in source_rows]
    jet_given_zdc = [ratio(i(row, "jetAccept"), i(row, "zdcAccept")) for row in source_rows]
    highpt_per_mille = [1000.0 * ratio(i(row, "highPtAccept"), i(row, "zdcAccept")) for row in source_rows]

    path_totals: dict[str, dict[str, int]] = defaultdict(lambda: {"seen": 0, "accepted": 0})
    for row in path_rows:
        if row["pathName"] not in set(TARGET_PATHS):
            continue
        path_totals[row["pathName"]]["seen"] += i(row, "eventsSeen")
        path_totals[row["pathName"]]["accepted"] += i(row, "eventsAccepted")
    path_labels = [short_path_name(path) for path in TARGET_PATHS if path in path_totals]
    path_accept = [path_totals[path]["accepted"] for path in TARGET_PATHS if path in path_totals]
    path_seen = [path_totals[path]["seen"] for path in TARGET_PATHS if path in path_totals]
    path_frac_per_mille = [1000.0 * ratio(acc, seen) for acc, seen in zip(path_accept, path_seen)]

    total_den = sum(i(row, "denominator_events") for row in scaffold_rows)
    total_num = sum(i(row, "numerator_events") for row in scaffold_rows)
    effs = [f(row, "trigger_efficiency") for row in scaffold_rows]
    corr = [f(row, "trigger_correction") for row in scaffold_rows]
    rel_unc = [100.0 * f(row, "trigger_efficiency_stat_unc_rel") for row in scaffold_rows]
    promoted = sum(1 for row in scaffold_rows if row.get("is_final_promoted") == "1")

    fig = plt.figure(figsize=(13.2, 8.0), constrained_layout=True)
    gs = fig.add_gridspec(2, 3, width_ratios=[1.25, 1.0, 1.05], height_ratios=[1.0, 0.92])
    ax_accept = fig.add_subplot(gs[0, 0])
    ax_highpt = fig.add_subplot(gs[0, 1])
    ax_paths = fig.add_subplot(gs[0, 2])
    ax_corr = fig.add_subplot(gs[1, 0:2])
    ax_text = fig.add_subplot(gs[1, 2])

    x = np.arange(len(source_labels))
    width = 0.36
    ax_accept.bar(x - width / 2, zdc_frac, width=width, color="#4477aa", label="ZDCOR / events")
    ax_accept.bar(x + width / 2, jet_given_zdc, width=width, color="#66a182", label="Jet / ZDCOR")
    ax_accept.set_xticks(x)
    ax_accept.set_xticklabels(source_labels)
    ax_accept.set_ylim(0.0, max(zdc_frac) * 1.18)
    ax_accept.set_ylabel("Fraction")
    ax_accept.set_title("Denominator source stability")
    ax_accept.legend(frameon=False, loc="upper right")
    ax_accept.grid(axis="y", alpha=0.22)

    ax_highpt.bar(source_labels, highpt_per_mille, color="#b55f4a")
    ax_highpt.set_ylabel("High-pT accepts / ZDCOR [per mille]")
    ax_highpt.set_title("High-pT numerator rate")
    ax_highpt.set_ylim(0.0, max(highpt_per_mille) * 1.22)
    ax_highpt.grid(axis="y", alpha=0.22)
    for tick in ax_highpt.get_xticklabels():
        tick.set_rotation(0)

    path_x = np.arange(len(path_labels))
    ax_paths.bar(path_x, path_frac_per_mille, color="#7b6bb1")
    ax_paths.set_xticks(path_x)
    ax_paths.set_xticklabels(path_labels, rotation=16, ha="right")
    ax_paths.set_ylabel("Accepts / seen [per mille]")
    ax_paths.set_title("Recorded target HLT paths")
    ax_paths.grid(axis="y", alpha=0.22)
    for xpos, accepted in zip(path_x, path_accept):
        ax_paths.text(xpos, path_frac_per_mille[xpos] * 1.025, f"{accepted/1000:.0f}k", ha="center", va="bottom", fontsize=8)

    topology_order = {"Xn0n": 0, "0nXn": 1}
    ordered = sorted(
        scaffold_rows,
        key=lambda row: (topology_order.get(row["topology"], 99), f(row, "pt_min_GeV"), f(row, "y_min")),
    )
    labels = [
        row["bin_id"]
        .replace("gammaN_", "gN ")
        .replace("Ngamma_", "Ng ")
        .replace("pt5_8", "5-8")
        .replace("pt8_12", "8-12")
        .replace("_yneg2_neg1", " [-2,-1]")
        .replace("_yneg1_0", " [-1,0]")
        .replace("_y0_pos1", " [0,1]")
        .replace("_ypos1_pos2", " [1,2]")
        for row in ordered
    ]
    eff_milli = [1000.0 * f(row, "trigger_efficiency") for row in ordered]
    err_milli = [1000.0 * f(row, "trigger_efficiency_stat_unc_abs") for row in ordered]
    colors = ["#4477aa" if row["topology"] == "Xn0n" else "#cc6677" for row in ordered]
    ax_corr.bar(np.arange(len(ordered)), eff_milli, yerr=err_milli, color=colors, capsize=2)
    ax_corr.set_xticks(np.arange(len(ordered)))
    ax_corr.set_xticklabels(labels, rotation=40, ha="right", fontsize=8)
    ax_corr.set_ylabel("Efficiency [per mille]")
    ax_corr.set_title("Promoted D0-bin high-pT trigger efficiency")
    ax_corr.set_ylim(0.0, max(eff_milli) * 1.22)
    ax_corr.grid(axis="y", alpha=0.22)
    ax_corr.text(
        0.01,
        0.95,
        "blue: Xn0n/gamma N; rose: 0nXn/N gamma",
        transform=ax_corr.transAxes,
        ha="left",
        va="top",
        fontsize=9,
        color="#333333",
    )

    ax_text.axis("off")
    input_rows = aggregate_summary.get("input_rows_after_validation_filter", "")
    status = aggregate_summary.get("promotion_status", "")
    text_lines = [
        "Full trigger-denominator sidecar",
        f"sources: {len(source_rows)} raw-prime shards",
        f"validated sidecar rows: {input_rows}",
        f"status: {status}",
        "",
        "Promoted scaffold",
        f"final high-pT rows: {promoted}/{len(scaffold_rows)}",
        f"sum ZDCOR denom.: {total_den/1e9:.2f}e9",
        f"sum high-pT num.: {total_num/1e6:.2f}e6",
        f"efficiency range: {1000*min(effs):.3f}-{1000*max(effs):.3f} per mille",
        f"correction range: {min(corr):.1f}-{max(corr):.1f}",
        f"stat. rel. unc.: {min(rel_unc):.3f}-{max(rel_unc):.3f}%",
    ]
    ax_text.text(
        0.02,
        0.98,
        "\n".join(text_lines),
        ha="left",
        va="top",
        fontsize=10.5,
        linespacing=1.38,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#f5f5f2", "edgecolor": "#b8b8ad"},
    )
    fig.suptitle("High-pT trigger correction: denominator provenance and promoted rows", fontsize=15)
    OUT_PROVENANCE.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PROVENANCE, dpi=190)
    plt.close(fig)
    flatten_png(OUT_PROVENANCE)


def y_bin_label(row: dict[str, str]) -> str:
    return str(row["y_range"]).replace("[", "").replace("]", "")


def draw_matrix(plt: Any, scaffold_rows: list[dict[str, str]]) -> None:
    import numpy as np

    y_order = ["[-2,-1]", "[-1,0]", "[0,1]", "[1,2]"]
    row_order = [
        ("Xn0n", "5-8", "Xn0n / gamma N, 5-8 GeV"),
        ("Xn0n", "8-12", "Xn0n / gamma N, 8-12 GeV"),
        ("0nXn", "5-8", "0nXn / N gamma, 5-8 GeV"),
        ("0nXn", "8-12", "0nXn / N gamma, 8-12 GeV"),
    ]
    by_key = {(row["topology"], row["pt_range_GeV"], row["y_range"]): row for row in scaffold_rows}

    corrections = np.full((len(row_order), len(y_order)), np.nan)
    efficiencies = np.full_like(corrections, np.nan)
    denominators = np.full_like(corrections, np.nan)
    rel_unc = np.full_like(corrections, np.nan)

    for row_idx, (topology, pt_range, _label) in enumerate(row_order):
        for col_idx, y_range in enumerate(y_order):
            row = by_key.get((topology, pt_range, y_range))
            if row is None:
                continue
            corrections[row_idx, col_idx] = f(row, "trigger_correction")
            efficiencies[row_idx, col_idx] = 1000.0 * f(row, "trigger_efficiency")
            denominators[row_idx, col_idx] = f(row, "denominator_events") / 1e6
            rel_unc[row_idx, col_idx] = 100.0 * f(row, "trigger_efficiency_stat_unc_rel")

    fig, axes = plt.subplots(1, 2, figsize=(12.8, 9.2), constrained_layout=True)
    cmap_corr = plt.get_cmap("viridis")
    im0 = axes[0].imshow(corrections, cmap=cmap_corr, aspect="auto")
    axes[0].set_title("Correction = 1 / efficiency")
    axes[0].set_xticks(range(len(y_order)))
    axes[0].set_xticklabels([v.replace("[", "").replace("]", "") for v in y_order])
    axes[0].set_yticks(range(len(row_order)))
    axes[0].set_yticklabels([label for *_unused, label in row_order])
    axes[0].set_xlabel("D0 rapidity bin")
    for row_idx in range(corrections.shape[0]):
        for col_idx in range(corrections.shape[1]):
            axes[0].text(
                col_idx,
                row_idx,
                f"{corrections[row_idx, col_idx]:.1f}\n{efficiencies[row_idx, col_idx]:.3f} per mille",
                ha="center",
                va="center",
                color="white",
                fontsize=9,
            )
    fig.colorbar(im0, ax=axes[0], fraction=0.045, pad=0.03, label="Trigger correction")

    im1 = axes[1].imshow(np.log10(denominators), cmap=plt.get_cmap("magma"), aspect="auto")
    axes[1].set_title("Matched ZDCOR denominator population")
    axes[1].set_xticks(range(len(y_order)))
    axes[1].set_xticklabels([v.replace("[", "").replace("]", "") for v in y_order])
    axes[1].set_yticks(range(len(row_order)))
    axes[1].set_yticklabels([])
    axes[1].set_xlabel("D0 rapidity bin")
    for row_idx in range(denominators.shape[0]):
        for col_idx in range(denominators.shape[1]):
            axes[1].text(
                col_idx,
                row_idx,
                f"{denominators[row_idx, col_idx]:.0f}M\n{rel_unc[row_idx, col_idx]:.3f}% stat.",
                ha="center",
                va="center",
                color="white",
                fontsize=9,
            )
    fig.colorbar(im1, ax=axes[1], fraction=0.045, pad=0.03, label="log10(denominator / million)")

    for ax in axes:
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.suptitle("Promoted high-pT trigger-correction inputs by final analysis bin", fontsize=15)
    OUT_MATRIX.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_MATRIX, dpi=190)
    plt.close(fig)
    flatten_png(OUT_MATRIX)


def main() -> int:
    for path in [SOURCE_CSV, BIN_CSV, PATH_CSV, SUMMARY_JSON, SCAFFOLD_CSV]:
        if not path.exists():
            raise FileNotFoundError(path)

    source_rows = read_csv(SOURCE_CSV)
    bin_rows = read_csv(BIN_CSV)
    path_rows = read_csv(PATH_CSV)
    scaffold_rows = read_csv(SCAFFOLD_CSV)
    aggregate_summary = json.loads(SUMMARY_JSON.read_text())

    plt = setup_matplotlib()
    draw_provenance(plt, source_rows, path_rows, scaffold_rows, aggregate_summary)
    draw_matrix(plt, scaffold_rows)

    summary = {
        "accepted_scope_requested": "AN-facing trigger-denominator sidecar provenance and promoted trigger-correction figures.",
        "promotion_status": "trigger_denominator_visual_evidence_added_to_an",
        "source_rows": len(source_rows),
        "leading_track_bin_rows": len(bin_rows),
        "trigger_path_rows": len(path_rows),
        "scaffold_rows": len(scaffold_rows),
        "promoted_scaffold_rows": sum(1 for row in scaffold_rows if row.get("is_final_promoted") == "1"),
        "aggregate_summary_status": aggregate_summary.get("promotion_status", ""),
        "aggregate_input_rows_after_validation_filter": aggregate_summary.get(
            "input_rows_after_validation_filter", ""
        ),
        "outputs": {
            "provenance_png": rel(OUT_PROVENANCE),
            "provenance_png_sha256": sha256(OUT_PROVENANCE),
            "correction_matrix_png": rel(OUT_MATRIX),
            "correction_matrix_png_sha256": sha256(OUT_MATRIX),
        },
        "input_files": {
            "source_summary_csv": rel(SOURCE_CSV),
            "source_summary_csv_sha256": sha256(SOURCE_CSV),
            "leading_track_bins_csv": rel(BIN_CSV),
            "leading_track_bins_csv_sha256": sha256(BIN_CSV),
            "trigger_path_counts_csv": rel(PATH_CSV),
            "trigger_path_counts_csv_sha256": sha256(PATH_CSV),
            "scaffold_csv": rel(SCAFFOLD_CSV),
            "scaffold_csv_sha256": sha256(SCAFFOLD_CSV),
            "aggregate_summary_json": rel(SUMMARY_JSON),
            "aggregate_summary_json_sha256": sha256(SUMMARY_JSON),
        },
        "next_action": (
            "Keep these figures as trigger-correction provenance.  A strict original-AN-equivalent "
            "pass would still need reviewer sign-off that recorded HLT high-pT numerator convention "
            "replaces the original L1/HLT turn-on map presentation."
        ),
    }
    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
