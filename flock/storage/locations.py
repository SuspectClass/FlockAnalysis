"""Named publication locations, read from config/reports.toml.

    [storage]
    default = "official"            # used when --to / --from is not given

    [locations.official]
    url = "../published/official"   # a folder; later also gdrive:<folder id>
    mode = "update"                 # publish in place, keeping version history

    [locations.releases]
    url = "../published/releases"
    mode = "new"                    # every push creates <report id>-<UTC time>/ under url

`config/reports.local.toml` (not tracked) overrides or adds locations key by key, so
folder ids and personal paths stay out of the repository. A relative folder is measured
from the project root, like the report's `../data`.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .base import Storage, StorageError
from .local import LocalStorage

MODES = ("new", "update")
LOCAL_OVERRIDES = "reports.local.toml"


class LocationError(StorageError):
    """The location is unknown, misconfigured, or not available yet."""


@dataclass(frozen=True)
class Location:
    url: str
    mode: str = "update"
    name: str | None = None  # None: given directly on the command line


def _read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as stream:
        return tomllib.load(stream)


def load_locations(config: Path) -> tuple[dict[str, Location], str | None]:
    """The named locations (local overrides applied) and the default location's name."""
    base, local = _read(config), _read(config.with_name(LOCAL_OVERRIDES))
    merged: dict[str, dict[str, Any]] = {}
    for source in (base, local):
        for name, table in (source.get("locations") or {}).items():
            merged[name] = {**merged.get(name, {}), **table}
    locations = {}
    for name, table in merged.items():
        mode = table.get("mode", "update")
        if "url" not in table or mode not in MODES:
            raise LocationError(f"Location {name!r} needs a url and a mode of {' or '.join(MODES)}")
        locations[name] = Location(table["url"], mode, name)
    default = (local.get("storage") or {}).get("default") or (base.get("storage") or {}).get("default")
    if default is not None and default not in locations:
        raise LocationError(f"The default location {default!r} is not defined under [locations]")
    return locations, default


def resolve(choice: str | None, locations: dict[str, Location], default: str | None) -> Location:
    """A named location, the default one, or a folder given directly (published in place)."""
    if choice is None:
        if default is None:
            raise LocationError("No location given and no [storage] default is configured")
        return locations[default]
    if choice in locations:
        return locations[choice]
    return Location(choice, "update")


def _folder(location: Location, project_root: Path) -> Path:
    url = location.url
    if ":" in url and not Path(url).is_absolute() and not url.startswith("path:"):
        raise LocationError(f"Storage host {url.split(':', 1)[0]!r} is not available yet; "
                            "only local folders are supported")
    return (project_root / Path(url.removeprefix("path:")).expanduser()).resolve()


def new_name(report_id: str, now: datetime | None = None) -> str:
    return f"{report_id}-{(now or datetime.now(timezone.utc)).strftime('%Y%m%dT%H%M%SZ')}"


def open_for_push(location: Location, project_root: Path, report_id: str,
                  now: datetime | None = None) -> tuple[Storage, str]:
    """The storage to publish into, and a label for it. A `new` location gets a fresh folder."""
    folder = _folder(location, project_root)
    if location.mode == "new":
        folder = folder / new_name(report_id, now)
    return LocalStorage(folder), str(folder)


def open_for_pull(location: Location, project_root: Path, report_id: str) -> tuple[Storage, str]:
    """The storage to read from. A `new` location means its newest publication."""
    folder = _folder(location, project_root)
    if location.mode == "new":
        found = sorted(p for p in folder.glob(f"{report_id}-*") if (p / "publication.json").is_file()) \
            if folder.is_dir() else []
        if not found:
            raise LocationError(f"No publications of {report_id} under {folder}")
        folder = found[-1]
    if not (folder / "publication.json").is_file():
        raise LocationError(f"Nothing has been published at {folder}")
    return LocalStorage(folder), str(folder)
