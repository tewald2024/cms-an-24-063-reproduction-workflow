#!/usr/bin/env python3
"""Build RooFit raw-yield workspaces for the 18 final D0 analysis bins.

The script reads event-preserving D0 candidate skims with a `Tree` containing
vector D0 branches, applies the final correction-stack binning, and writes one
RooWorkspace per bin.  It is production-oriented plumbing, but it deliberately
does not promote numbers into the final cross-section template by itself:
promotion still requires final canonical inputs, accepted MC swapped templates,
pull/toy validation, and systematic refits.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import ROOT


ROOT.gROOT.SetBatch(True)
ROOT.RooMsgService.instance().setGlobalKillBelow(ROOT.RooFit.WARNING)


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
FINAL_STACK = NOTE_DIR / "final_correction_stack_scaffold.csv"
DEFAULT_OUT_DIR = NOTE_DIR / "raw_yield_roofit_workspace_attempt"

PILOT_INPUTS = [
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-20_output_pilot"
    / "outputs"
    / "HIForward0_HiForest_2023PbPbUPC_Jan24Reco_1.derived_output_pilot.root",
    WORKDIR
    / "master_agent"
    / "forest_to_skim_run_2026-06-20_output_pilot_file1"
    / "outputs"
    / "HIForward0_HiForest_2023PbPbUPC_Jan24Reco_2.derived_output_pilot.root",
]

MASS_LOW = 1.70
MASS_HIGH = 2.00
MASS_BINS = 60
D0_MASS = 1.86484
SPARSE_SIGNAL_HALF_WIDTH = 0.025
SPARSE_SIDEBAND_GAP = 0.015
SPARSE_ZERO_CANDIDATE_STAT_UNC = 1.147874464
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

SUMMARY_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "selection_branch",
    "source_files_seen",
    "events_seen",
    "events_passing_base",
    "selected_candidates",
    "fit_status",
    "fit_covariance_quality",
    "signal_yield",
    "signal_yield_stat_unc",
    "swapped_yield",
    "background_yield",
    "signal_mean_GeV",
    "sigma1_MeV",
    "sigma2_MeV",
    "signal_fraction",
    "chi2_ndof",
    "workspace_status",
    "workspace_path",
    "workspace_sha256",
    "plot_path",
    "promotion_status",
    "blocking_gap",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def branch_names(tree: Any) -> set[str]:
    branches = tree.GetListOfBranches()
    return {branches.At(index).GetName() for index in range(branches.GetEntries())}


def as_float(value: Any, default: float = math.nan) -> float:
    try:
        out = float(value)
    except Exception:
        try:
            out = float(value.item())
        except Exception:
            return default
    return out if math.isfinite(out) else default


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        try:
            return int(value.item())
        except Exception:
            try:
                return ord(value)
            except Exception:
                return default


def scalar_float(tree: Any, names: set[str], candidates: list[str], default: float = math.nan) -> float:
    for name in candidates:
        if name in names:
            return as_float(getattr(tree, name), default)
    return default


def scalar_int(tree: Any, names: set[str], candidates: list[str], default: int = 0) -> int:
    for name in candidates:
        if name in names:
            return as_int(getattr(tree, name), default)
    return default


def scalar_bool(tree: Any, names: set[str], candidates: list[str]) -> bool | None:
    for name in candidates:
        if name in names:
            return bool(scalar_int(tree, names, [name], 0))
    return None


def vector_size(vector: Any) -> int:
    try:
        return int(vector.size())
    except Exception:
        return len(vector)


def vector_float(vector: Any, index: int, default: float = math.nan) -> float:
    try:
        return as_float(vector[index], default)
    except Exception:
        return default


def vector_bool(vector: Any, index: int) -> bool:
    try:
        return bool(as_int(vector[index], 0))
    except Exception:
        return False


def bin_pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}"


def bin_y_range(row: dict[str, str]) -> str:
    return f"[{float(row['y_min']):g},{float(row['y_max']):g}]"


def load_final_bins(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in read_csv(path):
        enriched = dict(row)
        enriched["pt_low"] = float(row["pt_min_GeV"])
        enriched["pt_high"] = float(row["pt_max_GeV"])
        enriched["y_low"] = float(row["y_min"])
        enriched["y_high"] = float(row["y_max"])
        enriched["pt_range_GeV"] = bin_pt_range(row)
        enriched["y_range"] = bin_y_range(row)
        out.append(enriched)
    if len(out) != 18:
        raise ValueError(f"Expected 18 final bins in {rel(path)}, found {len(out)}")
    return out


def choose_selection_branch(names: set[str], requested: str) -> str | None:
    preferred = {
        "recommended": ["DpassCutRecommendedDerived", "DpassCutNominal"],
        "contract": ["DpassCutContractDerived", "DpassCutNominal"],
        "nominal": ["DpassCutNominal", "DpassCutContractDerived"],
    }[requested]
    for name in preferred:
        if name in names:
            return name
    return None


def base_event_pass(tree: Any, names: set[str]) -> bool:
    primary = scalar_bool(tree, names, ["pprimaryVertexFilter", "selectedVtxFilter"])
    if primary is not None and not primary:
        return False
    cluster = scalar_bool(tree, names, ["pclusterCompatibilityFilter", "ClusterCompatibilityFilter"])
    if cluster is not None and not cluster:
        return False
    csc = scalar_int(tree, names, ["cscTightHalo2015Filter"], -1)
    if csc >= 0 and csc != 1:
        return False
    n_vtx = scalar_int(tree, names, ["nVtx"], -1)
    if n_vtx >= 0 and n_vtx > 3:
        return False
    return True


def trigger_passes(tree: Any, names: set[str]) -> dict[str, bool]:
    low_present = [name for name in LOW_PT_HLT if name in names]
    high_present = [name for name in HIGH_PT_HLT if name in names]
    if low_present:
        low = any(bool(scalar_int(tree, names, [name], 0)) for name in low_present)
    else:
        low = bool(
            scalar_int(
                tree,
                names,
                ["isL1ZDCOr", "L1_ZDC1n_OR_BptxAND"],
                0,
            )
        )
    if high_present:
        high = any(bool(scalar_int(tree, names, [name], 0)) for name in high_present)
    else:
        high = bool(
            scalar_int(
                tree,
                names,
                [
                    "isL1ZDCXORJet8",
                    "L1_ZDC1n_XOR_MinimumBiasHF1_AND_BptxAND",
                    "L1_ZDC1n_AsymXOR_MinimumBiasHF1_AND_BptxAND",
                ],
                0,
            )
        )
    return {"low": low, "high": high}


def topology_passes(tree: Any, names: set[str]) -> dict[str, bool]:
    gamma_zdc = scalar_bool(tree, names, ["ZDCgammaN"])
    gamma_gap = scalar_bool(tree, names, ["gapgammaN"])
    ngamma_zdc = scalar_bool(tree, names, ["ZDCNgamma"])
    ngamma_gap = scalar_bool(tree, names, ["gapNgamma"])

    out = {"gammaN": False, "Ngamma": False}
    if gamma_zdc is not None and gamma_gap is not None:
        out["gammaN"] = bool(gamma_zdc and gamma_gap)
    if ngamma_zdc is not None and ngamma_gap is not None:
        out["Ngamma"] = bool(ngamma_zdc and ngamma_gap)
    if out["gammaN"] or out["Ngamma"]:
        return out

    zdc_plus = scalar_float(tree, names, ["hiZDCplus", "ZDCsumPlus"])
    zdc_minus = scalar_float(tree, names, ["hiZDCminus", "ZDCsumMinus"])
    hf_plus = scalar_float(tree, names, ["hiHFEPlus_pf", "HFEMaxPlus", "hiHFPlus_pfle1"])
    hf_minus = scalar_float(tree, names, ["hiHFEMinus_pf", "HFEMaxMinus", "hiHFMinus_pfle1"])
    if all(math.isfinite(value) for value in [zdc_plus, zdc_minus, hf_plus, hf_minus]):
        out["gammaN"] = (
            zdc_plus >= ZDC_PLUS_XN_GEV
            and zdc_minus < ZDC_MINUS_XN_GEV
            and hf_plus < HF_PLUS_GAP_GEV
        )
        out["Ngamma"] = (
            zdc_minus >= ZDC_MINUS_XN_GEV
            and zdc_plus < ZDC_PLUS_XN_GEV
            and hf_minus < HF_MINUS_GAP_GEV
        )
    return out


def candidate_matches(row: dict[str, Any], mass: float, pt: float, rapidity: float) -> bool:
    return (
        MASS_LOW <= mass <= MASS_HIGH
        and row["pt_low"] <= pt < row["pt_high"]
        and row["y_low"] <= rapidity < row["y_high"]
    )


def resolve_inputs(args: argparse.Namespace) -> list[str]:
    paths: list[str] = []
    for item in args.input:
        paths.append(item)
    if args.input_manifest:
        with args.input_manifest.open() as handle:
            for line in handle:
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    paths.append(stripped)
    for pattern in args.input_glob:
        paths.extend(str(path) for path in sorted(Path().glob(pattern)))
    if not paths:
        paths = [str(path) for path in PILOT_INPUTS if path.exists()]
    if args.max_files > 0:
        paths = paths[: args.max_files]
    if not paths:
        raise ValueError("No input ROOT files were supplied and the default pilot files were not found")
    return paths


def root_open_path(path: str, eos_xrootd_prefix: str) -> str:
    if eos_xrootd_prefix and path.startswith("/eos/"):
        return f"{eos_xrootd_prefix.rstrip('/')}/{path}"
    return path


def collect_masses(
    input_paths: list[str],
    bins: list[dict[str, Any]],
    selection: str,
    max_events: int,
    eos_xrootd_prefix: str,
    progress_every_files: int,
) -> tuple[dict[str, list[float]], dict[str, Any]]:
    masses: dict[str, list[float]] = {row["bin_id"]: [] for row in bins}
    by_photon = defaultdict(list)
    for row in bins:
        by_photon[row["photon_direction_label"]].append(row)

    summary: dict[str, Any] = {
        "source_files_seen": 0,
        "source_files_opened": 0,
        "events_seen": 0,
        "events_passing_base": 0,
        "events_passing_gammaN": 0,
        "events_passing_Ngamma": 0,
        "candidate_vectors_seen": 0,
        "candidate_after_d0_selection": 0,
        "candidate_after_mass_window": 0,
        "selection_branches": {},
        "missing_required_branches": {},
        "file_status": [],
    }

    required = ["Dmass", "Dpt", "Dy"]
    for file_index, path in enumerate(input_paths, start=1):
        summary["source_files_seen"] += 1
        open_path = root_open_path(path, eos_xrootd_prefix)
        status = {
            "path": path,
            "open_path": open_path if open_path != path else "",
            "status": "started",
            "entries": 0,
            "selection_branch": "",
        }
        if progress_every_files > 0 and (
            file_index == 1 or file_index % progress_every_files == 0 or file_index == len(input_paths)
        ):
            print(
                (
                    f"[raw-yield-roofit] opening file {file_index}/{len(input_paths)}; "
                    f"opened={summary['source_files_opened']} events={summary['events_seen']} "
                    f"selected_candidates={sum(len(values) for values in masses.values())}"
                ),
                file=sys.stderr,
                flush=True,
            )
        root_file = ROOT.TFile.Open(open_path)
        if not root_file or root_file.IsZombie():
            status["status"] = "open_failed"
            summary["file_status"].append(status)
            continue
        tree = root_file.Get("Tree")
        if not tree:
            status["status"] = "missing_tree"
            summary["file_status"].append(status)
            root_file.Close()
            continue
        names = branch_names(tree)
        missing = [name for name in required if name not in names]
        selection_branch = choose_selection_branch(names, selection)
        if selection_branch is None:
            missing.append(f"DpassCut{selection}")
        if missing:
            status["status"] = "missing_required_branches"
            status["missing"] = missing
            summary["missing_required_branches"][path] = missing
            summary["file_status"].append(status)
            root_file.Close()
            continue

        status["status"] = "opened"
        status["entries"] = int(tree.GetEntries())
        status["selection_branch"] = selection_branch
        summary["selection_branches"][selection_branch] = summary["selection_branches"].get(selection_branch, 0) + 1
        summary["source_files_opened"] += 1
        entries = int(tree.GetEntries())
        if max_events > 0:
            entries = min(entries, max_events)
        for entry in range(entries):
            tree.GetEntry(entry)
            summary["events_seen"] += 1
            if not base_event_pass(tree, names):
                continue
            summary["events_passing_base"] += 1
            topo = topology_passes(tree, names)
            trigger = trigger_passes(tree, names)
            gamma_event = topo["gammaN"]
            ngamma_event = topo["Ngamma"]
            if gamma_event:
                summary["events_passing_gammaN"] += 1
            if ngamma_event:
                summary["events_passing_Ngamma"] += 1
            if not gamma_event and not ngamma_event:
                continue
            dmass = getattr(tree, "Dmass")
            dpt = getattr(tree, "Dpt")
            dy = getattr(tree, "Dy")
            dpass = getattr(tree, selection_branch)
            size = vector_size(dmass)
            summary["candidate_vectors_seen"] += size
            for index in range(size):
                if not vector_bool(dpass, index):
                    continue
                summary["candidate_after_d0_selection"] += 1
                mass = vector_float(dmass, index)
                if not (MASS_LOW <= mass <= MASS_HIGH):
                    continue
                summary["candidate_after_mass_window"] += 1
                pt = vector_float(dpt, index)
                rapidity = vector_float(dy, index)
                if not all(math.isfinite(value) for value in [pt, rapidity]):
                    continue
                trigger_family = "low" if pt < 5.0 else "high"
                if gamma_event and trigger[trigger_family]:
                    for row in by_photon["gammaN"]:
                        if candidate_matches(row, mass, pt, rapidity):
                            masses[row["bin_id"]].append(mass)
                if ngamma_event and trigger[trigger_family]:
                    for row in by_photon["Ngamma"]:
                        if candidate_matches(row, mass, pt, rapidity):
                            masses[row["bin_id"]].append(mass)
        summary["file_status"].append(status)
        root_file.Close()
    return masses, summary


def make_arg_list(*items: Any) -> Any:
    out = ROOT.RooArgList()
    for item in items:
        out.add(item)
    return out


def sparse_sideband_counting(hist: Any) -> dict[str, float]:
    signal_low = D0_MASS - SPARSE_SIGNAL_HALF_WIDTH
    signal_high = D0_MASS + SPARSE_SIGNAL_HALF_WIDTH
    sideband_inner_low = signal_low - SPARSE_SIDEBAND_GAP
    sideband_inner_high = signal_high + SPARSE_SIDEBAND_GAP
    signal_count = 0.0
    sideband_count = 0.0
    for index in range(1, hist.GetNbinsX() + 1):
        center = float(hist.GetXaxis().GetBinCenter(index))
        content = float(hist.GetBinContent(index))
        if signal_low <= center < signal_high:
            signal_count += content
        elif MASS_LOW <= center < sideband_inner_low or sideband_inner_high <= center <= MASS_HIGH:
            sideband_count += content

    signal_width = signal_high - signal_low
    sideband_width = max((sideband_inner_low - MASS_LOW) + (MASS_HIGH - sideband_inner_high), 1.0e-12)
    sideband_scale = signal_width / sideband_width
    background_yield = sideband_scale * sideband_count
    raw_yield = max(signal_count - background_yield, 0.0)
    stat_unc = math.sqrt(signal_count + sideband_scale * sideband_scale * sideband_count)
    if signal_count == 0.0 and sideband_count == 0.0:
        stat_unc = SPARSE_ZERO_CANDIDATE_STAT_UNC
    return {
        "raw_yield": raw_yield,
        "raw_yield_stat_unc": stat_unc,
        "signal_window_count": signal_count,
        "sideband_count": sideband_count,
        "sideband_scale": sideband_scale,
        "sideband_background_yield": background_yield,
        "signal_low": signal_low,
        "signal_high": signal_high,
        "sideband_inner_low": sideband_inner_low,
        "sideband_inner_high": sideband_inner_high,
    }


def draw_sparse_counting_plot(hist: Any, bin_id: str, plot_path: Path, counting: dict[str, float]) -> None:
    canvas = ROOT.TCanvas(f"c_sparse_{bin_id}", f"c_sparse_{bin_id}", 900, 700)
    hist.SetLineColor(ROOT.kBlack)
    hist.SetMarkerStyle(20)
    hist.Draw("E")
    maximum = max(float(hist.GetMaximum()), 1.0)
    lines = []
    for x_value, color, style in [
        (counting["signal_low"], ROOT.kBlue + 1, 1),
        (counting["signal_high"], ROOT.kBlue + 1, 1),
        (counting["sideband_inner_low"], ROOT.kGray + 2, 2),
        (counting["sideband_inner_high"], ROOT.kGray + 2, 2),
    ]:
        line = ROOT.TLine(float(x_value), 0.0, float(x_value), 1.15 * maximum)
        line.SetLineColor(color)
        line.SetLineStyle(style)
        line.SetLineWidth(2)
        line.Draw("SAME")
        lines.append(line)
    label = ROOT.TLatex()
    label.SetNDC(True)
    label.SetTextFont(42)
    label.SetTextSize(0.033)
    label.DrawLatex(
        0.14,
        0.84,
        (
            f"sparse sideband count: N_{{raw}}={counting['raw_yield']:.2f} "
            f"#pm {counting['raw_yield_stat_unc']:.2f}"
        ),
    )
    label.DrawLatex(
        0.14,
        0.79,
        (
            f"N_{{sig win}}={counting['signal_window_count']:.0f}, "
            f"N_{{side}}={counting['sideband_count']:.0f}, "
            f"#alpha={counting['sideband_scale']:.3f}"
        ),
    )
    canvas.SaveAs(str(plot_path))


def create_workspace(
    row: dict[str, Any],
    values: list[float],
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
    hist = ROOT.TH1D(f"h_mass_{bin_id}", f"{bin_id};m(K#pi) [GeV];Candidates", MASS_BINS, MASS_LOW, MASS_HIGH)
    hist.Sumw2()
    for value in values:
        hist.Fill(float(value))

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

    total = max(float(len(values)), 1.0)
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
    if len(values) >= min_fit_entries:
        fit_result = model.fitTo(
            data,
            ROOT.RooFit.Save(True),
            ROOT.RooFit.Extended(True),
            ROOT.RooFit.PrintLevel(-1),
            ROOT.RooFit.Warnings(False),
        )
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
            if len(values) == 0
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

    out = {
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
    }
    return out


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", default=[], help="Input ROOT file. May be repeated.")
    parser.add_argument("--input-manifest", type=Path, help="Text file with one input ROOT path per line.")
    parser.add_argument("--input-glob", action="append", default=[], help="Local glob for input ROOT files.")
    parser.add_argument("--max-files", type=int, default=0, help="Limit number of input files after expansion.")
    parser.add_argument("--max-events", type=int, default=0, help="Limit events per file for smoke tests.")
    parser.add_argument("--selection", choices=["recommended", "contract", "nominal"], default="recommended")
    parser.add_argument("--final-stack", type=Path, default=FINAL_STACK)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--dataset-label", default="vanderbilt_data_canonical_roofit_attempt")
    parser.add_argument("--input-status", default="pilot_or_candidate_not_promoted")
    parser.add_argument("--min-fit-entries", type=int, default=25)
    parser.add_argument(
        "--eos-xrootd-prefix",
        default="",
        help="Open /eos/... inputs through this xrootd prefix while preserving original paths in provenance.",
    )
    parser.add_argument(
        "--progress-every-files",
        type=int,
        default=0,
        help="Print a progress line to stderr every N input files.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    bins = load_final_bins(args.final_stack)
    input_paths = resolve_inputs(args)
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    masses, collection = collect_masses(
        input_paths,
        bins,
        args.selection,
        args.max_events,
        args.eos_xrootd_prefix,
        args.progress_every_files,
    )
    rows: list[dict[str, Any]] = []
    for row in bins:
        bin_id = row["bin_id"]
        workspace_info = create_workspace(row, masses[bin_id], out_dir, args.min_fit_entries)
        selection_branches = ",".join(sorted(collection["selection_branches"])) or ""
        rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "selection_branch": selection_branches,
                "source_files_seen": collection["source_files_seen"],
                "events_seen": collection["events_seen"],
                "events_passing_base": collection["events_passing_base"],
                "selected_candidates": len(masses[bin_id]),
                **workspace_info,
                "promotion_status": "not_promoted_missing_final_swapped_template_validation",
                "blocking_gap": (
                    "RooFit workspace exists, but final promotion still needs accepted full-canonical "
                    "inputs, final MC swapped-component constraints/templates, pull/toy validation, "
                    "and systematic refits."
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
            "The local default inputs are pilot/candidate skim files, not a frozen full-canonical merged dataset.",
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
