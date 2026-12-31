"""Reserving the folder of a snapshot on Google Drive, and how a run reports a guide publication it cannot find."""

import pytest

from civic_notebook_tools.storage import guide
from civic_notebook_tools.storage.base import LocationError
from civic_notebook_tools.storage.publication import PUBLICATION, history, is_reserved
from flock.storage.gdrive import GDriveStorage
from tests.publication_helpers import CONFIG, make_folder, name_guide_location, project, run  # noqa: F401  (project is a fixture)
from tests.test_storage_gdrive import FakeDrive

STATE = "reservations_file = \"../published/reservations.toml\"\n"


def link(tmp_path, name, publication):
    return make_folder(tmp_path / name, manifest_extra={"parameters": {"REPRODUCE_PUBLICATION": publication}})


def reference_printed(capsys):
    return [line.split()[1] for line in capsys.readouterr().out.splitlines() if line.startswith("Publication:")][0]


# -- Google Drive ----------------------------------------------------------------------------------------------------

def test_a_snapshot_on_drive_keeps_the_reserved_address_when_the_folder_is_renamed(project, capsys, tmp_path, monkeypatch):  # noqa: F811
    drive = FakeDrive()
    monkeypatch.setattr("flock.storage.gdrive.connect_client", lambda write=False: drive)
    top = drive.folder("", "snapshots")
    config = project / "config" / "reports.toml"
    config.write_text(CONFIG.replace('url = "../published/releases"', f'url = "gdrive:{top}"').replace(
        "[storage]\n", "[storage]\n" + STATE))
    assert run(project, "reserve", "--to", "releases") == 0
    reference = reference_printed(capsys)
    placeholder, = [i for i in drive.items.values() if i["name"] == PUBLICATION]
    assert reference == placeholder["id"]
    reserved = [i for i in drive.items.values() if i["name"].startswith("reserved-")]
    reserved_name = reserved[0]["name"]
    assert len(reserved) == 1 and is_reserved(drive.download_bytes(reference))
    assert GDriveStorage(drive, top).subfolders() == [reserved_name]

    name_guide_location(config, "releases")
    assert guide.guide_publication(config, project, "demo") == reference

    assert run(project, "push", "--to", "releases", "--from", str(link(tmp_path, "run", reference))) == 0
    capsys.readouterr()
    assert [i["id"] for i in drive.items.values() if i["name"] == PUBLICATION] == [reference]  # the same file
    assert not is_reserved(drive.download_bytes(reference))
    folder, = GDriveStorage(drive, top).subfolders()
    assert folder.startswith("demo-") and reserved_name != folder  # renamed for the snapshot
    assert [row["files"] > 0 for row in history(GDriveStorage(drive, next(i["id"] for i in drive.items.values() if i["name"] == folder)))] == [True]  # the reserved place is not a version
    from civic_notebook_tools.storage.locations import load_locations, snapshot_names
    locations = load_locations(config)
    assert snapshot_names(locations["releases"], project, "demo") == [folder]


def test_a_run_that_cannot_find_its_guide_publication_says_so_without_a_traceback(project, monkeypatch, tmp_path, capsys):  # noqa: F811
    import importlib.util
    import sys
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("execute_report", Path(__file__).parent.parent / "scripts" / "execute_report.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def refuse(**kwargs):
        raise LocationError("releases has no unused reservation for its next snapshot")

    monkeypatch.setattr(module, "execute", refuse)
    monkeypatch.setattr(sys, "argv", ["execute_report.py"])
    with pytest.raises(SystemExit) as stopped:
        module.main()
    assert str(stopped.value) == "error: releases has no unused reservation for its next snapshot"
