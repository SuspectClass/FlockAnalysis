"""Write a generated CSV without overwriting a maintained copy of it.

Some report inputs are generated once and then maintained by hand. Regenerating them
must not silently throw those edits away. `write_guarded` writes to the real path only
when no file is there yet; otherwise it writes the result beside it as
``<name>.generated<suffix>`` (replacing any earlier candidate) and describes how it
differs from the maintained file, so adopting it is a deliberate copy.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

LOG = logging.getLogger(__name__)


def candidate_path(path: Path) -> Path:
    return path.with_name(f"{path.stem}.generated{path.suffix}")


@dataclass(frozen=True)
class Difference:
    """How a candidate CSV differs from the maintained one (compared as text)."""

    identical: bool
    rows_maintained: int
    rows_candidate: int
    columns_only_in_maintained: tuple[str, ...] = ()
    columns_only_in_candidate: tuple[str, ...] = ()
    keyed: bool = False  # rows were matched by key; otherwise whole rows were compared as sets
    rows_only_in_maintained: int = 0
    rows_only_in_candidate: int = 0
    changed_rows: int = 0  # matched by key but with different cells
    changed_cells: dict[str, int] = field(default_factory=dict)  # column -> rows whose cell differs

    def describe(self) -> str:
        if self.identical:
            return "identical to the maintained file"
        parts = [f"{self.rows_maintained} rows maintained, {self.rows_candidate} generated"]
        if self.columns_only_in_maintained:
            parts.append("columns only in the maintained file: " + ", ".join(self.columns_only_in_maintained))
        if self.columns_only_in_candidate:
            parts.append("columns only in the generated file: " + ", ".join(self.columns_only_in_candidate))
        if self.keyed:
            parts.append(f"{self.rows_only_in_maintained} rows only in the maintained file, "
                         f"{self.rows_only_in_candidate} only in the generated file, "
                         f"{self.changed_rows} rows with different cells")
            if self.changed_cells:
                parts.append("rows differing by column: "
                             + ", ".join(f"{name} ({count})" for name, count in sorted(self.changed_cells.items())))
        else:
            parts.append(f"{self.rows_only_in_maintained} rows only in the maintained file, "
                         f"{self.rows_only_in_candidate} only in the generated file")
        return "; ".join(parts)


def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def compare_csv(maintained: Path, candidate: Path, key: Sequence[str] = ()) -> Difference:
    """Compare two CSV files cell by cell as text; match rows by `key` when it identifies them."""
    old, new = _read(maintained), _read(candidate)
    only_old = tuple(c for c in old.columns if c not in new.columns)
    only_new = tuple(c for c in new.columns if c not in old.columns)
    common = [c for c in old.columns if c in new.columns]
    old_rows = list(old[common].itertuples(index=False, name=None))
    new_rows = list(new[common].itertuples(index=False, name=None))
    if not only_old and not only_new and sorted(old_rows) == sorted(new_rows):
        return Difference(True, len(old), len(new))
    key = [c for c in key if c in common]
    if key and not old.duplicated(key).any() and not new.duplicated(key).any():
        joined = old[common].merge(new[common], on=key, how="outer", suffixes=("_old", "_new"), indicator=True)
        both = joined[joined["_merge"] == "both"]
        changed: dict[str, int] = {}
        differs = pd.Series(False, index=both.index)
        for column in (c for c in common if c not in key):
            mask = both[f"{column}_old"] != both[f"{column}_new"]
            if mask.any():
                changed[column] = int(mask.sum())
                differs |= mask
        return Difference(False, len(old), len(new), only_old, only_new, True,
                          int((joined["_merge"] == "left_only").sum()), int((joined["_merge"] == "right_only").sum()),
                          int(differs.sum()), changed)
    return Difference(False, len(old), len(new), only_old, only_new, False,
                      len(set(old_rows) - set(new_rows)), len(set(new_rows) - set(old_rows)))


@dataclass(frozen=True)
class GuardedWrite:
    path: Path  # where the frame was written
    maintained: bool  # True when a maintained file exists and was left untouched
    difference: Difference | None = None


def write_guarded(frame: pd.DataFrame, path: Path, *, key: Sequence[str] = (), **to_csv_kwargs: Any) -> GuardedWrite:
    """Write `frame` to `path`, or beside it as a candidate if a file is already there."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        frame.to_csv(path, index=False, **to_csv_kwargs)
        return GuardedWrite(path, maintained=False)
    candidate = candidate_path(path)
    frame.to_csv(candidate, index=False, **to_csv_kwargs)
    difference = compare_csv(path, candidate, key)
    LOG.warning("%s already exists and was left unchanged. The newly generated version is %s (%s). "
                "To adopt it, copy it over the maintained file.", path, candidate, difference.describe())
    return GuardedWrite(candidate, maintained=True, difference=difference)
