"""What FlockData adds around the library's sealed exports.

Every run of a report (a snapshot capture, `poe execute`, `poe execute-isolated`) produces a folder sealed by the
library (`civic_notebook_tools.provenance.seal`, through the snapshot adapter). Here is what the library has no
equivalent for: marking a failed run, checking a folder read from disk, and finding a report's folder.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from civic_notebook_tools.provenance.run_manifest import (FAILED, MANIFEST_FILE, RUN, SCHEMA_VERSION, read_manifest,
                                                          write_manifest)
from civic_notebook_tools.provenance.seal import compare_folder, new_run_id

if TYPE_CHECKING:  # only for the annotation below
    from .snapshot_adapter import SnapshotAdapter


def check_folder(folder: Path, manifest: dict | None = None) -> list[str]:
    """Problems found comparing a folder with its manifest (none means they agree).

    Reads the files as they are now. A manifest's status cannot be kept true after it is written:
    something that writes into the exports directly (a notebook cell run in JupyterLab) cannot call
    `mark_mixed`. So it is checked when it is relied on: when a run has just copied its files
    into the exports (`refresh_exports`), and by anything that will publish or compare a folder.
    `manifest` defaults to the folder's own `manifest.json`. A check is true at the moment it is
    made; a folder can change afterwards.
    """
    if manifest is None:
        manifest = read_manifest(folder)
        if manifest is None:
            return [f"{MANIFEST_FILE} is missing"]
    return compare_folder(folder, manifest).problems()


def output_folder(adapter: SnapshotAdapter) -> Path:
    """The report's own exports folder (its `output_dir`, measured from the project root)."""
    return Path(adapter.anchor / adapter.reports[0].output_dir).resolve()


def record_failure(destination: Path, error: BaseException) -> None:
    """Mark the folder's manifest failed: the last run failed, so its files are from an earlier run.

    The template's failed-run shape: the earlier manifest is kept, with status failed and a
    failure entry. A later successful run replaces it.
    """
    destination.mkdir(parents=True, exist_ok=True)
    previous = read_manifest(destination) or {"schema_version": SCHEMA_VERSION, "kind": RUN}
    write_manifest(destination, {**previous, "status": FAILED, "failure": {
        "run_id": new_run_id(), "error_type": type(error).__name__, "message": str(error),
        "at": datetime.now(timezone.utc).isoformat()}})
