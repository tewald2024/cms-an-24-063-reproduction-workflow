#!/usr/bin/env python3
"""Probe DLS3D prompt-fraction statistics in the Twiki primary data skims."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_twiki_primary_raw_yield_histograms_rdf import (  # noqa: E402
    base_expr,
    first_schema,
    rdf_files,
    topology_expr,
    trigger_expr,
)


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
DEFAULT_MANIFEST = NOTE_DIR / "twiki_primary_data_skim_manifest.txt"
DEFAULT_FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
DEFAULT_OUT_DIR = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_probe"

MASS_LOW = 1.70
MASS_HIGH = 2.00
SIGNAL_LOW = 1.84
SIGNAL_HIGH = 1.89
SIDEBAND_LOW_MIN = 1.70
SIDEBAND_LOW_MAX = 1.78
SIDEBAND_HIGH_MIN = 1.94
SIDEBAND_HIGH_MAX = 2.00
SIDE_BAND_SCALE = (SIGNAL_HIGH - SIGNAL_LOW) / (
    (SIDEBAND_LOW_MAX - SIDEBAND_LOW_MIN) + (SIDEBAND_HIGH_MAX - SIDEBAND_HIGH_MIN)
)

WINDOWS = {
    "signal": (SIGNAL_LOW, SIGNAL_HIGH),
    "sideband_low": (SIDEBAND_LOW_MIN, SIDEBAND_LOW_MAX),
    "sideband_high": (SIDEBAND_HIGH_MIN, SIDEBAND_HIGH_MAX),
    "mass_range": (MASS_LOW, MASS_HIGH),
}

POLICIES = {
    0: "no_topological_cuts",
    1: "DpassCutNominal",
    2: "DpassCutLoose",
    3: "paper_reconstructed_full",
    4: "paper_reconstructed_pre_dls3d",
}

PAPER_CUTS = {
    "pt2_5_absy0_1": {"alpha": 0.40, "dls3d": 2.5, "vprob": 0.10, "dtheta": 0.50, "min_trk_pt": 1.0},
    "pt5_8_absy0_1": {"alpha": 0.35, "dls3d": 3.5, "vprob": 0.10, "dtheta": 0.30, "min_trk_pt": 1.0},
    "pt8_12_absy0_1": {"alpha": 0.40, "dls3d": 3.5, "vprob": 0.10, "dtheta": 0.30, "min_trk_pt": 1.0},
    "pt2_5_absy1_2": {"alpha": 0.20, "dls3d": 2.5, "vprob": 0.10, "dtheta": 0.30, "min_trk_pt": 1.0},
    "pt5_8_absy1_2": {"alpha": 0.25, "dls3d": 3.5, "vprob": 0.10, "dtheta": 0.30, "min_trk_pt": 1.0},
    "pt8_12_absy1_2": {"alpha": 0.25, "dls3d": 3.5, "vprob": 0.10, "dtheta": 0.30, "min_trk_pt": 1.0},
}

COUNT_COLUMNS = [
    "policy",
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "signal_entries",
    "sideband_low_entries",
    "sideband_high_entries",
    "sideband_entries",
    "sideband_scaled_entries",
    "sideband_subtracted_entries",
    "mass_range_entries",
    "finite_dls3d_signal_entries",
    "nonzero_signal_bins",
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


def read_manifest(path: Path) -> list[str]:
    with path.open() as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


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


def load_final_bins(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in read_csv(path):
        pt_min = float(row["pt_min_GeV"])
        pt_max = float(row["pt_max_GeV"])
        y_min = float(row["y_min"])
        y_max = float(row["y_max"])
        out.append(
            {
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "bin_id": row["bin_id"],
                "pt_min": pt_min,
                "pt_max": pt_max,
                "y_min": y_min,
                "y_max": y_max,
                "pt_range_GeV": f"{pt_min:g}-{pt_max:g}",
                "y_range": f"[{y_min:g},{y_max:g}]",
                "scope": scope(pt_min, pt_max, y_min, y_max),
            }
        )
    return out


def scope(pt_min: float, pt_max: float, y_min: float, y_max: float) -> str:
    abs_low = 0.0 if y_min < 0.0 < y_max else min(abs(y_min), abs(y_max))
    abs_high = max(abs(y_min), abs(y_max))
    return f"pt{pt_min:g}_{pt_max:g}_absy{abs_low:g}_{abs_high:g}".replace(".", "p")


def declare_selector() -> None:
    ROOT.gInterpreter.Declare(
        r"""
        #include <ROOT/RVec.hxx>
        #include <cmath>

        template <typename T>
        bool value_at(const T& values, const std::size_t index) {
            return index < values.size() && static_cast<bool>(values[index]);
        }

        template <typename Vec>
        double numeric_at(const Vec& values, const std::size_t index, const double fallback=-999.0) {
            if (index >= values.size()) {
                return fallback;
            }
            return static_cast<double>(values[index]);
        }

        template <typename MassVec, typename PtVec, typename YVec, typename AlphaVec,
                  typename DthetaVec, typename VprobVec, typename Trk1Vec, typename Trk2Vec,
                  typename DistVec, typename DistErrVec, typename NominalVec, typename LooseVec>
        ROOT::VecOps::RVec<float> select_twiki_primary_dls3d_values(
            const MassVec& mass,
            const PtVec& pt,
            const YVec& y,
            const AlphaVec& alpha,
            const DthetaVec& dtheta,
            const VprobVec& vprob,
            const Trk1Vec& trk1_pt,
            const Trk2Vec& trk2_pt,
            const DistVec& distance,
            const DistErrVec& distance_error,
            const NominalVec& pass_nominal,
            const LooseVec& pass_loose,
            const int policy,
            const double pt_low,
            const double pt_high,
            const double y_low,
            const double y_high,
            const double mass_low,
            const double mass_high,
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
                const double mi = numeric_at(mass, i);
                const double pti = numeric_at(pt, i);
                const double yi = numeric_at(y, i);
                if (!std::isfinite(mi) || !std::isfinite(pti) || !std::isfinite(yi)) {
                    continue;
                }
                if (mi < mass_low || mi >= mass_high || pti < pt_low || pti >= pt_high || yi < y_low || yi >= y_high) {
                    continue;
                }
                const double err = numeric_at(distance_error, i);
                const double dls3d = err > 0.0 ? numeric_at(distance, i) / err : -999.0;
                if (!std::isfinite(dls3d) || dls3d <= 0.0) {
                    continue;
                }

                bool selected = true;
                if (policy == 1) {
                    selected = value_at(pass_nominal, i);
                } else if (policy == 2) {
                    selected = value_at(pass_loose, i);
                } else if (policy == 3 || policy == 4) {
                    const double min_trk = std::min(numeric_at(trk1_pt, i), numeric_at(trk2_pt, i));
                    selected =
                        numeric_at(alpha, i) < alpha_max &&
                        numeric_at(vprob, i) > vprob_min &&
                        numeric_at(dtheta, i) < dtheta_max &&
                        min_trk > min_trk_pt_min;
                    if (policy == 3) {
                        selected = selected && dls3d > dls3d_min;
                    }
                }
                if (!selected) {
                    continue;
                }
                out.emplace_back(static_cast<float>(make_log ? std::log10(dls3d) : dls3d));
            }
            return out;
        }
        """
    )


def make_hist(df: Any, name: str, column: str) -> Any:
    return df.Histo1D((name, f"{name};log10(DLS3D);Candidates", 84, -2.0, 2.2), column)


def schema_policies(names: set[str]) -> dict[int, dict[str, Any]]:
    required_common = {
        "Dmass",
        "Dpt",
        "Dy",
        "Dalpha",
        "Ddtheta",
        "Dchi2cl",
        "Dtrk1Pt",
        "Dtrk2Pt",
        "DsvpvDistance",
        "DsvpvDisErr",
    }
    missing_common = sorted(required_common - names)
    policies: dict[int, dict[str, Any]] = {}
    for policy_id, label in POLICIES.items():
        missing = list(missing_common)
        if policy_id == 1 and "DpassCutNominal" not in names:
            missing.append("DpassCutNominal")
        if policy_id == 2 and "DpassCutLoose" not in names:
            missing.append("DpassCutLoose")
        policies[policy_id] = {
            "label": label,
            "enabled": not missing,
            "missing_branches": missing,
        }
    return policies


def probe(
    *,
    input_paths: list[str],
    bins: list[dict[str, Any]],
    output_dir: Path,
    eos_xrootd_prefix: str,
    chunk_size: int,
    threads: int,
) -> dict[str, Any]:
    if threads > 0:
        ROOT.EnableImplicitMT(threads)
    names = first_schema(input_paths, eos_xrootd_prefix)
    policies = schema_policies(names)
    enabled_policies = [policy_id for policy_id, info in policies.items() if info["enabled"]]
    if not enabled_policies:
        raise ValueError(f"no enabled DLS3D policies; schema policies={policies}")

    base = base_expr(names)
    nominal_branch = "DpassCutNominal" if "DpassCutNominal" in names else "DpassCutLoose"
    loose_branch = "DpassCutLoose" if "DpassCutLoose" in names else nominal_branch
    declare_selector()
    chunks = [input_paths[index : index + chunk_size] for index in range(0, len(input_paths), chunk_size)]
    histograms: dict[tuple[int, str, str], Any] = {}
    for policy_id in enabled_policies:
        for row in bins:
            for window in WINDOWS:
                name = f"{POLICIES[policy_id]}__{row['bin_id']}__{window}"
                hist = ROOT.TH1D(name, name, 84, -2.0, 2.2)
                hist.Sumw2()
                histograms[(policy_id, row["bin_id"], window)] = hist

    summary: dict[str, Any] = {
        "status": "running",
        "source_files_seen": len(input_paths),
        "source_files_opened": 0,
        "events_seen": 0,
        "events_passing_base": 0,
        "chunks_total": len(chunks),
        "chunks_completed": 0,
        "schema": {
            "branch_count": len(names),
            "dls3d_branches_present": all(name in names for name in ["DsvpvDistance", "DsvpvDisErr"]),
            "selection_branches": {name: name in names for name in ["DpassCutNominal", "DpassCutLoose"]},
            "component_branches": {
                name: name in names
                for name in ["Dalpha", "Ddtheta", "Dchi2cl", "Dtrk1Pt", "Dtrk2Pt", "DsvpvDistance", "DsvpvDisErr"]
            },
            "base_expr": base,
        },
        "policies": policies,
        "file_status": [],
    }

    for chunk_index, paths in enumerate(chunks, start=1):
        print(
            f"[twiki-primary-dls3d] chunk {chunk_index}/{len(chunks)} files={len(paths)}",
            file=sys.stderr,
            flush=True,
        )
        df0 = ROOT.RDataFrame("Tree", rdf_files(paths, eos_xrootd_prefix))
        count = df0.Count()
        base_df = df0.Filter(base, "base_event_selection")
        base_count = base_df.Count()
        proxies: list[tuple[int, str, str, Any]] = []
        for row in bins:
            family = "low" if row["pt_min"] < 5.0 else "high"
            event_filter = f"{topology_expr(names, row['photon_direction_label'])} && {trigger_expr(names, family)}"
            df_bin = base_df.Filter(event_filter, f"event_{row['bin_id']}")
            cuts = PAPER_CUTS[row["scope"]]
            for policy_id in enabled_policies:
                for window, (mass_low, mass_high) in WINDOWS.items():
                    column = f"dls3d_{policy_id}_{row['bin_id']}_{window}"
                    expr = (
                        "select_twiki_primary_dls3d_values("
                        "Dmass, Dpt, Dy, Dalpha, Ddtheta, Dchi2cl, Dtrk1Pt, Dtrk2Pt, "
                        f"DsvpvDistance, DsvpvDisErr, {nominal_branch}, {loose_branch}, "
                        f"{policy_id}, {row['pt_min']}, {row['pt_max']}, {row['y_min']}, {row['y_max']}, "
                        f"{mass_low}, {mass_high}, {cuts['alpha']}, {cuts['dls3d']}, "
                        f"{cuts['vprob']}, {cuts['dtheta']}, {cuts['min_trk_pt']}, true)"
                    )
                    proxy = make_hist(df_bin.Define(column, expr), f"h_chunk{chunk_index}_{column}", column)
                    proxies.append((policy_id, row["bin_id"], window, proxy))
        for policy_id, bin_id, window, proxy in proxies:
            histograms[(policy_id, bin_id, window)].Add(proxy.GetValue())
        chunk_events = int(count.GetValue())
        chunk_base = int(base_count.GetValue())
        summary["events_seen"] += chunk_events
        summary["events_passing_base"] += chunk_base
        summary["source_files_opened"] += len(paths)
        summary["chunks_completed"] = chunk_index
        summary["file_status"].append(
            {
                "chunk_index": chunk_index,
                "files": len(paths),
                "events": chunk_events,
                "base_events": chunk_base,
                "status": "opened",
            }
        )
        print(
            f"[twiki-primary-dls3d] done chunk {chunk_index}/{len(chunks)} events={chunk_events} base={chunk_base}",
            file=sys.stderr,
            flush=True,
        )

    count_rows: list[dict[str, Any]] = []
    totals: dict[str, dict[str, float]] = {}
    for policy_id in enabled_policies:
        policy = POLICIES[policy_id]
        totals[policy] = {
            "signal_entries": 0.0,
            "sideband_entries": 0.0,
            "sideband_scaled_entries": 0.0,
            "sideband_subtracted_entries": 0.0,
            "mass_range_entries": 0.0,
            "nonzero_signal_bins": 0.0,
        }
        for row in bins:
            signal = float(histograms[(policy_id, row["bin_id"], "signal")].Integral())
            side_low = float(histograms[(policy_id, row["bin_id"], "sideband_low")].Integral())
            side_high = float(histograms[(policy_id, row["bin_id"], "sideband_high")].Integral())
            side = side_low + side_high
            scaled = side * SIDE_BAND_SCALE
            subtracted = signal - scaled
            mass_range = float(histograms[(policy_id, row["bin_id"], "mass_range")].Integral())
            nonzero_bins = int(signal > 0.0)
            count_rows.append(
                {
                    "policy": policy,
                    "bin_id": row["bin_id"],
                    "topology": row["topology"],
                    "photon_direction_label": row["photon_direction_label"],
                    "pt_range_GeV": row["pt_range_GeV"],
                    "y_range": row["y_range"],
                    "signal_entries": signal,
                    "sideband_low_entries": side_low,
                    "sideband_high_entries": side_high,
                    "sideband_entries": side,
                    "sideband_scaled_entries": scaled,
                    "sideband_subtracted_entries": subtracted,
                    "mass_range_entries": mass_range,
                    "finite_dls3d_signal_entries": signal,
                    "nonzero_signal_bins": nonzero_bins,
                }
            )
            totals[policy]["signal_entries"] += signal
            totals[policy]["sideband_entries"] += side
            totals[policy]["sideband_scaled_entries"] += scaled
            totals[policy]["sideband_subtracted_entries"] += subtracted
            totals[policy]["mass_range_entries"] += mass_range
            totals[policy]["nonzero_signal_bins"] += nonzero_bins

    output_dir.mkdir(parents=True, exist_ok=True)
    counts_csv = output_dir / "twiki_primary_dls3d_prompt_fraction_probe_counts.csv"
    write_csv(counts_csv, count_rows, COUNT_COLUMNS)
    root_path = output_dir / "twiki_primary_dls3d_prompt_fraction_probe_histograms.root"
    root_file = ROOT.TFile(str(root_path), "RECREATE")
    for key, hist in histograms.items():
        hist.Write(hist.GetName())
    root_file.Close()

    summary.update(
        {
            "status": "twiki_primary_dls3d_prompt_fraction_probe_complete",
            "sideband_scale_signal_width_over_total_sideband_width": SIDE_BAND_SCALE,
            "policies_enabled": [POLICIES[policy_id] for policy_id in enabled_policies],
            "policy_totals": totals,
            "outputs": {
                "counts_csv": rel(counts_csv),
                "counts_csv_sha256": sha256(counts_csv),
                "histograms_root": rel(root_path),
                "histograms_root_sha256": sha256(root_path),
            },
        }
    )
    summary_json = output_dir / "twiki_primary_dls3d_prompt_fraction_probe_summary.json"
    write_json(summary_json, summary)
    summary["outputs"]["summary_json"] = rel(summary_json)
    summary["outputs"]["summary_json_sha256"] = sha256(summary_json)
    write_json(summary_json, summary)
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--final-stack", type=Path, default=DEFAULT_FINAL_STACK)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--max-files", type=int, default=2)
    parser.add_argument("--chunk-size", type=int, default=1)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--eos-xrootd-prefix", default="")
    return parser.parse_args()


def cli_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    cwd_path = Path.cwd() / path
    if cwd_path.exists():
        return cwd_path
    return WORKDIR / path


def cli_output_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return Path.cwd() / path


def main() -> int:
    args = parse_args()
    start = time.time()
    manifest = cli_path(args.input_manifest)
    final_stack = cli_path(args.final_stack)
    output_dir = cli_output_path(args.output_dir)
    input_paths = read_manifest(manifest)
    if args.max_files > 0:
        input_paths = input_paths[: args.max_files]
    if not input_paths:
        raise ValueError(f"empty manifest: {manifest}")
    bins = load_final_bins(final_stack)
    summary = probe(
        input_paths=input_paths,
        bins=bins,
        output_dir=output_dir,
        eos_xrootd_prefix=args.eos_xrootd_prefix,
        chunk_size=args.chunk_size,
        threads=args.threads,
    )
    summary["elapsed_seconds"] = time.time() - start
    write_json(output_dir / "twiki_primary_dls3d_prompt_fraction_probe_summary.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
