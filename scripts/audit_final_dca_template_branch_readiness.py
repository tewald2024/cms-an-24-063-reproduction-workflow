#!/usr/bin/env python3
"""Audit final data/MC branch readiness for DCA prompt-fraction templates.

This is a schema/readiness audit, not the prompt-fraction fit itself.  It checks
the final canonical data skim and the official 2024 Twiki prompt/nonprompt
forced-D0 MC sources for the candidate kinematics, DCA/displacement observables,
and truth/template branches needed by the next prompt-fraction workflow.

The script is intended to run on lxplus, where PyROOT can open EOS and remote
xrootd paths.  It writes small CSV/JSON sidecars that can be copied back into
the analysis-note output directory.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
DERIVED_DIR = RUN_DIR / "derived_datasets"

DEFAULT_MC_VALIDATION_CSV = (
    DERIVED_DIR / "lxplus_validation" / "twiki_2024_official_mc_lxplus_validation.csv"
)
DEFAULT_DATA_MANIFEST = NOTE_DIR / "vanderbilt_canonical_skim_latest_final_root_manifest.txt"
DEFAULT_OUT_CSV = NOTE_DIR / "final_dca_template_branch_readiness_audit.csv"
DEFAULT_OUT_JSON = NOTE_DIR / "final_dca_template_branch_readiness_summary.json"

DCA_BRANCHES = ["Dip3D", "Dip3derr", "DsvpvDistance", "DsvpvDisErr"]
DIP3D_BRANCHES = ["Dip3D", "Dip3derr"]
DLS3D_BRANCHES = ["DsvpvDistance", "DsvpvDisErr"]
CANDIDATE_BRANCHES = ["Dmass", "Dpt", "Dy"]
DATA_SELECTION_BRANCHES = [
    "DanalysisBin",
    "DmassWindow1p70To2p00",
    "DpassCutRecommendedDerived",
    "DpassCutContractDerived",
]
MC_TRUTH_BRANCHES = ["DisSignalCalc", "DisSignalCalcPrompt", "DisSignalCalcFeeddown", "Dgen"]
HELPFUL_TOPOLOGY_BRANCHES = [
    "Dalpha",
    "Ddtheta",
    "Dchi2cl",
    "Dtrk1Pt",
    "Dtrk2Pt",
    "hiZDCplus",
    "hiZDCminus",
    "hiHFEPlus_pf",
    "hiHFEMinus_pf",
    "pprimaryVertexFilter",
    "pclusterCompatibilityFilter",
]

AUDIT_COLUMNS = [
    "sample_id",
    "sample_kind",
    "promptness",
    "photon_beam",
    "input_role",
    "source_path",
    "open_status",
    "best_tree",
    "tree_entries",
    "total_trees",
    "branch_count",
    "dca_branches_present",
    "dip3d_observable_ready",
    "dls3d_observable_ready",
    "candidate_branches_present",
    "data_selection_branches_present",
    "mc_truth_branches_present",
    "helpful_topology_branches_present",
    "missing_dca_branches",
    "missing_candidate_branches",
    "missing_data_selection_branches",
    "missing_mc_truth_branches",
    "observable_recommendation",
    "template_audit_status",
    "blocking_reason",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKDIR.resolve()))
    except ValueError:
        return str(path)


def resolve(path: Path) -> Path:
    return path if path.is_absolute() else WORKDIR / path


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


def manifest_lines(path: Path) -> list[str]:
    with path.open() as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def root_open_path(path: str, eos_xrootd_prefix: str) -> str:
    if path.startswith("root://"):
        return path
    if path.startswith("/eos/") and eos_xrootd_prefix:
        return eos_xrootd_prefix.rstrip("/") + "/" + path.lstrip("/")
    return path


def forest_first_root_path(row: dict[str, str]) -> str:
    host = row["forest_host"].strip()
    first = row["forest_first_root_file"].strip()
    if not host or not first:
        return ""
    return f"root://{host}//{first.lstrip('/')}"


def skim_path(row: dict[str, str]) -> str:
    path = row.get("skim_resolved_path", "").strip() or row.get("skim_path", "").strip()
    if path.startswith("/eos/"):
        return path
    return ""


def sample_data_paths(paths: list[str], limit: int) -> list[str]:
    if limit <= 0 or len(paths) <= limit:
        return paths
    if limit == 1:
        return [paths[0]]
    indices = sorted({round(index * (len(paths) - 1) / (limit - 1)) for index in range(limit)})
    return [paths[index] for index in indices]


def branch_names(tree: Any) -> set[str]:
    branches = tree.GetListOfBranches()
    return {branches.At(index).GetName() for index in range(branches.GetEntries())}


def tree_entries(root_file: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def walk(directory: Any, prefix: str = "") -> None:
        keys = directory.GetListOfKeys()
        for index in range(keys.GetEntries()):
            key = keys.At(index)
            name = key.GetName()
            obj = key.ReadObj()
            full = prefix + name
            if obj.InheritsFrom("TTree"):
                names = branch_names(obj)
                out.append(
                    {
                        "tree": full,
                        "entries": int(obj.GetEntries()),
                        "branches": names,
                    }
                )
            elif obj.InheritsFrom("TDirectory"):
                walk(obj, full + "/")

    walk(root_file)
    return out


def score_tree(names: set[str], sample_kind: str) -> int:
    score = 0
    for group in (DCA_BRANCHES, CANDIDATE_BRANCHES, HELPFUL_TOPOLOGY_BRANCHES):
        score += sum(name in names for name in group)
    if sample_kind == "data":
        score += 2 * sum(name in names for name in DATA_SELECTION_BRANCHES)
    if sample_kind == "mc":
        score += 2 * sum(name in names for name in MC_TRUTH_BRANCHES)
    return score


def summarize_branch_group(names: set[str], wanted: list[str]) -> tuple[list[str], list[str]]:
    present = [name for name in wanted if name in names]
    missing = [name for name in wanted if name not in names]
    return present, missing


def inspect_root_path(
    *,
    ROOT: Any,
    sample_id: str,
    sample_kind: str,
    promptness: str,
    photon_beam: str,
    input_role: str,
    source_path: str,
    eos_xrootd_prefix: str,
) -> dict[str, Any]:
    open_path = root_open_path(source_path, eos_xrootd_prefix)
    try:
        root_file = ROOT.TFile.Open(open_path)
    except Exception as exc:
        root_file = None
        open_exception = repr(exc)
    else:
        open_exception = ""
    if not root_file or root_file.IsZombie():
        return {
            "sample_id": sample_id,
            "sample_kind": sample_kind,
            "promptness": promptness,
            "photon_beam": photon_beam,
            "input_role": input_role,
            "source_path": source_path,
            "open_status": "failed_to_open",
            "best_tree": "",
            "tree_entries": "",
            "total_trees": 0,
            "branch_count": 0,
            "dca_branches_present": "",
            "dip3d_observable_ready": "false",
            "dls3d_observable_ready": "false",
            "candidate_branches_present": "",
            "data_selection_branches_present": "",
            "mc_truth_branches_present": "",
            "helpful_topology_branches_present": "",
            "missing_dca_branches": ";".join(DCA_BRANCHES),
            "missing_candidate_branches": ";".join(CANDIDATE_BRANCHES),
            "missing_data_selection_branches": ";".join(DATA_SELECTION_BRANCHES) if sample_kind == "data" else "",
            "missing_mc_truth_branches": ";".join(MC_TRUTH_BRANCHES) if sample_kind == "mc" else "",
            "observable_recommendation": "blocked_unopenable_input",
            "template_audit_status": "blocked_unopenable_root_file",
            "blocking_reason": f"ROOT could not open the file: {open_exception}".strip(),
        }

    trees = tree_entries(root_file)
    root_file.Close()
    if not trees:
        return {
            "sample_id": sample_id,
            "sample_kind": sample_kind,
            "promptness": promptness,
            "photon_beam": photon_beam,
            "input_role": input_role,
            "source_path": source_path,
            "open_status": "opened_no_ttrees",
            "best_tree": "",
            "tree_entries": "",
            "total_trees": 0,
            "branch_count": 0,
            "dca_branches_present": "",
            "dip3d_observable_ready": "false",
            "dls3d_observable_ready": "false",
            "candidate_branches_present": "",
            "data_selection_branches_present": "",
            "mc_truth_branches_present": "",
            "helpful_topology_branches_present": "",
            "missing_dca_branches": ";".join(DCA_BRANCHES),
            "missing_candidate_branches": ";".join(CANDIDATE_BRANCHES),
            "missing_data_selection_branches": ";".join(DATA_SELECTION_BRANCHES) if sample_kind == "data" else "",
            "missing_mc_truth_branches": ";".join(MC_TRUTH_BRANCHES) if sample_kind == "mc" else "",
            "observable_recommendation": "blocked_no_tree",
            "template_audit_status": "blocked_no_ttree",
            "blocking_reason": "no TTree objects found",
        }

    best = max(trees, key=lambda item: score_tree(item["branches"], sample_kind))
    names = best["branches"]
    dca_present, dca_missing = summarize_branch_group(names, DCA_BRANCHES)
    candidate_present, candidate_missing = summarize_branch_group(names, CANDIDATE_BRANCHES)
    data_present, data_missing = summarize_branch_group(names, DATA_SELECTION_BRANCHES)
    mc_present, mc_missing = summarize_branch_group(names, MC_TRUTH_BRANCHES)
    topology_present, _ = summarize_branch_group(names, HELPFUL_TOPOLOGY_BRANCHES)
    dip3d_ready = all(name in names for name in DIP3D_BRANCHES)
    dls3d_ready = all(name in names for name in DLS3D_BRANCHES)

    reasons: list[str] = []
    cautions: list[str] = []
    if not dls3d_ready:
        reasons.append("missing DsvpvDistance/DsvpvDisErr branches needed for DLS3D")
    if not dip3d_ready:
        cautions.append("Dip3D/Dip3derr missing; use DLS3D unless strict IP3D is required")
    if candidate_missing:
        reasons.append("missing candidate mass/pt/rapidity branches")
    if sample_kind == "data" and len(data_present) < 3:
        reasons.append("missing final canonical data selection helper branches")
    if sample_kind == "mc" and not mc_present:
        reasons.append("missing MC truth/template-classification branches")
    if int(best["entries"]) <= 0:
        reasons.append("best tree has zero entries")

    if reasons:
        status = "blocked_missing_template_branches"
    elif sample_kind == "data":
        status = "data_dls3d_branch_ready" if not dip3d_ready else "data_dip3d_and_dls3d_branch_ready"
    else:
        status = "mc_dls3d_template_branch_ready" if not dip3d_ready else "mc_dip3d_and_dls3d_template_branch_ready"

    observable_recommendation = (
        "DLS3D = DsvpvDistance/DsvpvDisErr"
        if dls3d_ready and not dip3d_ready
        else "Dip3D or DLS3D"
        if dls3d_ready and dip3d_ready
        else "blocked_missing_DLS3D"
    )

    return {
        "sample_id": sample_id,
        "sample_kind": sample_kind,
        "promptness": promptness,
        "photon_beam": photon_beam,
        "input_role": input_role,
        "source_path": source_path,
        "open_status": "opened",
        "best_tree": best["tree"],
        "tree_entries": int(best["entries"]),
        "total_trees": len(trees),
        "branch_count": len(names),
        "dca_branches_present": ";".join(dca_present),
        "dip3d_observable_ready": str(dip3d_ready).lower(),
        "dls3d_observable_ready": str(dls3d_ready).lower(),
        "candidate_branches_present": ";".join(candidate_present),
        "data_selection_branches_present": ";".join(data_present),
        "mc_truth_branches_present": ";".join(mc_present),
        "helpful_topology_branches_present": ";".join(topology_present),
        "missing_dca_branches": ";".join(dca_missing),
        "missing_candidate_branches": ";".join(candidate_missing),
        "missing_data_selection_branches": ";".join(data_missing) if sample_kind == "data" else "",
        "missing_mc_truth_branches": ";".join(mc_missing) if sample_kind == "mc" else "",
        "observable_recommendation": observable_recommendation,
        "template_audit_status": status,
        "blocking_reason": "; ".join(reasons + cautions),
    }


def official_mc_input_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    selected = [
        row
        for row in rows
        if row.get("promptness") in {"prompt", "nonprompt"}
        and row.get("photon_beam") in {"PhotonBeamA", "PhotonBeamB"}
    ]
    selected.sort(key=lambda row: (row["photon_beam"], row["promptness"]))
    return selected


def build_audit(args: argparse.Namespace) -> dict[str, Any]:
    import ROOT  # type: ignore

    ROOT.gROOT.SetBatch(True)
    mc_validation_csv = resolve(args.mc_validation_csv)
    data_manifest = resolve(args.data_manifest)
    out_csv = resolve(args.out_csv)
    out_json = resolve(args.out_json)

    rows: list[dict[str, Any]] = []
    final_data_paths = manifest_lines(data_manifest)
    for index, data_path in enumerate(sample_data_paths(final_data_paths, args.data_files_to_probe)):
        rows.append(
            inspect_root_path(
                ROOT=ROOT,
                sample_id=f"data_canonical_probe_{index:03d}",
                sample_kind="data",
                promptness="data",
                photon_beam="mixed",
                input_role="final_canonical_data_skim",
                source_path=data_path,
                eos_xrootd_prefix=args.eos_xrootd_prefix,
            )
        )

    official_rows = official_mc_input_rows(read_csv(mc_validation_csv))
    for row in official_rows:
        source_id = row["source_id"]
        promptness = row["promptness"]
        beam = row["photon_beam"]
        skim = skim_path(row)
        if skim:
            rows.append(
                inspect_root_path(
                    ROOT=ROOT,
                    sample_id=f"{source_id}_skim",
                    sample_kind="mc",
                    promptness=promptness,
                    photon_beam=beam,
                    input_role="official_twiki_resolved_skim",
                    source_path=skim,
                    eos_xrootd_prefix=args.eos_xrootd_prefix,
                )
            )
        forest = forest_first_root_path(row)
        if forest:
            rows.append(
                inspect_root_path(
                    ROOT=ROOT,
                    sample_id=f"{source_id}_forest_first",
                    sample_kind="mc",
                    promptness=promptness,
                    photon_beam=beam,
                    input_role="official_twiki_forest_first_file",
                    source_path=forest,
                    eos_xrootd_prefix=args.eos_xrootd_prefix,
                )
            )

    write_csv(out_csv, rows, AUDIT_COLUMNS)
    data_rows = [row for row in rows if row["sample_kind"] == "data"]
    mc_rows = [row for row in rows if row["sample_kind"] == "mc"]
    ready_data = [row for row in data_rows if str(row["template_audit_status"]).startswith("data_")]
    ready_mc = [row for row in mc_rows if str(row["template_audit_status"]).startswith("mc_")]
    data_dip3d_ready = [row for row in data_rows if row["dip3d_observable_ready"] == "true"]
    data_dls3d_ready = [row for row in data_rows if row["dls3d_observable_ready"] == "true"]
    mc_dip3d_ready = [row for row in ready_mc if row["dip3d_observable_ready"] == "true"]
    mc_dls3d_ready = [row for row in ready_mc if row["dls3d_observable_ready"] == "true"]
    ready_source_ids = {
        str(row["sample_id"]).replace("_skim", "").replace("_forest_first", "")
        for row in ready_mc
    }
    required_source_ids = {row["source_id"] for row in official_rows}
    missing_source_ids = sorted(required_source_ids - ready_source_ids)
    dls3d_ready = len(ready_data) == len(data_rows) and not missing_source_ids and len(required_source_ids) == 4
    dip3d_ready = (
        dls3d_ready
        and len(data_dip3d_ready) == len(data_rows)
        and len(mc_dip3d_ready) >= len(required_source_ids)
    )
    payload = {
        "status": (
            "final_dip3d_and_dls3d_template_branch_inputs_ready"
            if dip3d_ready
            else "final_dls3d_template_branch_inputs_ready_dip3d_missing_in_data"
            if dls3d_ready
            else "blocked_final_dca_template_branch_inputs"
        ),
        "promotion_status": "branch_readiness_only_not_prompt_fraction_promoted",
        "accepted_scope_requested": (
            "Branch-level readiness audit for final DCA prompt-fraction templates; "
            "not a prompt-fraction fit or correction input."
        ),
        "data_manifest": rel(data_manifest),
        "data_manifest_sha256": sha256(data_manifest),
        "data_manifest_root_files": len(final_data_paths),
        "data_files_probed": len(data_rows),
        "data_files_ready": len(ready_data),
        "data_files_dls3d_ready": len(data_dls3d_ready),
        "data_files_dip3d_ready": len(data_dip3d_ready),
        "official_mc_source_rows": len(official_rows),
        "required_official_mc_sources": sorted(required_source_ids),
        "mc_input_rows_probed": len(mc_rows),
        "mc_input_rows_ready": len(ready_mc),
        "mc_input_rows_dls3d_ready": len(mc_dls3d_ready),
        "mc_input_rows_dip3d_ready": len(mc_dip3d_ready),
        "official_mc_sources_with_ready_input": sorted(ready_source_ids),
        "official_mc_sources_missing_ready_input": missing_source_ids,
        "ready_mc_skim_rows": sum(
            1
            for row in ready_mc
            if row["input_role"] == "official_twiki_resolved_skim"
        ),
        "ready_mc_forest_first_file_rows": sum(
            1
            for row in ready_mc
            if row["input_role"] == "official_twiki_forest_first_file"
        ),
        "dca_branches_required": DCA_BRANCHES,
        "dip3d_branches_checked": DIP3D_BRANCHES,
        "dls3d_branches_checked": DLS3D_BRANCHES,
        "recommended_template_observable": (
            "DLS3D = DsvpvDistance/DsvpvDisErr"
            if dls3d_ready and not dip3d_ready
            else "Dip3D or DLS3D"
            if dip3d_ready
            else "none_until_blockers_resolved"
        ),
        "candidate_branches_required": CANDIDATE_BRANCHES,
        "data_selection_branches_checked": DATA_SELECTION_BRANCHES,
        "mc_truth_branches_checked": MC_TRUTH_BRANCHES,
        "blocking_rows": [
            {
                "sample_id": row["sample_id"],
                "input_role": row["input_role"],
                "blocking_reason": row["blocking_reason"],
                "missing_dca_branches": row["missing_dca_branches"],
                "missing_candidate_branches": row["missing_candidate_branches"],
                "missing_mc_truth_branches": row["missing_mc_truth_branches"],
            }
            for row in rows
            if str(row["template_audit_status"]).startswith("blocked")
        ],
        "caution_rows": [
            {
                "sample_id": row["sample_id"],
                "input_role": row["input_role"],
                "caution": row["blocking_reason"],
                "observable_recommendation": row["observable_recommendation"],
            }
            for row in rows
            if not str(row["template_audit_status"]).startswith("blocked")
            and "Dip3D/Dip3derr missing" in str(row["blocking_reason"])
        ],
        "next_step": (
            "Build final DLS3D histograms/templates from the ready official MC inputs and "
            "sideband-treated final canonical data; reforest only if strict Dip3D/IP3D is required."
            if dls3d_ready
            else "Resolve missing DCA/template branches or select alternate official source files before fitting."
        ),
        "outputs": {
            "audit_csv": rel(out_csv),
            "audit_csv_sha256": sha256(out_csv),
            "summary_json": rel(out_json),
        },
    }
    write_json(out_json, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mc-validation-csv", type=Path, default=DEFAULT_MC_VALIDATION_CSV)
    parser.add_argument("--data-manifest", type=Path, default=DEFAULT_DATA_MANIFEST)
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--data-files-to-probe", type=int, default=12)
    parser.add_argument("--eos-xrootd-prefix", default="")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    build_audit(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
