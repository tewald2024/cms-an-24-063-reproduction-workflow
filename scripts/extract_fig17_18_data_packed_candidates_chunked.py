#!/usr/bin/env python3
"""Checkpointed Figure 017/018 data-side packed-candidate extraction."""

from __future__ import annotations

import csv
import hashlib
import json
import argparse
import subprocess
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"

SEED = OUT_DIR / "figure017_018_data_d0_event_seed_with_lumi.csv"
FILE_MAP = OUT_DIR / "figure017_018_data_miniaod_file_map.csv"

EVENT_OUT = OUT_DIR / "figure017_018_data_packed_candidate_event_summary.csv"
HIST_OUT = OUT_DIR / "figure017_018_data_packed_candidate_histograms.csv"
FILE_OUT = OUT_DIR / "figure017_018_data_packed_candidate_file_summary.csv"
JSON_OUT = OUT_DIR / "figure017_018_data_packed_candidate_summary.json"
PROGRESS_OUT = OUT_DIR / "figure017_018_data_packed_candidate_progress.jsonl"

PT_BINS = [0.0, 0.2, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 12.0, 20.0, 50.0, 100.0]
ETA_BINS = [-3.0, -2.4, -2.0, -1.0, 0.0, 1.0, 2.0, 2.4, 3.0]
MULT_BINS = list(range(0, 21)) + [25, 30, 40, 60, 100]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def event_key(row: dict[str, str]) -> tuple[int, int, int]:
    return (int(row["run"]), int(row["lumi"]), int(row["event"]))


def group_inputs(seed_rows: list[dict[str, str]], file_rows: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    seeds = {event_key(row): row for row in seed_rows}
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in file_rows:
        if row.get("query_status") != "file_for_run_lumi_found":
            continue
        key = event_key(row)
        seed = dict(seeds[key])
        seed["file"] = row["file"]
        grouped.setdefault(row["file"], []).append(seed)
    return grouped


def remote_scan_file(store_path: str, seed_rows: list[dict[str, str]], timeout: int) -> dict[str, object]:
    payload = {
        "store_path": store_path,
        "seed_rows": seed_rows,
        "pt_bins": PT_BINS,
        "eta_bins": ETA_BINS,
        "mult_bins": MULT_BINS,
    }
    remote_script = f'''
from DataFormats.FWLite import Events, Handle
import json
import sys
import traceback

payload = json.loads({json.dumps(payload)!r})
store_path = payload["store_path"]
seed_rows = payload["seed_rows"]
pt_bins = payload["pt_bins"]
eta_bins = payload["eta_bins"]
mult_bins = payload["mult_bins"]

def as_bool(value):
    return str(value) in ("1", "true", "True")

def key_from_row(row):
    return (int(row["run"]), int(row["lumi"]), int(row["event"]))

def bin_index(value, bins):
    for i in range(len(bins) - 1):
        if bins[i] <= value < bins[i + 1]:
            return (bins[i], bins[i + 1])
    return None

seeds = {{}}
for row in seed_rows:
    key = key_from_row(row)
    seeds[key] = {{
        "run": key[0],
        "lumi": key[1],
        "event": key[2],
        "passes_figure_017_hf9p2": as_bool(row["passes_figure_017_hf9p2"]),
        "passes_figure_018_hf15": as_bool(row["passes_figure_018_hf15"]),
        "figure_017_candidate_count": int(row["figure_017_candidate_count"]),
        "figure_018_candidate_count": int(row["figure_018_candidate_count"]),
        "min_hfemax_plus": float(row["min_hfemax_plus"]),
        "max_hfemax_plus": float(row["max_hfemax_plus"]),
        "min_d0_pt": float(row["min_d0_pt"]),
        "max_d0_pt": float(row["max_d0_pt"]),
        "min_d0_y": float(row["min_d0_y"]),
        "max_d0_y": float(row["max_d0_y"]),
    }}

hist_rows = []
event_rows = []
matched = set()
label_counts = {{}}
file_summary = {{
    "file": store_path,
    "xrootd_url": "root://cms-xrd-global.cern.ch/" + store_path,
    "seeds_expected_in_file": len(seeds),
    "events_scanned": 0,
    "seeds_matched_in_file": 0,
    "open_status": "not_opened",
    "product_status": "not_checked",
    "last_error": "",
}}

def fill(figure_id, observable, lo, hi, selection):
    hist_rows.append({{
        "figure_id": figure_id,
        "observable": observable,
        "bin_low": float(lo),
        "bin_high": float(hi),
        "raw_count": 1,
        "object_selection": selection,
    }})

handle = Handle("std::vector<pat::PackedCandidate>")
labels = [("packedPFCandidates", "", "RECO"), ("packedPFCandidates", "", "")]

try:
    events = Events(file_summary["xrootd_url"])
    file_summary["open_status"] = "opened"
    for event in events:
        file_summary["events_scanned"] += 1
        aux = event.eventAuxiliary()
        key = (int(aux.run()), int(aux.luminosityBlock()), int(aux.event()))
        if key not in seeds:
            continue
        used_label = None
        for label in labels:
            event.getByLabel(label, handle)
            if handle.isValid():
                used_label = label
                break
        if used_label is None:
            row = dict(seeds[key])
            row.update({{
                "file": store_path,
                "match_status": "event_found_product_missing",
                "packed_candidate_label": "",
                "total_packed_candidates": 0,
                "charged_candidates": 0,
                "charged_abs_eta_lt_2p4": 0,
                "charged_pt_gt_0p5": 0,
                "charged_pt_gt_0p5_abs_eta_lt_2p4": 0,
            }})
            event_rows.append(row)
            matched.add(key)
            continue
        file_summary["product_status"] = "valid"
        label_text = ",".join(used_label)
        label_counts[label_text] = label_counts.get(label_text, 0) + 1
        total = 0
        charged = 0
        charged_eta24 = 0
        charged_pt05 = 0
        charged_pt05_eta24 = 0
        for cand in handle.product():
            total += 1
            try:
                charge = cand.charge()
                pt = float(cand.pt())
                eta = float(cand.eta())
            except Exception:
                continue
            if charge == 0:
                continue
            charged += 1
            pass_eta = abs(eta) < 2.4
            pass_pt = pt > 0.5
            if pass_eta:
                charged_eta24 += 1
            if pass_pt:
                charged_pt05 += 1
            if pass_pt and pass_eta:
                charged_pt05_eta24 += 1
            figures = []
            if seeds[key]["passes_figure_017_hf9p2"]:
                figures.append("figure_017")
            if seeds[key]["passes_figure_018_hf15"]:
                figures.append("figure_018")
            for figure_id in figures:
                if pass_eta:
                    b = bin_index(pt, pt_bins)
                    if b:
                        fill(figure_id, "charged_pt_abs_eta_lt_2p4", b[0], b[1], "charge!=0 && abs(eta)<2.4")
                if pass_pt:
                    b = bin_index(eta, eta_bins)
                    if b:
                        fill(figure_id, "charged_eta_pt_gt_0p5", b[0], b[1], "charge!=0 && pt>0.5")
        figures = []
        if seeds[key]["passes_figure_017_hf9p2"]:
            figures.append("figure_017")
        if seeds[key]["passes_figure_018_hf15"]:
            figures.append("figure_018")
        for figure_id in figures:
            b = bin_index(charged_pt05_eta24, mult_bins)
            if b:
                fill(
                    figure_id,
                    "charged_candidate_multiplicity_pt_gt_0p5_abs_eta_lt_2p4",
                    b[0],
                    b[1],
                    "per-event count of charge!=0 && pt>0.5 && abs(eta)<2.4",
                )
        row = dict(seeds[key])
        row.update({{
            "file": store_path,
            "match_status": "event_found_product_valid",
            "packed_candidate_label": label_text,
            "total_packed_candidates": total,
            "charged_candidates": charged,
            "charged_abs_eta_lt_2p4": charged_eta24,
            "charged_pt_gt_0p5": charged_pt05,
            "charged_pt_gt_0p5_abs_eta_lt_2p4": charged_pt05_eta24,
        }})
        event_rows.append(row)
        matched.add(key)
        if len(matched) == len(seeds):
            break
except Exception as exc:
    file_summary["open_status"] = "error"
    file_summary["last_error"] = str(exc)
    traceback.print_exc(file=sys.stderr)

for key, seed in sorted(seeds.items()):
    if key in matched:
        continue
    row = dict(seed)
    row.update({{
        "file": store_path,
        "match_status": "event_not_found_in_mapped_file",
        "packed_candidate_label": "",
        "total_packed_candidates": 0,
        "charged_candidates": 0,
        "charged_abs_eta_lt_2p4": 0,
        "charged_pt_gt_0p5": 0,
        "charged_pt_gt_0p5_abs_eta_lt_2p4": 0,
    }})
    event_rows.append(row)

file_summary["seeds_matched_in_file"] = len(matched)
result = {{
    "file_summary": file_summary,
    "event_rows": event_rows,
    "hist_rows": hist_rows,
    "label_counts": label_counts,
}}
print("JSON_RESULT_START")
print(json.dumps(result, indent=2, sort_keys=True))
print("JSON_RESULT_END")
print("file=%s matched=%d expected=%d scanned=%d" % (store_path, len(matched), len(seeds), file_summary["events_scanned"]), file=sys.stderr)
'''
    command = [
        "ssh",
        "-o",
        "GSSAPIAuthentication=yes",
        "-o",
        "GSSAPIDelegateCredentials=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=20",
        "tewaldjr@lxplus930.cern.ch",
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; cd /tmp/CMSSW_14_1_0/src && eval $(scram runtime -sh) && python3 -",
    ]
    proc = subprocess.run(
        command,
        input=remote_script,
        text=True,
        capture_output=True,
        timeout=timeout,
        cwd=str(WORKDIR),
    )
    if proc.returncode != 0:
        return {
            "file_summary": {
                "file": store_path,
                "xrootd_url": "root://cms-xrd-global.cern.ch/" + store_path,
                "seeds_expected_in_file": len(seed_rows),
                "events_scanned": 0,
                "seeds_matched_in_file": 0,
                "open_status": "remote_error",
                "product_status": "not_checked",
                "last_error": proc.stderr[-4000:],
            },
            "event_rows": [],
            "hist_rows": [],
            "label_counts": {},
            "remote_stderr": proc.stderr.strip().splitlines(),
        }
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        return {
            "file_summary": {
                "file": store_path,
                "xrootd_url": "root://cms-xrd-global.cern.ch/" + store_path,
                "seeds_expected_in_file": len(seed_rows),
                "events_scanned": 0,
                "seeds_matched_in_file": 0,
                "open_status": "parse_error",
                "product_status": "not_checked",
                "last_error": proc.stdout[-2000:] + proc.stderr[-2000:],
            },
            "event_rows": [],
            "hist_rows": [],
            "label_counts": {},
            "remote_stderr": proc.stderr.strip().splitlines(),
        }
    result = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    result["remote_stderr"] = proc.stderr.strip().splitlines()
    return result


def load_progress(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    records: list[dict[str, object]] = []
    with path.open() as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def absolute_repo_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return WORKDIR / path


def collapse_hist(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    counts: dict[tuple[str, str, float, float, str], int] = {}
    for row in rows:
        key = (
            str(row["figure_id"]),
            str(row["observable"]),
            float(row["bin_low"]),
            float(row["bin_high"]),
            str(row["object_selection"]),
        )
        counts[key] = counts.get(key, 0) + int(row["raw_count"])
    denominators: dict[tuple[str, str], int] = {}
    for key, count in counts.items():
        denominators[(key[0], key[1])] = denominators.get((key[0], key[1]), 0) + count
    output = []
    for key, count in sorted(counts.items()):
        figure_id, observable, lo, hi, selection = key
        denom = denominators[(figure_id, observable)]
        output.append(
            {
                "figure_id": figure_id,
                "observable": observable,
                "bin_low": lo,
                "bin_high": hi,
                "raw_count": count,
                "unit_normalized_count": float(count) / float(denom) if denom else 0.0,
                "denominator_raw_count": denom,
                "object_selection": selection,
            }
        )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true", help="Keep existing progress and skip scanned files.")
    parser.add_argument("--file-map", type=Path, default=FILE_MAP, help="Run/lumi MINIAOD file map CSV.")
    parser.add_argument("--event-out", type=Path, default=EVENT_OUT, help="Event summary CSV output.")
    parser.add_argument("--hist-out", type=Path, default=HIST_OUT, help="Histogram CSV output.")
    parser.add_argument("--file-out", type=Path, default=FILE_OUT, help="File summary CSV output.")
    parser.add_argument("--json-out", type=Path, default=JSON_OUT, help="Summary JSON output.")
    parser.add_argument("--progress-out", type=Path, default=PROGRESS_OUT, help="Progress JSONL output.")
    parser.add_argument(
        "--max-new-files",
        type=int,
        default=0,
        help="Maximum number of additional MINIAOD files to scan in this invocation.",
    )
    parser.add_argument("--timeout", type=int, default=900, help="Per-file remote timeout in seconds.")
    args = parser.parse_args()
    for path_arg in ("file_map", "event_out", "hist_out", "file_out", "json_out", "progress_out"):
        setattr(args, path_arg, absolute_repo_path(getattr(args, path_arg)))

    seed_rows = read_csv(SEED)
    file_rows = read_csv(args.file_map)
    grouped = group_inputs(seed_rows, file_rows)
    event_rows: list[dict[str, object]] = []
    hist_raw_rows: list[dict[str, object]] = []
    file_summary_rows: list[dict[str, object]] = []
    label_counts: dict[str, int] = {}
    remote_stderr_by_file: dict[str, list[str]] = {}

    scanned_files: set[str] = set()
    if args.resume and args.progress_out.exists():
        for result in load_progress(args.progress_out):
            file_summary = result.get("file_summary", {})
            if file_summary.get("open_status") == "remote_error" and "Could not resolve hostname" in str(
                file_summary.get("last_error", "")
            ):
                continue
            event_rows.extend(result.get("event_rows", []))
            hist_raw_rows.extend(result.get("hist_rows", []))
            if file_summary:
                file_summary_rows.append(file_summary)
                scanned_files.add(str(file_summary.get("file", "")))
            for label, count in result.get("label_counts", {}).items():
                label_counts[label] = label_counts.get(label, 0) + int(count)
            if "file_summary" in result:
                remote_stderr_by_file[str(result["file_summary"].get("file", ""))] = result.get("remote_stderr", [])
    elif args.progress_out.exists():
        args.progress_out.unlink()

    to_scan = [(store_path, rows) for store_path, rows in sorted(grouped.items()) if store_path not in scanned_files]
    if args.max_new_files > 0:
        to_scan = to_scan[: args.max_new_files]

    for index, (store_path, rows) in enumerate(to_scan, start=1):
        print(f"[{index}/{len(grouped)}] scanning {store_path} ({len(rows)} seed rows)", flush=True)
        result = remote_scan_file(store_path, rows, timeout=args.timeout)
        event_rows.extend(result.get("event_rows", []))
        hist_raw_rows.extend(result.get("hist_rows", []))
        file_summary_rows.append(result["file_summary"])
        for label, count in result.get("label_counts", {}).items():
            label_counts[label] = label_counts.get(label, 0) + int(count)
        remote_stderr_by_file[store_path] = result.get("remote_stderr", [])
        args.progress_out.parent.mkdir(parents=True, exist_ok=True)
        with args.progress_out.open("a") as handle:
            handle.write(json.dumps(result, sort_keys=True) + "\n")
        fs = result["file_summary"]
        print(
            f"    matched {fs['seeds_matched_in_file']}/{fs['seeds_expected_in_file']} after {fs['events_scanned']} events; {fs['open_status']}",
            flush=True,
        )

    # Keep one row per seed event, preferring a successful match if duplicate run/lumi maps occur.
    by_key: dict[tuple[int, int, int], dict[str, object]] = {}
    for row in event_rows:
        key = (int(row["run"]), int(row["lumi"]), int(row["event"]))
        old = by_key.get(key)
        if old is None or old.get("match_status") != "event_found_product_valid":
            by_key[key] = row
    for seed in seed_rows:
        key = event_key(seed)
        if key in by_key:
            continue
        by_key[key] = {
            "run": seed["run"],
            "lumi": seed["lumi"],
            "event": seed["event"],
            "file": "",
            "match_status": "seed_not_in_input_file_map",
            "packed_candidate_label": "",
            "passes_figure_017_hf9p2": seed["passes_figure_017_hf9p2"],
            "passes_figure_018_hf15": seed["passes_figure_018_hf15"],
            "figure_017_candidate_count": seed["figure_017_candidate_count"],
            "figure_018_candidate_count": seed["figure_018_candidate_count"],
            "min_hfemax_plus": seed["min_hfemax_plus"],
            "max_hfemax_plus": seed["max_hfemax_plus"],
            "min_d0_pt": seed["min_d0_pt"],
            "max_d0_pt": seed["max_d0_pt"],
            "min_d0_y": seed["min_d0_y"],
            "max_d0_y": seed["max_d0_y"],
            "total_packed_candidates": 0,
            "charged_candidates": 0,
            "charged_abs_eta_lt_2p4": 0,
            "charged_pt_gt_0p5": 0,
            "charged_pt_gt_0p5_abs_eta_lt_2p4": 0,
        }
    event_rows = [by_key[key] for key in sorted(by_key)]
    hist_rows = collapse_hist(hist_raw_rows)

    event_fieldnames = [
        "run",
        "lumi",
        "event",
        "file",
        "match_status",
        "packed_candidate_label",
        "passes_figure_017_hf9p2",
        "passes_figure_018_hf15",
        "figure_017_candidate_count",
        "figure_018_candidate_count",
        "min_hfemax_plus",
        "max_hfemax_plus",
        "min_d0_pt",
        "max_d0_pt",
        "min_d0_y",
        "max_d0_y",
        "total_packed_candidates",
        "charged_candidates",
        "charged_abs_eta_lt_2p4",
        "charged_pt_gt_0p5",
        "charged_pt_gt_0p5_abs_eta_lt_2p4",
    ]
    hist_fieldnames = [
        "figure_id",
        "observable",
        "bin_low",
        "bin_high",
        "raw_count",
        "unit_normalized_count",
        "denominator_raw_count",
        "object_selection",
    ]
    file_fieldnames = [
        "file",
        "xrootd_url",
        "seeds_expected_in_file",
        "events_scanned",
        "seeds_matched_in_file",
        "open_status",
        "product_status",
        "last_error",
    ]
    write_csv(args.event_out, event_rows, event_fieldnames)
    write_csv(args.hist_out, hist_rows, hist_fieldnames)
    write_csv(args.file_out, file_summary_rows, file_fieldnames)

    matched = [row for row in event_rows if row["match_status"] == "event_found_product_valid"]
    summary = {
        "accepted_scope_requested": "Figure 017/018 data-side charged packed-candidate histograms from exact run-lumi-event MINIAOD matches only; not MC comparison or plot-ready figure",
        "source_seed": str(SEED.relative_to(WORKDIR)),
        "source_seed_sha256": sha256(SEED),
        "source_file_map": str(args.file_map.relative_to(WORKDIR)),
        "source_file_map_sha256": sha256(args.file_map),
        "counts": {
            "seed_events": len(seed_rows),
            "mapped_miniaod_files": len(grouped),
            "files_opened": sum(1 for row in file_summary_rows if row["open_status"] == "opened"),
            "files_with_errors": sum(1 for row in file_summary_rows if row["open_status"] not in {"opened"}),
            "matched_seed_events": len(matched),
            "unmatched_seed_events": len(seed_rows) - len(matched),
            "events_with_valid_product": len(matched),
            "figure_017_seed_events": sum(1 for row in event_rows if row["passes_figure_017_hf9p2"]),
            "figure_018_seed_events": sum(1 for row in event_rows if row["passes_figure_018_hf15"]),
        },
        "object_definition": {
            "source_product": "packedPFCandidates,,RECO",
            "charged_definition": "pat::PackedCandidate.charge() != 0",
            "pt_panel_selection": "charge != 0 and abs(eta) < 2.4",
            "eta_panel_selection": "charge != 0 and pt > 0.5",
            "multiplicity_panel_selection": "per-event count of charge != 0 and pt > 0.5 and abs(eta) < 2.4",
            "note": "Multiplicity is a charged packed-candidate multiplicity, not validated as the high-purity-track definition.",
        },
        "binning": {
            "pt_bins": PT_BINS,
            "eta_bins": ETA_BINS,
            "multiplicity_bins": MULT_BINS,
        },
        "label_counts": label_counts,
        "remote_stderr_by_file": remote_stderr_by_file,
        "outputs": {
            "event_summary_csv": str(args.event_out.relative_to(WORKDIR)),
            "histograms_csv": str(args.hist_out.relative_to(WORKDIR)),
            "file_summary_csv": str(args.file_out.relative_to(WORKDIR)),
            "progress_jsonl": str(args.progress_out.relative_to(WORKDIR)),
        },
        "limitations": [
            "data-side charged packed-candidate extraction only",
            "not yet matched to MC",
            "no pThat stitching, D0 pT/y reweighting, normalization to MC, ratio uncertainty, or systematic uncertainty",
            "packed-candidate multiplicity is not validated as selected high-purity track multiplicity",
            "not a plot-ready Figure 017 or Figure 018 input by itself",
        ],
    }
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    with args.json_out.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    summary["outputs"]["summary_json"] = str(args.json_out.relative_to(WORKDIR))
    with args.json_out.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
