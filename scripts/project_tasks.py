"""Small portable helpers for tasks that need conditional execution."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]


def materialize() -> None:
    """Create the interactive notebook only when absent; preserve existing edits."""
    notebook = CODE_DIR / "novi_flock_data_analysis.ipynb"
    if not notebook.exists():
        subprocess.run(
            [sys.executable, "-m", "jupytext", "--to", "ipynb", "--output",
             str(notebook), str(CODE_DIR / "novi_flock_data_analysis.py")],
            cwd=CODE_DIR, check=True,
        )


def versions() -> None:
    for command in (
        ["poetry", "--version"],
        [sys.executable, "--version"],
        [sys.executable, "-m", "jupyter", "--version"],
        [sys.executable, "-m", "jupytext", "--version"],
    ):
        subprocess.run(command, cwd=CODE_DIR, check=True)
    if pandoc := shutil.which("pandoc"):
        result = subprocess.run([pandoc, "--version"], text=True, capture_output=True, check=True)
        print(result.stdout.splitlines()[0])
    else:
        print("Pandoc: not installed (required for DOCX export)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("materialize", "versions"))
    args = parser.parse_args()
    {"materialize": materialize, "versions": versions}[args.task]()


if __name__ == "__main__":
    main()
