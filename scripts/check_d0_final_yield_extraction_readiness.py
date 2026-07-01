#!/usr/bin/env python3
"""Reviewer-style readiness check for final D0 raw-yield extraction."""

from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import Counter
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED = RUN_DIR / "derived_datasets"
REVIEWER = RUN_DIR / "reviewer"
CONTRACT = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"
SKIM_MANIFEST = WORKDIR / "master_agent" / "forest_to_skim_run_2026-06-16" / "output_skim_manifest.yaml"

CANDIDATE_CSV = DERIVED / "independent_d0_cut_candidate_table.csv"
RECOMMENDATIONS_CSV = DERIVED / "algorithmic_selection_cut_recommendations.csv"
PROMOTED_SUMMARY_CSV = DERIVED / "d0_promoted_cut_mass_fit_check_summary.csv"
PROMOTED_RESULT_JSON = DERIVED / "d0_promoted_cut_mass_fit_check_result.json"
RAW_YIELD_PROBE_JSON = DERIVED / "raw_yield_threshold_scan_probe.json"

OUT_JSON = DERIVED / "d0_final_yield_extraction_readiness.json"
OUT_CSV = DERIVED / "d0_final_yield_extraction_readiness.csv"
OUT_REPORT = REVIEWER / "d0_final_yield_extraction_readiness_reviewer_report.md"


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict:
    with path.open() as handle:
        return json.load(handle)


def read_text_if_exists(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(errors="replace")


def fmt_float(value: object, digits: int = 1) -> str:
    text = "" if value is None else str(value).strip()
    if text == "":
        return ""
    return f"{float(text):.{digits}f}"


def workspace_files() -> list[Path]:
    excluded = {".git", "vendor", "tmp", "__pycache__"}
    out: list[Path] = []
    for root, dirs, files in os.walk(WORKDIR):
        dirs[:] = [d for d in dirs if d not in excluded]
        root_path = Path(root)
        for name in files:
            out.append(root_path / name)
    return out


def file_inventory() -> dict[str, list[str]]:
    files = workspace_files()
    root_files = sorted(rel(path) for path in files if path.suffix == ".root")
    fit_like_terms = ("workspace", "rooworkspace", "raw_yield", "yield_extraction", "mass_fit")
    fit_like = sorted(
        rel(path)
        for path in files
        if any(term in path.name.lower() for term in fit_like_terms)
    )
    serialized_suffixes = {".root", ".json", ".yaml", ".yml", ".pkl", ".pickle", ".npz"}
    final_workspace_like = []
    for path in files:
        lower_path = rel(path).lower()
        name = path.name.lower()
        if path.suffix.lower() not in serialized_suffixes:
            continue
        if lower_path.startswith("scripts/") or lower_path.startswith("sandbox/"):
            continue
        has_workspace_name = "workspace" in name or "rooworkspace" in name
        has_final_fit_name = "final" in name and "fit" in name and "yield" in name
        has_d0_fit_context = any(term in lower_path for term in ("d0", "raw_yield", "mass_fit", "yield_extraction"))
        if (has_workspace_name or has_final_fit_name) and has_d0_fit_context:
            final_workspace_like.append(rel(path))
    return {
        "root_files": root_files,
        "fit_like_files": fit_like,
        "final_workspace_like_files": sorted(final_workspace_like),
    }


def diagnostic_script_models() -> list[dict[str, object]]:
    scripts = [
        WORKDIR / "scripts" / "make_d0_cut_gaussian_fit_pdf.py",
        WORKDIR / "scripts" / "make_d0_cut_paper_style_fit_pdf.py",
        WORKDIR / "scripts" / "check_d0_promoted_cut_mass_fits.py",
    ]
    rows = []
    for path in scripts:
        text = read_text_if_exists(path).lower()
        rows.append(
            {
                "path": rel(path),
                "exists": path.exists(),
                "mentions_single_gaussian": "single gaussian" in text or "single-gaussian" in text,
                "mentions_double_gaussian": "double gaussian" in text or "double_gaussian" in text,
                "mentions_polynomial": "polynomial" in text or "poly" in text,
                "mentions_exponential": "exponential" in text,
                "mentions_swapped": "swapped" in text,
            }
        )
    return rows


def classify_bin(row: dict[str, str]) -> tuple[str, str, str]:
    decision = row["decision_status"]
    diagnostic_status = row["diagnostic_status"]
    if diagnostic_status == "entry_limited":
        return (
            "not_ready_statistics_limited",
            "statistics limited by reduced-table entries",
            "rerun on canonical skim or mark as low-statistics before final fits",
        )
    if diagnostic_status == "low_sideband_significance":
        return (
            "not_ready_low_sideband_significance",
            "diagnostic sideband-subtracted signal is weak",
            "rerun with final model only after larger/canonical input exists",
        )
    if decision == "accepted_algorithmic_update":
        return (
            "priority_smoke_test_blocked",
            "diagnostic promoted-cut peak is usable, but final model/workspace is absent",
            "attempt final-style smoke fit first",
        )
    return (
        "contract_cut_fit_blocked",
        "paper-contract cut retained; final model/workspace is absent",
        "attempt final-style fit after priority promoted bins",
    )


def build_result() -> dict:
    contract_text = read_text_if_exists(CONTRACT)
    skim_text = read_text_if_exists(SKIM_MANIFEST)
    raw_probe = read_json(RAW_YIELD_PROBE_JSON) if RAW_YIELD_PROBE_JSON.exists() else {}
    promoted_result = read_json(PROMOTED_RESULT_JSON) if PROMOTED_RESULT_JSON.exists() else {}
    promoted_rows = [
        row
        for row in read_csv(PROMOTED_SUMMARY_CSV)
        if row["selection_label"] == "recommended_current" and row["split"] == "full"
    ]
    promoted_rows.sort(key=lambda item: item["kinematic_bin"])

    inventory = file_inventory()
    script_models = diagnostic_script_models()
    per_bin = []
    for row in promoted_rows:
        readiness, reason, next_action = classify_bin(row)
        per_bin.append(
            {
                "kinematic_bin": row["kinematic_bin"],
                "selection_decision": row["decision_status"],
                "diagnostic_status": row["diagnostic_status"],
                "diagnostic_candidates": int(float(row["candidates"])),
                "diagnostic_sideband_subtracted_signal": float(row["sideband_subtracted_signal"]),
                "diagnostic_fit_yield": float(row["fit_yield_count"]),
                "diagnostic_peak_delta_mev": float(row["peak_delta_mev"]),
                "readiness": readiness,
                "status_reason": reason,
                "next_action": next_action,
            }
        )

    missing_final_model = not any(item["mentions_double_gaussian"] for item in script_models)
    missing_swapped = not any(item["mentions_swapped"] for item in script_models)
    final_workspace_absent = len(inventory["final_workspace_like_files"]) == 0
    raw_probe_model = raw_probe.get("model", "")
    raw_probe_not_final = "not a final" in raw_probe_model.lower() or "single gaussian" in raw_probe_model.lower()
    canonical_status_limited = "canonical" in skim_text.lower() and "blocked" in skim_text.lower()

    blockers = [
        {
            "id": "final_model_not_implemented_locally",
            "severity": "blocking",
            "finding": "The contract requires double-Gaussian shared-mean signal, exponential background, and swapped-component treatment; the local D0 fit scripts are diagnostic and do not implement the full model.",
            "evidence": [rel(CONTRACT), *[item["path"] for item in script_models]],
            "blocked": missing_final_model or missing_swapped,
        },
        {
            "id": "saved_final_workspace_absent",
            "severity": "blocking",
            "finding": "No final mass-fit workspace or equivalent serialized final fit object is present in the workspace inventory.",
            "evidence": [
                f"final_workspace_like_files={len(inventory['final_workspace_like_files'])}",
                rel(PROMOTED_SUMMARY_CSV),
                rel(PROMOTED_RESULT_JSON),
                rel(RAW_YIELD_PROBE_JSON),
            ],
            "blocked": final_workspace_absent,
        },
        {
            "id": "raw_yield_probe_not_final",
            "severity": "blocking",
            "finding": "The raw-yield threshold sidecar explicitly uses a single-Gaussian sidecar model and is not a final corrected product.",
            "evidence": [rel(RAW_YIELD_PROBE_JSON)],
            "blocked": raw_probe_not_final,
        },
        {
            "id": "reduced_candidate_input",
            "severity": "blocking",
            "finding": "Promoted-cut diagnostics use the reduced candidate table, while final production still needs canonical full-source inputs and systematic variations.",
            "evidence": [rel(CANDIDATE_CSV), rel(PROMOTED_RESULT_JSON), rel(SKIM_MANIFEST)],
            "blocked": canonical_status_limited,
        },
    ]

    priority_bins = [
        row["kinematic_bin"]
        for row in per_bin
        if row["selection_decision"] == "accepted_algorithmic_update"
    ]
    status_counts = Counter(row["readiness"] for row in per_bin)
    hashes = {
        "analysis_contract": sha256(CONTRACT) if CONTRACT.exists() else None,
        "candidate_table": sha256(CANDIDATE_CSV) if CANDIDATE_CSV.exists() else None,
        "recommendations_csv": sha256(RECOMMENDATIONS_CSV) if RECOMMENDATIONS_CSV.exists() else None,
        "promoted_summary_csv": sha256(PROMOTED_SUMMARY_CSV) if PROMOTED_SUMMARY_CSV.exists() else None,
        "promoted_result_json": sha256(PROMOTED_RESULT_JSON) if PROMOTED_RESULT_JSON.exists() else None,
        "raw_yield_probe_json": sha256(RAW_YIELD_PROBE_JSON) if RAW_YIELD_PROBE_JSON.exists() else None,
    }

    return {
        "status": "blocked_before_final_yield_extraction",
        "contract_requirements": {
            "signal": "double_Gaussian_shared_mean",
            "combinatorial_background": "exponential",
            "swapped_component": "single_Gaussian",
            "nominal_fit_range_GeV": [1.7, 2.0],
            "contract_path": rel(CONTRACT),
            "contract_mentions_yield_extraction": "yield_extraction:" in contract_text,
        },
        "priority_bins_for_smoke_test": priority_bins,
        "per_bin_readiness": per_bin,
        "readiness_counts": dict(sorted(status_counts.items())),
        "diagnostic_script_models": script_models,
        "inventory": inventory,
        "blockers": blockers,
        "next_reproducibility_check": {
            "name": "final_style_d0_raw_yield_extraction_smoke_test",
            "bins": priority_bins,
            "required_outputs": [
                "per-bin saved fit workspace or equivalent serialized final fit object",
                "fit-result JSON/CSV with yield, uncertainty, convergence, and covariance status",
                "mass plot with pull panel",
                "nominal and alternate-background systematic variants",
                "explicit swapped-component constraint or documented fallback",
            ],
            "pass_condition": "Priority promoted bins converge with positive raw yields and uncertainties using the final-style model, while retained high-pT bins are explicitly marked statistics-limited if they fail.",
        },
        "hashes": hashes,
        "source_context": {
            "promoted_result_limitations": promoted_result.get("limitations", []),
            "raw_yield_probe_model": raw_probe_model,
        },
    }


def write_csv(result: dict) -> None:
    fields = [
        "kinematic_bin",
        "selection_decision",
        "diagnostic_status",
        "diagnostic_candidates",
        "diagnostic_sideband_subtracted_signal",
        "diagnostic_fit_yield",
        "diagnostic_peak_delta_mev",
        "readiness",
        "status_reason",
        "next_action",
    ]
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in result["per_bin_readiness"]:
            writer.writerow(row)


def write_report(result: dict) -> None:
    lines: list[str] = []
    lines.extend(
        [
            "# D0 Final Yield-Extraction Readiness Reviewer Report",
            "",
            "## Decision",
            "",
            f"Status: {result['status']}",
            "",
            "The promoted-cut mass fits remain accepted only as diagnostic mass-peak and sideband checks. "
            "They are not final analysis-grade raw-yield extraction because the required final fit model, "
            "saved workspaces, and systematic variants are not present locally.",
            "",
            "## Contract Model",
            "",
            "| Component | Required value | Local readiness |",
            "| --- | --- | --- |",
            "| Signal | `double_Gaussian_shared_mean` | missing from local D0 fit scripts |",
            "| Combinatorial background | `exponential` | present only in the raw-yield threshold sidecar, not as final workspace extraction |",
            "| Swapped component | `single_Gaussian` | missing final constraint/source |",
            "| Nominal fit range | `1.70-2.00 GeV` | documented, but not archived as final workspaces |",
            "",
            "## Per-Bin Readiness",
            "",
            "| Bin | Selection decision | Diagnostic status | N | Fit yield | Peak delta MeV | Readiness |",
            "| --- | --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for row in result["per_bin_readiness"]:
        lines.append(
            f"| `{row['kinematic_bin']}` | `{row['selection_decision']}` | "
            f"`{row['diagnostic_status']}` | {row['diagnostic_candidates']} | "
            f"{row['diagnostic_fit_yield']:.1f} | {row['diagnostic_peak_delta_mev']:.2f} | "
            f"`{row['readiness']}` |"
        )

    lines.extend(["", "## Blocking Findings", ""])
    for blocker in result["blockers"]:
        if not blocker["blocked"]:
            continue
        lines.extend(
            [
                f"- `{blocker['id']}` ({blocker['severity']}): {blocker['finding']}",
                f"  Evidence: {', '.join(f'`{item}`' for item in blocker['evidence'][:8])}",
            ]
        )
        if len(blocker["evidence"]) > 8:
            lines.append(f"  Additional evidence files omitted from this list: {len(blocker['evidence']) - 8}")

    next_check = result["next_reproducibility_check"]
    lines.extend(
        [
            "",
            "## Exact Next Reproducibility Check",
            "",
            f"Run `{next_check['name']}` in the priority bins: "
            + ", ".join(f"`{item}`" for item in next_check["bins"])
            + ".",
            "",
            "Required outputs:",
        ]
    )
    for item in next_check["required_outputs"]:
        lines.append(f"- {item}")
    lines.extend(
        [
            "",
            f"Pass condition: {next_check['pass_condition']}",
            "",
            "## Artifacts",
            "",
            f"- Summary CSV: `{rel(OUT_CSV)}`",
            f"- Result JSON: `{rel(OUT_JSON)}`",
            f"- Reviewer report: `{rel(OUT_REPORT)}`",
            "",
            "## Hashes",
            "",
        ]
    )
    for key, value in result["hashes"].items():
        lines.append(f"- {key}: `{value}`")
    OUT_REPORT.write_text("\n".join(lines) + "\n")


def main() -> None:
    REVIEWER.mkdir(parents=True, exist_ok=True)
    DERIVED.mkdir(parents=True, exist_ok=True)
    result = build_result()
    OUT_JSON.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    write_csv(result)
    write_report(result)
    print(json.dumps({"status": result["status"], "json": rel(OUT_JSON), "csv": rel(OUT_CSV), "report": rel(OUT_REPORT)}, indent=2))


if __name__ == "__main__":
    main()
