#!/usr/bin/env python3
"""Harvest and merge the final DLS3D prompt-fraction template campaign."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
WORKDIR = SCRIPT_DIR if (SCRIPT_DIR / "sidecars" / "chunk_manifest.csv").exists() else SCRIPT_DIR.parent
NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "final_dls3d_prompt_fraction_condor_2026-06-25"

DEFAULT_CHUNK_MANIFEST = (
    WORKDIR / "sidecars" / "chunk_manifest.csv"
    if (WORKDIR / "sidecars" / "chunk_manifest.csv").exists()
    else RUN_DIR / "sidecars" / "chunk_manifest.csv"
)
DEFAULT_FINAL_STACK = (
    WORKDIR / "final_correction_stack_scaffold.csv"
    if (WORKDIR / "final_correction_stack_scaffold.csv").exists()
    else NOTE_DIR / "final_correction_stack_scaffold.csv"
)
DEFAULT_RESULTS_DIR = Path("/eos/user/t/tewaldjr/d0_upc_2023/dls3d_prompt_fraction_20260625/results")
DEFAULT_HIST_DIR = Path("/eos/user/t/tewaldjr/d0_upc_2023/dls3d_prompt_fraction_20260625/histograms")
DEFAULT_AUDIT_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_condor_harvest_audit.csv"
DEFAULT_AUDIT_JSON = NOTE_DIR / "final_dls3d_prompt_fraction_condor_harvest_summary.json"
DEFAULT_MISSING_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_condor_missing_chunks.csv"
DEFAULT_MISSING_QUEUE = DEFAULT_CHUNK_MANIFEST.parent / "condor_missing_queue_from_harvest.txt"
DEFAULT_MERGED_ROOT = NOTE_DIR / "final_dls3d_prompt_fraction_template_histograms.root"
DEFAULT_HISTOGRAM_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_template_histograms.csv"
DEFAULT_TEMPLATE_SUMMARY = NOTE_DIR / "final_dls3d_prompt_fraction_template_summary.json"
DEFAULT_TEMPLATE_AUDIT = NOTE_DIR / "final_dls3d_prompt_fraction_template_audit.csv"

SIDE_BAND_SCALE = (1.89 - 1.84) / ((1.78 - 1.70) + (2.00 - 1.94))
OBSERVABLES = ["dls3d", "log10_dls3d"]

AUDIT_COLUMNS = [
    "chunk_id",
    "chunk_index",
    "mode",
    "source_id",
    "promptness",
    "photon_beam",
    "files_expected",
    "json_path",
    "json_exists",
    "json_valid",
    "json_status",
    "root_path",
    "root_exists",
    "source_files_opened",
    "events_seen",
    "histograms",
    "audit_status",
    "blocking_reason",
]

MISSING_COLUMNS = [
    "chunk_id",
    "chunk_index",
    "chunk_csv",
    "mode",
    "source_id",
    "files_expected",
    "output_json",
    "output_root",
    "blocking_reason",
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


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR.resolve()))
    except ValueError:
        return str(path)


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


def load_json(path: Path) -> tuple[dict[str, Any] | None, str]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text()), ""
    except Exception as exc:
        return None, repr(exc)


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except Exception:
        return default
    return out if math.isfinite(out) else default


def output_path(row: dict[str, str], override_dir: Path | None, suffix: str, key: str) -> Path:
    if override_dir is not None:
        return override_dir / f"{row['chunk_id']}{suffix}"
    return Path(row[key])


def resolve(path: Path) -> Path:
    return path if path.is_absolute() else WORKDIR / path


def load_final_bins(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in read_csv(path):
        out.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": f"{row['pt_min_GeV']}-{row['pt_max_GeV']}",
                "y_range": f"[{row['y_min']},{row['y_max']}]",
            }
        )
    return out


def audit_chunks(
    *,
    chunk_manifest: Path,
    results_dir: Path | None,
    hist_dir: Path | None,
    audit_csv: Path,
    audit_json: Path,
    missing_csv: Path,
    missing_queue: Path,
) -> dict[str, Any]:
    chunk_rows = read_csv(chunk_manifest)
    audit_rows: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []
    status_counts: Counter[str] = Counter()
    mode_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    events_seen = 0
    histograms_reported = 0
    selected_by_hist: defaultdict[str, float] = defaultdict(float)

    for row in chunk_rows:
        json_path = output_path(row, results_dir, ".json", "output_json")
        root_path = output_path(row, hist_dir, ".dls3d_template_hist.root", "output_root")
        payload, json_error = load_json(json_path)
        json_exists = json_path.exists()
        root_exists = root_path.exists()
        json_valid = payload is not None
        json_status = str(payload.get("status", "")) if payload else ("invalid" if json_exists else "missing")
        reasons: list[str] = []
        if not json_exists:
            reasons.append("JSON sidecar is missing")
        elif not json_valid:
            reasons.append(f"JSON sidecar is invalid: {json_error}")
        elif json_status != "succeeded":
            reasons.append(f"JSON status is {json_status}")
        if not root_exists:
            reasons.append("ROOT histogram file is missing")

        if payload:
            events_seen += as_int(payload.get("events_seen", 0))
            histograms_reported += as_int(payload.get("histograms", 0))
            for name, value in dict(payload.get("selected_by_hist", {})).items():
                selected_by_hist[str(name)] += as_float(value)

        audit_status = "ready" if not reasons else "blocked"
        status_counts[audit_status] += 1
        mode_counts[row.get("mode", "")] += 1
        source_counts[row.get("source_id", "")] += 1
        audit_rows.append(
            {
                "chunk_id": row["chunk_id"],
                "chunk_index": row.get("chunk_index", ""),
                "mode": row.get("mode", ""),
                "source_id": row.get("source_id", ""),
                "promptness": row.get("promptness", ""),
                "photon_beam": row.get("photon_beam", ""),
                "files_expected": row.get("files", ""),
                "json_path": str(json_path),
                "json_exists": str(json_exists).lower(),
                "json_valid": str(json_valid).lower(),
                "json_status": json_status,
                "root_path": str(root_path),
                "root_exists": str(root_exists).lower(),
                "source_files_opened": payload.get("input_files", 0) if payload else 0,
                "events_seen": payload.get("events_seen", 0) if payload else 0,
                "histograms": payload.get("histograms", 0) if payload else 0,
                "audit_status": audit_status,
                "blocking_reason": "; ".join(reasons),
            }
        )
        if reasons:
            missing_rows.append(
                {
                    "chunk_id": row["chunk_id"],
                    "chunk_index": row.get("chunk_index", ""),
                    "chunk_csv": row.get("chunk_csv", ""),
                    "mode": row.get("mode", ""),
                    "source_id": row.get("source_id", ""),
                    "files_expected": row.get("files", ""),
                    "output_json": str(json_path),
                    "output_root": str(root_path),
                    "blocking_reason": "; ".join(reasons),
                }
            )

    write_csv(audit_csv, audit_rows, AUDIT_COLUMNS)
    write_csv(missing_csv, missing_rows, MISSING_COLUMNS)
    missing_queue.parent.mkdir(parents=True, exist_ok=True)
    missing_queue.write_text("".join(f"{row['chunk_id']},{row['chunk_csv']}\n" for row in missing_rows))

    payload = {
        "status": "chunk_harvest_complete_ready_to_merge" if not missing_rows else "chunk_harvest_incomplete",
        "chunk_manifest": rel(chunk_manifest),
        "chunk_manifest_sha256": sha256(chunk_manifest),
        "expected_chunks": len(chunk_rows),
        "ready_chunks": status_counts["ready"],
        "blocked_chunks": status_counts["blocked"],
        "missing_or_failed_chunks": len(missing_rows),
        "chunks_by_mode": dict(sorted(mode_counts.items())),
        "chunks_by_source": dict(sorted(source_counts.items())),
        "events_seen_from_chunks": events_seen,
        "histograms_reported_from_chunks": histograms_reported,
        "selected_by_hist": dict(sorted(selected_by_hist.items())),
        "outputs": {
            "audit_csv": rel(audit_csv),
            "audit_csv_sha256": sha256(audit_csv),
            "summary_json": rel(audit_json),
            "missing_csv": rel(missing_csv),
            "missing_csv_sha256": sha256(missing_csv),
            "missing_queue": rel(missing_queue),
            "missing_queue_sha256": sha256(missing_queue),
        },
    }
    write_json(audit_json, payload)
    return payload


def import_root() -> Any:
    import ROOT

    ROOT.gROOT.SetBatch(True)
    return ROOT


def split_hist_name(name: str) -> tuple[str, str, str]:
    pieces = name.split("__")
    if len(pieces) != 3:
        return name, "", ""
    return pieces[0], pieces[1], pieces[2]


def merge_histograms(
    *,
    audit_csv: Path,
    merged_root: Path,
    histogram_csv: Path,
    final_stack: Path,
    template_audit: Path,
    template_summary: Path,
) -> dict[str, Any]:
    ROOT = import_root()
    audit_rows = read_csv(audit_csv)
    merged: dict[str, Any] = {}
    source_roots: list[str] = []
    for row in audit_rows:
        if row.get("audit_status") != "ready":
            continue
        root_path = Path(row["root_path"])
        root_file = ROOT.TFile.Open(str(root_path))
        if not root_file or root_file.IsZombie():
            continue
        source_roots.append(str(root_path))
        keys = root_file.GetListOfKeys()
        for index in range(keys.GetEntries()):
            key = keys.At(index)
            obj = key.ReadObj()
            if not obj.InheritsFrom("TH1"):
                continue
            name = obj.GetName()
            if name not in merged:
                clone = obj.Clone(name)
                clone.SetDirectory(0)
                merged[name] = clone
            else:
                merged[name].Add(obj)
        root_file.Close()

    # Add derived sideband-scaled and sideband-subtracted data histograms.
    for row in load_final_bins(final_stack):
        bin_id = row["bin_id"]
        for observable in OBSERVABLES:
            signal_name = f"data_signal__{bin_id}__{observable}"
            low_name = f"data_sideband_low__{bin_id}__{observable}"
            high_name = f"data_sideband_high__{bin_id}__{observable}"
            if signal_name not in merged or low_name not in merged or high_name not in merged:
                continue
            scaled_name = f"data_sideband_scaled__{bin_id}__{observable}"
            sub_name = f"data_signal_sideband_subtracted__{bin_id}__{observable}"
            scaled = merged[low_name].Clone(scaled_name)
            scaled.SetDirectory(0)
            scaled.Add(merged[high_name])
            scaled.Scale(SIDE_BAND_SCALE)
            subtracted = merged[signal_name].Clone(sub_name)
            subtracted.SetDirectory(0)
            subtracted.Add(scaled, -1.0)
            merged[scaled_name] = scaled
            merged[sub_name] = subtracted

    merged_root.parent.mkdir(parents=True, exist_ok=True)
    out_file = ROOT.TFile(str(merged_root), "RECREATE")
    for name in sorted(merged):
        merged[name].Write(name)
    metadata = {
        "source_roots": source_roots,
        "histograms_merged": len(merged),
        "sideband_scale": SIDE_BAND_SCALE,
    }
    ROOT.TNamed("metadata_json", json.dumps(metadata, sort_keys=True)).Write("metadata_json")
    out_file.Close()

    hist_rows: list[dict[str, Any]] = []
    for name in sorted(merged):
        category, bin_id, observable = split_hist_name(name)
        hist = merged[name]
        for index in range(1, hist.GetNbinsX() + 1):
            hist_rows.append(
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
    write_csv(histogram_csv, hist_rows, HISTOGRAM_COLUMNS)

    template_rows: list[dict[str, Any]] = []
    for row in load_final_bins(final_stack):
        bin_id = row["bin_id"]
        for observable in OBSERVABLES:
            signal = merged.get(f"data_signal__{bin_id}__{observable}")
            low = merged.get(f"data_sideband_low__{bin_id}__{observable}")
            high = merged.get(f"data_sideband_high__{bin_id}__{observable}")
            scaled = merged.get(f"data_sideband_scaled__{bin_id}__{observable}")
            subtracted = merged.get(f"data_signal_sideband_subtracted__{bin_id}__{observable}")
            prompt = merged.get(f"mc_prompt_signal__{bin_id}__{observable}")
            feeddown = merged.get(f"mc_feeddown_signal__{bin_id}__{observable}")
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
            template_rows.append(
                {
                    "bin_id": bin_id,
                    "topology": row["topology"],
                    "photon_direction_label": row["photon_direction_label"],
                    "pt_range_GeV": row["pt_range_GeV"],
                    "y_range": row["y_range"],
                    "observable": observable,
                    "data_signal_entries": f"{data_signal:.10g}",
                    "data_sideband_entries": f"{data_sideband:.10g}",
                    "data_sideband_scaled_entries": f"{data_scaled:.10g}",
                    "data_sideband_subtracted_entries": f"{data_sub:.10g}",
                    "data_sideband_subtracted_negative_bins": negative_bins,
                    "mc_prompt_entries": f"{prompt_entries:.10g}",
                    "mc_feeddown_entries": f"{feeddown_entries:.10g}",
                    "template_status": "ready_for_prompt_fraction_fit" if not reasons else "blocked_sparse_template_input",
                    "blocking_reason": "; ".join(reasons),
                }
            )
    write_csv(template_audit, template_rows, TEMPLATE_AUDIT_COLUMNS)
    ready_rows = sum(1 for row in template_rows if row["template_status"] == "ready_for_prompt_fraction_fit")
    payload = {
        "status": (
            "final_dls3d_template_histograms_ready_for_prompt_fraction_fit"
            if ready_rows == len(template_rows)
            else "final_dls3d_template_histograms_merged_with_sparse_bins"
        ),
        "observables": OBSERVABLES,
        "sideband_scale_signal_width_over_total_sideband_width": SIDE_BAND_SCALE,
        "source_chunk_roots": len(source_roots),
        "histograms_merged": len(merged),
        "template_rows": len(template_rows),
        "template_rows_ready": ready_rows,
        "template_rows_blocked_or_sparse": len(template_rows) - ready_rows,
        "outputs": {
            "merged_root": rel(merged_root),
            "merged_root_sha256": sha256(merged_root),
            "histogram_csv": rel(histogram_csv),
            "histogram_csv_sha256": sha256(histogram_csv),
            "template_audit": rel(template_audit),
            "template_audit_sha256": sha256(template_audit),
            "template_summary": rel(template_summary),
        },
    }
    write_json(template_summary, payload)
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-manifest", type=Path, default=DEFAULT_CHUNK_MANIFEST)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--hist-dir", type=Path, default=DEFAULT_HIST_DIR)
    parser.add_argument("--final-stack", type=Path, default=DEFAULT_FINAL_STACK)
    parser.add_argument("--audit-csv", type=Path, default=DEFAULT_AUDIT_CSV)
    parser.add_argument("--audit-json", type=Path, default=DEFAULT_AUDIT_JSON)
    parser.add_argument("--missing-csv", type=Path, default=DEFAULT_MISSING_CSV)
    parser.add_argument("--missing-queue", type=Path, default=DEFAULT_MISSING_QUEUE)
    parser.add_argument("--merged-root", type=Path, default=DEFAULT_MERGED_ROOT)
    parser.add_argument("--histogram-csv", type=Path, default=DEFAULT_HISTOGRAM_CSV)
    parser.add_argument("--template-audit", type=Path, default=DEFAULT_TEMPLATE_AUDIT)
    parser.add_argument("--template-summary", type=Path, default=DEFAULT_TEMPLATE_SUMMARY)
    parser.add_argument("--merge-histograms", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    chunk_manifest = resolve(args.chunk_manifest)
    final_stack = resolve(args.final_stack)
    audit_csv = resolve(args.audit_csv)
    audit_json = resolve(args.audit_json)
    missing_csv = resolve(args.missing_csv)
    missing_queue = resolve(args.missing_queue)
    merged_root = resolve(args.merged_root)
    histogram_csv = resolve(args.histogram_csv)
    template_audit = resolve(args.template_audit)
    template_summary = resolve(args.template_summary)
    harvest = audit_chunks(
        chunk_manifest=chunk_manifest,
        results_dir=args.results_dir,
        hist_dir=args.hist_dir,
        audit_csv=audit_csv,
        audit_json=audit_json,
        missing_csv=missing_csv,
        missing_queue=missing_queue,
    )
    if args.require_complete and harvest["missing_or_failed_chunks"]:
        print(json.dumps(harvest, indent=2, sort_keys=True))
        return 2
    if args.merge_histograms:
        merge = merge_histograms(
            audit_csv=audit_csv,
            merged_root=merged_root,
            histogram_csv=histogram_csv,
            final_stack=final_stack,
            template_audit=template_audit,
            template_summary=template_summary,
        )
        harvest["merge_summary"] = merge
        write_json(audit_json, harvest)
    print(json.dumps(harvest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
