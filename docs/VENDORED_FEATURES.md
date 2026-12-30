# Vendored Template Features

| Feature | Template repository | Source commits | Local update | Notes |
| --- | --- | --- | --- | --- |
| `parameters` | DataNotebookTemplate | `fab39fb` (`notebook_parameters`), `f8afbcd` (defaults live in the notebook), `2ca01bf` (`effective_parameters` without a mode) | 2026-12-19 | `flock/report_parameters.py` adapts the template's `notebook_parameters` and `effective_parameters` (they sit in the template's `config.py`, which FlockData does not have). Differences: the run-supplied names are `INPUT_DIR`, `OUTPUT_DIR` and `TEMPLATE_NOTEBOOK_PATH` (the template reserves `PROJECT_ROOT`, `OUTPUT_ROOT` and others), the notebook is read from the path the registry names, and a report's exports folder is its `output_dir` key (the template computes `<output_root>/<report id>`). `SnapshotAdapter` takes `read_defaults=False` for a saved registry, as the template does. |
| `inputs` | DataNotebookTemplate | `6723913` (the notebook records the input files it reads), `dc7cad6` (`files_of_run`) | 2026-12-29 | `input_files.py` now comes from CivicNotebookTools. Still copied: `flock/storage/data.py` adds `files_of_run`, `SnapshotAdapter` keeps each run's recorded inputs (`sealed_inputs`) for the capture, and `poe data push` takes `--from` a run. Differences: `poe reproduce` looks only at the files the manifest names (`gather_facts(adapter, manifest)`), and the runner's pre-check of the inputs is gone. |
| `report writing` | DataNotebookTemplate | `c5db7af` (the notebook writes its own report), `1a8861a` (`write` marks a complete folder mixed), `189a789` (a report's figures and tables are written where the notebook renders them, not listed) | 2026-12-20 | The notebook creates its `InteractiveReport` in the setup cell for every run and the cell that ends the report calls `interactive_report.write(OUTPUT_ROOT)`. `report_export.write_report`, `validate_saved_execution`, `scripts/export_report.py` and `poe export` are gone; `SnapshotAdapter.export_report` only checks that every report file exists and is not empty. Differences: FlockData's `InteractiveReport` is its own (outputs are keyed by cell source), and the cell that writes is not the last one, so it does not refuse for cells that have not run. From `189a789`, taken by hand into FlockData's own files (the template does it in `config.py` and `report_export.py`): `flock/report_contract.py` lists only the report's own files (`REPORT_FILES`: the report, the presentation and `SCHEMAS.md`), `write_outputs` writes whatever tables the notebook gives it, and `validate_report_outputs` accepts any safe, unduplicated figure or table name; the template also requires its guide files, which FlockData does not. |
| `figures` (rerun numbering and alt text only) | ScottDataNotebookTemplate | `7454c7b` (#22: rerun-friendly figures and tables), `97d209c` (alt text given at the figure) | 2026-12-19 | `flock/plots.py` `FigureManager` and `flock/report_display.py` `ReportDisplay` come from FlockData, and the template generalized them; only the behaviour was taken, by hand: a figure or table keeps its number when its cell is rerun. `FigureManager.render(fig, name, alt_text=...)` takes the alt text (required, non-blank) as in `97d209c`; FlockData keeps the constructor's `EXPORTS_DIR` argument, and the report's figure names are `FIGURE_NAMES` in `flock/report_contract.py`. The template's other #22 parts were already here (`validate_saved_execution`, `poe versions`). |
| `guide locations` | DataNotebookTemplate | `0fadcf2` `22132a6` and `883be18` (a report's own `guide_location`, a location's `report`), `0b13186` (`--replaces`) | 2026-12-27 | `report_entries` comes from CivicNotebookTools (here `flock/config.py` is the source manifest, not the registry). `flock/storage/guide.py`, `locations.py` and `publication.py` take the template's changes; `flock/storage/cli.py` takes `locate`, `--report` filling in the location, and `--replaces` by hand (see Local changes). |
| `input sources` | DataNotebookTemplate | `83c73c1` (`input_sources.py`, its two test files, the adapter's check in `finalize_exports`) | 2026-12-28 | `flock/input_sources.py` is verbatim; the tests change only as listed under Local changes. Turned on for the Novi reports. Not taken: linked inputs (`data push`/`pull` support) and `InputFiles.sources_markdown`. |
| `build and publish` | DataNotebookTemplate | `83c73c1` (`publish_cli.py`) | 2026-12-28 | `flock/publish_cli.py` is adapted, not verbatim: the template file imports modules FlockData does not have, so a verbatim commit would not pass the hooks. It builds with `execute --in-place` instead of `clean-exports` and `execute`, reads `config/reports.toml` only (no `--project-root` or `--config`), publishes the input data before the report, runs every check by default, can publish several reports in turn, can compare with what is published (not in the template; proposed for it), reproduces from the downloaded data with no fallback to the local folder, and has no check of which report a location already holds before building (the push still refuses). Its tests are FlockData's own. |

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

`project.paths` and `project.ignore_patterns` are used by those modules. `authoring` is not used: its saved-output
format differs from the one `flock/report_export.py` reads, and its `FigureManager` and `ReportDisplay` lack
unnumbered figures and figure rows. `project.worktree` is not used either: `flock/project_root.py` measures every
relative location from the main checkout and does not run Git.

## How to copy from the template

1. Copy the file verbatim in a commit of its own, with a source header that names the template repository and commit.
2. Make FlockData's edits to it in later commits, and record each under "Local changes" below, so the next copy
   knows what to keep.
3. Add or update the feature's row above in the same pull request.

## Local changes

Each edit FlockData makes to a copied file, with the file and the reason, so the next copy keeps it.

- `tests/test_input_sources.py` and `test_adapter_input_sources.py`, `input sources`: import `flock` instead of
  `notebook_project`, and the adapter test unpacks FlockData's three-part run entries. A `link` row is accepted but `poe data push` still uploads the file, so do not use it yet.
- `flock/storage/guide.py`, `guide locations`: no `PARAMETER` constant (the notebook parameter name is written where it is
  used, in `flock/runner.py`).
- `flock/storage/guide.py`, `guide locations`: no project-wide `[storage] guide_location`. It named one publication for every
  report without its own, so a new report's guide could name another's; a config that sets it is refused. Also proposed for the template.
- `flock/storage/cli.py`, `guide locations`: `main` has no `--project-root` (it takes `code_dir` and `project_root` as
  arguments) and `report_settings` reads the registry through `report_entries`; the template's `locate` and `--replaces`
  are added to this file's own `main`, not copied over it.
- `flock/storage/locations.py`, `flock/storage/publication.py`, `flock/storage/cli.py`, `guide locations`: a location's `ignore` (files in
  the folder that are not ours, never reported as left over) and `copies` (a published file also written under another
  name, so an existing link to that name keeps showing the current version). Not in the template; proposed for it.
