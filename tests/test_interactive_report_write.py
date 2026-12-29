"""`InteractiveReport.write`: the files a run's notebook writes for itself, and what that does to a sealed folder."""
import nbformat
import pytest

from flock import report_export
from flock.report_export import InteractiveReport
from civic_notebook_tools.provenance.run_manifest import COMPLETE, MIXED, UNSEALED, read_manifest, write_manifest


def session(monkeypatch, written):
    """A session without a kernel: no cells have run, and the exporter just records where it was asked to write."""
    report = InteractiveReport.__new__(InteractiveReport)
    report.notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell("x = 1")])
    report.outputs, report.failed_cells = {}, set()
    monkeypatch.setattr(report_export, "_write_report", lambda notebook, output_dir: written.append(output_dir) or ["r.md"])
    return report


def test_a_run_writes_into_the_folder_that_holds_its_partial_manifest_without_marking_it(monkeypatch, tmp_path):
    written = []
    write_manifest(tmp_path, {"status": UNSEALED, "inputs": {}})
    assert session(monkeypatch, written).write(tmp_path) == ["r.md"]
    assert written == [tmp_path] and read_manifest(tmp_path)["status"] == UNSEALED


def test_writing_over_a_complete_run_marks_its_manifest_mixed(monkeypatch, tmp_path):
    write_manifest(tmp_path, {"status": COMPLETE})
    session(monkeypatch, []).write(tmp_path)
    manifest = read_manifest(tmp_path)
    assert manifest["status"] == MIXED and "InteractiveReport.write" in manifest["mixed_reason"]


def test_a_failed_cell_refuses_the_report_and_writes_nothing(monkeypatch, tmp_path):
    written = []
    report = session(monkeypatch, written)
    report.failed_cells.add("x = 1")
    with pytest.raises(ValueError, match="cell errors"):
        report.write(tmp_path)
    assert written == []
