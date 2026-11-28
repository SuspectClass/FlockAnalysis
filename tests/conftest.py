"""Fixtures shared by every test."""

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
