"""Flock-specific wiring for the shared snapshot base."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from civic_notebook_tools.provenance.git_provenance import git_state
from civic_notebook_tools.snapshot.runner import BaselineRunner
from flock.snapshot_adapter import SnapshotAdapter
from flock.commands import ProjectSnapshot


def make_project(root: Path, *, cleanup=True):
    root.mkdir(parents=True, exist_ok=True)
    (root / "config").mkdir()
    (root / "config" / "reports.toml").write_text(
        """[[reports]]
id = "test-report"
source = "novi_flock_data_analysis.py"
input_root = "../data"
output_dir = "../exports/test-report"

[snapshot]
png = "pixels"
tsv = "unordered"

[snapshot.cleanup]
enabled = """ + str(cleanup).lower() + """
keep_newest = 3
""",
        encoding="utf-8",
    )
    (root / "novi_flock_data_analysis.py").write_text(
        "# %% tags=[\"report-declaration\"]\nREPORT_STEM = 'Novi_Flock_Analysis'\n\n# %% tags=[\"parameters\"]\nINCLUDE_COMMENTARY = True\nINPUT_DIR = '../data'\nOUTPUT_DIR = ''\nTEMPLATE_NOTEBOOK_PATH = ''\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[tool.poetry]\n", encoding="utf-8")
    (root / "poetry.lock").write_text("", encoding="utf-8")
    (root / "jupytext.toml").write_text("", encoding="utf-8")
    (root / "README.md").write_text("", encoding="utf-8")
    (root / "AGENTS.md").write_text("", encoding="utf-8")
    (root / "EXPORTS.md").write_text("", encoding="utf-8")
    (root / "scripts").mkdir()
    (root / "scripts" / "research.py").write_text("", encoding="utf-8")
    (root / "plans").mkdir()
    (root / "plans" / "plan.md").write_text("", encoding="utf-8")
    (root / "flock" / "template_snapshot" / "assets").mkdir(parents=True)
    (root / "flock" / "__init__.py").write_text("", encoding="utf-8")
    (root / "flock" / "kernel.py").write_text("", encoding="utf-8")
    (root / "flock" / "module.py").write_text("", encoding="utf-8")
    (root / "flock" / "template_snapshot" / "assets" / "diff2html.min.js").write_text("", encoding="utf-8")
    data = root.parent / "data" / "novi" / "nested"
    data.mkdir(parents=True, exist_ok=True)
    (data / "records.csv").write_text("input data\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root


def manifest_for(adapter, *, runs=None):
    capture = adapter.baseline_root.parent / "test-capture"
    saved = capture / "saved"
    (saved / "config").mkdir(parents=True)
    config = (adapter.root / adapter.config).read_bytes()
    (saved / "config" / "reports.toml").write_bytes(config)
    (capture / "manifest.json").write_text(json.dumps({
        "snapshot_format": "copied-runner-2",
        "config": "config/reports.toml",
        "comparison_policy": adapter.comparison_policy,
        "selection": {"report": None},
        "saved_files": {"config/reports.toml": hashlib.sha256(config).hexdigest()},
        "code_hashes": {},
        "software": {"poetry_lock_sha256": None},
        "inputs": {},
        "runs": runs or {},
    }), encoding="utf-8")
    return capture


def test_capture_uses_the_project_and_keeps_kernel_and_outputs_in_scratch(tmp_path):
    root = make_project(tmp_path / "project")
    adapter = SnapshotAdapter(root)
    adapter.skip_git = True
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    adapter.begin_capture(snapshot)

    assert adapter.cleanup_enabled is True
    assert adapter.cleanup_keep == 3
    assert adapter.source_inputs == []  # only the notebook knows what it reads: see input_hashes
    assert adapter.run_settings["test-report/default"]["parameters"] == {
        "INCLUDE_COMMENTARY": True,
    }

    mirror = adapter.make_mirror(tmp_path / "work" / "member")
    assert mirror.is_dir()
    assert adapter.project_dir(mirror) == root
    assert not (mirror / "code").exists()
    kernel = json.loads((snapshot / "jupyter/kernels/flockdata/kernel.json").read_text())
    assert kernel["argv"][:3] == [sys.executable, "-m", "civic_notebook_tools.snapshot.kernel"]
    assert kernel["env"]["MPLBACKEND"] == "module://matplotlib_inline.backend_inline"
    environment = adapter.execution_environment(mirror)
    assert environment["JUPYTER_PATH"] == str(snapshot / "jupyter")
    assert set(environment) == {"JUPYTER_PATH"}
    parameters = adapter.notebook_parameters("test-report/default", Path("/tmp/run.ipynb"), mirror)
    assert parameters["INPUT_DIR"] == str((root / "../data").resolve())
    assert parameters["OUTPUT_DIR"] == str(adapter.exports_directory(mirror))
    assert (snapshot / "project/config/reports.toml").is_file()
    assert (snapshot / "project/poetry.lock").is_file()


def test_capture_metadata_uses_start_of_run_provenance(tmp_path):
    root = make_project(tmp_path / "project")
    adapter = SnapshotAdapter(root)
    adapter.skip_git = True
    snapshot = tmp_path / "capture"
    snapshot.mkdir()
    adapter.begin_capture(snapshot)
    # Each run's notebook records the inputs it read; a file that changed between runs keeps the first run's hash.
    adapter.members["other-report/default"] = adapter.members["test-report/default"]  # a second report's run
    adapter.sealed_inputs["test-report/default"] = {"novi/nested/records.csv": "a" * 64}
    adapter.sealed_inputs["other-report/default"] = {"novi/nested/records.csv": "b" * 64, "novi/other.csv": "c" * 64}

    metadata = adapter.capture_metadata()
    assert adapter.input_hashes() == {"data/novi/nested/records.csv": "a" * 64, "data/novi/other.csv": "c" * 64}
    assert metadata["snapshot_format"] == "copied-runner-3"
    assert metadata["saved_files"]["config/reports.toml"] == adapter.sha256(
        snapshot / "project/config/reports.toml"
    )
    assert "changed_during_run" not in metadata


def test_git_provenance_records_commit_cleanliness_and_changed_names(tmp_path):
    root = make_project(tmp_path / "project")
    subprocess.run([
        "git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
        "commit", "-qm", "start",
    ], cwd=root, check=True)

    clean = git_state(root)
    assert clean["commit"]
    assert clean["clean"] is True
    assert clean["changed_files"] == []

    (root / "plans" / "plan.md").write_text("edited", encoding="utf-8")
    (root / "notes.txt").write_text("untracked", encoding="utf-8")
    dirty = git_state(root)
    assert dirty["clean"] is False
    assert dirty["changed_files"] == ["notes.txt", "plans/plan.md"]
    assert set(dirty) == {"commit", "clean", "changed_files"}


def test_project_root_override_lets_a_worktree_use_the_main_checkouts_data(tmp_path, monkeypatch):
    main = tmp_path / "main"  # the workspace: main/code (the real checkout), main/data
    (main / "code").mkdir(parents=True)
    records = main / "data" / "novi" / "nested"
    records.mkdir(parents=True)
    (records / "records.csv").write_text("shared data\n", encoding="utf-8")
    worktree = make_project(tmp_path / "elsewhere" / "worktree")  # its own sibling data must not be used
    monkeypatch.setenv("NOTEBOOK_PROJECT_ROOT", str(main / "code"))

    adapter = SnapshotAdapter(worktree)
    adapter.skip_git = True
    assert adapter.root == worktree.resolve()  # code and config stay in the worktree
    assert adapter.baseline_root == (main / "code").resolve() / ".snapshots"  # the snapshots are shared
    assert adapter.base_dir == main.resolve()
    assert adapter.data_dir == (main / "data").resolve()
    assert adapter.kernel_environment["NOTEBOOK_PROJECT_ROOT"] == str((main / "code").resolve())
    mirror = adapter.make_mirror(tmp_path / "work")
    parameters = adapter.notebook_parameters("test-report/default", Path("/tmp/run.ipynb"), mirror)
    assert parameters["INPUT_DIR"] == str((main / "data").resolve())

    snapshot = tmp_path / "capture"
    snapshot.mkdir()
    adapter.begin_capture(snapshot)
    adapter.sealed_inputs["test-report/default"] = {"novi/nested/records.csv": "a" * 64}  # what the run's notebook read
    assert adapter.input_hashes() == {"data/novi/nested/records.csv": "a" * 64}  # named relative to the shared workspace


def test_an_input_directory_can_replace_the_configured_one(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    other = tmp_path / "other-data"
    (other / "novi").mkdir(parents=True)
    (other / "novi" / "records.csv").write_text("x\n")
    adapter.configure_input_dir(other)
    assert adapter.data_dir == other.resolve()
    parameters = adapter.notebook_parameters("test-report/default", Path("run.ipynb"), tmp_path / "mirror")
    assert parameters["INPUT_DIR"] == str(other.resolve())
    adapter.timeout = 45
    assert adapter.execution_options(tmp_path)["execution_timeout"] == 45
    assert adapter.execution_options(tmp_path)["log_output"] is True  # a snapshot shows the notebook's output
    adapter.log_output = False
    assert adapter.execution_options(tmp_path)["log_output"] is False


def test_runs_compare_by_what_was_asked_of_them_not_by_what_they_ran_on(tmp_path):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    base = {"schema_version": 3, "kind": "run", "status": "complete", "report_id": "r", "report_config": "c",
            "parameters": {"INCLUDE_COMMENTARY": True}, "inputs": {"a.csv": "1"}, "lock_sha256": "L",
            "python": "3.14", "pandoc": "pandoc 3.1", "run_id": "r1",
            "created_at": "t1", "git": {"commit": "abc"}, "artifacts": {"report.md": "h1"}}
    rerun = {"run_id": "r2", "created_at": "t2", "git": {"commit": "def"}, "artifacts": {"report.md": "h2"}}
    other_toolchain = {"python": "3.15", "pandoc": "pandoc 3.2",
                       "lock_sha256": "M", "inputs": {"a.csv": "2"}}
    first, second, third, fourth, fifth = (tmp_path / name / "manifest.json"
                                           for name in ("one", "two", "three", "four", "five"))
    for path, changes in ((first, {}), (second, rerun), (third, other_toolchain),
                          (fourth, {"parameters": {"INCLUDE_COMMENTARY": False}}), (fifth, {"status": "mixed"})):
        path.parent.mkdir()
        path.write_text(json.dumps({**base, **changes}))
    assert adapter._artifact_value(first) == adapter._artifact_value(second)  # a rerun of the same thing
    # A dependency, pandoc or input change is provenance (a snapshot reports it separately), not
    # a difference in what was asked of the run: it must not make every run "changed".
    assert adapter._artifact_value(first) == adapter._artifact_value(third)
    assert adapter._artifact_value(first) != adapter._artifact_value(fourth)  # a different setting
    assert adapter._artifact_value(first) != adapter._artifact_value(fifth)  # no longer one run's output
    (tmp_path / "plain.txt").write_text("x")
    assert adapter._artifact_value(tmp_path / "plain.txt") == b"x"  # other files are compared as before


def test_a_tsv_is_compared_without_the_columns_the_adapter_ignores(tmp_path):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    rows = {"one": "name\tbytes\tsha256\nx\t10\taaa\ny\t20\tbbb\n",
            "two": "name\tbytes\tsha256\nx\t99\tzzz\ny\t98\tyyy\n",  # only the ignored columns differ
            "three": "name\tbytes\tsha256\nx\t10\taaa\nw\t20\tbbb\n"}  # a name differs
    other = {"one": "name\tcount\nx\t1\n", "two": "name\tcount\nx\t2\n"}  # not an ignored file: every column counts
    paths = {}
    for label, text in rows.items():
        paths[label] = tmp_path / label / "source_manifest.tsv"
        paths[label].parent.mkdir()
        paths[label].write_text(text)
    assert adapter._artifact_value(paths["one"]) == adapter._artifact_value(paths["two"])
    assert adapter._artifact_value(paths["one"]) != adapter._artifact_value(paths["three"])
    kept = {label: tmp_path / f"other-{label}" / "audit.tsv" for label in other}
    for label, path in kept.items():
        path.parent.mkdir()
        path.write_text(other[label])
    assert adapter._artifact_value(kept["one"]) != adapter._artifact_value(kept["two"])


def test_without_the_override_the_checkout_is_its_own_project_root(tmp_path, monkeypatch):
    root = make_project(tmp_path / "project")
    adapter = SnapshotAdapter(root)
    assert adapter.anchor == root.resolve() and adapter.base_dir == tmp_path.resolve()
    assert "NOTEBOOK_PROJECT_ROOT" not in adapter.kernel_environment


def test_flock_config_follows_the_project_root_override(tmp_path):
    code = "from flock.config import BASE_DIR, CODE_DIR, PROJECT_ROOT; print(BASE_DIR); print(PROJECT_ROOT); print(CODE_DIR)"
    repo = Path(__file__).resolve().parents[1]

    def run(**extra):
        env = {key: value for key, value in os.environ.items() if key != "NOTEBOOK_PROJECT_ROOT"}
        done = subprocess.run([sys.executable, "-c", code], cwd=repo, env={**env, **extra},
                              capture_output=True, text=True, check=True)
        return [Path(line) for line in done.stdout.splitlines()]

    base, project, code_dir = run(NOTEBOOK_PROJECT_ROOT=str(repo))  # naming the checkout itself: no worktree detection
    assert project == code_dir == repo and base == repo.parent
    base, project, code_dir = run(NOTEBOOK_PROJECT_ROOT=str(tmp_path / "main" / "code"))
    assert base == (tmp_path / "main").resolve() and project == (tmp_path / "main" / "code").resolve()
    assert code_dir == repo  # the code itself is still this checkout


@pytest.mark.parametrize("command", ["capture", "repeat"])
def test_cleanup_only_flags_are_not_accepted_for_capture_or_repeat(command):
    parser = argparse.ArgumentParser(prog="snapshot")
    ProjectSnapshot().configure(parser)
    with pytest.raises(SystemExit) as error:
        parser.parse_args([command, "--apply"])
    assert error.value.code == 2


@pytest.mark.parametrize("report_id", ["project", "jupyter"])
def test_report_ids_reserved_by_capture_layout_are_rejected(tmp_path, report_id):
    root = make_project(tmp_path / "project")
    config = root / "config" / "reports.toml"
    config.write_text(config.read_text(encoding="utf-8").replace(
        'id = "test-report"', f'id = "{report_id}"', 1
    ), encoding="utf-8")

    with pytest.raises(ValueError, match="reserved"):
        SnapshotAdapter(root)


def test_linked_report_media_directory_is_derived_from_report_slug(tmp_path):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    run = tmp_path / "run"
    exports = run / "exports"
    exports.mkdir(parents=True)
    (exports / "Novi_Flock_Analysis.md").write_text(
        "![chart](Novi_Flock_Analysis_files/chart.png)\n", encoding="utf-8"
    )
    linked = {"exports/Novi_Flock_Analysis_files/chart.png"}

    assert adapter.linked_report_images(run) == linked
    assert adapter.ignore_png_copy("exports/Novi_Flock_Analysis_files/chart.png", linked) is False
    assert adapter.ignore_png_copy("exports/Novi_Flock_Analysis_files/other.png", linked) is True


def test_manifest_path_traversal_is_rejected(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    capture = manifest_for(adapter, runs={"../escape": {"artifact_sha256": {}, "executed_notebooks": []}})
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: SimpleNamespace(
        comparison_policy=adapter.comparison_policy,
        required_exports_for_run=lambda label: (),
    ))
    monkeypatch.setattr(BaselineRunner, "verify", lambda self, path, **_: {"verified": True})

    with pytest.raises(ValueError, match="safe relative path"):
        adapter.verify(capture)


def test_manifest_with_unexecuted_code_cell_is_rejected(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    notebook = json.dumps({"cells": [{
        "cell_type": "code", "source": "print('unfinished')", "execution_count": None,
    }]})
    relative = "notebooks/report.ipynb"
    capture = manifest_for(adapter, runs={"test-report/default": {
        "executed_notebooks": [relative],
        "artifact_sha256": {relative: hashlib.sha256(notebook.encode()).hexdigest()},
    }})
    run = capture / "test-report" / "default" / "notebooks"
    run.mkdir(parents=True)
    (run / "report.ipynb").write_text(notebook, encoding="utf-8")
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: SimpleNamespace(
        comparison_policy=adapter.comparison_policy,
        required_exports_for_run=lambda label: (),
    ))
    monkeypatch.setattr(BaselineRunner, "verify", lambda self, path, **_: {"verified": True})

    with pytest.raises(ValueError, match="unexecuted cells"):
        adapter.verify(capture)


def test_compare_marks_different_policies_as_unequal(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    baseline = tmp_path / "baseline"
    candidate = tmp_path / "candidate"
    baseline.mkdir()
    candidate.mkdir()
    common = {"selection": {"report": None}}
    (baseline / "manifest.json").write_text(json.dumps({
        **common, "comparison_policy": {"png": "pixels", "tsv": "ordered"},
    }), encoding="utf-8")
    (candidate / "manifest.json").write_text(json.dumps({
        **common, "comparison_policy": {"png": "pixels", "tsv": "unordered"},
    }), encoding="utf-8")
    monkeypatch.setattr(adapter, "verify", lambda path: {"verified": True})
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: adapter)
    monkeypatch.setattr(BaselineRunner, "compare", lambda self, left, right, **_: {
        "equal": True, "differences": [], "difference_count": 0,
    })

    result = adapter.compare(baseline, candidate)
    assert result["equal"] is False
    assert result["difference_count"] == 1
    assert result["differences"] == ["Comparison policy differs"]


def test_comparator_detects_changed_report_output(tmp_path):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    baseline = tmp_path / "baseline"
    candidate = tmp_path / "candidate"
    label = "test-report/default"
    for capture in (baseline, candidate):
        (capture / label / "exports").mkdir(parents=True)
        (capture / "manifest.json").write_text(json.dumps({"runs": {label: {}}}), encoding="utf-8")
    (baseline / label / "exports" / "Novi_Flock_Analysis.md").write_text("before\n", encoding="utf-8")
    (candidate / label / "exports" / "Novi_Flock_Analysis.md").write_text("after\n", encoding="utf-8")

    result = BaselineRunner.compare(adapter, baseline, candidate)

    assert result["equal"] is False
    assert result["differences"] == [f"{label}/exports/Novi_Flock_Analysis.md: differs"]


def test_html_report_verifies_both_captures(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    baseline = tmp_path / "baseline"
    candidate = tmp_path / "candidate"
    baseline.mkdir()
    candidate.mkdir()
    (baseline / "manifest.json").write_text(json.dumps({"selection": {"report": None}}))
    (candidate / "manifest.json").write_text("{}")
    checked = []
    monkeypatch.setattr(adapter, "verify", lambda path: checked.append(path))
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: adapter)
    monkeypatch.setattr(BaselineRunner, "html_report", lambda self, *args, **kwargs: {"html": "review.html"})

    result = adapter.html_report(baseline, candidate, tmp_path / "review.html")
    assert checked == [baseline, candidate]
    assert result == {"html": "review.html"}


def test_a_capture_made_when_reports_had_modes_still_loads(tmp_path):
    """Older captures recorded `"mode": null` in their selection; it is ignored."""
    from civic_notebook_tools.snapshot.base import saved_selection
    assert saved_selection({"selection": {"report": "novi-analysis", "mode": None}}) == {"report": "novi-analysis"}
    assert saved_selection({"selection": {"report": None}}) == {"report": None}
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    snapshot = tmp_path / "capture"
    snapshot.mkdir()
    adapter.begin_capture(snapshot)
    assert adapter.capture_metadata()["selection"] == {"report": None}


def test_the_snapshot_directory_can_be_set_and_may_leave_the_checkout(tmp_path):
    root = make_project(tmp_path / "project")
    assert SnapshotAdapter(root).baseline_root == root.resolve() / ".snapshots"
    config = root / "config" / "reports.toml"
    config.write_text(config.read_text().replace("[snapshot]\n", '[snapshot]\ndirectory = "../snapshots"\n'))
    adapter = SnapshotAdapter(root)
    assert adapter.baseline_root == root.resolve().parent / "snapshots"  # a sibling, not resolved into the project
    assert adapter.comparison_policy == {"png": "pixels", "tsv": "unordered"}  # settings that are not comparison policy


def test_the_untracked_local_config_can_move_the_snapshot_directory(tmp_path):
    root = make_project(tmp_path / "project")
    (root / "config" / "reports.local.toml").write_text('[snapshot]\ndirectory = "../elsewhere"\n')
    adapter = SnapshotAdapter(root)
    assert adapter.baseline_root == root.resolve().parent / "elsewhere"
    assert adapter.comparison_policy == {"png": "pixels", "tsv": "unordered"}  # the tracked policy is untouched


def test_without_a_local_config_the_snapshot_directory_is_the_tracked_one(tmp_path):
    root = make_project(tmp_path / "project")
    (root / "config" / "reports.local.toml").write_text('[storage]\ndefault = "somewhere"\n')
    assert SnapshotAdapter(root).baseline_root == root.resolve() / ".snapshots"


def test_the_local_config_can_set_the_timeout_and_one_cleanup_key_without_dropping_the_others(tmp_path):
    root = make_project(tmp_path / "project", cleanup=True)  # tracked: enabled = true, keep_newest = 3
    (root / "config" / "reports.local.toml").write_text("[snapshot]\ntimeout = 900\n[snapshot.cleanup]\nkeep_newest = 2\n")
    adapter = SnapshotAdapter(root)
    assert adapter.timeout == 900
    assert (adapter.cleanup_enabled, adapter.cleanup_keep) == (True, 2)  # `enabled` stays as the tracked file has it
    assert adapter.comparison_policy == {"png": "pixels", "tsv": "unordered"}


@pytest.mark.parametrize("key", ["png", "tsv"])
def test_the_local_config_cannot_change_the_comparison_policy(tmp_path, key):
    root = make_project(tmp_path / "project")
    (root / "config" / "reports.local.toml").write_text(f'[snapshot]\n{key} = "bytes"\n')
    with pytest.raises(ValueError, match="cannot set"):
        SnapshotAdapter(root)


@pytest.mark.parametrize("value", ['"/abs/snapshots"', '""', '"a\\\\b"', "5"])
def test_the_snapshot_directory_must_be_a_relative_path(tmp_path, value):
    root = make_project(tmp_path / "project")
    config = root / "config" / "reports.toml"
    config.write_text(config.read_text().replace("[snapshot]\n", f"[snapshot]\ndirectory = {value}\n"))
    with pytest.raises(ValueError, match="directory"):
        SnapshotAdapter(root)


def test_an_existing_capture_lacking_an_export_required_since_is_still_verified(tmp_path, monkeypatch):
    adapter = SnapshotAdapter(make_project(tmp_path / "project"))
    table = b"a\tb\n1\t2\n"
    capture = manifest_for(adapter, runs={"test-report/default": {
        "executed_notebooks": [],
        "artifact_sha256": {"exports/old.tsv": hashlib.sha256(table).hexdigest()},
    }})
    exports = capture / "test-report" / "default" / "exports"
    exports.mkdir(parents=True)
    (exports / "old.tsv").write_bytes(table)
    monkeypatch.setattr(adapter, "saved_adapter", lambda root, data: SimpleNamespace(
        comparison_policy=adapter.comparison_policy,
        required_exports_for_run=lambda label: ("old.tsv", "new.tsv"),  # new.tsv has been required since
        _artifact_value=lambda path: None,
    ))
    monkeypatch.setattr(BaselineRunner, "verify", lambda self, path, **_: {"verified": True})

    adapter.verify(capture)  # an existing capture is held to what it recorded
    with pytest.raises(ValueError, match="Required artifact is missing or empty: new.tsv"):
        adapter.verify(capture, complete=True)  # a capture being made or accepted is held to the code's list


def test_a_capture_without_code_reads_its_declaration_from_the_executed_notebook(tmp_path):
    import nbformat
    live = SnapshotAdapter(make_project(tmp_path / "live"))
    capture = tmp_path / "capture"
    (capture / "project" / "config").mkdir(parents=True)
    (capture / "project" / "config" / "reports.toml").write_bytes((live.root / live.config).read_bytes())
    notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(
        "REPORT_STEM = 'Other_Report'", metadata={"tags": ["report-declaration"]})])
    folder = capture / "test-report" / "default" / "notebooks"
    folder.mkdir(parents=True)
    nbformat.write(notebook, folder / "novi_flock_data_analysis.ipynb")
    saved = SnapshotAdapter(capture / "project", read_defaults=False, capture=capture)
    assert saved.reports[0].slug == "Other_Report"
