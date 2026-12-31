"""How FlockData plugs into the library's storage and Google Drive modules, and that every command can open Drive."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from civic_notebook_tools.gdrive import gdrive_google
from civic_notebook_tools.storage.base import LocationError
from flock.commands import COMMANDS, DATA, main
from flock.publishing import PUBLISHING
from tests.publication_helpers import CONFIG, REPORT, make_folder, project, run  # noqa: F401  (project is a fixture)

ROOT = Path(__file__).resolve().parents[1]
# every module of this project that can open a location, or is run to do so
ENTRY_POINTS = ("flock.commands", "flock.compare", "flock.publish_cli", "flock.publishing", "flock.reproduce",
                "flock.runner", "flock.storage.bootstrap", "execute_report")


@pytest.mark.parametrize("module", ENTRY_POINTS)
def test_importing_an_entry_point_alone_lets_it_open_google_drive(module):
    """In a process of its own, so that nothing another test imported can have registered Drive for it."""
    check = f"""
import sys
sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / "scripts")!r}]
import {module}
from civic_notebook_tools.gdrive import GDriveStorage, gdrive
from civic_notebook_tools.storage import links, locations
for url in ("gdrive:abc", "https://drive.google.com/drive/folders/abc"):
    backend, ref = locations._backend(url)
    print(backend.__name__, ref)
print(links.folder_link(GDriveStorage(None, "abc")))
print(gdrive.help_repository == sys.modules["flock.storage.bootstrap"].REPOSITORY)
"""
    done = subprocess.run([sys.executable, "-c", check], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines() == ["civic_notebook_tools.gdrive.gdrive abc"] * 2 + [
        "https://drive.google.com/drive/folders/abc", "True"]


def test_the_sign_in_tasks_are_named_gdrive_login(monkeypatch, capsys):
    with pytest.raises(SystemExit):
        main(["gdrive-login", "--help"])
    assert capsys.readouterr().out.startswith("usage: gdrive-login [-h] [--write] [--print-token]")
    monkeypatch.setattr(gdrive_google, "credentials", lambda: SimpleNamespace(token="ya29.test"))
    assert main(["gdrive-login", "--print-token"]) == 0  # what `poe gdrive-token` runs
    assert capsys.readouterr().out == "ya29.test\n"


@pytest.mark.parametrize("group", ["publications", "data"])
def test_a_group_run_by_its_task_is_named_for_itself(group, capsys):
    with pytest.raises(SystemExit):
        main([group, "--help"])
    assert capsys.readouterr().out.startswith(f"usage: {group} [-h]")
    assert group in COMMANDS.groups


def test_a_publication_keeps_this_projects_generator_and_names_its_repository(project, tmp_path, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr("civic_notebook_tools.storage.cli.head_commit", lambda code_dir: "c0ffee1")
    monkeypatch.setattr("civic_notebook_tools.storage.cli.reproduce_warnings", lambda *args, **kwargs: [])
    assert run(project, "push") == 0
    record = json.loads((tmp_path / "published" / "official" / "publication.json").read_text())
    assert record["generator"] == "flock.storage/1"
    assert "raw.githubusercontent.com/SuspectClass/FlockAnalysis/c0ffee1/scripts/bootstrap.sh" in capsys.readouterr().out


def test_push_takes_the_reports_output_dir_and_not_a_newer_run(project, capsys, tmp_path):  # noqa: F811
    config = project / "config" / "reports.toml"
    config.write_text(CONFIG.replace('output_dir = "../exports/demo"', 'output_dir = "../exports/another-name"'))
    make_folder(tmp_path / "exports" / "runs" / "20261202T100000Z-bbbb" / "exports")
    assert run(project, "push") == 1
    assert "Nothing sealed to publish" in capsys.readouterr().err
    make_folder(tmp_path / "exports" / "another-name")
    assert run(project, "push") == 0
    assert str((tmp_path / "exports" / "another-name").resolve()) in capsys.readouterr().out
    assert run(project, "pull", "--from", "official", "--to", str(tmp_path / "pulled")) == 0
    assert (tmp_path / "pulled" / REPORT).is_file()


def test_data_goes_to_the_location_the_reports_location_names_or_the_one_given(project, capsys, tmp_path):  # noqa: F811
    config = project / "config" / "reports.toml"
    config.write_text(CONFIG.replace('report = "demo"\n', 'report = "demo"\ndata = "source"\n')
                      + '\n[locations.source]\nurl = "../published/source"\nmode = "update"\n')
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.csv").write_text("x\n")
    from civic_notebook_tools.provenance.run_manifest import file_digest
    make_folder(tmp_path / "exports" / "demo", manifest_extra={"inputs": {"a.csv": file_digest(tmp_path / "data" / "a.csv")}})
    at = ["--project-root", str(project), "--report", "demo"]
    assert DATA.main([*at, "push", "--yes"]) == 0
    assert (tmp_path / "published" / "source" / "a.csv").read_text() == "x\n"
    assert DATA.main([*at, "push", "--yes", "--to", str(tmp_path / "elsewhere")]) == 0
    assert (tmp_path / "elsewhere" / "a.csv").is_file()
    assert DATA.main([*at, "pull", "--to", str(tmp_path / "pulled-data")]) == 0
    assert (tmp_path / "pulled-data" / "a.csv").read_text() == "x\n"


def test_data_push_checks_the_table_of_input_sources_a_report_names(project, tmp_path, capsys):  # noqa: F811
    config = project / "config" / "reports.toml"
    config.write_text(CONFIG.replace("input_root", 'input_sources = "input_sources.csv"\ninput_root', 1))
    make_folder(tmp_path / "exports" / "demo", manifest_extra={"inputs": {"a.csv": "00"}})
    assert DATA.main(["--project-root", str(project), "--report", "demo", "push", "--to", str(tmp_path / "d"), "--yes"]) == 1
    assert "does not list input_sources.csv among its inputs" in capsys.readouterr().err


def git(root, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, check=True, capture_output=True)


def test_a_worktree_uses_the_main_checkouts_data_and_exports(tmp_path):
    """A path that starts with `..` is the main checkout's; any other relative location is the worktree's own."""
    main_checkout, worktree = tmp_path / "main" / "code", tmp_path / "elsewhere" / "worktree"
    (main_checkout / "config").mkdir(parents=True)
    (main_checkout / "config" / "reports.toml").write_text(CONFIG)
    (main_checkout / "pyproject.toml").write_text("")
    git(main_checkout, "init", "-q")
    git(main_checkout, "add", "-A")
    git(main_checkout, "commit", "-qm", "start")
    git(main_checkout, "worktree", "add", "-q", "--detach", str(worktree))
    bound = PUBLISHING.at(worktree)
    report, = bound.reports()
    assert bound.code_root == worktree.resolve()
    assert bound.data_directory(report) == (tmp_path / "main" / "data").resolve()
    assert bound.output_folder(report).resolve() == (tmp_path / "main" / "exports" / "demo").resolve()

    make_folder(tmp_path / "main" / "exports" / "demo")
    assert run(worktree, "push") == 0
    assert (tmp_path / "main" / "published" / "official" / "publication.json").is_file()
    assert run(worktree, "push", "--to", "./local") == 0
    assert (worktree / "local" / "publication.json").is_file()


def test_a_run_that_cannot_find_its_guide_publication_says_so_without_a_traceback(monkeypatch):
    spec = importlib.util.spec_from_file_location("execute_report", ROOT / "scripts" / "execute_report.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def refuse(**kwargs):
        raise LocationError("releases has no unused reservation for its next snapshot")

    monkeypatch.setattr(module, "execute", refuse)
    monkeypatch.setattr(sys, "argv", ["execute_report.py"])
    with pytest.raises(SystemExit) as stopped:
        module.main()
    assert str(stopped.value) == "error: releases has no unused reservation for its next snapshot"
