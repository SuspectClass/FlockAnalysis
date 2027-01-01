"""Fixtures shared by every test."""

import hashlib
import os

import pytest


@pytest.fixture(autouse=True)
def _no_inherited_git_environment(monkeypatch):
    """Keep tests from acting on the repository that is running them.

    Git exports GIT_DIR and related variables to hooks. Tests that create throwaway
    repositories run git in a temporary directory, and with those variables set that git
    would operate on the real repository instead: `git add -A` rewrote its index when the
    suite ran from the pre-push hook. Removing every GIT_* variable makes each test see
    only the repository it builds itself.
    """
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def _no_inherited_project_root(monkeypatch):
    """Keep tests from reading the data of the checkout that is running them.

    Left set, it points tests that build their own project at the real data. A test that needs it
    sets it itself. (A worktree finds its main checkout from Git; tests build their own projects,
    which are not worktrees.)
    """
    monkeypatch.delenv("NOTEBOOK_PROJECT_ROOT", raising=False)


@pytest.fixture(autouse=True)
def _no_inherited_guide_location(monkeypatch):
    """A run looks up the guide's publication in the checkout's config, which may name a Google Drive folder; tests
    that run the report give it themselves (or test the lookup directly)."""
    monkeypatch.setattr("civic_notebook_tools.runner.runner.guide_publication", lambda *args: "")


@pytest.fixture
def adapter(tmp_path):
    """A snapshot adapter for a small throwaway project with two reports that share a notebook."""
    from flock.snapshot_adapter import SnapshotAdapter
    from tests.test_seal import write_project

    root = tmp_path / "code"
    write_project(root)
    return SnapshotAdapter(root, "config/reports.toml")


def write_input_sources(root, names):
    """The source table a run of the tracked Novi reports needs, with a row for each named input under `root`."""
    rows = [f'{name},made by hand for this test,{hashlib.sha256((root / name).read_bytes()).hexdigest()}'
            for name in names]
    (root / 'input_sources.csv').write_text('\n'.join(['source_file,capture_basis,sha256', *rows]) + '\n')
