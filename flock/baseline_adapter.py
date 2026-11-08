"""FlockData-specific settings and project operations for notebook baselines."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .baseline_runner import BaselineRunner


class FlockBaselineAdapter(BaselineRunner):
    """Configure the shared baseline workflow for the FlockData notebook."""

    @property
    def code_dir(self) -> Path:
        return Path(__file__).resolve().parents[1]

    @property
    def base_dir(self) -> Path:
        return self.code_dir.parent

    @property
    def notebook_source(self) -> Path:
        return self.code_dir / "novi_flock_data_analysis.py"

    @property
    def notebook_name(self) -> str:
        return "novi_flock_data_analysis.ipynb"

    @property
    def data_dir(self) -> Path:
        return getattr(self, "_input_dir", self.base_dir / "data")

    def configure_input_dir(self, path: Path) -> None:
        """Use a parallel project data tree for a baseline capture."""
        selected = Path(path).expanduser()
        if not selected.is_absolute():
            selected = self.code_dir / selected
        selected = selected.resolve()
        if not selected.is_dir():
            raise NotADirectoryError(f"Baseline input directory does not exist: {selected}")
        self._input_dir = selected

    @property
    def review_input(self) -> Path:
        return self.data_dir / "derived" / "misuse_notebook_input.csv"

    @property
    def baseline_root(self) -> Path:
        return self.code_dir / ".notebook-baselines"

    @property
    def source_inputs(self) -> list[Path]:
        return [
            *(path for path in (self.data_dir / "novi").glob("*") if path.is_file()),
            self.data_dir / "supplemental_agency_data.csv",
            self.data_dir / "ij_alpr_abuse_all_2026_10_27.csv",
            self.review_input,
            *sorted((self.data_dir / "novi" / "foia").glob("N*.md")),
        ]

    @property
    def copy_ignore(self):
        return shutil.ignore_patterns(
            ".git", ".venv", "__pycache__", ".pytest_cache", "tmp", ".notebook-baselines",
            self.notebook_name, "*.pyc",
        )

    @property
    def run_modes(self) -> dict:
        return {
            "commentary-on": {
                "parameters": {
                    "INCLUDE_COMMENTARY": True,
                    "INPUT_DIR": "../data",
                    "OUTPUT_DIR": "../exports/novi-analysis",
                },
                "environment": {"FLOCK_INCLUDE_COMMENTARY": "true"},
            },
            "commentary-off": {
                "parameters": {
                    "INCLUDE_COMMENTARY": False,
                    "INPUT_DIR": "../data",
                    "OUTPUT_DIR": "../exports/novi-analysis",
                },
                "environment": {"FLOCK_INCLUDE_COMMENTARY": "false"},
            },
        }

    @property
    def required_exports(self) -> tuple[str, ...]:
        return ("Novi_Flock_Analysis.md", "Novi_Flock_Analysis.docx", "run_manifest.json")

    @property
    def diff_assets_dir(self) -> Path:
        return self.code_dir / "scripts"

    @property
    def self_test_report(self) -> Path:
        return Path("commentary-on/exports/Novi_Flock_Analysis.md")

    @property
    def kernel_env_var(self) -> str:
        return "FLOCK_PAPERMILL_KERNEL"

    @property
    def default_kernel_name(self) -> str:
        return "flockdata"

    def make_mirror(self, root: Path) -> Path:
        """Copy code into a disposable project tree and link source data read-only."""
        mirror = root / "project"
        shutil.copytree(self.code_dir, mirror / "code", ignore=self.copy_ignore)
        (mirror / "data").mkdir()
        for path in self.data_dir.iterdir():
            if path.name == "derived":
                continue
            (mirror / "data" / path.name).symlink_to(path.resolve(), target_is_directory=path.is_dir())

        self.exports_directory(mirror).mkdir(parents=True)
        derived = mirror / "data" / "derived"
        derived.mkdir()
        if not self.review_input.is_file():
            raise FileNotFoundError(f"Required accepted IJ input is missing: {self.review_input}")
        shutil.copy2(self.review_input, derived / self.review_input.name)
        return mirror

    def exports_directory(self, mirror: Path) -> Path:
        return mirror / "exports" / "novi-analysis"

    def export_report(self, executed: Path, mirror: Path) -> None:
        env = {
            **os.environ,
            "PYTHONPATH": str(mirror / "code") + (
                os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""
            ),
        }
        subprocess.run(
            [
                sys.executable,
                str(mirror / "code" / "scripts" / "export_report.py"),
                "--notebook", str(executed),
                "--output-dir", str(self.exports_directory(mirror)),
            ],
            cwd=mirror / "code",
            env=env,
            check=True,
        )

    def linked_report_images(self, run: Path) -> set[str]:
        """List PNGs actually referenced by the rendered FlockData Markdown report."""
        report = run / "exports" / "Novi_Flock_Analysis.md"
        if not report.is_file():
            return set()
        import re

        images = set()
        for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", report.read_text(encoding="utf-8")):
            target_path = Path(target)
            if target_path.parent.name == "Novi_Flock_Analysis_files" and target_path.suffix.lower() == ".png":
                images.add(str(Path("exports") / target_path.parent / target_path.name))
        return images

    def ignore_png_copy(self, relative: str, linked_images: set[str]) -> bool:
        """Omit duplicate root PNG copies while retaining report-linked images."""
        path = Path(relative)
        if path.suffix.lower() != ".png":
            return False
        report_media = Path("exports") / "Novi_Flock_Analysis_files"
        if path.parent == report_media and relative not in linked_images:
            return True
        if path.parent == Path("exports") and str(report_media / path.name) in linked_images:
            return True
        return False

    def verification_summary(self, parameters: dict) -> dict:
        return {"include_commentary": parameters["INCLUDE_COMMENTARY"]}
