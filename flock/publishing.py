"""What the library's publishing commands (`publications`, `data`) need to know about FlockData.

A report here names its exports folder itself (`output_dir`, not always the report id), and in a Git worktree the
data and exports are the main checkout's while the config and notebooks are the worktree's.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib
from typing import TYPE_CHECKING, Self

from civic_notebook_tools import gdrive
from civic_notebook_tools.project.registry import Report, ReportRegistry, report_entries
from civic_notebook_tools.runner.publishing import RunnerPublishingProject

from .project_root import find
from .storage.bootstrap import REPOSITORY

if TYPE_CHECKING:  # only for the annotation
    from civic_notebook_tools.runner.runner import Runner


@dataclass(frozen=True)
class PublishedReport(Report):
    """What publishing reads of a report. The notebook is not read, unlike `snapshot_adapter.Report`."""

    output_dir: str = ""
    input_sources: str | None = None  # the table of where each input came from, if the report names one


class Publishing(RunnerPublishingProject):
    repository = REPOSITORY
    generator = "flock.storage/1"  # recorded in each publication.json

    def at(self, root: Path, config: str | Path = "config/reports.toml") -> Self:
        bound = super().at(root, config)
        bound.data_root = find(bound.code_root)
        return bound

    def reports(self) -> list[Report]:
        with self.config_path.open("rb") as stream:
            data = tomllib.load(stream)
        return [PublishedReport(id=entry["id"], source=entry["source"], title="", input_root=entry["input_root"],
                                output_dir=entry["output_dir"], input_sources=entry.get("input_sources"))
                for entry in (report_entries(data) if "reports" in data else [])]

    def data_directory(self, report: Report) -> Path:
        return (self.data_root / report.input_root).resolve()

    def output_folder(self, report: Report, output_root: Path | None = None) -> Path:
        assert isinstance(report, PublishedReport)  # what `reports` returns
        if output_root is not None:  # measured as the runner measures it
            return ReportRegistry(self.code_root, self.config).output_directory(report, output_root)
        return self.data_root / report.output_dir

    def runner(self) -> Runner:
        from . import runner  # imported here: a notebook imports this module, and needs no runner

        if (self.code_root, self.config) != (runner.CODE_DIR, "config/reports.toml"):
            raise ValueError(f"FlockData runs only config/reports.toml of the checkout it is installed from "
                             f"({runner.CODE_DIR}), not {self.config} of {self.code_root}")
        return runner.ProjectRunner(self.code_root, self.config)


PUBLISHING = Publishing()
gdrive.enable(PUBLISHING)  # Google Drive locations; the setup help links to this repository
