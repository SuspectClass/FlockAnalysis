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
import xml.etree.ElementTree as ET
import zipfile

from .baseline_runner import BaselineRunner
from ..report_contract import REQUIRED_ARTIFACTS


SAVED_DIR = "saved"


def describe_input_changes(before, after):
    """One line per input whose recorded hash differs between two captures."""
    before, after = before or {}, after or {}
    return [f"{name} ({'added' if name not in before else 'removed' if name not in after else 'changed'})"
            for name in sorted(set(before) | set(after)) if before.get(name) != after.get(name)]


@dataclass(frozen=True)
class Report:
    id: str
    source: str
    slug: str
    title: str
    input_root: str
    parameters: dict
    modes: dict
    required_artifacts: tuple[str, ...] = REQUIRED_ARTIFACTS


class SnapshotAdapter(BaselineRunner):
    """Bind the shared runner to FlockData's report, inputs, and export contract."""

    def __init__(self, root: Path, config="config/reports.toml", report=None, mode=None):
        self.root = root.resolve()
        self.config = str(config)
        self.config_path = (self.root / self.config).resolve()
        if not self.config_path.is_relative_to(self.root):
            raise ValueError("Report config must be inside the project root")
        with self.config_path.open("rb") as stream:
            data = tomllib.load(stream)
        snapshot_config = dict(data.get("snapshot", {}))
        retention = snapshot_config.pop("cleanup", {})
        if (set(retention) - {"enabled", "keep_newest"}
                or not isinstance(retention.get("enabled", False), bool)
                or not isinstance(retention.get("keep_newest", 5), int)
                or isinstance(retention.get("keep_newest", 5), bool)
                or retention.get("keep_newest", 5) < 0):
            raise ValueError("[snapshot.cleanup] accepts enabled = true|false and keep_newest = <non-negative integer>")
        self.cleanup_enabled = retention.get("enabled", False)
        self.cleanup_keep = retention.get("keep_newest", 5)
        self.comparison_policy = {"png": "pixels", "tsv": "ordered", **snapshot_config}
        if (set(self.comparison_policy) != {"png", "tsv"}
                or self.comparison_policy["png"] not in {"pixels", "bytes"}
                or self.comparison_policy["tsv"] not in {"ordered", "unordered", "bytes"}):
            raise ValueError("Snapshot policy requires png=pixels|bytes and tsv=ordered|unordered|bytes")

        reports = [Report(
            id=entry["id"], source=entry["source"], slug=entry["slug"], title=entry["title"],
            input_root=entry["input_root"], parameters=entry.get("parameters", {}),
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
        return [
            *(path for path in sorted((data / "novi").rglob("*")) if path.is_file()),
            data / "supplemental_agency_data.csv",
            data / "ij_alpr_abuse_all_2026_10_27.csv",
            data / "derived" / "misuse_notebook_input.csv",
        ]

    @property
    def copy_ignore(self):
        return shutil.ignore_patterns(
            ".git", ".venv", "__pycache__", ".pytest_cache", "tmp", ".snapshots",
            ".notebook-baselines", "*.pyc", "novi_flock_data_analysis.ipynb",
        )

    @property
    def run_modes(self):
        return {
            label: {
                "parameters": {name: value for name, value in params.items() if name != "INPUT_DIR"},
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
        return Path(label) / "exports" / "Novi_Flock_Analysis.md"

    @property
    def kernel_env_var(self):
        return "FLOCK_PAPERMILL_KERNEL"

    @property
    def default_kernel_name(self):
        return "flockdata"

    def notebooks_for_mode(self, label):
        report = self.members[label][0]
        return ((self.root / report.source, Path(report.source).with_suffix(".ipynb").name),)

    def notebook_parameters(self, label, notebook_path, mirror):
        report = self.members[label][0]
        params = self.run_modes[label]["parameters"]
        return {**params, "INPUT_DIR": str((self.root / report.input_root).resolve()),
                "TEMPLATE_NOTEBOOK_PATH": str(notebook_path)}

    def execution_options(self, mirror):
        return {"execution_timeout": 300, "start_timeout": 60, "progress_bar": False}

    def execution_environment(self, mirror):
        code = str(mirror / "code")
        return {
            "JUPYTER_RUNTIME_DIR": str(mirror / "jupyter-runtime"),
            "IPYTHONDIR": str(mirror / "ipython"),
            "MPLCONFIGDIR": str(mirror / "matplotlib"),
            "MPLBACKEND": "module://matplotlib_inline.backend_inline",
            "PYTHONPATH": code + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""),
        }

    def make_mirror(self, root):
        mirror = root / "project"
        code_copy = mirror / "code"
        shutil.copytree(self.code_dir, code_copy, ignore=self.copy_ignore)
        current = self._source_and_input_hashes()
        if not hasattr(self, "_capture_hashes"):
            self._capture_hashes = current
        elif current != self._capture_hashes:
            raise RuntimeError("Source or input files changed between snapshot modes")
        self.exports_directory(mirror).mkdir(parents=True)
        return mirror

    def exports_directory(self, mirror):
        return mirror / "exports" / "novi-analysis"

    def export_report(self, executed, mirror):
        env = {
            **os.environ,
            "PYTHONPATH": str(mirror / "code") + (
                os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""
            ),
        }
        subprocess.run(
            [sys.executable, str(mirror / "code" / "scripts" / "export_report.py"),
             "--notebook", str(executed), "--output-dir", str(self.exports_directory(mirror))],
            cwd=mirror / "code", env=env, check=True,
        )

    def linked_report_images(self, run):
        report = run / "exports" / "Novi_Flock_Analysis.md"
        if not report.is_file():
            return set()
        import re
        return {
            str(Path("exports") / Path(target))
            for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", report.read_text(encoding="utf-8"))
            if Path(target).parent.name == "Novi_Flock_Analysis_files" and Path(target).suffix.lower() == ".png"
        }

    def ignore_png_copy(self, relative, linked_images):
        path = Path(relative)
        report_media = Path("exports") / "Novi_Flock_Analysis_files"
        return path.suffix.lower() == ".png" and (
            (path.parent == report_media and relative not in linked_images)
            or (path.parent == Path("exports") and str(report_media / path.name) in linked_images)
        )

    def verification_summary(self, parameters):
        return {"include_commentary": parameters["INCLUDE_COMMENTARY"]}

    def ignored_tsv_columns(self, path):
        if path.name == "source_manifest.tsv":
            return {"bytes", "sha256"}
        return set()

    def _artifact_value(self, path):
        if path.suffix.lower() in {".png", ".tsv"} and self.comparison_policy[path.suffix.lower()[1:]] == "bytes":
            return path.read_bytes()
        if path.suffix.lower() == ".docx":
            with zipfile.ZipFile(path) as archive:
                return {name: self._normalized_member(name, archive.read(name))
                        for name in sorted(set(archive.namelist()))}
        return super()._artifact_value(path)

    def _normalized_member(self, name, data):
        from .baseline_runner import _normalized_member
        return _normalized_member(name, data, self.ignored_zip_xml_fields)

    def _source_files(self):
        ignored = {".git", ".venv", "__pycache__", ".pytest_cache", "tmp",
                   ".snapshots", ".notebook-baselines", ".mypy_cache", ".ruff_cache"}
        return [path for path in self.root.rglob("*") if path.is_file()
                and not any(part in ignored for part in path.relative_to(self.root).parts)
                and path.suffix not in {".ipynb", ".pyc"}]

    def _source_and_input_hashes(self):
        return {
            "code_hashes": {path.relative_to(self.root).as_posix(): self.sha256(path)
                            for path in self._source_files()},
            "inputs": {str(path.relative_to(self.base_dir)): self.sha256(path)
                       for path in self.source_inputs},
        }

    def saved_file_names(self, root):
        lockfile = ["poetry.lock"] if (root / "poetry.lock").is_file() else []
        return [self.config, *lockfile]

    def check_stable_and_save_config(self, mirror, snapshot):
        """Keep config/lockfile and fail if source or inputs changed during execution."""
        for name in self.saved_file_names(mirror / "code"):
            saved, used = snapshot / SAVED_DIR / name, mirror / "code" / name
            if saved.exists():
                if self.sha256(saved) != self.sha256(used):
                    raise RuntimeError(f"{name} changed between snapshot modes")
            else:
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(used, saved)
        if self._source_and_input_hashes() != self._capture_hashes:
            raise RuntimeError("Source or input files changed during snapshot execution")

    def capture_metadata(self):
        source_and_inputs = self._source_and_input_hashes()
        return {
            "snapshot_format": "copied-runner-2",
            "config": self.config,
            "comparison_policy": self.comparison_policy,
            "input_root_relative": self.data_dir.relative_to(self.base_dir).as_posix(),
            "selection": {"report": self.selected_report, "mode": self.selected_mode},
            "saved_files": {name: self.sha256(self.root / name) for name in self.saved_file_names(self.root)},
            **source_and_inputs,
        }

    def verify(self, destination):
        data = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
        if data.get("snapshot_format") != "copied-runner-2":
            raise ValueError("Not a snapshot produced by the template runner")
        saved_root = destination / SAVED_DIR
        actual = {path.relative_to(saved_root).as_posix(): self.sha256(path)
                  for path in saved_root.rglob("*") if path.is_file()}
        if actual != data["saved_files"]:
            raise ValueError("Saved config/lockfile changed")
        saved_source = data["code_hashes"]
        saved = SnapshotAdapter(saved_root, data["config"], **data["selection"])
        if data.get("comparison_policy") != saved.comparison_policy:
            raise ValueError("Recorded comparison policy differs from saved configuration")
        if data.get("software", {}).get("poetry_lock_sha256") != saved_source.get("poetry.lock"):
            raise ValueError("Lockfile metadata differs from recorded source")
        for path in destination.rglob("*"):
            if path.is_symlink():
                raise ValueError("Symlinks are not allowed inside snapshot evidence")
        for label, record in data["runs"].items():
            run = destination / label
            actual = {path.relative_to(run).as_posix(): self.sha256(path)
                      for path in run.rglob("*") if path.is_file()}
            if actual != record["artifact_sha256"]:
                raise ValueError(f"Snapshot artifacts or notebooks changed: {label}")
            for name in saved.required_exports_for_mode(label):
                artifact = run / "exports" / name
                if not artifact.is_file() or not artifact.stat().st_size:
                    raise ValueError(f"Required export is missing or empty: {name}")
                try:
                    saved._artifact_value(artifact)
                except (OSError, ValueError, zipfile.BadZipFile, ET.ParseError, SyntaxError) as error:
                    raise ValueError(f"Unreadable declared artifact: {name}") from error
        result = BaselineRunner.verify(saved, destination)
        current = {name: ("missing" if not (self.base_dir / name).is_file() else
                          "changed" if self.sha256(self.base_dir / name) != value else "same")
                   for name, value in data.get("inputs", {}).items()}
        result["inputs_current"] = {
            "matches": all(value == "same" for value in current.values()),
            "changed": sorted(name for name, value in current.items() if value == "changed"),
            "missing": sorted(name for name, value in current.items() if value == "missing"),
        }
        return result

    def compare(self, baseline, candidate):
        self.verify(baseline)
        self.verify(candidate)
        return BaselineRunner.compare(self, baseline, candidate)

    def review_warning(self, baseline, candidate):
        left = json.loads((baseline / "manifest.json").read_text(encoding="utf-8")).get("inputs")
        right = json.loads((candidate / "manifest.json").read_text(encoding="utf-8")).get("inputs")
        changes = describe_input_changes(left, right)
        if not changes:
            return None
        return ("INPUT FILES DIFFER: the baseline and the candidate were captured from different input "
                "files. Output differences below may come from this data change, not from code.", changes)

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
