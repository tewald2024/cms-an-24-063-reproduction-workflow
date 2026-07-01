#!/usr/bin/env python3
"""Aggregate trigger-denominator sidecar ROOT outputs into compact maps."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import signal
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
CAMPAIGN_DIR = (
    WORKDIR
    / "master_agent"
    / "real_cern_derivation_run_2026-06-15"
    / "derived_datasets"
    / "trigger_denominator_sidecar"
    / "crab_20260623_mit"
)
MANIFEST_CSV = CAMPAIGN_DIR / "output_manifest_20260623" / "trigger_denominator_sidecar_file_manifest.csv"
OUT_DIR = CAMPAIGN_DIR / "aggregated_20260623"

COUNT_FIELDS = [
    "events",
    "hltValid",
    "anyHltAccept",
    "zeroBiasAccept",
    "zdcAccept",
    "jetAccept",
    "upcAccept",
    "lowPtAccept",
    "highPtAccept",
    "zdc1nOrAccept",
    "zdc1nXorAccept",
    "zdc1nAsymXorAccept",
]
SUMMARY_FIELDS = {
    "events": "totalEvents",
    "hltValid": "hltValidEvents",
    "anyHltAccept": "anyHltAcceptEvents",
    "zeroBiasAccept": "zeroBiasAcceptEvents",
    "zdcAccept": "zdcAcceptEvents",
    "jetAccept": "jetAcceptEvents",
    "upcAccept": "upcAcceptEvents",
    "lowPtAccept": "lowPtAcceptEvents",
    "highPtAccept": "highPtAcceptEvents",
    "zdc1nOrAccept": "zdc1nOrAcceptEvents",
    "zdc1nXorAccept": "zdc1nXorAcceptEvents",
    "zdc1nAsymXorAccept": "zdc1nAsymXorAcceptEvents",
}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR))
    except ValueError:
        return str(path)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def import_root() -> Any:
    import ROOT  # type: ignore

    ROOT.gROOT.SetBatch(True)
    return ROOT


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def i64(tree: Any, name: str) -> int:
    return int(getattr(tree, name))


def f64(tree: Any, name: str) -> float:
    return float(getattr(tree, name))


def add_counts(target: dict[str, int], tree: Any) -> None:
    for field in COUNT_FIELDS:
        target[field] += i64(tree, field)


def add_summary_counts(target: dict[str, int], tree: Any) -> None:
    for out_name, branch_name in SUMMARY_FIELDS.items():
        target[out_name] += i64(tree, branch_name)


def counter_row(source_id: str, counts: dict[str, int], extra: dict[str, Any] | None = None) -> dict[str, Any]:
    row = {"source_id": source_id, **(extra or {})}
    for field in COUNT_FIELDS:
        row[field] = counts.get(field, 0)
    return row


def open_dir(root: Any, url: str) -> tuple[Any, Any, str]:
    root_file = root.TFile.Open(url, "READ")
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open {url}")
    directory = root_file.Get("triggerDenominatorSidecar")
    if not directory:
        root_file.Close()
        raise OSError(f"missing triggerDenominatorSidecar directory in {url}")
    return root_file, directory, ""


class FileReadTimeout(TimeoutError):
    """Raised when a ROOT sidecar file read exceeds the configured wall-time limit."""


def timeout_handler(signum: int, frame: Any) -> None:  # noqa: ARG001
    raise FileReadTimeout("timed out while reading ROOT sidecar file")


@contextmanager
def file_read_timeout(seconds: int) -> Any:
    if seconds <= 0:
        yield
        return
    previous_handler = signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)


def progress_message(index: int, total: int, status_counts: Counter[str]) -> None:
    print(
        json.dumps(
            {
                "progress": "trigger_denominator_sidecar_aggregation",
                "processed": index,
                "total": total,
                "status_counts": dict(sorted(status_counts.items())),
            },
            sort_keys=True,
        ),
        file=sys.stderr,
        flush=True,
    )


def aggregate(
    rows: list[dict[str, str]],
    limit: int | None = None,
    progress_every: int = 0,
    file_timeout_seconds: int = 0,
) -> dict[str, Any]:
    root = import_root()
    selected = rows[:limit] if limit is not None else rows
    source_counts: dict[str, defaultdict[str, int]] = defaultdict(lambda: defaultdict(int))
    lumi_counts: dict[tuple[str, int, int], defaultdict[str, int]] = defaultdict(lambda: defaultdict(int))
    bin_counts: dict[tuple[str, int, int, float, float, float, float], defaultdict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    path_counts: dict[tuple[str, str], dict[str, Any]] = {}
    status_counts: Counter[str] = Counter()
    failed_rows: list[dict[str, str]] = []

    total = len(selected)
    for index, row in enumerate(selected):
        source_id = row["source_id"]
        status_counts["attempted"] += 1
        try:
            root_file = None
            with file_read_timeout(file_timeout_seconds):
                root_file, directory, _ = open_dir(root, row["output_url"])
                summary = directory.Get("summary")
                if summary and summary.GetEntries():
                    summary.GetEntry(0)
                    add_summary_counts(source_counts[source_id], summary)
                    source_counts[source_id]["files"] += 1
                lumi_tree = directory.Get("lumiSummary")
                if lumi_tree:
                    for entry in range(lumi_tree.GetEntries()):
                        lumi_tree.GetEntry(entry)
                        key = (source_id, i64(lumi_tree, "run"), i64(lumi_tree, "lumi"))
                        add_counts(lumi_counts[key], lumi_tree)
                bin_tree = directory.Get("leadingTrackBins")
                if bin_tree:
                    for entry in range(bin_tree.GetEntries()):
                        bin_tree.GetEntry(entry)
                        key = (
                            source_id,
                            i64(bin_tree, "ptBin"),
                            i64(bin_tree, "etaBin"),
                            f64(bin_tree, "ptLow"),
                            f64(bin_tree, "ptHigh"),
                            f64(bin_tree, "etaLow"),
                            f64(bin_tree, "etaHigh"),
                        )
                        add_counts(bin_counts[key], bin_tree)
                trigger_tree = directory.Get("triggerPathCounts")
                if trigger_tree:
                    for entry in range(trigger_tree.GetEntries()):
                        trigger_tree.GetEntry(entry)
                        path_name = str(trigger_tree.pathName)
                        key = (source_id, path_name)
                        target = path_counts.setdefault(
                            key,
                            {
                                "source_id": source_id,
                                "pathName": path_name,
                                "eventsSeen": 0,
                                "eventsAccepted": 0,
                                "containsZeroBias": False,
                                "containsZdc": False,
                                "containsJet": False,
                                "containsUpc": False,
                                "containsLowPt": False,
                                "containsHighPt": False,
                            },
                        )
                        target["eventsSeen"] += i64(trigger_tree, "eventsSeen")
                        target["eventsAccepted"] += i64(trigger_tree, "eventsAccepted")
                        for flag in [
                            "containsZeroBias",
                            "containsZdc",
                            "containsJet",
                            "containsUpc",
                            "containsLowPt",
                            "containsHighPt",
                        ]:
                            target[flag] = target[flag] or bool(getattr(trigger_tree, flag))
                root_file.Close()
            status_counts["succeeded"] += 1
        except Exception as exc:  # noqa: BLE001 - failed files are summarized
            if root_file:
                root_file.Close()
            status_counts["failed"] += 1
            failed_rows.append(
                {
                    "source_id": source_id,
                    "output_index": row.get("output_index", str(index)),
                    "output_url": row["output_url"],
                    "error": repr(exc),
                }
            )
        if progress_every > 0 and (index + 1) % progress_every == 0:
            progress_message(index + 1, total, status_counts)
    if progress_every > 0:
        progress_message(total, total, status_counts)

    source_rows = [
        counter_row(source_id, counts, {"files": counts.get("files", 0)})
        for source_id, counts in sorted(source_counts.items())
    ]
    lumi_rows = [
        counter_row(source_id, counts, {"run": run, "lumi": lumi})
        for (source_id, run, lumi), counts in sorted(lumi_counts.items())
    ]
    bin_rows = [
        counter_row(
            source_id,
            counts,
            {
                "ptBin": pt_bin,
                "etaBin": eta_bin,
                "ptLow": pt_low,
                "ptHigh": pt_high,
                "etaLow": eta_low,
                "etaHigh": eta_high,
            },
        )
        for (source_id, pt_bin, eta_bin, pt_low, pt_high, eta_low, eta_high), counts in sorted(
            bin_counts.items()
        )
    ]
    path_rows = [dict(row) for _, row in sorted(path_counts.items())]
    return {
        "source_rows": source_rows,
        "lumi_rows": lumi_rows,
        "bin_rows": bin_rows,
        "path_rows": path_rows,
        "failed_rows": failed_rows,
        "status_counts": dict(sorted(status_counts.items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-csv", type=Path, default=MANIFEST_CSV)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--allow-unvalidated", action="store_true")
    parser.add_argument("--progress-every", type=int, default=0)
    parser.add_argument("--file-timeout-seconds", type=int, default=0)
    args = parser.parse_args()

    rows = read_csv(args.manifest_csv)
    if not args.allow_unvalidated:
        rows = [row for row in rows if row.get("validation_status") == "validated"]
    selected_rows = rows[: args.limit] if args.limit is not None else rows
    result = aggregate(
        rows,
        limit=args.limit,
        progress_every=args.progress_every,
        file_timeout_seconds=args.file_timeout_seconds,
    )

    source_csv = args.out_dir / "trigger_denominator_sidecar_source_summary.csv"
    lumi_csv = args.out_dir / "trigger_denominator_sidecar_lumi_summary.csv"
    bins_csv = args.out_dir / "trigger_denominator_sidecar_leading_track_bins.csv"
    paths_csv = args.out_dir / "trigger_denominator_sidecar_trigger_path_counts.csv"
    failures_csv = args.out_dir / "trigger_denominator_sidecar_aggregation_failures.csv"

    write_csv(source_csv, result["source_rows"], ["source_id", "files", *COUNT_FIELDS])
    write_csv(lumi_csv, result["lumi_rows"], ["source_id", "run", "lumi", *COUNT_FIELDS])
    write_csv(
        bins_csv,
        result["bin_rows"],
        ["source_id", "ptBin", "etaBin", "ptLow", "ptHigh", "etaLow", "etaHigh", *COUNT_FIELDS],
    )
    write_csv(
        paths_csv,
        result["path_rows"],
        [
            "source_id",
            "pathName",
            "eventsSeen",
            "eventsAccepted",
            "containsZeroBias",
            "containsZdc",
            "containsJet",
            "containsUpc",
            "containsLowPt",
            "containsHighPt",
        ],
    )
    write_csv(failures_csv, result["failed_rows"], ["source_id", "output_index", "output_url", "error"])

    summary = {
        "accepted_scope_requested": (
            "Aggregated trigger-denominator sidecar maps; not yet the final D0-binned "
            "trigger correction or luminosity/prescale promotion."
        ),
        "promotion_status": (
            "trigger_denominator_sidecar_aggregated"
            if not result["failed_rows"]
            else "trigger_denominator_sidecar_aggregation_with_failures"
        ),
        "manifest_csv": rel(args.manifest_csv),
        "manifest_csv_sha256": sha256(args.manifest_csv),
        "input_rows_after_validation_filter": len(selected_rows),
        "limit": args.limit,
        "status_counts": result["status_counts"],
        "source_rows": len(result["source_rows"]),
        "lumi_rows": len(result["lumi_rows"]),
        "leading_track_bin_rows": len(result["bin_rows"]),
        "trigger_path_rows": len(result["path_rows"]),
        "failed_rows": len(result["failed_rows"]),
        "outputs": {
            "source_summary_csv": rel(source_csv),
            "source_summary_csv_sha256": sha256(source_csv),
            "lumi_summary_csv": rel(lumi_csv),
            "lumi_summary_csv_sha256": sha256(lumi_csv),
            "leading_track_bins_csv": rel(bins_csv),
            "leading_track_bins_csv_sha256": sha256(bins_csv),
            "trigger_path_counts_csv": rel(paths_csv),
            "trigger_path_counts_csv_sha256": sha256(paths_csv),
            "failures_csv": rel(failures_csv),
            "failures_csv_sha256": sha256(failures_csv),
        },
        "next_action": (
            "Use the aggregated lumiSummary and leadingTrackBins maps to build the D0-binned "
            "trigger correction once luminosity, prescale, and accepted numerator convention are frozen."
        ),
    }
    summary_json = args.out_dir / "trigger_denominator_sidecar_aggregation_summary.json"
    summary_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
