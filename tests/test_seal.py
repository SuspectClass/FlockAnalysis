"""Sealing an export folder writes the run manifest the template defines."""

import json
import subprocess

import pytest

from flock.run_manifest import COMPLETE, FAILED, MIXED, mark_mixed, read_manifest
from flock.seal import record_failure, seal

CONFIG = """
[[reports]]
id = "demo"
source = "demo.py"
slug = "Demo"
title = "Demo"
input_root = "../data"
inputs = ["*.csv"]

[reports.parameters]
OUTPUT_DIR = "../exports/demo"
"""


@pytest.fixture(autouse=True)
def environment_matches_the_lock(monkeypatch):
    """These tests are about the manifest, not about the packages installed where they run."""
    monkeypatch.setattr("flock.seal.drift", lambda lock: [])


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "code"
    (root / "config").mkdir(parents=True)
    (root / "config" / "reports.toml").write_text(CONFIG)
    (root / "poetry.lock").write_text('[[package]]\nname = "demo"\nversion = "1.0"\n')
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.csv").write_text("x\n1\n")
    out = tmp_path / "exports" / "demo"
    (out / "sub").mkdir(parents=True)
    (out / "report.md").write_text("hello")
    (out / "sub" / "t.tsv").write_text("t")
    (out / ".DS_Store").write_text("junk")
    (out / "run_manifest.json").write_text(json.dumps({"parameters": {"INCLUDE_COMMENTARY": False}}))  # the notebook's record
    return root, out


def test_seal_lists_every_file_and_the_inputs(project):
    root, out = project
    assert seal(root, report_id="demo", skip_git=True) == out
    manifest = read_manifest(out)
    assert manifest["status"] == COMPLETE
    assert set(manifest["artifacts"]) == {"report.md", "sub/t.tsv", "run_manifest.json"}
    assert set(manifest["inputs"]) == {"a.csv"}
    assert manifest["git"]["clean"] is None  # --no-git


def test_resealing_ignores_the_old_manifest(project):
    root, out = project
    seal(root, report_id="demo", skip_git=True)
    seal(root, report_id="demo", skip_git=True)
    assert "manifest.json" not in read_manifest(out)["artifacts"]


def test_a_later_writer_marks_the_folder_mixed(project):
    root, out = project
    seal(root, report_id="demo", skip_git=True)
    mark_mixed(out, "extra file")
    assert read_manifest(out)["status"] == MIXED


def test_git_state_is_recorded(project):
    root, out = project
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"],
                   cwd=root, check=True)
    seal(root, report_id="demo")
    git = read_manifest(out)["git"]
    assert git["commit"] and git["clean"] is False  # config and lock are untracked


def test_missing_output_folder_is_an_error(project):
    root, out = project
    for path in sorted(out.rglob("*"), reverse=True):
        path.unlink() if path.is_file() else path.rmdir()
    out.rmdir()
    with pytest.raises(FileNotFoundError):
        seal(root, report_id="demo", skip_git=True)


def test_a_worktree_seals_the_shared_exports_folder(project, tmp_path, monkeypatch):
    main_code, out = project
    worktree = tmp_path / "elsewhere" / "worktree"
    (worktree / "config").mkdir(parents=True)
    (worktree / "config" / "reports.toml").write_text(CONFIG)
    monkeypatch.setenv("NOTEBOOK_PROJECT_ROOT", str(main_code))
    assert seal(worktree, report_id="demo", skip_git=True) == out
    assert set(read_manifest(out)["inputs"]) == {"a.csv"}


def test_inputs_come_from_the_directory_the_run_read(project, tmp_path):
    root, out = project
    other = tmp_path / "other-data"
    other.mkdir()
    (other / "b.csv").write_text("different\n")
    seal(root, report_id="demo", input_dir=other, skip_git=True)
    manifest = read_manifest(out)
    assert set(manifest["inputs"]) == {"b.csv"}
    assert manifest["inputs"]["b.csv"] != ""


def test_a_failed_run_keeps_the_earlier_manifest_and_marks_it_failed(project):
    root, out = project
    seal(root, report_id="demo", skip_git=True)
    record_failure(out, RuntimeError("a cell raised"))
    failed = read_manifest(out)
    assert failed["status"] == FAILED
    assert set(failed["failure"]) == {"run_id", "error_type", "message", "at"}  # the template's failure shape
    assert failed["failure"]["error_type"] == "RuntimeError" and failed["failure"]["message"] == "a cell raised"
    assert failed["artifacts"]  # the earlier record is kept
    seal(root, report_id="demo", skip_git=True)  # a later run succeeded
    sealed = read_manifest(out)
    assert sealed["status"] == COMPLETE and "failure" not in sealed


def test_a_failure_in_a_folder_with_no_manifest_leaves_a_failed_one(tmp_path):
    folder = tmp_path / "new-exports"
    record_failure(folder, ValueError("no inputs"))
    manifest = read_manifest(folder)
    assert manifest["status"] == FAILED and manifest["failure"]["error_type"] == "ValueError"


def test_sealing_what_a_run_published_lists_exactly_those_files(project):
    root, out = project
    (out / "other.txt").write_text("not from the run")
    published = {"report.md": "x", "run_manifest.json": "y"}
    seal(root, report_id="demo", skip_git=True, produced=published)
    manifest = read_manifest(out)
    assert manifest["artifacts"] == published
    assert manifest["status"] == "mixed"  # sub/t.tsv and other.txt are not from the run
    assert "sub/t.tsv" in manifest["mixed_reason"] and "other.txt" in manifest["mixed_reason"]
    assert ".DS_Store" not in manifest["mixed_reason"]


def test_a_folder_holding_only_what_the_run_published_is_complete(project):
    root, out = project
    published = {name: "x" for name in ("report.md", "sub/t.tsv", "run_manifest.json")}
    seal(root, report_id="demo", skip_git=True, produced=published)
    manifest = read_manifest(out)
    assert manifest["status"] == COMPLETE and "mixed_reason" not in manifest


def test_the_settings_the_notebook_ran_with_are_recorded(project):
    root, out = project
    seal(root, report_id="demo", skip_git=True)
    assert read_manifest(out)["parameters"] == {"INCLUDE_COMMENTARY": False}


def test_a_folder_whose_settings_are_unknown_is_not_sealed(project):
    root, out = project
    (out / "run_manifest.json").write_text(json.dumps({"executed_at_utc": "x"}))  # an older notebook's record
    with pytest.raises(ValueError, match="does not record the run's settings"):
        seal(root, report_id="demo", skip_git=True)
    (out / "run_manifest.json").unlink()
    with pytest.raises(ValueError, match="settings of its run are unknown"):
        seal(root, report_id="demo", skip_git=True)
    assert not (out / "manifest.json").exists()


@pytest.mark.parametrize("text", ['{"parameters": ', "[1, 2]", "null", '"text"'])
def test_a_damaged_or_non_object_record_gets_the_same_clear_error(project, text):
    root, out = project
    (out / "run_manifest.json").write_text(text)
    with pytest.raises(ValueError, match="run the report again"):
        seal(root, report_id="demo", skip_git=True)


def test_a_matching_environment_is_recorded(project):
    root, out = project
    seal(root, report_id="demo", skip_git=True)
    assert read_manifest(out)["environment_matches_lock"] is True


def test_seal_refuses_when_the_environment_has_drifted_from_the_lock(project, monkeypatch):
    root, out = project
    monkeypatch.setattr("flock.seal.drift", lambda lock: ["pandas 9.9 is installed, the lock has 2.3"])
    with pytest.raises(RuntimeError, match=r"(?s)does not match poetry.lock.*pandas 9.9"):
        seal(root, report_id="demo", skip_git=True)
    assert not (out / "manifest.json").exists()


def test_without_a_lockfile_there_is_nothing_to_check(project):
    root, out = project
    (root / "poetry.lock").unlink()
    seal(root, report_id="demo", skip_git=True)
    manifest = read_manifest(out)
    assert manifest["environment_matches_lock"] is None and manifest["lock_sha256"] is None


def test_inputs_under_an_unredacted_directory_are_recorded(project):
    root, out = project
    (root.parent / "data" / ".unredacted").write_text("do not publish")
    seal(root, report_id="demo", skip_git=True)
    assert read_manifest(out)["unredacted_inputs"] == ["a.csv"]


def test_no_unredacted_inputs_is_recorded_as_an_empty_list(project):
    root, out = project
    seal(root, report_id="demo", skip_git=True)
    assert read_manifest(out)["unredacted_inputs"] == []


def test_absolute_paths_are_found_and_refused(project, monkeypatch):
    from flock import seal as seal_module

    assert seal_module.absolute_paths({"a": ["/x/y", "ok"], "b": {"c": "C:\\x"}}) == ["/a/0", "/b/c"]
    root, out = project
    monkeypatch.setattr(seal_module, "produced_files", lambda directory: {"/etc/passwd": "0"})
    with pytest.raises(ValueError, match="absolute paths"):
        seal(root, report_id="demo", skip_git=True)
    assert not (out / "manifest.json").exists()
