#!/usr/bin/env python3
"""Record the local review of the March 2026 MIT UPC D training slides.

This is a provenance artifact only.  The slide deck gives useful method context
for BDT working points, raw-yield model choices, and BDT-related systematics, but
it does not provide strict final 18-bin cross-section inputs.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any


WORKDIR = Path(__file__).resolve().parents[1]
NOTE_DIR = WORKDIR / "output" / "analysis_note"
TMP_PDF_DIR = WORKDIR / "tmp" / "pdfs"

SOURCE_PDF = WORKDIR / "https:twiki.cern.ch:twiki:pub:CMS:MITHIGAnalysis2026:20260304_MIT_UPCD.pdf"
EXTRACTED_TEXT = TMP_PDF_DIR / "20260304_MIT_UPCD_page_text.txt"
CONTACT_SHEET = TMP_PDF_DIR / "20260304_MIT_UPCD_pages_1_15_contact_sheet.png"

OUT_CSV = NOTE_DIR / "upcd_training_slide_material_review.csv"
OUT_SUMMARY = NOTE_DIR / "upcd_training_slide_material_review_summary.json"

PROMOTION_STATUS = "method_context_only_no_promotable_final_inputs"

COLUMNS = [
    "slide_pages",
    "topic",
    "material_use",
    "relevant_blockers",
    "promotable_final_input",
    "review_summary",
    "next_action",
]

REVIEW_ROWS = [
    {
        "slide_pages": "1",
        "topic": "BDT application files and baseline cuts",
        "material_use": "BDT branch and source provenance",
        "relevant_blockers": "raw_yield;systematics",
        "promotable_final_input": "false",
        "review_summary": (
            "Slide notes BDT calculation is already in the skim, lists 2025 "
            "application samples and the 2024 prompt signal sample, and says "
            "training was performed for |y| < 2 with ROC still needed for each "
            "rapidity bin."
        ),
        "next_action": (
            "Verify the final skim contains the BDT branch for all final samples, "
            "then produce rapidity-bin working points for the 18-bin result."
        ),
    },
    {
        "slide_pages": "2-3",
        "topic": "BDT branch validation against TMVA",
        "material_use": "training/application consistency check",
        "relevant_blockers": "raw_yield;systematics",
        "promotable_final_input": "false",
        "review_summary": (
            "The skim-computed BDT branch is shown to reproduce the TMVA training "
            "sample distribution, and the application distribution is described as "
            "the average of train plus test samples."
        ),
        "next_action": (
            "Keep this as branch-validation evidence, but use final per-bin scans "
            "and fits for promoted raw-yield inputs."
        ),
    },
    {
        "slide_pages": "4-5",
        "topic": "Rapidity-dependent efficiency and ROC",
        "material_use": "BDT rapidity-bin dependence",
        "relevant_blockers": "systematics;raw_yield",
        "promotable_final_input": "false",
        "review_summary": (
            "The inclusive-y training has visible rapidity dependence; the slide "
            "explicitly notes midrapidity is better and forward rapidity is worse."
        ),
        "next_action": (
            "Train or validate working points in the final rapidity bins and carry "
            "the rapidity dependence into the BDT/systematic envelope."
        ),
    },
    {
        "slide_pages": "6-9",
        "topic": "BDT working-point definition",
        "material_use": "significance and anchor-point prescription",
        "relevant_blockers": "raw_yield;systematics",
        "promotable_final_input": "false",
        "review_summary": (
            "The proposed working point maximizes S/sqrt(S+B).  Because mass fits "
            "are unstable for many BDT cuts, the slides use an anchor point at "
            "signal efficiency 0.3, fit the mass at that point, and then predict "
            "S(BDT) and B(BDT) from signal and background efficiencies.  The deck "
            "also says training in different rapidity bins and multiple weight "
            "files in the skim were still in progress."
        ),
        "next_action": (
            "Turn the anchor/scan prescription into final all-bin RooFit workspaces "
            "and record a BDT working-point systematic."
        ),
    },
    {
        "slide_pages": "10",
        "topic": "Signal mass-shape model choice",
        "material_use": "raw-yield fit model systematic",
        "relevant_blockers": "raw_yield;systematics",
        "promotable_final_input": "false",
        "review_summary": (
            "The deck compares double- and triple-Gaussian signal descriptions in "
            "MC, giving a concrete raw-yield model variation to propagate."
        ),
        "next_action": (
            "Include double-versus-triple Gaussian signal shape in the final fit "
            "quality audit and systematic quadrature."
        ),
    },
    {
        "slide_pages": "12-13",
        "topic": "Training variables and mass-correlation check",
        "material_use": "BDT input-variable validation",
        "relevant_blockers": "systematics;raw_yield",
        "promotable_final_input": "false",
        "review_summary": (
            "Signal is gen-matched MC and background is sideband data.  Training is "
            "for 2 < pT < 5 GeV and |y| < 2.  The variables are reported safe from "
            "mass correlation, and DtrkEta is excluded because it is fully "
            "correlated with Dy."
        ),
        "next_action": (
            "Use the variable list and mass-correlation check as BDT validation "
            "evidence, not as a final corrected-yield input."
        ),
    },
    {
        "slide_pages": "14-15",
        "topic": "Training-performance comparison",
        "material_use": "BDT-vs-CutsGA/LD selection comparison",
        "relevant_blockers": "systematics;raw_yield",
        "promotable_final_input": "false",
        "review_summary": (
            "BDT is shown to outperform CutsGA and LD at the PAS-cut working region; "
            "the BDT calculation is again marked as already present in the skim."
        ),
        "next_action": (
            "Use the comparison to motivate the BDT nominal choice and derive the "
            "selection-choice systematic from final per-bin scans."
        ),
    },
]


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(WORKDIR))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def main() -> int:
    if not SOURCE_PDF.exists():
        raise FileNotFoundError(rel(SOURCE_PDF))

    write_csv(OUT_CSV, REVIEW_ROWS)
    summary = {
        "accepted_scope_requested": (
            "Review the locally downloaded MIT UPC D training slide PDF for material "
            "that can help the remaining correction-stack blockers."
        ),
        "source_pdf": rel(SOURCE_PDF),
        "source_pdf_sha256": sha256(SOURCE_PDF),
        "extracted_text": rel(EXTRACTED_TEXT) if EXTRACTED_TEXT.exists() else "",
        "extracted_text_sha256": sha256(EXTRACTED_TEXT) if EXTRACTED_TEXT.exists() else "",
        "contact_sheet_pages_1_15": rel(CONTACT_SHEET) if CONTACT_SHEET.exists() else "",
        "contact_sheet_pages_1_15_sha256": sha256(CONTACT_SHEET) if CONTACT_SHEET.exists() else "",
        "reviewed_slide_pages": "1-15",
        "review_rows": len(REVIEW_ROWS),
        "promotable_final_input_rows": 0,
        "promotion_status": PROMOTION_STATUS,
        "helps_raw_yield_method": True,
        "helps_systematics_method": True,
        "helps_prompt_fraction": False,
        "helps_emd_pileup": False,
        "strict_conclusion": (
            "The slides add BDT working-point, validation, and signal-shape-systematic "
            "context.  They do not provide promoted final raw yields, prompt fractions, "
            "bin-level systematic quadrature, or final cross sections."
        ),
        "remaining_blockers_after_review": [
            "promoted final RooFit-compatible raw-yield workspaces and all-bin fits",
            "accepted prompt/nonprompt DCA-template or simultaneous mass-DCA fits",
            "bin-level systematic quadrature including BDT and fit-model variations",
            "strict cross-section preflight and calculator after all numeric inputs exist",
        ],
        "outputs": {
            "review_csv": rel(OUT_CSV),
            "summary_json": rel(OUT_SUMMARY),
        },
    }
    write_json(OUT_SUMMARY, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
