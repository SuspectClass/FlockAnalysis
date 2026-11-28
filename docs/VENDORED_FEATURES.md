# Vendored Template Features

| Feature | Template repository | Source commits | Local update | Notes |
| --- | --- | --- | --- | --- |
| `baselines` | DataNotebookTemplate | `20ca332` (runner), `ce25077` (read inputs in place), `1b7539c` (automatic cleanup), `30c7d11` (`SnapshotBase`), `8d399f8` (real-project execution and capture-local kernel), `9035497` (start-state provenance), `4ba3e75` (save config at start), `7433a80` (CLI discoverability), `4277dc9` (report-driven defaults) | 2026-11-28 | `SnapshotBase` supplies report, notebook, mode, export and verification defaults; FlockData overrides the notebook-name, mode-parameter and mode-environment hooks and keeps its custom exports and linked-image handling. |

The integrated template state is DataNotebookTemplate `4277dc9`, including the
discoverability changes from `7433a80` and report-driven defaults. Update this row
when the snapshot feature is copied from a newer template revision. See the
template's `docs/FEATURES.md`, section 8, for the file list and update procedure.
