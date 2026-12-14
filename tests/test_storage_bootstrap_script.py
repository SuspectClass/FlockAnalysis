"""The standalone script that reproduces a published run from nothing (`bootstrap_script`)."""

import io
import json
import subprocess
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

from flock.storage import LocalStorage, publish
from flock.storage.base import sha256_hex
from flock.storage.bootstrap_script import main
from flock.storage.data import plan_data, publish_data
from tests.test_storage_publication import make_folder

POINTER = {"url": "gdrive:data-folder", "record_id": "data-publication.json"}
URL = "fake:{id}"


def git(repo, *args):
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo,
                          capture_output=True, text=True, check=True)
    return done.stdout.strip()


HELP = "https://github.com/SuspectClass/FlockAnalysis/blob/main/README.md#a-folder-that-is-not-shared-publicly"


@pytest.fixture
def world(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "pyproject.toml").write_text('[tool.poe.tasks]\nreproduce = "python -m flock.reproduce run"\n')
    git(repo, "init", "-q")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "the code")
    commit = git(repo, "rev-parse", "HEAD")

    data = tmp_path / "data"
    data.mkdir()
    (data / "a.csv").write_text("a,1\n")
    data_store = LocalStorage(tmp_path / "data-location")
    publish_data(plan_data(data, [data / "a.csv"]), data_store, report="demo")

    folder = make_folder(tmp_path / "run", manifest_extra={
        "git": {"commit": commit, "clean": True}, "inputs": {"a.csv": sha256_hex(b"a,1\n")}})
    store = LocalStorage(tmp_path / "location")
    publish(folder, store, git_remote=str(repo), data=POINTER)
    drive = {e.path: store.read(e.path) for e in store.entries()}
    drive.update({e.path: data_store.read(e.path) for e in data_store.entries()})  # ids are paths here
    return SimpleNamespace(repo=repo, commit=commit, drive=drive, tmp=tmp_path, store=store,
                           data_store=data_store, calls=[], envs=[], requested=[], tokens=[])


def run_script(world, *argv, tools=("git", "poetry", "pandoc"), drive=None, environment=None, private=None,
               reproduce_status=0, runs=(), labelled=False):
    """`private` is the access token that unlocks the fake Drive's files; without it they are not shared."""
    drive = world.drive if drive is None else drive

    def opener(url, token):
        world.tokens.append(token)
        file_id = url.removeprefix("fake:").removeprefix("api:")
        world.requested.append(file_id)
        shared = private is None or (token == private and url.startswith("api:"))
        if file_id not in drive or not shared:
            raise urllib.error.HTTPError(url, 403 if file_id in drive else 404, "no", None, None)  # type: ignore[arg-type]
        return io.BytesIO(drive[file_id])

    def run(command, cwd=None, env=None):
        world.calls.append(command)
        if env is not None:
            world.envs.append((command[:2], env))
        if command[0] == "git":
            return subprocess.run(command, cwd=cwd, capture_output=True, text=True)
        if command[:3] == ["poetry", "run", "poe"]:
            if labelled:  # code new enough that its own `poe reproduce` prints the closing lines
                (Path(cwd) / "flock").mkdir(exist_ok=True)
                (Path(cwd) / "flock" / "labels.py").write_text("")
            for name in runs:  # the run folders `poe reproduce` writes
                (Path(cwd).parent / "exports" / "novi-runs" / name / "exports").mkdir(parents=True)
            return subprocess.CompletedProcess(command, reproduce_status)
        return subprocess.CompletedProcess(command, 0)

    return main(list(argv), publication_id="publication.json", url=URL, api_url="api:{id}", opener=opener, run=run,
                which=lambda name: f"/bin/{name}" if name in tools else None, environment=environment or {})


def test_it_fetches_the_run_its_code_and_its_data_then_reruns_it(world, capsys):
    into = world.tmp / "work"
    assert run_script(world, "--into", str(into)) == 0
    assert (into / "published" / "manifest.json").is_file() and (into / "published" / "publication.json").is_file()
    assert (into / "data" / "a.csv").read_bytes() == b"a,1\n"
    assert git(into / "code", "rev-parse", "HEAD") == world.commit
    assert ["poetry", "sync"] in world.calls
    assert world.calls[-1] == ["poetry", "run", "poe", "reproduce", str(into / "published")]
    assert "data-publication.json" in world.requested and "publication.json" in world.requested


def test_no_run_sets_everything_up_and_says_where_it_is(world, capsys):
    into = world.tmp / "work"
    assert run_script(world, "--into", str(into), "--no-run") == 0
    assert ["poetry", "sync"] in world.calls and world.calls[-1] != ["poetry", "run", "poe", "reproduce", str(into / "published")]
    out = capsys.readouterr().out.rstrip()
    assert out.endswith("\n".join((f"Setup successful\nFolder:               {into.resolve()}",
                                    f"Code:                 {(into / 'code').resolve()}",
                                    f"Data:                 {(into / 'data').resolve()}",
                                    f"Exports (published):  {(into / 'published').resolve()}")))


def test_a_folder_that_is_not_empty_or_missing_tools_stop_before_any_download(world, capsys):
    (world.tmp / "work").mkdir()
    (world.tmp / "work" / "keep.txt").write_text("mine")
    assert run_script(world, "--into", str(world.tmp / "work")) == 1
    assert "is not empty" in capsys.readouterr().err
    assert run_script(world, "--into", str(world.tmp / "new"), tools=("git",)) == 1
    err = capsys.readouterr().err
    assert "poetry: https://python-poetry.org" in err and "pandoc: https://pandoc.org" in err and "git:" not in err
    assert world.requested == [] and not (world.tmp / "new").exists()


def test_a_folder_that_needs_signing_in_says_so(world, capsys):
    assert run_script(world, "--into", str(world.tmp / "work"), drive={}) == 1
    err = capsys.readouterr().err
    assert "error: Can't read the published data: Google asked for a sign-in." in err and HELP in err
    assert not (world.tmp / "work" / "code").exists()


def test_a_private_data_folder_is_found_before_the_published_run_is_downloaded(world, capsys):
    drive = {name: content for name, content in world.drive.items() if name != "data-publication.json"}
    assert run_script(world, "--into", str(world.tmp / "work"), drive=drive) == 1
    assert HELP in capsys.readouterr().err
    assert "tables/a.tsv" not in world.requested and not (world.tmp / "work" / "published").exists()


def test_a_download_that_is_not_the_published_file_is_refused_and_leaves_nothing(world, capsys):
    bad = {**world.drive, "tables/a.tsv": b"not what was published"}
    assert run_script(world, "--into", str(world.tmp / "work"), drive=bad) == 1
    assert "did not download correctly" in capsys.readouterr().err
    assert not list((world.tmp / "work").rglob("*.part")) and not (world.tmp / "work" / "published" / "tables" / "a.tsv").exists()


def test_data_that_was_corrected_since_the_run_is_reported_before_downloading_it(world, capsys):
    (world.tmp / "data" / "a.csv").write_text("a,CORRECTED\n")
    publish_data(plan_data(world.tmp / "data", [world.tmp / "data" / "a.csv"]), world.data_store, report="demo")
    drive = {**world.drive, "a.csv": b"a,CORRECTED\n",
             "data-publication.json": world.data_store.read("data-publication.json")}
    assert run_script(world, "--into", str(world.tmp / "work"), drive=drive) == 1
    err = capsys.readouterr().err
    assert "corrected after this run was made (a.csv differ)" in err and "--for-publication" in err
    assert not (world.tmp / "work" / "data").exists() and ["poetry", "sync"] not in world.calls


def test_inputs_the_published_data_lacks_are_named_without_advice_to_sign_in(world, capsys):
    manifest = json.loads(world.drive["manifest.json"])
    manifest["inputs"]["derived/other.csv"] = "00"
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    publication = json.loads(world.drive["publication.json"])
    publication["manifest_sha256"] = sha256_hex(raw)
    next(f for f in publication["files"] if f["path"] == "manifest.json")["sha256"] = sha256_hex(raw)
    drive = {**world.drive, "manifest.json": raw, "publication.json": json.dumps(publication).encode()}
    assert run_script(world, "--into", str(world.tmp / "work"), drive=drive) == 1
    err = capsys.readouterr().err
    assert "The published data is incomplete, this notebook can't be executed: it has no derived/other.csv." in err
    assert "sign in" not in err and "Google" not in err


def test_a_publication_that_does_not_name_its_data_cannot_be_fetched_whole(world, capsys):
    record = json.loads(world.drive["publication.json"])
    del record["data"]
    drive = {**world.drive, "publication.json": json.dumps(record).encode()}
    assert run_script(world, "--into", str(world.tmp / "work"), drive=drive) == 1
    assert "does not say where its input data is" in capsys.readouterr().err


def test_an_unsafe_path_in_a_publication_is_refused(world, capsys):
    record = json.loads(world.drive["publication.json"])
    next(f for f in record["files"] if f["path"] != "manifest.json")["path"] = "../escape.txt"
    drive = {**world.drive, "publication.json": json.dumps(record).encode()}
    assert run_script(world, "--into", str(world.tmp / "work"), drive=drive) == 1
    assert "unsafe path" in capsys.readouterr().err
    assert not (world.tmp / "escape.txt").exists()


def test_a_commit_from_before_reproduce_existed_is_set_up_but_not_rerun(world, capsys):
    (world.repo / "pyproject.toml").write_text("[tool.poe.tasks]\n")
    git(world.repo, "commit", "-q", "-am", "no reproduce yet")
    manifest = json.loads(world.drive["manifest.json"])
    manifest["git"]["commit"] = git(world.repo, "rev-parse", "HEAD")
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    publication = json.loads(world.drive["publication.json"])
    publication["manifest_sha256"] = sha256_hex(raw)
    next(f for f in publication["files"] if f["path"] == "manifest.json")["sha256"] = sha256_hex(raw)
    drive = {**world.drive, "manifest.json": raw, "publication.json": json.dumps(publication).encode()}
    assert run_script(world, "--into", str(world.tmp / "work"), drive=drive) == 2
    assert "before `poe reproduce` existed" in capsys.readouterr().err


def test_a_web_page_instead_of_a_file_is_taken_to_mean_it_is_not_shared(world, capsys):
    page = b"<html>Sign in to Google</html>"
    for name in ("publication.json", "data-publication.json"):
        assert run_script(world, "--into", str(world.tmp / name), drive={**world.drive, name: page}) == 1
        err = capsys.readouterr().err
        assert "Google asked for a sign-in" in err and HELP in err
        assert "Traceback" not in err


def test_a_private_folder_is_read_with_an_access_token(world, capsys):
    into = str(world.tmp / "work")
    assert run_script(world, "--into", into, private="tok") == 1  # not shared, and no token
    assert HELP in capsys.readouterr().err

    assert run_script(world, "--into", into, "--no-run", private="tok", environment={"GOOGLE_ACCESS_TOKEN": "tok"}) == 0
    assert (world.tmp / "work" / "data" / "a.csv").read_bytes() == b"a,1\n"
    assert set(world.tokens[1:]) == {"tok"}  # every download after the first failed attempt used it


def test_a_token_that_is_wrong_or_cannot_read_the_folder_says_so_without_advice_about_sharing(world, capsys):
    assert run_script(world, "--into", str(world.tmp / "work"), private="tok",
                      environment={"GOOGLE_ACCESS_TOKEN": "stale"}) == 1
    err = capsys.readouterr().err
    assert "cannot read file" in err and HELP not in err


def test_it_ends_with_what_happened(world, capsys):
    into = world.tmp / "work"
    assert run_script(world, "--into", str(into)) == 0
    out = capsys.readouterr().out
    assert "Downloading the input data (1 files)" in out and "Run log:" in out
    assert out.rstrip().endswith(f"Exports (published):  {(into / 'published').resolve()}\nExports (rerun):      "
                                 f"{(into / 'exports' / 'novi-runs').resolve()}\nResult:               identical")
    assert run_script(world, "--into", str(world.tmp / "again"), reproduce_status=1) == 1
    assert "Result:               different (see the comparison above)" in capsys.readouterr().out


def test_the_progress_bar_redraws_on_a_terminal_and_is_one_line_otherwise(capsys):
    from flock.storage.bootstrap_script import Bar

    bar = Bar("Downloading", 200, tty=True)
    bar.advance(100)
    bar.advance(100)
    bar.finish()
    out = capsys.readouterr().out
    assert "[############............]  50%" in out and "[########################] 100%" in out and out.endswith("\n")

    quiet = Bar("Downloading", 200, tty=False)
    quiet.advance(200)
    quiet.finish()
    assert capsys.readouterr().out == "Downloading 0.0 MB, done\n"


def test_the_summary_names_the_newest_rerun_folder_or_the_folder_that_should_hold_it(world, capsys):
    into = world.tmp / "work"
    assert run_script(world, "--into", str(into), runs=("20261213T025529Z-aa", "20261214T010000Z-bb")) == 0
    out = capsys.readouterr().out
    assert f"Exports (rerun):      {(into / 'exports' / 'novi-runs' / '20261214T010000Z-bb' / 'exports').resolve()}\n" in out
    assert "<run>" not in out
    assert run_script(world, "--into", str(world.tmp / "none"), reproduce_status=1) == 1
    assert f"Exports (rerun):      {(world.tmp / 'none' / 'exports' / 'novi-runs').resolve()}\n" in capsys.readouterr().out


def test_poetry_keeps_its_environment_and_downloads_inside_the_folder_unless_told_otherwise(world):
    into = world.tmp / "work"
    assert run_script(world, "--into", str(into)) == 0
    assert [command for command, _ in world.envs] == [["poetry", "sync"], ["poetry", "run"]]
    for _, env in world.envs:
        assert env["POETRY_VIRTUALENVS_IN_PROJECT"] == "true"
        assert env["POETRY_CACHE_DIR"] == str(into.resolve() / ".cache" / "poetry")
    world.envs.clear()
    assert run_script(world, "--into", str(world.tmp / "again"),
                      environment={"POETRY_CACHE_DIR": "/elsewhere", "POETRY_VIRTUALENVS_IN_PROJECT": "false"}) == 0
    assert all(env["POETRY_CACHE_DIR"] == "/elsewhere" and env["POETRY_VIRTUALENVS_IN_PROJECT"] == "false"
               for _, env in world.envs)


def test_files_a_drive_or_the_finder_adds_do_not_make_the_clone_look_modified(world):
    into = world.tmp / "work"
    assert run_script(world, "--into", str(into), "--no-run") == 0
    for name in ("._.venv", ".DS_Store"):
        (into / "code" / name).write_text("x")
    assert git(into / "code", "status", "--porcelain") == ""


def test_the_closing_lines_are_not_printed_twice_when_the_code_prints_them(world, capsys):
    assert run_script(world, "--into", str(world.tmp / "old")) == 0
    assert capsys.readouterr().out.count("Exports (published):") == 1  # the cloned code does not print them
    assert run_script(world, "--into", str(world.tmp / "new"), labelled=True) == 0
    assert "Exports (published):" not in capsys.readouterr().out  # the fake `poe reproduce` printed none; the script left it
