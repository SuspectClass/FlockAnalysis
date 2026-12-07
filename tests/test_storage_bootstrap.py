"""The `bootstrap.sh` written beside a publication."""

import shutil
import subprocess

import pytest

from flock.storage import LocalStorage, publish
from flock.storage.bootstrap import BOOTSTRAP, render, write_bootstrap
from flock.storage.publication import unlisted_files
from tests.test_storage_publication import make_folder

pytestmark = pytest.mark.skipif(shutil.which("python3") is None or shutil.which("sh") is None,
                                reason="runs the script with sh and python3")
URL = "https://example.test/download?id={id}&export=download"


class Downloadable(LocalStorage):
    def download_url(self, file_id):
        return URL


def test_the_script_has_its_ids_filled_in_and_runs_from_a_file_or_a_pipe(tmp_path):
    script = render("pub-123", URL)
    text = script.decode()
    assert text.startswith("#!/bin/sh\n") and "@@" not in text
    assert 'PUBLICATION_ID = "pub-123"' in text and f'DOWNLOAD_URL = "{URL}"' in text

    file = tmp_path / "bootstrap.sh"
    file.write_bytes(script)
    syntax = subprocess.run(["sh", "-n", str(file)], capture_output=True, text=True)
    assert syntax.returncode == 0, syntax.stderr
    from_file = subprocess.run(["sh", str(file), "--help"], capture_output=True, text=True)
    assert from_file.returncode == 0 and "--into" in from_file.stdout
    piped = subprocess.run(["sh", "-s", "--", "--help"], input=script, capture_output=True)  # curl ... | sh
    assert piped.returncode == 0 and b"--no-run" in piped.stdout


def test_the_script_is_written_once_and_is_not_an_extra_file(tmp_path):
    store = Downloadable(tmp_path / "loc")
    publish(make_folder(tmp_path / "run"), store)
    url = write_bootstrap(store)
    assert url == URL.replace("{id}", store.stat(BOOTSTRAP).id)
    assert f'PUBLICATION_ID = "{store.stat("publication.json").id}"'.encode() in store.read(BOOTSTRAP)
    assert write_bootstrap(store) == url
    assert [v.id for v in store.versions(BOOTSTRAP)] == ["v1"]  # unchanged: no new version
    assert unlisted_files(store) == []  # the tool's file, not an extra one
    assert publish(make_folder(tmp_path / "run"), store).orphaned == []


def test_a_location_that_cannot_be_downloaded_from_without_signing_in_gets_no_script(tmp_path):
    store = LocalStorage(tmp_path / "loc")
    publish(make_folder(tmp_path / "run"), store)
    assert write_bootstrap(store) is None and store.stat(BOOTSTRAP) is None
