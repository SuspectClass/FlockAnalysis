"""The publication a guide tells readers to reproduce, found before a run starts.

    [storage]
    guide_location = "drive"    # the location whose publication the guide's reproduce command points at

The location is one that is updated in place, so its `publication.json` keeps one address however often it is
pushed to; a location that makes a new folder per push has no address before the push. On Google Drive that
address exists only once the file does, so `poe publications reserve` creates an empty one first.
"""

from __future__ import annotations

from pathlib import Path

from . import local
from .base import LocationError
from .locations import load_locations, open_for_pull, open_for_push, storage_setting
from .publication import PUBLICATION


def guide_location(config: Path) -> str | None:
    """The name of the location the guide's reproduce command points at, if the report has one."""
    return storage_setting(config, "guide_location")


def guide_publication(config: Path, project_root: Path, report_id: str) -> str:
    """What the reproduce script is given to find that location's publication, or "" if the report names none.
    Refuses, before anything long is started, if the address does not exist yet."""
    name = guide_location(config)
    if name is None:
        return ""
    locations, _ = load_locations(config)
    if name not in locations:
        raise LocationError(f"[storage] guide_location names {name!r}, which is not defined under [locations]")
    location = locations[name]
    if location.mode != "update":
        raise LocationError(f"[storage] guide_location names {name!r}, which makes a new folder per push, so the "
                            "address of its publication is not known before the push; name a location whose mode "
                            "is update, or remove the setting")
    advice = (f"{name} has no publication or reservation yet: run `poe publications reserve --to {name}`, "
              "or remove guide_location from [storage]")
    try:
        storage, _ = open_for_pull(location, project_root, report_id)
    except LocationError as error:
        if local.parse_url(location.url) is None:
            raise LocationError(advice) from error
        storage, _ = open_for_push(location, project_root, report_id)  # a folder on this computer needs no reserving
    entry = storage.stat(PUBLICATION)
    reference = storage.reference(entry.id if entry else PUBLICATION) if entry or not storage.assigns_ids_on_create else None
    if reference is None:
        raise LocationError(advice)
    return reference
