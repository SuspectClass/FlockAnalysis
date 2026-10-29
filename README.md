# FlockData — Novi audit analysis

A reproducible Python/Jupyter analysis following the DeportationData layout.
The notebook tests the prior Google document's calculations and adds explicit
coverage checks, ID reconciliation, cross-file overlap checks, independent
recounts, visualizations and documented TSV exports.

## Open the notebook

```bash
cd ~/Documents/FlockData/code
source .venv/bin/activate
jupyter lab novi_flock_data_analysis.ipynb
```

Select **Python (FlockData code .venv)** and run all cells. The primary analysis
uses August 1–27, 2026 in America/Detroit, with a separate September 1–27 network
comparison. See notebook methods before changing windows: document claim targets
and the independent recount deliberately refer to those fixed historical scopes.

## Project layout

```text
FlockData/
├── data/novi/                      # Five full CSV inputs plus ICE 287(g) roster
├── exports/novi-analysis/          # Tables, figures, findings, SQL, provenance
└── code/
    ├── .venv/                     # Dedicated Python environment and kernel
    ├── novi_flock_data_analysis.ipynb
    ├── flock/
    │   ├── config.py              # Input filenames, source links, constants
    │   ├── db.py                  # Strict CSV reading and raw DuckDB views
    │   ├── rigor.py               # Typed records, quality and reconciliation
    │   ├── study.py               # Named analysis SQL and document checks
    │   ├── independent.py         # Independent standard-library CSV recount
    │   ├── plots.py               # Editable Matplotlib figures
    │   ├── delivery.py            # TSV, provenance and findings output
    │   ├── misuse.py              # IJ ALPR misuse reports and agency matching
    │   └── analysis.py            # General inventory/export helpers
    ├── scripts/build_notebook.py
    ├── scripts/misuse_workflow.py # Candidate, review-import, and TSV-preparation CLI
    ├── tests/
    ├── requirements.txt
    └── EXPORTS.md                 # Export meanings and derivation rules
```

The audit input manifest excludes split copies. It contains the August Novi
organization audit, full August network audit, August 31–September 29 network
audit, event log, and October 5 sharing snapshot. Missing files fail early.
Original text is retained, and source-record locations trace detail exports back
to parsed CSV records. The overlapping August 31 network records are measured;
there is no silent union of the two network exports.

The misuse-report workflow is managed with `.venv/bin/python
scripts/misuse_workflow.py --help` from `code/`. Run
`.venv/bin/python scripts/misuse_workflow.py all` before opening the notebook.
The current provisional rule accepts agent recommendations with confidence at
or above 0.90. Run `.venv/bin/python scripts/misuse_workflow.py prepare
--min-agent-confidence 0.90` to apply that rule and refresh the exports. Human
review fields remain available in the review TSV for spot-checks or later
reassessment. The article workflow is documented in
[MISUSE_ARTICLE_REVIEW.md](MISUSE_ARTICLE_REVIEW.md).
The article-by-article review process and results are documented in
[MISUSE_ARTICLE_REVIEW.md](MISUSE_ARTICLE_REVIEW.md). The 97 candidate URLs have
separate agent recommendations in
`exports/novi-analysis/ij_alpr_abuse_article_review_results.csv`. Agent
confidence remains separate from human confidence; the script imports human
decisions from the review TSV and applies the selected threshold.

The prior Google Doc used for numeric comparison is available at:
https://docs.google.com/document/d/1yndDCXsbwjGoai9rYCRNW-Eo-nEMuo8hhHnzxsOyH6U/edit

## Setup and validation

For a new environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m ipykernel install --sys-prefix --name flockdata --display-name "Python (FlockData code .venv)"
.venv/bin/python scripts/notebook_git_setup.py --install
```

The last command installs this clone's local Git notebook filter and textconv settings. The notebook also runs `scripts/notebook_git_setup.py --check` during setup and displays the installation command if the settings are missing or broken; it skips temporary Papermill mirrors outside the checkout. The check never changes Git config. The rules in `.gitattributes` are shared by Git, but Git does not transfer `.git/config` when someone clones the repository, so each clone must run the install command once after installing requirements. The filter strips notebook outputs from staged Git content while leaving the working notebook available for editing. It keeps stable cell IDs and makes local notebook diffs ignore execution counts and output noise.

Run tests and execute the notebook:

```bash
.venv/bin/python -m pytest
.venv/bin/jupyter nbconvert --to notebook --execute --inplace novi_flock_data_analysis.ipynb --ExecutePreprocessor.timeout=300
```

Execution writes/replaces generated files under `../exports/novi-analysis/`.
Jupyter requires a local loopback socket. The notebook materializes the audit
CSVs in memory, so allow several GB of available memory. `openpyxl` reads the
supplied 287(g) workbook. Dependencies use version ranges; each output run
records actual versions and source hashes. The workbook filesystem mtime is
recorded as its download capture time, as supplied by the data owner.

An optional HTML copy of the executed notebook can be produced with:

```bash
.venv/bin/jupyter nbconvert --to html novi_flock_data_analysis.ipynb --output-dir ../exports/novi-analysis
```

The builder is an authoring utility, not a prerequisite for analysis. It refuses
to replace an existing notebook unless `--replace` is passed, which first saves
a timestamped backup in `code/tmp/notebook-backups/`. Direct notebook edits are
not automatically copied into the builder.

## Version control

Use `code/` as the repository root, keeping data and exports separate:

```bash
git init
.venv/bin/nbstripout --install --attributes .gitattributes
```

No repository, remote, or commit is created automatically. The filter strips
outputs from Git's copy while preserving the executed working notebook.
