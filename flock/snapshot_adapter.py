"""FlockData adapter for the library's snapshot tool (`civic_notebook_tools.snapshot`).

The library's `RegistrySnapshotAdapter` over FlockData's report registry: what a report is here, where a worktree's
data and captures are, how a run's parameters are named and what a run's report is. `commands.py` makes the
`snapshot` command with it.

A report's parameters are the notebook's defaults plus what its registry entry changes. The notebook's single code
cell tagged ``parameters`` holds every default; a report in ``config/reports.toml`` lists only the ones it changes (a
variant of a report is another report that shares the notebook). The names a run supplies (`RESERVED`) are not
parameters of a report and cannot be configured.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path

from civic_notebook_tools.project.registry import Report as LibraryReport, ReportRegistry
from civic_notebook_tools.snapshot.adapter import RegistrySnapshotAdapter
from civic_notebook_tools.snapshot.base import EXPORTS_DIR

from .project_root import find as find_project_root
from .report_contract import Declaration, read_declaration, read_declaration_file

RESERVED = frozenset({"INPUT_DIR", "OUTPUT_DIR", "TEMPLATE_NOTEBOOK_PATH"})


@dataclass(frozen=True)
class Report(LibraryReport):
    title: str = field(default="", kw_only=True)  # a report's title is in its notebook
    output_dir: str = field(kw_only=True)  # the report's own exports folder, measured from the project root
    declaration: Declaration | None = field(default=None, kw_only=True)  # what the notebook declares (see report_contract)
    input_sources: str | None = field(default=None, kw_only=True)  # a table under the input root saying where each input came from

    @property
    def slug(self) -> str:
        """The name of the report's files, which the notebook declares."""
        return self.need_declaration().stem

    def need_declaration(self) -> Declaration:
        if self.declaration is None:
            raise ValueError(f"Report {self.id}: its notebook {self.source} is not available to say how its files are named")
        return self.declaration

    @property
    def report_files(self) -> list[str]:
        """The files every run of the report writes (its exports are sealed by the run, so the manifest is among them).

        Figures and tables are not listed: each is written where the notebook renders it, and the snapshot
        comparison shows a file added, removed or changed.
        """
        return list(self.need_declaration().sealed_artifacts)


class Registry(ReportRegistry):
    report_class = Report
    reserved_parameters = RESERVED

    def __init__(self, root: Path, config: str = "config/reports.toml", capture: Path | None = None):
        super().__init__(root, config)
        self.capture_dir = capture  # a saved capture's folder: its executed notebooks tell how each report names its files

    def make_report(self, entry: dict) -> LibraryReport:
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
        # Only these keys make a report; an entry's others (such as `guide_location`) are read elsewhere.
        kept = ("id", "source", "input_root", "output_dir", "parameters", "input_sources")
        return super().make_report({**{key: entry[key] for key in kept if key in entry}, "declaration": declaration})

    def output_directory(self, report, output_root=None) -> Path:
        """The report's own `output_dir`, measured from the project root (the main checkout's, in a worktree);
        with `output_root`, `<output_root>/<report id>/` as everywhere."""
        if output_root is None:
            return Path(find_project_root(self.root) / report.output_dir).resolve()
        return super().output_directory(report, output_root)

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


DEFAULT_CELL_TIMEOUT = 60  # seconds a notebook cell may run; the slowest cell of a full run takes about 6


class SnapshotAdapter(RegistrySnapshotAdapter):
    """Bind the shared runner to FlockData's report, inputs, and export contract."""

    registry_class = Registry
    timeout = DEFAULT_CELL_TIMEOUT  # [snapshot] timeout overrides

    def __init__(self, root: Path, config="config/reports.toml", report=None, *, read_defaults=True, capture=None):
        self.capture_dir = capture
        # Where the captures are kept: the checkout itself, unless this is a worktree of another (found from
        # Git's files, or named by NOTEBOOK_PROJECT_ROOT), so a worktree compares against the accepted snapshot.
        self.anchor = find_project_root(root.resolve())
        super().__init__(root, config, report, read_defaults=read_defaults)

    def make_registry(self):
        return self.registry_class(self.root, self.config, capture=self.capture_dir)

    def saved_adapter(self, saved_root, data):
        # As the library's, saying where the capture is: its notebooks say how each report names its files.
        return type(self)(saved_root, data["config"], data["selection"].get("report"), read_defaults=False,
                          capture=saved_root.parent)

    @property
    def data_dir(self):
        return self.input_directory(self.reports[0]).resolve()

    @property
    def baseline_root(self):
        # Normalized, not resolved: "../snapshots" must stay a sibling of the checkout.
        return Path(os.path.normpath(self.anchor / self.snapshot_dir))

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

    def notebook_parameters(self, label, notebook_path, mirror):
        report = self.members[label][0]
        return {**self.run_parameters(label), "INPUT_DIR": str(self.input_directory(report).resolve()),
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
