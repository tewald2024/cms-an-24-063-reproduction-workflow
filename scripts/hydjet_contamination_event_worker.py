#!/usr/bin/env python3
"""FWLite HYDJET event worker for the hadronic-contamination campaign.

The worker reads one chunk CSV of HYDJET MINIAODSIM files and writes per-event
GenHI geometry plus conservative offline-object summaries.  It is not a final D0
contamination normalization by itself; the output is the cutflow/proxy input that
lets the normalization and uncertainty model be reviewed separately.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


GENHI_LABEL = ("heavyIon", "", "HLT")
VERTEX_LABEL = ("offlineSlimmedPrimaryVertices", "", "PAT")
PACKED_LABEL = ("packedPFCandidates", "", "PAT")
PIXEL_LABEL = ("hiPixelTracks", "", "PAT")
HF_RECHIT_LABEL = ("slimmedHcalRecHits", "reducedHcalRecHits", "PAT")
TRIGGER_PROCESSES = ("HLT", "PAT", "RECO", "SIM")

EVENT_COLUMNS = [
    "chunk_id",
    "file_index",
    "file_event_index",
    "global_event_index",
    "source_file",
    "run",
    "lumi",
    "event",
    "genhi_valid",
    "b_fm",
    "ncoll",
    "npart",
    "nhard",
    "npart_proj",
    "npart_targ",
    "sigma_inel_nn",
    "n_good_vertices",
    "vertex_pass",
    "charged_pf_pt0p4_abs_eta2p4",
    "charged_pixel_pt0p4_abs_eta2p4",
    "hf_plus_max_gev",
    "hf_minus_max_gev",
    "hf_plus_hits",
    "hf_minus_hits",
    "hf_plus_gap_proxy",
    "hf_minus_gap_proxy",
    "single_gap_proxy",
    "double_gap_proxy",
    "ncoll_bin",
    "b_bin",
    "trigger_any_upc_like",
    "trigger_any_zdc_like",
    "trigger_any_l1_like",
]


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


def root_open_path(path: str, xrootd_prefix: str) -> str:
    if path.startswith("root://"):
        return path
    if path.startswith("/store/"):
        return xrootd_prefix.rstrip("/") + "/" + path
    return path


def event_id(event: Any) -> tuple[int, int, int]:
    aux = event.eventAuxiliary()
    return int(aux.run()), int(aux.luminosityBlock()), int(aux.event())


def finite_or_blank(value: Any) -> str:
    try:
        number = float(value)
    except Exception:
        return ""
    if not math.isfinite(number):
        return ""
    return f"{number:.8g}"


def int_or_blank(value: Any) -> str:
    try:
        return str(int(value))
    except Exception:
        return ""


def call0(obj: Any, method: str) -> Any:
    if not hasattr(obj, method):
        return None
    return getattr(obj, method)()


def genhi_values(product: Any) -> dict[str, Any]:
    return {
        "b_fm": call0(product, "b") if hasattr(product, "b") else call0(product, "impactParameter"),
        "ncoll": call0(product, "Ncoll"),
        "npart": call0(product, "Npart"),
        "nhard": call0(product, "Nhard"),
        "npart_proj": call0(product, "NpartProj"),
        "npart_targ": call0(product, "NpartTarg"),
        "sigma_inel_nn": call0(product, "sigmaInelNN"),
    }


def ncoll_bin(value: Any) -> str:
    try:
        ncoll = int(value)
    except Exception:
        return "missing"
    if ncoll <= 0:
        return "0"
    if ncoll == 1:
        return "1"
    if ncoll <= 5:
        return "2-5"
    if ncoll <= 20:
        return "6-20"
    if ncoll <= 100:
        return "21-100"
    return "gt100"


def b_bin(value: Any) -> str:
    try:
        b = float(value)
    except Exception:
        return "missing"
    if b < 12:
        return "lt12"
    if b < 14:
        return "12-14"
    if b < 15:
        return "14-15"
    return "ge15"


def get_product(event: Any, label: tuple[str, str, str], handle: Any) -> tuple[bool, Any]:
    if handle is None:
        return False, None
    try:
        event.getByLabel(label, handle)
        if handle.isValid():
            return True, handle.product()
    except Exception:
        return False, None
    return False, None


def good_vertex_count(product: Any, max_abs_z: float) -> int:
    count = 0
    for vertex in product:
        try:
            is_fake = bool(vertex.isFake())
        except Exception:
            is_fake = False
        try:
            ndof = float(vertex.ndof())
        except Exception:
            ndof = 0.0
        try:
            z = abs(float(vertex.z()))
        except Exception:
            z = 999.0
        if not is_fake and ndof > 4.0 and z < max_abs_z:
            count += 1
    return count


def packed_track_count(product: Any, min_pt: float, max_abs_eta: float) -> int:
    count = 0
    for cand in product:
        try:
            if int(cand.charge()) == 0:
                continue
            pt = float(cand.pt())
            eta = abs(float(cand.eta()))
        except Exception:
            continue
        if pt >= min_pt and eta <= max_abs_eta:
            count += 1
    return count


def hf_summary(product: Any) -> dict[str, Any]:
    plus_max = 0.0
    minus_max = 0.0
    plus_hits = 0
    minus_hits = 0
    for hit in product:
        try:
            det_id = hit.id()
            ieta = int(det_id.ieta())
            energy = float(hit.energy())
        except Exception:
            continue
        if abs(ieta) < 29:
            continue
        if ieta > 0:
            plus_hits += 1
            plus_max = max(plus_max, energy)
        elif ieta < 0:
            minus_hits += 1
            minus_max = max(minus_max, energy)
    return {
        "hf_plus_max_gev": plus_max,
        "hf_minus_max_gev": minus_max,
        "hf_plus_hits": plus_hits,
        "hf_minus_hits": minus_hits,
    }


def trigger_summary(event: Any, trigger_results: Any) -> dict[str, bool]:
    out = {
        "trigger_any_upc_like": False,
        "trigger_any_zdc_like": False,
        "trigger_any_l1_like": False,
    }
    try:
        names = event.object().triggerNames(trigger_results)
        size = int(trigger_results.size())
    except Exception:
        return out
    for index in range(size):
        try:
            if not trigger_results.accept(index):
                continue
            name = str(names.triggerName(index))
        except Exception:
            continue
        upper = name.upper()
        if "UPC" in upper:
            out["trigger_any_upc_like"] = True
        if "ZDC" in upper:
            out["trigger_any_zdc_like"] = True
        if "L1" in upper:
            out["trigger_any_l1_like"] = True
    return out


def make_handles() -> dict[str, Any]:
    from DataFormats.FWLite import Handle
    import ROOT

    for library in [
        "libDataFormatsHeavyIonEvent",
        "libDataFormatsVertexReco",
        "libDataFormatsPatCandidates",
        "libDataFormatsParticleFlowCandidate",
        "libDataFormatsHcalRecHit",
        "libDataFormatsHcalDigi",
        "libDataFormatsHLTReco",
    ]:
        try:
            ROOT.gSystem.Load(library)
        except Exception:
            pass

    def optional_handle(type_name: str) -> Any:
        try:
            return Handle(type_name)
        except Exception:
            return None

    handles = {
        "genhi": Handle("edm::GenHIEvent"),
        "vertices": optional_handle("std::vector<reco::Vertex>"),
        "packed": optional_handle("std::vector<pat::PackedCandidate>"),
        "pixel": optional_handle("std::vector<pat::PackedCandidate>"),
        "trigger": optional_handle("edm::TriggerResults"),
    }
    handles["hf"] = optional_handle("edm::SortedCollection<HFRecHit,edm::StrictWeakOrdering<HFRecHit> >")
    return handles


def process_file(
    *,
    row: dict[str, str],
    file_index: int,
    xrootd_prefix: str,
    max_events: int,
    hf_threshold: float,
    vertex_max_abs_z: float,
    track_min_pt: float,
    track_max_abs_eta: float,
    global_event_offset: int,
    handles: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from DataFormats.FWLite import Events

    source = row.get("root_path") or row.get("store_path") or row.get("source_file")
    open_path = root_open_path(source, xrootd_prefix)
    events = Events(open_path)
    out_rows: list[dict[str, Any]] = []
    product_valid_counts: Counter[str] = Counter()
    error = ""
    seen = 0
    try:
        for file_event_index, event in enumerate(events):
            if max_events > 0 and file_event_index >= max_events:
                break
            seen += 1
            run, lumi, evt = event_id(event)
            record: dict[str, Any] = {
                "chunk_id": row.get("chunk_id", ""),
                "file_index": row.get("file_index", file_index),
                "file_event_index": file_event_index,
                "global_event_index": global_event_offset + file_event_index,
                "source_file": source,
                "run": run,
                "lumi": lumi,
                "event": evt,
                "genhi_valid": False,
                "b_fm": "",
                "ncoll": "",
                "npart": "",
                "nhard": "",
                "npart_proj": "",
                "npart_targ": "",
                "sigma_inel_nn": "",
                "n_good_vertices": "",
                "vertex_pass": "",
                "charged_pf_pt0p4_abs_eta2p4": "",
                "charged_pixel_pt0p4_abs_eta2p4": "",
                "hf_plus_max_gev": "",
                "hf_minus_max_gev": "",
                "hf_plus_hits": "",
                "hf_minus_hits": "",
                "hf_plus_gap_proxy": "",
                "hf_minus_gap_proxy": "",
                "single_gap_proxy": "",
                "double_gap_proxy": "",
                "ncoll_bin": "missing",
                "b_bin": "missing",
                "trigger_any_upc_like": False,
                "trigger_any_zdc_like": False,
                "trigger_any_l1_like": False,
            }

            valid, product = get_product(event, GENHI_LABEL, handles["genhi"])
            record["genhi_valid"] = valid
            if valid:
                product_valid_counts["genhi"] += 1
                values = genhi_values(product)
                record.update(
                    {
                        "b_fm": finite_or_blank(values["b_fm"]),
                        "ncoll": int_or_blank(values["ncoll"]),
                        "npart": int_or_blank(values["npart"]),
                        "nhard": int_or_blank(values["nhard"]),
                        "npart_proj": int_or_blank(values["npart_proj"]),
                        "npart_targ": int_or_blank(values["npart_targ"]),
                        "sigma_inel_nn": finite_or_blank(values["sigma_inel_nn"]),
                    }
                )
                record["ncoll_bin"] = ncoll_bin(values["ncoll"])
                record["b_bin"] = b_bin(values["b_fm"])

            valid, product = get_product(event, VERTEX_LABEL, handles["vertices"])
            if valid:
                product_valid_counts["vertices"] += 1
                n_good = good_vertex_count(product, vertex_max_abs_z)
                record["n_good_vertices"] = n_good
                record["vertex_pass"] = n_good >= 1

            valid, product = get_product(event, PACKED_LABEL, handles["packed"])
            if valid:
                product_valid_counts["packed_pf"] += 1
                record["charged_pf_pt0p4_abs_eta2p4"] = packed_track_count(
                    product, track_min_pt, track_max_abs_eta
                )

            valid, product = get_product(event, PIXEL_LABEL, handles["pixel"])
            if valid:
                product_valid_counts["hi_pixel"] += 1
                record["charged_pixel_pt0p4_abs_eta2p4"] = packed_track_count(
                    product, track_min_pt, track_max_abs_eta
                )

            if handles.get("hf") is not None:
                valid, product = get_product(event, HF_RECHIT_LABEL, handles["hf"])
                if valid:
                    product_valid_counts["hf_rechits"] += 1
                    hf = hf_summary(product)
                    plus_gap = hf["hf_plus_max_gev"] < hf_threshold
                    minus_gap = hf["hf_minus_max_gev"] < hf_threshold
                    record.update(hf)
                    record["hf_plus_gap_proxy"] = plus_gap
                    record["hf_minus_gap_proxy"] = minus_gap
                    record["single_gap_proxy"] = plus_gap or minus_gap
                    record["double_gap_proxy"] = plus_gap and minus_gap

            for process in TRIGGER_PROCESSES:
                valid, product = get_product(event, ("TriggerResults", "", process), handles["trigger"])
                if not valid:
                    continue
                product_valid_counts[f"trigger_{process}"] += 1
                trig = trigger_summary(event, product)
                for key, value in trig.items():
                    record[key] = bool(record[key]) or value

            out_rows.append(record)
    except Exception as exc:
        error = repr(exc)

    summary = {
        "source_file": source,
        "open_path": open_path,
        "file_index": file_index,
        "events_seen": seen,
        "error": error,
        "product_valid_counts": dict(product_valid_counts),
    }
    return out_rows, summary


def aggregate(events: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, Counter[str]] = {
        "ncoll_bin": Counter(),
        "b_bin": Counter(),
        "single_gap_proxy_by_ncoll_bin": Counter(),
        "double_gap_proxy_by_ncoll_bin": Counter(),
        "vertex_pass_by_ncoll_bin": Counter(),
    }
    genhi_valid = 0
    for row in events:
        nbin = str(row.get("ncoll_bin", "missing"))
        bbin = str(row.get("b_bin", "missing"))
        counts["ncoll_bin"][nbin] += 1
        counts["b_bin"][bbin] += 1
        if str(row.get("genhi_valid")).lower() == "true":
            genhi_valid += 1
        if str(row.get("single_gap_proxy")).lower() == "true":
            counts["single_gap_proxy_by_ncoll_bin"][nbin] += 1
        if str(row.get("double_gap_proxy")).lower() == "true":
            counts["double_gap_proxy_by_ncoll_bin"][nbin] += 1
        if str(row.get("vertex_pass")).lower() == "true":
            counts["vertex_pass_by_ncoll_bin"][nbin] += 1
    return {
        "events_seen": len(events),
        "genhi_valid_events": genhi_valid,
        "counts": {key: dict(counter) for key, counter in counts.items()},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-csv", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--xrootd-prefix", default="root://cms-xrd-global.cern.ch/")
    parser.add_argument("--max-events", type=int, default=0)
    parser.add_argument("--hf-threshold-gev", type=float, default=7.6)
    parser.add_argument("--vertex-max-abs-z", type=float, default=15.0)
    parser.add_argument("--track-min-pt", type=float, default=0.4)
    parser.add_argument("--track-max-abs-eta", type=float, default=2.4)
    args = parser.parse_args()

    started = time.time()
    chunk_rows = read_csv(args.chunk_csv)
    if not chunk_rows:
        raise ValueError(f"empty chunk CSV: {args.chunk_csv}")

    try:
        handles = make_handles()
    except Exception as exc:
        payload = {
            "status": "failed_import_or_handle_setup",
            "error": repr(exc),
            "chunk_csv": str(args.chunk_csv),
        }
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        return 2

    all_events: list[dict[str, Any]] = []
    file_summaries: list[dict[str, Any]] = []
    global_offset = 0
    for file_index, row in enumerate(chunk_rows):
        rows, summary = process_file(
            row=row,
            file_index=file_index,
            xrootd_prefix=args.xrootd_prefix,
            max_events=args.max_events,
            hf_threshold=args.hf_threshold_gev,
            vertex_max_abs_z=args.vertex_max_abs_z,
            track_min_pt=args.track_min_pt,
            track_max_abs_eta=args.track_max_abs_eta,
            global_event_offset=global_offset,
            handles=handles,
        )
        all_events.extend(rows)
        file_summaries.append(summary)
        global_offset += len(rows)

    write_csv(args.output_csv, all_events, EVENT_COLUMNS)
    payload = {
        "status": "ready" if all(not item["error"] for item in file_summaries) else "ready_with_file_errors",
        "worker": Path(__file__).name,
        "pid": os.getpid(),
        "python": sys.version,
        "chunk_csv": str(args.chunk_csv),
        "chunk_csv_sha256": sha256(args.chunk_csv),
        "output_csv": str(args.output_csv),
        "output_json": str(args.output_json),
        "settings": {
            "xrootd_prefix": args.xrootd_prefix,
            "max_events": args.max_events,
            "hf_threshold_gev": args.hf_threshold_gev,
            "vertex_max_abs_z": args.vertex_max_abs_z,
            "track_min_pt": args.track_min_pt,
            "track_max_abs_eta": args.track_max_abs_eta,
        },
        "files": len(chunk_rows),
        "file_summaries": file_summaries,
        "aggregate": aggregate(all_events),
        "runtime_seconds": round(time.time() - started, 3),
        "promotion_status": "hydjet_event_loop_proxy_inputs_not_final_contamination_correction",
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["status"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
