# FlockData — Novi audit analysis

This project builds a story-driven Jupyter report about searches recorded in Novi Police Department Flock audit exports. A network-audit row is treated as surveillance activity involving Novi’s shared Flock system whether or not a result was returned. The report distinguishes Novi-user organization-audit rows from outside-agency network-audit rows and documents the limits of both.

## Run the report

From `code/`, refresh the misuse article candidates/review import and open the notebook:

```bash
make misuse-workflow
make notebook
```

Run the notebook from top to bottom. The commentary is written in ordinary, visible Markdown cells tagged as templates; `{variable}` placeholders are expanded by nearby code cells for the generated report. Those template cells remain visible and editable in VS Code but are omitted from the exported report, which includes the expanded commentary instead. The tagged parameter cell controls `INCLUDE_COMMENTARY`; the default report contains the owner’s draft commentary. To run the same notebook in data-only mode, set it to `False` in the parameter cell, or use the environment override below. The command updates the executed outputs in the same notebook file:

```bash
FLOCK_INCLUDE_COMMENTARY=false make execute
make export
```

The notebook calculates and presents the findings, with supporting tables and source information in its appendix. After running it in VS Code, save the executed notebook and run the final cell. That cell writes `../exports/novi-analysis/Novi_Flock_Analysis.md` and generates `Novi_Flock_Analysis.docx` from that Markdown (requires Pandoc). If you execute the notebook with `nbconvert`, run `scripts/export_report.py` after execution so the exports use the newly saved cell outputs. Both files use the same rendered narrative, charts, and tables. Generated TSVs, figures, queries, and runtime/source fingerprints also go to `../exports/novi-analysis/`. The Python source file is the notebook's tracked representation; there is one report notebook.

Each analytical section now calculates its own named results. The executive summary's editable template stays at the top, and its resolved preview appears in the final cell after those results exist. Export places that resolved text at the top of the report. Rerun finalization after changing a section's results; save the notebook text before rendering templates. The final cell also persists the resolved summary for later CLI export, so the CLI does not need the kernel's variables. Supporting audit queries occupy an internal appendix, and the selected analytical exports are written at finalization.

## Inputs and setup

The repository expects the complete audit CSVs and supporting data in `../data/novi/`. Split copies of the oversized files are not used. Directive 581 is linked from its official [PowerDMS document page](https://public.powerdms.com/NOVI/tree/documents/3182088), so no local PDF is required. The analysis also uses the ICE 287(g) roster and the prepared misuse workflow input described in `MISUSE_ARTICLE_REVIEW.md`.

Reviewed agency geography is maintained in `../data/supplemental_agency_data.csv`, keyed by exact department name. It records county, state, and optional statewide jurisdiction. The report assumes every Oakland County agency label in the data is listed there; a Michigan label absent from the file is treated as outside Oakland County. State is inferred from unlisted department labels.

Install Poetry 2.x once as a separate command-line tool (for example, with pipx). Use Python 3.14 for the tested environment; Python 3.11–3.14 are supported. Poetry reads dependencies from `pyproject.toml` and the committed `poetry.lock`. From `code/`, the Makefile is the project entry point:

```bash
make setup
make verify
make versions
```

`make setup` installs the locked dependencies into the project-local `.venv` and registers the `flockdata` Jupyter kernel in that environment. The tracked source is `novi_flock_data_analysis.py`, a Python file with notebook cell markers. The `.ipynb` is a local working copy and is ignored by Git. `make notebook` creates it from the tracked source if it is missing; `make sync` synchronizes changes between the paired files.

In VS Code, select `.venv/bin/python` as the notebook kernel. The `flockdata` kernel is installed inside `.venv`; setup refreshes it for the current checkout. Pandoc is a separate system dependency required to create DOCX files and is reported by `make versions`.

Other Makefile commands are `make test` for pytest, `make integration` for the opt-in full-notebook Papermill test, `make misuse-workflow` to refresh candidate and notebook-input data, `make prepare-article-review` to prepare the article-review queue and generate its page, `make import-article-review FILE=...` to validate and apply an exported review, `make notebook` to open JupyterLab, `make execute` to run the notebook in place, `make export` to export the saved notebook, and `make verify` to check the editable package and kernel. `make baseline` runs the two-mode Papermill comparison against the current accepted capture; use `make baseline ARGS="--help"` for its options.

Notebook execution uses a local loopback socket and loads the large CSVs into memory. Each output run records package versions and hashes of the source files/code used.

## Project layout

```text
FlockData/
├── data/novi/                      # Original source data and Directive 581 PDF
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

`novi_flock_data_analysis.py` is the reviewed, editable source for the narrative and analysis flow. The ignored `.ipynb` is generated from it when needed.

The article-by-article process and review decisions are documented in [MISUSE_ARTICLE_REVIEW.md](MISUSE_ARTICLE_REVIEW.md). Agent confidence is a review score, not a calibrated probability; the current provisional acceptance threshold is 0.90. The report reads `../data/derived/misuse_notebook_input.csv`; the separate article-review commands below prepare and apply its reviewed contents.

## Review IJ articles and record corrections

From `code/`, prepare the review queue and generate the local review page:

```bash
make prepare-article-review
```

Open `../exports/novi-analysis/article-agency-review.html` in a
browser. The page reviews articles by URL, with one association row per Novi
sharing agency. Its **IJ article corrections** section records optional title
and URL replacements, plus incident type, report date/period, and description
corrections keyed by incident ID. Use correction notes to record the reason or
supporting source. The original IJ values remain visible in the form.

Agency edits and corrections autosave in that browser's Local Storage. Use
**Export changed rows CSV** for a portable copy; the single file contains
`association`, `article_correction`, `incident_correction`, and
`supplementary_source` rows. **Import
review CSV** restores an exported file into the page. Keep the CSV as the
durable handoff; browser storage is specific to the browser and page path.
Article sites may block the embedded preview; use **Open article in new tab**.

Import the downloaded CSV to validate and persist the changes, then rebuild
the notebook input and review page:

```bash
make import-article-review FILE="$HOME/Downloads/article-review-changes.csv"
```

Import validates the whole CSV before writing, merges it into the durable
`../data/ij_article_review_overrides.csv`, backs up the previous store under
`code/tmp/article-review-backups/`, and rebuilds the review exports. The
notebook is not rerun automatically; run it after importing to use the updated
agency associations and article corrections. `make misuse-workflow` also
preserves and applies the imported overrides when rebuilding its outputs.

The prior Google Doc used for numeric comparison is available at: https://docs.google.com/document/d/1yndDCXsbwjGoai9rYCRNW-Eo-nEMuo8hhHnzxsOyH6U/edit

## Validation

Run `make test` and execute the notebook after updating its source or analytical helpers. See [VALIDATION.md](VALIDATION.md) for the latest completed checks. See [EXPORTS.md](EXPORTS.md) for the intended report outputs and the purpose of supporting files.

To capture the pre-refactor notebook with Papermill in both commentary modes, run this from `code/`:

```bash
.venv/bin/python scripts/notebook_baseline.py capture .notebook-baselines/pre-refactor-YYYY-MM-DD
```

The capture command uses the `flockdata` Jupyter kernel by default (`FLOCK_PAPERMILL_KERNEL` can override it). It runs each mode in a fresh mirrored project, links input data for reading, copies the accepted IJ input, exports reports from Papermill's saved notebooks, and records SHA-256 fingerprints plus source/runtime identity. The destination must not already exist; a completed baseline is never overwritten. Baseline directories contain full executed notebooks and analysis exports, so keep them local and do not commit or share them. Papermill's `INCLUDE_COMMENTARY` parameter and the environment override are both set for each mode.

Run a review capture against the accepted baseline. With no arguments, `make baseline` creates a UTC timestamped directory under `.notebook-baselines/`, compares it with `.notebook-baselines/.current` (falling back to the legacy `.notebook-baselines/current` link until the first acceptance), and updates `.notebook-baselines/.latest` after the capture and comparison finish. A completed capture becomes `.latest` even when differences make the command exit nonzero.

```bash
make baseline ARGS="--html"
```

`--html` also writes `review.html` beside the capture and opens it in the default browser. The page is self-contained and uses the pinned Diff2Html assets in `scripts/`; see `scripts/DIFF2HTML-LICENSE.txt` for its license.

Pass one path to choose the output directory, or two paths to choose both baseline and output:

```bash
make baseline ARGS=".notebook-baselines/my-review"
make baseline ARGS=".notebook-baselines/older .notebook-baselines/my-review --html"
```

The comparator requires the same inputs, Python/Papermill versions, and kernel, then checks report text, analytical exports, and figures referenced by the report. Executed notebooks remain in each capture and are checked for execution errors, but their serialized contents are omitted from comparison; report Markdown and analytical exports provide reviewable output comparisons. DOCX content is omitted because it is generated from Markdown; the comparison still detects if the DOCX file is missing. Source revision and working-tree identity remain in each manifest for provenance. The comparator ignores execution/Papermill bookkeeping, cell-layout metadata, empty tag arrays, generated table UUIDs, the run manifest's execution timestamp, and unlinked duplicate PNG resources left by older exports. Referenced PNGs are compared by decoded pixels. A mismatch is listed in `comparison.json`, and the command exits nonzero. Verify a capture and prove the comparator catches a changed report with:

```bash
.venv/bin/python scripts/notebook_baseline.py verify .notebook-baselines/pre-refactor-YYYY-MM-DD
.venv/bin/python scripts/notebook_baseline.py self-test .notebook-baselines/pre-refactor-YYYY-MM-DD
```

Existing captures can also be compared using the `compare BASELINE CANDIDATE` subcommand.

After inspecting a run, accept either the latest run or a specific completed run. Acceptance only moves the `.current` symlink; it does not rerun the notebook or modify the capture:

```bash
make baseline ARGS="--accept"
make baseline ARGS="--accept .notebook-baselines/my-review"
```

Every capture directory remains unchanged after creation. The aliases `.latest` and `.current` and all captures are local and ignored by Git. The Phase 0 capture remains the fixed pre-refactor reference; it is separate from the routine `.current` review baseline.

The full Papermill integration check is opt-in because it executes both complete analyses:

```bash
make integration
```

The repository does not publish or send the draft externally. The owner should review and edit the commentary before sharing the report.
