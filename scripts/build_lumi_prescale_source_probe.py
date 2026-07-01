#!/usr/bin/env python3
"""Probe the luminosity/prescale tooling gap behind the normalization blocker.

This script does not compute or promote final luminosities. It records whether the
workspace and the authenticated lxplus environment currently have the tools needed to
run the BRIL/trigger-prescale audit named by the reproduction workflow.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
VENDOR = WORKDIR / "vendor" / "python"
RUN_DIR = WORKDIR / "master_agent" / "real_cern_derivation_run_2026-06-15"
OUTDIR = RUN_DIR / "parallel_agents" / "lumi_prescale_source_probe"
REMOTE = "tewaldjr@lxplus930.cern.ch"

if VENDOR.exists() and str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

CONTRACT = WORKDIR / "master_agent" / "contracts" / "analysis_contract.yaml"
NORMALIZATION_CONSTANTS = (
    WORKDIR
    / "master_agent"
    / "acquisition_derivation_run_2026-06-15"
    / "derived_artifacts"
    / "normalization_constants.csv"
)
GOOD_ZDC_JSON = (
    WORKDIR
    / "output"
    / "analysis_note"
    / "certification_jsons"
    / "Cert_Collisions2023HI_374288_375823_Good_ZDC_Golden.json"
)
TRIGGER_FAMILY_AUDIT = WORKDIR / "output" / "analysis_note" / "final_trigger_lumi_family_audit.csv"
BRILWS_CLICOMMONARGS = VENDOR / "brilws" / "cli" / "clicommonargs.py"
SQLALCHEMY_FRONTIER_MODULE = VENDOR / "sqlalchemy" / "dialects" / "oracle" / "frontier.py"
CX_ORACLE_MODULE = VENDOR / "cx_Oracle.py"

PROMOTION_STATUS = "source_probe_only_not_lumi_prescale_audit"

CHECK_COLUMNS = [
    "check_id",
    "scope",
    "command",
    "returncode",
    "status",
    "key_result",
    "evidence_status",
    "blocker_implication",
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_command(command: list[str], timeout: int = 60, env: dict[str, str] | None = None) -> dict[str, Any]:
    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        return {
            "command": " ".join(command),
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")
        timeout_note = f"TIMEOUT after {timeout}s"
        return {
            "command": " ".join(command),
            "returncode": 124,
            "stdout": stdout,
            "stderr": "\n".join(item for item in [stderr, timeout_note] if item),
        }


def run_remote(command: str, timeout: int = 60) -> dict[str, Any]:
    setup = "source /cvmfs/cms.cern.ch/cmsset_default.sh >/dev/null 2>&1 || true"
    full_command = f"{setup}; {command}"
    shell_command = f"ssh {shlex.quote(REMOTE)} {shlex.quote(full_command)}"
    result = subprocess.run(
        ["/bin/zsh", "-lc", shell_command],
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return {
        "command": full_command,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def first_nonempty(stdout: str) -> str:
    for line in stdout.splitlines():
        if line.strip():
            return line.strip()
    return ""


def diagnostic_line(stdout: str, stderr: str) -> str:
    if first_nonempty(stdout):
        return first_nonempty(stdout)
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def row(
    check_id: str,
    scope: str,
    result: dict[str, Any],
    status: str,
    key_result: str,
    evidence_status: str,
    blocker_implication: str,
) -> dict[str, Any]:
    return {
        "check_id": check_id,
        "scope": scope,
        "command": result["command"],
        "returncode": result["returncode"],
        "status": status,
        "key_result": key_result,
        "evidence_status": evidence_status,
        "blocker_implication": blocker_implication,
    }


def vendor_env() -> dict[str, str]:
    env = os.environ.copy()
    pythonpath = str(VENDOR)
    if env.get("PYTHONPATH"):
        pythonpath = f"{pythonpath}{os.pathsep}{env['PYTHONPATH']}"
    env["PYTHONPATH"] = pythonpath
    return env


def local_brilws_version() -> str:
    try:
        return importlib.metadata.version("brilws")
    except importlib.metadata.PackageNotFoundError:
        return ""


def local_package_version(package_name: str) -> str:
    try:
        return importlib.metadata.version(package_name)
    except importlib.metadata.PackageNotFoundError:
        return ""


def local_brilws_requires_dist() -> list[str]:
    try:
        requires = importlib.metadata.distribution("brilws").metadata.get_all("Requires-Dist")
    except importlib.metadata.PackageNotFoundError:
        return []
    return list(requires or [])


def local_frontier_import_present() -> bool:
    if not BRILWS_CLICOMMONARGS.exists():
        return False
    return "from sqlalchemy.dialects.oracle import frontier" in BRILWS_CLICOMMONARGS.read_text()


def local_frontier_module_present() -> bool:
    return importlib.util.find_spec("sqlalchemy.dialects.oracle.frontier") is not None


def local_frontier_module_is_workspace_shim() -> bool:
    if not SQLALCHEMY_FRONTIER_MODULE.exists():
        return False
    text = SQLALCHEMY_FRONTIER_MODULE.read_text()
    return (
        "CLI startup diagnostics" in text
        and "cannot execute luminosity or prescale queries" in text
    )


def local_cx_oracle_module_is_oracledb_bridge() -> bool:
    if not CX_ORACLE_MODULE.exists():
        return False
    text = CX_ORACLE_MODULE.read_text()
    return "import oracledb as _oracledb" in text and "oracledb_version" in text


def local_package_importable(package_name: str) -> bool:
    return importlib.util.find_spec(package_name) is not None


def local_module_attr(module_name: str, attr_name: str) -> str:
    try:
        module = importlib.import_module(module_name)
    except Exception:
        return ""
    return str(getattr(module, attr_name, ""))


def local_sqlalchemy_frontier_engine_probe() -> dict[str, Any]:
    code = (
        "from sqlalchemy.dialects.oracle import frontier; "
        "from sqlalchemy import create_engine; "
        "create_engine('oracle+frontier://cmsfrontier.cern.ch:8000/LumiCalc')"
    )
    return run_command([sys.executable, "-c", code], timeout=60, env=vendor_env())


def local_sqlalchemy_cx_oracle_engine_probe() -> dict[str, Any]:
    code = (
        "from sqlalchemy import create_engine; "
        "create_engine('oracle+cx_oracle://cms_lumi_prod:dummy@cms_orcon_adg.cern.ch')"
    )
    return run_command([sys.executable, "-c", code], timeout=60, env=vendor_env())


def local_brilcalc_probe(argv: list[str], timeout: int = 60) -> dict[str, Any]:
    code = (
        "from brilws.cli.brilcalc_main import brilcalc_main; "
        "import sys; "
        f"sys.argv={argv!r}; "
        "brilcalc_main()"
    )
    return run_command([sys.executable, "-c", code], timeout=timeout, env=vendor_env())


def local_brilcalc_lumi_query_smoke_probe() -> dict[str, Any]:
    return local_brilcalc_probe(
        [
            "brilcalc",
            "lumi",
            "-i",
            '{"374804":[[1,1]]}',
            "--byls",
            "--without-checkjson",
            "--output-style",
            "csv",
            "-u",
            "/nb",
        ],
        timeout=25,
    )


def read_json_stats(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text())
    runs = sorted(int(run) for run in data)
    lumis = sum(hi - lo + 1 for values in data.values() for lo, hi in values)
    intervals = sum(len(values) for values in data.values())
    return {
        "runs": len(runs),
        "run_min": min(runs),
        "run_max": max(runs),
        "lumisections": lumis,
        "intervals": intervals,
    }


def build_outputs(skip_remote: bool = False) -> dict[str, Any]:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    raw: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "remote": REMOTE,
        "local": {},
        "remote_checks": {},
    }
    rows: list[dict[str, Any]] = []

    version = local_brilws_version()
    sqlalchemy_version = local_package_version("SQLAlchemy") or local_package_version("sqlalchemy")
    requires_dist = local_brilws_requires_dist()
    frontier_import_present = local_frontier_import_present()
    frontier_module_present = local_frontier_module_present()
    frontier_module_is_workspace_shim = local_frontier_module_is_workspace_shim()
    pyyaml_version = local_package_version("PyYAML") or local_package_version("pyyaml")
    cx_oracle_importable = local_package_importable("cx_Oracle")
    oracledb_importable = local_package_importable("oracledb")
    cx_oracle_module_is_oracledb_bridge = local_cx_oracle_module_is_oracledb_bridge()
    cx_oracle_reported_version = local_module_attr("cx_Oracle", "version")
    oracledb_version = local_module_attr("oracledb", "version")
    cx_oracle_oracledb_version = local_module_attr("cx_Oracle", "oracledb_version")
    raw["local"]["brilws_version"] = version
    raw["local"]["sqlalchemy_version"] = sqlalchemy_version
    raw["local"]["pyyaml_version"] = pyyaml_version
    raw["local"]["brilws_requires_dist"] = requires_dist
    raw["local"]["brilws_clicommonargs"] = rel(BRILWS_CLICOMMONARGS) if BRILWS_CLICOMMONARGS.exists() else ""
    raw["local"]["brilws_frontier_import_present"] = frontier_import_present
    raw["local"]["sqlalchemy_frontier_module_present"] = frontier_module_present
    raw["local"]["sqlalchemy_frontier_module"] = (
        rel(SQLALCHEMY_FRONTIER_MODULE) if SQLALCHEMY_FRONTIER_MODULE.exists() else ""
    )
    raw["local"]["sqlalchemy_frontier_module_is_workspace_shim"] = frontier_module_is_workspace_shim
    raw["local"]["cx_oracle_importable"] = cx_oracle_importable
    raw["local"]["oracledb_importable"] = oracledb_importable
    raw["local"]["cx_oracle_module_is_oracledb_bridge"] = cx_oracle_module_is_oracledb_bridge
    raw["local"]["cx_oracle_reported_version"] = cx_oracle_reported_version
    raw["local"]["oracledb_version"] = oracledb_version
    raw["local"]["cx_oracle_oracledb_version"] = cx_oracle_oracledb_version
    rows.append(
        {
            "check_id": "local_brilws_import",
            "scope": "local_workspace",
            "command": "importlib.metadata.version('brilws')",
            "returncode": 0 if version else 1,
            "status": "present" if version else "missing",
            "key_result": version,
            "evidence_status": "workspace_dependency_probe",
            "blocker_implication": (
                "brilws is installed locally but still must provide a runnable BRIL CLI"
                if version
                else "brilws is absent locally"
            ),
        }
    )
    rows.append(
        {
            "check_id": "local_sqlalchemy_version",
            "scope": "local_workspace",
            "command": "importlib.metadata.version('SQLAlchemy')",
            "returncode": 0 if sqlalchemy_version else 1,
            "status": "present" if sqlalchemy_version else "missing",
            "key_result": sqlalchemy_version,
            "evidence_status": "workspace_dependency_probe",
            "blocker_implication": (
                "SQLAlchemy is installed locally, but the needed Oracle Frontier dialect must also be present"
                if sqlalchemy_version
                else "SQLAlchemy is absent locally"
            ),
        }
    )
    rows.append(
        {
            "check_id": "local_brilws_frontier_import",
            "scope": "local_workspace",
            "command": f"read {rel(BRILWS_CLICOMMONARGS)}",
            "returncode": 0 if frontier_import_present else 1,
            "status": "present" if frontier_import_present else "missing",
            "key_result": "from sqlalchemy.dialects.oracle import frontier"
            if frontier_import_present
            else "",
            "evidence_status": "workspace_dependency_probe",
            "blocker_implication": (
                "brilws imports the SQLAlchemy Oracle Frontier dialect during CLI startup"
                if frontier_import_present
                else "brilws Frontier import could not be confirmed in the installed CLI"
            ),
        }
    )
    rows.append(
        {
            "check_id": "local_sqlalchemy_frontier_module",
            "scope": "local_workspace",
            "command": "importlib.util.find_spec('sqlalchemy.dialects.oracle.frontier')",
            "returncode": 0 if frontier_module_present else 1,
            "status": (
                "diagnostic_shim"
                if frontier_module_is_workspace_shim
                else ("present" if frontier_module_present else "missing")
            ),
            "key_result": (
                rel(SQLALCHEMY_FRONTIER_MODULE)
                if frontier_module_is_workspace_shim
                else str(frontier_module_present)
            ),
            "evidence_status": "workspace_dependency_probe",
            "blocker_implication": (
                "a workspace shim makes the Frontier module importable for diagnostics only; real Frontier queries remain blocked"
                if frontier_module_is_workspace_shim
                else (
                    "SQLAlchemy Oracle Frontier dialect is importable locally"
                    if frontier_module_present
                    else "SQLAlchemy Oracle Frontier dialect is absent from the local Python path"
                )
            ),
        }
    )
    rows.append(
        {
            "check_id": "local_pyyaml_import",
            "scope": "local_workspace",
            "command": "importlib.metadata.version('PyYAML')",
            "returncode": 0 if pyyaml_version else 1,
            "status": "present" if pyyaml_version else "missing",
            "key_result": pyyaml_version,
            "evidence_status": "workspace_dependency_probe",
            "blocker_implication": (
                "PyYAML is available for brilws CLI startup"
                if pyyaml_version
                else "PyYAML is missing and would block brilws CLI startup"
            ),
        }
    )
    rows.append(
        {
            "check_id": "local_cx_oracle_import",
            "scope": "local_workspace",
            "command": "importlib.util.find_spec('cx_Oracle')",
            "returncode": 0 if cx_oracle_importable else 1,
            "status": (
                "oracledb_bridge"
                if cx_oracle_module_is_oracledb_bridge
                else ("present" if cx_oracle_importable else "missing")
            ),
            "key_result": (
                f"cx_Oracle.version={cx_oracle_reported_version}; "
                f"oracledb_version={cx_oracle_oracledb_version}"
                if cx_oracle_module_is_oracledb_bridge
                else str(cx_oracle_importable)
            ),
            "evidence_status": "workspace_dependency_probe",
            "blocker_implication": (
                "legacy cx_Oracle imports resolve to python-oracledb; a real BRIL luminosity query is still unvalidated"
                if cx_oracle_module_is_oracledb_bridge
                else (
                    "cx_Oracle DBAPI is importable for the default offline Oracle service path"
                    if cx_oracle_importable
                    else "cx_Oracle DBAPI is absent; default offline Oracle lumi queries cannot start"
                )
            ),
        }
    )
    rows.append(
        {
            "check_id": "local_oracledb_import",
            "scope": "local_workspace",
            "command": "importlib.util.find_spec('oracledb')",
            "returncode": 0 if oracledb_importable else 1,
            "status": "present" if oracledb_importable else "missing",
            "key_result": oracledb_version if oracledb_version else str(oracledb_importable),
            "evidence_status": "workspace_dependency_probe",
            "blocker_implication": (
                "python-oracledb is importable and backs the local cx_Oracle compatibility bridge"
                if oracledb_importable
                else "python-oracledb is absent locally"
            ),
        }
    )
    rows.append(
        {
            "check_id": "local_brilws_requires_dist",
            "scope": "local_workspace",
            "command": "importlib.metadata.distribution('brilws').metadata.get_all('Requires-Dist')",
            "returncode": 0 if version else 1,
            "status": "present" if requires_dist else "missing_or_empty",
            "key_result": "; ".join(requires_dist) if requires_dist else "0 Requires-Dist rows",
            "evidence_status": "workspace_dependency_probe",
            "blocker_implication": (
                "brilws metadata declares runtime dependencies"
                if requires_dist
                else "installed brilws metadata does not declare a packaged Frontier dialect dependency"
            ),
        }
    )

    version_probe = local_brilcalc_probe(["brilcalc", "--version"])
    raw["local"]["brilcalc_version_probe"] = version_probe
    version_stderr = version_probe["stderr"].strip()
    frontier_missing = (not frontier_module_present) or frontier_module_is_workspace_shim or (
        "frontier" in version_stderr and "ImportError" in version_stderr
    )
    rows.append(
        row(
            "local_brilcalc_version",
            "local_workspace",
            version_probe,
            "runnable" if version_probe["returncode"] == 0 else "blocked",
            diagnostic_line(version_probe["stdout"], version_stderr),
            "workspace_dependency_probe",
            (
                "local brilcalc diagnostic startup works through the workspace Frontier shim; real queries remain blocked"
                if version_probe["returncode"] == 0 and frontier_module_is_workspace_shim
                else "local brilcalc cannot start because the SQLAlchemy Oracle Frontier dialect is missing"
                if frontier_missing
                else "local brilcalc startup must be resolved before local BRIL calculations are reproducible"
            ),
        )
    )

    help_probe = local_brilcalc_probe(["brilcalc", "lumi", "--help"])
    raw["local"]["brilcalc_lumi_help_probe"] = help_probe
    rows.append(
        row(
            "local_brilcalc_lumi_help",
            "local_workspace",
            help_probe,
            "runnable" if help_probe["returncode"] == 0 else "blocked",
            diagnostic_line(help_probe["stdout"], help_probe["stderr"]),
            "workspace_dependency_probe",
            "local lumi-help startup is a prerequisite for a local brilcalc fallback",
        )
    )

    cx_oracle_engine_probe = local_sqlalchemy_cx_oracle_engine_probe()
    raw["local"]["sqlalchemy_cx_oracle_engine_probe"] = cx_oracle_engine_probe
    rows.append(
        row(
            "local_sqlalchemy_cx_oracle_engine",
            "local_workspace",
            cx_oracle_engine_probe,
            "engine_constructible" if cx_oracle_engine_probe["returncode"] == 0 else "blocked",
            diagnostic_line(cx_oracle_engine_probe["stdout"], cx_oracle_engine_probe["stderr"]),
            "workspace_dependency_probe",
            (
                "SQLAlchemy can construct a cx_Oracle engine without importing failures; no database connection or query is exercised"
                if cx_oracle_engine_probe["returncode"] == 0
                else "default offline Oracle lumi path remains blocked before any database query"
            ),
        )
    )

    frontier_engine_probe = local_sqlalchemy_frontier_engine_probe()
    raw["local"]["sqlalchemy_frontier_engine_probe"] = frontier_engine_probe
    rows.append(
        row(
            "local_sqlalchemy_frontier_engine",
            "local_workspace",
            frontier_engine_probe,
            "backend_ready" if frontier_engine_probe["returncode"] == 0 else "blocked",
            diagnostic_line(frontier_engine_probe["stdout"], frontier_engine_probe["stderr"]),
            "workspace_dependency_probe",
            (
                "SQLAlchemy can construct a Frontier engine without importing failures"
                if frontier_engine_probe["returncode"] == 0
                else "Frontier path remains diagnostic-only and cannot execute luminosity queries"
            ),
        )
    )

    query_smoke_probe = local_brilcalc_lumi_query_smoke_probe()
    raw["local"]["brilcalc_lumi_query_smoke_probe"] = query_smoke_probe
    if query_smoke_probe["returncode"] == 0:
        query_smoke_status = "query_backend_ready"
        query_smoke_implication = (
            "a bounded one-lumisection brilcalc query returned, but final luminosity and prescale products remain unpromoted"
        )
    elif query_smoke_probe["returncode"] == 124:
        query_smoke_status = "db_connect_timeout"
        query_smoke_implication = (
            "the bounded brilcalc query reached the DB connect/query stage but did not return within the timeout"
        )
    else:
        query_smoke_status = "blocked"
        query_smoke_implication = (
            "the bounded brilcalc query still fails before producing a luminosity row"
        )
    rows.append(
        row(
            "local_brilcalc_lumi_query_smoke",
            "local_workspace",
            query_smoke_probe,
            query_smoke_status,
            diagnostic_line(query_smoke_probe["stdout"], query_smoke_probe["stderr"]),
            "bounded_one_lumisection_query_smoke",
            query_smoke_implication,
        )
    )

    good_zdc_stats = read_json_stats(GOOD_ZDC_JSON)
    raw["local"]["good_zdc_json_stats"] = good_zdc_stats
    rows.append(
        {
            "check_id": "local_good_zdc_json",
            "scope": "local_workspace",
            "command": f"read {rel(GOOD_ZDC_JSON)}",
            "returncode": 0,
            "status": "present",
            "key_result": (
                f"{good_zdc_stats['runs']} runs, {good_zdc_stats['lumisections']} lumisections, "
                f"run range {good_zdc_stats['run_min']}-{good_zdc_stats['run_max']}"
            ),
            "evidence_status": "certification_json_present",
            "blocker_implication": "certification mask exists, but integrated luminosity and prescales are still absent",
        }
    )

    if not skip_remote:
        remote_specs = [
            (
                "remote_identity",
                "hostname; date -u",
                "remote_access_probe",
                "authenticated lxplus route",
            ),
            (
                "remote_voms_timeleft",
                "voms-proxy-info -timeleft",
                "remote_access_probe",
                "VOMS proxy lifetime for DAS/remote data checks",
            ),
            (
                "remote_dasgoclient",
                "command -v dasgoclient",
                "remote_access_probe",
                "DAS client availability",
            ),
            (
                "remote_brilcalc_default_path",
                "command -v brilcalc",
                "remote_bril_tool_probe",
                "brilcalc on default lxplus PATH",
            ),
            (
                "remote_brilcalc_cvmfs_find",
                "find /cvmfs/cms-bril.cern.ch -maxdepth 4 -name brilcalc -type f 2>/dev/null | head -20",
                "remote_bril_tool_probe",
                "brilcalc in standard BRIL CVMFS locations",
            ),
            (
                "remote_python_brilws_import",
                "python3 - <<'PY'\nimport importlib.util\nprint(bool(importlib.util.find_spec('brilws')))\nPY",
                "remote_bril_tool_probe",
                "remote Python brilws importability",
            ),
        ]
        for check_id, command, evidence_status, implication in remote_specs:
            result = run_remote(command, timeout=90)
            raw["remote_checks"][check_id] = result
            stdout = result["stdout"].strip()
            stderr = result["stderr"].strip()
            present = result["returncode"] == 0 and bool(stdout)
            if check_id == "remote_brilcalc_default_path" and result["returncode"] != 0:
                present = False
            if check_id == "remote_brilcalc_cvmfs_find":
                present = result["returncode"] == 0 and bool(stdout)
            if check_id == "remote_python_brilws_import":
                present = result["returncode"] == 0 and first_nonempty(stdout) == "True"
            rows.append(
                row(
                    check_id,
                    "lxplus",
                    result,
                    "present" if present else "missing_or_empty",
                    diagnostic_line(stdout, stderr),
                    evidence_status,
                    implication if present else f"{implication} is missing in the checked environment",
                )
            )

    commands_path = OUTDIR / "lumi_prescale_source_probe_commands.txt"
    commands_path.write_text(
        "\n".join(str(item["command"]) for item in rows) + "\n",
        encoding="utf-8",
    )
    raw_path = OUTDIR / "remote_probe_raw.json"
    raw_path.write_text(json.dumps(raw, indent=2, sort_keys=True) + "\n")
    checks_path = OUTDIR / "lumi_prescale_source_probe_checks.csv"
    write_csv(checks_path, CHECK_COLUMNS, rows)

    remote_voms = next((item for item in rows if item["check_id"] == "remote_voms_timeleft"), None)
    voms_seconds = 0
    if remote_voms and str(remote_voms["key_result"]).isdigit():
        voms_seconds = int(remote_voms["key_result"])
    remote_brilcalc_rows = [
        item
        for item in rows
        if item["check_id"] in {"remote_brilcalc_default_path", "remote_brilcalc_cvmfs_find"}
    ]
    local_cli_rows = [
        item
        for item in rows
        if item["check_id"] in {"local_brilcalc_version", "local_brilcalc_lumi_help"}
    ]
    local_backend_rows = [
        item
        for item in rows
        if item["check_id"]
        in {"local_sqlalchemy_cx_oracle_engine", "local_sqlalchemy_frontier_engine"}
    ]
    local_query_backend_rows = [
        item for item in rows if item["check_id"] == "local_brilcalc_lumi_query_smoke"
    ]
    summary = {
        "accepted_scope_requested": "Luminosity/prescale source and tooling probe; not final luminosity, prescale, or trigger correction.",
        "promotion_status": PROMOTION_STATUS,
        "timestamp_utc": raw["timestamp_utc"],
        "contract": rel(CONTRACT),
        "contract_sha256": sha256(CONTRACT),
        "normalization_constants": rel(NORMALIZATION_CONSTANTS),
        "normalization_constants_sha256": sha256(NORMALIZATION_CONSTANTS),
        "good_zdc_json": rel(GOOD_ZDC_JSON),
        "good_zdc_json_sha256": sha256(GOOD_ZDC_JSON),
        "trigger_family_audit": rel(TRIGGER_FAMILY_AUDIT),
        "trigger_family_audit_sha256": sha256(TRIGGER_FAMILY_AUDIT),
        "checks_csv": rel(checks_path),
        "checks_csv_sha256": sha256(checks_path),
        "commands_txt": rel(commands_path),
        "commands_txt_sha256": sha256(commands_path),
        "raw_probe_json": rel(raw_path),
        "raw_probe_json_sha256": sha256(raw_path),
        "check_rows": len(rows),
        "remote_checks_enabled": not skip_remote,
        "remote_voms_timeleft_seconds": voms_seconds,
        "remote_dasgoclient_present": any(
            item["check_id"] == "remote_dasgoclient" and item["status"] == "present"
            for item in rows
        ),
        "remote_brilcalc_present_rows": sum(item["status"] == "present" for item in remote_brilcalc_rows),
        "local_brilws_version": version,
        "local_sqlalchemy_version": sqlalchemy_version,
        "local_pyyaml_version": pyyaml_version,
        "local_brilws_frontier_import_present": frontier_import_present,
        "local_frontier_module_present": frontier_module_present,
        "local_frontier_module_is_workspace_shim": frontier_module_is_workspace_shim,
        "local_brilws_requires_dist_count": len(requires_dist),
        "local_brilcalc_runnable_rows": sum(item["status"] == "runnable" for item in local_cli_rows),
        "local_sqlalchemy_cx_oracle_engine_constructible_rows": sum(
            item["check_id"] == "local_sqlalchemy_cx_oracle_engine"
            and item["status"] == "engine_constructible"
            for item in local_backend_rows
        ),
        "local_sqlalchemy_frontier_engine_constructible_rows": sum(
            item["check_id"] == "local_sqlalchemy_frontier_engine"
            and item["status"] == "engine_constructible"
            for item in local_backend_rows
        ),
        "local_brilcalc_lumi_query_smoke_rows": len(local_query_backend_rows),
        "local_brilcalc_lumi_query_timeout_rows": sum(
            item["status"] == "db_connect_timeout" for item in local_query_backend_rows
        ),
        "local_brilcalc_query_backend_ready_rows": sum(
            item["status"] == "query_backend_ready" for item in local_query_backend_rows
        ),
        "local_frontier_dialect_missing": frontier_missing,
        "local_cx_oracle_importable": cx_oracle_importable,
        "local_cx_oracle_module_is_oracledb_bridge": cx_oracle_module_is_oracledb_bridge,
        "local_cx_oracle_reported_version": cx_oracle_reported_version,
        "local_oracledb_importable": oracledb_importable,
        "local_oracledb_version": oracledb_version,
        "good_zdc_json_runs": good_zdc_stats["runs"],
        "good_zdc_json_lumisections": good_zdc_stats["lumisections"],
        "remaining_blockers": [
            "local brilcalc diagnostic commands start and the cx_Oracle/oracledb engine is constructible, but no query-capable Oracle or Frontier luminosity path has been validated",
            "real CMS SQLAlchemy Oracle Frontier dialect or accepted equivalent is missing",
            "cx_Oracle compatibility now resolves through python-oracledb, but DB connectivity, authentication, and BRIL query semantics remain unproven",
            "run-by-run integrated luminosity over the Good-ZDC mask is not derived",
            "low-pT effective-luminosity versus prescale decomposition is unresolved",
            "high-pT trigger overlap/exclusivity, HFET scale, and prescale audit are missing",
            "D0-binned trigger-correction inputs remain unpromoted",
        ],
    }

    summary_path = OUTDIR / "lumi_prescale_source_probe_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    questions_path = OUTDIR / "open_questions.md"
    questions_path.write_text(
        "\n".join(
            [
                "# Luminosity/Prescale Source-Probe Open Questions",
                "",
                "- Which supported BRIL runtime should be used for the 2023 HI Good-ZDC luminosity calculation?",
                "- Is the low-pT effective luminosity already prescale-collapsed, or should it be combined with a separate prescale factor?",
                "- Which high-pT trigger-overlap and HFET-scale inputs define the final 5-12 GeV normalization?",
                "- What normtag and per-HLT luminosity commands were used for the analysis note values?",
                "- Can a reviewer provide an accepted Frontier-enabled brilcalc environment or frozen per-HLT luminosity table?",
                "",
            ]
        )
    )
    summary["open_questions"] = rel(questions_path)
    summary["open_questions_sha256"] = sha256(questions_path)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-remote", action="store_true", help="Run only local dependency and JSON checks.")
    args = parser.parse_args()
    build_outputs(skip_remote=args.skip_remote)


if __name__ == "__main__":
    main()
