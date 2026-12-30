# Vendored Template Features

| Feature | Template repository | Source commits | Local update | Notes |
| --- | --- | --- | --- | --- |
| `parameters` | DataNotebookTemplate | `fab39fb` (`notebook_parameters`), `f8afbcd` (defaults live in the notebook), `2ca01bf` (`effective_parameters` without a mode) | 2026-12-19 | `flock/report_parameters.py` adapts the template's `notebook_parameters` and `effective_parameters` (they sit in the template's `config.py`, which FlockData does not have). Differences: the run-supplied names are `INPUT_DIR`, `OUTPUT_DIR` and `TEMPLATE_NOTEBOOK_PATH` (the template reserves `PROJECT_ROOT`, `OUTPUT_ROOT` and others), the notebook is read from the path the registry names, and a report's exports folder is its `output_dir` key (the template computes `<output_root>/<report id>`). `SnapshotAdapter` takes `read_defaults=False` for a saved registry, as the template does. |
| `inputs` | DataNotebookTemplate | `6723913` (the notebook records the input files it reads), `dc7cad6` (`files_of_run`) | 2026-12-29 | `input_files.py` now comes from CivicNotebookTools. `files_of_run` and `poe data push --from` a run come from CivicNotebookTools' `storage`; `SnapshotAdapter` keeps each run's recorded inputs (`sealed_inputs`) for the capture. Differences: `poe reproduce` looks only at the files the manifest names (`gather_facts(adapter, manifest)`), and the runner's pre-check of the inputs is gone. |
| `report writing` | DataNotebookTemplate | `c5db7af` (the notebook writes its own report), `1a8861a` (`write` marks a complete folder mixed), `189a789` (a report's figures and tables are written where the notebook renders them, not listed) | 2026-12-20 | The notebook creates its `InteractiveReport` in the setup cell for every run and the cell that ends the report calls `interactive_report.write(OUTPUT_ROOT)`. `report_export.write_report`, `validate_saved_execution`, `scripts/export_report.py` and `poe export` are gone; `SnapshotAdapter.export_report` only checks that every report file exists and is not empty. Differences: FlockData's `InteractiveReport` is its own (outputs are keyed by cell source), and the cell that writes is not the last one, so it does not refuse for cells that have not run. From `189a789`, taken by hand into FlockData's own files (the template does it in `config.py` and `report_export.py`): `flock/report_contract.py` lists only the report's own files (`REPORT_FILES`: the report, the presentation and `SCHEMAS.md`), `write_outputs` writes whatever tables the notebook gives it, and `validate_report_outputs` accepts any safe, unduplicated figure or table name; the template also requires its guide files, which FlockData does not. |
| `figures` (rerun numbering and alt text only) | ScottDataNotebookTemplate | `7454c7b` (#22: rerun-friendly figures and tables), `97d209c` (alt text given at the figure) | 2026-12-19 | `flock/plots.py` `FigureManager` and `flock/report_display.py` `ReportDisplay` come from FlockData, and the template generalized them; only the behaviour was taken, by hand: a figure or table keeps its number when its cell is rerun. `FigureManager.render(fig, name, alt_text=...)` takes the alt text (required, non-blank) as in `97d209c`; FlockData keeps the constructor's `EXPORTS_DIR` argument, and the report's figure names are `FIGURE_NAMES` in `flock/report_contract.py`. The template's other #22 parts were already here (`validate_saved_execution`, `poe versions`). |
| `input sources` | DataNotebookTemplate | `83c73c1` (`input_sources.py`, its two test files, the adapter's check in `finalize_exports`) | 2026-12-28 | `flock/input_sources.py` is verbatim; the tests change only as listed under Local changes. Turned on for the Novi reports. Linked inputs in `data push`/`pull` come from CivicNotebookTools' `storage`. Not taken: `InputFiles.sources_markdown`. |
| `build and publish` | DataNotebookTemplate | `83c73c1` (`publish_cli.py`) | 2026-12-28 | `flock/publish_cli.py` is adapted, not verbatim: the template file imports modules FlockData does not have, so a verbatim commit would not pass the hooks. It builds with `execute --in-place` instead of `clean-exports` and `execute`, reads `config/reports.toml` only (no `--project-root` or `--config` of its own; it passes this checkout to the `publications` and `data` commands), publishes the input data before the report, runs every check by default, can publish several reports in turn, can compare with what is published (not in the template; proposed for it), reproduces from the downloaded data with no fallback to the local folder, and has no check of which report a location already holds before building (the push still refuses). Its tests are FlockData's own. |

Each row says which template commits that feature has been brought up to (several rows say which parts of a
template commit were taken, and which were not). Update the row when a feature is copied from a newer template
revision.

## From CivicNotebookTools

These are a dependency, not copies: `pyproject.toml` pins the commit.

| Module | Used for |
| --- | --- |
| `project.registry` | `report_entries` only; FlockData's adapter still defines what a report is |
| `project.local_config` | the untracked `config/reports.local.toml`, for the snapshot settings and the locations |
| `commands`, `snapshot` | the `snapshot` command; `flock/snapshot_adapter.py` subclasses `SnapshotBase` |
| `provenance` | `git_provenance`, `input_files`, `input_sources`, `lockcheck`, `run_manifest`, `unredacted`, and `seal` (through `flock/seal.py`) |
| `storage` | the `publications` and `data` commands, locations, publications, guides, reservations and link downloads. `flock/publishing.py` says where FlockData's reports, data and exports are; `flock/storage/bootstrap.py` keeps the reproduce line the notebooks write |
| `gdrive` | Google Drive locations and the `gdrive-login` and `gdrive-token` commands; `flock/publishing.py` enables it |

`project.paths` and `project.ignore_patterns` are used by those modules. `authoring` is not used: its saved-output
format differs from the one `flock/report_export.py` reads, and its `FigureManager` and `ReportDisplay` lack
unnumbered figures and figure rows. `storage` uses `project.worktree` for location folders; `flock/project_root.py` still finds where a worktree's data,
exports and snapshots are, without running Git.

## How to copy from the template

1. Copy the file verbatim in a commit of its own, with a source header that names the template repository and commit.
2. Make FlockData's edits to it in later commits, and record each under "Local changes" below, so the next copy
   knows what to keep.
3. Add or update the feature's row above in the same pull request.

## Local changes

Each edit FlockData makes to a copied file, with the file and the reason, so the next copy keeps it.

- `tests/test_input_sources.py` and `test_adapter_input_sources.py`, `input sources`: import `flock` instead of
  `notebook_project`, and the adapter test unpacks FlockData's three-part run entries.
