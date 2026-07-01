#!/usr/bin/env python3
"""Build a bounded Figure 005 trigger-denominator event-readout probe.

The source probe proves that the ZeroBias-class HIPhysicsRawPrime0-5 MINIAOD datasets
exist.  This follow-up opens one representative run-374970 MINIAOD file and records
limited event-level HLT path and packed-candidate/track-object readout.  It is still not
an accepted denominator, trigger efficiency, prescale/luminosity result, or D0-binned
correction table.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
SOURCE_PROBE = RUN_DIR / "parallel_agents" / "fig005_denominator_probe"
OUTDIR = RUN_DIR / "parallel_agents" / "fig005_denominator_event_probe"

REMOTE = "tewaldjr@lxplus930.cern.ch"
CMSSW_DIR = "/tmp/CMSSW_14_1_0/src"
DEFAULT_FILE = (
    "/store/hidata/HIRun2023A/HIPhysicsRawPrime0/MINIAOD/PromptReco-v2/"
    "000/374/970/00000/e9782d3b-2429-42ff-a1bc-0e7a55b3e985.root"
)
PROMOTION_STATUS = "bounded_event_readout_probe_not_trigger_denominator"

EVENT_COLUMNS = [
    "event_index",
    "run",
    "lumi",
    "event",
    "hlt_product_valid",
    "hlt_paths_accept_count",
    "hlt_zero_bias_paths_accept_count",
    "hlt_zdc_paths_accept_count",
    "hlt_jet_paths_accept_count",
    "packedPFCandidates_valid",
    "packedPFCandidates_total",
    "packedPFCandidates_charged",
    "packedPFCandidates_leading_charged_pt",
    "packedPFCandidates_leading_charged_eta",
    "hiPixelTracks_valid",
    "hiPixelTracks_total",
    "hiPixelTracks_charged",
    "hiPixelTracks_leading_charged_pt",
    "hiPixelTracks_leading_charged_eta",
    "lostTracks_valid",
    "lostTracks_total",
    "lostTracks_charged",
    "lostTracks_leading_charged_pt",
    "lostTracks_leading_charged_eta",
    "promotion_status",
    "caveat",
]

TRIGGER_COLUMNS = [
    "path_name",
    "events_seen",
    "events_accepted",
    "contains_zero_bias",
    "contains_zdc",
    "contains_jet",
    "contains_upc",
    "contains_high_rate",
    "promotion_status",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def remote_event_probe(store_path: str, max_events: int, timeout: int) -> dict[str, Any]:
    payload = {
        "store_path": store_path,
        "max_events": max_events,
        "promotion_status": PROMOTION_STATUS,
    }
    remote_script = f'''
from DataFormats.FWLite import Events, Handle
import json
import sys
import traceback

payload = json.loads({json.dumps(payload)!r})
store_path = payload["store_path"]
max_events = int(payload["max_events"])
promotion_status = payload["promotion_status"]
url = "root://cms-xrd-global.cern.ch/" + store_path

trigger_handle = Handle("edm::TriggerResults")
candidate_handle = Handle("std::vector<pat::PackedCandidate>")
candidate_labels = [
    ("packedPFCandidates", "", "RECO"),
    ("hiPixelTracks", "", "RECO"),
    ("lostTracks", "", "RECO"),
]

def path_flags(name):
    lower = name.lower()
    return {{
        "contains_zero_bias": "zerobias" in lower,
        "contains_zdc": "zdc" in lower,
        "contains_jet": "jet" in lower,
        "contains_upc": "upc" in lower,
        "contains_high_rate": "highrate" in lower or "high_rate" in lower,
    }}

def collection_stats(event, label):
    out = {{
        "valid": False,
        "total": 0,
        "charged": 0,
        "leading_charged_pt": "",
        "leading_charged_eta": "",
    }}
    event.getByLabel(label, candidate_handle)
    if not candidate_handle.isValid():
        return out
    product = candidate_handle.product()
    out["valid"] = True
    out["total"] = len(product)
    leading_pt = None
    leading_eta = None
    charged = 0
    for cand in product:
        try:
            charge = cand.charge()
            pt = float(cand.pt())
            eta = float(cand.eta())
        except Exception:
            continue
        if charge == 0:
            continue
        charged += 1
        if leading_pt is None or pt > leading_pt:
            leading_pt = pt
            leading_eta = eta
    out["charged"] = charged
    if leading_pt is not None:
        out["leading_charged_pt"] = leading_pt
        out["leading_charged_eta"] = leading_eta
    return out

event_rows = []
trigger_counts = {{}}
summary = {{
    "input_file": store_path,
    "xrootd_url": url,
    "max_events_requested": max_events,
    "events_processed": 0,
    "open_status": "not_opened",
    "hlt_product_valid_events": 0,
    "events_with_zero_bias_accept": 0,
    "events_with_zdc_accept": 0,
    "events_with_jet_accept": 0,
    "events_with_any_hlt_accept": 0,
    "collections_valid_counts": {{"packedPFCandidates": 0, "hiPixelTracks": 0, "lostTracks": 0}},
    "collections_nonempty_counts": {{"packedPFCandidates": 0, "hiPixelTracks": 0, "lostTracks": 0}},
    "last_error": "",
}}

try:
    events = Events(url)
    summary["open_status"] = "opened"
    for idx, event in enumerate(events):
        if idx >= max_events:
            break
        aux = event.eventAuxiliary()
        row = {{
            "event_index": idx,
            "run": int(aux.run()),
            "lumi": int(aux.luminosityBlock()),
            "event": int(aux.event()),
            "hlt_product_valid": False,
            "hlt_paths_accept_count": 0,
            "hlt_zero_bias_paths_accept_count": 0,
            "hlt_zdc_paths_accept_count": 0,
            "hlt_jet_paths_accept_count": 0,
            "promotion_status": promotion_status,
            "caveat": "Bounded event-readout probe only; not an unbiased denominator or trigger correction.",
        }}
        event.getByLabel(("TriggerResults", "", "HLT"), trigger_handle)
        if trigger_handle.isValid():
            row["hlt_product_valid"] = True
            summary["hlt_product_valid_events"] += 1
            product = trigger_handle.product()
            names = event.object().triggerNames(product)
            accepted_any = False
            accepted_zero_bias = False
            accepted_zdc = False
            accepted_jet = False
            for path_idx in range(product.size()):
                name = str(names.triggerName(path_idx))
                accepted = bool(product.accept(path_idx))
                flags = path_flags(name)
                counts = trigger_counts.setdefault(
                    name,
                    {{
                        "path_name": name,
                        "events_seen": 0,
                        "events_accepted": 0,
                        **flags,
                        "promotion_status": promotion_status,
                    }},
                )
                counts["events_seen"] += 1
                if accepted:
                    counts["events_accepted"] += 1
                    row["hlt_paths_accept_count"] += 1
                    accepted_any = True
                    if flags["contains_zero_bias"]:
                        row["hlt_zero_bias_paths_accept_count"] += 1
                        accepted_zero_bias = True
                    if flags["contains_zdc"]:
                        row["hlt_zdc_paths_accept_count"] += 1
                        accepted_zdc = True
                    if flags["contains_jet"]:
                        row["hlt_jet_paths_accept_count"] += 1
                        accepted_jet = True
            if accepted_any:
                summary["events_with_any_hlt_accept"] += 1
            if accepted_zero_bias:
                summary["events_with_zero_bias_accept"] += 1
            if accepted_zdc:
                summary["events_with_zdc_accept"] += 1
            if accepted_jet:
                summary["events_with_jet_accept"] += 1
        for label in candidate_labels:
            short = label[0]
            stats = collection_stats(event, label)
            row[f"{{short}}_valid"] = stats["valid"]
            row[f"{{short}}_total"] = stats["total"]
            row[f"{{short}}_charged"] = stats["charged"]
            row[f"{{short}}_leading_charged_pt"] = stats["leading_charged_pt"]
            row[f"{{short}}_leading_charged_eta"] = stats["leading_charged_eta"]
            if stats["valid"]:
                summary["collections_valid_counts"][short] += 1
            if stats["total"]:
                summary["collections_nonempty_counts"][short] += 1
        event_rows.append(row)
        summary["events_processed"] += 1
except Exception as exc:
    summary["open_status"] = "error"
    summary["last_error"] = str(exc)
    traceback.print_exc(file=sys.stderr)

result = {{
    "summary": summary,
    "event_rows": event_rows,
    "trigger_rows": sorted(trigger_counts.values(), key=lambda r: r["path_name"]),
}}
print("JSON_RESULT_START")
print(json.dumps(result, indent=2, sort_keys=True))
print("JSON_RESULT_END")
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
        REMOTE,
        "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true; "
        f"cd {CMSSW_DIR} && eval $(scram runtime -sh) && python3 -",
    ]
    proc = subprocess.run(
        command,
        input=remote_script,
        text=True,
        capture_output=True,
        timeout=timeout,
        cwd=str(WORKDIR),
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"remote probe failed with code {proc.returncode}: {proc.stderr[-4000:]}")
    start = proc.stdout.find("JSON_RESULT_START")
    end = proc.stdout.find("JSON_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("remote probe output missing JSON markers")
    result = json.loads(proc.stdout[start + len("JSON_RESULT_START") : end].strip())
    result["remote_stderr"] = proc.stderr.strip().splitlines()
    return result


def add_local_summary(result: dict[str, Any], store_path: str, max_events: int) -> dict[str, Any]:
    trigger_rows = result["trigger_rows"]
    event_rows = result["event_rows"]
    summary = dict(result["summary"])
    interesting_triggers = [
        row
        for row in trigger_rows
        if row["contains_zero_bias"] or row["contains_zdc"] or row["contains_jet"] or row["contains_upc"]
    ]
    local_summary = {
        "accepted_scope_requested": (
            "Bounded Figure 005 trigger-denominator event readout from one HIPhysicsRawPrime "
            "MINIAOD file; not a final denominator, trigger efficiency, prescale/lumi result, "
            "or D0-binned correction."
        ),
        "promotion_status": PROMOTION_STATUS,
        "remote": REMOTE,
        "input_file": store_path,
        "max_events_requested": max_events,
        "events_processed": summary["events_processed"],
        "open_status": summary["open_status"],
        "hlt_product_valid_events": summary["hlt_product_valid_events"],
        "trigger_path_rows": len(trigger_rows),
        "interesting_trigger_path_rows": len(interesting_triggers),
        "events_with_zero_bias_accept": summary["events_with_zero_bias_accept"],
        "events_with_zdc_accept": summary["events_with_zdc_accept"],
        "events_with_jet_accept": summary["events_with_jet_accept"],
        "events_with_any_hlt_accept": summary["events_with_any_hlt_accept"],
        "collections_valid_counts": summary["collections_valid_counts"],
        "collections_nonempty_counts": summary["collections_nonempty_counts"],
        "source_probe_summary": rel(SOURCE_PROBE / "denominator_source_summary.json"),
        "source_probe_summary_sha256": sha256(SOURCE_PROBE / "denominator_source_summary.json"),
        "outputs": {
            "summary_json": rel(OUTDIR / "event_readout_summary.json"),
            "events_csv": rel(OUTDIR / "event_readout_events.csv"),
            "trigger_paths_csv": rel(OUTDIR / "event_readout_trigger_paths.csv"),
            "raw_json": rel(OUTDIR / "event_readout_raw.json"),
        },
        "remaining_blockers": [
            "Probe covers one file and a bounded number of events, not the accepted denominator sample.",
            "No reviewer decision that HIPhysicsRawPrime0-5 is the denominator family.",
            "No per-run/lumi prescale or luminosity table.",
            "No L1 Jet8 emulation or independent numerator.",
            "No D0-bin mapping or trigger-correction uncertainty table.",
        ],
    }
    return local_summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-file", default=DEFAULT_FILE)
    parser.add_argument("--max-events", type=int, default=200)
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()

    OUTDIR.mkdir(parents=True, exist_ok=True)
    result = remote_event_probe(args.input_file, args.max_events, args.timeout)
    (OUTDIR / "event_readout_raw.json").write_text(json.dumps(result, indent=2, sort_keys=True))
    write_csv(OUTDIR / "event_readout_events.csv", EVENT_COLUMNS, result["event_rows"])
    write_csv(OUTDIR / "event_readout_trigger_paths.csv", TRIGGER_COLUMNS, result["trigger_rows"])
    summary = add_local_summary(result, args.input_file, args.max_events)
    (OUTDIR / "event_readout_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
