# Step 30 - Systematics covariance model pass

This pass implements the next reviewer priority after the raw-yield model proof: make the systematic-uncertainty treatment usable as a review and future-combination covariance model, while keeping the printed central values and final systematic uncertainties unchanged.

## Changes made

- Added machine-readable covariance sidecars:
  - `output/analysis_note/final_systematics_reconciliation_table.csv`
  - `output/analysis_note/final_systematics_correlation_model.csv`
  - `output/analysis_note/final_systematics_relative_covariance_matrix.csv`
  - `output/analysis_note/final_systematics_absolute_covariance_matrix.csv`
  - `output/analysis_note/final_systematics_correlation_matrix.csv`
  - `output/analysis_note/final_systematics_covariance_model_summary.json`
- Added generated note tables:
  - `tables/systematics_covariance_summary_table.tex`
  - `tables/systematics_correlation_model_table.tex`
  - `tables/systematics_reconciliation_table.tex`
- Added `figure_16_systematics_correlation_matrix` to Section 10.
- Added a Section 10 subsection explaining the correlation families, residual-guard variance, diagonal-closure constraint, and the policy that DLS3D physical prompt-profile intervals remain separate asymmetric stress/profile uncertainties.
- Added Appendix I covariance-sidecar prose plus the correlation-policy and per-bin reconciliation tables.
- Tightened the appendix table layout so the reconciliation table is readable and Table 34/Table 35 appear in the correct order.

## Numerical anchors

- Covariance rows: 18 final bins.
- Relative, absolute, and correlation matrices are all 18 by 18.
- Maximum absolute diagonal mismatch between `sqrt(V_ii)` and the printed final systematic field: 0.0 relative units.
- Maximum absolute off-diagonal correlation: 0.7397759778085323.
- Mean absolute off-diagonal correlation: 0.320427645154772.
- Reconciliation CSV rows: 18 data rows plus header.
- Correlation-model CSV rows: 10 data rows plus header.
- DLS3D prompt-profile intervals remain outside the printed systematic covariance.

## Validation

- Python table generator compile check passed.
- Python plot generator compile check passed.
- Regenerated rebuilt AN tables from `scripts/build_rebuilt_an_tables.py`.
- Regenerated paper-style figures from `scripts/make_final_an_paper_plots.py`.
- Full PDF rebuild passed with TeX Live through the bundled LaTeX compile helper.
- Strict LaTeX log scan found no overfull or underfull boxes, missing references, undefined citations, undefined control sequences, or LaTeX warnings.
- PDF metadata check: 83 pages, latest compiled note at `output/analysis_note/rebuilt_cms_an/build/cmsan_24_063_rebuilt.pdf`.
- Rendered and visually checked the main systematics pages containing Table 22 and Figure 16.
- Rendered and visually checked Appendix I pages containing Table 34 and Table 35 after fixing the table-order and caption/page-break issue.

## Reviewer-facing result

The note now has a reproducible systematic covariance sidecar package.  The sidecar is explicitly approximate and review-facing: it supplies correlation assumptions and covariance matrices for combinations or reviewer stress tests, while the published per-bin central values and printed systematic uncertainties remain those in the final cross-section table.
