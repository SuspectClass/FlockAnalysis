"""What FlockData adds around the library's sealed exports.

Every run of a report (a snapshot capture, `poe execute`, `poe execute-isolated`) produces a folder sealed by the
library (`civic_notebook_tools.provenance.seal`, through the snapshot adapter). Here is what the library has no
equivalent for: checking a folder read from disk.
"""
from __future__ import annotations

from pathlib import Path

from civic_notebook_tools.provenance.run_manifest import MANIFEST_FILE, read_manifest
from civic_notebook_tools.provenance.seal import compare_folder


def check_folder(folder: Path, manifest: dict | None = None) -> list[str]:
    """Problems found comparing a folder with its manifest (none means they agree).

    Reads the files as they are now. A manifest's status cannot be kept true after it is written:
    something that writes into the exports directly (a notebook cell run in JupyterLab) cannot call
    `mark_mixed`. So it is checked when it is relied on: when a run has just copied its files
    into the exports (`poe execute`), and by anything that will publish or compare a folder.
    `manifest` defaults to the folder's own `manifest.json`. A check is true at the moment it is
    made; a folder can change afterwards.
    """
    if manifest is None:
        manifest = read_manifest(folder)
        if manifest is None:
            return [f"{MANIFEST_FILE} is missing"]
    return compare_folder(folder, manifest).problems()
