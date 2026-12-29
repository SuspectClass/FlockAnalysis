"""Sealing a report's exports writes the run manifest the template defines."""

import json
import subprocess

import pytest

from civic_notebook_tools.provenance.input_files import InputFiles
from civic_notebook_tools.provenance.run_manifest import COMPLETE, FAILED, MIXED, RUN, SCHEMA_VERSION, mark_mixed, read_manifest
from civic_notebook_tools.provenance.seal import absolute_paths, produced_files
from flock.seal import check_folder, output_folder, record_failure, seal_exports
from flock.template_snapshot.snapshot_adapter import SnapshotAdapter

CONFIG = """
[[reports]]
id = "demo"
source = "demo.py"
input_root = "../data"
output_dir = "../exports/demo"

[[reports]]
id = "demo-plain"
source = "demo.py"
input_root = "../data"
output_dir = "../exports/demo-plain"

[reports.parameters]
INCLUDE_COMMENTARY = false
"""
NOTEBOOK = """# %% tags=["report-declaration"]
REPORT_STEM = 'Demo'

# %% tags=["parameters"]
INCLUDE_COMMENTARY = True
REPRODUCE_PUBLICATION = ''
INPUT_DIR = '../data'
OUTPUT_DIR = '../exports/demo'
TEMPLATE_NOTEBOOK_PATH = ''
"""
ON, OFF = "demo/default", "demo-plain/default"  # the report with the notebook's defaults, and the one that changes one


def write_project(root, config=CONFIG):
    """The config (two reports sharing one notebook) and the notebook whose parameters cell holds the defaults."""
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "reports.toml").write_text(config)
    (root / "demo.py").write_text(NOTEBOOK)


def seal(adapter, label, exports, *patterns):
    """What a run does: the notebook reads its inputs through InputFiles (default: every CSV), then the run is sealed."""
    (exports / "manifest.json").unlink(missing_ok=True)  # a new run starts without the earlier run's manifest
    InputFiles(adapter.data_dir, exports).files(*(patterns or ("*.csv",)))
    return seal_exports(adapter, label, exports)


@pytest.fixture(autouse=True)
def environment_matches_the_lock(monkeypatch):
    """These tests are about the manifest, not about the packages installed where they run."""
    monkeypatch.setattr("civic_notebook_tools.provenance.lockcheck.drift", lambda lock, ignore=(): [])


@pytest.fixture
def project(tmp_path):
    """A project (code/), its data/, and the exports a run of the demo report left."""
    root = tmp_path / "code"
    write_project(root)
    (root / "poetry.lock").write_text('[[package]]\nname = "demo"\nversion = "1.0"\n')
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.csv").write_text("x\n1\n")
    out = tmp_path / "exports" / "demo"
    (out / "sub").mkdir(parents=True)
    (out / "report.md").write_text("hello")
    (out / "sub" / "t.tsv").write_text("t")
    (out / ".DS_Store").write_text("junk")
    adapter = SnapshotAdapter(root, "config/reports.toml")
    adapter.skip_git = True
    return adapter, out


def test_a_run_that_recorded_no_inputs_is_not_sealed(project):
    adapter, out = project
    with pytest.raises(RuntimeError, match="recorded no input files"):
        seal_exports(adapter, ON, out)
    InputFiles(adapter.data_dir, out).files("*.csv")
    (out / "manifest.json").write_text(json.dumps({"status": "unsealed", "inputs": {"/abs/a.csv": "0" * 64}}))
    with pytest.raises(ValueError, match="safe relative path"):
        seal_exports(adapter, ON, out)
    (out / "manifest.json").write_text(json.dumps({"status": "unsealed", "inputs": {"a.csv": "short"}}))
    with pytest.raises(ValueError, match="malformed"):
        seal_exports(adapter, ON, out)


def test_the_manifest_lists_only_the_inputs_the_notebook_read(project, tmp_path):
    adapter, out = project
    (tmp_path / "data" / "unread.csv").write_text("never opened\n")
    seal(adapter, ON, out, "a.csv")
    assert set(read_manifest(out)["inputs"]) == {"a.csv"}  # unread.csv is not an input, however close it is


def test_the_manifest_lists_every_file_and_the_inputs(project):
    adapter, out = project
    seal(adapter, ON, out)
    manifest = read_manifest(out)
    assert manifest["status"] == COMPLETE and manifest["kind"] == RUN
    assert manifest["schema_version"] == SCHEMA_VERSION == 3  # the readers of a published manifest depend on it
    assert set(manifest["artifacts"]) == {"report.md", "sub/t.tsv"}  # not the manifest, not .DS_Store
    assert set(manifest["inputs"]) == {"a.csv"}
    assert manifest["git"]["clean"] is None  # --no-git
    assert output_folder(adapter) == out.resolve()


def test_a_folder_that_matches_its_manifest_has_no_problems_and_each_difference_is_named(project):
    adapter, out = project
    seal(adapter, ON, out)
    assert check_folder(out) == []
    (out / "report.md").write_text("edited after it was sealed")
    (out / "sub" / "t.tsv").unlink()
    (out / "extra.txt").write_text("not in the manifest")
    assert check_folder(out) == ["missing: sub/t.tsv", "not listed in the manifest: extra.txt",
                                 "changed since it was hashed: report.md"]
    (out / "manifest.json").unlink()
    assert check_folder(out) == ["manifest.json is missing"]


def test_the_settings_are_the_reports_own(project):
    adapter, out = project
    seal(adapter, ON, out)
    assert read_manifest(out)["parameters"] == {"INCLUDE_COMMENTARY": True, "REPRODUCE_PUBLICATION": ""}
    seal(adapter, OFF, out)
    assert read_manifest(out)["parameters"] == {"INCLUDE_COMMENTARY": False, "REPRODUCE_PUBLICATION": ""}  # not the paths


def test_the_adapter_seals_when_a_report_finishes(project):
    adapter, out = project
    InputFiles(adapter.data_dir, out).files("*.csv")  # the notebook's reads
    adapter.finalize_exports(OFF, out)
    manifest = read_manifest(out)
    assert adapter.sealed_inputs[OFF] == manifest["inputs"]  # a capture takes its inputs from what each run read
    assert manifest["parameters"] == {"INCLUDE_COMMENTARY": False, "REPRODUCE_PUBLICATION": ""}
    assert manifest["report_id"] == "demo-plain"


def test_resealing_ignores_the_old_manifest(project):
    adapter, out = project
    seal(adapter, ON, out)
    seal(adapter, ON, out)
    assert "manifest.json" not in read_manifest(out)["artifacts"]


def test_a_later_writer_marks_the_folder_mixed(project):
    adapter, out = project
    seal(adapter, ON, out)
    mark_mixed(out, "extra file")
    assert read_manifest(out)["status"] == MIXED


def test_git_state_is_recorded(project):
    adapter, out = project
    root = adapter.root
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"],
                   cwd=root, check=True)
    adapter.skip_git = False
    seal(adapter, ON, out)
    git = read_manifest(out)["git"]
    assert git["commit"] and git["clean"] is False  # config and lock are untracked


def commit_everything(root):
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"],
                   cwd=root, check=True)


def test_the_git_state_is_the_one_the_run_started_from(project):
    adapter, out = project
    commit_everything(adapter.root)
    adapter.skip_git = False
    assert adapter.git_at_start()["clean"] is True  # read when the run starts...
    (adapter.root / "edited-during-the-run.txt").write_text("x")  # ...then the tree changes
    seal(adapter, ON, out)
    assert read_manifest(out)["git"]["clean"] is True  # the manifest keeps the state it started from


def test_an_unclean_tree_is_warned_about_once_however_many_reports_seal(project, capsys):
    adapter, out = project
    commit_everything(adapter.root)
    (adapter.root / "untracked.txt").write_text("x")
    adapter.skip_git = False
    adapter.git_at_start()
    for label in (ON, OFF):
        seal(adapter, label, out)
    assert capsys.readouterr().err.count("unclean working tree") == 1


def test_inputs_come_from_the_directory_the_run_read(project, tmp_path):
    adapter, out = project
    other = tmp_path / "other-data"
    other.mkdir()
    (other / "b.csv").write_text("different\n")
    adapter.configure_input_dir(other)
    seal(adapter, ON, out)
    assert set(read_manifest(out)["inputs"]) == {"b.csv"}


def test_a_worktree_seals_with_the_shared_project_roots_data(project, tmp_path, monkeypatch):
    main_adapter, out = project
    worktree = tmp_path / "elsewhere" / "worktree"
    write_project(worktree)
    monkeypatch.setenv("NOTEBOOK_PROJECT_ROOT", str(main_adapter.root))
    adapter = SnapshotAdapter(worktree, "config/reports.toml", "demo")
    adapter.skip_git = True
    assert output_folder(adapter) == out.resolve()  # the shared exports folder, not one beside the worktree
    seal(adapter, ON, out)
    assert set(read_manifest(out)["inputs"]) == {"a.csv"}


def test_the_toolchain_and_environment_are_recorded(project, monkeypatch):
    adapter, out = project
    monkeypatch.setattr(adapter, "external_version", lambda executable, *args: f"{executable} 9.9")
    seal(adapter, ON, out)
    manifest = read_manifest(out)
    assert manifest["pandoc"] == "pandoc 9.9" and manifest["python"]
    assert "packages" not in manifest  # the lockfile, which the run matched, says which versions ran
    assert manifest["environment_matches_lock"] is True and manifest["lock_sha256"]


def test_sealing_refuses_when_the_environment_has_drifted_from_the_lock(project, monkeypatch):
    adapter, out = project
    monkeypatch.setattr("civic_notebook_tools.provenance.lockcheck.drift", lambda lock, ignore=(): ["pandas 9.9 is installed, the lock has 2.3"])
    with pytest.raises(RuntimeError, match=r"(?s)does not match poetry.lock.*pandas 9.9"):
        seal(adapter, ON, out)
    assert (read_manifest(out) or {}).get("status") != COMPLETE  # nothing sealed (only the notebook's partial record)


def test_without_a_lockfile_there_is_nothing_to_check(project):
    adapter, out = project
    (adapter.root / "poetry.lock").unlink()
    seal(adapter, ON, out)
    manifest = read_manifest(out)
    assert manifest["environment_matches_lock"] is None and manifest["lock_sha256"] is None


def test_inputs_under_an_unredacted_directory_are_recorded(project, tmp_path):
    adapter, out = project
    seal(adapter, ON, out)
    assert read_manifest(out)["unredacted_inputs"] == []
    (tmp_path / "data" / ".unredacted").write_text("do not publish")
    seal(adapter, ON, out)
    assert read_manifest(out)["unredacted_inputs"] == ["a.csv"]


def test_absolute_paths_are_found_and_refused(project, monkeypatch):
    adapter, out = project
    assert absolute_paths({"a": ["/x/y", "ok"], "b": {"c": "C:\\x"}}) == ["/a/0", "/b/c"]
    monkeypatch.setattr("civic_notebook_tools.provenance.seal.produced_files", lambda directory, **kwargs: {"/etc/passwd": "0"})
    with pytest.raises(ValueError, match="absolute paths"):
        seal(adapter, ON, out)
    assert (read_manifest(out) or {}).get("status") != COMPLETE  # nothing sealed (only the notebook's partial record)


def test_produced_files_skips_the_manifest_junk_and_failed_runs(tmp_path):
    (tmp_path / "failed-run").mkdir()
    for name in ("a.md", "manifest.json", ".DS_Store", "failed-run/executed.ipynb"):
        (tmp_path / name).write_text("x")
    assert set(produced_files(tmp_path)) == {"a.md"}


def test_a_failed_run_keeps_the_earlier_manifest_and_marks_it_failed(project):
    adapter, out = project
    seal(adapter, ON, out)
    record_failure(out, RuntimeError("a cell raised"))
    failed = read_manifest(out)
    assert failed["status"] == FAILED
    assert set(failed["failure"]) == {"run_id", "error_type", "message", "at"}  # the template's failure shape
    assert failed["failure"]["error_type"] == "RuntimeError" and failed["failure"]["message"] == "a cell raised"
    assert failed["artifacts"]  # the earlier record is kept
    seal(adapter, ON, out)  # a later run succeeded
    sealed = read_manifest(out)
    assert sealed["status"] == COMPLETE and "failure" not in sealed


def test_a_failure_in_a_folder_with_no_manifest_leaves_a_failed_one(tmp_path):
    folder = tmp_path / "new-exports"
    record_failure(folder, ValueError("no inputs"))
    manifest = read_manifest(folder)
    assert manifest["status"] == FAILED and manifest["failure"]["error_type"] == "ValueError"


def test_the_manifest_is_valid_json_with_no_temporary_files_left(project):
    adapter, out = project
    seal(adapter, ON, out)
    json.loads((out / "manifest.json").read_text())
    assert not [p for p in out.iterdir() if p.name.startswith(".manifest-")]
