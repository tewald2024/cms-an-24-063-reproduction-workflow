#!/usr/bin/env python3
"""Build a Twiki-primary data DLS3D prompt-fraction template package.

This keeps the existing official-MC prompt/feeddown template histograms and
replaces only the sparse data-side histograms with the Twiki-primary
`DpassCutNominal` DLS3D histograms produced by the lxplus probe.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)

WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "twiki_primary_dls3d_probe_2026-06-26"

DEFAULT_FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
DEFAULT_SOURCE_MC_HISTS = NOTE_DIR / "final_dls3d_prompt_fraction_template_histograms.csv"
DEFAULT_SOURCE_MC_SUMMARY = NOTE_DIR / "final_dls3d_prompt_fraction_template_summary.json"
DEFAULT_TWIKI_ROOT = (
    RUN_DIR
    / "remote_outputs"
    / "full_20files"
    / "twiki_primary_dls3d_prompt_fraction_probe_histograms.root"
)
DEFAULT_TWIKI_SUMMARY = (
    RUN_DIR
    / "remote_outputs"
    / "full_20files"
    / "twiki_primary_dls3d_prompt_fraction_probe_summary.json"
)
DEFAULT_OUT_PREFIX = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction"

SIDE_BAND_SCALE = (1.89 - 1.84) / ((1.78 - 1.70) + (2.00 - 1.94))
OBSERVABLE = "log10_dls3d"
POLICY = "DpassCutNominal"

DATA_WINDOWS = {
    "data_signal": "signal",
    "data_sideband_low": "sideband_low",
    "data_sideband_high": "sideband_high",
}

HISTOGRAM_COLUMNS = [
    "histogram",
    "category",
    "bin_id",
    "observable",
    "bin_index",
    "x_low",
    "x_high",
    "content",
    "error",
]

TEMPLATE_AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "observable",
    "data_signal_entries",
    "data_sideband_entries",
    "data_sideband_scaled_entries",
    "data_sideband_subtracted_entries",
    "data_sideband_subtracted_negative_bins",
    "mc_prompt_entries",
    "mc_feeddown_entries",
    "template_status",
    "blocking_reason",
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
    return f"{value:.10g}"


def load_final_bins(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in read_csv(path):
        pt_min = float(row["pt_min_GeV"])
        pt_max = float(row["pt_max_GeV"])
        y_min = float(row["y_min"])
        y_max = float(row["y_max"])
        rows.append(
            {
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "bin_id": row["bin_id"],
                "pt_range_GeV": f"{pt_min:g}-{pt_max:g}",
                "y_range": f"[{y_min:g},{y_max:g}]",
            }
        )
    return rows


def clone_as(hist: Any, name: str) -> Any:
    clone = hist.Clone(name)
    clone.SetTitle(name)
    clone.SetDirectory(0)
    return clone


def hist_from_rows(name: str, rows: list[dict[str, str]]) -> Any:
    rows = sorted(rows, key=lambda row: int(row["bin_index"]))
    if not rows:
        raise ValueError(f"empty histogram rows for {name}")
    nbins = len(rows)
    low = float(rows[0]["x_low"])
    high = float(rows[-1]["x_high"])
    hist = ROOT.TH1D(name, name, nbins, low, high)
    hist.Sumw2()
    for row in rows:
        index = int(row["bin_index"])
        hist.SetBinContent(index, float(row["content"]))
        hist.SetBinError(index, float(row["error"]))
    hist.SetDirectory(0)
    return hist


def histogram_rows(histograms: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name in sorted(histograms):
        hist = histograms[name]
        pieces = name.split("__")
        if len(pieces) != 3:
            continue
        category, bin_id, observable = pieces
        for index in range(1, hist.GetNbinsX() + 1):
            rows.append(
                {
                    "histogram": name,
                    "category": category,
                    "bin_id": bin_id,
                    "observable": observable,
                    "bin_index": index,
                    "x_low": f"{hist.GetXaxis().GetBinLowEdge(index):.8g}",
                    "x_high": f"{hist.GetXaxis().GetBinUpEdge(index):.8g}",
                    "content": f"{hist.GetBinContent(index):.10g}",
                    "error": f"{hist.GetBinError(index):.10g}",
                }
            )
    return rows


def write_root(path: Path, histograms: dict[str, Any], metadata: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    root_file = ROOT.TFile(str(path), "RECREATE")
    for name in sorted(histograms):
        hist = histograms[name].Clone(name)
        hist.SetDirectory(root_file)
        hist.Write(name)
    ROOT.TNamed("metadata_json", json.dumps(metadata, sort_keys=True)).Write("metadata_json")
    root_file.Close()


def load_existing_mc_histograms(path: Path) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in read_csv(path):
        if row["observable"] != OBSERVABLE:
            continue
        if not row["category"].startswith("mc_"):
            continue
        grouped[row["histogram"]].append(row)
    return {name: hist_from_rows(name, rows) for name, rows in grouped.items()}


def load_twiki_data_histograms(path: Path, bins: list[dict[str, Any]], policy: str) -> dict[str, Any]:
    root_file = ROOT.TFile.Open(str(path))
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open {path}")
    out: dict[str, Any] = {}
    try:
        for row in bins:
            bin_id = row["bin_id"]
            for category, source_window in DATA_WINDOWS.items():
                source_name = f"{policy}__{bin_id}__{source_window}"
                source = root_file.Get(source_name)
                if not source:
                    raise KeyError(f"missing Twiki-primary data histogram {source_name}")
                name = f"{category}__{bin_id}__{OBSERVABLE}"
                out[name] = clone_as(source, name)
    finally:
        root_file.Close()
    return out


def add_derived_data_histograms(histograms: dict[str, Any], bins: list[dict[str, Any]]) -> None:
    for row in bins:
        bin_id = row["bin_id"]
        signal = histograms[f"data_signal__{bin_id}__{OBSERVABLE}"]
        low = histograms[f"data_sideband_low__{bin_id}__{OBSERVABLE}"]
        high = histograms[f"data_sideband_high__{bin_id}__{OBSERVABLE}"]
        scaled_name = f"data_sideband_scaled__{bin_id}__{OBSERVABLE}"
        subtracted_name = f"data_signal_sideband_subtracted__{bin_id}__{OBSERVABLE}"
        scaled = low.Clone(scaled_name)
        scaled.SetTitle(scaled_name)
        scaled.SetDirectory(0)
        scaled.Add(high)
        scaled.Scale(SIDE_BAND_SCALE)
        subtracted = signal.Clone(subtracted_name)
        subtracted.SetTitle(subtracted_name)
        subtracted.SetDirectory(0)
        subtracted.Add(scaled, -1.0)
        histograms[scaled_name] = scaled
        histograms[subtracted_name] = subtracted


def build_audit(histograms: dict[str, Any], bins: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in bins:
        bin_id = row["bin_id"]
        signal = histograms.get(f"data_signal__{bin_id}__{OBSERVABLE}")
        low = histograms.get(f"data_sideband_low__{bin_id}__{OBSERVABLE}")
        high = histograms.get(f"data_sideband_high__{bin_id}__{OBSERVABLE}")
        scaled = histograms.get(f"data_sideband_scaled__{bin_id}__{OBSERVABLE}")
        subtracted = histograms.get(f"data_signal_sideband_subtracted__{bin_id}__{OBSERVABLE}")
        prompt = histograms.get(f"mc_prompt_signal__{bin_id}__{OBSERVABLE}")
        feeddown = histograms.get(f"mc_feeddown_signal__{bin_id}__{OBSERVABLE}")
        data_signal = float(signal.Integral()) if signal else 0.0
        data_sideband = (float(low.Integral()) if low else 0.0) + (float(high.Integral()) if high else 0.0)
        data_scaled = float(scaled.Integral()) if scaled else 0.0
        data_sub = float(subtracted.Integral()) if subtracted else 0.0
        prompt_entries = float(prompt.Integral()) if prompt else 0.0
        feeddown_entries = float(feeddown.Integral()) if feeddown else 0.0
        negative_bins = 0
        if subtracted:
            negative_bins = sum(
                1 for index in range(1, subtracted.GetNbinsX() + 1) if subtracted.GetBinContent(index) < 0.0
            )
        reasons: list[str] = []
        if data_signal <= 0.0:
            reasons.append("no selected data signal-window entries")
        if prompt_entries <= 0.0:
            reasons.append("no prompt MC template entries")
        if feeddown_entries <= 0.0:
            reasons.append("no feeddown MC template entries")
        rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "observable": OBSERVABLE,
                "data_signal_entries": fmt(data_signal),
                "data_sideband_entries": fmt(data_sideband),
                "data_sideband_scaled_entries": fmt(data_scaled),
                "data_sideband_subtracted_entries": fmt(data_sub),
                "data_sideband_subtracted_negative_bins": negative_bins,
                "mc_prompt_entries": fmt(prompt_entries),
                "mc_feeddown_entries": fmt(feeddown_entries),
                "template_status": "ready_for_prompt_fraction_fit" if not reasons else "blocked_sparse_template_input",
                "blocking_reason": "; ".join(reasons),
            }
        )
    return rows


def build_package(
    *,
    final_stack: Path,
    source_mc_hists: Path,
    source_mc_summary: Path,
    twiki_root: Path,
    twiki_summary: Path,
    out_prefix: Path,
    policy: str,
) -> dict[str, Any]:
    bins = load_final_bins(final_stack)
    histograms = load_existing_mc_histograms(source_mc_hists)
    histograms.update(load_twiki_data_histograms(twiki_root, bins, policy))
    add_derived_data_histograms(histograms, bins)
    audit_rows = build_audit(histograms, bins)

    out_root = out_prefix.with_name(f"{out_prefix.name}_template_histograms.root")
    out_csv = out_prefix.with_name(f"{out_prefix.name}_template_histograms.csv")
    out_audit = out_prefix.with_name(f"{out_prefix.name}_template_audit.csv")
    out_summary = out_prefix.with_name(f"{out_prefix.name}_template_summary.json")

    metadata = {
        "source": "twiki_primary_data_plus_existing_official_mc_templates",
        "data_policy": policy,
        "observable": OBSERVABLE,
        "sideband_scale": SIDE_BAND_SCALE,
        "twiki_root": rel(twiki_root),
        "source_mc_histograms": rel(source_mc_hists),
    }
    write_root(out_root, histograms, metadata)
    write_csv(out_csv, histogram_rows(histograms), HISTOGRAM_COLUMNS)
    write_csv(out_audit, audit_rows, TEMPLATE_AUDIT_COLUMNS)

    ready_rows = sum(row["template_status"] == "ready_for_prompt_fraction_fit" for row in audit_rows)
    twiki_summary_payload = json.loads(twiki_summary.read_text()) if twiki_summary.exists() else {}
    source_mc_summary_payload = json.loads(source_mc_summary.read_text()) if source_mc_summary.exists() else {}
    signal_entries = sum(float(row["data_signal_entries"]) for row in audit_rows)
    sideband_sub = sum(float(row["data_sideband_subtracted_entries"]) for row in audit_rows)
    payload = {
        "status": (
            "twiki_primary_dls3d_template_histograms_ready_for_prompt_fraction_fit"
            if ready_rows == len(audit_rows)
            else "twiki_primary_dls3d_template_histograms_with_sparse_bins"
        ),
        "observable": OBSERVABLE,
        "data_policy": policy,
        "template_rows": len(audit_rows),
        "template_rows_ready": ready_rows,
        "template_rows_blocked_or_sparse": len(audit_rows) - ready_rows,
        "data_signal_entries_total": signal_entries,
        "data_sideband_subtracted_entries_total": sideband_sub,
        "data_nonzero_signal_bins": sum(float(row["data_signal_entries"]) > 0.0 for row in audit_rows),
        "mc_source_template_status": source_mc_summary_payload.get("status", ""),
        "twiki_primary_source_files_opened": twiki_summary_payload.get("source_files_opened"),
        "twiki_primary_events_seen": twiki_summary_payload.get("events_seen"),
        "sideband_scale_signal_width_over_total_sideband_width": SIDE_BAND_SCALE,
        "outputs": {
            "merged_root": rel(out_root),
            "merged_root_sha256": sha256(out_root),
            "histogram_csv": rel(out_csv),
            "histogram_csv_sha256": sha256(out_csv),
            "template_audit": rel(out_audit),
            "template_audit_sha256": sha256(out_audit),
            "template_summary": rel(out_summary),
        },
        "sources": {
            "final_stack": rel(final_stack),
            "final_stack_sha256": sha256(final_stack),
            "source_mc_histograms": rel(source_mc_hists),
            "source_mc_histograms_sha256": sha256(source_mc_hists),
            "source_mc_summary": rel(source_mc_summary),
            "source_mc_summary_sha256": sha256(source_mc_summary) if source_mc_summary.exists() else "",
            "twiki_primary_histograms_root": rel(twiki_root),
            "twiki_primary_histograms_root_sha256": sha256(twiki_root),
            "twiki_primary_summary": rel(twiki_summary),
            "twiki_primary_summary_sha256": sha256(twiki_summary) if twiki_summary.exists() else "",
        },
    }
    write_json(out_summary, payload)
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final-stack", type=Path, default=DEFAULT_FINAL_STACK)
    parser.add_argument("--source-mc-hists", type=Path, default=DEFAULT_SOURCE_MC_HISTS)
    parser.add_argument("--source-mc-summary", type=Path, default=DEFAULT_SOURCE_MC_SUMMARY)
    parser.add_argument("--twiki-root", type=Path, default=DEFAULT_TWIKI_ROOT)
    parser.add_argument("--twiki-summary", type=Path, default=DEFAULT_TWIKI_SUMMARY)
    parser.add_argument("--out-prefix", type=Path, default=DEFAULT_OUT_PREFIX)
    parser.add_argument("--policy", default=POLICY)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = build_package(
        final_stack=args.final_stack,
        source_mc_hists=args.source_mc_hists,
        source_mc_summary=args.source_mc_summary,
        twiki_root=args.twiki_root,
        twiki_summary=args.twiki_summary,
        out_prefix=args.out_prefix,
        policy=args.policy,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
