"""`materialize`, `sync` and `notebook` cover this project's reports (the commands are tested in the library)."""
from pathlib import Path

from flock.commands import ProjectNotebooks

ROOT = Path(__file__).resolve().parents[1]


def test_every_report_gives_its_notebook_once():
    sources = ProjectNotebooks().report_sources(ROOT, "config/reports.toml", None)
    assert [source.name for source in sources] == [
        "novi_flock_data_analysis.py", "novi_immigration_flock_data_analysis.py",
        "saginaw_twp_flock_data_analysis.py"]


def test_a_named_report_gives_its_notebook():
    sources = ProjectNotebooks().report_sources(ROOT, "config/reports.toml", "saginaw-twp-analysis")
    assert [source.name for source in sources] == ["saginaw_twp_flock_data_analysis.py"]
