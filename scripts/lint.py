"""Check tracked Python sources without modifying local owner scripts."""
import subprocess
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    files = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "*.py"], cwd=root
    ).decode().split("\0")
    return subprocess.call(
        [sys.executable, "-m", "ruff", "check", *sys.argv[1:],
         *(name for name in files if name), "scripts/lint.py"], cwd=root
    )


if __name__ == "__main__":
    raise SystemExit(main())
