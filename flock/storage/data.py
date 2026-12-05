"""Publish a report's input data to a storage location, and fetch it back.

A data publication is the files the report's `inputs` patterns match under its data folder, at
their paths relative to it (the names the run manifest's `inputs` use), plus a
`data-publication.json` written last that records each file's id, version and sha256. Someone
who pulls it into their own data folder can then check it against a run's manifest.

Data that sits under a folder marked `.unredacted` is never published.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..run_manifest import file_digest
from ..unredacted import MARKER, unredacted_inputs
from .base import Storage, normalize_path, sha256_hex
from .publication import PublishError, write_files

DATA_PUBLICATION = "data-publication.json"
SCHEMA = 1


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class DataFile:
    path: str  # relative to the data folder
    source: Path
    sha256: str
    size: int


def plan_data(data_dir: Path, files: Iterable[Path]) -> list[DataFile]:
    """The input files to publish. Refuses before anything is written if there are none, or any is unredacted."""
    found = sorted(set(files))
    if not found:
        raise PublishError(f"The report's inputs match no files under {data_dir}")
    marked = unredacted_inputs(found, relative_to=data_dir)
    if marked:
        raise PublishError(f"Cannot publish data under a folder marked {MARKER}: " + ", ".join(marked[:10])
                           + (f" (+{len(marked) - 10} more)" if len(marked) > 10 else ""))
    return [DataFile(normalize_path(path.relative_to(data_dir).as_posix()), path, file_digest(path), path.stat().st_size)
            for path in found]


@dataclass
class DataPublishResult:
    written: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    orphaned: list[str] = field(default_factory=list)  # in the location, not in this publication
    publication: dict[str, Any] = field(default_factory=dict)
    changed: bool = False


def _comparable(publication: dict[str, Any]) -> tuple[Any, ...]:
    return tuple((f["path"], f["id"], f["version"], f["sha256"]) for f in publication["files"])


def read_data_publication(storage: Storage) -> dict[str, Any]:
    if storage.stat(DATA_PUBLICATION) is None:
        raise PublishError(f"No data has been published here ({DATA_PUBLICATION} is missing)")
    publication: dict[str, Any] = json.loads(storage.read(DATA_PUBLICATION))
    if publication.get("schema") != SCHEMA:
        raise PublishError(f"Unsupported {DATA_PUBLICATION} schema: {publication.get('schema')!r}")
    return publication


def publish_data(files: list[DataFile], storage: Storage, *, pin: bool = True,
                 now: Callable[[], datetime] = _now) -> DataPublishResult:
    """Publish the files, then the record of them. A file the location already holds is not uploaded again."""
    existing = read_data_publication(storage) if storage.stat(DATA_PUBLICATION) is not None else None
    result = DataPublishResult()
    result.written, result.unchanged, records = write_files(
        storage, [(f.path, f.source.read_bytes, f.sha256) for f in files], pin=pin)
    publication = {"schema": SCHEMA, "published_at": now().isoformat(),
                   "files": sorted(records, key=lambda r: r["path"])}
    if existing is not None and _comparable(existing) == _comparable(publication):
        result.publication = existing
    else:
        storage.write(DATA_PUBLICATION, (json.dumps(publication, indent=2, sort_keys=True) + "\n").encode("utf-8"),
                      pin=pin)
        result.publication, result.changed = publication, True
    listed = {r["path"] for r in records} | {DATA_PUBLICATION}
    result.orphaned = sorted(e.path for e in storage.entries() if e.path not in listed)
    return result


@dataclass(frozen=True)
class DataPullResult:
    files: int
    bytes: int


def pull_data(storage: Storage, destination: Path) -> DataPullResult:
    """Fetch the published data into a new or empty folder, every file checked against its sha256.

    The files are collected beside the destination and moved into place only when all of them
    check out, so a failure leaves nothing behind.
    """
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise PublishError(f"Destination must be new or empty: {destination}")
    publication = read_data_publication(storage)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = Path(tempfile.mkdtemp(prefix=f".{destination.name}-partial-", dir=destination.parent))
    try:
        total = 0
        for record in publication["files"]:
            path = normalize_path(record["path"])
            data = storage.read(path)
            if sha256_hex(data) != record["sha256"]:
                raise PublishError(f"Cannot pull; nothing was kept: {path} differs from the data publication")
            target = partial / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            total += len(data)
        (partial / DATA_PUBLICATION).write_bytes(storage.read(DATA_PUBLICATION))
        if destination.exists():
            destination.rmdir()
        os.replace(partial, destination)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    return DataPullResult(len(publication["files"]), total)
