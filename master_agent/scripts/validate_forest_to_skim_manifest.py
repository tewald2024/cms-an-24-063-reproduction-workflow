#!/usr/bin/env python3
"""Lightweight structural validator for forest-to-skim handoff manifests.

The validator intentionally uses only the Python standard library. It checks
for the sections and status markers that downstream agents need before they can
treat a skim as an accepted input. It does not replace ROOT-level branch audits
or reviewer sign-off.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


REQUIRED_TOP_LEVEL = [
    "metadata",
    "source_forests",
    "skim_configuration",
    "output_products",
    "validation",
    "promotion",
]

REQUIRED_MARKERS = [
    "source_path",
    "output_path",
    "skim_mode",
    "status",
    "downstream_tasks_allowed",
    "downstream_tasks_blocked",
]

ACCEPTED_STATUSES = {
    "accepted_canonical",
    "accepted_limited",
    "candidate",
    "rejected",
}


def load_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SystemExit(f"ERROR: could not read {path}: {exc}") from exc


def top_level_keys(text: str) -> set[str]:
    keys: set[str] = set()
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.match(r"^([A-Za-z0-9_]+):\s*(?:#.*)?$", line)
        if match:
            keys.add(match.group(1))
    return keys


def status_values(text: str) -> set[str]:
    values: set[str] = set()
    for match in re.finditer(r"(?m)^\s*(?:-\s*)?status:\s*[\"']?([^\"'\n#]+)", text):
        values.add(match.group(1).strip())
    return values


def validate(path: Path) -> list[str]:
    text = load_text(path)
    failures: list[str] = []

    keys = top_level_keys(text)
    for key in REQUIRED_TOP_LEVEL:
        if key not in keys:
            failures.append(f"missing top-level section: {key}")

    for marker in REQUIRED_MARKERS:
        marker_pattern = rf"(?m)^\s*(?:-\s*)?{re.escape(marker)}\s*:"
        if re.search(marker_pattern, text) is None:
            failures.append(f"missing required marker: {marker}")

    statuses = status_values(text)
    if not statuses:
        failures.append("no status values found")
    else:
        unknown = sorted(statuses - ACCEPTED_STATUSES)
        if unknown:
            failures.append("unknown status value(s): " + ", ".join(unknown))

    if "accepted_canonical" in statuses:
        for marker in ("branch_schema_report", "skim_validation_report", "merge_validation_report"):
            if marker not in text:
                failures.append(f"accepted_canonical manifest missing reference to {marker}")

    if "accepted_limited" in statuses:
        for marker in ("limitations", "downstream_tasks_allowed", "downstream_tasks_blocked"):
            marker_pattern = rf"(?m)^\s*(?:-\s*)?{re.escape(marker)}\s*:"
            if re.search(marker_pattern, text) is None:
                failures.append(f"accepted_limited manifest missing {marker}")

    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Path to output_skim_manifest.yaml")
    args = parser.parse_args(argv)

    failures = validate(args.manifest)
    if failures:
        print("FAIL forest-to-skim manifest validation")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("PASS forest-to-skim manifest validation")
    return 0


if __name__ == "__main__":
    sys.exit(main())
