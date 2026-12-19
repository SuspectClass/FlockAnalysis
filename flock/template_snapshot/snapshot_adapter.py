"""FlockData adapter for the vendored DataNotebookTemplate snapshot runner."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

from .snapshot_base import (
    EXPORTS_DIR,
    SnapshotBase,
    check_report_ids,
    parse_snapshot_settings,
)
from ..git_provenance import git_state as read_git_state, warn_if_unclean
from ..project_root import find as find_project_root
from ..report_contract import SEALED_ARTIFACTS
from ..seal import seal_exports


@dataclass(frozen=True)
class Report:
    id: str
    source: str
    slug: str
    title: str
    input_root: str
    inputs: tuple[str, ...]
    parameters: dict
    modes: dict
    required_artifacts: tuple[str, ...] = SEALED_ARTIFACTS  # a capture's exports are sealed by their run


DEFAULT_CELL_TIMEOUT = 60  # seconds a notebook cell may run; the slowest cell of a full run takes about 6


class SnapshotAdapter(SnapshotBase):
    """Bind the shared runner to FlockData's report, inputs, and export contract."""

    def __init__(self, root: Path, config="config/reports.toml", report=None, mode=None):
        self.root = root.resolve()
        # Where relative report paths (input_root = "../data") are measured from; the
        # checkout itself, unless this is a worktree of another (found from Git, or named by
        # NOTEBOOK_PROJECT_ROOT). The snapshots are kept there too, so a worktree compares
        # against the accepted snapshot.
        self.anchor = find_project_root(self.root)
        self.config = str(config)
        self.config_path = (self.root / self.config).resolve()
        if not self.config_path.is_relative_to(self.root):
            raise ValueError("Report config must be inside the project root")
        with self.config_path.open("rb") as stream:
            data = tomllib.load(stream)
        (self.comparison_policy, self.cleanup_enabled,
         self.cleanup_keep) = parse_snapshot_settings(data.get("snapshot", {}))

        reports = [Report(
            id=entry["id"], source=entry["source"], slug=entry["slug"], title=entry["title"],
            input_root=entry["input_root"], inputs=tuple(entry.get("inputs", ())),
            parameters=entry.get("parameters", {}),
            modes=entry.get("modes", {}),
        ) for entry in data.get("reports", [])]
        if not reports:
            raise ValueError("Configure at least one report")
        check_report_ids(entry.id for entry in reports)
        if report is not None:
            reports = [entry for entry in reports if entry.id == report]
            if not reports:
                raise ValueError(f"Unknown report: {report}")
        if mode is not None and report is None:
            raise ValueError("--mode requires --report")
        self.reports = reports
        self.selected_report, self.selected_mode = report, mode
        self.members = {}
        for entry in reports:
            modes = entry.modes or {"default": {}}
            if mode is not None:
                if mode not in modes:
                    raise ValueError(f"Unknown mode {mode!r} for {entry.id}")
                modes = {mode: modes[mode]}
            for label, overrides in modes.items():
                if set(overrides.get("parameters", {})) - set(entry.parameters):
                    raise ValueError(f"Mode {label!r} overrides undeclared parameters")
                effective = {**entry.parameters, **overrides.get("parameters", {})}
                self.members[f"{entry.id}/{label}"] = (entry, effective, overrides.get("environment", {}))

    @property
    def base_dir(self):
        return self.anchor.parent

    input_override: Path | None = None  # a parallel input tree, set by configure_input_dir
    execution_timeout = DEFAULT_CELL_TIMEOUT  # seconds allowed for each notebook cell
    log_output = True  # show the notebook's own output as it runs (a snapshot does; a single run does not)

    def configure_input_dir(self, path):
        """Read the inputs from `path` instead of the report's input_root."""
        self.input_override = Path(path).expanduser().resolve()

    @property
    def data_dir(self):
        return self.input_override or (self.anchor / self.reports[0].input_root).resolve()

    @property
    def baseline_root(self):
        return self.anchor / ".snapshots"

    @property
    def source_inputs(self):
        return self.inputs_in(self.data_dir)

    def inputs_in(self, data):
        """The files the reports' input patterns match under `data` (the directory a run reads)."""
        files = set()
        for report in self.reports:
            for pattern in report.inputs:
                matches = [path for path in data.glob(pattern) if path.is_file()]
                if not matches:
                    raise FileNotFoundError(f"Configured input pattern has no files: {pattern}")
                files.update(matches)
        return sorted(files)

    @property
    def diff_assets_dir(self):
        return Path(__file__).parent / "assets"

    @property
    def kernel_env_var(self):
        return "FLOCK_PAPERMILL_KERNEL"

    @property
    def default_kernel_name(self):
        return "flockdata"

    @property
    def kernel_module(self):
        return "flock.kernel"

    @property
    def kernel_environment(self):
        return {**super().kernel_environment,
                "MPLBACKEND": "module://matplotlib_inline.backend_inline",
                # Say so explicitly instead of relying on the kernel inheriting our environment.
                **({"NOTEBOOK_PROJECT_ROOT": str(self.anchor)} if self.anchor != self.root else {})}

    def notebook_name_for(self, report):
        return Path(report.source).with_suffix(".ipynb").name

    _run_git = None  # the Git state a single run started from (see git_at_start)

    def git_at_start(self):
        """The Git state the run started from, read once and reused (a seal must not re-read it).

        A capture reads it when it begins (begin_capture, which also warns about an unclean tree).
        A single run reads it the first time it is asked, at its start, and warns once there.
        """
        started = getattr(self, "_started", None)
        if started and "git" in started:
            return started["git"]
        if self._run_git is None:
            self._run_git = read_git_state(self.root, skip=self.skip_git)
            warn_if_unclean(self._run_git, "run")
        return self._run_git

    def _artifact_value(self, path):
        """Compare each run's sealed manifest by what was asked of the run, not what it ran on.

        The kind of run, its status and its settings are compared. Everything else in it is
        provenance (code commit, inputs, lockfile, python, pandoc, time), which a
        snapshot already reports separately under `provenance` without making the outputs
        unequal, and the hashes of the files are not needed because the files are compared.
        """
        if path.name == "manifest.json":
            value = json.loads(path.read_text(encoding="utf-8"))
            return {key: value.get(key) for key in
                    ("schema_version", "kind", "status", "report_id", "report_config", "parameters")}
        return super()._artifact_value(path)

    def finalize_exports(self, label, exports):
        # Every run of a mode ends with its exports sealed: a manifest of what is in them and
        # what made them. A capture's per-mode folder is then a sealed run folder too.
        seal_exports(self, label, exports)

    def override_parameter(self, name, value):
        """Give a declared report parameter another value for every mode of this run (the guide's link is one)."""
        for entry, effective, _ in self.members.values():
            if name not in entry.parameters:
                raise ValueError(f"{name!r} is not a declared parameter of {entry.id}")
            effective[name] = value

    def mode_parameters(self, label):
        params = self.members[label][1]
        return {name: value for name, value in params.items()
                if name not in {"INPUT_DIR", "OUTPUT_DIR"}}

    def mode_environment(self, label):
        return self.members[label][2]

    def notebook_parameters(self, label, notebook_path, mirror):
        report = self.members[label][0]
        params = self.run_modes[label]["parameters"]
        return {**params, "INPUT_DIR": str(self.input_override or (self.anchor / report.input_root).resolve()),
                "OUTPUT_DIR": str(self.exports_directory(mirror)),
                "TEMPLATE_NOTEBOOK_PATH": str(notebook_path)}

    def execution_options(self, mirror):
        return {"execution_timeout": self.execution_timeout, "start_timeout": 60, "progress_bar": False,
                "log_output": self.log_output}

    def exports_directory(self, mirror):
        return mirror / "exports" / "novi-analysis"

    def export_report(self, executed, mirror):
        env = {
            **os.environ,
            "PYTHONPATH": str(self.root) + (
                os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""
            ),
        }
        subprocess.run(
            [sys.executable, str(self.root / "scripts" / "export_report.py"),
             "--notebook", str(executed), "--output-dir", str(self.exports_directory(mirror))],
            cwd=self.root, env=env, check=True,
        )

    def linked_report_images(self, run):
        report = next((run / EXPORTS_DIR / f"{entry.slug}.md"
                       for entry in self.reports if (run / EXPORTS_DIR / f"{entry.slug}.md").is_file()), None)
        if report is None:
            return set()
        import re
        media_dirs = {f"{entry.slug}_files" for entry in self.reports}
        return {
            str(Path(EXPORTS_DIR) / Path(target))
            for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", report.read_text(encoding="utf-8"))
            if Path(target).parent.name in media_dirs and Path(target).suffix.lower() == ".png"
        }

    def ignore_png_copy(self, relative, linked_images):
        path = Path(relative)
        report_media = {Path(EXPORTS_DIR) / f"{entry.slug}_files" for entry in self.reports}
        return path.suffix.lower() == ".png" and (
            any(path.parent == media and relative not in linked_images for media in report_media)
            or (path.parent == Path(EXPORTS_DIR)
                and any(str(media / path.name) in linked_images for media in report_media))
        )

    def verification_summary(self, parameters):
        return {"include_commentary": parameters["INCLUDE_COMMENTARY"]}

    def ignored_tsv_columns(self, path):
        if path.name == "source_manifest.tsv":
            return {"bytes", "sha256"}
        return set()
