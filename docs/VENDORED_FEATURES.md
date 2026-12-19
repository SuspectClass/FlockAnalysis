# Vendored Template Features

| Feature | Template repository | Source commits | Local update | Notes |
| --- | --- | --- | --- | --- |
| `baselines` | DataNotebookTemplate | `20ca332` (runner), `ce25077` (read inputs in place), `1b7539c` (automatic cleanup), `30c7d11` (`SnapshotBase`), `8d399f8` (real-project execution and capture-local kernel), `9035497` (start-state provenance), `4ba3e75` (save config at start), `7433a80` (CLI discoverability), `4277dc9` (report-driven defaults), `1522692` (cleanup independent of manifest contents), `7cc97a4` (TSV comparison skips ignored columns; only that branch of `_artifact_value`) | 2026-12-17 | `SnapshotBase` supplies report, notebook, mode, export and verification defaults; FlockData overrides the notebook-name, mode-parameter and mode-environment hooks and keeps its custom exports and linked-image handling. The `[snapshot] timeout` and `[snapshot.ignore_tsv_columns]` settings from `7cc97a4` were not taken: the adapter still supplies `ignored_tsv_columns`. |
| `manifest` | ScottDataNotebookTemplate | `a2878ae` (`run_manifest.py`), `1232e0d` (`git_provenance.py`), `d7d01de` (the `SCHEMA_VERSION` and `RUN` constants only) | 2026-12-19 | `flock/seal.py` builds the manifest and writes it after the notebook has written the exports, because `poe execute` writes into the exports folder in place; the template's runner publishes from a scratch folder instead. `run_manifest.py` differs from the template in `read_manifest` and `write_manifest` (atomic write; a damaged manifest raises); it has `SCHEMA_VERSION` and `RUN` from `d7d01de` (not the template's `INTERACTIVE`, which FlockData does not write). `snapshot_base.py` calls `git_provenance` directly. Also copied unchanged with a source link: `kernel.py` (`e9c45c3`) and `baseline_runner.py` (`1522692`). |

The integrated template state is DataNotebookTemplate `4277dc9`, including the
discoverability changes from `7433a80` and report-driven defaults. Update this row
when the snapshot feature is copied from a newer template revision. See the
template's `docs/FEATURES.md`, section 8, for the file list and update procedure.
