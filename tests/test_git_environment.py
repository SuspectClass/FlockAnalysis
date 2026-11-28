"""Tests must not act on the repository that is running them.

Git exports GIT_DIR (and related variables) to hooks. A test that builds a throwaway
repository would then run `git add` and `git commit` against the real one: from the
pre-push hook it rewrote the index of the checkout being pushed.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
# A test that creates its own repository and runs git in it.
CREATES_A_REPOSITORY = (
    "tests/test_snapshot_adapter.py::test_git_provenance_records_commit_cleanliness_and_changed_names"
)


def test_tests_ignore_git_variables_inherited_from_a_hook(tmp_path):
    decoy = tmp_path / "decoy"
    subprocess.run(["git", "init", "-q", str(decoy)], check=True)
    env = {**os.environ, "GIT_DIR": str(decoy / ".git")}  # what a hook would hand to the tests

    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", CREATES_A_REPOSITORY],
                         cwd=REPO, env=env, capture_output=True, text=True)

    assert run.returncode == 0, run.stdout + run.stderr
    # Nothing was committed or staged in the repository the variable pointed at.
    clean = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    head = subprocess.run(["git", "--git-dir", str(decoy / ".git"), "rev-parse", "--verify", "-q", "HEAD"],
                          env=clean, capture_output=True, text=True)
    assert head.returncode != 0, "the test run committed into the repository GIT_DIR pointed at"
    staged = subprocess.run(["git", "--git-dir", str(decoy / ".git"), "ls-files"],
                            env=clean, capture_output=True, text=True)
    assert staged.stdout == "", "the test run staged files in the repository GIT_DIR pointed at"
