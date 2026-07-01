#!/usr/bin/env python3
"""Build a public-safe source snapshot for the analysis workflow.

The working directory contains large data products, generated ROOT files,
vendored Python packages, logs, private note PDFs, and temporary run artifacts.
This script creates a clean source-code repository snapshot that can be pushed
to a public GitHub repository without publishing the raw working tree.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_OUT = Path("/private/tmp/cms-an-24-063-public")

SOURCE_ROOTS = [
    Path("scripts"),
    Path("cmssw_hf_gap_sidecar"),
    Path("plots"),
    Path("master_agent/scripts"),
    Path("master_agent/contracts"),
    Path("master_agent/checklists"),
    Path("external_HIForestSetupPbPbRun2025_Run3PbPbUPC_MITHIGForwardStudies"),
    Path("omstools"),
    Path("output/analysis_note/rebuilt_cms_an"),
]

ALLOWED_SUFFIXES = {
    "",
    ".C",
    ".Makefile",
    ".cfg",
    ".cc",
    ".cpp",
    ".csv",
    ".h",
    ".json",
    ".md",
    ".py",
    ".sh",
    ".sub",
    ".tex",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}

ALLOWED_NAMES = {"Makefile", "LICENSE", "README", "README.md"}

SKIP_PARTS = {
    ".cache",
    ".git",
    "__pycache__",
    "build",
    "logs",
    "node_modules",
    "tmp",
    "vendor",
}

SKIP_SUFFIXES = {
    ".a",
    ".cache-9",
    ".cache-11",
    ".dylib",
    ".gif",
    ".h5",
    ".jpg",
    ".jpeg",
    ".jsonl",
    ".log",
    ".npy",
    ".npz",
    ".pdf",
    ".pem",
    ".png",
    ".pyc",
    ".root",
    ".so",
    ".tgz",
    ".zip",
}

EXPLICIT_EXCLUDE = {
    Path("omstools/env.py"),
}

EXPLICIT_INCLUDE = [
    Path("output/analysis_note/rebuilt_cms_an/professor_handoff_packet.md"),
    Path("output/analysis_note/rebuilt_cms_an/reviewer_signoff_packet.md"),
    Path("output/analysis_note/rebuilt_cms_an/freeze_manifest.md"),
    Path("output/analysis_note/rebuilt_cms_an/freeze_manifest_files.csv"),
    Path("output/analysis_note/rebuilt_cms_an/freeze_manifest.json"),
]

OMS_EXAMPLE_CLIENT_ID_LINE = "CLIENT_ID = '" + "example_id" + "'"
OMS_EXAMPLE_CLIENT_SECRET_LINE = "CLIENT_SECRET = '" + "example_" + "secret" + "'"

TEXT_REPLACEMENTS = {
    Path("omstools/readme.md"): {
        OMS_EXAMPLE_CLIENT_ID_LINE: "CLIENT_ID = ''",
        OMS_EXAMPLE_CLIENT_SECRET_LINE: "CLIENT_SECRET = ''",
    },
    Path("omstools/toolkit/readme.md"): {
        OMS_EXAMPLE_CLIENT_ID_LINE: "CLIENT_ID = ''",
        OMS_EXAMPLE_CLIENT_SECRET_LINE: "CLIENT_SECRET = ''",
    },
}


README = """# CMS AN-24-063 Reproduction Workflow Source Snapshot

This repository is a public-safe source snapshot of the local workflow used to
rebuild the CMS AN-24-063 analysis-note package for the UPC PbPb
`D0 + D0bar` cross-section study.

The snapshot intentionally contains source code, CMSSW/CRAB configuration,
plot/table generation scripts, note TeX sources, and compact metadata needed to
understand the workflow. It intentionally excludes raw data products, ROOT
files, large generated plots, PDFs, vendored Python packages, logs, caches,
credentials, temporary work directories, and private machine state.

## Contents

- `scripts/`: local analysis, promotion, audit, plotting, and note-generation
  scripts.
- `cmssw_hf_gap_sidecar/`: CMSSW sidecar producer plugin and CRAB templates.
- `plots/`: plot-production source scripts and small configuration/data files.
- `master_agent/`: selected source scripts, contracts, and checklists.
- `external_HIForestSetupPbPbRun2025_Run3PbPbUPC_MITHIGForwardStudies/`:
  checked-out foresting configuration sources, copied without its nested Git
  history.
- `omstools/`: OMS/L1 monitoring helper source.
- `output/analysis_note/rebuilt_cms_an/`: rebuilt note TeX sources, generated
  table TeX, handoff packets, freeze manifest, and step-audit markdown.

## Excluded From Git

This public snapshot does not include the large or private working artifacts
from the local analysis workspace:

- `*.root`, `*.pdf`, generated `*.png`, `*.log`, `*.jsonl`, caches, and build
  products.
- vendored Python environments and compiled libraries.
- temporary harvest folders and batch-job output directories.
- credentials, proxies, tokens, or local SSH material.

The original local workspace remains the authoritative location for heavy
derived artifacts. The `freeze_manifest.*` files included here document the
final local note package and its artifact expectations.

## Rebuilding

A full local rebuild requires the excluded input artifacts and CERN-accessible
datasets. Once those inputs are restored in the expected local paths, the core
note rebuild sequence is:

```bash
python3 scripts/make_final_an_paper_plots.py
python3 scripts/build_rebuilt_an_tables.py
python3 /path/to/latex-compile/scripts/compile_latex.py \\
  output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex \\
  --compiler texlive \\
  --output-directory output/analysis_note/rebuilt_cms_an/build
python3 scripts/build_rebuilt_an_freeze_manifest.py
```

## Public-Release Note

This is a source-code snapshot, not an official CMS publication and not a
replacement for collaboration review. The included handoff packets identify the
measurement scope and sign-off choices documented in the rebuilt note.
"""


GITIGNORE = """# Generated analysis/data products
*.root
*.pdf
*.png
*.jpg
*.jpeg
*.gif
*.log
*.jsonl
*.tgz
*.zip
*.h5
*.npy
*.npz

# Python/build artifacts
__pycache__/
*.py[cod]
.cache/
.venv/
venv/
vendor/
tmp/
build/

# Compiled libraries
*.so
*.dylib
*.a

# Credentials and local auth material
*.pem
*.key
*.crt
*.p12
*.kubeconfig
.env

# OS/editor noise
.DS_Store
"""


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def allowed(path: Path) -> bool:
    rel_path = path.relative_to(ROOT)
    if rel_path in EXPLICIT_EXCLUDE:
        return False
    if any(part in SKIP_PARTS for part in rel_path.parts):
        return False
    if path.suffix.lower() in SKIP_SUFFIXES:
        return False
    if path.name in ALLOWED_NAMES:
        return True
    if path.suffix in ALLOWED_SUFFIXES or path.suffix.lower() in ALLOWED_SUFFIXES:
        return True
    return False


def iter_files() -> list[Path]:
    files: set[Path] = set()
    for root in SOURCE_ROOTS:
        start = ROOT / root
        if not start.exists():
            continue
        for path in start.rglob("*"):
            if path.is_file() and allowed(path):
                files.add(path.resolve())
    for path in EXPLICIT_INCLUDE:
        full = (ROOT / path).resolve()
        if full.exists() and allowed(full):
            files.add(full)
    return sorted(files, key=lambda p: p.relative_to(ROOT).as_posix())


def build(out_dir: Path, force: bool) -> None:
    out_dir = out_dir.resolve()
    if out_dir.exists():
        if not force:
            raise SystemExit(f"Output directory exists: {out_dir}. Use --force to replace it.")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    copied = []
    for src in iter_files():
        rel_path = src.relative_to(ROOT)
        dst = out_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if rel_path in TEXT_REPLACEMENTS:
            text = dst.read_text()
            for old, new in TEXT_REPLACEMENTS[rel_path].items():
                text = text.replace(old, new)
            dst.write_text(text)
        copied.append(dst)

    (out_dir / "README.md").write_text(README)
    (out_dir / ".gitignore").write_text(GITIGNORE)
    env_example = out_dir / "omstools" / "env.example.py"
    if env_example.parent.exists():
        env_example.write_text("CLIENT_ID = ''\nCLIENT_SECRET = ''\n")
        copied.append(env_example)

    manifest_lines = [
        "# Public Snapshot Manifest",
        "",
        "Source workspace: local private analysis workspace",
        f"Copied files: {len(copied)}",
        "",
        "| Path | Bytes | SHA-256 |",
        "|---|---:|---|",
    ]
    for path in sorted(copied, key=lambda p: p.relative_to(out_dir).as_posix()):
        manifest_lines.append(
            f"| `{path.relative_to(out_dir).as_posix()}` | {path.stat().st_size} | `{sha256(path)}` |"
        )
    (out_dir / "PUBLIC_SNAPSHOT_MANIFEST.md").write_text("\n".join(manifest_lines) + "\n")

    print(f"Public snapshot written to {out_dir}")
    print(f"Copied files: {len(copied)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    build(args.out, args.force)


if __name__ == "__main__":
    main()
