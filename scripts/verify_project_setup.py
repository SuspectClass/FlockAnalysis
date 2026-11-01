"""Verify editable package installation and the project-local notebook kernel."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


CODE_DIR = Path(__file__).resolve().parents[1]
VENV = CODE_DIR / ".venv"
KERNEL = VENV / "share" / "jupyter" / "kernels" / "flockdata" / "kernel.json"


def main() -> int:
    if not KERNEL.is_file():
        raise SystemExit(f"Project-local Jupyter kernel is missing: {KERNEL}")
    kernel = json.loads(KERNEL.read_text(encoding="utf-8"))
    kernel_python = Path(kernel["argv"][0]).resolve()
    venv_python = VENV / "bin" / "python"
    expected_python = venv_python.resolve()
    if kernel_python != expected_python:
        raise SystemExit(f"Kernel uses {kernel_python}; expected {expected_python}")

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [str(venv_python), "-c", "import flock; print(flock.__file__)"],
        cwd=tempfile.gettempdir(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise SystemExit(f"Import from outside the repository failed:\n{result.stderr.strip()}")
    imported = Path(result.stdout.strip()).resolve()
    expected_package = (CODE_DIR / "flock").resolve()
    if imported.parent != expected_package:
        raise SystemExit(f"Imported flock from {imported}; expected editable source in {expected_package}")

    print(f"Editable flock import: {imported}")
    print(f"Jupyter kernel: {KERNEL} -> {kernel_python}")
    print(f"Python: {sys.version.split()[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
