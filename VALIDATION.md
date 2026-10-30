# Validation record

Validated on October 29, 2026 against the supplied audit exports, October 5 sharing snapshot, ICE 287(g) workbook, IJ misuse-review exports, and supplied Directive 581 PDF.

- `.venv/bin/python -m pytest`: 6 tests passed.
- `scripts/build_notebook.py --replace` rebuilt the 60-cell canonical story notebook; `nbformat` validation passed during generation.
- The single canonical notebook executed top-to-bottom in commentary mode with no error outputs. A data-only parameterized run also completed and output inspection found no commentary headings, owner judgments, or asks; its temporary validation copy was removed.
- The timed analysis cell measured 0.2 seconds for CSV source loading, 3.4 seconds for typed-table preparation, and 1.0 second for analysis and quality/reconciliation checks. Total notebook execution, including chart/table rendering and export, was about 20 seconds in this environment.
- The notebook keeps the analysis in the story flow, with source definitions and supporting checks in its appendix and exported detail tables.
- The article appendix contains one row for each of the 46 accepted incident-agency matches in the October 5 outward-sharing snapshot. One agency has no accepted source URL in the review data and remains explicitly listed with zero articles.
- The supplied policy file is included at `../data/novi/Novi_PD_Directive_581_Flock_Safety_Camera_System_2026-01-14.pdf`; its size and SHA-256 are exported in `policy_provenance.tsv`.
- `git diff --check` passed. Source limits remain as described in the notebook: these logs do not show whether a search returned a result, identify the particular camera image/person/vehicle searched, or connect searches to incidents in the IJ database.

To reproduce the prepared misuse tables, run `.venv/bin/python scripts/misuse_workflow.py all` from `code/`, then execute `novi_flock_data_analysis.ipynb`. Change the parameter cell or set `FLOCK_INCLUDE_COMMENTARY=false` for data-only output in the same notebook. The environment command is documented in `README.md`.
