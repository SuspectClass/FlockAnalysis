"""Where a checkout's project root is: the folder `../data`, `../exports` and the snapshots are measured from.

That is the checkout itself, except in a Git worktree, which has its own code but uses the data and exports of
the checkout it was made from. A worktree is recognised from its `.git` file (a linked worktree has a file where
a checkout has a folder) and needs nothing set; NOTEBOOK_PROJECT_ROOT still overrides, and naming the checkout
itself there turns the detection off. Standard library only, and Git itself is not run, so the settings module
and the snapshot adapter can both use it.
"""
import os
from collections.abc import Mapping
from pathlib import Path

VARIABLE = 'NOTEBOOK_PROJECT_ROOT'


class WorktreeError(RuntimeError):
    """A Git worktree whose main checkout cannot be found."""

    def __init__(self, problem: str):
        super().__init__(f'{problem}; set {VARIABLE} to the main checkout\'s code folder to say where it is')


def worktree_root(path: Path) -> tuple[Path, Path] | None:
    """The folder holding `path`'s linked-worktree marker (a `.git` file) and the main repository's `.git`, or None
    when `path` is not inside a linked worktree (no `.git`, or a `.git` folder: a normal checkout)."""
    start = path.resolve()
    folder = next(parent for parent in (start, *start.parents) if parent.is_dir())
    for candidate in (folder, *folder.parents):
        marker = candidate / '.git'
        if marker.is_dir():
            return None
        if marker.is_file():
            return candidate, repository_of(marker)
    return None


def repository_of(marker: Path) -> Path:
    """The main repository's `.git` folder named by a linked worktree's `.git` file."""
    first = marker.read_text(encoding='utf-8', errors='replace').split('\n', 1)[0]
    if not first.startswith('gitdir:'):
        raise WorktreeError(f'{marker} is not a worktree\'s .git file (it does not start with "gitdir:")')
    gitdir = (marker.parent / first.removeprefix('gitdir:').strip()).resolve()
    common = gitdir / 'commondir'
    if not common.is_file():
        raise WorktreeError(f'{marker} points at {gitdir}, which is not a worktree of a repository')
    repository = (gitdir / common.read_text(encoding='utf-8').strip()).resolve()
    if repository.name != '.git':
        raise WorktreeError(f'the repository {repository} has no main checkout (it is bare)')
    return repository


def counterpart(path: Path) -> Path | None:
    """The same path in the main checkout, when `path` is inside a linked worktree of it, else None."""
    found = worktree_root(path)
    if found is None:
        return None
    top, repository = found
    main = repository.parent / path.resolve().relative_to(top)
    return main if main != path.resolve() else None


def main_checkout(code_dir: Path) -> Path | None:
    """The code folder of the main checkout when `code_dir` is a linked worktree of it, else None."""
    main = counterpart(code_dir)
    if main is not None and not (main / 'pyproject.toml').is_file():
        raise WorktreeError(f'the main checkout has no project at {main}')
    return main


def shared_file(path: Path) -> Path:
    """`path`, or, in a worktree that has no such file (an untracked one such as `config/reports.local.toml`
    is not copied into a new worktree), the main checkout's. A file the worktree has wins."""
    if path.exists():
        return path
    other = counterpart(path)
    return other if other is not None and other.exists() else path


def find(code_dir: Path, environ: Mapping[str, str] = os.environ) -> Path:
    """The project root for the checkout at `code_dir`."""
    named = environ.get(VARIABLE)
    if named:
        return Path(named).expanduser().resolve()
    return main_checkout(code_dir) or code_dir.resolve()
