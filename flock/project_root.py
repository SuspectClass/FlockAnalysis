"""Where a checkout's project root is: the folder `../data`, `../exports` and the snapshots are measured from.

That is the checkout itself, except in a Git worktree, which has its own code but uses the data and exports of
the checkout it was made from. A worktree is recognised from Git and needs nothing set; NOTEBOOK_PROJECT_ROOT
still overrides, and naming the checkout itself there turns the detection off. Standard library only, so the
settings module and the snapshot adapter can both use it.
"""
import os
import subprocess
from collections.abc import Mapping
from pathlib import Path

VARIABLE = 'NOTEBOOK_PROJECT_ROOT'


def git(code_dir: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(['git', *args], cwd=code_dir, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 and done.stdout.strip() else None


def main_checkout(code_dir: Path) -> Path | None:
    """The code folder of the main checkout when `code_dir` is a linked worktree of it, else None."""
    code_dir = code_dir.resolve()
    common, top = git(code_dir, 'rev-parse', '--git-common-dir'), git(code_dir, 'rev-parse', '--show-toplevel')
    if common is None or top is None:
        return None
    common_dir = (code_dir / common).resolve()
    if common_dir.name != '.git':  # a bare repository has no main checkout to use
        return None
    main = common_dir.parent / code_dir.relative_to(Path(top).resolve())
    return main if main != code_dir and (main / 'pyproject.toml').is_file() else None


def find(code_dir: Path, environ: Mapping[str, str] = os.environ) -> Path:
    """The project root for the checkout at `code_dir`."""
    named = environ.get(VARIABLE)
    if named:
        return Path(named).expanduser().resolve()
    return main_checkout(code_dir) or code_dir.resolve()
