"""FlockData adapter for the library's snapshot tool (`civic_notebook_tools.snapshot`).

`commands.py` makes the `snapshot` command with it.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import tomllib

from civic_notebook_tools.project import local_config
from civic_notebook_tools.snapshot.base import (
    COMPARISON_POLICY_KEYS,
    EXPORTS_DIR,
    SnapshotBase,
    check_report_ids,
    parse_snapshot_settings,
    snapshot_directory,
    snapshot_timeout,
    saved_selection,
)
from civic_notebook_tools.provenance.git_provenance import git_state as read_git_state, warn_if_unclean
from civic_notebook_tools.provenance import input_sources
from .project_root import find as find_project_root
from civic_notebook_tools.project.registry import report_entries
from .report_parameters import RESERVED, effective_parameters
from .report_contract import Declaration, read_declaration, read_declaration_file
from civic_notebook_tools.provenance.run_manifest import read_manifest
from .seal import seal_exports

# What "equal" means is recorded in every capture, so it stays in the tracked config that every checkout shares;
# the rest of [snapshot] (directory, timeout, cleanup) can be overridden in the untracked reports.local.toml.


@dataclass(frozen=True)
class Report:
    id: str
    source: str
    input_root: str
    output_dir: str  # the report's own exports folder, measured from the project root
    parameters: dict  # only what differs from the notebook's defaults (see report_parameters)
    declaration: Declaration | None = None  # what the notebook declares about its files (see report_contract)
    input_sources: str | None = None  # a table under the input root saying where each input came from (input_sources.py)

    @property
    def slug(self) -> str:
        """The name of the report's files, which the notebook declares."""
        return self.need_declaration().stem

    def need_declaration(self) -> Declaration:
        if self.declaration is None:
            raise ValueError(f"Report {self.id}: its notebook {self.source} is not available to say how its files are named")
        return self.declaration

    @property
    def report_files(self) -> tuple[str, ...]:
        """The files every run of the report writes (its exports are sealed by the run, so the manifest is among them).

        Figures and tables are not listed: each is written where the notebook renders it, and the snapshot
        comparison shows a file added, removed or changed.
        """
        return self.need_declaration().sealed_artifacts


DEFAULT_CELL_TIMEOUT = 60  # seconds a notebook cell may run; the slowest cell of a full run takes about 6


class SnapshotAdapter(SnapshotBase):
    """Bind the shared runner to FlockData's report, inputs, and export contract."""

    def __init__(self, root: Path, config="config/reports.toml", report=None, *, read_defaults=True, capture=None):
        self.root = root.resolve()
        self.capture_dir = capture  # a saved capture's folder: its executed notebooks tell how each report names its files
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
        settings = local_config.table(self.config_path, "snapshot", data.get("snapshot", {}),
                                      root=self.root, locked=COMPARISON_POLICY_KEYS)
        (self.comparison_policy, self.cleanup_enabled, self.cleanup_keep) = parse_snapshot_settings(settings)
        self.snapshot_dir = snapshot_directory(settings)
        if "timeout" in settings:  # else the class default, DEFAULT_CELL_TIMEOUT
            self.timeout = snapshot_timeout(settings)

        reports = [self.read_report(entry) for entry in report_entries(data)] if "reports" in data else []  # the notebook is read for its declaration
        if not reports:
            raise ValueError("Configure at least one report")
        check_report_ids(entry.id for entry in reports)
        if report is not None:
            reports = [entry for entry in reports if entry.id == report]
            if not reports:
                raise ValueError(f"Unknown report: {report}")
        self.reports = reports
        self.sealed_inputs: dict[str, dict[str, str]] = {}  # label -> the inputs its sealed manifest recorded
        self.selected_report = report
        # One run per report. The label's "default" is the shared snapshot code's name for a run.
        self.members = {
            f"{entry.id}/default": (entry, effective_parameters(self.root / entry.source, entry.id, entry.parameters)
                                    if read_defaults else dict(entry.parameters), {})
            for entry in reports}

    def read_report(self, entry):
        if "inputs" in entry:
            raise ValueError(f"Report {entry['id']} has `inputs`, which the notebook now records as it reads them "
                             "(flock.input_files.InputFiles): delete the key")
        if "modes" in entry:
            raise ValueError(f"Report {entry['id']} has `modes`, which are retired: register a second report "
                             "that shares the notebook and sets the parameters that differ")
        if reserved := sorted(RESERVED & set(entry.get("parameters", {}))):
            raise ValueError(f"Report {entry['id']} sets {', '.join(reserved)}, which the run supplies")
        source = self.root / entry["source"]
        # The notebook names its own files. A capture keeps no code, so a report there may name them itself (`slug`).
        declaration = read_declaration_file(source) if source.is_file() else (
            self.saved_declaration(entry) or
            (Declaration(entry["slug"], ("flock_council_highlights.pptx",)) if "slug" in entry else None))
        if "slug" in entry and declaration is not None and entry["slug"] != declaration.stem:
            raise ValueError(f"Report {entry['id']} sets slug {entry['slug']!r}, but its notebook declares "
                             f"REPORT_STEM {declaration.stem!r}: delete the slug")
        return Report(
            id=entry["id"], source=entry["source"], input_root=entry["input_root"],
            output_dir=entry["output_dir"], parameters=entry.get("parameters", {}), declaration=declaration,
            input_sources=entry.get("input_sources"))

    def saved_declaration(self, entry):
        """The declaration in the notebook a capture executed (it keeps no source), if there is one."""
        if self.capture_dir is None:
            return None
        import nbformat
        path = self.capture_dir / entry["id"] / "default" / "notebooks" / Path(entry["source"]).with_suffix(".ipynb").name
        if not path.is_file():
            return None
        notebook = nbformat.read(path, as_version=4)
        # A capture from before notebooks declared their files has no such cell; its registry names them (`slug`).
        return read_declaration(notebook) if any(
            "report-declaration" in cell.metadata.get("tags", []) for cell in notebook.cells) else None

    def saved_adapter(self, saved_root, data):
        # A capture keeps the registry but no code, and the notebooks hold the parameters' defaults. So
        # verification expects only what the registry itself sets; each run's manifest and the executed
        # notebook record the full parameters it used.
        return type(self)(saved_root, data["config"], read_defaults=False, capture=saved_root.parent,
                          **saved_selection(data))

    @property
    def base_dir(self):
        return self.anchor.parent

    input_override: Path | None = None  # a parallel input tree, set by configure_input_dir
    timeout = DEFAULT_CELL_TIMEOUT  # seconds allowed for each notebook cell
    log_output = True  # show the notebook's own output as it runs (a snapshot does; a single run does not)

    def configure_input_dir(self, path):
        """Read the inputs from `path` instead of the report's input_root."""
        self.input_override = Path(path).expanduser().resolve()

    @property
    def data_dir(self):
        return self.input_directory(self.reports[0])

    def input_directory(self, report):
        """The folder a run of `report` reads: the one configured instead, else its input_root."""
        return self.input_override or (self.anchor / report.input_root).resolve()

    @property
    def baseline_root(self):
        # Normalized, not resolved: "../snapshots" must stay a sibling of the checkout.
        return Path(os.path.normpath(self.anchor / self.snapshot_dir))

    @property
    def source_inputs(self):
        # Only the notebook knows what it reads, and it says so as it runs (see input_hashes), so a
        # capture has nothing to check or hash before the first run.
        return []

    def input_hashes(self):
        """The inputs the capture's runs read, as the notebooks recorded them, named from `base_dir`.

        Each report's own manifest holds what that report read. If a file changed between runs, this keeps
        the hash the first run saw, which is the state the capture started from.
        """
        names: dict[str, str] = {}
        for recorded in self.sealed_inputs.values():  # in the order the runs happened
            for name, digest in recorded.items():
                names.setdefault(str((self.data_dir / name).relative_to(self.base_dir)), digest)
        return dict(sorted(names.items()))

    @property
    def kernel_env_var(self):
        return "FLOCK_PAPERMILL_KERNEL"

    @property
    def default_kernel_name(self):
        return "flockdata"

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
        # Every run of a report ends with its exports sealed: a manifest of what is in them and
        # what made them. A capture's per-run folder is then a sealed run folder too.
        report = self.members[label][0]
        rows = []
        if report.input_sources:  # checked before the seal, so that a bad row stops the run
            table = Path(report.input_sources).as_posix()
            input_root = (self.input_override or self.anchor / report.input_root).resolve()
            recorded = (read_manifest(exports) or {}).get("inputs")
            rows = input_sources.describe(input_root, recorded, table) if recorded else []
            if rows:
                input_sources.record_table_as_input(exports, input_root, table)
        self.sealed_inputs[label] = seal_exports(self, label, exports)["inputs"]
        if rows:
            input_sources.record(exports, rows)

    def override_parameter(self, name, value):
        """Give a parameter of the notebook another value for this run (the guide's link is one)."""
        for entry, effective, _ in self.members.values():
            # A name the notebook does not have fails here.
            effective_parameters(self.root / entry.source, entry.id, entry.parameters, {name: value})
            effective[name] = value

    def run_parameters(self, label):
        return dict(self.members[label][1])

    def run_environment(self, label):
        return self.members[label][2]

    def notebook_parameters(self, label, notebook_path, mirror):
        report = self.members[label][0]
        params = self.run_settings[label]["parameters"]
        return {**params, "INPUT_DIR": str(self.input_override or (self.anchor / report.input_root).resolve()),
                "OUTPUT_DIR": str(self.exports_directory(mirror)),
                "TEMPLATE_NOTEBOOK_PATH": str(notebook_path)}

    def execution_options(self, mirror):
        return {"execution_timeout": self.timeout, "start_timeout": 60, "progress_bar": False,
                "log_output": self.log_output}

    def exports_directory(self, mirror):
        return mirror / "exports" / "report"

    def export_report(self, executed, mirror):
        """The notebook writes its own report (the cell that calls `interactive_report.write`); check that it did.

        The report's contents were checked as they were written, so this only catches a notebook that ended
        without writing it.
        """
        exports = self.exports_directory(mirror)
        import nbformat
        declaration = read_declaration(nbformat.read(executed, as_version=4))
        absent = [name for name in declaration.report_files
                  if not (exports / name).is_file() or not (exports / name).stat().st_size]
        if absent:
            raise RuntimeError(f"The notebook did not write the report ({', '.join(absent)} missing or empty). "
                               "End the report with `interactive_report.write(OUTPUT_ROOT)`.")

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
        # Beside what [snapshot.ignore_tsv_columns] names.
        configured = super().ignored_tsv_columns(path)
        return configured | {"bytes", "sha256"} if path.name == "source_manifest.tsv" else configured
