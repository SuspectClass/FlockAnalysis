"""Check or install this checkout's notebook Git filter and textconv settings."""

from __future__ import annotations

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path


CODE_DIR = Path(__file__).resolve().parents[1]
NOTEBOOK_NAME = "novi_flock_data_analysis.ipynb"
INSTALL_HINT = ".venv/bin/python scripts/notebook_git_setup.py --install"


def git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=root, text=True, capture_output=True, check=False
    )


def config_value(root: Path, key: str) -> str | None:
    result = git(root, "config", "--local", "--get", key)
    return result.stdout.strip() if result.returncode == 0 else None


def checkout_root() -> Path | None:
    result = git(CODE_DIR, "rev-parse", "--show-toplevel")
    if result.returncode != 0:
        return None
    root = Path(result.stdout.strip()).resolve()
    # Papermill's temporary mirror may be nested under the real checkout. Treat
    # it as a mirror, rather than inheriting its parent's Git configuration.
    return root if root == CODE_DIR.resolve() else None


def _command_works(command: str | None, sample: str, label: str) -> str | None:
    if not command:
        return f"Git is missing its {label} command."
    try:
        argv = shlex.split(command)
    except ValueError:
        return f"Git's {label} command is malformed."
    if not argv:
        return f"Git's {label} command is empty."
    executable = Path(argv[0])
    if not (executable.is_file() if executable.is_absolute() else shutil.which(argv[0])):
        return f"Git's {label} command points to a missing executable: {argv[0]}"
    if "-m" not in argv or "nbstripout" not in argv:
        return f"Git's {label} command does not invoke nbstripout."
    result = subprocess.run(argv, input=sample, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        return f"Git's {label} command failed its sample notebook check: {result.stderr.strip()}"
    try:
        cleaned = json.loads(result.stdout)
    except json.JSONDecodeError:
        return f"Git's {label} command did not return valid notebook JSON."
    cell = cleaned["cells"][0]
    if cell.get("execution_count") is not None or cell.get("outputs"):
        return f"Git's {label} command did not remove the sample output and execution count."
    if cell.get("id") != "filter-check":
        return f"Git's {label} command does not preserve cell IDs."
    return None


def check_setup() -> tuple[bool, str]:
    root = checkout_root()
    if root is None:
        # This is expected when Papermill executes a disposable project mirror.
        return True, ""

    problems: list[str] = []
    attrs = git(root, "check-attr", "filter", "diff", "--", NOTEBOOK_NAME)
    if attrs.returncode != 0:
        problems.append("Could not read Git attributes for the notebook.")
    else:
        values = {}
        for line in attrs.stdout.splitlines():
            _, attribute, value = line.rsplit(": ", 2)
            values[attribute] = value
        if values.get("filter") != "nbstripout":
            problems.append(".gitattributes does not assign filter=nbstripout to the notebook.")
        if values.get("diff") != "ipynb":
            problems.append(".gitattributes does not assign diff=ipynb to the notebook.")

    sample = json.dumps(
        {
            "cells": [
                {
                    "cell_type": "code",
                    "execution_count": 9,
                    "id": "filter-check",
                    "metadata": {},
                    "outputs": [{"name": "stdout", "output_type": "stream", "text": "check"}],
                    "source": "print('check')",
                }
            ],
            "metadata": {},
            "nbformat": 4,
            "nbformat_minor": 5,
        }
    )
    for key, label in (
        ("filter.nbstripout.clean", "clean filter"),
        ("diff.ipynb.textconv", "notebook diff cleaner"),
    ):
        problem = _command_works(config_value(root, key), sample, label)
        if problem:
            problems.append(problem)

    if config_value(root, "filter.nbstripout.smudge") != "cat":
        problems.append("Git is missing the nbstripout smudge=cat setting.")
    if config_value(root, "filter.nbstripout.required") != "true":
        problems.append("Git is missing filter.nbstripout.required=true.")

    if not problems:
        return True, ""
    message = [
        "### Notebook Git setup is incomplete",
        "",
        *[f"- {problem}" for problem in problems],
        "",
        "Set it up once from `code/` with:",
        "",
        "```bash",
        INSTALL_HINT,
        "```",
    ]
    return False, "\n".join(message)


def install_setup() -> int:
    result = subprocess.run(
        [sys.executable, "-m", "nbstripout", "--install", "--attributes", ".gitattributes"],
        cwd=CODE_DIR,
        check=False,
    )
    if result.returncode != 0:
        return result.returncode
    # Preserve stable notebook cell IDs while removing execution noise. Without
    # this, textconv assigns positional IDs and adding one cell changes every ID.
    for key, command in (
        (
            "filter.nbstripout.clean",
            f'"{sys.executable}" -m nbstripout --keep-id',
        ),
        (
            "diff.ipynb.textconv",
            f'"{sys.executable}" -m nbstripout --keep-id -t',
        ),
    ):
        subprocess.run(
            ["git", "config", "--local", "--replace-all", key, command],
            cwd=CODE_DIR,
            check=True,
        )
    ready, message = check_setup()
    if not ready:
        print(message)
        return 1
    print("Notebook Git clean filter and textconv are ready in this checkout.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Check settings without changing Git config")
    mode.add_argument("--install", action="store_true", help="Install the filter and textconv in local Git config")
    args = parser.parse_args()
    if args.install:
        return install_setup()
    ready, message = check_setup()
    if not ready:
        print(message)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
