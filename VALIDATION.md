# Validation record

## Papermill baseline setup

Install the project with `make setup`, then capture both commentary modes from `code/` with:

```bash
poetry run notebook-baseline capture .notebook-baselines/pre-refactor-YYYY-MM-DD
```

The command requires the configured `flockdata` Jupyter kernel and Pandoc. It creates an `.ipynb` from the tracked Python percent-format source inside an isolated mirror, then refuses an existing destination and writes full run artifacts and a fingerprint manifest to the ignored, local-only `.notebook-baselines/` directory. Repeat against a fresh destination to compare every artifact; the comparator ignores only documented incidental metadata and reports differences in `comparison.json`.

Check capture metadata and comparator sensitivity:

```bash
poetry run notebook-baseline verify .notebook-baselines/pre-refactor-YYYY-MM-DD
poetry run notebook-baseline self-test .notebook-baselines/pre-refactor-YYYY-MM-DD
```

Repeatability gate:

```bash
make baseline \
  BASELINE=.notebook-baselines/pre-refactor-YYYY-MM-DD \
  DESTINATION=.notebook-baselines/phase0-repeat-YYYY-MM-DD
```

## Current accepted baseline

Use `.notebook-baselines/current` for routine comparisons. It is a local symlink to a dated, reviewed capture; each dated capture is retained unchanged. Compare a new run with:

```bash
make baseline \
  BASELINE=.notebook-baselines/current \
  DESTINATION=.notebook-baselines/review-YYYY-MM-DD
```

Review the candidate's `comparison.json` and verify it before accepting differences. To make the candidate the current baseline, repoint the symlink and verify the target:

```bash
ln -sfn review-YYYY-MM-DD .notebook-baselines/current
poetry run notebook-baseline verify .notebook-baselines/current
```

Both the symlink and full captures are local and ignored by Git. The immutable Phase 0 capture remains the pre-refactor reference and is not replaced when `current` moves.

## Phase 0 verification (November 1, 2026)

- Captured both commentary modes in `.notebook-baselines/pre-refactor-current-2026-11-01`; each notebook has zero error outputs, Papermill records the intended `INCLUDE_COMMENTARY` value, and each mode produced 78 export files.
- Repeated both runs in `.notebook-baselines/phase0-repeat-2026-11-01`. Full artifact comparison passed after excluding only explicitly documented execution/runtime metadata and comparing TSV rows independent of order. PNGs compare by decoded pixels.
- `self-test` deliberately modified a disposable copy of the Markdown report and the comparator reported the expected mismatch.
- Both full runs used fresh Papermill kernels. The captured baseline and repeat artifacts are local and ignored by Git; only the harness/docs belong in the reviewable change.

The opt-in integration test executes both commentary modes in isolated mirrors and checks that the executed notebooks, Markdown, DOCX, and analytical manifest are present:

```bash
make integration
```

## Phase 1 verification (November 1, 2026)

- `poetry sync` installed the project from `poetry.lock` into `.venv`; the checked-in `make setup` also registered the `.venv` `flockdata` kernel and installed the local Git output filter.
- Recreated the lockfile in a clean temporary project and installed all 118 locked packages. The editable `flock` import worked from outside that project, and a kernel was registered inside the fresh environment.
- `make verify` passed: editable import from outside the repository, project-local kernel path, and Git filter/sample behavior all checked.
- `make test`: 6 passed; the opt-in full-notebook pytest was skipped. Separately, the Papermill harness executed both commentary modes and produced zero cell errors; comparison against the fixed Phase 0 capture reported `equal: true`, zero differences. The comparator self-test detected an intentional Markdown change.
- Tool versions: Poetry 2.5.1, Python 3.14.7, Jupytext 1.19.6, Pandoc 3.11. Captures record Python/Papermill plus Poetry, Pandoc, Jupytext, and the lockfile fingerprint.
- The Phase 1 repeat capture is `.notebook-baselines/phase1-repeat-2026-11-01/`; captures remain ignored and local.

Validated on October 29, 2026 against the supplied audit exports, October 5 sharing snapshot, ICE 287(g) workbook, IJ misuse-review exports, and supplied Directive 581 PDF.

- `.venv/bin/python -m pytest`: 6 tests passed.
- The single canonical notebook executed top-to-bottom in commentary mode with no error outputs. A data-only parameterized run also completed and output inspection found no commentary headings, owner judgments, or asks; its temporary validation copy was removed.
- The timed analysis cell measured 0.2 seconds for CSV source loading, 3.4 seconds for typed-table preparation, and 1.0 second for analysis and quality/reconciliation checks. Total notebook execution, including chart/table rendering and export, was about 20 seconds in this environment.
- The notebook keeps the analysis in the story flow, with source definitions and supporting checks in its appendix and exported detail tables.
- The article appendix contains one row for each of the 46 accepted incident-agency matches in the October 5 outward-sharing snapshot. One agency has no accepted source URL in the review data and remains explicitly listed with zero articles.
- The supplied policy file is included at `../data/novi/Novi_PD_Directive_581_Flock_Safety_Camera_System_2026-01-14.pdf`; its size and SHA-256 are exported in `policy_provenance.tsv`.
- `git diff --check` passed. Source limits remain as described in the notebook: these logs do not show whether a search returned a result, identify the particular camera image/person/vehicle searched, or connect searches to incidents in the IJ database.

To reproduce the prepared misuse tables, run `poetry run poe ij export --data-dir ../data/novi` from `code/`, then execute `novi_flock_data_analysis.ipynb` (created by `make notebook` if needed). This rewrites the matches and corrections files the notebook reads from the review file and agent results. Change the parameter cell or set `FLOCK_INCLUDE_COMMENTARY=false` for data-only output in the same notebook. The environment command is documented in `README.md`.

## Python-source notebook workflow (November 1, 2026)

- The paired Python percent-format file is now the tracked source; the `.ipynb` is ignored and remains a local working artifact.
- `make notebook` materializes the local notebook if absent. `make sync` reconciles the paired files, and `make execute` synchronizes then executes the notebook.
- Papermill captures now construct the notebook from the tracked Python source inside each isolated mirror.
- After editing a helper module under `flock/`, restart the notebook kernel before rerunning; re-executing the import cell does not reload modules already cached by the kernel.

## Phase 3: current implementation and verification

- The notebook parameter cell lists the five CSV inputs by role, the ICE roster, accepted IJ review CSV, FOIA source directory, primary start/end dates, timezone, and Novi agency label. CSV inputs are normalized and materialized as in-memory DuckDB tables. Preparation receives the date window, timezone, and Novi label explicitly; the source manifest fingerprints the configured paths.
- The ICE roster is read once with openpyxl for both cell values and hyperlinks. Excel error and default-NA cells preserve the prior blank-value behavior. IJ and all Markdown FOIA records in `data/novi/foia/` are read from their source files during the notebook run.
- `immigration_detail` combines Novi and outside-agency records. It carries `org_name` and per-row `local_date`, so it has no separate population/group field. The notebook selects Novi rows using `LOCAL_AGENCY_LABEL`. The Novi rows cover all available organization-audit dates; outside-agency rows use the August 1–27 primary window.
- `.venv/bin/python -m pytest`: 6 passed; the opt-in full-notebook pytest was skipped.
- The current 67-cell notebook completed fresh Papermill runs in both commentary modes with zero cell errors. `.notebook-baselines/current` points to the accepted capture; `verify` reports 71 exports in each mode.
- The accepted capture reflects six reviewed differences from the previous capture: one additional notebook cell and Louisville article headings in Markdown and DOCX in both commentary modes. The headings show the combined accepted IJ names. No analytical tables or counts differ.

## FOIA source setup (November 7, 2026)

- The report appendix reads the six current FOIA Markdown records from `../data/novi/foia-other/` directly. Their contact-email metadata is omitted from the rendered appendix; each input file's SHA-256 is recorded in `run_manifest.json`.
- `flock/config.py` maps the audit, sharing, and event CSVs to the Drive IDs in those records. The August network CSV records both source links because it combines the Aug 1–15 and Aug 16–31 exports.
- The notebook executed end-to-end with the updated appendix, and `make export` regenerated the Markdown and DOCX reports. `source_manifest.tsv` records the updated URLs and local row counts.
- `git diff --check` passed.

## Explicit report/export contracts (November 9, 2026)

- `flock/report_contract.py` declares required templates, parameters, displayed tables, figures/alt text, TSVs, and final artifacts. Export filters code outputs by explicit `flock_report_v1` identity; logs, implicit previews and internal-cell outputs are omitted.
- `poetry run poe check`: Ruff and MyPy (25 source files) passed; 47 tests passed, 1 private integration test deselected. The final defensive identity-validation change and its additional test passed all 12 focused contract tests afterward.
- Both Papermill baseline modes completed for candidate `2026-11-10T01:42:44Z` against the existing accepted baseline. Exactly two comparison differences remain: the Markdown report in each mode contains descriptive alt text on its nine images. Removing only the image descriptions makes each report byte-identical. Analytical tables, PNG pixels and all other compared artifacts match.
- Word document XML is identical after excluding only image description attributes, including all text, table structure and image sizes. Nine accessibility descriptions match the declared figures. No rendered page comparison was performed; LibreOffice is not installed locally.
- The baseline comparator was not loosened, and the candidate has not been accepted. Use `poetry run poe baseline-html .notebook-baselines/.current .notebook-baselines/.latest` to inspect it, then accept separately after review.
- Older executed notebooks need a fresh execution to acquire the required saved-output metadata. Re-export into the original complete artifact bundle; missing supporting tables/run files fail validation.
