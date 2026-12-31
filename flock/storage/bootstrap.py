"""The one line that reproduces a publication of this repository from nothing (the notebooks write it into their
guides). The line itself is the library's; see `civic_notebook_tools.storage.bootstrap`.
"""

from __future__ import annotations

from civic_notebook_tools.storage import bootstrap

REPOSITORY = "SuspectClass/FlockAnalysis"


def command(ref: str, reference: str) -> str:
    """The line for the publication `reference` names (see `Storage.reference`), with the code at `ref`."""
    return bootstrap.command(REPOSITORY, ref, reference)
