# FlockData — Novi audit analysis

This project builds a story-driven Jupyter report about searches recorded in Novi Police Department Flock audit exports. A network-audit row is treated as surveillance activity involving Novi’s shared Flock system whether or not a result was returned. The report distinguishes Novi-user organization-audit rows from outside-agency network-audit rows and documents the limits of both.

## Run the report

From `code/`, refresh the misuse article candidates/review import and open the notebook:

```bash
poetry run poe misuse-workflow
poetry run poe notebook
```

To run the report in place and refresh the standard outputs, run:

```bash
poetry run poe execute
```

This synchronizes the paired Python source and notebook, executes the notebook
in place in a fresh kernel, and writes the regular outputs to
`../exports/novi-analysis/`. It does not create a separate run directory.

For a one-off isolated run, use:

```bash
poetry run poe execute-isolated
poetry run poe execute-isolated --commentary off
```

Each isolated run creates a unique directory under `../exports/novi-runs/` containing
`source.ipynb`, the completed `executed.ipynb`, `execution.json`, and `exports/`
with Markdown, DOCX, a Council presentation (`flock_council_highlights.pptx`),
tables, figures, and the report run manifest. Export runs
after Papermill saves the completed notebook. Failed runs retain their notebook
and status for diagnosis. The isolated command never overwrites the interactive
notebook and never reuses an earlier output directory.

Use a parallel input tree (containing `novi/`, `derived/`, and support files) or
choose a different parent directory for isolated outputs:

```bash
poetry run poe execute-isolated --input-dir ../redacted-data \
  --output-root ../exports/novi-redacted-runs --commentary off
```

Relative paths are resolved from `code/`. `--output-root` selects a parent;
each run gets a fresh child directory. Outputs inside the input tree are refused.
`--timeout` sets the per-cell timeout (default 300 seconds). `--kernel-name`
overrides `FLOCK_PAPERMILL_KERNEL`, whose default is `flockdata`; the selected
kernel must use the current project environment. Missing inputs, kernel, or
Pandoc fail explicitly. Runs read saved local inputs without refreshing them;
input bytes and live package source are not frozen snapshots by this command.

For interactive work, save and synchronize edits deliberately with
`poetry run poe sync`, then run all cells from top to bottom in a fresh kernel.
The final cell previews the resolved executive summary and automatically writes
the Markdown and DOCX to `../exports/novi-analysis/` using displays collected from
the current run. A full interactive run does not require an extra export command.
The notebook writes a two-page HTML/CSS flyer to
`../exports/novi-analysis/Novi_Flock_Flyer_HTML/`. Its wording, page composition,
image placement, and styling are configured in the `Two-Page Flyer (HTML + CSS)`
section of the notebook.
To export a completed, saved notebook separately, run:

```bash
poetry run poe export
```

That exports the saved interactive notebook to `../exports/novi-analysis/`.
To re-export an automated run, point at that exact run's notebook and exports:

```bash
poetry run poe export --notebook /path/to/run/executed.ipynb \
  --output-dir /path/to/run/exports
```

Export refuses notebooks with unexecuted code cells, error outputs, or unfinished
Papermill execution. Interactive execution counts cannot prove a fresh or
in-order run; the automated command provides that guarantee.

The commentary lives in visible Markdown template cells; `{variable}` values
are expanded into report outputs. Interactive defaults remain `INCLUDE_COMMENTARY=True`,
`INPUT_DIR='../data'`, and `OUTPUT_DIR='../exports/novi-analysis'`.
`TEMPLATE_NOTEBOOK_PATH=''` defaults to the saved interactive notebook; automated
runs inject their materialized source so template edits in another notebook
cannot affect the run. The tagged parameter cell contains only independent
literal defaults; derived paths and setup run after Papermill injects overrides.
For automated runs, `--commentary` wins over `FLOCK_INCLUDE_COMMENTARY`, then the
default is on. For interactive runs, the environment override wins over the
parameter cell. Invalid environment values fail when used.

Each analytical section now calculates its own named results. The executive summary's editable template stays at the top, and its resolved preview appears in the final cell after those results exist. Export places that resolved text at the top of the report. Rerun finalization after changing a section's results; save the notebook text before rendering templates. The final cell also persists the resolved summary for later CLI export, so the CLI does not need the kernel's variables. Supporting audit queries occupy an internal appendix, and the selected analytical exports are written at finalization.

## Inputs and setup

The repository expects the complete audit CSVs and supporting data in `../data/novi/`. Split copies of the oversized files are not used. Directive 581 is linked from its official [PowerDMS document page](https://public.powerdms.com/NOVI/tree/documents/3182088), so no local PDF is required. The analysis also uses the ICE 287(g) roster and the prepared misuse workflow input described in `MISUSE_ARTICLE_REVIEW.md`.

Reviewed agency geography is maintained in `../data/supplemental_agency_data.csv`, keyed by exact department name. It records county, state, and optional statewide jurisdiction. The report assumes every Oakland County agency label in the data is listed there; a Michigan label absent from the file is treated as outside Oakland County. State is inferred from unlisted department labels.

Install Poetry 2.x once as a separate command-line tool (for example, with pipx). Use Python 3.14 for the tested environment; Python 3.11–3.14 are supported. Poetry reads dependencies from `pyproject.toml` and the committed `poetry.lock`. From `code/`, install the locked environment first; Poe then provides the project tasks:

```bash
POETRY_VIRTUALENVS_IN_PROJECT=true poetry sync
poetry run poe setup
poetry run poe verify
poetry run poe versions
```

`poetry run poe setup` refreshes the locked dependencies into the project-local `.venv` and registers the `flockdata` Jupyter kernel in that environment. The tracked source is `novi_flock_data_analysis.py`, a Python file with notebook cell markers. The `.ipynb` is a local working copy and is ignored by Git. `poetry run poe notebook` creates it from the tracked source if it is missing; `poetry run poe sync` synchronizes changes between the paired files.

In VS Code, select `.venv/bin/python` as the notebook kernel. The `flockdata` kernel is installed inside `.venv`; setup refreshes it for the current checkout. Pandoc is a separate system dependency required to create DOCX files and is reported by `poetry run poe versions`.

When changing a Python helper under `flock/`, restart the notebook kernel before rerunning the notebook. Re-executing the import cell alone does not reload modules already imported by that kernel.

Other Poe tasks are `poetry run poe test` for pytest, `poetry run poe integration` for the opt-in full-notebook Papermill test, `poetry run poe misuse-workflow` to refresh candidate and notebook-input data, `poetry run poe prepare-article-review` to prepare the default IJ queue, `poetry run poe import-article-review path/to/review.csv` to validate and apply an IJ export, `poetry run poe notebook` to open JupyterLab, `poetry run poe execute` to synchronize and execute the notebook in place, `poetry run poe execute-isolated` for a one-off fresh run directory, `poetry run poe export` to export the saved notebook, and `poetry run poe verify` to check the editable package and kernel. `poetry run poe baseline` runs the two-mode Papermill comparison against the current accepted capture; use `poetry run poe baseline --help` for its options. To compare a parallel input tree such as `../redacted-data` with the accepted outputs, run `poetry run poe baseline --input-dir ../redacted-data --html`. The capture retains hashes for provenance; equality compares report outputs and source row counts, while ignoring input hashes and byte sizes.

Notebook execution uses a local loopback socket and loads the large CSVs into memory. Each output run records package versions and hashes of the source files/code used.

## Data preparation: local redaction

The redaction tools can prepare a separate, redacted copy of structured audit
data. They never overwrite source files. The detector uses
[Microsoft Presidio](https://github.com/data-privacy-stack/presidio) and
[spaCy](https://spacy.io/). These are an optional Poetry dependency group
because they add a substantial NLP dependency stack that is only needed for
this workflow; the regular report and test workflows do not need it. Install
the group and its English model once:

```bash
poetry install --with redaction
poetry run python -m spacy download en_core_web_sm
```

The policy is designed for Flock audit CSV fields and may need adaptation for
other data schemas. Before generating a copy, validate it against the input
files. For example, these commands use the current project data; pass your own
CSV paths when working with a different dataset:

```bash
poetry run python scripts/validate_audit_samples.py \
  --input "../data/novi/Flock Organization Audit Log8_1_2026-8_29_2026-Novi MI PD-Audit.csv" \
  --input "../data/novi/Network Audit Log8_1_2026-8_31_2026-Novi MI PD-Network-Audit.csv" \
  --input "../data/novi/Flock Organization Audit Log8_31_2026-9_29_2026-Novi MI PD-Network-Audit.csv"
poetry run python scripts/validate_redaction.py \
  --input ../data/novi/event-logs.csv
```

The sample validator checks plate masking and preservation of selected
structured fields. The event validator checks explicit plate and email
patterns, DOB-cued dates, and sampled controls. Both report counts and avoid
printing source text.

For a human review of proposed removals and unflagged controls, build a local
HTML page. Supply the event CSV and one or more audit CSVs to sample. By
default, the generated page is written under `../tmp/`, outside the source data
directory and Git repository; `--output` can select another location.

```bash
poetry run python scripts/build_redaction_review.py \
  --event-file ../data/novi/event-logs.csv \
  --audit-file "../data/novi/Flock Organization Audit Log8_1_2026-8_29_2026-Novi MI PD-Audit.csv" \
  --audit-file "../data/novi/Network Audit Log8_1_2026-8_31_2026-Novi MI PD-Network-Audit.csv" \
  --audit-file "../data/novi/Flock Organization Audit Log8_31_2026-9_29_2026-Novi MI PD-Network-Audit.csv"
```

Open `../tmp/redaction-review.html`. The page contains excerpts from source
records, so keep it local and private. For flagged examples, **OK** means
redact and **Oops** means keep. For unflagged controls, **OK** means no target
PII was missed and **Oops** means review the detector. Decisions and notes
autosave in that browser; **Export decisions JSON** saves statuses and
identifiers, not the source excerpts. There is no importer for that JSON: use
the review to refine the redaction policy, then rerun the validators.

Build the standard redacted Novi input tree with:

```bash
poetry run python scripts/redact_novi_inputs.py
```

The script redacts audit CSVs, copies the reviewed-safe FOIA and support files,
preserves their relative paths, and prints aggregate counts. The default output
root is `../tmp/redacted-data`; use `--output-root` to choose a fresh location.
It refuses to overwrite existing outputs. A full run can take hours. For one
CSV, use `scripts/redact_inputs.py` with explicit `--input` and `--output`
paths. Validate the generated event file with
`scripts/validate_redaction.py --input ../tmp/redacted-data/novi/event-logs.csv`.
The notebook reads from `../data/` by default; to analyze the generated tree,
pass `../tmp/redacted-data` as Papermill's `INPUT_DIR` parameter as shown in
[Run the report](#run-the-report). Treat generated output as a prototype until
you have reviewed and accepted it.

## Project layout

```text
FlockData/
├── data/novi/                      # Audit exports, FOIA source records, and Directive 581 PDF
│   └── foia/                       # Current FOIA request, response, and production records
├── data/derived/                   # Generated notebook input data
├── exports/novi-analysis/          # Generated Markdown/Word reports and supporting data
└── code/
    ├── novi_flock_data_analysis.py  # Tracked notebook source
    ├── novi_flock_data_analysis.ipynb # Local working copy, generated as needed
    ├── scripts/export_report.py   # Re-export Markdown and DOCX from the saved notebook
    ├── scripts/misuse_workflow.py  # IJ candidate, review, and preparation CLI
    ├── flock/                      # Analysis, quality, story helpers, exports
    ├── tests/
    └── EXPORTS.md                  # Export row grains and interpretation
```

`novi_flock_data_analysis.py` is the reviewed, editable source for the narrative and analysis flow, including the Council presentation title, slide order, copy, notes, metrics, figure selection, and blog URL/QR settings. The QR code is regenerated from the configured URL for each notebook run. Standard slides use a visible, clickable URL and QR in the footer; the opening and closing slides use larger body callouts. Reusable PowerPoint composition lives in `flock/presentation.py`; slide figures are read from the unnumbered images generated in the same notebook run. The ignored `.ipynb` is generated from it when needed.

The Markdown files in `../data/novi/foia/` are the source of truth for FOIA details. The notebook appendix reads those records directly; contact-email metadata is omitted from the rendered report.

The article-by-article process and review decisions are documented in [MISUSE_ARTICLE_REVIEW.md](MISUSE_ARTICLE_REVIEW.md). Agent confidence is a review score, not a calibrated probability; the current provisional acceptance threshold is 0.90. The report reads `../data/derived/misuse_notebook_input.csv`; the separate article-review commands below prepare and apply its reviewed contents.

## Review IJ articles and record corrections

From `code/`, prepare the IJ review queue and generate its local page:

```bash
poetry run poe prepare-article-review
```

Open `../exports/novi-analysis/reviews/misuse_article_review.html` in a
browser. The page reviews articles by URL, with one association row per Novi
sharing agency. Its **Article corrections** section records optional title
and URL replacements, plus incident type, report date/period, and description
corrections keyed by incident ID. Use correction notes to record the reason or
supporting source. The original IJ values remain visible in the form.

Agency edits and corrections autosave in that browser's Local Storage. Use
**Export changed rows CSV** for a portable copy; the single file contains
`association`, `article_correction`, `incident_correction`, and
`supplementary_source` rows. **Import
review CSV** restores an exported file into the page. Keep the CSV as the
durable handoff; browser storage is specific to the browser and page path. The IJ batch downloads as `misuse_article_review-changes.csv`.
Article sites may block the embedded preview; use **Open article in new tab**.

Import the downloaded CSV to validate and persist the changes, then rebuild
the notebook input and review page:

```bash
poetry run poe import-article-review "$HOME/Downloads/misuse_article_review-changes.csv"
```

Import validates the whole CSV before writing, merges it into the durable
`../data/ij_article_review_overrides.csv`, backs up the previous store under
`code/tmp/article-review-backups/`, and rebuilds the review exports. The
notebook is not rerun automatically; run it after importing to use the updated
agency associations and article corrections. `poetry run poe misuse-workflow` also
preserves and applies the imported overrides when rebuilding its outputs.

### Review an alternate article batch

An agent can provide a tab-separated file with one row per article URL in the
same format as `misuse_article_review.tsv`. Prepare a separate page by passing
that file; IJ data is not refreshed for this command:

```bash
poetry run poe prepare-article-review --input "$HOME/path/to/non_ij_misuse_article_review.tsv"
```

The page and review queue are written under
`../exports/novi-analysis/reviews/` using the input basename. The browser
downloads `<basename>-changes.csv`. If two inputs share a basename, pass
`--review-name ...` to both commands to give the batch a unique name. Drafts are
isolated by generated page path, and imported results are kept in a separate
`../data/article_review_batches/` store for each batch.

Import against the same input file. This validates all URLs and incident IDs
against that batch and rebuilds its page:

```bash
poetry run poe import-article-review --input "$HOME/path/to/non_ij_misuse_article_review.tsv" \
  "$HOME/Downloads/non_ij_misuse_article_review-changes.csv"
```

For non-IJ batches only, add `--merge-input` to also write association-level
human decisions into an importer-managed `human_review_json` column in the input
TSV. The command validates first, saves a timestamped backup, then atomically
replaces the input and regenerates the page. IJ input is never changed, and
`--merge-input` is refused for it. This review phase records decisions and
corrections; it does not add articles or incidents to the notebook.

The prior Google Doc used for numeric comparison is available at: https://docs.google.com/document/d/1yndDCXsbwjGoai9rYCRNW-Eo-nEMuo8hhHnzxsOyH6U/edit

## Validation

Run `poetry run poe test` and execute the notebook after updating its source or analytical helpers. See [VALIDATION.md](VALIDATION.md) for the latest completed checks. See [EXPORTS.md](EXPORTS.md) for the intended report outputs and the purpose of supporting files.

To capture the pre-refactor notebook with Papermill in both commentary modes, run this from `code/`:

```bash
poetry run poe baseline-capture .notebook-baselines/pre-refactor-YYYY-MM-DD
```

The Poe baseline tasks invoke the `notebook-baseline` entry point, which targets `FlockBaselineAdapter.main()`. Project paths, run modes, mirror preparation, and report export live in `flock/baseline_adapter.py`; shared capture and comparison logic lives in `flock/baseline_runner.py`. Run `poetry install` after changing the entry point in `pyproject.toml`.

The capture command uses the `flockdata` Jupyter kernel by default (`FLOCK_PAPERMILL_KERNEL` can override it). It runs each mode in a fresh mirrored project, links input data for reading, copies the accepted IJ input, exports reports from Papermill's saved notebooks, and records SHA-256 fingerprints plus source/runtime identity. The destination must not already exist; a completed baseline is never overwritten. Baseline directories contain full executed notebooks and analysis exports, so keep them local and do not commit or share them. Papermill's `INCLUDE_COMMENTARY` parameter and the environment override are both set for each mode.

Run a review capture against the accepted baseline. With no arguments, `poetry run poe baseline` creates a UTC timestamped directory under `.notebook-baselines/`, compares it with `.notebook-baselines/.current` (falling back to the legacy `.notebook-baselines/current` link until the first acceptance), and updates `.notebook-baselines/.latest` after the capture and comparison finish. A completed capture becomes `.latest` even when differences poetry run poe the command exit nonzero.

```bash
poetry run poe baseline --html
```

`--html` also writes `review.html` beside the capture and opens it in the default browser. The page is self-contained and uses the pinned Diff2Html assets in `scripts/`; see `scripts/DIFF2HTML-LICENSE.txt` for its license.

Pass one path to choose the output directory, or two paths to choose both baseline and output:

```bash
poetry run poe baseline .notebook-baselines/my-review
poetry run poe baseline .notebook-baselines/older .notebook-baselines/my-review --html
```

The comparator requires the same inputs, Python/Papermill versions, and kernel, then checks report text, analytical exports, and report-linked figures. It compares the Markdown report images and omits the standalone root PNG copies, which are also exported for reuse. Executed notebooks remain in each capture and are checked for execution errors, but their serialized contents are omitted from comparison; report Markdown and analytical exports provide reviewable output comparisons. DOCX content is omitted because it is generated from Markdown; the comparison still detects if the DOCX file is missing. Source revision and working-tree identity remain in each manifest for provenance. The comparator ignores execution/Papermill bookkeeping, cell-layout metadata, empty tag arrays, generated table UUIDs, the run manifest's execution timestamp, and unlinked duplicate PNG resources left by older exports. Referenced PNGs are compared by decoded pixels. A mismatch is listed in `comparison.json`, and the command exits nonzero. Verify a capture and prove the comparator catches a changed report with:

```bash
poetry run poe baseline-verify .notebook-baselines/pre-refactor-YYYY-MM-DD
poetry run poe baseline-self-test .notebook-baselines/pre-refactor-YYYY-MM-DD
```

Existing captures can also be compared using the `compare BASELINE CANDIDATE` subcommand.

After inspecting a run, accept either the latest run or a specific completed run. Acceptance only moves the `.current` symlink; it does not rerun the notebook or modify the capture:

```bash
poetry run poe baseline --accept
poetry run poe baseline --accept .notebook-baselines/my-review
```

Clean up older snapshots with `poetry run poe baseline-cleanup`, or preview
the planned removals with `poetry run poe baseline-cleanup --dry-run`.
Cleanup keeps the five newest captures by manifest capture time and any capture
targeted by `.current`, `.latest`, or the legacy `current` symlink. It removes
whole older capture directories. Loose files, symlinks, and directories without
a `manifest.json` are left alone. Invalid capture manifests abort cleanup before
deletion. Use `--keep N` to choose a different retention count.

Every capture directory remains unchanged after creation. The aliases `.latest` and `.current` and all captures are local and ignored by Git. The Phase 0 capture remains the fixed pre-refactor reference; it is separate from the routine `.current` review baseline.

The full Papermill integration check is opt-in because it executes both complete analyses:

```bash
poetry run poe integration
```

The repository does not publish or send the draft externally. The owner should review and edit the commentary before sharing the report.

## Pyflakes checks

Run `poetry run poe lint` (or `poetry run python scripts/lint.py`) to check tracked Python
sources, including the notebook source, with Ruff's Pyflakes (F) rules. Local untracked research
scripts are left outside this check. Generated notebooks, baseline captures and
`tmp/` are excluded. Check new Python files explicitly with
`poetry run ruff check path/to/file.py` before staging them.

## Type checks

Run `poetry run poe typecheck` (or `poetry run mypy`) to check `flock/`, the tracked
notebook source, and the export, lint, setup-verification, and task-helper entry points.
MyPy targets Python 3.11, the declared minimum, and checks untyped function
bodies. This is incremental typing: missing third-party stubs are allowed and
unannotated interfaces still limit what it can prove. Tests and the remaining
workflow/research scripts are outside the initial check scope. A passing check
does not establish runtime support across all declared Python versions.

Papermill's `INPUT_DIR` and `OUTPUT_DIR` remain literal string parameters;
`INPUT_ROOT` and `OUTPUT_ROOT` are their derived Path values used by the report.

## Task groups and command arguments

Run `poetry run poe` to list tasks. `poetry run poe check-static` runs Ruff and
MyPy; `poetry run poe check` adds unit tests without private notebook execution.
`poetry run poe check-full` also runs the local two-mode baseline comparison and
requires the private inputs and an accepted baseline. Synthetic smoke coverage
is planned separately; it is not included in `check` yet.

Poe forwards arguments directly: use `poetry run poe baseline --help`,
`poetry run poe export --notebook /path/to/executed.ipynb --output-dir /path/to/output`,
or `poetry run poe prepare-article-review --input /path/to/articles.tsv --review-name batch`.
The old Makefile has been removed. Replace FILE/INPUT/REVIEW_NAME/MERGE_INPUT
assignments with a positional CSV path, `--input`, `--review-name`, and
`--merge-input`, respectively; baseline options no longer need an ARGS wrapper.

`poetry run poe research-batch` and `poetry run poe research-status` preserve the
local research entry points. These require the separately maintained local
research scripts, which are not currently tracked in this repository. Batch
options use `--batch`, `--size`, `--delay`, and `--limit`.

## Git hooks (opt-in per clone)

After installing the locked environment, enable both hooks explicitly:

```bash
poetry run poe enable-hooks
```

The versioned `.pre-commit-config.yaml` runs `poetry run poe check-static`
(Ruff and MyPy) before commits and `poetry run poe check` (static checks plus
unit tests) before pushes. These check the configured project scope rather than
only the filenames in a commit. Failures block the commit or push. Hooks use the
project's installed Poetry environment and do not fetch separate hook repositories.

Installation is local to each clone and is not part of setup. Private notebook
execution and baseline comparison remain explicit tasks; neither hook runs them.
The push check will include synthetic smoke coverage when that task is added.
Run the hook checks manually with:

```bash
poetry run pre-commit run --all-files --hook-stage pre-commit
poetry run pre-commit run --all-files --hook-stage pre-push
```

## Report and export requirements

`flock/report_contract.py` is the Novi report's small, explicit inventory:
parameter names, required Markdown templates, two displayed tables, nine named
figures with alt text, 29 analytical TSVs, and required report/media/run files.
Keep that inventory aligned with intentional changes to notebook sections.

Dynamic report narrative uses `report_markdown(text, name)`. Report tables use
`ReportDisplay.display_table(..., name=...)` or an explicitly named bounded
`preview_table`. An unnamed preview stays notebook-only and does not increment
the report table counter. Figures use `figman.render(fig, semantic_name)`;
unknown names, duplicate names and missing alt descriptions fail. These helpers
persist `flock_report_v1` output metadata so export can select the intended
Markdown, HTML table, or PNG representation without a live kernel.

Export ignores unmarked code outputs, logs, implicit DataFrame results, and all
`report_internal` cells. Static Markdown remains report content unless tagged
internal or as a template. Required templates and rendered outputs must be
present exactly once. Commentary-off intentionally omits the declared commentary
sections and leaves the deferred executive summary empty. Missing/duplicate
identities, unsupported output representations, and missing/empty required files
fail export. Save and rerun older notebooks before exporting: outputs created
before this contract have no report identities and are refused.

Reports keep relative semantic media paths. Descriptive alt text is included in
Markdown and Word accessibility descriptions without adding visible captions.
This deliberately changes the nine Markdown image descriptions relative to the
pre-contract baseline; figure titles, numbering, pixels and report wording stay
the same. Review the candidate before separately accepting it.

Re-export to the original run's `exports/` directory (or copy its complete
artifact bundle first). Export validates supporting tables and run files too;
a fresh destination containing only Markdown and DOCX is an incomplete report.
This inventory checks file presence/content boundaries, not analytical validity.
