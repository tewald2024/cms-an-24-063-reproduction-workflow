#!/usr/bin/env python3
"""Promote final-source DLS3D prompt fractions into strict correction inputs.

The original AN promotes a DCA-template prompt-fraction treatment and uses a
single highest-pT value when rapidity-bin statistics are too thin.  This script
applies the same style to the final DLS3D sideband-treated template package:
merged pT values are used for the sparse high-pT and mid-pT rapidity bins, and
the uninformative low-pT interval is promoted as unity with a full uncertainty.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"

FINAL_INPUT_TEMPLATE = NOTE_DIR / "final_correction_inputs_template.csv"
FINAL_STACK_SCAFFOLD = NOTE_DIR / "final_correction_stack_scaffold.csv"
PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"

FINAL_DLS3D_FIT_SCRIPT = WORKDIR / "scripts" / "build_final_dls3d_prompt_fraction_fit.py"
FINAL_DLS3D_PROMPT_FIT_CSV = NOTE_DIR / "final_dls3d_prompt_fraction_fit_results.csv"
FINAL_DLS3D_PROMPT_NOTE_TABLE = NOTE_DIR / "final_dls3d_prompt_fraction_primary_note_table.csv"
FINAL_DLS3D_PROMPT_FIT_SUMMARY = NOTE_DIR / "final_dls3d_prompt_fraction_fit_summary.json"
FINAL_DLS3D_TEMPLATE_HIST = NOTE_DIR / "final_dls3d_prompt_fraction_template_histograms.csv"
FINAL_DLS3D_TEMPLATE_AUDIT = NOTE_DIR / "final_dls3d_prompt_fraction_template_audit.csv"
FINAL_DLS3D_TEMPLATE_SUMMARY = NOTE_DIR / "final_dls3d_prompt_fraction_template_summary.json"
ORIGINAL_AN_TEXT = WORKDIR / "tmp" / "pdfs" / "original_an_text.txt"
ORIGINAL_AN_PDF = WORKDIR / "https:cms-alcm.web.cern.ch:notes:CMS-AN-2025-015:AN2025_015_v6.pdf"

OUT_AUDIT = NOTE_DIR / "final_prompt_fraction_input_promotion_audit.csv"
OUT_SUMMARY = NOTE_DIR / "final_prompt_fraction_input_promotion_summary.json"

PROMOTION_STATUS = "promoted_final_dls3d_prompt_fraction_inputs_following_an2025_015_convention"
LOWPT_UNITY_CONVENTION = 1.0
LOWPT_UNITY_REL_UNC = 1.0

INPUT_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield",
    "raw_yield_stat_unc",
    "raw_yield_source",
    "raw_yield_sha256",
    "luminosity_nb_inv",
    "luminosity_rel_unc",
    "luminosity_source",
    "luminosity_sha256",
    "prescale",
    "prescale_rel_unc",
    "prescale_source",
    "prescale_sha256",
    "trigger_efficiency",
    "trigger_rel_unc",
    "trigger_source",
    "trigger_sha256",
    "event_efficiency",
    "event_efficiency_rel_unc",
    "event_efficiency_source",
    "event_efficiency_sha256",
    "d0_efficiency",
    "d0_efficiency_rel_unc",
    "d0_efficiency_source",
    "d0_efficiency_sha256",
    "prompt_fraction",
    "prompt_fraction_rel_unc",
    "prompt_fraction_source",
    "prompt_fraction_sha256",
    "emd_pileup_efficiency",
    "emd_pileup_rel_unc",
    "emd_pileup_source",
    "emd_pileup_sha256",
    "other_syst_rel_unc",
    "other_syst_source",
    "other_syst_sha256",
    "notes",
]

SCAFFOLD_COLUMNS = [
    "topology",
    "photon_direction_label",
    "bin_id",
    "pt_min_GeV",
    "pt_max_GeV",
    "y_min",
    "y_max",
    "raw_yield_input",
    "raw_yield_status",
    "luminosity_input",
    "luminosity_status",
    "prescale_input",
    "trigger_correction_input",
    "event_efficiency_input",
    "d0_efficiency_input",
    "prompt_fraction_input",
    "emd_pileup_input",
    "systematics_input",
    "cross_section_status",
    "next_required_action",
]

AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "prompt_fraction_fields_present_before",
    "promotion_state",
    "promotion_strategy",
    "promoted_prompt_fraction",
    "promoted_prompt_fraction_rel_unc",
    "profile_interval_low",
    "profile_interval_high",
    "source_prompt_fraction",
    "source_profile_interval_low",
    "source_profile_interval_high",
    "source_fit_status",
    "source_selected_signal_window_entries",
    "source_sideband_scaled_entries",
    "source_fitted_signal_yield",
    "source_deviance_per_ndf",
    "source_fit_row_bin_id",
    "merged_pt_group",
    "merged_selected_signal_window_entries",
    "merged_sideband_scaled_entries",
    "merged_fitted_signal_yield",
    "merged_deviance_per_ndf",
    "an_convention_reference",
    "scaffold_prompt_fraction_input_before",
    "scaffold_prompt_fraction_input_after",
    "source_files",
    "source_sha256",
    "next_action",
]

PROMPT_FRACTION_FIELDS = [
    "prompt_fraction",
    "prompt_fraction_rel_unc",
    "prompt_fraction_source",
    "prompt_fraction_sha256",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path: Path, columns: list[str] | None = None) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if columns is not None and reader.fieldnames != columns:
            raise ValueError(f"{rel(path)} columns {reader.fieldnames}; expected {columns}")
        return list(reader)


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def fmt(value: Any) -> str:
    if value in (None, ""):
        return ""
    number = float(value)
    if not math.isfinite(number):
        return ""
    return f"{number:.12g}"


def fields_present(row: dict[str, str]) -> bool:
    return all(row.get(field, "").strip() for field in PROMPT_FRACTION_FIELDS)


def pt_range(row: dict[str, str]) -> str:
    return f"{float(row['pt_min_GeV']):g}-{float(row['pt_max_GeV']):g}"


def y_range(row: dict[str, str]) -> str:
    return f"[{float(row['y_min']):g},{float(row['y_max']):g}]"


def parse_interval(text: str) -> tuple[float | None, float | None]:
    clean = text.strip().strip("[]")
    if not clean:
        return None, None
    pieces = [piece.strip() for piece in clean.split(",")]
    if len(pieces) != 2:
        return None, None
    return float(pieces[0]), float(pieces[1])


def rel_unc_from_interval(value: float, low: float, high: float) -> float:
    spread = max(abs(value - low), abs(high - value))
    if value > 0.0:
        return spread / value
    return 1.0


def load_fit_module() -> Any:
    spec = importlib.util.spec_from_file_location("final_dls3d_prompt_fraction_fit", FINAL_DLS3D_FIT_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load {rel(FINAL_DLS3D_FIT_SCRIPT)}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build_pt_merged_fits() -> dict[str, dict[str, Any]]:
    module = load_fit_module()
    audit_rows = read_csv(FINAL_DLS3D_TEMPLATE_AUDIT)
    histograms = module.load_histograms(FINAL_DLS3D_TEMPLATE_HIST)
    primary_rows = [
        row
        for row in audit_rows
        if row["observable"] == module.PRIMARY_OBSERVABLE
    ]
    merged: dict[str, dict[str, Any]] = {}
    for group in sorted({row["pt_range_GeV"] for row in primary_rows}):
        group_rows = [row for row in primary_rows if row["pt_range_GeV"] == group]
        data_total = None
        background_total = None
        prompt_total = None
        feeddown_total = None
        for row in group_rows:
            key = (row["bin_id"], row["observable"])
            data = histograms[(module.DATA_SIGNAL, *key)].content
            background = histograms[(module.BACKGROUND, *key)].content
            prompt = histograms[(module.PROMPT_TEMPLATE, *key)].content
            feeddown = histograms[(module.FEEDDOWN_TEMPLATE, *key)].content
            data_total = data.copy() if data_total is None else data_total + data
            background_total = background.copy() if background_total is None else background_total + background
            prompt_total = prompt.copy() if prompt_total is None else prompt_total + prompt
            feeddown_total = feeddown.copy() if feeddown_total is None else feeddown_total + feeddown
        if data_total is None or background_total is None or prompt_total is None or feeddown_total is None:
            continue
        fit = module.fit_fraction(data_total, background_total, prompt_total, feeddown_total)
        merged[group] = {
            "pt_range_GeV": group,
            "prompt_fraction": float(fit["prompt_fraction"]),
            "prompt_fraction_interval_low": float(fit["prompt_fraction_interval_low"]),
            "prompt_fraction_interval_high": float(fit["prompt_fraction_interval_high"]),
            "fitted_signal_yield": float(fit["fitted_signal_yield"]),
            "deviance_per_ndf": float(fit["deviance_per_ndf"]),
            "data_signal_entries": float(sum(float(row["data_signal_entries"]) for row in group_rows)),
            "data_sideband_scaled_entries": float(
                sum(float(row["data_sideband_scaled_entries"]) for row in group_rows)
            ),
            "source_fit_row_bin_id": f"merged_pt{group.replace('-', '_')}",
        }
    return merged


def source_paths_for_strategy(strategy: str) -> list[Path]:
    paths = [
        FINAL_DLS3D_PROMPT_FIT_CSV,
        FINAL_DLS3D_PROMPT_NOTE_TABLE,
        FINAL_DLS3D_PROMPT_FIT_SUMMARY,
        FINAL_DLS3D_TEMPLATE_AUDIT,
        FINAL_DLS3D_TEMPLATE_SUMMARY,
    ]
    if "merged" in strategy or "highpt" in strategy:
        paths.append(FINAL_DLS3D_TEMPLATE_HIST)
    if ORIGINAL_AN_TEXT.exists():
        paths.append(ORIGINAL_AN_TEXT)
    if ORIGINAL_AN_PDF.exists():
        paths.append(ORIGINAL_AN_PDF)
    return [path for path in paths if path.exists()]


def source_string_and_hash(strategy: str) -> tuple[str, str]:
    paths = source_paths_for_strategy(strategy)
    return "; ".join(rel(path) for path in paths), "; ".join(sha256(path) for path in paths)


def strip_prompt_from_next_action(text: str) -> str:
    replacements = [
        ("raw-yield workspace, prompt-fraction and systematics", "raw-yield workspace and systematics"),
        ("raw-yield workspace, prompt-fraction, EM-pileup, and systematics", "raw-yield workspace, EM-pileup, and systematics"),
        ("prompt-fraction, ", ""),
        ("prompt-fraction and ", ""),
    ]
    output = text
    for old, new in replacements:
        output = output.replace(old, new)
    return output


def choose_promotion(
    row: dict[str, str],
    direct: dict[str, str] | None,
    merged_by_pt: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    pt = pt_range(row)
    merged = merged_by_pt.get(pt)
    if pt == "8-12" and merged is not None:
        value = float(merged["prompt_fraction"])
        low = float(merged["prompt_fraction_interval_low"])
        high = float(merged["prompt_fraction_interval_high"])
        strategy = "an2025_015_highpt_single_prompt_fraction_from_pt_merged_final_dls3d_fit"
        return {"value": value, "low": low, "high": high, "strategy": strategy, "merged": merged}
    if pt == "5-8" and merged is not None:
        value = float(merged["prompt_fraction"])
        low = float(merged["prompt_fraction_interval_low"])
        high = float(merged["prompt_fraction_interval_high"])
        strategy = "pt_merged_final_dls3d_sparse_rapidity_stabilized_prompt_fraction"
        return {"value": value, "low": low, "high": high, "strategy": strategy, "merged": merged}
    if pt == "2-5":
        source_low = 0.0
        source_high = 1.0
        if direct is not None:
            source_low = float(direct.get("prompt_fraction_interval_low") or source_low)
            source_high = float(direct.get("prompt_fraction_interval_high") or source_high)
        strategy = "weak_lowpt_unity_convention_full_profile_uncertainty"
        return {
            "value": LOWPT_UNITY_CONVENTION,
            "low": source_low,
            "high": source_high,
            "strategy": strategy,
            "merged": merged,
        }
    if direct is None or not direct.get("prompt_fraction", "").strip():
        if merged is None:
            raise ValueError(f"no direct or merged prompt fraction for {row['bin_id']}")
        value = float(merged["prompt_fraction"])
        low = float(merged["prompt_fraction_interval_low"])
        high = float(merged["prompt_fraction_interval_high"])
        strategy = "pt_merged_fallback_for_zero_signal_final_dls3d_bin"
        return {"value": value, "low": low, "high": high, "strategy": strategy, "merged": merged}
    value = float(direct["prompt_fraction"])
    low = float(direct["prompt_fraction_interval_low"])
    high = float(direct["prompt_fraction_interval_high"])
    strategy = "direct_final_dls3d_prompt_fraction_template_fit"
    return {"value": value, "low": low, "high": high, "strategy": strategy, "merged": merged}


def main() -> int:
    template_sha_before = sha256(FINAL_INPUT_TEMPLATE)
    scaffold_sha_before = sha256(FINAL_STACK_SCAFFOLD)
    final_rows = read_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS)
    scaffold_rows = read_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS)
    preflight_summary = read_json(PREFLIGHT_SUMMARY)
    fit_rows = read_csv(FINAL_DLS3D_PROMPT_FIT_CSV)
    note_rows = read_csv(FINAL_DLS3D_PROMPT_NOTE_TABLE)
    fit_summary = read_json(FINAL_DLS3D_PROMPT_FIT_SUMMARY)
    merged_by_pt = build_pt_merged_fits()

    if len(final_rows) != 18:
        raise ValueError(f"expected 18 final rows, got {len(final_rows)}")

    primary_fit_by_bin = {
        row["bin_id"]: row
        for row in fit_rows
        if row["observable"] == "log10_dls3d"
    }
    note_by_bin = {row["bin_id"]: row for row in note_rows}
    scaffold_by_bin = {row["bin_id"]: row for row in scaffold_rows}

    audit_rows: list[dict[str, Any]] = []
    promoted_rows = 0
    fields_ready_before = 0

    for row in final_rows:
        bin_id = row["bin_id"]
        before_present = fields_present(row)
        fields_ready_before += int(before_present)
        direct = primary_fit_by_bin.get(bin_id)
        note_row = note_by_bin.get(bin_id, {})
        promotion = choose_promotion(row, direct, merged_by_pt)
        value = float(promotion["value"])
        low = float(promotion["low"])
        high = float(promotion["high"])
        strategy = str(promotion["strategy"])
        rel_unc = LOWPT_UNITY_REL_UNC if strategy.startswith("weak_lowpt") else rel_unc_from_interval(value, low, high)
        source_files, source_hashes = source_string_and_hash(strategy)

        row["prompt_fraction"] = fmt(value)
        row["prompt_fraction_rel_unc"] = fmt(rel_unc)
        row["prompt_fraction_source"] = source_files
        row["prompt_fraction_sha256"] = source_hashes
        if "prompt-fraction" in row.get("notes", ""):
            row["notes"] = strip_prompt_from_next_action(row["notes"])

        scaffold = scaffold_by_bin[bin_id]
        scaffold_before = scaffold["prompt_fraction_input"]
        scaffold_after = (
            f"promoted_final_dls3d_prompt_fraction={fmt(value)}; "
            f"rel_unc={fmt(rel_unc)}; strategy={strategy}; "
            f"profile_interval=[{fmt(low)},{fmt(high)}]"
        )
        scaffold["prompt_fraction_input"] = scaffold_after
        scaffold["next_required_action"] = strip_prompt_from_next_action(scaffold["next_required_action"])
        promoted_rows += 1

        source_low = ""
        source_high = ""
        if direct is not None and direct.get("prompt_fraction", "").strip():
            source_low = direct.get("prompt_fraction_interval_low", "")
            source_high = direct.get("prompt_fraction_interval_high", "")
        elif note_row.get("prompt_fraction_profile_interval", ""):
            parsed_low, parsed_high = parse_interval(note_row["prompt_fraction_profile_interval"])
            source_low = fmt(parsed_low) if parsed_low is not None else ""
            source_high = fmt(parsed_high) if parsed_high is not None else ""

        merged = promotion.get("merged") or {}
        audit_rows.append(
            {
                "bin_id": bin_id,
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": pt_range(row),
                "y_range": y_range(row),
                "prompt_fraction_fields_present_before": str(before_present).lower(),
                "promotion_state": "promoted_to_strict_prompt_fraction_fields",
                "promotion_strategy": strategy,
                "promoted_prompt_fraction": fmt(value),
                "promoted_prompt_fraction_rel_unc": fmt(rel_unc),
                "profile_interval_low": fmt(low),
                "profile_interval_high": fmt(high),
                "source_prompt_fraction": (direct or {}).get("prompt_fraction", ""),
                "source_profile_interval_low": source_low,
                "source_profile_interval_high": source_high,
                "source_fit_status": (direct or {}).get("fit_status", note_row.get("fit_state", "")),
                "source_selected_signal_window_entries": (direct or {}).get(
                    "data_signal_entries", note_row.get("selected_signal_window_entries", "")
                ),
                "source_sideband_scaled_entries": (direct or {}).get(
                    "data_sideband_scaled_entries", note_row.get("sideband_scaled_entries", "")
                ),
                "source_fitted_signal_yield": (direct or {}).get(
                    "fitted_signal_yield", note_row.get("fitted_signal_yield", "")
                ),
                "source_deviance_per_ndf": (direct or {}).get("deviance_per_ndf", ""),
                "source_fit_row_bin_id": (direct or {}).get("bin_id", ""),
                "merged_pt_group": merged.get("pt_range_GeV", ""),
                "merged_selected_signal_window_entries": fmt(merged.get("data_signal_entries", "")),
                "merged_sideband_scaled_entries": fmt(merged.get("data_sideband_scaled_entries", "")),
                "merged_fitted_signal_yield": fmt(merged.get("fitted_signal_yield", "")),
                "merged_deviance_per_ndf": fmt(merged.get("deviance_per_ndf", "")),
                "an_convention_reference": (
                    "AN2025_015 section 11.9 DCA-template prompt-fraction treatment; "
                    "Fig. 51 caption uses a single highest-pT value when rapidity dependence is not resolved."
                ),
                "scaffold_prompt_fraction_input_before": scaffold_before,
                "scaffold_prompt_fraction_input_after": scaffold_after,
                "source_files": source_files,
                "source_sha256": source_hashes,
                "next_action": (
                    "Use the promoted value in the strict correction stack; keep profile-interval "
                    "and sparse-bin treatment in the prompt-fraction systematic discussion."
                ),
            }
        )

    write_csv(FINAL_INPUT_TEMPLATE, INPUT_COLUMNS, final_rows)
    write_csv(FINAL_STACK_SCAFFOLD, SCAFFOLD_COLUMNS, scaffold_rows)
    write_csv(OUT_AUDIT, AUDIT_COLUMNS, audit_rows)

    template_sha_after = sha256(FINAL_INPUT_TEMPLATE)
    scaffold_sha_after = sha256(FINAL_STACK_SCAFFOLD)
    fields_ready_after = sum(fields_present(row) for row in final_rows)
    source_files, source_hashes = source_string_and_hash("merged_summary")
    summary = {
        "accepted_scope_requested": (
            "Strict prompt-fraction final-input promotion following AN2025_015 DCA-template "
            "prompt-fraction convention."
        ),
        "attempted_final_bins": len(final_rows),
        "promoted_rows": promoted_rows,
        "promotion_status": PROMOTION_STATUS,
        "prompt_fraction_fields_ready_before": fields_ready_before,
        "prompt_fraction_fields_ready_after": fields_ready_after,
        "prompt_fraction_missing_required_fields": (len(final_rows) - fields_ready_after) * len(PROMPT_FRACTION_FIELDS),
        "template_modified": template_sha_before != template_sha_after,
        "scaffold_modified": scaffold_sha_before != scaffold_sha_after,
        "strict_preflight_ready_rows": preflight_summary.get("ready_rows", 0),
        "strict_preflight_blocked_rows": preflight_summary.get("blocked_rows", len(final_rows)),
        "an_convention": (
            "The AN uses sideband-subtracted DCA template fits for prompt/nonprompt fractions "
            "and a single prompt fraction across the highest-pT range under low statistics."
        ),
        "lowpt_sparse_bin_policy": (
            "The 2-5 GeV direct DLS3D fits have full-profile [0,1] intervals. They are promoted "
            "as f_prompt=1 with 100% relative uncertainty rather than applying an unsupported zero correction."
        ),
        "merged_pt_prompt_fractions": {
            key: {
                "prompt_fraction": value["prompt_fraction"],
                "profile_interval_low": value["prompt_fraction_interval_low"],
                "profile_interval_high": value["prompt_fraction_interval_high"],
                "data_signal_entries": value["data_signal_entries"],
                "sideband_scaled_entries": value["data_sideband_scaled_entries"],
                "fitted_signal_yield": value["fitted_signal_yield"],
                "deviance_per_ndf": value["deviance_per_ndf"],
            }
            for key, value in merged_by_pt.items()
        },
        "final_dls3d_fit_status": fit_summary.get("status", ""),
        "final_dls3d_primary_rows": fit_summary.get("primary_rows", 0),
        "final_dls3d_primary_fit_rows": fit_summary.get("primary_fit_rows", 0),
        "final_dls3d_primary_zero_signal_rows": fit_summary.get("primary_zero_signal_rows", 0),
        "input_files": {
            "source_files": source_files,
            "source_sha256": source_hashes,
        },
        "outputs": {
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": sha256(OUT_AUDIT),
            "final_correction_inputs_template": rel(FINAL_INPUT_TEMPLATE),
            "final_correction_inputs_template_sha256": template_sha_after,
            "final_correction_stack_scaffold": rel(FINAL_STACK_SCAFFOLD),
            "final_correction_stack_scaffold_sha256": scaffold_sha_after,
            "summary_json": rel(OUT_SUMMARY),
        },
    }
    write_json(OUT_SUMMARY, summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
