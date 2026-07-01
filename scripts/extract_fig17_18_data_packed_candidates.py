#!/usr/bin/env python3
"""Extract Figure 017/018 data-side charged packed-candidate histograms from MINIAOD."""

from __future__ import annotations

import csv
import hashlib
import json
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


def remote_extract(seed_rows: list[dict[str, str]], file_rows: list[dict[str, str]]) -> tuple[dict[str, object], str]:
    remote_payload = {
        "seed_rows": seed_rows,
        "file_rows": file_rows,
        "pt_bins": PT_BINS,
        "eta_bins": ETA_BINS,
        "mult_bins": MULT_BINS,
    }
    remote_script = f'''
from DataFormats.FWLite import Events, Handle
import json
import math
import sys
import traceback

payload = json.loads({json.dumps(remote_payload)!r})
seed_rows = payload["seed_rows"]
file_rows = payload["file_rows"]
pt_bins = payload["pt_bins"]
eta_bins = payload["eta_bins"]
mult_bins = payload["mult_bins"]

def as_bool(value):
    return str(value) in ("1", "true", "True")

def event_key(row):
    return (int(row["run"]), int(row["lumi"]), int(row["event"]))

seeds = {{}}
for row in seed_rows:
    key = event_key(row)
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

seeds_by_file = {{}}
for row in file_rows:
    if row.get("query_status") != "file_for_run_lumi_found":
        continue
    key = event_key(row)
    path = row["file"]
    seeds_by_file.setdefault(path, set()).add(key)

def bin_index(value, bins):
    for i in range(len(bins) - 1):
        if bins[i] <= value < bins[i + 1]:
            return (bins[i], bins[i + 1])
    return None

hist = {{}}
def fill_hist(figure_id, observable, lo, hi, selection):
    key = (figure_id, observable, float(lo), float(hi), selection)
    hist[key] = hist.get(key, 0) + 1

handle = Handle("std::vector<pat::PackedCandidate>")
labels = [
    ("packedPFCandidates", "", "RECO"),
    ("packedPFCandidates", "", ""),
]

event_summaries = []
file_summaries = []
matched_keys = set()
label_counts = {{}}

for store_path in sorted(seeds_by_file):
    wanted = set(seeds_by_file[store_path])
    found_in_file = set()
    file_summary = {{
        "file": store_path,
        "xrootd_url": "root://cms-xrd-global.cern.ch/" + store_path,
        "seeds_expected_in_file": len(wanted),
        "events_scanned": 0,
        "seeds_matched_in_file": 0,
        "open_status": "not_opened",
        "product_status": "not_checked",
        "last_error": "",
    }}
    try:
        events = Events(file_summary["xrootd_url"])
        file_summary["open_status"] = "opened"
        for event in events:
            file_summary["events_scanned"] += 1
            aux = event.eventAuxiliary()
            key = (int(aux.run()), int(aux.luminosityBlock()), int(aux.event()))
            if key not in wanted:
                continue
            used_label = None
            for label in labels:
                event.getByLabel(label, handle)
                if handle.isValid():
                    used_label = label
                    break
            if used_label is None:
                event_summaries.append({{
                    **seeds[key],
                    "file": store_path,
                    "match_status": "event_found_product_missing",
                    "packed_candidate_label": "",
                    "total_packed_candidates": 0,
                    "charged_candidates": 0,
                    "charged_abs_eta_lt_2p4": 0,
                    "charged_pt_gt_0p5": 0,
                    "charged_pt_gt_0p5_abs_eta_lt_2p4": 0,
                }})
                found_in_file.add(key)
                matched_keys.add(key)
                continue
            file_summary["product_status"] = "valid"
            label_text = ",".join(used_label)
            label_counts[label_text] = label_counts.get(label_text, 0) + 1
            cands = handle.product()
            total = 0
            charged = 0
            charged_eta24 = 0
            charged_pt05 = 0
            charged_pt05_eta24 = 0
            for cand in cands:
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
                            fill_hist(figure_id, "charged_pt_abs_eta_lt_2p4", b[0], b[1], "charge!=0 && abs(eta)<2.4")
                    if pass_pt:
                        b = bin_index(eta, eta_bins)
                        if b:
                            fill_hist(figure_id, "charged_eta_pt_gt_0p5", b[0], b[1], "charge!=0 && pt>0.5")
            figures = []
            if seeds[key]["passes_figure_017_hf9p2"]:
                figures.append("figure_017")
            if seeds[key]["passes_figure_018_hf15"]:
                figures.append("figure_018")
            for figure_id in figures:
                b = bin_index(charged_pt05_eta24, mult_bins)
                if b:
                    fill_hist(
                        figure_id,
                        "charged_candidate_multiplicity_pt_gt_0p5_abs_eta_lt_2p4",
                        b[0],
                        b[1],
                        "per-event count of charge!=0 && pt>0.5 && abs(eta)<2.4",
                    )
            event_summaries.append({{
                **seeds[key],
                "file": store_path,
                "match_status": "event_found_product_valid",
                "packed_candidate_label": label_text,
                "total_packed_candidates": total,
                "charged_candidates": charged,
                "charged_abs_eta_lt_2p4": charged_eta24,
                "charged_pt_gt_0p5": charged_pt05,
                "charged_pt_gt_0p5_abs_eta_lt_2p4": charged_pt05_eta24,
            }})
            found_in_file.add(key)
            matched_keys.add(key)
            if found_in_file == wanted:
                break
    except Exception as exc:
        file_summary["open_status"] = "error"
        file_summary["last_error"] = str(exc)
        traceback.print_exc(file=sys.stderr)
    file_summary["seeds_matched_in_file"] = len(found_in_file)
    file_summaries.append(file_summary)

for key, seed in sorted(seeds.items()):
    if key in matched_keys:
        continue
    event_summaries.append({{
        **seed,
        "file": "",
        "match_status": "event_not_found_in_mapped_files",
        "packed_candidate_label": "",
        "total_packed_candidates": 0,
        "charged_candidates": 0,
        "charged_abs_eta_lt_2p4": 0,
        "charged_pt_gt_0p5": 0,
        "charged_pt_gt_0p5_abs_eta_lt_2p4": 0,
    }})

hist_rows = []
denominators = {{}}
for key, count in hist.items():
    figure_id, observable, lo, hi, selection = key
    denom_key = (figure_id, observable)
    denominators[denom_key] = denominators.get(denom_key, 0) + count
for key, count in sorted(hist.items()):
    figure_id, observable, lo, hi, selection = key
    denom = denominators[(figure_id, observable)]
    hist_rows.append({{
        "figure_id": figure_id,
        "observable": observable,
        "bin_low": lo,
        "bin_high": hi,
        "raw_count": count,
        "unit_normalized_count": (float(count) / float(denom)) if denom else 0.0,
        "denominator_raw_count": denom,
        "object_selection": selection,
    }})

summary = {{
    "accepted_scope_requested": "Figure 017/018 data-side charged packed-candidate histograms from exact run-lumi-event MINIAOD matches only; not MC comparison or plot-ready figure",
    "product_label_preference": labels,
    "counts": {{
        "seed_events": len(seeds),
        "mapped_miniaod_files": len(seeds_by_file),
        "files_opened": sum(1 for row in file_summaries if row["open_status"] == "opened"),
        "files_with_errors": sum(1 for row in file_summaries if row["open_status"] == "error"),
        "matched_seed_events": len(matched_keys),
        "unmatched_seed_events": len(seeds) - len(matched_keys),
        "figure_017_seed_events": sum(1 for row in event_summaries if row["passes_figure_017_hf9p2"]),
        "figure_018_seed_events": sum(1 for row in event_summaries if row["passes_figure_018_hf15"]),
        "events_with_valid_product": sum(1 for row in event_summaries if row["match_status"] == "event_found_product_valid"),
    }},
    "object_definition": {{
        "source_product": "packedPFCandidates,,RECO",
        "charged_definition": "pat::PackedCandidate.charge() != 0",
        "pt_panel_selection": "charge != 0 and abs(eta) < 2.4",
        "eta_panel_selection": "charge != 0 and pt > 0.5",
        "multiplicity_panel_selection": "per-event count of charge != 0 and pt > 0.5 and abs(eta) < 2.4",
        "note": "Multiplicity is a charged packed-candidate multiplicity, not validated as the high-purity-track definition.",
    }},
    "binning": {{
        "pt_bins": pt_bins,
        "eta_bins": eta_bins,
        "multiplicity_bins": mult_bins,
    }},
    "label_counts": label_counts,
    "limitations": [
        "data-side charged packed-candidate extraction only",
        "not yet matched to MC",
        "no pThat stitching, D0 pT/y reweighting, normalization to MC, ratio uncertainty, or systematic uncertainty",
        "packed-candidate multiplicity is not validated as selected high-purity track multiplicity",
        "not a plot-ready Figure 017 or Figure 018 input by itself",
    ],
    "event_rows": event_summaries,
    "histogram_rows": hist_rows,
    "file_rows": file_summaries,
}}
print("JSON_RESULT_START")
print(json.dumps(summary, indent=2, sort_keys=True))
print("JSON_RESULT_END")
print("matched_seed_events=%d" % len(matched_keys), file=sys.stderr)
'''
    command = [
        "ssh",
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
        timeout=7200,
        cwd=str(WORKDIR),
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "remote packed-candidate extraction failed with exit code %s\nSTDOUT:\n%s\nSTDERR:\n%s"
            % (proc.returncode, proc.stdout[-4000:], proc.stderr[-8000:])
        )
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("remote result markers not found\nSTDOUT tail:\n%s" % proc.stdout[-4000:])
    payload = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    return payload, proc.stderr


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    seed_rows = read_csv(SEED)
    file_rows = read_csv(FILE_MAP)
    result, remote_stderr = remote_extract(seed_rows, file_rows)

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

    write_csv(EVENT_OUT, result["event_rows"], event_fieldnames)
    write_csv(HIST_OUT, result["histogram_rows"], hist_fieldnames)
    write_csv(FILE_OUT, result["file_rows"], file_fieldnames)

    summary = {
        key: value
        for key, value in result.items()
        if key not in {"event_rows", "histogram_rows", "file_rows"}
    }
    summary.update(
        {
            "source_seed": str(SEED.relative_to(WORKDIR)),
            "source_seed_sha256": sha256(SEED),
            "source_file_map": str(FILE_MAP.relative_to(WORKDIR)),
            "source_file_map_sha256": sha256(FILE_MAP),
            "remote_stderr": remote_stderr.strip().splitlines(),
            "outputs": {
                "event_summary_csv": str(EVENT_OUT.relative_to(WORKDIR)),
                "histograms_csv": str(HIST_OUT.relative_to(WORKDIR)),
                "file_summary_csv": str(FILE_OUT.relative_to(WORKDIR)),
            },
        }
    )
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    summary["outputs"]["summary_json"] = str(JSON_OUT.relative_to(WORKDIR))
    with JSON_OUT.open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps(summary["counts"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
