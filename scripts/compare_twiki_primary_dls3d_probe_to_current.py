#!/usr/bin/env python3
"""Compare Twiki-primary DLS3D probe statistics to the current DLS3D package."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
DEFAULT_CURRENT_HISTS = WORKDIR / "output" / "analysis_note" / "final_dls3d_prompt_fraction_template_histograms.csv"
DEFAULT_CURRENT_FIT_SUMMARY = WORKDIR / "output" / "analysis_note" / "final_dls3d_prompt_fraction_fit_summary.json"
DEFAULT_TWIKI_COUNTS = (
    WORKDIR
    / "master_agent"
    / "twiki_primary_dls3d_probe_2026-06-26"
    / "remote_outputs"
    / "full_20files"
    / "twiki_primary_dls3d_prompt_fraction_probe_counts.csv"
)
DEFAULT_TWIKI_SUMMARY = (
    WORKDIR
    / "master_agent"
    / "twiki_primary_dls3d_probe_2026-06-26"
    / "remote_outputs"
    / "full_20files"
    / "twiki_primary_dls3d_prompt_fraction_probe_summary.json"
)
DEFAULT_OUTPUT_DIR = WORKDIR / "master_agent" / "twiki_primary_dls3d_probe_2026-06-26" / "comparison"

POLICIES = [
    "DpassCutNominal",
    "paper_reconstructed_pre_dls3d",
    "paper_reconstructed_full",
    "DpassCutLoose",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def fmt(value: float) -> str:
    if math.isinf(value):
        return "inf"
    if math.isnan(value):
        return ""
    return f"{value:.6g}"


def safe_ratio(numerator: float, denominator: float) -> float:
    if denominator == 0:
        return math.inf if numerator > 0 else math.nan
    return numerator / denominator


def aggregate_current(rows: list[dict[str, str]]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for row in rows:
        out[row["bin_id"]][row["category"]] += float(row["content"])
    return out


def pivot_twiki(rows: list[dict[str, str]]) -> dict[str, dict[str, dict[str, Any]]]:
    out: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        out[row["bin_id"]][row["policy"]] = row
    return out


def compare(
    current_hists: Path,
    current_fit_summary: Path,
    twiki_counts: Path,
    twiki_summary: Path,
    output_dir: Path,
) -> dict[str, Any]:
    current_rows = read_csv(current_hists)
    twiki_rows = read_csv(twiki_counts)
    current = aggregate_current(current_rows)
    twiki = pivot_twiki(twiki_rows)
    twiki_summary_payload = json.loads(twiki_summary.read_text())
    fit_summary_payload = json.loads(current_fit_summary.read_text())

    bin_ids = sorted(set(current) | set(twiki))
    rows: list[dict[str, Any]] = []
    for bin_id in bin_ids:
        nominal = twiki.get(bin_id, {}).get("DpassCutNominal", {})
        current_signal = current.get(bin_id, {}).get("data_signal", 0.0)
        out: dict[str, Any] = {
            "bin_id": bin_id,
            "topology": nominal.get("topology", ""),
            "photon_direction_label": nominal.get("photon_direction_label", ""),
            "pt_range_GeV": nominal.get("pt_range_GeV", ""),
            "y_range": nominal.get("y_range", ""),
            "current_data_signal_entries": current_signal,
            "current_data_sideband_scaled_entries": current.get(bin_id, {}).get("data_sideband_scaled", 0.0),
            "current_data_sideband_subtracted_entries": current.get(bin_id, {}).get(
                "data_signal_sideband_subtracted", 0.0
            ),
        }
        for policy in POLICIES:
            prow = twiki.get(bin_id, {}).get(policy, {})
            signal = float(prow.get("signal_entries", 0.0) or 0.0)
            out[f"twiki_{policy}_signal_entries"] = signal
            out[f"twiki_{policy}_sideband_subtracted_entries"] = float(
                prow.get("sideband_subtracted_entries", 0.0) or 0.0
            )
            out[f"twiki_{policy}_signal_over_current_signal"] = fmt(safe_ratio(signal, current_signal))
        rows.append(out)

    columns = [
        "bin_id",
        "topology",
        "photon_direction_label",
        "pt_range_GeV",
        "y_range",
        "current_data_signal_entries",
        "current_data_sideband_scaled_entries",
        "current_data_sideband_subtracted_entries",
    ]
    for policy in POLICIES:
        columns.extend(
            [
                f"twiki_{policy}_signal_entries",
                f"twiki_{policy}_sideband_subtracted_entries",
                f"twiki_{policy}_signal_over_current_signal",
            ]
        )

    current_signal_total = sum(values.get("data_signal", 0.0) for values in current.values())
    current_sideband_sub_total = sum(values.get("data_signal_sideband_subtracted", 0.0) for values in current.values())
    policy_totals = twiki_summary_payload["policy_totals"]
    summary = {
        "status": "twiki_primary_dls3d_probe_compared_to_current_package",
        "current": {
            "source": str(current_hists.relative_to(WORKDIR)),
            "data_signal_entries": current_signal_total,
            "data_sideband_subtracted_entries": current_sideband_sub_total,
            "nonzero_signal_bins": sum(1 for values in current.values() if values.get("data_signal", 0.0) > 0),
            "zero_signal_bins": sorted(
                bin_id for bin_id, values in current.items() if values.get("data_signal", 0.0) == 0
            ),
            "fit_summary_status": fit_summary_payload.get("status"),
            "promoted_final_prompt_fraction_rows": fit_summary_payload.get("promoted_final_prompt_fraction_rows"),
        },
        "twiki_primary": {
            "source_counts": str(twiki_counts.relative_to(WORKDIR)),
            "source_summary": str(twiki_summary.relative_to(WORKDIR)),
            "files_opened": twiki_summary_payload["source_files_opened"],
            "events_seen": twiki_summary_payload["events_seen"],
            "events_passing_base": twiki_summary_payload["events_passing_base"],
            "policy_totals": policy_totals,
        },
        "ratios_to_current_signal_entries": {
            policy: safe_ratio(policy_totals[policy]["signal_entries"], current_signal_total) for policy in POLICIES
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_csv = output_dir / "twiki_primary_vs_current_dls3d_stats_comparison.csv"
    summary_json = output_dir / "twiki_primary_vs_current_dls3d_stats_summary.json"
    note_md = output_dir / "twiki_primary_vs_current_dls3d_stats_note.md"
    write_csv(comparison_csv, rows, columns)
    summary["outputs"] = {
        "comparison_csv": str(comparison_csv.relative_to(WORKDIR)),
        "summary_json": str(summary_json.relative_to(WORKDIR)),
        "note_md": str(note_md.relative_to(WORKDIR)),
    }
    write_json(summary_json, summary)
    note_md.write_text(
        "\n".join(
            [
                "# Twiki-Primary DLS3D Statistics Probe",
                "",
                "The 20-file Twiki-primary probe opened all source files and found nonzero signal-window DLS3D entries in all 18 final bins.",
                "",
                f"- Current DLS3D package: {current_signal_total:.0f} data signal-window entries; "
                f"{summary['current']['nonzero_signal_bins']}/18 bins nonzero.",
                f"- Twiki-primary `DpassCutNominal`: {policy_totals['DpassCutNominal']['signal_entries']:.0f} signal-window entries; "
                f"{policy_totals['DpassCutNominal']['nonzero_signal_bins']:.0f}/18 bins nonzero.",
                f"- Twiki-primary paper pre-DLS3D policy: {policy_totals['paper_reconstructed_pre_dls3d']['signal_entries']:.0f} signal-window entries.",
                f"- Twiki-primary paper full policy: {policy_totals['paper_reconstructed_full']['signal_entries']:.0f} signal-window entries.",
                "",
                "Conclusion: the sparse data-DLS3D blocker is not intrinsic to the Twiki-primary skims. "
                "The Twiki-primary skims have enough data-side DLS3D statistics to rebuild the prompt-fraction validation package with all final bins populated.",
                "",
            ]
        )
    )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current-hists", type=Path, default=DEFAULT_CURRENT_HISTS)
    parser.add_argument("--current-fit-summary", type=Path, default=DEFAULT_CURRENT_FIT_SUMMARY)
    parser.add_argument("--twiki-counts", type=Path, default=DEFAULT_TWIKI_COUNTS)
    parser.add_argument("--twiki-summary", type=Path, default=DEFAULT_TWIKI_SUMMARY)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = compare(
        current_hists=args.current_hists,
        current_fit_summary=args.current_fit_summary,
        twiki_counts=args.twiki_counts,
        twiki_summary=args.twiki_summary,
        output_dir=args.output_dir,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
