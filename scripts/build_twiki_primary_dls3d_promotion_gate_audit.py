#!/usr/bin/env python3
"""Build a read-only promotion-gate audit for Twiki-primary DLS3D prompt fractions."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"

FIT_MODULE_PATH = WORKDIR / "scripts" / "build_final_dls3d_prompt_fraction_fit.py"
DEFAULT_FIT_CSV = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_fit_results.csv"
DEFAULT_TEMPLATE_HIST_CSV = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_template_histograms.csv"
DEFAULT_TEMPLATE_AUDIT_CSV = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_template_audit.csv"
DEFAULT_TEMPLATE_SUMMARY_JSON = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_template_summary.json"
DEFAULT_FIT_SUMMARY_JSON = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_fit_summary.json"
DEFAULT_OUT_AUDIT = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_promotion_gate_audit.csv"
DEFAULT_OUT_SUMMARY = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_promotion_gate_summary.json"

PRIMARY_OBSERVABLE = "log10_dls3d"

AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "data_signal_entries",
    "data_sideband_scaled_entries",
    "data_sideband_subtracted_entries",
    "fitted_signal_yield",
    "prompt_fraction",
    "profile_interval_low",
    "profile_interval_high",
    "prompt_fraction_rel_unc_from_profile",
    "deviance_per_ndf",
    "source_fit_status",
    "gate_status",
    "recommended_promotion_action",
    "strict_input_policy_recommendation",
    "boundary_flag",
    "systematic_policy",
    "pt_merged_prompt_fraction",
    "pt_merged_interval_low",
    "pt_merged_interval_high",
    "pt_merged_data_signal_entries",
    "pt_merged_deviance_per_ndf",
    "source_files",
    "source_sha256",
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


def fmt(value: Any) -> str:
    if value in ("", None):
        return ""
    number = float(value)
    if not math.isfinite(number):
        return ""
    return f"{number:.12g}"


def rel_unc(value: float, low: float, high: float) -> float:
    spread = max(abs(value - low), abs(high - value))
    return spread / value if value > 0.0 else 1.0


def load_fit_module() -> Any:
    spec = importlib.util.spec_from_file_location("final_dls3d_prompt_fraction_fit_for_gate", FIT_MODULE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load {FIT_MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build_pt_merged_fits(template_hist_csv: Path, template_audit_csv: Path) -> dict[str, dict[str, Any]]:
    module = load_fit_module()
    histograms = module.load_histograms(template_hist_csv)
    audit_rows = [
        row
        for row in read_csv(template_audit_csv)
        if row["observable"] == PRIMARY_OBSERVABLE
    ]
    merged: dict[str, dict[str, Any]] = {}
    for group in sorted({row["pt_range_GeV"] for row in audit_rows}):
        group_rows = [row for row in audit_rows if row["pt_range_GeV"] == group]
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
            "prompt_fraction": float(fit["prompt_fraction"]),
            "interval_low": float(fit["prompt_fraction_interval_low"]),
            "interval_high": float(fit["prompt_fraction_interval_high"]),
            "data_signal_entries": float(sum(float(row["data_signal_entries"]) for row in group_rows)),
            "sideband_scaled_entries": float(sum(float(row["data_sideband_scaled_entries"]) for row in group_rows)),
            "fitted_signal_yield": float(fit["fitted_signal_yield"]),
            "deviance_per_ndf": float(fit["deviance_per_ndf"]),
        }
    return merged


def classify(row: dict[str, str]) -> tuple[str, str, str, str, str]:
    fit_status = row["fit_status"]
    value = float(row["prompt_fraction"])
    low = float(row["prompt_fraction_interval_low"])
    high = float(row["prompt_fraction_interval_high"])
    touches_boundary = low <= 0.0005 or high >= 0.9995 or value <= 0.0005 or value >= 0.9995
    if fit_status == "final_source_prompt_fraction_fit_available" and not touches_boundary:
        return (
            "ready_after_physics_review",
            "promote_direct_fit_value",
            "strict promotion candidate: direct Twiki-primary DLS3D fit",
            "false",
            "Use profile interval as bin-level prompt-fraction uncertainty.",
        )
    if fit_status == "final_source_prompt_fraction_fit_available":
        return (
            "ready_with_boundary_caution",
            "promote_direct_fit_value_with_boundary_flag",
            "strict promotion candidate with boundary/profile-interval caveat",
            "true",
            "Treat boundary touch as a shape-model systematic or compare with pT-merged fallback.",
        )
    if fit_status == "boundary_statistics_limited_final_source_fit":
        return (
            "review_required_boundary_fit",
            "promote_only_with_explicit_boundary_policy",
            "do not silently replace strict inputs; require boundary/systematic policy",
            "true",
            "Use profile interval, pT-merged fallback, and boundary alternative in systematic envelope.",
        )
    return (
        "blocked_or_unclassified",
        "do_not_promote_without_review",
        "not ready for strict input",
        "true",
        "Investigate fit status before promotion.",
    )


def build_audit(
    *,
    fit_csv: Path,
    template_hist_csv: Path,
    template_audit_csv: Path,
    template_summary_json: Path,
    fit_summary_json: Path,
    out_audit: Path,
    out_summary: Path,
) -> dict[str, Any]:
    rows = [row for row in read_csv(fit_csv) if row["observable"] == PRIMARY_OBSERVABLE]
    merged = build_pt_merged_fits(template_hist_csv, template_audit_csv)
    sources = [fit_csv, template_hist_csv, template_audit_csv, template_summary_json, fit_summary_json]
    source_files = "; ".join(rel(path) for path in sources if path.exists())
    source_hash = "; ".join(sha256(path) for path in sources if path.exists())

    audit_rows: list[dict[str, Any]] = []
    for row in rows:
        gate, action, strict_policy, boundary_flag, syst_policy = classify(row)
        group = merged.get(row["pt_range_GeV"], {})
        value = float(row["prompt_fraction"])
        low = float(row["prompt_fraction_interval_low"])
        high = float(row["prompt_fraction_interval_high"])
        audit_rows.append(
            {
                "bin_id": row["bin_id"],
                "topology": row["topology"],
                "photon_direction_label": row["photon_direction_label"],
                "pt_range_GeV": row["pt_range_GeV"],
                "y_range": row["y_range"],
                "data_signal_entries": row["data_signal_entries"],
                "data_sideband_scaled_entries": row["data_sideband_scaled_entries"],
                "data_sideband_subtracted_entries": row["data_sideband_subtracted_entries"],
                "fitted_signal_yield": row["fitted_signal_yield"],
                "prompt_fraction": row["prompt_fraction"],
                "profile_interval_low": row["prompt_fraction_interval_low"],
                "profile_interval_high": row["prompt_fraction_interval_high"],
                "prompt_fraction_rel_unc_from_profile": fmt(rel_unc(value, low, high)),
                "deviance_per_ndf": row["deviance_per_ndf"],
                "source_fit_status": row["fit_status"],
                "gate_status": gate,
                "recommended_promotion_action": action,
                "strict_input_policy_recommendation": strict_policy,
                "boundary_flag": boundary_flag,
                "systematic_policy": syst_policy,
                "pt_merged_prompt_fraction": fmt(group.get("prompt_fraction", "")),
                "pt_merged_interval_low": fmt(group.get("interval_low", "")),
                "pt_merged_interval_high": fmt(group.get("interval_high", "")),
                "pt_merged_data_signal_entries": fmt(group.get("data_signal_entries", "")),
                "pt_merged_deviance_per_ndf": fmt(group.get("deviance_per_ndf", "")),
                "source_files": source_files,
                "source_sha256": source_hash,
                "next_action": (
                    "Review boundary/systematic policy, then optionally run a separate strict-input "
                    "promotion step and recompute cross sections."
                ),
            }
        )

    write_csv(out_audit, audit_rows, AUDIT_COLUMNS)
    status_counts = Counter(row["gate_status"] for row in audit_rows)
    action_counts = Counter(row["recommended_promotion_action"] for row in audit_rows)
    fit_counts = Counter(row["source_fit_status"] for row in audit_rows)
    template_summary = json.loads(template_summary_json.read_text()) if template_summary_json.exists() else {}
    fit_summary = json.loads(fit_summary_json.read_text()) if fit_summary_json.exists() else {}
    summary = {
        "status": "twiki_primary_dls3d_prompt_fraction_promotion_gate_ready",
        "scope": "read-only promotion audit; strict correction inputs are not modified",
        "total_bins": len(audit_rows),
        "ordinary_fit_available_bins": fit_counts["final_source_prompt_fraction_fit_available"],
        "boundary_statistics_limited_bins": fit_counts["boundary_statistics_limited_final_source_fit"],
        "gate_status_counts": dict(sorted(status_counts.items())),
        "recommended_action_counts": dict(sorted(action_counts.items())),
        "strict_promotion_candidate_bins": sum(
            row["gate_status"] in {"ready_after_physics_review", "ready_with_boundary_caution"}
            for row in audit_rows
        ),
        "boundary_policy_required_bins": sum(row["boundary_flag"] == "true" for row in audit_rows),
        "data_signal_entries_total": template_summary.get("data_signal_entries_total"),
        "data_nonzero_signal_bins": template_summary.get("data_nonzero_signal_bins"),
        "template_status": template_summary.get("status"),
        "fit_status": fit_summary.get("status"),
        "pt_merged_prompt_fractions": merged,
        "recommended_next_step": (
            "If accepted, run a separate promotion step that writes direct Twiki-primary DLS3D values "
            "for non-boundary bins and either flagged direct or pT-merged/profile-envelope values for boundary bins."
        ),
        "outputs": {
            "audit_csv": rel(out_audit),
            "audit_csv_sha256": sha256(out_audit),
            "summary_json": rel(out_summary),
        },
        "sources": {
            "source_files": source_files,
            "source_sha256": source_hash,
        },
    }
    write_json(out_summary, summary)
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit-csv", type=Path, default=DEFAULT_FIT_CSV)
    parser.add_argument("--template-hist-csv", type=Path, default=DEFAULT_TEMPLATE_HIST_CSV)
    parser.add_argument("--template-audit-csv", type=Path, default=DEFAULT_TEMPLATE_AUDIT_CSV)
    parser.add_argument("--template-summary-json", type=Path, default=DEFAULT_TEMPLATE_SUMMARY_JSON)
    parser.add_argument("--fit-summary-json", type=Path, default=DEFAULT_FIT_SUMMARY_JSON)
    parser.add_argument("--out-audit", type=Path, default=DEFAULT_OUT_AUDIT)
    parser.add_argument("--out-summary", type=Path, default=DEFAULT_OUT_SUMMARY)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = build_audit(
        fit_csv=args.fit_csv,
        template_hist_csv=args.template_hist_csv,
        template_audit_csv=args.template_audit_csv,
        template_summary_json=args.template_summary_json,
        fit_summary_json=args.fit_summary_json,
        out_audit=args.out_audit,
        out_summary=args.out_summary,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
