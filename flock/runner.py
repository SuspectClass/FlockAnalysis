"""FlockData's runner: the library's (`civic_notebook_tools.runner`), with what a run of this project needs around it.

`execute`, `reproduce` and `build-and-publish` run a report through `ProjectRunner`; override its methods to change
how. A report's exports folder is its `output_dir` (`snapshot_adapter.Registry.output_directory`).
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys

from jupyter_client.kernelspec import KernelSpecManager

from civic_notebook_tools.project.registry import Report
from civic_notebook_tools.runner.runner import Runner
from civic_notebook_tools.snapshot.adapter import RegistrySnapshotAdapter

from .config import CODE_DIR
from .report_contract import validate_artifacts
from .snapshot_adapter import SnapshotAdapter

__all__ = ["CODE_DIR", "ProjectRunner"]


class ProjectRunner(Runner):
    adapter_class = SnapshotAdapter
    kernel: str | None = None  # an installed kernel to run in (--kernel-name)

    def named_kernel(self) -> str:
        """The installed kernel asked for, or "" for the one written for the run."""
        return self.kernel or os.environ.get("FLOCK_PAPERMILL_KERNEL") or ""

    def preflight(self, *, check_lock: bool = True) -> None:
        """Also: Pandoc is there, and a kernel named by the user is the project Python.

        The inputs are not checked here: the notebook says which files it reads (`InputFiles`) and fails clearly on
        a missing one."""
        super().preflight(check_lock=check_lock)
        if shutil.which("pandoc") is None:
            raise RuntimeError("Pandoc is required for report execution/export")
        # A run's own kernel is the project Python by construction. A kernel named here is an installed one.
        if named := self.named_kernel():
            argv = KernelSpecManager().get_kernel_spec(named).argv
            if Path(argv[0]).resolve() != Path(sys.executable).resolve() \
                    or Path(argv[0]).parent.resolve() != Path(sys.executable).parent.resolve():
                raise ValueError(f"Kernel {named!r} must use the project Python: {sys.executable}")

    def check_notebook(self, report: Report) -> None:
        """This project's notebooks leave their folders and path for the run to supply; there is nothing to check."""

    def kernel_name(self, adapter: RegistrySnapshotAdapter) -> str:
        return self.named_kernel() or super().kernel_name(adapter)

    def check_run(self, adapter: RegistrySnapshotAdapter, label: str, exports: Path) -> None:
        """The files the notebook declares must all be there before they replace the earlier ones."""
        validate_artifacts(exports, adapter.members[label][0].need_declaration(), sealed=True)
