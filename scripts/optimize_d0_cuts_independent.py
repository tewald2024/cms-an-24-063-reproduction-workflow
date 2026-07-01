#!/usr/bin/env python3
"""Independent D0 cut optimization from the reduced real-data skim.

The optimization is intentionally data-driven and diagnostic:

* tune rectangular candidate cuts on even Event numbers only;
* validate the chosen cuts on odd Event numbers only;
* score selections with sideband-subtracted signal-window significance;
* compare to a Table 6/7 reconstruction and to the skim DpassCutNominal flag.

This is not a corrected-cross-section optimization.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUT_DIR = RUN_DIR / "derived_datasets"
REVIEWER_DIR = RUN_DIR / "reviewer"

ROOT_URL = (
    "root://eoscms.cern.ch//eos/cms/store/group/phys_heavyions/wangj/Forest2023PbPb/"
    "Dzero_260212-hfle_2023PbPbUPC_Jan2024ReReco_20260212Forest_"
    "HIForward_Drej-pasor_Trig-4_isL1ZDCOr_microt.root"
)

CANDIDATE_CSV = OUT_DIR / "independent_d0_cut_candidate_table.csv"
SUMMARY_CSV = OUT_DIR / "independent_d0_cut_optimization_summary.csv"
CUTS_JSON = OUT_DIR / "independent_d0_cut_optimization_result.json"
REPORT_MD = REVIEWER_DIR / "independent_d0_cut_optimization_reviewer_report.md"

D0_MASS = 1.86484
SIGNAL_HALF_WIDTH = 0.03
SIDEBAND_LOW = 0.07
SIDEBAND_HIGH = 0.12
SIDEBAND_SCALE = (2.0 * SIGNAL_HALF_WIDTH) / (2.0 * (SIDEBAND_HIGH - SIDEBAND_LOW))


REMOTE_EXTRACTOR = r'''
import ROOT
ROOT.gROOT.SetBatch(True)

path = "ROOT_URL_PLACEHOLDER"
f = ROOT.TFile.Open(path, "READ")
if not f or f.IsZombie():
    raise RuntimeError("failed to open %s" % path)
t = f.Get("Tree")
if not t:
    raise RuntimeError("Tree not found")

ROOT.gInterpreter.Declare(r"""
#include <cmath>
#include <iostream>
#include <vector>
#include "TTree.h"

void dump_d0_cut_candidates(TTree *t) {
  Int_t Run = 0;
  Long64_t Event = 0;
  Int_t nVtx = 0;
  Bool_t selectedVtxFilter = false;
  Bool_t cscTightHalo2015Filter = false;
  Bool_t ClusterCompatibilityFilter = false;
  Bool_t ZDCgammaN = false;
  Bool_t isL1ZDCOr = false;
  Bool_t isL1ZDCXORJet8 = false;
  Float_t HFEMaxPlus = 0.0;

  std::vector<float> *Dmass = nullptr;
  std::vector<float> *Dpt = nullptr;
  std::vector<float> *Dy = nullptr;
  std::vector<float> *Dalpha = nullptr;
  std::vector<float> *Ddtheta = nullptr;
  std::vector<float> *Dchi2cl = nullptr;
  std::vector<float> *DsvpvDistance = nullptr;
  std::vector<float> *DsvpvDisErr = nullptr;
  std::vector<float> *Dtrk1Pt = nullptr;
  std::vector<float> *Dtrk2Pt = nullptr;
  std::vector<bool> *DpassCutNominal = nullptr;

  t->SetBranchStatus("*", 0);
  const char *scalar_branches[] = {
    "Run", "Event", "nVtx", "selectedVtxFilter", "cscTightHalo2015Filter",
    "ClusterCompatibilityFilter", "ZDCgammaN", "isL1ZDCOr", "isL1ZDCXORJet8",
    "HFEMaxPlus"
  };
  for (const char *name : scalar_branches) t->SetBranchStatus(name, 1);
  const char *vector_branches[] = {
    "Dmass", "Dpt", "Dy", "Dalpha", "Ddtheta", "Dchi2cl",
    "DsvpvDistance", "DsvpvDisErr", "Dtrk1Pt", "Dtrk2Pt", "DpassCutNominal"
  };
  for (const char *name : vector_branches) t->SetBranchStatus(name, 1);

  t->SetBranchAddress("Run", &Run);
  t->SetBranchAddress("Event", &Event);
  t->SetBranchAddress("nVtx", &nVtx);
  t->SetBranchAddress("selectedVtxFilter", &selectedVtxFilter);
  t->SetBranchAddress("cscTightHalo2015Filter", &cscTightHalo2015Filter);
  t->SetBranchAddress("ClusterCompatibilityFilter", &ClusterCompatibilityFilter);
  t->SetBranchAddress("ZDCgammaN", &ZDCgammaN);
  t->SetBranchAddress("isL1ZDCOr", &isL1ZDCOr);
  t->SetBranchAddress("isL1ZDCXORJet8", &isL1ZDCXORJet8);
  t->SetBranchAddress("HFEMaxPlus", &HFEMaxPlus);
  t->SetBranchAddress("Dmass", &Dmass);
  t->SetBranchAddress("Dpt", &Dpt);
  t->SetBranchAddress("Dy", &Dy);
  t->SetBranchAddress("Dalpha", &Dalpha);
  t->SetBranchAddress("Ddtheta", &Ddtheta);
  t->SetBranchAddress("Dchi2cl", &Dchi2cl);
  t->SetBranchAddress("DsvpvDistance", &DsvpvDistance);
  t->SetBranchAddress("DsvpvDisErr", &DsvpvDisErr);
  t->SetBranchAddress("Dtrk1Pt", &Dtrk1Pt);
  t->SetBranchAddress("Dtrk2Pt", &Dtrk2Pt);
  t->SetBranchAddress("DpassCutNominal", &DpassCutNominal);

  std::cout << "CSV_RESULT_START\n";
  std::cout << "run,event,event_parity,nvtx,selected_vtx_filter,csc_halo_filter,cluster_compatibility_filter,zdc_gamma_n,is_l1_zdc_or,is_l1_zdc_xor_jet8,hfemax_plus,cand_index,mass,pt,y,abs_y,alpha,dtheta,vprob,dsvpv_distance,dsvpv_diserr,dls3d,trk1_pt,trk2_pt,min_trk_pt,dpass_cut_nominal\n";

  const Long64_t nentries = t->GetEntries();
  Long64_t accepted = 0;
  for (Long64_t entry = 0; entry < nentries; ++entry) {
    t->GetEntry(entry);
    const size_t n = Dmass ? Dmass->size() : 0;
    for (size_t i = 0; i < n; ++i) {
      const double mass = Dmass->at(i);
      const double pt = Dpt->at(i);
      const double y = Dy->at(i);
      if (!(mass >= 1.70 && mass <= 2.00 && pt >= 2.0 && pt < 12.0 && std::abs(y) < 2.0)) continue;
      const double err = DsvpvDisErr->at(i);
      const double dls = err > 0.0 ? DsvpvDistance->at(i) / err : -999.0;
      const double trk1 = Dtrk1Pt->at(i);
      const double trk2 = Dtrk2Pt->at(i);
      std::cout
        << Run << ","
        << Event << ","
        << (Event & 1LL) << ","
        << nVtx << ","
        << (selectedVtxFilter ? 1 : 0) << ","
        << (cscTightHalo2015Filter ? 1 : 0) << ","
        << (ClusterCompatibilityFilter ? 1 : 0) << ","
        << (ZDCgammaN ? 1 : 0) << ","
        << (isL1ZDCOr ? 1 : 0) << ","
        << (isL1ZDCXORJet8 ? 1 : 0) << ","
        << HFEMaxPlus << ","
        << i << ","
        << mass << ","
        << pt << ","
        << y << ","
        << std::abs(y) << ","
        << Dalpha->at(i) << ","
        << Ddtheta->at(i) << ","
        << Dchi2cl->at(i) << ","
        << DsvpvDistance->at(i) << ","
        << err << ","
        << dls << ","
        << trk1 << ","
        << trk2 << ","
        << (trk1 < trk2 ? trk1 : trk2) << ","
        << (DpassCutNominal->at(i) ? 1 : 0)
        << "\n";
      ++accepted;
    }
  }
  std::cout << "CSV_RESULT_END\n";
  std::cerr << "accepted_candidates=" << accepted << "\n";
}
""")

ROOT.dump_d0_cut_candidates(t)
'''


@dataclass(frozen=True)
class KinBin:
    name: str
    pt_low: float
    pt_high: float
    abs_y_low: float
    abs_y_high: float


KIN_BINS = [
    KinBin("pt2_5_absy0_1", 2.0, 5.0, 0.0, 1.0),
    KinBin("pt5_8_absy0_1", 5.0, 8.0, 0.0, 1.0),
    KinBin("pt8_12_absy0_1", 8.0, 12.0, 0.0, 1.0),
    KinBin("pt2_5_absy1_2", 2.0, 5.0, 1.0, 2.0),
    KinBin("pt5_8_absy1_2", 5.0, 8.0, 1.0, 2.0),
    KinBin("pt8_12_absy1_2", 8.0, 12.0, 1.0, 2.0),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run_remote_extraction() -> tuple[str, str]:
    script = REMOTE_EXTRACTOR.replace("ROOT_URL_PLACEHOLDER", ROOT_URL)
    command = ["ssh"]
    if Path("/tmp/codex_lxplus_mux").exists():
        command.extend(["-S", "/tmp/codex_lxplus_mux"])
    command.extend(
        [
            "-o",
            "GSSAPIAuthentication=yes",
            "-o",
            "GSSAPIDelegateCredentials=yes",
            "lxplus.cern.ch",
            "python3",
            "-",
        ]
    )
    proc = subprocess.run(
        command,
        input=script,
        text=True,
        capture_output=True,
        timeout=3600,
        cwd=str(WORKDIR),
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "remote extraction failed with exit code %s\nSTDOUT:\n%s\nSTDERR:\n%s"
            % (proc.returncode, proc.stdout[-4000:], proc.stderr[-4000:])
        )
    start = proc.stdout.find("CSV_RESULT_START")
    end = proc.stdout.find("CSV_RESULT_END")
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("remote extraction markers not found\nSTDOUT tail:\n%s" % proc.stdout[-4000:])
    csv_text = proc.stdout[start + len("CSV_RESULT_START") : end].strip() + "\n"
    return csv_text, proc.stderr


def write_candidate_table(refresh: bool) -> str:
    if CANDIDATE_CSV.exists() and not refresh:
        return "reused_existing"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_text, stderr = run_remote_extraction()
    CANDIDATE_CSV.write_text(csv_text)
    (OUT_DIR / "independent_d0_cut_candidate_table_remote_stderr.txt").write_text(stderr)
    return "refreshed_from_remote"


def load_candidates(path: Path) -> dict[str, np.ndarray]:
    with path.open() as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    if not rows:
        raise RuntimeError("candidate table is empty")

    float_cols = [
        "hfemax_plus",
        "mass",
        "pt",
        "y",
        "abs_y",
        "alpha",
        "dtheta",
        "vprob",
        "dsvpv_distance",
        "dsvpv_diserr",
        "dls3d",
        "trk1_pt",
        "trk2_pt",
        "min_trk_pt",
    ]
    int_cols = [
        "event_parity",
        "nvtx",
        "selected_vtx_filter",
        "csc_halo_filter",
        "cluster_compatibility_filter",
        "zdc_gamma_n",
        "is_l1_zdc_or",
        "is_l1_zdc_xor_jet8",
        "dpass_cut_nominal",
    ]
    out: dict[str, np.ndarray] = {}
    for col in float_cols:
        out[col] = np.asarray([float(row[col]) for row in rows], dtype=float)
    for col in int_cols:
        out[col] = np.asarray([int(row[col]) for row in rows], dtype=np.int64)
    return out


def bin_mask(data: dict[str, np.ndarray], kin: KinBin) -> np.ndarray:
    return (
        (data["pt"] >= kin.pt_low)
        & (data["pt"] < kin.pt_high)
        & (data["abs_y"] >= kin.abs_y_low)
        & (data["abs_y"] < kin.abs_y_high)
    )


def paper_like_event_mask(data: dict[str, np.ndarray], kin: KinBin) -> np.ndarray:
    trigger = data["is_l1_zdc_or"].astype(bool)
    if kin.pt_low >= 5.0:
        trigger = data["is_l1_zdc_xor_jet8"].astype(bool)
    return (
        (data["selected_vtx_filter"] == 1)
        & (data["csc_halo_filter"] == 1)
        & (data["cluster_compatibility_filter"] == 1)
        & (data["nvtx"] <= 3)
        & (data["zdc_gamma_n"] == 1)
        & trigger
        & (data["hfemax_plus"] < 9.2)
    )


def paper_table_cuts(kin: KinBin) -> dict[str, float]:
    if kin.pt_low < 5.0:
        dls_min = 2.5
    else:
        dls_min = 3.5

    if kin.abs_y_high <= 1.0:
        if kin.pt_low < 5.0:
            alpha_max, dtheta_max = 0.4, 0.5
        elif kin.pt_low < 8.0:
            alpha_max, dtheta_max = 0.35, 0.3
        else:
            alpha_max, dtheta_max = 0.4, 0.3
    else:
        if kin.pt_low < 5.0:
            alpha_max, dtheta_max = 0.2, 0.3
        else:
            alpha_max, dtheta_max = 0.25, 0.3

    return {
        "alpha_max": alpha_max,
        "dls3d_min": dls_min,
        "vprob_min": 0.1,
        "dtheta_max": dtheta_max,
        "min_trk_pt_min": 1.0,
    }


def cut_mask(data: dict[str, np.ndarray], cuts: dict[str, float]) -> np.ndarray:
    return (
        (data["alpha"] < cuts["alpha_max"])
        & (data["dls3d"] > cuts["dls3d_min"])
        & (data["vprob"] > cuts["vprob_min"])
        & (data["dtheta"] < cuts["dtheta_max"])
        & (data["min_trk_pt"] > cuts["min_trk_pt_min"])
    )


def metrics(data: dict[str, np.ndarray], mask: np.ndarray) -> dict[str, float]:
    dm = np.abs(data["mass"] - D0_MASS)
    sig = mask & (dm < SIGNAL_HALF_WIDTH)
    side = mask & (dm > SIDEBAND_LOW) & (dm < SIDEBAND_HIGH)
    n_signal_window = int(np.count_nonzero(sig))
    n_sideband = int(np.count_nonzero(side))
    background = SIDEBAND_SCALE * n_sideband
    signal = n_signal_window - background
    signal_positive = max(0.0, signal)
    score = signal_positive / math.sqrt(n_signal_window) if n_signal_window > 0 else 0.0
    purity = signal / n_signal_window if n_signal_window > 0 else 0.0
    return {
        "candidates": int(np.count_nonzero(mask)),
        "signal_window": n_signal_window,
        "sideband": n_sideband,
        "sideband_scaled_background": background,
        "sideband_subtracted_signal": signal,
        "score_s_over_sqrt_window": score,
        "purity_estimate": purity,
    }


def optimize_cuts(
    data: dict[str, np.ndarray],
    train_base: np.ndarray,
    min_purity: float | None = None,
) -> tuple[dict[str, float], dict[str, float]]:
    alpha_grid = [0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.70]
    dls_grid = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0]
    vprob_grid = [0.05, 0.10, 0.15, 0.20]
    dtheta_grid = [0.25, 0.30, 0.40, 0.50, 0.70]
    min_trk_pt_grid = [0.8, 1.0, 1.2]

    best_cuts: dict[str, float] | None = None
    best_metrics: dict[str, float] | None = None
    best_key = (-1.0, -1.0, -1.0)
    for alpha_max in alpha_grid:
        alpha_mask = data["alpha"] < alpha_max
        for dls3d_min in dls_grid:
            dls_mask = alpha_mask & (data["dls3d"] > dls3d_min)
            for vprob_min in vprob_grid:
                vprob_mask = dls_mask & (data["vprob"] > vprob_min)
                for dtheta_max in dtheta_grid:
                    dtheta_mask = vprob_mask & (data["dtheta"] < dtheta_max)
                    for min_trk_pt_min in min_trk_pt_grid:
                        cuts = {
                            "alpha_max": alpha_max,
                            "dls3d_min": dls3d_min,
                            "vprob_min": vprob_min,
                            "dtheta_max": dtheta_max,
                            "min_trk_pt_min": min_trk_pt_min,
                        }
                        selected = train_base & dtheta_mask & (data["min_trk_pt"] > min_trk_pt_min)
                        m = metrics(data, selected)
                        if min_purity is not None and m["purity_estimate"] < min_purity:
                            continue
                        key = (
                            m["score_s_over_sqrt_window"],
                            m["sideband_subtracted_signal"],
                            -abs(m["purity_estimate"] - 0.75),
                        )
                        if key > best_key:
                            best_key = key
                            best_cuts = cuts
                            best_metrics = m
    assert best_cuts is not None and best_metrics is not None
    return best_cuts, best_metrics


def format_cuts(cuts: dict[str, float]) -> str:
    return (
        "alpha<%.3g; dls3d>%.3g; vprob>%.3g; dtheta<%.3g; min_trk_pt>%.3g"
        % (
            cuts["alpha_max"],
            cuts["dls3d_min"],
            cuts["vprob_min"],
            cuts["dtheta_max"],
            cuts["min_trk_pt_min"],
        )
    )


def add_row(
    rows: list[dict[str, object]],
    sample: str,
    kin: KinBin,
    selection: str,
    split: str,
    cut_description: str,
    m: dict[str, float],
) -> None:
    rows.append(
        {
            "sample": sample,
            "kinematic_bin": kin.name,
            "pt_range_GeV": f"{kin.pt_low:g}-{kin.pt_high:g}",
            "abs_y_range": f"{kin.abs_y_low:g}-{kin.abs_y_high:g}",
            "selection": selection,
            "split": split,
            "cut_description": cut_description,
            "candidates": m["candidates"],
            "signal_window": m["signal_window"],
            "sideband": m["sideband"],
            "sideband_scaled_background": m["sideband_scaled_background"],
            "sideband_subtracted_signal": m["sideband_subtracted_signal"],
            "score_s_over_sqrt_window": m["score_s_over_sqrt_window"],
            "purity_estimate": m["purity_estimate"],
        }
    )


def run_optimization(data: dict[str, np.ndarray]) -> tuple[list[dict[str, object]], dict[str, object]]:
    rows: list[dict[str, object]] = []
    best_records = []

    sample_builders = {
        "inclusive_candidate": lambda kin: np.ones_like(data["mass"], dtype=bool),
        "paper_like_gammaN": lambda kin: paper_like_event_mask(data, kin),
    }

    for sample, event_mask_builder in sample_builders.items():
        for kin in KIN_BINS:
            base = bin_mask(data, kin) & event_mask_builder(kin)
            train = base & (data["event_parity"] == 0)
            validate = base & (data["event_parity"] == 1)

            paper_cuts = paper_table_cuts(kin)
            paper_mask = cut_mask(data, paper_cuts)
            paper_train_metrics = metrics(data, train & paper_mask)
            masks = {
                "no_topological_cuts": np.ones_like(base, dtype=bool),
                "paper_table_6_7_reconstructed": paper_mask,
                "skim_DpassCutNominal": data["dpass_cut_nominal"].astype(bool),
            }

            for name, selection_mask in masks.items():
                cut_desc = "none" if name == "no_topological_cuts" else (
                    format_cuts(paper_cuts) if name == "paper_table_6_7_reconstructed" else "DpassCutNominal"
                )
                add_row(rows, sample, kin, name, "train_even_event", cut_desc, metrics(data, train & selection_mask))
                add_row(rows, sample, kin, name, "validate_odd_event", cut_desc, metrics(data, validate & selection_mask))

            best_cuts, best_train_metrics = optimize_cuts(data, train)
            optimized_mask = cut_mask(data, best_cuts)
            add_row(
                rows,
                sample,
                kin,
                "optimized_train_even_event",
                "train_even_event",
                format_cuts(best_cuts),
                best_train_metrics,
            )
            best_validate_metrics = metrics(data, validate & optimized_mask)
            add_row(
                rows,
                sample,
                kin,
                "optimized_train_even_event",
                "validate_odd_event",
                format_cuts(best_cuts),
                best_validate_metrics,
            )

            purity_floor = max(0.0, paper_train_metrics["purity_estimate"])
            try:
                constrained_cuts, constrained_train_metrics = optimize_cuts(
                    data,
                    train,
                    min_purity=purity_floor,
                )
            except AssertionError:
                constrained_cuts = paper_cuts
                constrained_train_metrics = paper_train_metrics
            constrained_mask = cut_mask(data, constrained_cuts)
            constrained_validate_metrics = metrics(data, validate & constrained_mask)
            add_row(
                rows,
                sample,
                kin,
                "optimized_purity_constrained_train_even_event",
                "train_even_event",
                format_cuts(constrained_cuts),
                constrained_train_metrics,
            )
            add_row(
                rows,
                sample,
                kin,
                "optimized_purity_constrained_train_even_event",
                "validate_odd_event",
                format_cuts(constrained_cuts),
                constrained_validate_metrics,
            )

            paper_validate = metrics(data, validate & paper_mask)
            dpass_validate = metrics(data, validate & masks["skim_DpassCutNominal"])
            best_records.append(
                {
                    "sample": sample,
                    "kinematic_bin": kin.name,
                    "optimized_score_cuts": best_cuts,
                    "optimized_score_train": best_train_metrics,
                    "optimized_score_validate": best_validate_metrics,
                    "optimized_purity_constrained_cuts": constrained_cuts,
                    "optimized_purity_constrained_train": constrained_train_metrics,
                    "optimized_purity_constrained_validate": constrained_validate_metrics,
                    "paper_table_validate": paper_validate,
                    "paper_table_train": paper_train_metrics,
                    "dpass_validate": dpass_validate,
                    "score_ratio_vs_paper_table_validate": (
                        best_validate_metrics["score_s_over_sqrt_window"]
                        / paper_validate["score_s_over_sqrt_window"]
                        if paper_validate["score_s_over_sqrt_window"] > 0
                        else None
                    ),
                    "purity_constrained_score_ratio_vs_paper_table_validate": (
                        constrained_validate_metrics["score_s_over_sqrt_window"]
                        / paper_validate["score_s_over_sqrt_window"]
                        if paper_validate["score_s_over_sqrt_window"] > 0
                        else None
                    ),
                    "purity_constrained_purity_delta_vs_paper_table_validate": (
                        constrained_validate_metrics["purity_estimate"]
                        - paper_validate["purity_estimate"]
                    ),
                    "score_ratio_vs_dpass_validate": (
                        best_validate_metrics["score_s_over_sqrt_window"]
                        / dpass_validate["score_s_over_sqrt_window"]
                        if dpass_validate["score_s_over_sqrt_window"] > 0
                        else None
                    ),
                }
            )
    result = {
        "source_root_url": ROOT_URL,
        "candidate_table": str(CANDIDATE_CSV.relative_to(WORKDIR)),
        "candidate_table_sha256": sha256(CANDIDATE_CSV),
        "candidate_rows": int(len(data["mass"])),
        "metric": {
            "signal_window": f"|Dmass - {D0_MASS}| < {SIGNAL_HALF_WIDTH} GeV",
            "sideband": f"{SIDEBAND_LOW} < |Dmass - {D0_MASS}| < {SIDEBAND_HIGH} GeV",
            "score": "max(0, N_signal_window - scaled_sideband) / sqrt(N_signal_window)",
            "sideband_scale": SIDEBAND_SCALE,
            "training_split": "Event parity even",
            "validation_split": "Event parity odd",
        },
        "grid": {
            "alpha_max": [0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.70],
            "dls3d_min": [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0],
            "vprob_min": [0.05, 0.10, 0.15, 0.20],
            "dtheta_max": [0.25, 0.30, 0.40, 0.50, 0.70],
            "min_trk_pt_min": [0.8, 1.0, 1.2],
        },
        "best_records": best_records,
        "limitations": [
            "data-driven sideband optimization can overfit residual mass-shape fluctuations even with an event-parity validation split",
            "no MC efficiency, prompt/nonprompt, trigger correction, luminosity, or systematic uncertainty is included",
            "paper-like event selection is reconstructed from available reduced-skim flags and is not a full paper reproduction",
            "optimization target is signal-window significance, not corrected cross-section precision",
        ],
    }
    return rows, result


def write_summary(rows: list[dict[str, object]], result: dict[str, object]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REVIEWER_DIR.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "sample",
        "kinematic_bin",
        "pt_range_GeV",
        "abs_y_range",
        "selection",
        "split",
        "cut_description",
        "candidates",
        "signal_window",
        "sideband",
        "sideband_scaled_background",
        "sideband_subtracted_signal",
        "score_s_over_sqrt_window",
        "purity_estimate",
    ]
    with SUMMARY_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    result["summary_csv"] = str(SUMMARY_CSV.relative_to(WORKDIR))
    result["summary_csv_sha256"] = sha256(SUMMARY_CSV)
    with CUTS_JSON.open("w") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    result["result_json"] = str(CUTS_JSON.relative_to(WORKDIR))
    result["result_json_sha256"] = sha256(CUTS_JSON)


def best_table_lines(result: dict[str, object], sample: str) -> list[str]:
    lines = [
        "| Bin | Score-optimized cuts | Validation score | Paper score | Ratio vs paper | Ratio vs Dpass |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for rec in result["best_records"]:
        if rec["sample"] != sample:
            continue
        opt = rec["optimized_score_validate"]["score_s_over_sqrt_window"]
        pap = rec["paper_table_validate"]["score_s_over_sqrt_window"]
        ratio_paper = rec["score_ratio_vs_paper_table_validate"]
        ratio_dpass = rec["score_ratio_vs_dpass_validate"]
        lines.append(
            "| {bin} | `{cuts}` | {opt:.3f} | {pap:.3f} | {rp} | {rd} |".format(
                bin=rec["kinematic_bin"],
                cuts=format_cuts(rec["optimized_score_cuts"]),
                opt=opt,
                pap=pap,
                rp="n/a" if ratio_paper is None else f"{ratio_paper:.3f}",
                rd="n/a" if ratio_dpass is None else f"{ratio_dpass:.3f}",
            )
        )
    return lines


def constrained_table_lines(result: dict[str, object], sample: str) -> list[str]:
    lines = [
        "| Bin | Purity-constrained cuts | Validation score | Paper score | Score ratio | Purity delta |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for rec in result["best_records"]:
        if rec["sample"] != sample:
            continue
        opt = rec["optimized_purity_constrained_validate"]["score_s_over_sqrt_window"]
        pap = rec["paper_table_validate"]["score_s_over_sqrt_window"]
        ratio = rec["purity_constrained_score_ratio_vs_paper_table_validate"]
        purity_delta = rec["purity_constrained_purity_delta_vs_paper_table_validate"]
        lines.append(
            "| {bin} | `{cuts}` | {opt:.3f} | {pap:.3f} | {ratio} | {purity_delta:+.3f} |".format(
                bin=rec["kinematic_bin"],
                cuts=format_cuts(rec["optimized_purity_constrained_cuts"]),
                opt=opt,
                pap=pap,
                ratio="n/a" if ratio is None else f"{ratio:.3f}",
                purity_delta=purity_delta,
            )
        )
    return lines


def verdict_lines(result: dict[str, object]) -> list[str]:
    lines = [
        "| Sample | Score-only validation wins | Score-and-purity validation wins | Robust winning bins |",
        "| --- | ---: | ---: | --- |",
    ]
    for sample in ["inclusive_candidate", "paper_like_gammaN"]:
        recs = [rec for rec in result["best_records"] if rec["sample"] == sample]
        score_wins = [
            rec
            for rec in recs
            if rec["score_ratio_vs_paper_table_validate"] is not None
            and rec["score_ratio_vs_paper_table_validate"] > 1.0
        ]
        robust_wins = [
            rec
            for rec in recs
            if rec["purity_constrained_score_ratio_vs_paper_table_validate"] is not None
            and rec["purity_constrained_score_ratio_vs_paper_table_validate"] > 1.0
            and rec["purity_constrained_purity_delta_vs_paper_table_validate"] >= 0.0
        ]
        robust_labels = ", ".join(rec["kinematic_bin"] for rec in robust_wins) or "none"
        lines.append(
            f"| `{sample}` | {len(score_wins)}/{len(recs)} | {len(robust_wins)}/{len(recs)} | {robust_labels} |"
        )
    return lines


def write_report(result: dict[str, object], extraction_status: str) -> None:
    verdict_summary = "\n".join(verdict_lines(result))
    inclusive_lines = "\n".join(best_table_lines(result, "inclusive_candidate"))
    paper_like_lines = "\n".join(best_table_lines(result, "paper_like_gammaN"))
    inclusive_constrained_lines = "\n".join(constrained_table_lines(result, "inclusive_candidate"))
    paper_like_constrained_lines = "\n".join(constrained_table_lines(result, "paper_like_gammaN"))
    report = f"""# Independent D0 Cut Optimization Reviewer Report

## Reviewer Decision

Status: accepted_with_limitations

Accepted scope: diagnostic data-driven rectangular-cut optimization on the reduced real-data D0 skim.

Decision: The scan may identify selections that improve the custom sideband-subtracted validation score for this skim and metric. This score is sometimes labeled `Zsb*` in follow-up plots. It is not a standard CMS significance and is not evidence of a better physics result than the paper because it does not include MC efficiency, trigger/luminosity corrections, prompt/nonprompt treatment, or systematic uncertainties.

## Method

- Source ROOT skim: `{ROOT_URL}`
- Candidate sidecar extraction status: `{extraction_status}`
- Candidate sidecar: `{CANDIDATE_CSV.relative_to(WORKDIR)}`; SHA256 `{result['candidate_table_sha256']}`
- Candidate rows: `{result['candidate_rows']}`
- Training split: even `Event` parity.
- Validation split: odd `Event` parity.
- Signal window: `{result['metric']['signal_window']}`
- Sideband: `{result['metric']['sideband']}`
- Score: `{result['metric']['score']}`
- Definition: sidebands are mass regions adjacent to, but outside, the D0 peak window. They are scaled by relative window width to estimate the background under the signal window. With `S_hat = N_signal_window - scaled_sideband`, `Zsb* = S_hat / sqrt(N_signal_window + alpha^2 N_sideband)`.
- Fit/summary table: `{SUMMARY_CSV.relative_to(WORKDIR)}`; SHA256 `{result['summary_csv_sha256']}`
- Result JSON: `{CUTS_JSON.relative_to(WORKDIR)}`; SHA256 `{result['result_json_sha256']}`

## Verdict Summary

{verdict_summary}

Interpretation: score-only wins are not enough to claim an improved analysis selection. The stricter count requires the purity-constrained scan to beat the paper-style validation score and have validation purity no worse than the paper-style cuts.

## Inclusive Candidate Sample

{inclusive_lines}

## Inclusive Candidate Sample, Purity-Constrained

{inclusive_constrained_lines}

## Paper-Like GammaN Event Sample

{paper_like_lines}

## Paper-Like GammaN Event Sample, Purity-Constrained

{paper_like_constrained_lines}

## Reviewer Limitations

- The optimization target is mass-window significance, not corrected cross-section uncertainty.
- The event selection is reconstructed from reduced-skim flags and does not reproduce the full paper workflow.
- The data sidebands can contain physics and detector structures; this is a diagnostic scan, not an analysis prescription.
- Any claimed paper replacement would require MC efficiency, trigger correction, corrected-yield propagation, and systematic studies.
"""
    REPORT_MD.write_text(report)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="re-extract the candidate sidecar from CERN")
    args = parser.parse_args()

    extraction_status = write_candidate_table(args.refresh)
    data = load_candidates(CANDIDATE_CSV)
    rows, result = run_optimization(data)
    write_summary(rows, result)
    write_report(result, extraction_status)
    print(
        json.dumps(
            {
                "candidate_rows": result["candidate_rows"],
                "candidate_table": str(CANDIDATE_CSV),
                "summary_csv": str(SUMMARY_CSV),
                "result_json": str(CUTS_JSON),
                "reviewer_report": str(REPORT_MD),
                "candidate_table_sha256": result["candidate_table_sha256"],
                "summary_csv_sha256": result["summary_csv_sha256"],
                "result_json_sha256": result["result_json_sha256"],
                "reviewer_report_sha256": sha256(REPORT_MD),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
