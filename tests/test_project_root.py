import subprocess
from pathlib import Path

import pytest

from flock.project_root import WorktreeError, find, main_checkout


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                   capture_output=True)


def checkout(tmp_path: Path) -> tuple[Path, Path]:
    """A repository with a project in it, and a linked worktree of it."""
    main = tmp_path / "FlockData" / "code"
    main.mkdir(parents=True)
    (main / "pyproject.toml").write_text("")
    git(main, "init", "-q")
    git(main, "add", ".")
    git(main, "commit", "-q", "-m", "x")
    worktree = main / ".claude" / "worktrees" / "feature"
    git(main, "worktree", "add", "-q", "-b", "feature", str(worktree))
    return main, worktree


def test_a_worktree_uses_the_main_checkout_without_anything_set(tmp_path):
    main, worktree = checkout(tmp_path)
    assert find(worktree, {}) == main.resolve() and main_checkout(worktree) == main.resolve()


def test_the_main_checkout_and_a_plain_folder_are_their_own_root_and_git_is_not_needed_for_a_worktree(
        tmp_path, monkeypatch):
    main, worktree = checkout(tmp_path)
    assert find(main, {}) == main.resolve()
    plain = tmp_path / "plain"
    plain.mkdir()
    assert find(plain, {}) == plain.resolve()
    (plain / ".git").mkdir()  # a normal clone: a folder, not a worktree's file
    assert find(plain, {}) == plain.resolve()
    monkeypatch.setenv("PATH", "")  # no git program: the worktree is read from its .git file
    assert find(worktree, {}) == main.resolve()


def test_a_worktree_whose_main_checkout_cannot_be_found_fails_saying_how_to_name_it(tmp_path):
    lost = tmp_path / "lost"
    lost.mkdir()
    (lost / ".git").write_text(f"gitdir: {tmp_path / 'gone' / '.git' / 'worktrees' / 'lost'}\n")
    with pytest.raises(WorktreeError, match=r"not a worktree of a repository; set NOTEBOOK_PROJECT_ROOT"):
        find(lost, {})
    (lost / ".git").write_text("not a worktree marker\n")
    with pytest.raises(WorktreeError, match='does not start with "gitdir:"'):
        find(lost, {})
    assert find(lost, {"NOTEBOOK_PROJECT_ROOT": str(tmp_path)}) == tmp_path.resolve()  # naming it still works


def test_the_variable_overrides_and_naming_the_checkout_itself_turns_detection_off(tmp_path):
    main, worktree = checkout(tmp_path)
    assert find(worktree, {"NOTEBOOK_PROJECT_ROOT": str(tmp_path)}) == tmp_path.resolve()
    assert find(worktree, {"NOTEBOOK_PROJECT_ROOT": str(worktree)}) == worktree.resolve()


def test_a_relative_input_folder_is_measured_from_the_project_root(monkeypatch, tmp_path):
    from flock import runner

    monkeypatch.setattr(runner, "PROJECT_ROOT", tmp_path / "main" / "code")
    assert runner.resolve_path(Path("../redacted-data")) == (tmp_path / "main" / "redacted-data").resolve()


def test_an_untracked_file_a_worktree_lacks_is_the_main_checkouts_and_its_own_copy_wins(tmp_path):
    from flock.project_root import shared_file

    main, worktree = checkout(tmp_path)
    (main / "config").mkdir()
    (worktree / "config").mkdir()
    wanted = worktree / "config" / "reports.local.toml"
    assert shared_file(wanted) == wanted  # neither has it
    (main / "config" / "reports.local.toml").write_text("main")
    assert shared_file(wanted) == (main / "config" / "reports.local.toml").resolve()
    wanted.write_text("own")
    assert shared_file(wanted) == wanted
    assert shared_file(main / "config" / "reports.local.toml") == main / "config" / "reports.local.toml"
