# Validation record

## Papermill baseline setup

Install Papermill through `requirements.txt`, then capture both commentary modes from `code/` with:

```bash
.venv/bin/python scripts/notebook_baseline.py capture .notebook-baselines/pre-refactor-YYYY-MM-DD
```

The command requires the configured `flockdata` Jupyter kernel and Pandoc. It refuses an existing destination and writes full run artifacts and a fingerprint manifest to the ignored, local-only `.notebook-baselines/` directory. Repeat against a fresh destination to compare every artifact; the comparator ignores only documented incidental metadata and reports differences in `comparison.json`.

Check capture metadata and comparator sensitivity:

```bash
.venv/bin/python scripts/notebook_baseline.py verify .notebook-baselines/pre-refactor-YYYY-MM-DD
.venv/bin/python scripts/notebook_baseline.py self-test .notebook-baselines/pre-refactor-YYYY-MM-DD
```

Repeatability gate:

```bash
.venv/bin/python scripts/notebook_baseline.py repeat \
  .notebook-baselines/pre-refactor-YYYY-MM-DD \
  .notebook-baselines/phase0-repeat-YYYY-MM-DD
```

## Phase 0 verification (November 1, 2026)

- Captured both commentary modes in `.notebook-baselines/pre-refactor-current-2026-11-01`; each notebook has zero error outputs, Papermill records the intended `INCLUDE_COMMENTARY` value, and each mode produced 78 export files.
- Repeated both runs in `.notebook-baselines/phase0-repeat-2026-11-01`. Full artifact comparison passed after excluding only explicitly documented execution/runtime metadata and comparing TSV rows independent of order. PNGs compare by decoded pixels.
- `self-test` deliberately modified a disposable copy of the Markdown report and the comparator reported the expected mismatch.
- Both full runs used fresh Papermill kernels. The captured baseline and repeat artifacts are local and ignored by Git; only the harness/docs belong in the reviewable change.

The opt-in integration test executes both commentary modes in isolated mirrors and checks that the executed notebooks, Markdown, DOCX, and analytical manifest are present:

```bash
FLOCK_RUN_NOTEBOOK_INTEGRATION=1 .venv/bin/python -m pytest -m integration
```

Validated on October 29, 2026 against the supplied audit exports, October 5 sharing snapshot, ICE 287(g) workbook, IJ misuse-review exports, and supplied Directive 581 PDF.

- `.venv/bin/python -m pytest`: 6 tests passed.
- The single canonical notebook executed top-to-bottom in commentary mode with no error outputs. A data-only parameterized run also completed and output inspection found no commentary headings, owner judgments, or asks; its temporary validation copy was removed.
- The timed analysis cell measured 0.2 seconds for CSV source loading, 3.4 seconds for typed-table preparation, and 1.0 second for analysis and quality/reconciliation checks. Total notebook execution, including chart/table rendering and export, was about 20 seconds in this environment.
- The notebook keeps the analysis in the story flow, with source definitions and supporting checks in its appendix and exported detail tables.
- The article appendix contains one row for each of the 46 accepted incident-agency matches in the October 5 outward-sharing snapshot. One agency has no accepted source URL in the review data and remains explicitly listed with zero articles.
- The supplied policy file is included at `../data/novi/Novi_PD_Directive_581_Flock_Safety_Camera_System_2026-01-14.pdf`; its size and SHA-256 are exported in `policy_provenance.tsv`.
- `git diff --check` passed. Source limits remain as described in the notebook: these logs do not show whether a search returned a result, identify the particular camera image/person/vehicle searched, or connect searches to incidents in the IJ database.

To reproduce the prepared misuse tables, run `.venv/bin/python scripts/misuse_workflow.py all` from `code/`, then execute `novi_flock_data_analysis.ipynb`. Change the parameter cell or set `FLOCK_INCLUDE_COMMENTARY=false` for data-only output in the same notebook. The environment command is documented in `README.md`.
