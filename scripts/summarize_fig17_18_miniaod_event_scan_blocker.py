#!/usr/bin/env python3
"""Summarize the partial Figure 017/018 MINIAOD exact-event scan blocker."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"

PROGRESS = OUT_DIR / "figure017_018_data_packed_candidate_progress.jsonl"
SUMMARY_JSON = OUT_DIR / "figure017_018_miniaod_exact_event_scan_blocker_summary.json"
SUMMARY_CSV = OUT_DIR / "figure017_018_miniaod_exact_event_scan_partial_summary.csv"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    results = []
    if PROGRESS.exists():
        with PROGRESS.open() as handle:
            for line in handle:
                line = line.strip()
                if line:
                    results.append(json.loads(line))

    rows = []
    for item in results:
        fs = item["file_summary"]
        event_rows = item.get("event_rows", [])
        first_event = event_rows[0] if event_rows else {}
        rows.append(
            {
                "run": first_event.get("run", ""),
                "lumi": first_event.get("lumi", ""),
                "event": first_event.get("event", ""),
                "file": fs.get("file", ""),
                "open_status": fs.get("open_status", ""),
                "product_status": fs.get("product_status", ""),
                "events_scanned": fs.get("events_scanned", 0),
                "seeds_expected_in_file": fs.get("seeds_expected_in_file", 0),
                "seeds_matched_in_file": fs.get("seeds_matched_in_file", 0),
                "match_status": first_event.get("match_status", ""),
                "last_error": fs.get("last_error", ""),
            }
        )

    fieldnames = [
        "run",
        "lumi",
        "event",
        "file",
        "open_status",
        "product_status",
        "events_scanned",
        "seeds_expected_in_file",
        "seeds_matched_in_file",
        "match_status",
        "last_error",
    ]
    with SUMMARY_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    files_opened = sum(1 for row in rows if row["open_status"] == "opened")
    seeds_expected = sum(int(row["seeds_expected_in_file"]) for row in rows)
    seeds_matched = sum(int(row["seeds_matched_in_file"]) for row in rows)
    events_scanned = sum(int(row["events_scanned"]) for row in rows)
    summary = {
        "accepted_scope_requested": (
            "Partial MINIAOD exact run-lumi-event scan blocker evidence for the "
            "Figure 017/018 data-side charged-candidate path; not a plot input."
        ),
        "source_progress_jsonl": str(PROGRESS.relative_to(WORKDIR)),
        "source_progress_sha256": sha256(PROGRESS) if PROGRESS.exists() else "",
        "counts": {
            "progress_records": len(results),
            "files_attempted": len(rows),
            "files_opened": files_opened,
            "seeds_expected_in_attempted_files": seeds_expected,
            "seeds_matched_in_attempted_files": seeds_matched,
            "events_scanned_in_attempted_files": events_scanned,
        },
        "interpretation": [
            "The three DAS run/lumi-mapped MINIAOD files opened successfully.",
            "The exact selected run-lumi-event seeds were not found in those three files.",
            "The DAS map remains a run/lumi candidate map, not event-file truth.",
            "This justifies pivoting to a source that directly exposes event IDs and track arrays.",
        ],
        "limitations": [
            "Only 3 of the 40 mapped candidate MINIAOD files were scanned before interruption.",
            "No packed-candidate product was reached because no exact seed event was found.",
            "This does not prove the remaining 37 candidate MINIAOD files lack the seeds.",
            "This is not a charged-hadron spectrum, data/MC comparison, or plot-ready input.",
        ],
        "outputs": {
            "partial_summary_csv": str(SUMMARY_CSV.relative_to(WORKDIR)),
            "summary_json": str(SUMMARY_JSON.relative_to(WORKDIR)),
        },
    }
    with SUMMARY_JSON.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
