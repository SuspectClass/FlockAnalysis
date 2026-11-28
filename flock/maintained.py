"""Write a generated CSV without overwriting a maintained copy of it.

Some report inputs are generated once and then maintained by hand. `write_guarded` writes
to the real path only when no file is there yet; otherwise it writes the result beside it
as ``<name>.generated<suffix>``, so adopting it is a deliberate `diff` and `cp`.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd

LOG = logging.getLogger(__name__)


def candidate_path(path: Path) -> Path:
    return path.with_name(f"{path.stem}.generated{path.suffix}")


def write_guarded(frame: pd.DataFrame, path: Path, **to_csv_kwargs: Any) -> Path:
    """Write `frame` to `path`, or beside it as a candidate if a file is already there. Return where it went."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        frame.to_csv(path, index=False, **to_csv_kwargs)
        return path
    candidate = candidate_path(path)
    frame.to_csv(candidate, index=False, **to_csv_kwargs)
    LOG.warning("%s already exists and was left unchanged. Wrote %s instead; "
                "compare with diff and copy it over to adopt it.", path, candidate)
    return candidate
