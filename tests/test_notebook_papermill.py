"""Opt-in full notebook execution checks for the Papermill baseline harness."""

import json
import os
from pathlib import Path

import pytest

from flock.template_snapshot.snapshot_adapter import SnapshotAdapter


pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.environ.get("FLOCK_RUN_NOTEBOOK_INTEGRATION") != "1",
    reason="set FLOCK_RUN_NOTEBOOK_INTEGRATION=1 to run both full Papermill executions",
)
def test_notebook_executes_and_exports_both_commentary_modes(tmp_path: Path) -> None:
    baseline = tmp_path / "papermill-baseline"
    root = Path(__file__).resolve().parents[1]
    SnapshotAdapter(root).capture(baseline, os.environ.get("FLOCK_PAPERMILL_KERNEL", "flockdata"))

    manifest = json.loads((baseline / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["runs"]) == {
        "novi-analysis/commentary-on", "novi-analysis/commentary-off",
    }
    for mode in manifest["runs"]:
        run = baseline / mode
        assert (run / "notebooks" / "novi_flock_data_analysis.ipynb").is_file()
        exports = run / "exports"
        assert (exports / "Novi_Flock_Analysis.md").is_file()
        assert (exports / "Novi_Flock_Analysis.docx").is_file()
        assert (exports / "run_manifest.json").is_file()
