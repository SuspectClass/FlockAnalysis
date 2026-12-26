# Novi analysis outputs

The notebook is the report source. Run the `novi-analysis` report for the narrative version or `novi-just-the-facts` for the data-only version (`INCLUDE_COMMENTARY` off). The notebook also builds the Council presentation from that run's calculated values and generated figures. When it runs, the notebook writes `Novi_Flock_Analysis.md` from its own rendered output (the cell that calls `interactive_report.write`) and creates `Novi_Flock_Analysis.docx` from that Markdown. The Markdown is the reader-facing report source for both report formats; the DOCX is a review copy.

## The two useful outputs

- **Story report:** [`novi_flock_data_analysis.ipynb`](novi_flock_data_analysis.ipynb), with the draft owner commentary available for review.
- **Markdown report:** `../exports/novi-analysis/Novi_Flock_Analysis.md`, a rendered report with charts, tables, and captions. Its chart images are stored beside it in `Novi_Flock_Analysis_files/` so the Markdown remains portable.
- **Council presentation:** `../exports/novi-analysis/flock_council_highlights.pptx`, a draft highlights deck generated from the notebook's current values and same-run chart images. Presentation title, slide order, wording, notes, palette, metrics, figure choices, and blog URL/QR settings live in notebook cells; the QR is regenerated from the configured URL. Standard slides place the visible URL and QR in the footer, while the opening and closing slides use larger body callouts. Shared PowerPoint layout and file-writing logic lives in `flock/presentation.py`.
- **Article and incident table:** [`../exports/novi-analysis/agency_article_appendix.tsv`](../exports/novi-analysis/agency_article_appendix.tsv), with one row per accepted incident–article–agency match. Incident details, the Flock agency name, article URL, and IJ entry label are separate fields; the IJ entry label is often a location/month label rather than the news headline. `date_display` and `date_raw` preserve IJ’s date fields, with reviewed display-date corrections applied to `date_display`. `correction_summary` names any reviewed field changes and their recorded reason; it is blank when no corrections were applied. `data_source` identifies the incident dataset (currently `IJ`). `novi_searches_august` is the agency-level Novi search count and repeats for each incident row. Agency incident and article counts can be derived by grouping on `flock_agency` and counting distinct incident IDs and article URLs. Supplementary citations and review workflow status are excluded from this table for now.
- **Word review copy:** `../exports/novi-analysis/Novi_Flock_Analysis.docx`, generated from the Markdown report when the notebook writes it. Requires Pandoc.
- **Flyer:** `../exports/novi-analysis/Novi_Flock_Flyer_HTML/index.html`, with its stylesheet and image assets in the same directory. The notebook generates this two-page HTML/CSS flyer; the manually maintained Word copy is separate and is not overwritten.

`poetry run poe execute` synchronizes and runs the paired notebook in place, refreshing the standard outputs below. For a one-off isolated run in a fresh directory, use `poetry run poe execute-isolated`; its `exports/` folder contains the complete bundle. `poetry run poe snapshot repeat` runs the repeatable comparison against the accepted snapshot.

## Supporting files

The notebook also writes supporting TSV/CSV files under `../exports/novi-analysis/`. The notebook's IJ inputs are the IJ export and the `ij_flock_matches.csv` and `ij_corrections.csv` files written to `../data/novi/ij/` by `poetry run poe ij export`. They serve reproducibility and follow-up analysis; they are not a list of additional reports to read.

- **Source and run records:** `source_manifest.tsv` and `SCHEMAS.md` record input identity and output columns. `manifest.json`, written last when a run seals its exports (see the README's "The run manifest"), records how the folder was generated: the code commit, lockfile and environment, the run's settings, a hash of every input, and a hash of every file in the folder. `source_manifest.tsv` lists CSV inputs and FOIA Markdown records with type, file size, SHA-256, and row/document count. Its `drive_url` cell contains current source links; when one local CSV combines multiple FOIA exports, the links are separated by semicolons. The inputs, including `supplemental_agency_data.csv` and the six FOIA Markdown records, are published alongside the exports rather than copied into them; `manifest.json` records each by hash. The notebook appendix omits contact-email metadata from its rendered copy. The notebook source keeps each query beside the section that uses it. Directive 581 is linked from its official PowerDMS page in the notebook.
- **Quality and reconciliation:** the audit quality checks, cross-log reconciliation and file-overlap comparisons are not exported; they can be rerun from the published inputs and the notebook, and the report states the figures that matter.
- **Selected analysis tables:** the notebook exports a deliberate set of summaries, agency crosswalks, and audit checks. Record-level detail and intermediate calculation frames remain available during notebook analysis but are not exported automatically. `SCHEMAS.md` lists the tables included in the latest run.
- **Misuse workflow review files:** `misuse_article_review.tsv`, `ij_alpr_abuse_agency_matches.csv`, and related files carry agent recommendations and candidate context for article review. The comparison's allowed set is Novi's outward-sharing agencies in the October 5, 2026 `SharedNetworks` snapshot (`networks_i_m_sharing`), not all Flock customers or the ICE/287(g) roster. A location-derived candidate is only a lead. Each agency link uses the composite key `(state_code, normalized_agency_name)`; its name is a display label. Agent confidence and evidence describe the recommendation. Human reviewers record a categorical decision, reviewer name, and optional notes in the browser page; confidence is not required. `../data/derived/misuse_notebook_input.csv` is the single curated misuse input consumed by the notebook. The matching rule and review fields are documented in `MISUSE_ARTICLE_REVIEW.md`.
- **Article review and corrections:** `poetry run poe ij prepare --data-dir ../data/novi` generates the review page. Import its downloaded changes CSV with `poetry run poe ij import --data-dir ../data/novi path/to/changes.csv`; this validates and merges agency decisions and article/incident/supplementary-source corrections into `../data/novi/ij/ij_review.csv`. `ij export` then writes the matches and corrections files the notebook reads. The review file is the source of truth for browser review decisions and report corrections.
- **PNG charts:** saved copies of notebook charts, useful for reuse outside Jupyter; they duplicate the inline figures.

These files are regenerated by the notebook or misuse workflow from the original inputs. FOIA appendix content is read directly from `../data/novi/foia-other/`; those source files remain unchanged. Other source files under `../data/novi/` also remain unchanged. Missing values in TSV files are blank cells; import IDs and case values as text in spreadsheet software. No output is published or written back to Drive.

The notebook writes its selected analytical exports once, after all report sections and supporting audit queries have run. IJ search totals are calculated from the loaded primary-window outside audit, grouped by normalized state/agency identity before joining accepted article matches; legacy search-count columns in the review CSV are not used by the notebook.

Agency geography overrides are maintained in `../data/supplemental_agency_data.csv`, keyed by exact `department_name`, with `county`, `state`, and optional `jurisdiction` (`statewide`) fields. The redacted input is published alongside the exports so the classifications used in a run can be reviewed. Blank county means no county was individually recorded. The file can list agencies of several counties, and each report names its home county. An agency whose jurisdiction crosses a county line lists each county, separated by `;`, and counts as in the home county if any of them is. For this report we assume the file lists every home-county agency label in the data; any other Michigan agency, listed or not, is grouped outside the home county. If the list is incomplete, that assumption misclassifies the omitted home-county agency. Unlisted department states continue to be inferred from their exported labels.

## Counting and interpretation

- The main comparison covers August 1–27, 2026 in America/Detroit. Novi-user searches come from the organization audit; outside-agency searches come from the August network audit.
- One parsed CSV search row is counted once. `Total Networks Searched` is scope information and is never multiplied into search counts.
- The September network comparison is separate from August; the network exports overlap on August 31 and are not silently combined.
- Agency labels are kept as exported unless an explicit, documented crosswalk is used. Home location does not establish where a search was aimed.
- A network-audit row is surveillance activity involving Novi’s shared Flock system whether or not it returned a result. The logs do not show hits, particular camera images, or later disclosures.

See the notebook’s Methods and FAQ for the full definitions, limitations, and source links. See `VALIDATION.md` for checks performed on the current notebook.

## Enforced export inventory

The report notebook declares its own files, named outputs and sections (the `report-declaration` cell and the tags on
its template cells; see the README), and `flock/report_contract.py` checks the report against that. The files every run
writes are the report and its `.docx`, any `EXTRA_REPORT_FILES` and `SCHEMAS.md`. The declaration does not list figures or tables: each is written where the notebook renders it, under
a safe name and once, a figure with alt text, and the analytical tables are the
ones the notebook exports. A figure or table added or removed shows in the
snapshot comparison. Report output metadata is `flock_report_v1`; unmarked code
outputs and internal cells are not exported. The immigration table remains a
deliberately bounded report table; unnamed QA previews remain notebook-only.
Missing or duplicate required rendered text, duplicate or unsafe figure and
table names, unsupported representations, and missing/empty report files fail.
Re-export into the original complete bundle, rather than an empty directory.
