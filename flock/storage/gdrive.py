"""Google Drive as a storage host: a folder of files with Drive's revision history.

`GDriveStorage` talks to Drive only through a `GDriveClient` (`gdrive_google.py`), so it is tested
with an in-memory stand-in for the client, and the Google libraries (the optional `storage` Poetry
group) are needed only to connect for real.

In Drive:

* A path is a chain of folder and file names under a root folder. Drive allows two items
  with the same name in one folder; that is an error here, not a guess.
* A file keeps its id when it is updated, and each update is a revision, so `Entry.id` is
  stable and `Entry.version` is the head revision.

A location's url is `gdrive:<folder id>` or the link to a drive.google.com folder (see `parse_url`).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .base import Entry, LocationError, NotFound, Storage, StorageError, Version, normalize_path

if TYPE_CHECKING:
    from .gdrive_google import GDriveClient

FOLDER_CONTENT_TYPE = "application/vnd.google-apps.folder"
GOOGLE_NATIVE_APP_PREFIX = "application/vnd.google-apps."  # Docs, Sheets, Slides: no bytes to download
_GDRIVE_URL = re.compile(r"gdrive:(?P<id>[A-Za-z0-9_-]+)|https://drive\.google\.com/.*/folders/(?P<web>[A-Za-z0-9_-]+)")


def _usable(name: str) -> bool:
    """False for names that cannot be a path segment here (`/` or `\\` inside a Drive name)."""
    if "/" in name:
        return False
    try:
        normalize_path(name)
    except StorageError:
        return False
    return True


def _entry(path: str, item: dict[str, Any]) -> Entry:
    """Drive reports an md5 and a sha256 for an ordinary file, and neither for a native Google document."""
    hashes = {name: item[key] for name, key in (("sha256", "sha256Checksum"), ("md5", "md5Checksum")) if item.get(key)}
    return Entry(path, int(item.get("size") or 0), hashes, item["id"], item.get("headRevisionId", ""))


class GDriveStorage(Storage):
    """The files under one Drive folder."""

    capabilities = frozenset({"versioning", "stable_ids"})

    def __init__(self, client: GDriveClient, folder_id: str):
        self.client = client
        self.folder_id = folder_id

    # -- finding things ----------------------------------------------------------

    def _children(self, folder_id: str) -> list[dict[str, Any]]:
        return [item for item in self.client.list_children(folder_id) if _usable(item["name"])]

    def _item_at_path(self, path: str) -> dict[str, Any]:
        """The Drive item at `path`; NotFound if there is none, StorageError if the name is ambiguous."""
        folder_id, item = self.folder_id, {"id": self.folder_id, "mimeType": FOLDER_CONTENT_TYPE}
        for name in normalize_path(path).split("/"):
            if item["mimeType"] != FOLDER_CONTENT_TYPE:
                raise NotFound(f"Not found in Drive: {path}")
            matches = [child for child in self._children(folder_id) if child["name"] == name]
            if not matches:
                raise NotFound(f"Not found in Drive: {path}")
            if len(matches) > 1:
                raise StorageError(f"Drive has {len(matches)} items named {name!r} in one folder (in {path}); "
                                   "rename or remove the extra ones")
            item = matches[0]
            folder_id = item["id"]
        return item

    def _walk(self, folder_id: str, prefix: str) -> list[Entry]:
        found = []
        for item in self._children(folder_id):
            path = f"{prefix}{item['name']}"
            if item["mimeType"] == FOLDER_CONTENT_TYPE:
                found.extend(self._walk(item["id"], path + "/"))
            else:
                found.append(_entry(path, item))
        return found

    # -- Storage -----------------------------------------------------------------

    def entries(self, prefix: str = "") -> list[Entry]:
        entries = self._walk(self.folder_id, "")
        if prefix:
            entries = [e for e in entries if e.path == prefix or e.path.startswith(prefix.rstrip("/") + "/")]
        return sorted(entries, key=lambda entry: entry.path)

    def stat(self, path: str) -> Entry | None:
        try:
            item = self._item_at_path(path)
        except NotFound:
            return None
        return None if item["mimeType"] == FOLDER_CONTENT_TYPE else _entry(path, item)

    def read(self, path: str, version: str | None = None) -> bytes:
        """The file's content, or an old revision's. A native Google document has no file content to read."""
        item = self._item_at_path(path)
        if item["mimeType"] == FOLDER_CONTENT_TYPE:
            raise NotFound(f"A folder, not a file: {path}")
        if item["mimeType"].startswith(GOOGLE_NATIVE_APP_PREFIX):
            raise StorageError(f"{path} is a Google document, which has no file content to read")
        if version is None:
            return self.client.download_bytes(item["id"])
        return self.client.download_revision_bytes(item["id"], version)

    def versions(self, path: str) -> list[Version]:
        item = self._item_at_path(path)
        if item["mimeType"] == FOLDER_CONTENT_TYPE:
            raise NotFound(f"A folder, not a file: {path}")
        revisions = sorted(self.client.list_revisions(item["id"]), key=lambda r: r["modifiedTime"])
        return [Version(r["id"], r["modifiedTime"], int(r.get("size") or 0),
                        {"md5": r["md5Checksum"]} if r.get("md5Checksum") else {}, bool(r.get("keepForever")))
                for r in revisions]

    def write(self, path: str, data: bytes, *, pin: bool = False) -> Entry:
        raise StorageError("Writing to Google Drive is not available yet; Drive locations are read-only")

    def delete(self, path: str) -> None:
        raise StorageError("Deleting from Google Drive is not available yet; Drive locations are read-only")

    def pin(self, path: str, version: str) -> None:
        raise StorageError("Pinning a Drive revision is not available yet; Drive locations are read-only")

    # -- folders (for a location that makes a new folder per publication) --------

    def subfolders(self) -> list[str]:
        """Names of the folders directly inside this one."""
        return sorted(item["name"] for item in self._children(self.folder_id) if item["mimeType"] == FOLDER_CONTENT_TYPE)

    def child(self, name: str) -> GDriveStorage:
        """The storage rooted at the folder `name` inside this one."""
        item = self._item_at_path(name)
        if item["mimeType"] != FOLDER_CONTENT_TYPE:
            raise NotFound(f"Not a folder: {name}")
        return GDriveStorage(self.client, item["id"])


# -- locations ------------------------------------------------------------------


def parse_url(url: str) -> str | None:
    """The folder id in `gdrive:<id>` or a drive.google.com folder link; None if `url` is neither."""
    match = _GDRIVE_URL.match(url)
    return (match.group("id") or match.group("web")) if match else None


def connect_client() -> GDriveClient:
    """A Drive client for the saved sign-in (replaced in tests)."""
    from .gdrive_google import connect

    return connect()


def open_for_push(folder_id: str, mode: str, project_root: Path, new_folder: str) -> tuple[Storage, str]:
    raise LocationError("Publishing to Google Drive is not available yet; Drive locations can be pulled from")


def open_for_pull(folder_id: str, mode: str, project_root: Path, report_id: str) -> tuple[Storage, str]:
    """The Drive folder to read from. A `new` location means its newest publication."""
    root = GDriveStorage(connect_client(), folder_id)
    label = f"Google Drive folder {folder_id}"
    if mode == "new":
        for name in sorted((n for n in root.subfolders() if n.startswith(f"{report_id}-")), reverse=True):
            storage = root.child(name)
            if storage.stat("publication.json") is not None:
                return storage, f"{label}/{name}"
        raise LocationError(f"No publications of {report_id} in {label}")
    if root.stat("publication.json") is None:
        raise LocationError(f"Nothing has been published at {label}")
    return root, label
