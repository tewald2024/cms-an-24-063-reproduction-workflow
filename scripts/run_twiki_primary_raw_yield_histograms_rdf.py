#!/usr/bin/env python3
"""Fill final-bin raw-yield histograms from Twiki primary D0 skims with RDF."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import run_d0_roofit_raw_yield_workspaces_rdf as rdf  # noqa: E402
from run_d0_roofit_raw_yield_workspaces import (  # noqa: E402
    FINAL_STACK,
    HF_MINUS_GAP_GEV,
    HF_PLUS_GAP_GEV,
    MASS_BINS,
    MASS_HIGH,
    MASS_LOW,
    WORKDIR,
    ZDC_MINUS_XN_GEV,
    ZDC_PLUS_XN_GEV,
    branch_names,
    load_final_bins,
    rel,
    root_open_path,
)


NOTE_DIR = WORKDIR / "output" / "analysis_note"
DEFAULT_MANIFEST = NOTE_DIR / "twiki_primary_data_skim_manifest.txt"
DEFAULT_OUT_DIR = NOTE_DIR / "raw_yield_roofit_workspace_twiki_primary_rdf"

SUMMARY_COLUMNS = rdf.SUMMARY_COLUMNS


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def package_relative_rel(output_dir: Path):
    def _rel(path: Path) -> str:
        resolved = path.resolve()
        try:
            return str(resolved.relative_to(output_dir.resolve()))
        except ValueError:
            try:
                return rel(resolved)
            except ValueError:
                return str(resolved)

    return _rel


def read_manifest(path: Path) -> list[str]:
    with path.open() as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def rdf_files(paths: list[str], eos_xrootd_prefix: str) -> Any:
    out = ROOT.std.vector("string")()
    for path in paths:
        out.push_back(root_open_path(path, eos_xrootd_prefix))
    return out


def chunks(items: list[str], size: int) -> list[list[str]]:
    if size <= 0:
        return [items]
    return [items[index : index + size] for index in range(0, len(items), size)]


def first_schema(input_paths: list[str], eos_xrootd_prefix: str) -> set[str]:
    root_file = ROOT.TFile.Open(root_open_path(input_paths[0], eos_xrootd_prefix))
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open schema probe file {input_paths[0]}")
    tree = root_file.Get("Tree")
    if not tree:
        root_file.Close()
        raise OSError(f"schema probe file has no Tree: {input_paths[0]}")
    names = branch_names(tree)
    root_file.Close()
    return names


def has_any(names: set[str], candidates: list[str]) -> bool:
    return any(name in names for name in candidates)


def first_present(names: set[str], candidates: list[str]) -> str:
    for name in candidates:
        if name in names:
            return name
    raise ValueError(f"schema missing all candidate branches: {candidates}")


def base_expr(names: set[str]) -> str:
    primary = first_present(names, ["selectedVtxFilter", "pprimaryVertexFilter"])
    cluster = first_present(names, ["ClusterCompatibilityFilter", "pclusterCompatibilityFilter"])
    parts = [f"{primary} != 0", f"{cluster} != 0"]
    if "cscTightHalo2015Filter" in names:
        parts.append("(cscTightHalo2015Filter < 0 || cscTightHalo2015Filter == 1)")
    if "nVtx" in names:
        parts.append("(nVtx < 0 || nVtx <= 3)")
    return "(" + " && ".join(parts) + ")"


def trigger_expr(names: set[str], family: str) -> str:
    if family == "low":
        if "isL1ZDCOr" in names:
            return "(isL1ZDCOr != 0)"
        return "(L1_ZDC1n_OR_BptxAND != 0)"
    if "isL1ZDCXORJet8" in names:
        return "(isL1ZDCXORJet8 != 0)"
    return (
        "(L1_ZDC1n_XOR_MinimumBiasHF1_AND_BptxAND != 0 || "
        "L1_ZDC1n_AsymXOR_MinimumBiasHF1_AND_BptxAND != 0)"
    )


def topology_expr(names: set[str], photon_direction: str) -> str:
    if photon_direction == "gammaN":
        if has_any(names, ["ZDCgammaN", "gapgammaN"]):
            return "(ZDCgammaN != 0 && gapgammaN != 0)"
        zdc_plus = first_present(names, ["hiZDCplus", "ZDCsumPlus"])
        zdc_minus = first_present(names, ["hiZDCminus", "ZDCsumMinus"])
        hf_plus = first_present(names, ["hiHFEPlus_pf", "HFEMaxPlus", "hiHFPlus_pfle1"])
        return (
            f"({zdc_plus} >= {ZDC_PLUS_XN_GEV} && {zdc_minus} < {ZDC_MINUS_XN_GEV} "
            f"&& {hf_plus} < {HF_PLUS_GAP_GEV})"
        )
    if has_any(names, ["ZDCNgamma", "gapNgamma"]):
        return "(ZDCNgamma != 0 && gapNgamma != 0)"
    zdc_plus = first_present(names, ["hiZDCplus", "ZDCsumPlus"])
    zdc_minus = first_present(names, ["hiZDCminus", "ZDCsumMinus"])
    hf_minus = first_present(names, ["hiHFEMinus_pf", "HFEMaxMinus", "hiHFMinus_pfle1"])
    return (
        f"({zdc_minus} >= {ZDC_MINUS_XN_GEV} && {zdc_plus} < {ZDC_PLUS_XN_GEV} "
        f"&& {hf_minus} < {HF_MINUS_GAP_GEV})"
    )


def declare_selector() -> None:
    ROOT.gInterpreter.Declare(
        r"""
        #include <ROOT/RVec.hxx>
        #include <cmath>

        template <typename MassVec, typename PtVec, typename YVec, typename PassVec>
        ROOT::VecOps::RVec<float> select_twiki_primary_bin_masses(
            const MassVec& mass,
            const PtVec& pt,
            const YVec& y,
            const PassVec& pass_cut,
            const double pt_low,
            const double pt_high,
            const double y_low,
            const double y_high,
            const double mass_low,
            const double mass_high
        ) {
            ROOT::VecOps::RVec<float> out;
            const std::size_t n = mass.size();
            out.reserve(n);
            for (std::size_t i = 0; i < n; ++i) {
                if (i >= pt.size() || i >= y.size() || i >= pass_cut.size()) {
                    break;
                }
                if (!pass_cut[i]) {
                    continue;
                }
                const double mi = static_cast<double>(mass[i]);
                const double pti = static_cast<double>(pt[i]);
                const double yi = static_cast<double>(y[i]);
                if (!std::isfinite(mi) || !std::isfinite(pti) || !std::isfinite(yi)) {
                    continue;
                }
                if (mi < mass_low || mi > mass_high) {
                    continue;
                }
                if (pti < pt_low || pti >= pt_high) {
                    continue;
                }
                if (yi < y_low || yi >= y_high) {
                    continue;
                }
                out.emplace_back(static_cast<float>(mi));
            }
            return out;
        }
        """
    )


def empty_histograms(bins: list[dict[str, Any]]) -> dict[str, Any]:
    out = {}
    for row in bins:
        bin_id = row["bin_id"]
        hist = ROOT.TH1D(
            f"h_mass_{bin_id}",
            f"{bin_id};m(K#pi) [GeV];Candidates",
            MASS_BINS,
            MASS_LOW,
            MASS_HIGH,
        )
        hist.Sumw2()
        out[bin_id] = hist
    return out


def write_hist_root(path: Path, histograms: dict[str, Any], metadata: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    root_file = ROOT.TFile(str(path), "RECREATE")
    for bin_id, hist in histograms.items():
        clone = hist.Clone(bin_id)
        clone.SetDirectory(root_file)
        clone.Write(bin_id)
    ROOT.TNamed("metadata_json", json.dumps(metadata, sort_keys=True)).Write("metadata_json")
    root_file.Close()


def collect_histograms(
    *,
    input_paths: list[str],
    bins: list[dict[str, Any]],
    selection_branch: str,
    eos_xrootd_prefix: str,
    chunk_size: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    names = first_schema(input_paths, eos_xrootd_prefix)
    required = {"Dmass", "Dpt", "Dy", selection_branch}
    missing = sorted(required - names)
    if missing:
        raise ValueError(f"schema probe is missing required branches: {missing}")
    base = base_expr(names)
    low_trigger = trigger_expr(names, "low")
    high_trigger = trigger_expr(names, "high")
    gamma_topology = topology_expr(names, "gammaN")
    ngamma_topology = topology_expr(names, "Ngamma")

    declare_selector()
    histograms = empty_histograms(bins)
    chunk_rows = chunks(input_paths, chunk_size)
    collection = {
        "collection_engine": "ROOT.RDataFrame",
        "source_files_seen": len(input_paths),
        "source_files_opened": 0,
        "events_seen": 0,
        "events_passing_base": 0,
        "events_passing_gammaN": 0,
        "events_passing_Ngamma": 0,
        "events_passing_low_trigger": 0,
        "events_passing_high_trigger": 0,
        "events_passing_high_not_low": 0,
        "candidate_after_d0_selection": 0,
        "candidate_after_mass_window": 0,
        "selection_branches": {selection_branch: len(input_paths)},
        "schema": {
            "branch_count": len(names),
            "selection_branch": selection_branch,
            "base_expr": base,
            "low_trigger_expr": low_trigger,
            "high_trigger_expr": high_trigger,
            "gammaN_topology_expr": gamma_topology,
            "Ngamma_topology_expr": ngamma_topology,
        },
        "file_status": [],
        "chunk_size": chunk_size,
        "chunks_total": len(chunk_rows),
        "chunks_completed": 0,
    }

    for chunk_index, paths in enumerate(chunk_rows, start=1):
        print(
            f"[twiki-primary-rdf] chunk {chunk_index}/{len(chunk_rows)}; files={len(paths)}",
            file=sys.stderr,
            flush=True,
        )
        df = ROOT.RDataFrame("Tree", rdf_files(paths, eos_xrootd_prefix))
        count_proxy = df.Count()
        base_df = df.Filter(base, "base_event_selection")
        base_count_proxy = base_df.Count()
        gamma_count_proxy = base_df.Filter(gamma_topology, "event_gammaN").Count()
        ngamma_count_proxy = base_df.Filter(ngamma_topology, "event_Ngamma").Count()
        low_count_proxy = base_df.Filter(low_trigger, "event_low_trigger").Count()
        high_count_proxy = base_df.Filter(high_trigger, "event_high_trigger").Count()
        high_not_low_count_proxy = base_df.Filter(f"{high_trigger} && !{low_trigger}", "event_high_not_low").Count()

        hist_proxies = []
        for row in bins:
            family = "low" if float(row["pt_low"]) < 5.0 else "high"
            event_filter = topology_expr(names, row["photon_direction_label"])
            event_filter += f" && {trigger_expr(names, family)}"
            selected = base_df.Filter(event_filter, f"event_{row['bin_id']}")
            column = f"mass_selected_{row['bin_id']}"
            selected = selected.Define(
                column,
                (
                    "select_twiki_primary_bin_masses("
                    f"Dmass, Dpt, Dy, {selection_branch}, "
                    f"{float(row['pt_low'])}, {float(row['pt_high'])}, "
                    f"{float(row['y_low'])}, {float(row['y_high'])}, "
                    f"{MASS_LOW}, {MASS_HIGH})"
                ),
            )
            proxy = selected.Histo1D(
                (
                    f"h_chunk{chunk_index}_{row['bin_id']}",
                    f"{row['bin_id']};m(K#pi) [GeV];Candidates",
                    MASS_BINS,
                    MASS_LOW,
                    MASS_HIGH,
                ),
                column,
            )
            hist_proxies.append((row["bin_id"], proxy))

        for bin_id, proxy in hist_proxies:
            histograms[bin_id].Add(proxy.GetValue())
        chunk_events = int(count_proxy.GetValue())
        chunk_base = int(base_count_proxy.GetValue())
        chunk_gamma = int(gamma_count_proxy.GetValue())
        chunk_ngamma = int(ngamma_count_proxy.GetValue())
        chunk_low = int(low_count_proxy.GetValue())
        chunk_high = int(high_count_proxy.GetValue())
        chunk_high_not_low = int(high_not_low_count_proxy.GetValue())
        selected_total = sum(int(hist.Integral()) for hist in histograms.values())
        collection["events_seen"] += chunk_events
        collection["events_passing_base"] += chunk_base
        collection["events_passing_gammaN"] += chunk_gamma
        collection["events_passing_Ngamma"] += chunk_ngamma
        collection["events_passing_low_trigger"] += chunk_low
        collection["events_passing_high_trigger"] += chunk_high
        collection["events_passing_high_not_low"] += chunk_high_not_low
        collection["source_files_opened"] += len(paths)
        collection["chunks_completed"] = chunk_index
        collection["file_status"].append(
            {
                "chunk_index": chunk_index,
                "files": len(paths),
                "status": "opened",
                "events": chunk_events,
                "base_events": chunk_base,
                "gammaN_events": chunk_gamma,
                "Ngamma_events": chunk_ngamma,
                "low_trigger_events": chunk_low,
                "high_trigger_events": chunk_high,
                "high_not_low_events": chunk_high_not_low,
                "selected_candidates_cumulative": selected_total,
            }
        )
        print(
            (
                f"[twiki-primary-rdf] done chunk {chunk_index}/{len(chunk_rows)}; "
                f"events={chunk_events}; base={chunk_base}; selected={selected_total}"
            ),
            file=sys.stderr,
            flush=True,
        )

    selected_total = sum(int(hist.Integral()) for hist in histograms.values())
    collection["candidate_after_d0_selection"] = selected_total
    collection["candidate_after_mass_window"] = selected_total
    return histograms, collection


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--final-stack", type=Path, default=FINAL_STACK)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--max-files", type=int, default=0)
    parser.add_argument("--selection", choices=["nominal", "loose"], default="nominal")
    parser.add_argument("--eos-xrootd-prefix", default="")
    parser.add_argument("--chunk-size", type=int, default=2)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--min-fit-entries", type=int, default=25)
    parser.add_argument("--skip-workspaces", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    start = time.time()
    if args.threads > 0:
        ROOT.EnableImplicitMT(args.threads)
    manifest = args.input_manifest if args.input_manifest.is_absolute() else WORKDIR / args.input_manifest
    final_stack = args.final_stack if args.final_stack.is_absolute() else WORKDIR / args.final_stack
    output_dir = args.output_dir if args.output_dir.is_absolute() else WORKDIR / args.output_dir
    input_paths = read_manifest(manifest)
    if args.max_files > 0:
        input_paths = input_paths[: args.max_files]
    if not input_paths:
        raise ValueError(f"No inputs in {manifest}")
    selection_branch = {
        "nominal": "DpassCutNominal",
        "loose": "DpassCutLoose",
    }[args.selection]
    bins = load_final_bins(final_stack)
    output_dir.mkdir(parents=True, exist_ok=True)
    rdf.rel = package_relative_rel(output_dir)

    histograms, collection = collect_histograms(
        input_paths=input_paths,
        bins=bins,
        selection_branch=selection_branch,
        eos_xrootd_prefix=args.eos_xrootd_prefix,
        chunk_size=args.chunk_size,
    )
    merged_root = output_dir / "raw_yield_merged_mass_histograms.root"
    write_hist_root(
        merged_root,
        histograms,
        {
            "dataset_label": "twiki_primary_full_d0_skim",
            "input_status": "accepted_official_twiki_primary_data_d0_skim",
            "selection": args.selection,
            "selection_branch": selection_branch,
            "input_manifest": str(manifest),
            "input_manifest_sha256": sha256(manifest),
        },
    )

    rows: list[dict[str, Any]] = []
    for row in bins:
        hist = histograms[row["bin_id"]]
        selected_candidates = int(round(hist.Integral()))
        workspace_info: dict[str, Any]
        if args.skip_workspaces:
            workspace_info = {
                "fit_status": "not_run_histograms_only",
                "fit_covariance_quality": "",
                "signal_yield": "",
                "signal_yield_stat_unc": "",
                "swapped_yield": "",
                "background_yield": "",
                "signal_mean_GeV": "",
                "sigma1_MeV": "",
                "sigma2_MeV": "",
                "signal_fraction": "",
                "chi2_ndof": "",
                "workspace_status": "not_run_histograms_only",
                "workspace_path": "",
                "workspace_sha256": "",
                "plot_path": "",
                "selected_candidates": selected_candidates,
            }
        else:
            workspace_info = rdf.create_workspace_from_hist(row, hist, output_dir, args.min_fit_entries)
        rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "selection_branch": selection_branch,
                "source_files_seen": collection["source_files_seen"],
                "events_seen": collection["events_seen"],
                "events_passing_base": collection["events_passing_base"],
                **workspace_info,
                "promotion_status": (
                    "ready_for_raw_yield_review_from_twiki_primary_skim"
                    if not args.skip_workspaces
                    else "histograms_ready_for_raw_yield_workspace_build"
                ),
                "blocking_gap": (
                    "Official Twiki primary D0 skim histograms were filled directly. "
                    "Promotion still requires reviewing fit quality/systematics before replacing "
                    "the current strict raw-yield inputs."
                ),
            }
        )

    summary_csv = output_dir / "raw_yield_roofit_workspace_summary.csv"
    summary_json = output_dir / "raw_yield_roofit_workspace_summary.json"
    write_csv(summary_csv, rows, SUMMARY_COLUMNS)
    payload = {
        "status": (
            "twiki_primary_raw_yield_histograms_and_workspaces_complete"
            if not args.skip_workspaces
            else "twiki_primary_raw_yield_histograms_complete"
        ),
        "dataset_label": "twiki_primary_full_d0_skim",
        "input_status": "accepted_official_twiki_primary_data_d0_skim",
        "selection": args.selection,
        "selection_branch": selection_branch,
        "final_bins": len(bins),
        "workspaces_created": sum(1 for row in rows if row["workspace_status"] == "roofit_workspace_created"),
        "fits_converged": sum(1 for row in rows if row["fit_status"] == "converged"),
        "fits_sparse_sideband_counting": sum(
            1 for row in rows if str(row["fit_status"]).startswith("sparse_sideband_counting")
        ),
        "bins_with_selected_candidates": sum(1 for row in rows if int(row["selected_candidates"]) > 0),
        "bins_with_zero_candidates": sum(1 for row in rows if int(row["selected_candidates"]) == 0),
        "total_selected_candidates": sum(int(row["selected_candidates"]) for row in rows),
        "elapsed_seconds": round(time.time() - start, 3),
        "outputs": {
            "summary_csv": package_relative_rel(output_dir)(summary_csv),
            "summary_csv_sha256": sha256(summary_csv),
            "summary_json": package_relative_rel(output_dir)(summary_json),
            "merged_histogram_root": package_relative_rel(output_dir)(merged_root),
            "merged_histogram_root_sha256": sha256(merged_root),
            "workspace_dir": "workspaces",
            "plot_dir": "plots",
        },
        "inputs": {
            "input_manifest": str(manifest),
            "input_manifest_sha256": sha256(manifest),
            "final_stack": str(final_stack),
            "final_stack_sha256": sha256(final_stack),
            "root_files": input_paths,
        },
        "collection_summary": collection,
    }
    write_json(summary_json, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
