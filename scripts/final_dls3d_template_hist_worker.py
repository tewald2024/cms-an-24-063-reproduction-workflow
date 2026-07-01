#!/usr/bin/env python3
"""HTCondor worker for final DLS3D prompt-fraction template histograms.

The worker has two modes:

* data chunks read the final Vanderbilt canonical skims and fill selected-data
  DLS3D shapes in the signal mass window and sidebands for each final bin.
* mc chunks read the official Twiki 2024 forced-D0 forests and fill prompt or
  feeddown truth-template DLS3D shapes after the accepted D0 selection.

It does not reforest and it does not promote prompt fractions.  It produces the
histogram inputs needed by the sideband-treated prompt-fraction fit gate.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)

MASS_LOW = 1.70
MASS_HIGH = 2.00
SIGNAL_MASS_LOW = 1.84
SIGNAL_MASS_HIGH = 1.89
SIDEBAND_LOW_MIN = 1.70
SIDEBAND_LOW_MAX = 1.78
SIDEBAND_HIGH_MIN = 1.94
SIDEBAND_HIGH_MAX = 2.00
SIGNAL_DGEN_CODE = 23333
SWAPPED_DGEN_CODE = 23344
ZDC_PLUS_XN_GEV = 1100.0
ZDC_MINUS_XN_GEV = 1000.0
HF_PLUS_GAP_GEV = 9.2
HF_MINUS_GAP_GEV = 8.6

LOW_PT_HLT = [
    "HLT_HIUPC_ZDC1nOR_SinglePixelTrackLowPt_MaxPixelCluster400_v8",
    "HLT_HIUPC_ZDC1nOR_MinPixelCluster400_MaxPixelCluster10000_v8",
]
HIGH_PT_HLT = [
    "HLT_HIUPC_SingleJet8_ZDC1nXOR_MaxPixelCluster50000_v2",
    "HLT_HIUPC_SingleJet8_ZDC1nAsymXOR_MaxPixelCluster50000_v1",
]

OBSERVABLES = {
    "dls3d": {"nbins": 160, "low": 0.0, "high": 160.0, "title": "DLS3D"},
    "log10_dls3d": {"nbins": 84, "low": -2.0, "high": 2.2, "title": "log10(DLS3D)"},
}

DATA_WINDOWS = {
    "data_signal": (SIGNAL_MASS_LOW, SIGNAL_MASS_HIGH),
    "data_sideband_low": (SIDEBAND_LOW_MIN, SIDEBAND_LOW_MAX),
    "data_sideband_high": (SIDEBAND_HIGH_MIN, SIDEBAND_HIGH_MAX),
}

MC_WINDOWS = {
    "signal": (SIGNAL_MASS_LOW, SIGNAL_MASS_HIGH),
    "mass_range": (MASS_LOW, MASS_HIGH),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def load_final_bins(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in read_csv(path):
        rows.append(
            {
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "bin_id": row["bin_id"],
                "pt_min": float(row["pt_min_GeV"]),
                "pt_max": float(row["pt_max_GeV"]),
                "y_min": float(row["y_min"]),
                "y_max": float(row["y_max"]),
            }
        )
    return rows


def cut_values(text: str) -> dict[str, float]:
    values: dict[str, float] = {}
    for piece in text.split(";"):
        item = piece.strip()
        if item.startswith("alpha<"):
            values["alpha_max"] = float(item.split("<", 1)[1])
        elif item.startswith("dls3d>"):
            values["dls3d_min"] = float(item.split(">", 1)[1])
        elif item.startswith("vprob>"):
            values["vprob_min"] = float(item.split(">", 1)[1])
        elif item.startswith("dtheta<"):
            values["dtheta_max"] = float(item.split("<", 1)[1])
        elif item.startswith("min_trk_pt>"):
            values["min_trk_pt_min"] = float(item.split(">", 1)[1])
    return values


def load_recommended_cuts(path: Path) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for row in read_csv(path):
        if row.get("component") == "d0_topology":
            out[row["scope"]] = cut_values(row["recommended_value"])
    return out


def absy_scope(row: dict[str, Any]) -> str:
    pt_low = row["pt_min"]
    pt_high = row["pt_max"]
    abs_y_low = min(abs(row["y_min"]), abs(row["y_max"]))
    abs_y_high = max(abs(row["y_min"]), abs(row["y_max"]))
    if row["y_min"] < 0.0 < row["y_max"]:
        abs_y_low = 0.0
        abs_y_high = max(abs(row["y_min"]), abs(row["y_max"]))
    return f"pt{pt_low:g}_{pt_high:g}_absy{abs_y_low:g}_{abs_y_high:g}"


def photon_from_beam(photon_beam: str) -> str:
    if photon_beam == "PhotonBeamA":
        return "gammaN"
    if photon_beam == "PhotonBeamB":
        return "Ngamma"
    return ""


def final_bin_analysis_index(row: dict[str, Any]) -> int:
    pt_low = row["pt_min"]
    pt_high = row["pt_max"]
    y_low = row["y_min"]
    y_high = row["y_max"]
    if pt_low == 2.0 and pt_high == 5.0 and y_low == -1.0 and y_high == 1.0:
        return 0
    if pt_low == 5.0 and pt_high == 8.0 and -1.0 <= y_low and y_high <= 1.0:
        return 1
    if pt_low == 8.0 and pt_high == 12.0 and -1.0 <= y_low and y_high <= 1.0:
        return 2
    if pt_low == 5.0 and pt_high == 8.0 and (y_high <= -1.0 or y_low >= 1.0):
        return 4
    if pt_low == 8.0 and pt_high == 12.0 and (y_high <= -1.0 or y_low >= 1.0):
        return 5
    return -1


def safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]+", "_", text)


def root_open_path(path: str, eos_xrootd_prefix: str) -> str:
    if path.startswith("root://"):
        return path
    if path.startswith("/eos/") and eos_xrootd_prefix:
        return eos_xrootd_prefix.rstrip("/") + "//" + path.lstrip("/")
    return path


def rdf_files(paths: list[str], eos_xrootd_prefix: str) -> Any:
    out = ROOT.std.vector("string")()
    for path in paths:
        out.push_back(root_open_path(path, eos_xrootd_prefix))
    return out


def branch_names(root_path: str, tree_name: str) -> set[str]:
    root_file = ROOT.TFile.Open(root_path)
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open schema probe file {root_path}")
    tree = root_file.Get(tree_name)
    if not tree:
        root_file.Close()
        raise OSError(f"schema probe file has no {tree_name}: {root_path}")
    branches = tree.GetListOfBranches()
    names = {branches.At(index).GetName() for index in range(branches.GetEntries())}
    root_file.Close()
    return names


def trigger_expr(names: set[str], family: str) -> str:
    if family == "low":
        hlt = [name for name in LOW_PT_HLT if name in names]
        if hlt:
            return "(" + " || ".join(f"{name} != 0" for name in hlt) + ")"
        return "(L1_ZDC1n_OR_BptxAND != 0)"
    hlt = [name for name in HIGH_PT_HLT if name in names]
    if hlt:
        return "(" + " || ".join(f"{name} != 0" for name in hlt) + ")"
    return (
        "(L1_ZDC1n_XOR_MinimumBiasHF1_AND_BptxAND != 0 || "
        "L1_ZDC1n_AsymXOR_MinimumBiasHF1_AND_BptxAND != 0)"
    )


def base_expr(names: set[str]) -> str:
    parts = ["pprimaryVertexFilter != 0", "pclusterCompatibilityFilter != 0"]
    if "cscTightHalo2015Filter" in names:
        parts.append("(cscTightHalo2015Filter < 0 || cscTightHalo2015Filter == 1)")
    if "nVtx" in names:
        parts.append("(nVtx < 0 || nVtx <= 3)")
    return "(" + " && ".join(parts) + ")"


def topology_expr(row: dict[str, Any]) -> str:
    if row["photon_direction_label"] == "gammaN":
        return (
            f"(hiZDCplus >= {ZDC_PLUS_XN_GEV} && hiZDCminus < {ZDC_MINUS_XN_GEV} "
            f"&& hiHFEPlus_pf < {HF_PLUS_GAP_GEV})"
        )
    return (
        f"(hiZDCminus >= {ZDC_MINUS_XN_GEV} && hiZDCplus < {ZDC_PLUS_XN_GEV} "
        f"&& hiHFEMinus_pf < {HF_MINUS_GAP_GEV})"
    )


def declare_selectors() -> None:
    ROOT.gInterpreter.Declare(
        r"""
        #include <ROOT/RVec.hxx>
        #include <cmath>
        #include <vector>

        ROOT::VecOps::RVec<float> final_dls3d_data_values(
            const ROOT::VecOps::RVec<float>& mass,
            const ROOT::VecOps::RVec<float>& y,
            const ROOT::VecOps::RVec<int>& analysis_bin,
            const ROOT::VecOps::RVec<int>& pass_cut,
            const ROOT::VecOps::RVec<float>& distance,
            const ROOT::VecOps::RVec<float>& distance_error,
            const int expected_bin,
            const double y_low,
            const double y_high,
            const double mass_low,
            const double mass_high,
            const bool make_log
        ) {
            ROOT::VecOps::RVec<float> out;
            const std::size_t n = mass.size();
            out.reserve(n);
            for (std::size_t i = 0; i < n; ++i) {
                if (
                    i >= y.size() ||
                    i >= analysis_bin.size() ||
                    i >= pass_cut.size() ||
                    i >= distance.size() ||
                    i >= distance_error.size()
                ) {
                    break;
                }
                if (!pass_cut[i] || analysis_bin[i] != expected_bin) {
                    continue;
                }
                const float yi = y[i];
                const float mi = mass[i];
                if (yi < y_low || yi >= y_high || mi < mass_low || mi >= mass_high) {
                    continue;
                }
                const float err = distance_error[i];
                if (!(err > 0.0f)) {
                    continue;
                }
                const float dls = distance[i] / err;
                if (!std::isfinite(dls) || !(dls > 0.0f)) {
                    continue;
                }
                out.emplace_back(make_log ? std::log10(dls) : dls);
            }
            return out;
        }

        ROOT::VecOps::RVec<float> final_dls3d_mc_values(
            const ROOT::VecOps::RVec<float>& mass,
            const ROOT::VecOps::RVec<float>& pt,
            const ROOT::VecOps::RVec<float>& y,
            const ROOT::VecOps::RVec<int>& dgen,
            const ROOT::VecOps::RVec<float>& distance,
            const ROOT::VecOps::RVec<float>& distance_error,
            const ROOT::VecOps::RVec<float>& alpha,
            const ROOT::VecOps::RVec<float>& dtheta,
            const ROOT::VecOps::RVec<float>& chi2cl,
            const ROOT::VecOps::RVec<float>& trk1_pt,
            const ROOT::VecOps::RVec<float>& trk2_pt,
            const ROOT::VecOps::RVec<float>& trk1_eta,
            const ROOT::VecOps::RVec<float>& trk2_eta,
            const ROOT::VecOps::RVec<float>& trk1_pt_err,
            const ROOT::VecOps::RVec<float>& trk2_pt_err,
            const ROOT::VecOps::RVec<int>& trk1_high_purity,
            const ROOT::VecOps::RVec<int>& trk2_high_purity,
            const double pt_low,
            const double pt_high,
            const double y_low,
            const double y_high,
            const double mass_low,
            const double mass_high,
            const int truth_code,
            const double alpha_max,
            const double dls3d_min,
            const double vprob_min,
            const double dtheta_max,
            const double min_trk_pt_min,
            const bool make_log
        ) {
            ROOT::VecOps::RVec<float> out;
            const std::size_t n = mass.size();
            out.reserve(n);
            for (std::size_t i = 0; i < n; ++i) {
                if (
                    i >= pt.size() ||
                    i >= y.size() ||
                    i >= dgen.size() ||
                    i >= distance.size() ||
                    i >= distance_error.size() ||
                    i >= alpha.size() ||
                    i >= dtheta.size() ||
                    i >= chi2cl.size() ||
                    i >= trk1_pt.size() ||
                    i >= trk2_pt.size() ||
                    i >= trk1_eta.size() ||
                    i >= trk2_eta.size() ||
                    i >= trk1_pt_err.size() ||
                    i >= trk2_pt_err.size() ||
                    i >= trk1_high_purity.size() ||
                    i >= trk2_high_purity.size()
                ) {
                    break;
                }
                if (dgen[i] != truth_code) {
                    continue;
                }
                const float mi = mass[i];
                const float pti = pt[i];
                const float yi = y[i];
                if (mi < mass_low || mi >= mass_high || pti < pt_low || pti >= pt_high || yi < y_low || yi >= y_high) {
                    continue;
                }
                const float err = distance_error[i];
                if (!(err > 0.0f)) {
                    continue;
                }
                const float dls = distance[i] / err;
                if (!std::isfinite(dls) || !(dls > 0.0f)) {
                    continue;
                }
                const float min_trk_pt = trk1_pt[i] < trk2_pt[i] ? trk1_pt[i] : trk2_pt[i];
                if (
                    trk1_high_purity[i] != 1 ||
                    trk2_high_purity[i] != 1 ||
                    std::fabs(trk1_eta[i]) >= 2.4f ||
                    std::fabs(trk2_eta[i]) >= 2.4f ||
                    !(trk1_pt[i] > 1.0f) ||
                    !(trk2_pt[i] > 1.0f) ||
                    !(trk1_pt_err[i] / trk1_pt[i] < 0.1f) ||
                    !(trk2_pt_err[i] / trk2_pt[i] < 0.1f)
                ) {
                    continue;
                }
                if (
                    !(alpha[i] < alpha_max) ||
                    !(dls > dls3d_min) ||
                    !(chi2cl[i] > vprob_min) ||
                    !(dtheta[i] < dtheta_max) ||
                    !(min_trk_pt > min_trk_pt_min)
                ) {
                    continue;
                }
                out.emplace_back(make_log ? std::log10(dls) : dls);
            }
            return out;
        }
        """
    )


def make_hist(name: str, title: str, observable: str, df: Any, column: str) -> Any:
    cfg = OBSERVABLES[observable]
    return df.Histo1D(
        (
            name,
            f"{title};{cfg['title']};Candidates",
            int(cfg["nbins"]),
            float(cfg["low"]),
            float(cfg["high"]),
        ),
        column,
    )


def collect_data(
    *,
    rows: list[dict[str, str]],
    bins: list[dict[str, Any]],
    eos_xrootd_prefix: str,
    threads: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if threads > 1:
        ROOT.EnableImplicitMT(threads)
    paths = [row["root_path"] for row in rows]
    if not paths:
        raise ValueError("empty data chunk")
    open_paths = [root_open_path(path, eos_xrootd_prefix) for path in paths]
    names = branch_names(open_paths[0], "Tree")
    required = {
        "Dmass",
        "Dy",
        "DanalysisBin",
        "DpassCutRecommendedDerived",
        "DsvpvDistance",
        "DsvpvDisErr",
        "hiZDCplus",
        "hiZDCminus",
        "hiHFEPlus_pf",
        "hiHFEMinus_pf",
        "pprimaryVertexFilter",
        "pclusterCompatibilityFilter",
    }
    missing = sorted(required - names)
    if missing:
        raise ValueError(f"data schema missing branches: {missing}")

    df0 = ROOT.RDataFrame("Tree", rdf_files(paths, eos_xrootd_prefix))
    count_total = df0.Count()
    base = base_expr(names)
    hist_ptrs: dict[str, Any] = {}
    for row in bins:
        expected_bin = final_bin_analysis_index(row)
        if expected_bin < 0:
            continue
        trigger_family = "low" if row["pt_min"] < 5.0 else "high"
        df_bin = df0.Filter(base).Filter(trigger_expr(names, trigger_family)).Filter(topology_expr(row))
        for category, (mass_low, mass_high) in DATA_WINDOWS.items():
            for observable in OBSERVABLES:
                make_log = "true" if observable == "log10_dls3d" else "false"
                column = f"col_{safe_name(category)}_{safe_name(row['bin_id'])}_{observable}"
                expr = (
                    "final_dls3d_data_values("
                    "Dmass, Dy, DanalysisBin, DpassCutRecommendedDerived, DsvpvDistance, DsvpvDisErr, "
                    f"{expected_bin}, {row['y_min']}, {row['y_max']}, {mass_low}, {mass_high}, {make_log})"
                )
                name = f"{category}__{row['bin_id']}__{observable}"
                hist_ptrs[name] = make_hist(name, name, observable, df_bin.Define(column, expr), column)

    histograms = {name: ptr.GetValue().Clone(name) for name, ptr in hist_ptrs.items()}
    for hist in histograms.values():
        hist.SetDirectory(0)
    selected_by_hist = {name: float(hist.Integral()) for name, hist in histograms.items()}
    metadata = {
        "mode": "data",
        "input_files": len(paths),
        "tree_name": "Tree",
        "events_seen": int(count_total.GetValue()),
        "histograms": len(histograms),
        "selected_by_hist": selected_by_hist,
        "mass_windows": DATA_WINDOWS,
        "selection": "final canonical data: event topology/trigger plus DpassCutRecommendedDerived",
    }
    return histograms, metadata


def collect_mc(
    *,
    rows: list[dict[str, str]],
    bins: list[dict[str, Any]],
    cuts_by_scope: dict[str, dict[str, float]],
    eos_xrootd_prefix: str,
    threads: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if threads > 1:
        ROOT.EnableImplicitMT(threads)
    paths = [row["root_path"] for row in rows]
    if not paths:
        raise ValueError("empty MC chunk")
    source_ids = sorted({row["source_id"] for row in rows})
    promptness_values = sorted({row["promptness"] for row in rows})
    photon_beams = sorted({row["photon_beam"] for row in rows})
    if len(promptness_values) != 1 or len(photon_beams) != 1:
        raise ValueError(f"MC chunk mixes promptness/beam: {promptness_values}, {photon_beams}")
    promptness = promptness_values[0]
    photon_beam = photon_beams[0]
    photon_label = photon_from_beam(photon_beam)
    template_class = "mc_prompt" if promptness == "prompt" else "mc_feeddown"

    open_paths = [root_open_path(path, eos_xrootd_prefix) for path in paths]
    names = branch_names(open_paths[0], "Dfinder/ntDkpi")
    required = {
        "Dmass",
        "Dpt",
        "Dy",
        "Dgen",
        "DsvpvDistance",
        "DsvpvDisErr",
        "Dalpha",
        "Ddtheta",
        "Dchi2cl",
        "Dtrk1Pt",
        "Dtrk2Pt",
        "Dtrk1Eta",
        "Dtrk2Eta",
        "Dtrk1PtErr",
        "Dtrk2PtErr",
        "Dtrk1highPurity",
        "Dtrk2highPurity",
    }
    missing = sorted(required - names)
    if missing:
        raise ValueError(f"MC schema missing branches: {missing}")

    df0 = ROOT.RDataFrame("Dfinder/ntDkpi", rdf_files(paths, eos_xrootd_prefix))
    count_total = df0.Count()
    hist_ptrs: dict[str, Any] = {}
    skipped_bins: list[str] = []
    for row in bins:
        if row["photon_direction_label"] != photon_label:
            continue
        scope = absy_scope(row)
        cuts = cuts_by_scope.get(scope)
        if not cuts:
            skipped_bins.append(row["bin_id"])
            continue
        for window_name, (mass_low, mass_high) in MC_WINDOWS.items():
            for truth_label, truth_code in [("signal", SIGNAL_DGEN_CODE), ("swapped", SWAPPED_DGEN_CODE)]:
                base_category = template_class if truth_label == "signal" else f"{template_class}_swapped"
                category = f"{base_category}_{window_name}"
                for observable in OBSERVABLES:
                    make_log = "true" if observable == "log10_dls3d" else "false"
                    column = f"col_{safe_name(category)}_{safe_name(row['bin_id'])}_{observable}"
                    expr = (
                        "final_dls3d_mc_values("
                        "Dmass, Dpt, Dy, Dgen, DsvpvDistance, DsvpvDisErr, "
                        "Dalpha, Ddtheta, Dchi2cl, Dtrk1Pt, Dtrk2Pt, "
                        "Dtrk1Eta, Dtrk2Eta, Dtrk1PtErr, Dtrk2PtErr, "
                        "Dtrk1highPurity, Dtrk2highPurity, "
                        f"{row['pt_min']}, {row['pt_max']}, {row['y_min']}, {row['y_max']}, "
                        f"{mass_low}, {mass_high}, {truth_code}, "
                        f"{cuts['alpha_max']}, {cuts['dls3d_min']}, {cuts['vprob_min']}, "
                        f"{cuts['dtheta_max']}, {cuts['min_trk_pt_min']}, {make_log})"
                    )
                    name = f"{category}__{row['bin_id']}__{observable}"
                    hist_ptrs[name] = make_hist(name, name, observable, df0.Define(column, expr), column)

    histograms = {name: ptr.GetValue().Clone(name) for name, ptr in hist_ptrs.items()}
    for hist in histograms.values():
        hist.SetDirectory(0)
    selected_by_hist = {name: float(hist.Integral()) for name, hist in histograms.items()}
    metadata = {
        "mode": "mc",
        "source_ids": source_ids,
        "promptness": promptness,
        "photon_beam": photon_beam,
        "photon_direction_label": photon_label,
        "input_files": len(paths),
        "tree_name": "Dfinder/ntDkpi",
        "events_seen": int(count_total.GetValue()),
        "histograms": len(histograms),
        "selected_by_hist": selected_by_hist,
        "skipped_bins_without_cuts": skipped_bins,
        "mass_windows": MC_WINDOWS,
        "selection": "official Twiki 2024 forced-D0 forest: Dgen signal/swapped plus accepted D0 topology/track cuts",
    }
    return histograms, metadata


def write_histograms(path: Path, histograms: dict[str, Any], metadata: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    root_file = ROOT.TFile(str(path), "RECREATE")
    for name in sorted(histograms):
        hist = histograms[name].Clone(name)
        hist.SetDirectory(root_file)
        hist.Write(name)
    ROOT.TNamed("metadata_json", json.dumps(metadata, sort_keys=True)).Write("metadata_json")
    root_file.Close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-csv", type=Path, required=True)
    parser.add_argument("--final-stack", type=Path, required=True)
    parser.add_argument("--recommendations-csv", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--eos-xrootd-prefix", default="")
    parser.add_argument("--threads", type=int, default=1)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    start = time.time()
    rows = read_csv(args.chunk_csv)
    mode_counts = Counter(row.get("mode", "") for row in rows)
    mode = next(iter(mode_counts)) if len(mode_counts) == 1 else ""
    payload: dict[str, Any] = {
        "chunk_id": args.chunk_csv.stem,
        "chunk_csv": str(args.chunk_csv),
        "mode": mode,
        "status": "started",
        "input_rows": len(rows),
        "input_files": len({row.get("root_path", "") for row in rows}),
        "first_root_path": rows[0].get("root_path", "") if rows else "",
        "last_root_path": rows[-1].get("root_path", "") if rows else "",
        "output_root": str(args.output_root),
        "output_json": str(args.output_json),
        "threads": args.threads,
    }
    try:
        if mode not in {"data", "mc"}:
            raise ValueError(f"chunk must contain exactly one mode, got {dict(mode_counts)}")
        declare_selectors()
        bins = load_final_bins(args.final_stack)
        cuts_by_scope = load_recommended_cuts(args.recommendations_csv)
        if mode == "data":
            histograms, metadata = collect_data(
                rows=rows,
                bins=bins,
                eos_xrootd_prefix=args.eos_xrootd_prefix,
                threads=args.threads,
            )
        else:
            histograms, metadata = collect_mc(
                rows=rows,
                bins=bins,
                cuts_by_scope=cuts_by_scope,
                eos_xrootd_prefix=args.eos_xrootd_prefix,
                threads=args.threads,
            )
        payload.update(metadata)
        payload["status"] = "succeeded"
        write_histograms(args.output_root, histograms, payload)
        payload["output_root_sha256"] = sha256(args.output_root)
    except Exception as exc:
        payload.update({"status": "failed", "error": repr(exc)})
        write_json(args.output_json, payload)
        raise
    finally:
        payload["elapsed_seconds"] = round(time.time() - start, 3)
        write_json(args.output_json, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
