#!/usr/bin/env python3
"""Extract the paper Tables 10/11 systematic targets into a structured sidecar.

This is a target-value extraction from the source analysis-note PDF. It is not a
reproduced systematic quadrature and must not be promoted as a final correction.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

MPLCONFIG = WORKDIR / "tmp" / "matplotlib-config"
MPLCONFIG.mkdir(parents=True, exist_ok=True)
FONT_CACHE = WORKDIR / "tmp" / "font-cache"
FONT_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPLCONFIG))
os.environ.setdefault("XDG_CACHE_HOME", str(FONT_CACHE))
os.environ.setdefault("FC_CACHEDIR", str(FONT_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
from pypdf import PdfReader


SOURCE_PDF = WORKDIR / "D0_production_in_UPC_PbPb_in_0nXn_events_with_rapidity_gap__AN.pdf"
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_053_055"
OUT_CSV = NOTE_DIR / "paper_systematic_uncertainty_targets.csv"
OUT_SUMMARY = NOTE_DIR / "paper_systematic_uncertainty_targets_summary.json"
OUT_PLOT = PLOT_DIR / "paper_systematic_uncertainty_targets_dashboard.png"
EXTRACTED_TEXT = WORKDIR / "tmp" / "pdfs" / "original_an_text.txt"

PROMOTION_STATUS = "paper_target_extraction_only_not_reproduced_systematic_quadrature"

TARGET_COLUMNS = [
    "paper_table_id",
    "paper_table_caption",
    "paper_pdf_page",
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_range_GeV",
    "y_range",
    "source_name",
    "source_role",
    "relative_uncertainty_percent",
    "source_pdf",
    "source_pdf_sha256",
    "extraction_status",
    "promotion_status",
]

SOURCE_NAMES = [
    "EvtSel",
    "HFEMinForGap",
    "EMPU",
    "Trig",
    "Trk",
    "BR",
    "Prompt",
    "D0SelDsvpv",
    "D0SelDtrkPt",
    "D0SelDalpha",
    "D0SelDchi2cl",
    "MCD0PtReweight",
    "MCMultReweight",
    "EMDDataReweight",
    "D0EffDirectOrResolved",
    "D0YieldPoly",
    "D0YieldFixMean",
    "D0YieldFixSignalWidth",
    "D0YieldKKpipi",
    "Lumi",
    "Total Sys",
    "Total Stat",
]

BIN_ORDER = [
    ("pt2_5_yneg1_pos1", "2-5", "[-1,1]"),
    ("pt5_8_yneg2_neg1", "5-8", "[-2,-1]"),
    ("pt5_8_yneg1_0", "5-8", "[-1,0]"),
    ("pt5_8_y0_pos1", "5-8", "[0,1]"),
    ("pt5_8_ypos1_pos2", "5-8", "[1,2]"),
    ("pt8_12_yneg2_neg1", "8-12", "[-2,-1]"),
    ("pt8_12_yneg1_0", "8-12", "[-1,0]"),
    ("pt8_12_y0_pos1", "8-12", "[0,1]"),
    ("pt8_12_ypos1_pos2", "8-12", "[1,2]"),
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def format_float(value: float) -> str:
    return f"{value:.10g}"


def extract_text() -> str:
    reader = PdfReader(str(SOURCE_PDF))
    parts: list[str] = []
    for index, page in enumerate(reader.pages, start=1):
        parts.append(f"\n\n=== PAGE {index} ===\n")
        parts.append(page.extract_text() or "")
    text = "".join(parts)
    EXTRACTED_TEXT.parent.mkdir(parents=True, exist_ok=True)
    EXTRACTED_TEXT.write_text(text)
    return text


def table_block(text: str, table_id: str) -> tuple[str, int]:
    if table_id == "Table 10":
        start_anchor = "Source\npT interval (GeV)\n2-5 5-8 8-12"
        start = text.index(start_anchor, text.index("Figure 55:"))
        end = text.index("Table 10:", start)
        page = 63
    elif table_id == "Table 11":
        previous = text.index("Table 10:")
        start_anchor = "Source\npT interval (GeV)\n2-5 5-8 8-12"
        start = text.index(start_anchor, previous)
        end = text.index("Table 11:", start)
        page = 63
    else:
        raise ValueError(f"Unsupported table id: {table_id}")
    return text[start:end], page


def parse_source_line(line: str) -> tuple[str, list[float]] | None:
    clean = " ".join(line.strip().split())
    for source in sorted(SOURCE_NAMES, key=len, reverse=True):
        prefix = f"{source} "
        if clean.startswith(prefix):
            values = [
                float(match.group(0))
                for match in re.finditer(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", clean[len(prefix) :])
            ]
            if len(values) != 9:
                raise ValueError(f"Expected nine values for {source}, got {len(values)} in {line!r}")
            return source, values
    return None


def source_role(source_name: str) -> str:
    if source_name == "Total Sys":
        return "total_systematic"
    if source_name == "Total Stat":
        return "total_statistical"
    return "systematic_source"


def parse_table(text: str, table_id: str) -> list[dict[str, object]]:
    block, page = table_block(text, table_id)
    parsed: list[tuple[str, list[float]]] = []
    for line in block.splitlines():
        item = parse_source_line(line)
        if item is not None:
            parsed.append(item)

    observed = [source for source, _ in parsed]
    if observed != SOURCE_NAMES:
        raise ValueError(f"{table_id} source order changed: {observed}")

    if table_id == "Table 10":
        photon_direction = "gammaN"
        topology = "Xn0n"
        caption = "Summary of systematic uncertainties and their contribution to the total systematic uncertainty of the gammaN result."
    else:
        photon_direction = "Ngamma"
        topology = "0nXn"
        caption = "Summary of systematic uncertainties and their contribution to the total systematic uncertainty of the Ngamma result."

    pdf_hash = sha256(SOURCE_PDF)
    rows: list[dict[str, object]] = []
    for source, values in parsed:
        for index, value in enumerate(values):
            suffix, pt_range, y_range = BIN_ORDER[index]
            rows.append(
                {
                    "paper_table_id": table_id,
                    "paper_table_caption": caption,
                    "paper_pdf_page": page,
                    "topology": topology,
                    "photon_direction_label": photon_direction,
                    "bin_id": f"{photon_direction}_{suffix}",
                    "pt_range_GeV": pt_range,
                    "y_range": y_range,
                    "source_name": source,
                    "source_role": source_role(source),
                    "relative_uncertainty_percent": value,
                    "source_pdf": rel(SOURCE_PDF),
                    "source_pdf_sha256": pdf_hash,
                    "extraction_status": "parsed_from_original_an_pdf_text",
                    "promotion_status": PROMOTION_STATUS,
                }
            )
    return rows


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=TARGET_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: (
                        format_float(row[key])
                        if isinstance(row.get(key), float) and not math.isnan(row[key])
                        else row.get(key, "")
                    )
                    for key in TARGET_COLUMNS
                }
            )


def values_for(rows: list[dict[str, object]], photon_direction: str, source_name: str) -> list[float]:
    return [
        float(row["relative_uncertainty_percent"])
        for row in rows
        if row["photon_direction_label"] == photon_direction and row["source_name"] == source_name
    ]


def make_plot(rows: list[dict[str, object]]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    labels = [f"{pt} {yr}" for _, pt, yr in BIN_ORDER]
    fig = plt.figure(figsize=(14.5, 9.0), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[0.75, 1.25])
    fig.suptitle("Paper Tables 10/11 Systematic-Uncertainty Targets", fontsize=17, fontweight="bold")

    for col, photon in enumerate(["gammaN", "Ngamma"]):
        ax = fig.add_subplot(gs[0, col])
        total_sys = np.array(values_for(rows, photon, "Total Sys"))
        total_stat = np.array(values_for(rows, photon, "Total Stat"))
        x = np.arange(len(labels))
        width = 0.38
        ax.bar(x - width / 2, total_sys, width, label="total syst.", color="#5073A8")
        ax.bar(x + width / 2, total_stat, width, label="total stat.", color="#D8B340")
        ax.set_title(f"{photon} totals")
        ax.set_ylabel("relative uncertainty [%]")
        ax.set_xticks(x, labels, rotation=35, ha="right", fontsize=7)
        ax.grid(axis="y", alpha=0.25)
        ax.legend(frameon=False, fontsize=8)
        for xpos, value in zip(x - width / 2, total_sys):
            ax.text(xpos, value + 0.7, f"{value:.1f}", ha="center", fontsize=6)

    source_labels = [name for name in SOURCE_NAMES if not name.startswith("Total ")]
    for col, photon in enumerate(["gammaN", "Ngamma"]):
        ax = fig.add_subplot(gs[1, col])
        matrix = np.array([values_for(rows, photon, source) for source in source_labels])
        image = ax.imshow(matrix, aspect="auto", cmap="YlGnBu", vmin=0, vmax=max(25.0, float(matrix.max())))
        ax.set_title(f"{photon} source contributions")
        ax.set_xticks(np.arange(len(labels)), labels, rotation=35, ha="right", fontsize=7)
        ax.set_yticks(np.arange(len(source_labels)), source_labels, fontsize=6)
        for yy in range(matrix.shape[0]):
            for xx in range(matrix.shape[1]):
                value = matrix[yy, xx]
                if value >= 8.0:
                    ax.text(xx, yy, f"{value:.0f}", ha="center", va="center", fontsize=5, color="black")
        fig.colorbar(image, ax=ax, fraction=0.025, pad=0.01, label="%")

    fig.savefig(OUT_PLOT, dpi=180)
    plt.close(fig)


def build_summary(rows: list[dict[str, object]], text: str) -> dict[str, object]:
    total_sys = [
        float(row["relative_uncertainty_percent"])
        for row in rows
        if row["source_name"] == "Total Sys"
    ]
    total_stat = [
        float(row["relative_uncertainty_percent"])
        for row in rows
        if row["source_name"] == "Total Stat"
    ]
    empu = [
        float(row["relative_uncertainty_percent"])
        for row in rows
        if row["source_name"] == "EMPU"
    ]
    lumi = [
        float(row["relative_uncertainty_percent"])
        for row in rows
        if row["source_name"] == "Lumi"
    ]

    summary = {
        "accepted_scope_requested": (
            "Original CMSAN-24-063 Tables 10/11 systematic target extraction; "
            "not final reproduced systematic quadrature."
        ),
        "promotion_status": PROMOTION_STATUS,
        "source_pdf": rel(SOURCE_PDF),
        "source_pdf_sha256": sha256(SOURCE_PDF),
        "extracted_text": rel(EXTRACTED_TEXT),
        "extracted_text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "csv": rel(OUT_CSV),
        "plot_png": rel(OUT_PLOT),
        "target_rows": len(rows),
        "paper_table_ids": ["Table 10", "Table 11"],
        "paper_table_source_rows": len(SOURCE_NAMES) * 2,
        "source_names_per_table": len(SOURCE_NAMES),
        "systematic_source_names_per_table": len([name for name in SOURCE_NAMES if not name.startswith("Total ")]),
        "bin_rows": 18,
        "bins_per_paper_table": 9,
        "total_systematic_rows": len(total_sys),
        "total_statistical_rows": len(total_stat),
        "empu_rows": len(empu),
        "empu_unique_percent": sorted(set(empu)),
        "lumi_rows": len(lumi),
        "lumi_unique_percent": sorted(set(lumi)),
        "max_total_systematic_percent": max(total_sys),
        "min_total_systematic_percent": min(total_sys),
        "max_total_statistical_percent": max(total_stat),
        "min_total_statistical_percent": min(total_stat),
        "gammaN_total_systematic_first_bin_percent": values_for(rows, "gammaN", "Total Sys")[0],
        "Ngamma_total_systematic_first_bin_percent": values_for(rows, "Ngamma", "Total Sys")[0],
        "source_sha256": {
            "target_csv": sha256(OUT_CSV),
            "dashboard_png": sha256(OUT_PLOT),
        },
    }
    return summary


def main() -> None:
    if not SOURCE_PDF.exists():
        raise FileNotFoundError(SOURCE_PDF)
    text = extract_text()
    rows = parse_table(text, "Table 10") + parse_table(text, "Table 11")
    if len(rows) != 396:
        raise ValueError(f"Expected 396 target rows, got {len(rows)}")
    if values_for(rows, "gammaN", "Total Sys")[0] != 27.41:
        raise ValueError("Table 10 first total systematic target changed")
    if values_for(rows, "Ngamma", "Total Sys")[0] != 28.05:
        raise ValueError("Table 11 first total systematic target changed")
    if sorted(set(values_for(rows, "gammaN", "EMPU") + values_for(rows, "Ngamma", "EMPU"))) != [4.35]:
        raise ValueError("EMPU target value changed from 4.35 percent")
    write_csv(OUT_CSV, rows)
    make_plot(rows)
    summary = build_summary(rows, text)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
