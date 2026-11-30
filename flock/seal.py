"""Seal an export folder: write the run manifest that says what is in it and what made it.

The manifest is written last, over what a run left in the output folder. It lists the
files with their hashes, so the folder is publishable as it stands. Anything that writes
into a sealed folder afterwards should call `run_manifest.mark_mixed`. A run that fails
calls `record_failure`, which keeps the earlier manifest and marks it failed. Built on the
template's `run_manifest` and `git_provenance`.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .config import CODE_DIR
from .git_provenance import git_state, warn_if_unclean
from .lockcheck import drift
from .run_manifest import (COMPLETE, FAILED, FAILED_DIR, MANIFEST_FILE, MIXED, file_digest, read_manifest,
                           unlisted_files, write_manifest)
from .template_snapshot.snapshot_adapter import SnapshotAdapter
from .unredacted import unredacted_inputs

IGNORED = {".DS_Store"}
RUN_RECORD = "run_manifest.json"  # written by the notebook (flock.delivery); not the sealed manifest


def produced_files(directory: Path) -> dict[str, str]:
    """Every file in the folder except the manifest itself, as ``{relative name: sha256}``."""
    return {path.relative_to(directory).as_posix(): file_digest(path)
            for path in sorted(directory.rglob("*"))
            if path.is_file() and path.name not in IGNORED and path.name != MANIFEST_FILE
            and FAILED_DIR not in path.relative_to(directory).parts}


def absolute_paths(value: object, path: str = "") -> list[str]:
    """Where in a manifest a value looks like an absolute path (it would describe one machine)."""
    if isinstance(value, dict):  # file names are keys, so they are checked as well as values
        return [found for key, item in value.items()
                for found in [*absolute_paths(key, f"{path}/{key}"), *absolute_paths(item, f"{path}/{key}")]]
    if isinstance(value, list):
        return [found for index, item in enumerate(value) for found in absolute_paths(item, f"{path}/{index}")]
    return [path] if isinstance(value, str) and (value.startswith("/") or value[1:3] == ":\\") else []


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:10]


def output_folder(adapter: SnapshotAdapter, output_dir: Path | None) -> Path:
    return (output_dir or (adapter.anchor / adapter.reports[0].parameters["OUTPUT_DIR"])).resolve()


def require_locked_environment(root: Path) -> bool | None:
    """True when the installed packages match poetry.lock; None when there is no lock to check.

    Raises with each difference, so a manifest that records the lockfile's hash can be
    trusted to describe the environment that actually ran.
    """
    lock = root / "poetry.lock"
    if not lock.is_file():
        return None
    if problems := drift(lock):
        raise RuntimeError("The installed environment does not match poetry.lock (run `poetry sync`):\n  "
                           + "\n  ".join(problems))
    return True


class PublishNotFinished(RuntimeError):
    """A run was replacing the folder's files and did not finish: they may be part old, part new."""


def record_failure(destination: Path, error: BaseException) -> None:
    """Mark the folder's manifest failed: the last run failed, so its files are from an earlier run.

    The template's failed-run shape: the earlier manifest is kept, with status failed and a
    failure entry. A later successful run replaces it.
    """
    destination.mkdir(parents=True, exist_ok=True)
    previous = read_manifest(destination) or {"schema_version": 3, "kind": "run"}
    write_manifest(destination, {**previous, "status": FAILED, "failure": {
        "run_id": new_run_id(), "error_type": type(error).__name__, "message": str(error),
        "at": datetime.now(timezone.utc).isoformat()}})


def recorded_parameters(folder: Path) -> dict:
    """The settings the notebook says it ran with (see `delivery.write_outputs`).

    Only the notebook knows what it ran with: the environment can override a setting after
    the notebook is started, and a later `poe seal` cannot see that. So the manifest
    copies the notebook's own record instead of working it out again.
    """
    record_file = folder / RUN_RECORD
    if not record_file.is_file():
        raise ValueError(f"{folder} has no {RUN_RECORD}, so the settings of its run are unknown; "
                         "run the report again")
    try:
        record = json.loads(record_file.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"{record_file} is damaged ({error}); run the report again") from error
    parameters = record.get("parameters") if isinstance(record, dict) else None
    if not isinstance(parameters, dict):
        raise ValueError(f"{record_file} does not record the run's settings (no parameters); "
                         "run the report again")
    return parameters


def seal(project_root: Path = CODE_DIR, *, config: str = "config/reports.toml",
         report_id: str = "novi-analysis", output_dir: Path | None = None, input_dir: Path | None = None,
         skip_git: bool = False, produced: dict[str, str] | None = None) -> Path:
    """Write ``manifest.json`` into the report's output folder and return that folder.

    ``input_dir`` is the directory the run read its inputs from (default: the report's
    ``input_root``); the manifest hashes the files the input patterns match there.

    ``produced`` is what a run published into the folder (see `run_manifest.publish_files`),
    when the caller knows it. The manifest then lists exactly those files, and the status is
    ``mixed`` if the folder holds others. Without it the manifest lists every file present
    and calls the folder complete.
    """
    root = project_root.resolve()
    adapter = SnapshotAdapter(root, config, report_id)
    report = adapter.reports[0]
    destination = output_folder(adapter, output_dir)
    if not destination.is_dir():
        raise FileNotFoundError(f"Nothing to seal: {destination} does not exist")
    parameters = recorded_parameters(destination)
    data_dir = input_dir.resolve() if input_dir else adapter.data_dir
    input_files = adapter.inputs_in(data_dir)  # the same matching the snapshot capture uses
    git = git_state(root, skip=skip_git)
    warn_if_unclean(git, "run")
    lock = root / "poetry.lock"
    locked = require_locked_environment(root)
    extras = ([] if produced is None else
              [name for name in unlisted_files(destination, produced) if Path(name).name not in IGNORED])
    manifest = {
        "schema_version": 3, "kind": "run",
        "run_id": new_run_id(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": MIXED if extras else COMPLETE, "report_id": report.id, "report_config": config,
        "parameters": parameters,  # the settings that decide what the run produces
        "inputs": {path.relative_to(data_dir).as_posix(): file_digest(path) for path in input_files},
        "git": git,
        # Inputs under a directory marked .unredacted; publishing refuses a capture that has any.
        "unredacted_inputs": unredacted_inputs(input_files, relative_to=data_dir),
        "lock_sha256": file_digest(lock) if lock.is_file() else None,
        "environment_matches_lock": locked,
        "python": sys.version,
        "packages": {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()},
        "artifacts": produced_files(destination) if produced is None else dict(produced),
    }
    if extras:
        manifest["mixed_reason"] = f"files this run did not produce: {', '.join(extras)}"
    if found := absolute_paths(manifest):
        raise ValueError("The manifest would record absolute paths: " + ", ".join(found))
    write_manifest(destination, manifest)
    return destination


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", default="novi-analysis")
    parser.add_argument("--output-dir", type=Path, help="Folder to seal (default: the report's OUTPUT_DIR)")
    parser.add_argument("--input-dir", type=Path, help="Directory the run read its inputs from")
    parser.add_argument("--no-git", action="store_true", help="Do not record Git provenance")
    args = parser.parse_args(argv)
    print(f"Sealed {seal(report_id=args.report, output_dir=args.output_dir, input_dir=args.input_dir, skip_git=args.no_git)}")


if __name__ == "__main__":
    main()
