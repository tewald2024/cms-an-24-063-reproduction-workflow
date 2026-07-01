#!/usr/bin/env python3
"""Map local pThat0 efficiency diagnostics onto the 18 final-stack bins.

This sidecar is a final-bin-shaped diagnostic proxy. It combines the existing
local pThat0 event-efficiency and D0-reco bookkeeping rows into the final
topology/signed-y scaffold, while preserving the caveat that the source
denominators are candidate-filtered, pThat0-only, unstitched, unreweighted, and
not approved as final correction-stack inputs.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
import textwrap
from collections import defaultdict
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np


RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_020"

FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
EVENT_EFF_BIN_CSV = DERIVED_DIR / "local_pthat0_event_efficiency_bin_summary.csv"
EVENT_EFF_SUMMARY = DERIVED_DIR / "local_pthat0_event_efficiency_diagnostic_summary.json"
D0_RECO_CSV = DERIVED_DIR / "local_pthat0_d0_reco_efficiency_diagnostic_summary.csv"
D0_RECO_SUMMARY = DERIVED_DIR / "local_pthat0_d0_reco_efficiency_diagnostic_summary.json"

OUT_CSV = DERIVED_DIR / "local_pthat0_final_stack_efficiency_proxy_map.csv"
OUT_SUMMARY = DERIVED_DIR / "local_pthat0_final_stack_efficiency_proxy_map_summary.json"
OUT_DASHBOARD = PLOT_DIR / "local_pthat0_final_stack_efficiency_proxy_map.png"

PROMOTION_STATUS = "diagnostic_only_local_pthat0_final_stack_efficiency_proxy_not_final"
PROXY_STATUS = "diagnostic_proxy_available_not_final"

CSV_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "abs_y_proxy_range",
    "source_beam",
    "event_denominator_events",
    "event_numerator_events",
    "event_efficiency",
    "event_efficiency_stat_uncertainty",
    "event_efficiency_rel_uncertainty",
    "d0_denominator_events",
    "d0_numerator_events",
    "d0_efficiency_conditional_on_event",
    "d0_efficiency_stat_uncertainty",
    "d0_efficiency_rel_uncertainty",
    "d0_efficiency_generated_denominator",
    "d0_efficiency_generated_denominator_stat_uncertainty",
    "source_event_efficiency_rows",
    "source_d0_efficiency_rows",
    "proxy_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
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


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text())


def format_value(value: object) -> object:
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return f"{value:.10g}"
    return value


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: format_value(row.get(column, "")) for column in CSV_COLUMNS})


def fmt_range(low: float, high: float) -> str:
    def fmt(value: float) -> str:
        if float(value).is_integer():
            return str(int(value))
        return f"{value:g}"

    return f"{fmt(low)}-{fmt(high)}"


def fmt_bracket_range(low: float, high: float) -> str:
    def fmt(value: float) -> str:
        if float(value).is_integer():
            return str(int(value))
        return f"{value:g}"

    return f"[{fmt(low)},{fmt(high)}]"


def final_abs_y_range(y_min: float, y_max: float) -> str:
    if y_min <= 0.0 <= y_max:
        low = 0.0
    else:
        low = min(abs(y_min), abs(y_max))
    high = max(abs(y_min), abs(y_max))
    return fmt_range(low, high)


def binomial_uncertainty(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return math.nan
    value = numerator / denominator
    return math.sqrt(max(value * (1.0 - value), 0.0) / denominator)


def ratio(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return math.nan
    return numerator / denominator


def rel_unc(uncertainty: float, value: float) -> float:
    if value <= 0.0 or not math.isfinite(value):
        return math.nan
    return uncertainty / value


def source_key(row: dict[str, str]) -> tuple[str, str, str]:
    return (row["beam"], row["pt_range_GeV"], row["abs_y_range"])


def grouped_source_rows(rows: list[dict[str, str]]) -> dict[tuple[str, str, str], list[dict[str, str]]]:
    grouped: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        if row["beam"] not in {"PhotonBeamA", "PhotonBeamB"}:
            continue
        if row["prompt_class"] not in {"prompt", "nonprompt"}:
            continue
        grouped[source_key(row)].append(row)
    return grouped


def require_two_source_rows(
    grouped: dict[tuple[str, str, str], list[dict[str, str]]],
    key: tuple[str, str, str],
    source_name: str,
) -> list[dict[str, str]]:
    rows = grouped.get(key, [])
    prompt_classes = {row["prompt_class"] for row in rows}
    if len(rows) != 2 or prompt_classes != {"prompt", "nonprompt"}:
        raise ValueError(f"{source_name} source key {key} must have prompt and nonprompt rows")
    return sorted(rows, key=lambda row: row["prompt_class"])


def sum_int(rows: list[dict[str, str]], column: str) -> int:
    return sum(int(float(row[column])) for row in rows)


def make_rows() -> list[dict[str, object]]:
    stack_rows = read_csv(FINAL_STACK)
    event_rows = grouped_source_rows(read_csv(EVENT_EFF_BIN_CSV))
    d0_rows = grouped_source_rows(read_csv(D0_RECO_CSV))

    out: list[dict[str, object]] = []
    for final in stack_rows:
        pt_min = float(final["pt_min_GeV"])
        pt_max = float(final["pt_max_GeV"])
        y_min = float(final["y_min"])
        y_max = float(final["y_max"])
        pt_range = fmt_range(pt_min, pt_max)
        abs_y_range = final_abs_y_range(y_min, y_max)
        beam = {
            "gammaN": "PhotonBeamA",
            "Ngamma": "PhotonBeamB",
        }[final["photon_direction_label"]]
        key = (beam, pt_range, abs_y_range)

        event_source = require_two_source_rows(event_rows, key, "event-efficiency")
        d0_source = require_two_source_rows(d0_rows, key, "D0-reco")

        event_den = sum_int(event_source, "denominator_events")
        event_num = sum_int(event_source, "matched_topology_zdc_gap_numerator")
        event_eff = ratio(event_num, event_den)
        event_unc = binomial_uncertainty(event_num, event_den)

        d0_generated_den = sum_int(d0_source, "generated_denominator_events")
        d0_den = sum_int(d0_source, "matched_topology_events")
        d0_num = sum_int(d0_source, "topology_selected_candidate_events")
        d0_eff_conditional = ratio(d0_num, d0_den)
        d0_unc_conditional = binomial_uncertainty(d0_num, d0_den)
        d0_eff_generated = ratio(d0_num, d0_generated_den)
        d0_unc_generated = binomial_uncertainty(d0_num, d0_generated_den)

        if event_den <= 0 or d0_den <= 0 or d0_num <= 0:
            proxy_status = "statistics_limited_or_missing_proxy_not_final"
        else:
            proxy_status = PROXY_STATUS

        out.append(
            {
                "bin_id": final["bin_id"],
                "topology": final["topology"],
                "photon_direction_label": final["photon_direction_label"],
                "pt_range_GeV": pt_range,
                "y_range": fmt_bracket_range(y_min, y_max),
                "abs_y_proxy_range": abs_y_range,
                "source_beam": beam,
                "event_denominator_events": event_den,
                "event_numerator_events": event_num,
                "event_efficiency": event_eff,
                "event_efficiency_stat_uncertainty": event_unc,
                "event_efficiency_rel_uncertainty": rel_unc(event_unc, event_eff),
                "d0_denominator_events": d0_den,
                "d0_numerator_events": d0_num,
                "d0_efficiency_conditional_on_event": d0_eff_conditional,
                "d0_efficiency_stat_uncertainty": d0_unc_conditional,
                "d0_efficiency_rel_uncertainty": rel_unc(d0_unc_conditional, d0_eff_conditional),
                "d0_efficiency_generated_denominator": d0_eff_generated,
                "d0_efficiency_generated_denominator_stat_uncertainty": d0_unc_generated,
                "source_event_efficiency_rows": ";".join(row["sample"] for row in event_source),
                "source_d0_efficiency_rows": ";".join(row["sample"] for row in d0_source),
                "proxy_status": proxy_status,
                "promotion_status": PROMOTION_STATUS,
                "blocking_gap": (
                    "Local pThat0 candidate-filtered proxy is not a full final-source, "
                    "D0-reweighted efficiency map."
                ),
                "next_action": (
                    "Replace with final event-efficiency and conditional D0-efficiency maps from "
                    "the final lxplus-validated 2024 Twiki sources after denominator production, final weights, uncertainties, "
                    "source files, and hashes."
                ),
            }
        )
    return out


def make_dashboard(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    OUT_DASHBOARD.parent.mkdir(parents=True, exist_ok=True)
    labels = [
        f"{row['photon_direction_label']}\n{row['pt_range_GeV']}\n{row['y_range']}"
        for row in rows
    ]
    x = np.arange(len(rows))
    event_values = np.array([float(row["event_efficiency"]) for row in rows])
    event_unc = np.array([float(row["event_efficiency_stat_uncertainty"]) for row in rows])
    d0_values = np.array([float(row["d0_efficiency_conditional_on_event"]) for row in rows])
    d0_unc = np.array([float(row["d0_efficiency_stat_uncertainty"]) for row in rows])
    colors = ["#2f7f95" if row["photon_direction_label"] == "gammaN" else "#c0922b" for row in rows]

    fig = plt.figure(figsize=(12.0, 8.0), facecolor="white")
    grid = fig.add_gridspec(3, 1, height_ratios=[1.0, 1.0, 0.7], hspace=0.45)

    ax_event = fig.add_subplot(grid[0])
    ax_event.bar(x, event_values, yerr=event_unc, color=colors, edgecolor="#202b35", linewidth=0.7, capsize=2)
    ax_event.set_ylim(max(0.95, float(event_values.min()) - 0.01), 1.002)
    ax_event.set_ylabel("Event proxy")
    ax_event.set_title("Local pThat0 event-efficiency proxy by final bin")
    ax_event.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_event.set_axisbelow(True)
    ax_event.set_xticks(x, [])

    ax_d0 = fig.add_subplot(grid[1])
    ax_d0.bar(x, d0_values, yerr=d0_unc, color=colors, edgecolor="#202b35", linewidth=0.7, capsize=2)
    ax_d0.set_ylim(0.0, min(1.0, float(d0_values.max()) + 0.08))
    ax_d0.set_ylabel("Conditional D0 proxy")
    ax_d0.set_title("Local pThat0 D0 topology-selected efficiency conditional on event selection")
    ax_d0.grid(axis="y", color="#d8dee6", linewidth=0.6)
    ax_d0.set_axisbelow(True)
    ax_d0.set_xticks(x, labels, rotation=0, fontsize=7)

    ax_text = fig.add_subplot(grid[2])
    ax_text.axis("off")
    caveat = textwrap.fill(
        "Final signed-y bins reuse abs(y)-binned local pThat0 source rows. The D0 proxy is "
        "topology-selected candidates divided by matched-topology events, so it can be paired "
        "with the separate event-efficiency proxy without double-counting the event selection. "
        "No values are promoted to the correction stack.",
        width=120,
        break_long_words=False,
    )
    text = (
        "Proxy-map conclusion:\n"
        f"{summary['bin_rows']} final-bin rows; {summary['gammaN_rows']} gammaN and "
        f"{summary['Ngamma_rows']} Ngamma rows; promoted final efficiency rows = 0.\n"
        f"event proxy range {float(summary['event_efficiency_min']):.4f}-"
        f"{float(summary['event_efficiency_max']):.4f}; conditional D0 proxy range "
        f"{float(summary['d0_efficiency_conditional_min']):.4f}-"
        f"{float(summary['d0_efficiency_conditional_max']):.4f}.\n\n"
        f"{caveat}"
    )
    ax_text.text(
        0.01,
        0.96,
        text,
        va="top",
        ha="left",
        fontsize=9.1,
        linespacing=1.3,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#ffffff", "edgecolor": "#b8c0cc", "linewidth": 0.9},
    )

    fig.suptitle("Local pThat0 final-stack efficiency proxy map", fontsize=16, fontweight="bold")
    fig.savefig(OUT_DASHBOARD, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_summary(rows: list[dict[str, object]]) -> dict[str, object]:
    event_values = [float(row["event_efficiency"]) for row in rows]
    d0_values = [float(row["d0_efficiency_conditional_on_event"]) for row in rows]
    event_rel = [float(row["event_efficiency_rel_uncertainty"]) for row in rows]
    d0_rel = [float(row["d0_efficiency_rel_uncertainty"]) for row in rows]
    unique_source_keys = {
        (row["source_beam"], row["pt_range_GeV"], row["abs_y_proxy_range"])
        for row in rows
    }
    event_summary = read_json(EVENT_EFF_SUMMARY)
    d0_summary = read_json(D0_RECO_SUMMARY)
    source_paths = {
        "final_correction_stack_scaffold": FINAL_STACK,
        "local_event_efficiency_bin_csv": EVENT_EFF_BIN_CSV,
        "local_event_efficiency_summary": EVENT_EFF_SUMMARY,
        "local_d0_reco_csv": D0_RECO_CSV,
        "local_d0_reco_summary": D0_RECO_SUMMARY,
    }
    return {
        "accepted_scope_requested": (
            "Final-stack-shaped diagnostic proxy from local pThat0 efficiency bookkeeping; "
            "not final correction-stack efficiency inputs."
        ),
        "promotion_status": PROMOTION_STATUS,
        "bin_rows": len(rows),
        "gammaN_rows": sum(1 for row in rows if row["photon_direction_label"] == "gammaN"),
        "Ngamma_rows": sum(1 for row in rows if row["photon_direction_label"] == "Ngamma"),
        "event_proxy_rows": sum(1 for row in rows if float(row["event_efficiency"]) > 0.0),
        "d0_proxy_rows": sum(1 for row in rows if float(row["d0_efficiency_conditional_on_event"]) > 0.0),
        "statistics_limited_or_missing_proxy_rows": sum(
            1 for row in rows if row["proxy_status"] != PROXY_STATUS
        ),
        "promoted_final_efficiency_rows": 0,
        "signed_y_bins_reuse_abs_y_proxy": True,
        "unique_source_beam_abs_y_bins": len(unique_source_keys),
        "event_denominator_events_total_with_signed_y_reuse": sum(
            int(row["event_denominator_events"]) for row in rows
        ),
        "d0_denominator_events_total_with_signed_y_reuse": sum(
            int(row["d0_denominator_events"]) for row in rows
        ),
        "d0_numerator_events_total_with_signed_y_reuse": sum(
            int(row["d0_numerator_events"]) for row in rows
        ),
        "event_efficiency_min": min(event_values),
        "event_efficiency_max": max(event_values),
        "event_efficiency_max_rel_uncertainty": max(event_rel),
        "d0_efficiency_conditional_min": min(d0_values),
        "d0_efficiency_conditional_max": max(d0_values),
        "d0_efficiency_conditional_max_rel_uncertainty": max(d0_rel),
        "source_event_efficiency_bin_rows": event_summary["bin_rows"],
        "source_d0_reco_bin_rows": d0_summary["bin_rows"],
        "d0_efficiency_definition": (
            "topology_selected_candidate_events / matched_topology_events; this is a "
            "diagnostic conditional D0 proxy, not the generated-denominator-relative "
            "topology-selected diagnostic."
        ),
        "outputs": {
            "proxy_csv": rel(OUT_CSV),
            "summary_json": rel(OUT_SUMMARY),
            "dashboard_png": rel(OUT_DASHBOARD),
        },
        "source_links": {key: rel(path) for key, path in source_paths.items()},
        "source_sha256": {key: sha256(path) for key, path in source_paths.items()},
        "remaining_blockers": [
            "Run generated-D0 denominators and selected numerators over the lxplus-validated 2024 forced-D0 forest inventory.",
            "Apply final-source bookkeeping, final D0 pT/y weights, and source hash propagation.",
            "Produce full generated-D0 denominators and selected-event/candidate numerators.",
            "Promote final event-efficiency and conditional D0-efficiency maps with uncertainties and hashes.",
        ],
    }


def main() -> None:
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    rows = make_rows()
    write_csv(OUT_CSV, rows)
    summary = make_summary(rows)
    make_dashboard(rows, summary)
    summary["outputs"]["dashboard_sha256"] = sha256(OUT_DASHBOARD)
    summary["proxy_csv_sha256"] = sha256(OUT_CSV)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
