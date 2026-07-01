# CMS AN-24-063 Reproduction Workflow Source Snapshot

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
python3 /path/to/latex-compile/scripts/compile_latex.py \
  output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex \
  --compiler texlive \
  --output-directory output/analysis_note/rebuilt_cms_an/build
python3 scripts/build_rebuilt_an_freeze_manifest.py
```

## Public-Release Note

This is a source-code snapshot, not an official CMS publication and not a
replacement for collaboration review. The included handoff packets identify the
measurement scope and sign-off choices documented in the rebuilt note.
