# FlockData — Novi audit analysis

This project builds a story-driven Jupyter report about searches recorded in Novi Police Department Flock audit exports. A network-audit row is treated as surveillance activity involving Novi’s shared Flock system whether or not a result was returned. The report distinguishes Novi-user organization-audit rows from outside-agency network-audit rows and documents the limits of both.

## Run the report

From `code/`, prepare the accepted IJ article matches and open the notebook:

```bash
.venv/bin/python scripts/misuse_workflow.py all
.venv/bin/jupyter lab novi_flock_data_analysis.ipynb
```

Run the notebook from top to bottom. The commentary is written in ordinary, visible Markdown cells tagged as templates; `{variable}` placeholders are expanded by nearby code cells for the generated report. Those template cells remain visible and editable in VS Code but are omitted from the exported report, which includes the expanded commentary instead. The tagged parameter cell controls `INCLUDE_COMMENTARY`; the default report contains the owner’s draft commentary. To run the same notebook in data-only mode, set it to `False` in the parameter cell, or use the environment override below. The command updates the executed outputs in the same notebook file:

```bash
FLOCK_INCLUDE_COMMENTARY=false .venv/bin/jupyter nbconvert --to notebook --execute --inplace novi_flock_data_analysis.ipynb --ExecutePreprocessor.timeout=300
.venv/bin/python scripts/export_report.py
```

The notebook calculates and presents the findings, with supporting tables and source information in its appendix. After running it in VS Code, save the executed notebook and run the final cell. That cell writes `../exports/novi-analysis/Novi_Flock_Analysis.md` and generates `Novi_Flock_Analysis.docx` from that Markdown (requires Pandoc). If you execute the notebook with `nbconvert`, run `scripts/export_report.py` after execution so the exports use the newly saved cell outputs. Both files use the same rendered narrative, charts, and tables. Generated TSVs, figures, queries, and runtime/source fingerprints also go to `../exports/novi-analysis/`. No second notebook is part of the workflow.

## Inputs and setup

The repository expects the complete audit CSVs and supporting data in `../data/novi/`. Split copies of the oversized files are not used. Directive 581 is linked from its official [PowerDMS document page](https://public.powerdms.com/NOVI/tree/documents/3182088), so no local PDF is required. The analysis also uses the ICE 287(g) roster and the prepared misuse workflow input described in `MISUSE_ARTICLE_REVIEW.md`.

To set up a new Python environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m ipykernel install --sys-prefix --name flockdata --display-name "Python (FlockData code .venv)"
.venv/bin/python scripts/notebook_git_setup.py --install
```

The last command installs this clone's local Git notebook filter and textconv settings. The notebook also runs `scripts/notebook_git_setup.py --check` during setup and displays the installation command if the settings are missing or broken; it skips temporary Papermill mirrors outside the checkout. The check never changes Git config. The rules in `.gitattributes` are shared by Git, but Git does not transfer `.git/config` when someone clones the repository, so each clone must run the install command once after installing requirements. The filter strips notebook outputs from staged Git content while leaving the working notebook available for editing. It keeps stable cell IDs and makes local notebook diffs ignore execution counts and output noise.

Notebook execution uses a local loopback socket and loads the large CSVs into memory. Each output run records package versions and hashes of the source files/code used.

## Project layout

```text
FlockData/
├── data/novi/                      # Original source data and Directive 581 PDF
├── exports/novi-analysis/          # Generated Markdown/Word reports and supporting data
└── code/
    ├── novi_flock_data_analysis.ipynb
    ├── scripts/export_report.py   # Re-export Markdown and DOCX from the saved notebook
    ├── scripts/misuse_workflow.py  # IJ candidate, review, and preparation CLI
    ├── flock/                      # Analysis, quality, story helpers, exports
    ├── tests/
    └── EXPORTS.md                  # Export row grains and interpretation
```

`novi_flock_data_analysis.ipynb` is the reviewed, editable report and the sole source for the narrative and analysis flow.

The article-by-article process and review decisions are documented in [MISUSE_ARTICLE_REVIEW.md](MISUSE_ARTICLE_REVIEW.md). Agent confidence is a review score, not a calibrated probability; the current provisional acceptance threshold is 0.90. The workflow prepares `../exports/novi-analysis/misuse_notebook_input.csv`, the notebook’s sole misuse-specific input. It does not rerun article review.

The prior Google Doc used for numeric comparison is available at: https://docs.google.com/document/d/1yndDCXsbwjGoai9rYCRNW-Eo-nEMuo8hhHnzxsOyH6U/edit

## Validation

Run `.venv/bin/python -m pytest` and execute the notebook after updating its source or analytical helpers. See [VALIDATION.md](VALIDATION.md) for the latest completed checks. See [EXPORTS.md](EXPORTS.md) for the intended report outputs and the purpose of supporting files.

To capture the pre-refactor notebook with Papermill in both commentary modes, install the requirements and run this from `code/`:

```bash
.venv/bin/python scripts/notebook_baseline.py capture .notebook-baselines/pre-refactor-YYYY-MM-DD
```

The capture command uses the `flockdata` Jupyter kernel by default (`FLOCK_PAPERMILL_KERNEL` can override it). It runs each mode in a fresh mirrored project, links input data for reading, copies the accepted IJ input, exports reports from Papermill's saved notebooks, and records SHA-256 fingerprints plus source/runtime identity. The destination must not already exist; a completed baseline is never overwritten. Baseline directories contain full executed notebooks and analysis exports, so keep them local and do not commit or share them. Papermill's `INCLUDE_COMMENTARY` parameter and the environment override are both set for each mode.

Repeat both runs against a baseline with a new destination:

```bash
.venv/bin/python scripts/notebook_baseline.py repeat \
  .notebook-baselines/pre-refactor-YYYY-MM-DD \
  .notebook-baselines/repeat-YYYY-MM-DD
```

The comparator requires the same inputs, Python/Papermill versions, and kernel, then checks report text, executed notebook results, analytical exports, and figures referenced by the report. Source revision and working-tree identity remain in each manifest for provenance; code-cell source, regenerated cell IDs, Jupytext pairing metadata, and the source-notebook copy are not compared. The executed notebook remains compared, including Markdown prose, non-empty cell tags, and outputs. The comparator ignores execution/Papermill bookkeeping, Jupytext's cell-layout hint, empty tag arrays, generated table UUIDs, DOCX creation/modification timestamps, the run manifest's execution timestamp, and unlinked duplicate PNG resources left by older exports. Referenced PNGs are compared by decoded pixels. A mismatch is listed in `comparison.json`, and the command exits nonzero. Verify a capture and prove the comparator catches a changed report with:

```bash
.venv/bin/python scripts/notebook_baseline.py verify .notebook-baselines/pre-refactor-YYYY-MM-DD
.venv/bin/python scripts/notebook_baseline.py self-test .notebook-baselines/pre-refactor-YYYY-MM-DD
```

Existing captures can also be compared using the `compare BASELINE CANDIDATE` subcommand.

The full Papermill integration check is opt-in because it executes both complete analyses:

```bash
FLOCK_RUN_NOTEBOOK_INTEGRATION=1 .venv/bin/python -m pytest -m integration
```

The repository does not publish or send the draft externally. The owner should review and edit the commentary before sharing the report.
