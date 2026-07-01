#!/usr/bin/env python3
"""Build final-bin RooFit raw-yield workspaces with ROOT RDataFrame.

This is the fast collector for the Vanderbilt data-canonical manifest.  It uses
the frozen derived branches in the canonical skim (`DanalysisBin`,
`DmassWindow1p70To2p00`, and `DpassCut*Derived`) to fill one mass histogram per
final correction-stack bin, then writes the same RooWorkspace-style package as
the slower PyROOT event-loop script.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)
ROOT.RooMsgService.instance().setGlobalKillBelow(ROOT.RooFit.WARNING)

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_d0_roofit_raw_yield_workspaces import (  # noqa: E402
    D0_MASS,
    DEFAULT_OUT_DIR,
    FINAL_STACK,
    HIGH_PT_HLT,
    HF_MINUS_GAP_GEV,
    HF_PLUS_GAP_GEV,
    LOW_PT_HLT,
    MASS_BINS,
    MASS_HIGH,
    MASS_LOW,
    SUMMARY_COLUMNS,
    WORKDIR,
    ZDC_MINUS_XN_GEV,
    ZDC_PLUS_XN_GEV,
    load_final_bins,
    make_arg_list,
    rel,
    resolve_inputs,
    root_open_path,
    draw_sparse_counting_plot,
    sparse_sideband_counting,
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def branch_names(root_path: str) -> set[str]:
    root_file = ROOT.TFile.Open(root_path)
    if not root_file or root_file.IsZombie():
        raise OSError(f"failed to open schema probe file {root_path}")
    tree = root_file.Get("Tree")
    if not tree:
        root_file.Close()
        raise OSError(f"schema probe file has no Tree: {root_path}")
    branches = tree.GetListOfBranches()
    names = {branches.At(index).GetName() for index in range(branches.GetEntries())}
    root_file.Close()
    return names


def rdf_files(paths: list[str], eos_xrootd_prefix: str) -> Any:
    out = ROOT.std.vector("string")()
    for path in paths:
        out.push_back(root_open_path(path, eos_xrootd_prefix))
    return out


def chunks(items: list[str], size: int) -> list[list[str]]:
    return [items[index : index + size] for index in range(0, len(items), size)]


def final_bin_analysis_index(row: dict[str, Any]) -> int:
    pt_low = float(row["pt_low"])
    pt_high = float(row["pt_high"])
    y_low = float(row["y_low"])
    y_high = float(row["y_high"])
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


def declare_selector() -> None:
    ROOT.gInterpreter.Declare(
        r"""
        #include <ROOT/RVec.hxx>
        #include <vector>
        ROOT::VecOps::RVec<float> select_final_bin_masses(
            const ROOT::VecOps::RVec<float>& mass,
            const ROOT::VecOps::RVec<float>& y,
            const ROOT::VecOps::RVec<int>& analysis_bin,
            const ROOT::VecOps::RVec<int>& mass_window,
            const ROOT::VecOps::RVec<int>& pass_cut,
            const int expected_bin,
            const double y_low,
            const double y_high
        ) {
            ROOT::VecOps::RVec<float> out;
            const std::size_t n = mass.size();
            out.reserve(n);
            for (std::size_t i = 0; i < n; ++i) {
                if (i >= y.size() || i >= analysis_bin.size() || i >= mass_window.size() || i >= pass_cut.size()) {
                    break;
                }
                if (!pass_cut[i] || !mass_window[i]) {
                    continue;
                }
                if (analysis_bin[i] != expected_bin) {
                    continue;
                }
                const float yi = y[i];
                if (yi < y_low || yi >= y_high) {
                    continue;
                }
                out.emplace_back(mass[i]);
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


def collect_histograms(
    *,
    input_paths: list[str],
    bins: list[dict[str, Any]],
    selection_branch: str,
    eos_xrootd_prefix: str,
    chunk_size: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    first_open_path = root_open_path(input_paths[0], eos_xrootd_prefix)
    names = branch_names(first_open_path)
    required = {
        "Dmass",
        "Dy",
        "DanalysisBin",
        "DmassWindow1p70To2p00",
        selection_branch,
        "hiZDCplus",
        "hiZDCminus",
        "hiHFEPlus_pf",
        "hiHFEMinus_pf",
        "pprimaryVertexFilter",
        "pclusterCompatibilityFilter",
    }
    missing = sorted(required - names)
    if missing:
        raise ValueError(f"schema probe is missing required branches: {missing}")

    declare_selector()
    histograms = empty_histograms(bins)
    chunk_rows = chunks(input_paths, chunk_size)
    collection = {
        "source_files_seen": len(input_paths),
        "source_files_opened": 0,
        "events_seen": 0,
        "events_passing_base": 0,
        "candidate_after_d0_selection": 0,
        "candidate_after_mass_window": 0,
        "selection_branches": {selection_branch: len(input_paths)},
        "missing_required_branches": {},
        "file_status": [],
        "chunk_size": chunk_size,
        "chunks_total": len(chunk_rows),
        "chunks_completed": 0,
        "collection_engine": "ROOT.RDataFrame",
    }

    base = base_expr(names)
    count_total = 0
    count_base = 0
    for chunk_index, paths in enumerate(chunk_rows, start=1):
        print(
            (
                f"[raw-yield-rdf] chunk {chunk_index}/{len(chunk_rows)}; "
                f"files={len(paths)}; opened_so_far={collection['source_files_opened']}"
            ),
            file=sys.stderr,
            flush=True,
        )
        df = ROOT.RDataFrame("Tree", rdf_files(paths, eos_xrootd_prefix))
        count_proxy = df.Count()
        base_df = df.Filter(base, "base_event_selection")
        base_count_proxy = base_df.Count()
        hist_proxies = []
        for row in bins:
            analysis_index = final_bin_analysis_index(row)
            if analysis_index < 0:
                raise ValueError(f"no DanalysisBin mapping for {row['bin_id']}")
            family = "low" if float(row["pt_low"]) < 5.0 else "high"
            event_filter = f"{topology_expr(row)} && {trigger_expr(names, family)}"
            selected = base_df.Filter(event_filter, f"event_{row['bin_id']}")
            column = f"mass_selected_{row['bin_id']}"
            selected = selected.Define(
                column,
                (
                    "select_final_bin_masses("
                    f"Dmass, Dy, DanalysisBin, DmassWindow1p70To2p00, {selection_branch}, "
                    f"{analysis_index}, {float(row['y_low'])}, {float(row['y_high'])})"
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
        count_total += chunk_events
        count_base += chunk_base
        collection["source_files_opened"] += len(paths)
        collection["chunks_completed"] = chunk_index
        collection["file_status"].append(
            {
                "chunk_index": chunk_index,
                "files": len(paths),
                "status": "opened",
                "events": chunk_events,
                "base_events": chunk_base,
            }
        )
        print(
            (
                f"[raw-yield-rdf] done chunk {chunk_index}/{len(chunk_rows)}; "
                f"events={chunk_events}; base={chunk_base}; "
                f"selected_candidates={sum(int(hist.Integral()) for hist in histograms.values())}"
            ),
            file=sys.stderr,
            flush=True,
        )

    collection["events_seen"] = count_total
    collection["events_passing_base"] = count_base
    selected_total = sum(int(hist.Integral()) for hist in histograms.values())
    collection["candidate_after_d0_selection"] = selected_total
    collection["candidate_after_mass_window"] = selected_total
    return histograms, collection


def create_workspace_from_hist(
    row: dict[str, Any],
    source_hist: Any,
    out_dir: Path,
    min_fit_entries: int,
) -> dict[str, Any]:
    bin_id = str(row["bin_id"])
    workspace_dir = out_dir / "workspaces"
    plot_dir = out_dir / "plots"
    workspace_dir.mkdir(parents=True, exist_ok=True)
    plot_dir.mkdir(parents=True, exist_ok=True)

    workspace_path = workspace_dir / f"{bin_id}.roo_workspace.root"
    plot_path: Path | None = plot_dir / f"{bin_id}.mass_fit.png"
    hist = source_hist.Clone(f"h_mass_{bin_id}")
    hist.SetDirectory(0)
    hist.SetTitle(f"{bin_id};m(K#pi) [GeV];Candidates")
    entries = int(round(hist.Integral()))

    mass = ROOT.RooRealVar("mass", "m_{K#pi}", MASS_LOW, MASS_HIGH, "GeV")
    data = ROOT.RooDataHist("data_obs", "Selected candidates", make_arg_list(mass), hist)

    mean = ROOT.RooRealVar("mean", "shared signal mean", D0_MASS, 1.84, 1.89)
    sigma1 = ROOT.RooRealVar("sigma1", "narrow Gaussian width", 0.010, 0.003, 0.035)
    sigma2 = ROOT.RooRealVar("sigma2", "wide Gaussian width", 0.025, 0.006, 0.080)
    frac1 = ROOT.RooRealVar("frac1", "narrow Gaussian fraction", 0.70, 0.05, 0.95)
    sig1 = ROOT.RooGaussian("signal_gaus1", "signal Gaussian 1", mass, mean, sigma1)
    sig2 = ROOT.RooGaussian("signal_gaus2", "signal Gaussian 2", mass, mean, sigma2)
    signal = ROOT.RooAddPdf("signal", "double Gaussian signal", make_arg_list(sig1, sig2), make_arg_list(frac1))

    swap_mean = ROOT.RooRealVar("swap_mean", "swapped-component mean", D0_MASS, 1.78, 1.94)
    swap_sigma = ROOT.RooRealVar("swap_sigma", "swapped-component width", 0.030, 0.008, 0.120)
    swapped = ROOT.RooGaussian("swapped", "swapped single Gaussian", mass, swap_mean, swap_sigma)

    tau = ROOT.RooRealVar("tau", "exponential background slope", -3.0, -50.0, 50.0)
    background = ROOT.RooExponential("background", "combinatorial background", mass, tau)

    total = max(float(entries), 1.0)
    max_yield = max(3.0 * total, 30.0)
    n_signal = ROOT.RooRealVar("n_signal", "signal yield", max(0.25 * total, 1.0), 0.0, max_yield)
    n_swapped = ROOT.RooRealVar("n_swapped", "swapped yield", max(0.04 * total, 0.1), 0.0, max_yield)
    n_background = ROOT.RooRealVar("n_background", "background yield", max(0.70 * total, 1.0), 0.0, max_yield)
    model = ROOT.RooAddPdf(
        "model",
        "signal plus swapped plus exponential background",
        make_arg_list(signal, swapped, background),
        make_arg_list(n_signal, n_swapped, n_background),
    )

    fit_result = None
    fit_status = "skipped_low_entries"
    cov_quality: int | str = ""
    chi2_ndof: float | str = ""
    counting: dict[str, float] | None = None
    if entries >= min_fit_entries:
        fit_result = model.fitTo(
            data,
            ROOT.RooFit.Save(True),
            ROOT.RooFit.Extended(True),
            ROOT.RooFit.PrintLevel(-1),
            ROOT.RooFit.Warnings(False),
        )
        if int(fit_result.status()) != 0:
            # A second, more conservative Minuit2 pass resolves occasional
            # status-only failures in populated bins without changing the
            # sparse-bin sideband policy.
            fallback_result = model.fitTo(
                data,
                ROOT.RooFit.Save(True),
                ROOT.RooFit.Extended(True),
                ROOT.RooFit.PrintLevel(-1),
                ROOT.RooFit.Warnings(False),
                ROOT.RooFit.Minimizer("Minuit2"),
                ROOT.RooFit.Strategy(2),
            )
            if int(fallback_result.status()) == 0 or int(fallback_result.covQual()) > int(fit_result.covQual()):
                fit_result = fallback_result
        fit_status = "converged" if int(fit_result.status()) == 0 else f"fit_status_{int(fit_result.status())}"
        cov_quality = int(fit_result.covQual())
        frame = mass.frame(ROOT.RooFit.Title(bin_id))
        data.plotOn(frame, ROOT.RooFit.Name("data_obs_plot"))
        model.plotOn(frame, ROOT.RooFit.Name("model_curve"))
        n_float = int(fit_result.floatParsFinal().getSize())
        try:
            chi2_ndof = float(frame.chiSquare("model_curve", "data_obs_plot", n_float))
        except Exception:
            chi2_ndof = ""
        model.plotOn(
            frame,
            ROOT.RooFit.Components("background"),
            ROOT.RooFit.LineStyle(ROOT.kDashed),
            ROOT.RooFit.LineColor(ROOT.kGreen + 2),
        )
        model.plotOn(
            frame,
            ROOT.RooFit.Components("swapped"),
            ROOT.RooFit.LineStyle(ROOT.kDotted),
            ROOT.RooFit.LineColor(ROOT.kOrange + 7),
        )
        canvas = ROOT.TCanvas(f"c_{bin_id}", f"c_{bin_id}", 900, 700)
        frame.Draw()
        canvas.SaveAs(str(plot_path))
    else:
        counting = sparse_sideband_counting(hist)
        fit_status = (
            "sparse_sideband_counting_zero_candidate"
            if entries == 0
            else "sparse_sideband_counting"
        )
        n_signal.setVal(counting["raw_yield"])
        n_signal.setError(counting["raw_yield_stat_unc"])
        n_swapped.setVal(0.0)
        n_background.setVal(counting["sideband_background_yield"])
        draw_sparse_counting_plot(hist, bin_id, plot_path, counting)

    ws = ROOT.RooWorkspace("raw_yield_workspace", f"raw-yield workspace {bin_id}")
    importer = getattr(ws, "import")
    importer(data)
    importer(model)
    if fit_result is not None:
        importer(fit_result, "fit_result")

    root_file = ROOT.TFile(str(workspace_path), "RECREATE")
    ws.Write()
    hist.Write("mass_hist")
    ROOT.TNamed("bin_id", bin_id).Write("bin_id")
    if counting is not None:
        ROOT.TNamed("sparse_sideband_counting_json", json.dumps(counting, sort_keys=True)).Write(
            "sparse_sideband_counting_json"
        )
    ROOT.TNamed("promotion_status", "not_promoted_missing_final_swapped_template_validation").Write(
        "promotion_status"
    )
    root_file.Close()

    return {
        "fit_status": fit_status,
        "fit_covariance_quality": cov_quality,
        "signal_yield": n_signal.getVal() if fit_result is not None or counting is not None else "",
        "signal_yield_stat_unc": n_signal.getError() if fit_result is not None or counting is not None else "",
        "swapped_yield": n_swapped.getVal() if fit_result is not None or counting is not None else "",
        "background_yield": n_background.getVal() if fit_result is not None or counting is not None else "",
        "signal_mean_GeV": mean.getVal() if fit_result is not None else "",
        "sigma1_MeV": 1000.0 * sigma1.getVal() if fit_result is not None else "",
        "sigma2_MeV": 1000.0 * sigma2.getVal() if fit_result is not None else "",
        "signal_fraction": frac1.getVal() if fit_result is not None else "",
        "chi2_ndof": chi2_ndof,
        "workspace_status": "roofit_workspace_created",
        "workspace_path": rel(workspace_path),
        "workspace_sha256": sha256(workspace_path),
        "plot_path": rel(plot_path) if plot_path is not None else "",
        "selected_candidates": entries,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", default=[], help="Input ROOT file. May be repeated.")
    parser.add_argument("--input-manifest", type=Path, help="Text file with one input ROOT path per line.")
    parser.add_argument("--input-glob", action="append", default=[], help="Local glob for input ROOT files.")
    parser.add_argument("--max-files", type=int, default=0, help="Limit number of input files after expansion.")
    parser.add_argument("--selection", choices=["recommended", "contract"], default="recommended")
    parser.add_argument("--final-stack", type=Path, default=FINAL_STACK)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--dataset-label", default="vanderbilt_data_canonical_roofit_attempt")
    parser.add_argument("--input-status", default="pilot_or_candidate_not_promoted")
    parser.add_argument("--min-fit-entries", type=int, default=25)
    parser.add_argument("--eos-xrootd-prefix", default="")
    parser.add_argument("--chunk-size", type=int, default=100)
    parser.add_argument("--threads", type=int, default=0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.threads > 0:
        ROOT.EnableImplicitMT(args.threads)
    bins = load_final_bins(args.final_stack)
    input_paths = resolve_inputs(args)
    selection_branch = {
        "recommended": "DpassCutRecommendedDerived",
        "contract": "DpassCutContractDerived",
    }[args.selection]
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    histograms, collection = collect_histograms(
        input_paths=input_paths,
        bins=bins,
        selection_branch=selection_branch,
        eos_xrootd_prefix=args.eos_xrootd_prefix,
        chunk_size=args.chunk_size,
    )

    rows: list[dict[str, Any]] = []
    for row in bins:
        workspace_info = create_workspace_from_hist(
            row,
            histograms[row["bin_id"]],
            out_dir,
            args.min_fit_entries,
        )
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
                "promotion_status": "not_promoted_missing_final_swapped_template_validation",
                "blocking_gap": (
                    "RooFit workspace exists, but final promotion still needs accepted final "
                    "MC swapped-component constraints/templates, pull/toy validation, and "
                    "systematic refits."
                ),
            }
        )

    summary_csv = out_dir / "raw_yield_roofit_workspace_summary.csv"
    summary_json = out_dir / "raw_yield_roofit_workspace_summary.json"
    write_csv(summary_csv, rows)
    payload = {
        "status": "roofit_workspace_attempt_complete_not_promoted",
        "dataset_label": args.dataset_label,
        "input_status": args.input_status,
        "selection": args.selection,
        "final_bins": len(bins),
        "workspaces_created": sum(1 for row in rows if row["workspace_status"] == "roofit_workspace_created"),
        "fits_converged": sum(1 for row in rows if row["fit_status"] == "converged"),
        "fits_skipped_low_entries": sum(1 for row in rows if row["fit_status"] == "skipped_low_entries"),
        "fits_sparse_sideband_counting": sum(
            1 for row in rows if str(row["fit_status"]).startswith("sparse_sideband_counting")
        ),
        "bins_with_selected_candidates": sum(1 for row in rows if int(row["selected_candidates"]) > 0),
        "total_selected_candidates": sum(int(row["selected_candidates"]) for row in rows),
        "promotion_status": "not_promoted_missing_final_swapped_template_validation",
        "why_not_promoted": [
            "This run does not supply accepted final MC swapped-component constraints/templates.",
            "This run does not include pull/toy validation or systematic refit envelopes.",
            "The strict final correction template should only receive raw-yield values after the above gates pass.",
        ],
        "outputs": {
            "summary_csv": rel(summary_csv),
            "summary_csv_sha256": sha256(summary_csv),
            "summary_json": rel(summary_json),
            "workspace_dir": rel(out_dir / "workspaces"),
            "plot_dir": rel(out_dir / "plots"),
        },
        "inputs": {
            "final_stack": rel(args.final_stack),
            "final_stack_sha256": sha256(args.final_stack),
            "root_files": input_paths,
        },
        "collection_summary": collection,
    }
    write_json(summary_json, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
