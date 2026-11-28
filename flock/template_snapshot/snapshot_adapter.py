"""FlockData adapter for the vendored DataNotebookTemplate snapshot runner."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

from .snapshot_base import (
    EXPORTS_DIR,
    FORMAT_PROJECT_DIR,
    FORMAT_SAVED_DIR,
    SnapshotBase,
    parse_snapshot_settings,
)
from ..report_contract import REQUIRED_ARTIFACTS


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
    required_artifacts: tuple[str, ...] = REQUIRED_ARTIFACTS


class SnapshotAdapter(SnapshotBase):
    """Bind the shared runner to FlockData's report, inputs, and export contract."""

    def __init__(self, root: Path, config="config/reports.toml", report=None, mode=None):
        self.root = root.resolve()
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
    def code_dir(self):
        return self.root

    @property
    def base_dir(self):
        return self.root.parent

    @property
    def notebook_source(self):
        return self.root / self.reports[0].source

    @property
    def notebook_name(self):
        return Path(self.reports[0].source).with_suffix(".ipynb").name

    @property
    def notebook_sources(self):
        return tuple((self.root / report.source, Path(report.source).with_suffix(".ipynb").name)
                     for report in self.reports)

    @property
    def data_dir(self):
        return (self.root / self.reports[0].input_root).resolve()

    @property
    def baseline_root(self):
        return self.root / ".snapshots"

    @property
    def source_inputs(self):
        data = self.data_dir
        files = set()
        for report in self.reports:
            for pattern in report.inputs:
                matches = [path for path in data.glob(pattern) if path.is_file()]
                if not matches:
                    raise FileNotFoundError(f"Configured input pattern has no files: {pattern}")
                files.update(matches)
        return sorted(files)

    @property
    def run_modes(self):
        return {
            label: {
                "parameters": {name: value for name, value in params.items()
                               if name not in {"INPUT_DIR", "OUTPUT_DIR"}},
                "environment": environment,
            }
            for label, (_, params, environment) in self.members.items()
        }

    @property
    def required_exports(self):
        return tuple(dict.fromkeys(name for report in self.reports for name in report.required_artifacts))

    def required_exports_for_mode(self, label):
        return self.members[label][0].required_artifacts

    @property
    def diff_assets_dir(self):
        return Path(__file__).parent / "assets"

    @property
    def self_test_report(self):
        label = next(iter(self.members))
        report = self.members[label][0]
        return Path(label) / "exports" / f"{report.slug}.md"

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
                "MPLBACKEND": "module://matplotlib_inline.backend_inline"}

    def notebooks_for_mode(self, label):
        report = self.members[label][0]
        return ((self.root / report.source, Path(report.source).with_suffix(".ipynb").name),)

    def notebook_parameters(self, label, notebook_path, mirror):
        report = self.members[label][0]
        params = self.run_modes[label]["parameters"]
        return {**params, "INPUT_DIR": str((self.root / report.input_root).resolve()),
                "OUTPUT_DIR": str(self.exports_directory(mirror)),
                "TEMPLATE_NOTEBOOK_PATH": str(notebook_path)}

    def execution_options(self, mirror):
        return {"execution_timeout": 300, "start_timeout": 60, "progress_bar": False}

    def execution_environment(self, mirror):
        return {
            **super().execution_environment(mirror),
            "FLOCK_MISUSE_NOTEBOOK_FILE": str(mirror / "scratch-inputs" / "misuse_notebook_input.csv"),
        }

    def make_mirror(self, root):
        return super().make_mirror(root)

    def project_dir(self, mirror):
        return self.root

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
        return {
            str(Path(EXPORTS_DIR) / Path(target))
            for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", report.read_text(encoding="utf-8"))
            if Path(target).parent.name == "Novi_Flock_Analysis_files" and Path(target).suffix.lower() == ".png"
        }

    def ignore_png_copy(self, relative, linked_images):
        path = Path(relative)
        report_media = Path(EXPORTS_DIR) / "Novi_Flock_Analysis_files"
        return path.suffix.lower() == ".png" and (
            (path.parent == report_media and relative not in linked_images)
            or (path.parent == Path(EXPORTS_DIR) and str(report_media / path.name) in linked_images)
        )

    def verification_summary(self, parameters):
        return {"include_commentary": parameters["INCLUDE_COMMENTARY"]}

    def ignored_tsv_columns(self, path):
        if path.name == "source_manifest.tsv":
            return {"bytes", "sha256"}
        return set()

    def verify(self, destination):
        data = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
        if data.get("snapshot_format") not in {FORMAT_PROJECT_DIR, FORMAT_SAVED_DIR}:
            raise ValueError("Not a snapshot produced by the template runner")
        return super().verify(destination)

    def validate_cleanup(self, capture):
        self.verify(capture)

    def self_test(self, baseline):
        """Verify that a deliberately changed report is detected by comparison."""
        with tempfile.TemporaryDirectory(prefix="notebook-baseline-self-test-") as temp:
            mutated = Path(temp) / "mutated"
            shutil.copytree(baseline, mutated)
            report = mutated / self.self_test_report
            report.write_bytes(report.read_bytes() + b"\nIntentional comparator self-test mutation.\n")

            # Verification checks captured file hashes, so refresh the one changed
            # artifact hash to test comparison behavior rather than corruption checks.
            manifest_path = mutated / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            run = report.parent.parent
            label = run.relative_to(mutated).as_posix()
            relative = report.relative_to(run).as_posix()
            manifest["runs"][label]["artifact_sha256"][relative] = self.sha256(report)
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

            result = self.compare(baseline, mutated)
            expected = f"{self.self_test_report.as_posix()}: differs"
            if expected not in result["differences"]:
                raise RuntimeError(f"Comparator failed to detect intentional mutation: {result}")
            return {"self_test_passed": True, "detected_difference": expected}

    @contextmanager
    def operation(self):
        self.baseline_root.mkdir(parents=True, exist_ok=True)
        lock = self.baseline_root / ".operation-lock"
        try:
            lock.mkdir()
        except FileExistsError:
            raise RuntimeError("Snapshot operation already active; inspect stale locks manually") from None
        try:
            yield
        finally:
            lock.rmdir()
