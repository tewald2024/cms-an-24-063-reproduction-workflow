#!/usr/bin/env python3
"""Build a raw-yield smoke plot from the Vanderbilt output-skim pilots."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import awkward as ak
import matplotlib.pyplot as plt
import numpy as np
import uproot


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-20_output_pilot_smoke"
PLOT_DIR = RUN_DIR / "plots"
SIDECAR_DIR = RUN_DIR / "sidecars"

INPUT_FILES = [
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

KIN_BIN_NAMES = [
    "pt2_5_absy0_1",
    "pt5_8_absy0_1",
    "pt8_12_absy0_1",
    "pt2_5_absy1_2",
    "pt5_8_absy1_2",
    "pt8_12_absy1_2",
]

BRANCHES = [
    "Dmass",
    "Dpt",
    "Dy",
    "DanalysisBin",
    "DpassCutContractDerived",
    "DpassCutRecommendedDerived",
]

D0_MASS_GEV = 1.86483
MASS_RANGE = (1.70, 2.00)
SIGNAL_WINDOW = (1.84, 1.89)
SIDEBANDS = [(1.70, 1.78), (1.94, 2.00)]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def flatten_selected(arrays: ak.Array, flag: str) -> dict[str, np.ndarray]:
    mask = arrays[flag] == 1
    return {
        "mass": ak.to_numpy(ak.flatten(arrays["Dmass"][mask], axis=None)),
        "bin": ak.to_numpy(ak.flatten(arrays["DanalysisBin"][mask], axis=None)),
        "pt": ak.to_numpy(ak.flatten(arrays["Dpt"][mask], axis=None)),
        "dy": ak.to_numpy(ak.flatten(arrays["Dy"][mask], axis=None)),
    }


def window_count(values: np.ndarray, low: float, high: float) -> int:
    return int(np.count_nonzero((values >= low) & (values <= high)))


def summarize_variant(values: dict[str, np.ndarray]) -> dict[str, object]:
    mass = values["mass"]
    bin_index = values["bin"].astype(int) if len(values["bin"]) else np.array([], dtype=int)
    in_mass_range = (mass >= MASS_RANGE[0]) & (mass <= MASS_RANGE[1])
    rows = {}
    for idx, name in enumerate(KIN_BIN_NAMES):
        kin_mass = mass[bin_index == idx]
        rows[name] = {
            "selected_candidates": int(len(kin_mass)),
            "mass_window_1p70_2p00": window_count(kin_mass, *MASS_RANGE),
            "signal_window_1p84_1p89": window_count(kin_mass, *SIGNAL_WINDOW),
        }
    return {
        "selected_candidates": int(len(mass)),
        "mass_window_1p70_2p00": int(np.count_nonzero(in_mass_range)),
        "signal_window_1p84_1p89": window_count(mass, *SIGNAL_WINDOW),
        "low_sideband_1p70_1p78": window_count(mass, *SIDEBANDS[0]),
        "high_sideband_1p94_2p00": window_count(mass, *SIDEBANDS[1]),
        "by_analysis_bin": rows,
    }


def read_inputs() -> tuple[dict[str, list[np.ndarray]], list[dict[str, object]]]:
    collected = {
        "contract_mass": [],
        "recommended_mass": [],
        "contract_bin": [],
        "recommended_bin": [],
    }
    input_rows = []
    for path in INPUT_FILES:
        with uproot.open(f"{path}:Tree") as tree:
            arrays = tree.arrays(BRANCHES, library="ak")
            contract = flatten_selected(arrays, "DpassCutContractDerived")
            recommended = flatten_selected(arrays, "DpassCutRecommendedDerived")
            collected["contract_mass"].append(contract["mass"])
            collected["recommended_mass"].append(recommended["mass"])
            collected["contract_bin"].append(contract["bin"])
            collected["recommended_bin"].append(recommended["bin"])
            input_rows.append(
                {
                    "path": rel(path),
                    "sha256": sha256(path),
                    "entries": int(tree.num_entries),
                    "contract_selected_candidates": int(len(contract["mass"])),
                    "recommended_selected_candidates": int(len(recommended["mass"])),
                }
            )
    return collected, input_rows


def draw_plot(contract_mass: np.ndarray, recommended_mass: np.ndarray, output_png: Path, output_pdf: Path) -> None:
    bins = np.linspace(MASS_RANGE[0], MASS_RANGE[1], 61)
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.4), sharey=True)
    variants = [
        ("Contract-derived D0 selection", contract_mass, "#1b6ca8"),
        ("Recommended-derived D0 selection", recommended_mass, "#b55400"),
    ]
    for ax, (title, mass, color) in zip(axes, variants):
        ax.hist(mass, bins=bins, histtype="stepfilled", color=color, alpha=0.18, edgecolor=color, linewidth=1.6)
        ax.axvline(D0_MASS_GEV, color="#222222", linewidth=1.1, linestyle="--")
        ax.axvspan(SIGNAL_WINDOW[0], SIGNAL_WINDOW[1], color="#2f7d32", alpha=0.10, linewidth=0)
        ax.set_title(title, fontsize=11)
        ax.set_xlabel(r"$m(K\pi)$ [GeV]")
        ax.grid(True, axis="y", color="#dddddd", linewidth=0.7)
        ax.text(
            0.04,
            0.94,
            f"selected: {len(mass)}\n1.70-2.00: {window_count(mass, *MASS_RANGE)}\n1.84-1.89: {window_count(mass, *SIGNAL_WINDOW)}",
            transform=ax.transAxes,
            va="top",
            ha="left",
            fontsize=9,
            bbox={"boxstyle": "round,pad=0.25", "facecolor": "white", "edgecolor": "#cccccc", "linewidth": 0.7},
        )
    axes[0].set_ylabel("Candidates / 5 MeV")
    fig.suptitle("Vanderbilt output-skim pilot raw-yield smoke test", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(output_png, dpi=180)
    fig.savefig(output_pdf)
    plt.close(fig)


def main() -> int:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
    collected, input_rows = read_inputs()
    contract_mass = np.concatenate(collected["contract_mass"]) if collected["contract_mass"] else np.array([])
    recommended_mass = (
        np.concatenate(collected["recommended_mass"]) if collected["recommended_mass"] else np.array([])
    )
    contract_bin = np.concatenate(collected["contract_bin"]) if collected["contract_bin"] else np.array([])
    recommended_bin = np.concatenate(collected["recommended_bin"]) if collected["recommended_bin"] else np.array([])

    contract_values = {"mass": contract_mass, "bin": contract_bin}
    recommended_values = {"mass": recommended_mass, "bin": recommended_bin}
    output_png = PLOT_DIR / "vanderbilt_output_skim_raw_yield_smoke.png"
    output_pdf = PLOT_DIR / "vanderbilt_output_skim_raw_yield_smoke.pdf"
    draw_plot(contract_mass, recommended_mass, output_png, output_pdf)

    summary = {
        "status": "output_skim_raw_yield_smoke_passed_not_final_yield",
        "scope": "Two HIForward0 output-skim pilot files only; no final raw yield or correction-stack input is promoted.",
        "input_files": input_rows,
        "variants": {
            "contract_derived": summarize_variant(contract_values),
            "recommended_derived": summarize_variant(recommended_values),
        },
        "outputs": {
            "png": rel(output_png),
            "pdf": rel(output_pdf),
        },
        "limitations": [
            "Only two source files are included.",
            "No signal/background fit is performed.",
            "No trigger, luminosity, efficiency, prompt-fraction, or EMD correction is applied.",
        ],
    }
    summary_path = SIDECAR_DIR / "vanderbilt_output_skim_raw_yield_smoke_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    final = {
        "status": summary["status"],
        "summary_json": rel(summary_path),
        "summary_json_sha256": sha256(summary_path),
        "png": rel(output_png),
        "png_sha256": sha256(output_png),
        "pdf": rel(output_pdf),
        "pdf_sha256": sha256(output_pdf),
        "contract_selected_candidates": summary["variants"]["contract_derived"]["selected_candidates"],
        "recommended_selected_candidates": summary["variants"]["recommended_derived"]["selected_candidates"],
        "script_sha256": sha256(Path(__file__)),
    }
    print(json.dumps(final, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
