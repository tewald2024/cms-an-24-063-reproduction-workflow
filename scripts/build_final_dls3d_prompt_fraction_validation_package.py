#!/usr/bin/env python3
"""Build the final DLS3D prompt-fraction validation package."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import median
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"

BRANCH_SUMMARY = NOTE_DIR / "final_dca_template_branch_readiness_summary.json"
BRANCH_AUDIT = NOTE_DIR / "final_dca_template_branch_readiness_audit.csv"
CONDOR_HARVEST_SUMMARY = NOTE_DIR / "final_dls3d_prompt_fraction_condor_harvest_summary.json"
TEMPLATE_SUMMARY = NOTE_DIR / "final_dls3d_prompt_fraction_template_summary.json"
TEMPLATE_AUDIT = NOTE_DIR / "final_dls3d_prompt_fraction_template_audit.csv"
TEMPLATE_HIST = NOTE_DIR / "final_dls3d_prompt_fraction_template_histograms.csv"
FIT_SUMMARY = NOTE_DIR / "final_dls3d_prompt_fraction_fit_summary.json"
FIT_RESULTS = NOTE_DIR / "final_dls3d_prompt_fraction_fit_results.csv"
NOTE_TABLE = NOTE_DIR / "final_dls3d_prompt_fraction_primary_note_table.csv"
PROMOTION_SUMMARY = NOTE_DIR / "final_prompt_fraction_input_promotion_summary.json"
PROMOTION_AUDIT = NOTE_DIR / "final_prompt_fraction_input_promotion_audit.csv"
PREFLIGHT_SUMMARY = NOTE_DIR / "final_cross_section_preflight_summary.json"

OUT_AUDIT = NOTE_DIR / "final_dls3d_prompt_fraction_validation_audit.csv"
OUT_BIN_AUDIT = NOTE_DIR / "final_dls3d_prompt_fraction_validation_bin_audit.csv"
OUT_SUMMARY = NOTE_DIR / "final_dls3d_prompt_fraction_validation_summary.json"
OUT_NOTE = NOTE_DIR / "final_dls3d_prompt_fraction_validation_note.md"
OUT_DASHBOARD = (
    WORKDIR / "plots" / "figure_050_052" / "final_dls3d_prompt_fraction_validation_dashboard.png"
)

VALIDATION_STATUS_READY = "final_dls3d_prompt_fraction_validation_ready_with_sparse_bin_policy"
VALIDATION_STATUS_BLOCKED = "blocked_final_dls3d_prompt_fraction_validation"

AUDIT_COLUMNS = [
    "gate_id",
    "gate_status",
    "evidence_state",
    "numeric_evidence",
    "evidence_artifacts",
    "policy_or_limitation",
    "next_action",
]

BIN_AUDIT_COLUMNS = [
    "bin_id",
    "topology",
    "photon_direction_label",
    "pt_range_GeV",
    "y_range",
    "observable",
    "data_signal_entries",
    "data_sideband_scaled_entries",
    "data_sideband_subtracted_entries",
    "mc_prompt_entries",
    "mc_feeddown_entries",
    "direct_prompt_fraction",
    "direct_profile_interval_low",
    "direct_profile_interval_high",
    "direct_fit_status",
    "promoted_prompt_fraction",
    "promoted_prompt_fraction_rel_unc",
    "promotion_strategy",
    "validation_status",
    "validation_note",
]


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=AUDIT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_csv_with_columns(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def as_float(text: str) -> float:
    try:
        value = float(text)
    except Exception:
        return math.nan
    return value if math.isfinite(value) else math.nan


def summarize(values: list[float]) -> dict[str, float | None]:
    finite = sorted(value for value in values if math.isfinite(value))
    if not finite:
        return {"min": None, "median": None, "max": None}
    return {"min": finite[0], "median": median(finite), "max": finite[-1]}


def artifact_list(paths: list[Path]) -> str:
    return ";".join(rel(path) for path in paths)


def primary_fit_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [row for row in rows if row["observable"] == "log10_dls3d"]


def cross_observable_differences(rows: list[dict[str, str]]) -> list[float]:
    by_key = {(row["bin_id"], row["observable"]): row for row in rows}
    out: list[float] = []
    for bin_id, obs in list(by_key):
        if obs != "log10_dls3d":
            continue
        log_row = by_key[(bin_id, "log10_dls3d")]
        raw_row = by_key.get((bin_id, "dls3d"))
        if raw_row is None:
            continue
        log_value = as_float(log_row.get("prompt_fraction", ""))
        raw_value = as_float(raw_row.get("prompt_fraction", ""))
        if math.isfinite(log_value) and math.isfinite(raw_value):
            out.append(abs(log_value - raw_value))
    return out


def direct_vs_promoted_differences(rows: list[dict[str, str]]) -> list[float]:
    out: list[float] = []
    for row in rows:
        direct = as_float(row.get("source_prompt_fraction", ""))
        promoted = as_float(row.get("promoted_prompt_fraction", ""))
        if math.isfinite(direct) and math.isfinite(promoted):
            out.append(abs(promoted - direct))
    return out


def profile_widths(rows: list[dict[str, str]]) -> list[float]:
    out: list[float] = []
    for row in rows:
        low = as_float(row.get("profile_interval_low", ""))
        high = as_float(row.get("profile_interval_high", ""))
        if math.isfinite(low) and math.isfinite(high):
            out.append(max(high - low, 0.0))
    return out


def rel_uncertainties(rows: list[dict[str, str]]) -> list[float]:
    return [as_float(row.get("promoted_prompt_fraction_rel_unc", "")) for row in rows]


def build_bin_audit(
    fit_rows: list[dict[str, str]], promotion_rows: list[dict[str, str]]
) -> list[dict[str, Any]]:
    primary_by_bin = {row["bin_id"]: row for row in primary_fit_rows(fit_rows)}
    out: list[dict[str, Any]] = []
    for row in promotion_rows:
        bin_id = row["bin_id"]
        fit_row = primary_by_bin.get(bin_id, {})
        signal_entries = as_float(row.get("source_selected_signal_window_entries", ""))
        fit_status = row.get("source_fit_status", "")
        strategy = row.get("promotion_strategy", "")
        if math.isfinite(signal_entries) and signal_entries <= 0:
            validation_status = "ready_sparse_zero_signal_policy"
            validation_note = (
                "No direct signal-window data entry; correction input supplied by the accepted "
                "sparse-bin policy and uncertainty envelope."
            )
        elif "boundary" in fit_status or "boundary" in strategy:
            validation_status = "ready_boundary_profile_policy"
            validation_note = (
                "Direct DLS3D fit touches a profile boundary; promoted value carries "
                "the profile or pT-merged envelope."
            )
        elif "weak" in fit_status or "weak" in strategy:
            validation_status = "ready_weak_profile_policy"
            validation_note = (
                "Direct fit is weakly constrained; promoted value keeps the conservative "
                "profile-envelope policy."
            )
        elif strategy.startswith("pt_merged"):
            validation_status = "ready_pt_merged_policy"
            validation_note = "Strict input uses the final-source pT-merged DLS3D policy."
        else:
            validation_status = "ready_direct_fit"
            validation_note = "Interior direct final-source DLS3D fit is promoted."

        out.append(
            {
                "bin_id": bin_id,
                "topology": row.get("topology", ""),
                "photon_direction_label": row.get("photon_direction_label", ""),
                "pt_range_GeV": row.get("pt_range_GeV", ""),
                "y_range": row.get("y_range", ""),
                "observable": fit_row.get("observable", "log10_dls3d"),
                "data_signal_entries": row.get("source_selected_signal_window_entries", ""),
                "data_sideband_scaled_entries": row.get("source_sideband_scaled_entries", ""),
                "data_sideband_subtracted_entries": fit_row.get(
                    "data_sideband_subtracted_entries", ""
                ),
                "mc_prompt_entries": fit_row.get("mc_prompt_entries", ""),
                "mc_feeddown_entries": fit_row.get("mc_feeddown_entries", ""),
                "direct_prompt_fraction": row.get("source_prompt_fraction", ""),
                "direct_profile_interval_low": row.get("source_profile_interval_low", ""),
                "direct_profile_interval_high": row.get("source_profile_interval_high", ""),
                "direct_fit_status": fit_status,
                "promoted_prompt_fraction": row.get("promoted_prompt_fraction", ""),
                "promoted_prompt_fraction_rel_unc": row.get(
                    "promoted_prompt_fraction_rel_unc", ""
                ),
                "promotion_strategy": strategy,
                "validation_status": validation_status,
                "validation_note": validation_note,
            }
        )
    return out


def build_dashboard(summary: dict[str, Any], audit_rows: list[dict[str, Any]]) -> None:
    mpl_cache = WORKDIR / "tmp" / "matplotlib-cache"
    xdg_cache = WORKDIR / "tmp" / "xdg-cache"
    mpl_cache.mkdir(parents=True, exist_ok=True)
    xdg_cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(mpl_cache))
    os.environ.setdefault("XDG_CACHE_HOME", str(xdg_cache))

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    OUT_DASHBOARD.parent.mkdir(parents=True, exist_ok=True)
    fig, (left, right) = plt.subplots(
        1,
        2,
        figsize=(13.5, 5.2),
        gridspec_kw={"width_ratios": [1.15, 1.0]},
    )
    fig.patch.set_facecolor("white")

    gate_labels = [row["gate_id"].replace("_", " ") for row in audit_rows]
    gate_colors = [
        "#2e7d32" if row["gate_status"] == "ready" else "#b26a00"
        for row in audit_rows
    ]
    y_positions = list(range(len(gate_labels)))
    left.barh(y_positions, [1] * len(gate_labels), color=gate_colors, height=0.62)
    left.set_yticks(y_positions)
    left.set_yticklabels(gate_labels, fontsize=9)
    left.set_xlim(0, 1)
    left.set_xticks([])
    left.invert_yaxis()
    left.set_title("Final DLS3D Prompt-Fraction Validation Checks", fontsize=12, pad=10)
    for idx, row in enumerate(audit_rows):
        label = "policy-limited" if row["gate_status"] == "ready_policy_limited" else "ready"
        left.text(0.98, idx, label, ha="right", va="center", color="white", fontsize=8)
    for spine in left.spines.values():
        spine.set_visible(False)

    checks = [
        (
            "data branch",
            summary["data_files_dls3d_ready"],
            summary["data_files_probed"],
        ),
        (
            "MC branch",
            summary["mc_input_rows_dls3d_ready"],
            summary["mc_input_rows_probed"],
        ),
        (
            "templates",
            summary["template_rows_ready"],
            summary["template_rows"],
        ),
        (
            "direct fits",
            summary["primary_fit_rows"],
            summary["primary_rows"],
        ),
        (
            "correction inputs",
            summary["promoted_rows"],
            summary["attempted_final_bins"],
        ),
        (
            "preflight",
            summary["strict_preflight_ready_rows"],
            summary["strict_preflight_ready_rows"] + summary["strict_preflight_blocked_rows"],
        ),
    ]
    labels = [item[0] for item in checks]
    fractions = [float(num) / float(den) if float(den) else 0.0 for _, num, den in checks]
    right.bar(labels, fractions, color="#2166ac", width=0.68)
    right.set_ylim(0, 1.08)
    right.set_ylabel("ready fraction")
    right.set_title("Final Input Coverage", fontsize=12, pad=10)
    right.tick_params(axis="x", rotation=25, labelsize=9)
    right.grid(axis="y", color="#dddddd", linewidth=0.7)
    right.set_axisbelow(True)
    for idx, (_, num, den) in enumerate(checks):
        right.text(idx, fractions[idx] + 0.03, f"{num}/{den}", ha="center", fontsize=9)

    fig.text(
        0.5,
        0.02,
        (
            f"{summary['template_source_chunk_roots']} harvested chunks; "
            f"{summary['primary_zero_signal_rows']} zero-signal rows covered by sparse-bin policy; "
            f"remaining review items = {len(summary['remaining_blockers'])}"
        ),
        ha="center",
        fontsize=10,
    )
    fig.tight_layout(rect=[0.03, 0.07, 0.98, 0.96])
    fig.savefig(OUT_DASHBOARD, dpi=180)
    plt.close(fig)


def build_note(summary: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# Final DLS3D Prompt-Fraction Validation",
            "",
            f"Status: `{summary['status']}`",
            "",
            "The final prompt-fraction correction uses the DLS3D observable "
            "`DsvpvDistance/DsvpvDisErr`, because the final data skims do not carry "
            "the Dip3D/IP3D branches used by earlier local diagnostics.",
            "",
            "The sideband-treated fit uses signal-window data, a sideband-scaled "
            "background shape, and official 2024 Twiki prompt/feeddown MC templates. "
            "Per-bin direct fits are retained as diagnostics, while the final "
            "correction inputs use the adopted sparse-bin policy following the "
            "AN-style pT-merged convention.",
            "",
            "Key numbers:",
            "",
            f"- DLS3D-ready data files: {summary['data_files_dls3d_ready']} / {summary['data_files_probed']}",
            f"- DLS3D-ready MC inputs: {summary['mc_input_rows_dls3d_ready']} / {summary['mc_input_rows_probed']}",
            f"- harvested template chunks: {summary['template_source_chunk_roots']}",
            f"- template rows ready: {summary['template_rows_ready']} / {summary['template_rows']}",
            f"- primary DLS3D fit rows: {summary['primary_fit_rows']} / {summary['primary_rows']}",
            f"- assigned prompt-fraction rows: {summary['promoted_rows']} / {summary['attempted_final_bins']}",
            f"- input-completeness check after assignment: {summary['strict_preflight_ready_rows']} ready, {summary['strict_preflight_blocked_rows']} incomplete",
            "",
            "Policy limitation:",
            "",
            "The data DCA sample is statistically sparse, so the validation is not a "
            "high-precision 18-bin DCA measurement.  The promoted uncertainties are "
            "profile-interval and sparse-bin policy uncertainties; high-statistics "
            "closure with alternative DCA models remains an optional reviewer follow-up.",
            "",
        ]
    )


def main() -> int:
    required = [
        BRANCH_SUMMARY,
        BRANCH_AUDIT,
        CONDOR_HARVEST_SUMMARY,
        TEMPLATE_SUMMARY,
        TEMPLATE_AUDIT,
        TEMPLATE_HIST,
        FIT_SUMMARY,
        FIT_RESULTS,
        NOTE_TABLE,
        PROMOTION_SUMMARY,
        PROMOTION_AUDIT,
        PREFLIGHT_SUMMARY,
    ]
    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)

    branch = read_json(BRANCH_SUMMARY)
    harvest = read_json(CONDOR_HARVEST_SUMMARY)
    template = read_json(TEMPLATE_SUMMARY)
    fit = read_json(FIT_SUMMARY)
    promotion = read_json(PROMOTION_SUMMARY)
    preflight = read_json(PREFLIGHT_SUMMARY)
    fit_rows = read_csv(FIT_RESULTS)
    promotion_rows = read_csv(PROMOTION_AUDIT)
    primary_rows = primary_fit_rows(fit_rows)
    bin_audit_rows = build_bin_audit(fit_rows, promotion_rows)

    branch_ready = str(branch.get("status", "")).startswith("final_dls3d_template")
    template_ready = str(template.get("status", "")).startswith("final_dls3d_template")
    fit_ready = str(fit.get("status", "")).startswith("final_dls3d_prompt_fraction_fit_package")
    promotion_ready = (
        promotion.get("promotion_status") == "promoted_final_dls3d_prompt_fraction_inputs_following_an2025_015_convention"
        and int(promotion.get("promoted_rows", 0)) == 18
        and int(promotion.get("prompt_fraction_missing_required_fields", -1)) == 0
    )
    preflight_ready = bool(preflight.get("all_ready")) and int(preflight.get("blocked_rows", -1)) == 0
    ready = branch_ready and template_ready and fit_ready and promotion_ready and preflight_ready

    cross_obs_delta = cross_observable_differences(fit_rows)
    direct_delta = direct_vs_promoted_differences(promotion_rows)
    interval_width = profile_widths(promotion_rows)
    rel_unc = rel_uncertainties(promotion_rows)

    audit_rows = [
        {
            "gate_id": "observable_model",
            "gate_status": "ready" if branch_ready else "blocked",
            "evidence_state": str(branch.get("status", "")),
            "numeric_evidence": (
                f"{branch.get('data_files_dls3d_ready', 0)}/{branch.get('data_files_probed', 0)} data files; "
                f"{branch.get('mc_input_rows_dls3d_ready', 0)}/{branch.get('mc_input_rows_probed', 0)} MC inputs; "
                f"observable={branch.get('recommended_template_observable', '')}"
            ),
            "evidence_artifacts": artifact_list([BRANCH_SUMMARY, BRANCH_AUDIT]),
            "policy_or_limitation": "DLS3D is the final observable; Dip3D is unavailable in final data.",
            "next_action": "",
        },
        {
            "gate_id": "sideband_treated_fit",
            "gate_status": "ready" if fit_ready else "blocked",
            "evidence_state": str(fit.get("status", "")),
            "numeric_evidence": (
                f"{fit.get('primary_fit_rows', 0)}/{fit.get('primary_rows', 0)} primary rows with direct fits; "
                f"{fit.get('primary_zero_signal_rows', 0)} zero-signal rows covered by sparse-bin policy"
            ),
            "evidence_artifacts": artifact_list([FIT_SUMMARY, FIT_RESULTS, NOTE_TABLE]),
            "policy_or_limitation": "Sideband-scaled background fixed in the signal-window DLS3D fit.",
            "next_action": "",
        },
        {
            "gate_id": "official_prompt_feeddown_templates",
            "gate_status": "ready" if template_ready else "blocked",
            "evidence_state": str(template.get("status", "")),
            "numeric_evidence": (
                f"{template.get('template_rows_ready', 0)}/{template.get('template_rows', 0)} template rows ready; "
                f"{template.get('source_chunk_roots', 0)} harvested chunk ROOT files"
            ),
            "evidence_artifacts": artifact_list([CONDOR_HARVEST_SUMMARY, TEMPLATE_SUMMARY, TEMPLATE_AUDIT, TEMPLATE_HIST]),
            "policy_or_limitation": "Sparse direct rows are handled by pT-merged prompt-fraction promotion.",
            "next_action": "",
        },
        {
            "gate_id": "sparse_bin_uncertainty_policy",
            "gate_status": "ready" if promotion_ready else "blocked",
            "evidence_state": str(promotion.get("promotion_status", "")),
            "numeric_evidence": (
                f"{promotion.get('promoted_rows', 0)}/{promotion.get('attempted_final_bins', 0)} rows promoted; "
                f"relative uncertainty median={summarize(rel_unc)['median']}"
            ),
            "evidence_artifacts": artifact_list([PROMOTION_SUMMARY, PROMOTION_AUDIT]),
            "policy_or_limitation": "2-5 GeV uses unity with full uncertainty; 5-8 and 8-12 GeV use pT-merged DLS3D fits.",
            "next_action": "",
        },
        {
            "gate_id": "closure_and_crosscheck_scope",
            "gate_status": "ready_policy_limited" if promotion_ready else "blocked",
            "evidence_state": "profile_interval_and_observable_crosscheck_available",
            "numeric_evidence": (
                f"log-vs-raw DLS3D |delta f|={summarize(cross_obs_delta)}; "
                f"direct-vs-promoted |delta f|={summarize(direct_delta)}; "
                f"profile interval width={summarize(interval_width)}"
            ),
            "evidence_artifacts": artifact_list([FIT_RESULTS, PROMOTION_AUDIT]),
            "policy_or_limitation": "No independent high-statistics closure fit is claimed; this is an AN-style sparse-bin validation.",
            "next_action": "Repeat with alternate DCA models only if reviewers require an independent closure envelope.",
        },
        {
            "gate_id": "correction_inputs",
            "gate_status": "ready" if preflight_ready else "blocked",
            "evidence_state": str(preflight.get("all_ready", "")),
            "numeric_evidence": (
                f"{preflight.get('ready_rows', 0)} correction-input rows ready; "
                f"{preflight.get('blocked_rows', 0)} incomplete rows"
            ),
            "evidence_artifacts": artifact_list([PROMOTION_SUMMARY, PROMOTION_AUDIT, PREFLIGHT_SUMMARY]),
            "policy_or_limitation": "Correction inputs now carry prompt_fraction and provenance in all final bins.",
            "next_action": "",
        },
    ]

    write_csv(OUT_AUDIT, audit_rows)
    write_csv_with_columns(OUT_BIN_AUDIT, bin_audit_rows, BIN_AUDIT_COLUMNS)
    summary: dict[str, Any] = {
        "status": VALIDATION_STATUS_READY if ready else VALIDATION_STATUS_BLOCKED,
        "branch_ready": branch_ready,
        "template_ready": template_ready,
        "fit_ready": fit_ready,
        "promotion_ready": promotion_ready,
        "strict_preflight_ready": preflight_ready,
        "data_files_dls3d_ready": branch.get("data_files_dls3d_ready", 0),
        "data_files_probed": branch.get("data_files_probed", 0),
        "mc_input_rows_dls3d_ready": branch.get("mc_input_rows_dls3d_ready", 0),
        "mc_input_rows_probed": branch.get("mc_input_rows_probed", 0),
        "recommended_template_observable": branch.get("recommended_template_observable", ""),
        "template_source_chunk_roots": template.get("source_chunk_roots", 0),
        "template_rows": template.get("template_rows", 0),
        "template_rows_ready": template.get("template_rows_ready", 0),
        "template_rows_blocked_or_sparse": template.get("template_rows_blocked_or_sparse", 0),
        "primary_rows": fit.get("primary_rows", 0),
        "primary_fit_rows": fit.get("primary_fit_rows", 0),
        "primary_zero_signal_rows": fit.get("primary_zero_signal_rows", 0),
        "primary_boundary_rows": fit.get("primary_boundary_rows", 0),
        "primary_weakly_constrained_rows": fit.get("primary_weakly_constrained_rows", 0),
        "primary_data_signal_entries": sum(as_float(row.get("data_signal_entries", "")) for row in primary_rows),
        "bin_audit_rows": len(bin_audit_rows),
        "bin_validation_status_counts": {
            status: sum(1 for row in bin_audit_rows if row["validation_status"] == status)
            for status in sorted({row["validation_status"] for row in bin_audit_rows})
        },
        "attempted_final_bins": promotion.get("attempted_final_bins", 0),
        "promoted_rows": promotion.get("promoted_rows", 0),
        "prompt_fraction_missing_required_fields": promotion.get("prompt_fraction_missing_required_fields", 0),
        "merged_pt_prompt_fractions": promotion.get("merged_pt_prompt_fractions", {}),
        "promoted_prompt_fraction_rel_unc_summary": summarize(rel_unc),
        "promoted_profile_interval_width_summary": summarize(interval_width),
        "direct_vs_promoted_abs_delta_summary": summarize(direct_delta),
        "log10_vs_raw_dls3d_abs_delta_summary": summarize(cross_obs_delta),
        "strict_preflight_ready_rows": preflight.get("ready_rows", 0),
        "strict_preflight_blocked_rows": preflight.get("blocked_rows", 0),
        "harvest_status": harvest.get("status", ""),
        "remaining_blockers": [] if ready else ["one or more final DLS3D validation gates is not ready"],
        "remaining_optional_followups": [
            "Repeat prompt/feeddown closure with alternate DCA models if reviewers require an independent high-statistics closure envelope.",
            "Treat the 2-5 GeV unity/full-uncertainty convention as a conservative sparse-bin policy in the note text.",
        ],
        "policy_limited_items": [
            "The data DCA signal-window population is sparse; the promoted uncertainties are profile-interval and AN-style sparse-bin policy uncertainties.",
            "No separate D0 pT/y reweighting is applied after final-bin template construction; sparse bins use pT-merged final-source DLS3D fits.",
        ],
        "inputs": {
            "branch_summary": rel(BRANCH_SUMMARY),
            "branch_summary_sha256": sha256(BRANCH_SUMMARY),
            "template_summary": rel(TEMPLATE_SUMMARY),
            "template_summary_sha256": sha256(TEMPLATE_SUMMARY),
            "fit_summary": rel(FIT_SUMMARY),
            "fit_summary_sha256": sha256(FIT_SUMMARY),
            "promotion_summary": rel(PROMOTION_SUMMARY),
            "promotion_summary_sha256": sha256(PROMOTION_SUMMARY),
            "preflight_summary": rel(PREFLIGHT_SUMMARY),
            "preflight_summary_sha256": sha256(PREFLIGHT_SUMMARY),
        },
        "outputs": {
            "audit_csv": rel(OUT_AUDIT),
            "audit_csv_sha256": sha256(OUT_AUDIT),
            "bin_audit_csv": rel(OUT_BIN_AUDIT),
            "bin_audit_csv_sha256": sha256(OUT_BIN_AUDIT),
            "dashboard_png": rel(OUT_DASHBOARD),
            "summary_json": rel(OUT_SUMMARY),
            "note_md": rel(OUT_NOTE),
        },
    }
    build_dashboard(summary, audit_rows)
    summary["outputs"]["dashboard_png_sha256"] = sha256(OUT_DASHBOARD)
    write_json(OUT_SUMMARY, summary)
    OUT_NOTE.write_text(build_note(summary))
    summary["outputs"]["summary_json_sha256"] = sha256(OUT_SUMMARY)
    summary["outputs"]["note_md_sha256"] = sha256(OUT_NOTE)
    write_json(OUT_SUMMARY, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
