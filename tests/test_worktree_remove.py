import os
import stat
import subprocess
from pathlib import Path

import pytest

from flock import worktree_remove as wr


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(['git', '-C', str(cwd), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path):
    main = tmp_path / 'main'
    main.mkdir()
    git(main, 'init', '-q', '-b', 'main')
    git(main, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'init')
    work = main / '.claude' / 'worktrees' / 'work'
    git(main, 'worktree', 'add', '-q', str(work), '-b', 'work')
    return main.resolve(), work.resolve()


class FakePoetry:
    def __init__(self, result=wr.Result(0, 'Deleted virtualenv: /venvs/work-env')):
        self.result, self.calls, self.log = result, [], None

    def __call__(self, arguments, cwd):
        self.calls.append((arguments, cwd))
        if self.log is not None:
            self.log.append('poetry')
        return self.result


def logging_git(log):
    def run(arguments, cwd):
        if arguments[:2] == ['worktree', 'remove']:
            log.append('git-worktree-remove')
        return wr.run_git(arguments, cwd)
    return run


def test_refuses_the_main_checkout(repo):
    main, _ = repo
    poetry = FakePoetry()
    with pytest.raises(wr.RefusedError, match='main checkout'):
        wr.remove(str(main), main, poetry=poetry)
    assert poetry.calls == []


def test_refuses_a_folder_that_is_not_a_worktree(repo, tmp_path):
    main, _ = repo
    (tmp_path / 'other').mkdir()
    poetry = FakePoetry()
    with pytest.raises(wr.RefusedError, match='not a linked worktree'):
        wr.remove(str(tmp_path / 'other'), main, poetry=poetry)
    assert poetry.calls == [] and (tmp_path / 'other').is_dir()


def test_refuses_outside_a_git_repository(tmp_path):
    with pytest.raises(wr.RefusedError, match='Not inside a Git repository'):
        wr.remove('work', tmp_path, poetry=FakePoetry())


def test_refuses_from_inside_the_target(repo):
    main, work = repo
    (work / 'sub').mkdir()
    poetry = FakePoetry()
    for cwd in (work, work / 'sub'):
        with pytest.raises(wr.RefusedError, match='inside'):
            wr.remove(str(work), cwd, poetry=poetry)
    assert poetry.calls == [] and work.is_dir()


def test_dirty_worktree_is_refused_before_the_environment_is_touched(repo):
    main, work = repo
    (work / 'new.txt').write_text('untracked')
    poetry = FakePoetry()
    with pytest.raises(wr.RefusedError, match='uncommitted'):
        wr.remove('work', main, poetry=poetry)
    assert poetry.calls == [] and work.is_dir()


def test_force_removes_a_dirty_worktree(repo):
    main, work = repo
    (work / 'new.txt').write_text('untracked')
    wr.remove('work', main, force=True, poetry=FakePoetry())
    assert not work.exists()


def test_environment_is_removed_before_the_worktree(repo):
    main, work = repo
    log: list[str] = []
    poetry = FakePoetry()
    poetry.log = log
    wr.remove('work', main, git=logging_git(log), poetry=poetry)
    assert log == ['poetry', 'git-worktree-remove']
    assert poetry.calls == [(['env', 'remove', '--all'], work)]
    assert not work.exists()


def test_an_absolute_path_works_from_any_directory_in_the_repository(repo):
    main, work = repo
    wr.remove(str(work), main, poetry=FakePoetry())
    assert not work.exists()


def test_no_environment_is_fine(repo, capsys):
    main, work = repo
    wr.remove('work', main, poetry=FakePoetry(wr.Result(0, '')))
    assert not work.exists()
    assert 'No Poetry environment' in capsys.readouterr().out


def test_poetry_failure_stops_before_the_worktree_is_removed(repo):
    main, work = repo
    with pytest.raises(wr.RefusedError, match='poetry env remove failed'):
        wr.remove('work', main, poetry=FakePoetry(wr.Result(127, 'poetry was not found on PATH')))
    assert work.is_dir()


def test_branch_is_kept_by_default(repo, capsys):
    main, _ = repo
    wr.remove('work', main, poetry=FakePoetry())
    assert 'work' in git(main, 'branch')
    assert 'Kept branch work' in capsys.readouterr().out


def test_delete_branch_deletes_a_merged_branch(repo):
    main, _ = repo
    wr.remove('work', main, delete_branch=True, poetry=FakePoetry())
    assert 'work' not in git(main, 'branch')


def test_delete_branch_keeps_an_unmerged_branch(repo, capsys):
    main, work = repo
    git(work, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'unmerged')
    wr.remove('work', main, delete_branch=True, poetry=FakePoetry())
    assert not work.exists() and 'work' in git(main, 'branch')
    assert 'Kept branch work' in capsys.readouterr().out


def test_poetry_subprocess_does_not_see_the_active_environment(repo, tmp_path, monkeypatch):
    main, work = repo
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    seen = tmp_path / 'seen.txt'
    script = bin_dir / 'poetry'
    script.write_text(f'#!/bin/sh\necho "VIRTUAL_ENV=${{VIRTUAL_ENV-unset}} CONDA_PREFIX=${{CONDA_PREFIX-unset}}" > {seen}\n'
                      'echo Deleted virtualenv: fake\n')
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv('PATH', f'{bin_dir}{os.pathsep}{os.environ["PATH"]}')
    monkeypatch.setenv('VIRTUAL_ENV', '/some/active/env')
    monkeypatch.setenv('CONDA_PREFIX', '/some/conda')
    wr.remove('work', main)
    assert seen.read_text().strip() == 'VIRTUAL_ENV=unset CONDA_PREFIX=unset'
    assert not work.exists()
