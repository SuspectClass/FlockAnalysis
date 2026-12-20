"""The project-independent snapshot behavior must not depend on the report registry."""
import ast
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from flock.template_snapshot import snapshot_base
from flock.template_snapshot.baseline_runner import BaselineRunner
from flock.template_snapshot.snapshot_base import describe_input_changes, parse_snapshot_settings, relative_name


def test_snapshot_base_imports_only_the_copied_runner_and_git_provenance():
    tree = ast.parse(Path(snapshot_base.__file__).read_text())
    package_imports = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.level}
    assert package_imports == {"baseline_runner", "git_provenance"}


def test_settings_default_to_ordered_pixels_and_no_cleanup():
    assert parse_snapshot_settings({}) == ({"png": "pixels", "tsv": "ordered"}, False, 5)


def test_settings_split_retention_from_comparison_policy():
    policy, enabled, keep = parse_snapshot_settings({"tsv": "unordered", "cleanup": {"enabled": True, "keep_newest": 3}})
    assert (policy, enabled, keep) == ({"png": "pixels", "tsv": "unordered"}, True, 3)


@pytest.mark.parametrize("table", [
    {"png": "jpeg"}, {"extra": 1}, {"cleanup": {"keep": 3}}, {"cleanup": {"keep_newest": -1}},
    {"cleanup": {"keep_newest": True}}, {"cleanup": {"enabled": "yes"}},
])
def test_invalid_settings_are_rejected(table):
    with pytest.raises(ValueError):
        parse_snapshot_settings(table)


@pytest.mark.parametrize("name", ["../escape", "/absolute", "a/../b", "a\\b", ""])
def test_manifest_names_must_stay_inside_the_capture(name):
    with pytest.raises(ValueError):
        relative_name(name)


def test_describe_input_changes_names_added_removed_and_changed_files():
    assert describe_input_changes({"a": "1", "b": "1", "c": "1"}, {"a": "1", "b": "2", "d": "1"}) == [
        "b (changed)", "c (removed)", "d (added)"]
    assert describe_input_changes(None, None) == []


# --- cleanup ---------------------------------------------------------------

def make_captures(root, names_oldest_first, manifest="{}"):
    """Capture dirs whose manifest mtimes increase in the given order."""
    for age, name in enumerate(names_oldest_first):
        capture = root / name
        capture.mkdir(parents=True)
        (capture / "manifest.json").write_text(manifest)
        (capture / "executed.ipynb").write_text("notebook")
        os.utime(capture / "manifest.json", (1_000_000 + age, 1_000_000 + age))
    return root


def run_cleanup(root, **kwargs):
    return BaselineRunner.cleanup(SimpleNamespace(_baseline_root=lambda: root), **kwargs)


def test_cleanup_never_reads_manifest_contents(tmp_path):
    # Old or malformed manifests (not JSON, no captured_at_utc, no inputs) must not abort cleanup.
    make_captures(tmp_path, ["a", "b", "c"], manifest="not json")
    (tmp_path / "b" / "manifest.json").write_text("{}")
    os.utime(tmp_path / "b" / "manifest.json", (1_000_001, 1_000_001))
    result = run_cleanup(tmp_path, keep=1, dry_run=False)
    assert {Path(p).name for p in result["removed"]} == {"a", "b"}
    assert not (tmp_path / "a").exists() and (tmp_path / "c").exists()


def test_order_is_the_manifests_modification_time_not_its_name(tmp_path):
    make_captures(tmp_path, ["z-older", "a-newer"])
    assert run_cleanup(tmp_path, keep=1)["removed"] == [str(tmp_path / "z-older")]


def test_dry_run_deletes_nothing(tmp_path):
    make_captures(tmp_path, ["old", "new"])
    assert run_cleanup(tmp_path, keep=1)["removed"] == [str(tmp_path / "old")]
    assert (tmp_path / "old").exists()


def test_cleanup_protects_accepted_and_latest_targets_beyond_keep(tmp_path):
    make_captures(tmp_path, ["oldest", "mid", "new"])
    (tmp_path / "accepted").symlink_to("oldest")
    result = run_cleanup(tmp_path, keep=1)
    assert result["removed"] == [str(tmp_path / "mid")]
    assert result["kept_because"][str(tmp_path / "oldest")] == "target of the accepted link"


def test_every_reason_a_capture_is_kept_is_reported(tmp_path):
    make_captures(tmp_path, ["old", "new"])
    (tmp_path / "accepted").symlink_to("new")
    (tmp_path / "latest").symlink_to("new")
    result = run_cleanup(tmp_path, keep=1, protect=(tmp_path / "new" / "executed.ipynb",))  # a path inside the capture
    assert result["kept_because"] == {
        str(tmp_path / "new"): "named on the command line; target of the accepted and latest links; one of the newest 1"}
    assert result["removed"] == [str(tmp_path / "old")]


def test_directories_without_a_manifest_are_reported_and_left_alone(tmp_path):
    make_captures(tmp_path, ["a"])
    (tmp_path / "unfinished").mkdir()
    (tmp_path / ".snapshot-work-abc").mkdir()  # a capture in progress: neither counted nor listed
    result = run_cleanup(tmp_path, keep=0, dry_run=False)
    assert result["without_manifest"] == [str(tmp_path / "unfinished")]
    assert (tmp_path / "unfinished").exists() and (tmp_path / ".snapshot-work-abc").exists()


def test_cleanup_without_stray_dirs_has_no_without_manifest_key_and_missing_root_is_noop(tmp_path):
    make_captures(tmp_path, ["a"])
    assert "without_manifest" not in run_cleanup(tmp_path)
    assert run_cleanup(tmp_path / "missing") == {"dry_run": True, "kept": [], "removed": []}


def test_cleanup_rejects_negative_keep(tmp_path):
    with pytest.raises(ValueError):
        run_cleanup(tmp_path, keep=-1)


def test_a_new_capture_needs_every_required_export_but_an_existing_one_only_those_it_recorded():
    from flock.template_snapshot.baseline_runner import exports_to_check
    record = {"artifact_sha256": {"exports/a.tsv": "x", "notebooks/n.ipynb": "y"}}
    assert exports_to_check(record, ("a.tsv", "b.tsv"), True) == ("a.tsv", "b.tsv")
    assert exports_to_check(record, ("a.tsv", "b.tsv"), False) == ("a.tsv",)
