#!/usr/bin/env python3
"""Fit prompt fractions from the Twiki-primary DLS3D template package."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
PLOT_DIR = WORKDIR / "plots" / "figure_050_052"

FIT_MODULE_PATH = WORKDIR / "scripts" / "build_final_dls3d_prompt_fraction_fit.py"

DEFAULT_TEMPLATE_HIST_CSV = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_template_histograms.csv"
DEFAULT_TEMPLATE_AUDIT_CSV = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_template_audit.csv"
DEFAULT_TEMPLATE_SUMMARY_JSON = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_template_summary.json"
DEFAULT_OUT_PREFIX = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction"
DEFAULT_DASHBOARD = PLOT_DIR / "twiki_primary_dls3d_prompt_fraction_fit_dashboard.png"


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def load_fit_module() -> Any:
    spec = importlib.util.spec_from_file_location("final_dls3d_prompt_fraction_fit_for_twiki_primary", FIT_MODULE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load {FIT_MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run_fit(
    *,
    template_hist_csv: Path,
    template_audit_csv: Path,
    template_summary_json: Path,
    out_prefix: Path,
    dashboard: Path,
) -> dict[str, Any]:
    module = load_fit_module()
    module.TEMPLATE_HIST_CSV = template_hist_csv
    module.TEMPLATE_AUDIT_CSV = template_audit_csv
    module.TEMPLATE_SUMMARY_JSON = template_summary_json
    module.OUT_FIT_CSV = out_prefix.with_name(f"{out_prefix.name}_fit_results.csv")
    module.OUT_NOTE_TABLE_CSV = out_prefix.with_name(f"{out_prefix.name}_primary_note_table.csv")
    module.OUT_OVERLAY_CSV = out_prefix.with_name(f"{out_prefix.name}_fit_overlay_histograms.csv")
    module.OUT_SUMMARY_JSON = out_prefix.with_name(f"{out_prefix.name}_fit_summary.json")
    module.OUT_DASHBOARD = dashboard
    module.PLOT_DIR = dashboard.parent

    module.NOTE_DIR.mkdir(parents=True, exist_ok=True)
    module.PLOT_DIR.mkdir(parents=True, exist_ok=True)
    fit_rows, overlay_rows, summary = module.build_outputs()
    note_table_rows = module.build_note_table(fit_rows)

    primary_rows = [row for row in fit_rows if row["observable"] == module.PRIMARY_OBSERVABLE]
    blocked = [
        row
        for row in primary_rows
        if str(row["fit_status"]).startswith("blocked")
    ]
    summary["status"] = (
        "twiki_primary_dls3d_prompt_fraction_fit_package_ready"
        if not blocked
        else "twiki_primary_dls3d_prompt_fraction_fit_package_has_blocked_bins"
    )
    summary["observables_fit"] = [module.PRIMARY_OBSERVABLE]
    summary["crosscheck_observable"] = ""
    summary["source_data_route"] = "twiki_primary_DpassCutNominal"
    summary["source_template_histograms_csv"] = rel(template_hist_csv)
    summary["source_template_audit_csv"] = rel(template_audit_csv)
    summary["source_template_summary_json"] = rel(template_summary_json)
    summary["fit_csv"] = rel(module.OUT_FIT_CSV)
    summary["primary_note_table_csv"] = rel(module.OUT_NOTE_TABLE_CSV)
    summary["overlay_csv"] = rel(module.OUT_OVERLAY_CSV)
    summary["summary_json"] = rel(module.OUT_SUMMARY_JSON)
    summary["dashboard_png"] = rel(module.OUT_DASHBOARD)
    summary["primary_blocked_rows"] = len(blocked)
    summary["primary_blocked_bins"] = [row["bin_id"] for row in blocked]
    summary["promotion_note"] = (
        "Twiki-primary data-side statistics populate all final bins. Prompt-fraction values "
        "are fit candidates and still require physics review before replacing the current "
        "AN-convention promoted correction inputs."
    )

    module.write_csv(module.OUT_FIT_CSV, module.FIT_COLUMNS, fit_rows)
    module.write_csv(module.OUT_NOTE_TABLE_CSV, module.NOTE_TABLE_COLUMNS, note_table_rows)
    module.write_csv(module.OUT_OVERLAY_CSV, module.OVERLAY_COLUMNS, overlay_rows)
    module.draw_dashboard(fit_rows)
    if module.OUT_DASHBOARD.exists():
        summary["dashboard_png_sha256"] = module.sha256(module.OUT_DASHBOARD)
    summary["fit_csv_sha256"] = module.sha256(module.OUT_FIT_CSV)
    summary["primary_note_table_csv_sha256"] = module.sha256(module.OUT_NOTE_TABLE_CSV)
    summary["overlay_csv_sha256"] = module.sha256(module.OUT_OVERLAY_CSV)
    module.OUT_SUMMARY_JSON.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template-hist-csv", type=Path, default=DEFAULT_TEMPLATE_HIST_CSV)
    parser.add_argument("--template-audit-csv", type=Path, default=DEFAULT_TEMPLATE_AUDIT_CSV)
    parser.add_argument("--template-summary-json", type=Path, default=DEFAULT_TEMPLATE_SUMMARY_JSON)
    parser.add_argument("--out-prefix", type=Path, default=DEFAULT_OUT_PREFIX)
    parser.add_argument("--dashboard", type=Path, default=DEFAULT_DASHBOARD)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = run_fit(
        template_hist_csv=args.template_hist_csv,
        template_audit_csv=args.template_audit_csv,
        template_summary_json=args.template_summary_json,
        out_prefix=args.out_prefix,
        dashboard=args.dashboard,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
