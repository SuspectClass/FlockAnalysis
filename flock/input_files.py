"""The input files a notebook reads, recorded for the run's manifest.

Read each input through ``InputFiles``: it finds the files under the input root, fails with a clear
message when one is missing, and (in an automated run) records each file's hash in the exports'
``manifest.json`` as a partial manifest, status ``unsealed``, holding only ``inputs``. After the run
the seal reads that, takes nothing else from it, and writes the real manifest over it. Only the
notebook knows which files it read, so it is the one source of that fact; a file it reads without
going through here is not recorded.

In an interactive session pass no ``output_root``: files are found and checked, nothing is written.

Copied from the template's ``input_files.py`` (DataNotebookTemplate at 6723913) with one change:
``expand_inputs``, which the template keeps in its ``config.py``, is here.
"""
from pathlib import Path

from .run_manifest import UNSEALED, file_digest, read_manifest, write_manifest


def expand_inputs(directory: Path, patterns: list[str]) -> list[Path]:
    """The input files named by exact names or glob patterns (``*``, ``?``, ``**``) under `directory`.

    Every entry must match at least one file; directories are not inputs. Sorted, no duplicates.
    """
    files: set[Path] = set()
    missing = []
    for pattern in patterns:
        matches = [path for path in directory.glob(pattern) if path.is_file()]
        if not matches:
            missing.append(pattern)
        files.update(matches)
    if missing:
        label = "Required input is missing" if len(missing) == 1 else "Required inputs are missing"
        if not directory.is_dir():
            found = "the directory does not exist"
        else:
            names = sorted(path.name for path in directory.iterdir())
            found = ("it holds " + ", ".join(names[:12]) + (" ..." if len(names) > 12 else "")) if names else "it is empty"
        raise FileNotFoundError(f"{label}: {', '.join(missing)} under {directory} ({found})")
    return sorted(files)


class InputFiles:
    def __init__(self, input_root, output_root=None):
        self.input_root = Path(input_root)
        self.output_root = None if output_root is None else Path(output_root)

    def files(self, *patterns: str) -> list[Path]:
        """The files matching exact names or glob patterns under the input root, sorted.

        Every pattern must match at least one file. The files are hashed as they are found, just
        before you read them.
        """
        found = expand_inputs(self.input_root, list(patterns))
        if self.output_root is not None:
            self._record(self.output_root, found)
        return found

    def file(self, name: str) -> Path:
        """The one file ``name`` (it must match exactly one)."""
        found = self.files(name)
        if len(found) != 1:
            raise ValueError(f"{name!r} matches {len(found)} files; use files() for a pattern")
        return found[0]

    def _record(self, output_root: Path, found: list[Path]) -> None:
        manifest = read_manifest(output_root) if output_root.is_dir() else None
        if manifest is None:
            manifest = {"status": UNSEALED, "inputs": {}}
        elif manifest.get("status") != UNSEALED:
            raise ValueError(f"{output_root} already holds a sealed manifest; a run writes into an empty folder")
        for path in found:
            manifest["inputs"][path.relative_to(self.input_root).as_posix()] = file_digest(path)
        output_root.mkdir(parents=True, exist_ok=True)
        write_manifest(output_root, manifest)
