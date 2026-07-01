#!/usr/bin/env python3
"""Inspect ROOT files and write a compact schema/entry JSON report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import ROOT


def inspect(path: str, tree_name: str) -> dict:
    result = {
        "path": path,
        "opened": False,
        "keys": [],
        "tree": tree_name,
        "tree_found": False,
        "entries": None,
        "branches": [],
        "error": None,
    }
    try:
        root_file = ROOT.TFile.Open(path, "READ")
        if not root_file or root_file.IsZombie():
            result["error"] = "TFile.Open returned null or zombie"
            return result
        result["opened"] = True
        result["keys"] = [
            {"name": key.GetName(), "class": key.GetClassName()}
            for key in root_file.GetListOfKeys()
        ]
        tree = root_file.Get(tree_name)
        if not tree:
            return result
        result["tree_found"] = True
        result["entries"] = int(tree.GetEntries())
        result["branches"] = [
            {
                "name": branch.GetName(),
                "class": branch.GetClassName(),
                "title": branch.GetTitle(),
            }
            for branch in tree.GetListOfBranches()
        ]
        return result
    except Exception as exc:  # ROOT throws Python OSError on open failures.
        result["error"] = repr(exc)
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tree", default="Tree")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()

    reports = [inspect(path, args.tree) for path in args.paths]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(reports, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.output}")
    for report in reports:
        print(
            report["path"],
            "opened=" + str(report["opened"]),
            "tree_found=" + str(report["tree_found"]),
            "entries=" + str(report["entries"]),
            "branches=" + str(len(report["branches"])),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
