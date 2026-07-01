#!/usr/bin/env python3
"""Make the Twiki-primary DLS3D prompt-fraction scenario the canonical inputs."""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"

CANONICAL_FILES = [
    NOTE_DIR / "final_correction_inputs_template.csv",
    NOTE_DIR / "final_correction_stack_scaffold.csv",
    NOTE_DIR / "final_cross_section_preflight_report.csv",
    NOTE_DIR / "final_cross_section_preflight_summary.json",
    NOTE_DIR / "final_cross_sections.csv",
    NOTE_DIR / "final_cross_sections_summary.json",
    NOTE_DIR / "final_cross_sections_by_topology.png",
]

SCENARIO_TO_CANONICAL = {
    NOTE_DIR / "final_correction_inputs_twiki_primary_dls3d_prompt_fraction.csv": NOTE_DIR
    / "final_correction_inputs_template.csv",
    NOTE_DIR / "final_correction_stack_scaffold_twiki_primary_dls3d_prompt_fraction.csv": NOTE_DIR
    / "final_correction_stack_scaffold.csv",
}

SUMMARY_PATH = NOTE_DIR / "twiki_primary_dls3d_prompt_fraction_canonical_promotion_summary.json"


def rel(path: Path) -> str:
    return str(path.relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_with_parent(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main() -> int:
    for src in SCENARIO_TO_CANONICAL:
        if not src.exists():
            raise FileNotFoundError(src)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = NOTE_DIR / "canonical_backups" / f"pre_twiki_primary_dls3d_prompt_fraction_{timestamp}"
    backup_dir.mkdir(parents=True, exist_ok=False)

    backups: dict[str, dict[str, str]] = {}
    for canonical in CANONICAL_FILES:
        if not canonical.exists():
            continue
        backup = backup_dir / canonical.name
        copy_with_parent(canonical, backup)
        backups[rel(canonical)] = {
            "backup": rel(backup),
            "sha256": sha256(backup),
        }

    promoted: dict[str, dict[str, str]] = {}
    for src, dst in SCENARIO_TO_CANONICAL.items():
        copy_with_parent(src, dst)
        promoted[rel(dst)] = {
            "source": rel(src),
            "source_sha256": sha256(src),
            "canonical_sha256": sha256(dst),
        }

    summary = {
        "status": "twiki_primary_dls3d_prompt_fraction_scenario_promoted_to_canonical_inputs",
        "backup_dir": rel(backup_dir),
        "backups": backups,
        "promoted": promoted,
        "next_required_action": "Rerun scripts/compute_final_cross_sections.py --compute on the canonical paths.",
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
