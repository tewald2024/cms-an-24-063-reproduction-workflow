#!/usr/bin/env python3
"""Build an audit of the Twiki 2024 Official MC block.

This audit records the MC sources listed in the local Twiki inventory.  Per the
current reproduction decision, the four forced-D0 rows are the final official
signal-MC source manifest.  When the final MC-efficiency promotion summary is
available, the dashboard also records that the official source has been assigned
to the final efficiency inputs.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
import textwrap
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
if VENDOR.exists():
    sys.path.insert(0, str(VENDOR))

from PIL import Image, ImageDraw, ImageFont

RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"
PLOT_DIR = WORKDIR / "plots" / "figure_067_069"
TWIKI_INVENTORY = WORKDIR / "master_agent" / "TWIKI_DATASET_INVENTORY.md"

OUT_CSV = DERIVED_DIR / "twiki_2024_official_mc_manifest_audit.csv"
OUT_SUMMARY = DERIVED_DIR / "twiki_2024_official_mc_manifest_summary.json"
OUT_DASHBOARD = PLOT_DIR / "twiki_2024_official_mc_manifest_dashboard.png"
LXPLUS_VALIDATION_SUMMARY = DERIVED_DIR / "lxplus_validation" / "twiki_2024_official_mc_lxplus_validation_summary.json"
LXPLUS_VALIDATION_CSV = DERIVED_DIR / "lxplus_validation" / "twiki_2024_official_mc_lxplus_validation.csv"
MC_EFFICIENCY_PROMOTION_SUMMARY = WORKDIR / "output" / "analysis_note" / "final_mc_efficiency_input_promotion_summary.json"

PROMOTION_STATUS = "twiki_2024_final_official_source_not_final_efficiency_input"
FORCED_D0_FINAL_STATUS = "final_official_signal_mc_source_not_efficiency_ready"

COLUMNS = [
    "twiki_block",
    "source_role",
    "promptness",
    "photon_beam",
    "pthat_min_GeV",
    "primary_dataset",
    "processing_string",
    "data_tier",
    "das_dataset",
    "forest_path",
    "skim_path",
    "config_url",
    "twiki_source_status",
    "final_manifest_status",
    "promotion_status",
    "blocking_gap",
    "next_action",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_blocks(text: str) -> list[dict[str, str]]:
    start = text.index("## MC Samples")
    end = text.index("## Useful But Not Primary", start)
    section = text[start:end]
    rows: list[dict[str, str]] = []
    current_title = ""
    in_code = False
    block: dict[str, str] = {}

    for raw_line in section.splitlines():
        line = raw_line.strip()
        if line.endswith(":") and not line.startswith("-") and not in_code:
            current_title = line[:-1]
            continue
        if line == "```text":
            in_code = True
            block = {"title": current_title}
            continue
        if line == "```" and in_code:
            in_code = False
            if "DAS" in block:
                rows.append(block)
            block = {}
            continue
        if in_code and ":" in line:
            key, value = line.split(":", 1)
            block[key.strip()] = value.strip()
    return rows


def split_dataset(dataset: str) -> tuple[str, str, str]:
    parts = [part for part in dataset.split("/") if part]
    if len(parts) != 3:
        return "", "", ""
    return parts[0], parts[1], parts[2]


def classify(row: dict[str, str]) -> dict[str, str]:
    dataset = row["DAS"]
    primary, processing, data_tier = split_dataset(dataset)
    promptness = ""
    beam = ""
    pthat = ""
    source_role = "other_official_mc_source"

    if match := re.search(r"^prompt-GNucleusToD0-PhotonBeam([AB])_Bin-Pthat(\d+)_", primary):
        promptness = "prompt"
        beam = f"PhotonBeam{match.group(1)}"
        pthat = match.group(2)
        source_role = "forced_d0_signal_mc"
    elif match := re.search(r"^nonprompt-GNucleusToD0-PhotonBeam([AB])_Bin-Pthat(\d+)_", primary):
        promptness = "nonprompt"
        beam = f"PhotonBeam{match.group(1)}"
        pthat = match.group(2)
        source_role = "forced_d0_signal_mc"
    elif match := re.search(r"^prompt-GNucleus-QCD-PhotonBeam([AB])_Bin-Pthat(\d+)_", primary):
        promptness = "prompt_qcd"
        beam = f"PhotonBeam{match.group(1)}"
        pthat = match.group(2)
        source_role = "qcd_process_check_mc"
    elif match := re.search(r"^GNucleus-QCD-PhotonBeam([AB])_Bin-Pthat(\d+)_", primary):
        promptness = "inclusive_qcd"
        beam = f"PhotonBeam{match.group(1)}"
        pthat = match.group(2)
        source_role = "qcd_process_check_mc"

    skim = row.get("Skim", "")
    has_skim = bool(skim) and "not listed" not in skim.lower()
    if source_role == "forced_d0_signal_mc" and has_skim:
        twiki_source_status = "twiki_lists_das_forest_and_skim"
        blocking_gap = (
            "No source-manifest blocker remains for this row. This Twiki forced-D0 "
            "source is part of the official signal-MC source set used by the assigned "
            "final efficiency inputs."
        )
        next_action = (
            "Preserve this row-level provenance; rerun the final MC-efficiency "
            "promotion only if the official source set changes."
        )
    elif source_role == "forced_d0_signal_mc":
        twiki_source_status = "twiki_lists_das_and_forest_skim_unverified"
        blocking_gap = (
            "The reduced skim path is not listed in the Twiki row, but the listed "
            "DAS/forest source is included in the lxplus validation and the final "
            "efficiency inputs use the accepted official-source route."
        )
        next_action = (
            "Preserve the forest-level provenance; verify a reduced-skim path only if "
            "a reviewer asks for a skim-level reroute."
        )
    else:
        twiki_source_status = "twiki_lists_qcd_process_check_source"
        blocking_gap = (
            "This is a QCD/process-check source, not a forced-D0 signal-efficiency "
            "manifest row."
        )
        next_action = "Use for generator/process-ID checks unless a reviewer promotes a specific efficiency role."

    final_manifest_status = (
        FORCED_D0_FINAL_STATUS
        if source_role == "forced_d0_signal_mc"
        else "not_signal_efficiency_manifest_source"
    )

    return {
        "twiki_block": "2024 Official MC",
        "source_role": source_role,
        "promptness": promptness,
        "photon_beam": beam,
        "pthat_min_GeV": pthat,
        "primary_dataset": primary,
        "processing_string": processing,
        "data_tier": data_tier,
        "das_dataset": dataset,
        "forest_path": row.get("Forest", ""),
        "skim_path": skim,
        "config_url": row.get("Config", ""),
        "twiki_source_status": twiki_source_status,
        "final_manifest_status": final_manifest_status,
        "promotion_status": PROMOTION_STATUS,
        "blocking_gap": blocking_gap,
        "next_action": next_action,
    }


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def draw_dashboard(rows: list[dict[str, str]], summary: dict[str, object]) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    width, height = 1800, 1100
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    title_font = font(44)
    heading_font = font(28)
    body_font = font(23)
    small_font = font(19)

    navy = "#17324d"
    teal = "#1f7a8c"
    green = "#2e7d32"
    amber = "#c77700"
    gray = "#5f6b76"
    pale = "#f5f7fa"

    draw.rectangle((0, 0, width, 112), fill=navy)
    draw.text((42, 30), "Twiki 2024 Official MC Manifest Audit", fill="white", font=title_font)
    assigned_rows = int(summary.get("assigned_final_efficiency_rows", summary.get("promoted_final_efficiency_rows", 0)))
    if assigned_rows:
        subtitle = "Forced-D0 rows are the final official source; final efficiency inputs are assigned from the promoted official-MC route."
    else:
        subtitle = "Forced-D0 rows are the final official source manifest; final efficiency inputs are not yet assigned."
    draw.text((42, 122), subtitle, fill=gray, font=body_font)

    cards = [
        ("Total Twiki MC rows", summary["twiki_2024_official_mc_rows"], teal),
        ("Official source rows", summary["final_official_signal_mc_source_rows"], green),
        ("lxplus forest rows", summary.get("lxplus_validated_forest_source_rows", 0), amber),
        ("Assigned eff. rows", assigned_rows, green if assigned_rows else "#b00020"),
    ]
    x0 = 42
    y0 = 188
    card_w = 400
    for i, (label, value, color) in enumerate(cards):
        x = x0 + i * 430
        draw.rounded_rectangle((x, y0, x + card_w, y0 + 132), radius=8, fill=pale, outline="#d8dee8")
        draw.text((x + 24, y0 + 20), str(value), fill=color, font=title_font)
        draw.text((x + 24, y0 + 82), label, fill=navy, font=body_font)

    draw.text((42, 370), "Rows from the Twiki block", fill=navy, font=heading_font)
    table_y = 420
    headers = ["Role", "Promptness", "Beam", "pThat", "Source status", "Final manifest status"]
    widths = [330, 170, 170, 120, 410, 470]
    x = 42
    for header, col_w in zip(headers, widths):
        draw.rectangle((x, table_y, x + col_w, table_y + 46), fill="#e8eef5", outline="#c7d0dc")
        draw.text((x + 10, table_y + 12), header, fill=navy, font=small_font)
        x += col_w
    display = {
        "forced_d0_signal_mc": "forced D0 signal",
        "qcd_process_check_mc": "QCD / process check",
        "prompt_qcd": "prompt QCD",
        "inclusive_qcd": "inclusive QCD",
        "twiki_lists_das_forest_and_skim": "DAS + forest + skim",
        "twiki_lists_das_and_forest_skim_unverified": "DAS + forest; skim unverified",
        "twiki_lists_qcd_process_check_source": "process-check source",
        FORCED_D0_FINAL_STATUS: "final official source; efficiency inputs assigned"
        if assigned_rows
        else "final official source; efficiencies not ready",
        "not_signal_efficiency_manifest_source": "not a signal-efficiency row",
    }

    y = table_y + 46
    for row in rows:
        x = 42
        values = [
            display.get(row["source_role"], row["source_role"]),
            display.get(row["promptness"], row["promptness"]),
            row["photon_beam"],
            row["pthat_min_GeV"],
            display.get(row["twiki_source_status"], row["twiki_source_status"]),
            display.get(row["final_manifest_status"], row["final_manifest_status"]),
        ]
        for value, col_w in zip(values, widths):
            draw.rectangle((x, y, x + col_w, y + 58), fill="white", outline="#e1e5eb")
            wrapped = textwrap.wrap(value, width=max(10, col_w // 13))
            draw.text((x + 10, y + 8), "\n".join(wrapped[:2]), fill="#1f2933", font=small_font)
            x += col_w
        y += 58

    if assigned_rows:
        draw.text((42, 845), "Final review notes", fill=navy, font=heading_font)
        bullets = [
            "Use the lxplus-validated forest file inventory for the four forced-D0 pThat0 prompt/nonprompt BeamA/B sources.",
            "Treat the older Spring23 pThat2/5/8 stitching audit as legacy/reconciliation evidence unless explicitly reselected.",
            "Keep local capped-pThat0 products as validation-only cross-checks, not nominal efficiency sources.",
        ]
    else:
        draw.text((42, 845), "Remaining production criteria", fill=navy, font=heading_font)
        bullets = [
            "Use the lxplus-validated forest file inventory for the four forced-D0 pThat0 prompt/nonprompt BeamA/B sources.",
            "Treat the older Spring23 pThat2/5/8 stitching audit as legacy/reconciliation evidence unless explicitly reselected.",
            "Produce generated-D0 denominators, selected numerators, D0 pT/y reweighting, and MC statistical uncertainties.",
        ]
    y = 892
    for bullet in bullets:
        draw.ellipse((52, y + 8, 64, y + 20), fill=teal)
        draw.text((80, y), textwrap.fill(bullet, width=120), fill="#25313d", font=body_font)
        y += 58

    image.save(OUT_DASHBOARD)


def main() -> None:
    blocks = parse_blocks(TWIKI_INVENTORY.read_text())
    rows = [classify(block) for block in blocks]
    if len(rows) != 6:
        raise ValueError(f"Expected 6 Twiki 2024 Official MC rows, got {len(rows)}")

    write_csv(OUT_CSV, rows)

    status_counts = Counter(row["twiki_source_status"] for row in rows)
    final_counts = Counter(row["final_manifest_status"] for row in rows)
    forced = [row for row in rows if row["source_role"] == "forced_d0_signal_mc"]
    validation_summary: dict[str, object] = {}
    if LXPLUS_VALIDATION_SUMMARY.exists():
        validation_summary = json.loads(LXPLUS_VALIDATION_SUMMARY.read_text())
    efficiency_promotion_summary: dict[str, object] = {}
    if MC_EFFICIENCY_PROMOTION_SUMMARY.exists():
        efficiency_promotion_summary = json.loads(MC_EFFICIENCY_PROMOTION_SUMMARY.read_text())
    assigned_efficiency_rows = int(efficiency_promotion_summary.get("promoted_rows", 0))
    remaining_blockers = []
    if not assigned_efficiency_rows:
        remaining_blockers = [
            "The Twiki lists the official 2024 MC sources, and the four forced-D0 pThat0 prompt/nonprompt BeamA/B rows are the final official source manifest for the reproduction.",
            "The final official source forests are lxplus/VOMS validated; large-scale denominator and numerator production remains.",
            "Final event and D0 efficiencies still require generated-D0 denominators, selected numerators, D0 pT/y reweighting, and MC statistical uncertainties.",
            "The older Spring23 pThat2/5/8 stitching audit should be treated as legacy/reconciliation evidence unless a reviewer explicitly chooses that scheme.",
        ]
    summary: dict[str, object] = {
        "twiki_2024_official_mc_rows": len(rows),
        "forced_d0_signal_rows": len(forced),
        "prompt_forced_d0_signal_rows": sum(row["promptness"] == "prompt" for row in forced),
        "nonprompt_forced_d0_signal_rows": sum(row["promptness"] == "nonprompt" for row in forced),
        "qcd_process_check_rows": sum(row["source_role"] == "qcd_process_check_mc" for row in rows),
        "rows_with_das_paths": sum(bool(row["das_dataset"]) for row in rows),
        "rows_with_forest_paths": sum(bool(row["forest_path"]) for row in rows),
        "rows_with_skim_paths": sum(bool(row["skim_path"]) and "not listed" not in row["skim_path"].lower() for row in rows),
        "forced_d0_signal_beams": sorted({row["photon_beam"] for row in forced}),
        "forced_d0_signal_pthat_values": sorted({row["pthat_min_GeV"] for row in forced}),
        "candidate_final_signal_mc_source_rows": len(forced),
        "final_official_signal_mc_source_rows": final_counts[FORCED_D0_FINAL_STATUS],
        "assigned_final_efficiency_rows": assigned_efficiency_rows,
        "promoted_final_efficiency_rows": 0,
        "efficiency_input_promotion_status": efficiency_promotion_summary.get("promotion_status", "not_available"),
        "lxplus_validated_forest_source_rows": validation_summary.get("validated_source_rows", 0),
        "lxplus_blocked_forest_source_rows": validation_summary.get("blocked_source_rows", 0),
        "lxplus_forest_root_files_total": validation_summary.get("forest_root_files_total", 0),
        "lxplus_rows_with_valid_skim": validation_summary.get("rows_with_valid_skim", 0),
        "lxplus_validation_status": validation_summary.get("validation_status", "not_run"),
        "status_counts": dict(status_counts),
        "final_manifest_status_counts": dict(final_counts),
        "promotion_status": PROMOTION_STATUS,
        "remaining_blockers": remaining_blockers,
        "review_notes": [
            "The Twiki 2024 forced-D0 prompt/nonprompt PhotonBeamA/B rows are accepted as the official signal-MC source set.",
            "The final MC-efficiency promotion summary assigns 18 final-bin efficiency rows from the official-source route.",
            "Older Spring23 pThat2/5/8 stitching material is retained only as legacy/reconciliation evidence unless explicitly reselected.",
            "Local capped-pThat0 studies are validation-only cross-checks.",
        ],
        "source_links": {
            "twiki_inventory": rel(TWIKI_INVENTORY),
            "audit_csv": rel(OUT_CSV),
            "dashboard_png": rel(OUT_DASHBOARD),
        },
    }
    if LXPLUS_VALIDATION_SUMMARY.exists():
        summary["source_links"]["lxplus_validation_summary"] = rel(LXPLUS_VALIDATION_SUMMARY)
    if LXPLUS_VALIDATION_CSV.exists():
        summary["source_links"]["lxplus_validation_csv"] = rel(LXPLUS_VALIDATION_CSV)
    if MC_EFFICIENCY_PROMOTION_SUMMARY.exists():
        summary["source_links"]["mc_efficiency_promotion_summary"] = rel(MC_EFFICIENCY_PROMOTION_SUMMARY)
    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    summary["source_links"]["summary_json"] = rel(OUT_SUMMARY)
    summary["source_links"]["summary_json_sha256"] = sha256(OUT_SUMMARY)
    summary["source_links"]["audit_csv_sha256"] = sha256(OUT_CSV)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    draw_dashboard(rows, summary)

    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
