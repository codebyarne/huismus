# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the copy for the other devices goes (issue #74, step 4): the
folder Apparaten in Dropbox or on WebDAV, through the link of Back-ups
(core.cloud_backups), or a folder the user chose that another program
syncs (the desktop app), or one linked into the container (Docker,
/backups/Apparaten).

Three places, one small interface on paths below that folder
("kopie/000017.db.age"):

- put(path, data, replace=False): never replaces a file that is there
  unless asked; Taken when it is. The copy itself only ever gets new
  names, so a device reading it never gets half of one.
- get(path, limit): the bytes; Missing when there is no such file, TooBig
  when it is larger than limit (anyone with access to the cloud can put a
  file there: nothing is read in whole without a bound).
- names(folder): the files directly in folder; empty when it isn't there.
- remove(path): gone, or already gone.

Every failure of the service is a core.cloud_backups.CloudError with its
reason (unreachable, refused, full), so the pages can use the sentences of
Back-ups (design H10, H11)."""

import errno
import os
import secrets
from pathlib import Path

from huismus.core import cloud_backups
from huismus.core.cloud_backups import CloudError, NotFound, Taken, TooBig

# The folder in Apps › Huismus (Dropbox) and in Huismus (WebDAV). Not
# translated: the main device and a viewer can use different languages.
ROOT = "Apparaten"

FOLDER, DROPBOX, WEBDAV = "folder", "dropbox", "webdav"

__all__ = ["CloudError", "Missing", "Taken", "TooBig", "FolderStore", "CloudStore", "store_for"]


class Missing(CloudError):
    """No file at this path."""

    def __init__(self, path: str):
        super().__init__(cloud_backups.OTHER, f"{path} ontbreekt")


class FolderStore:
    """A folder on this computer or linked into the container. A failure to
    read or write it counts as unreachable: the disk or share is gone."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def _path(self, path: str) -> Path:
        parts = [part for part in path.split("/") if part]
        if any(part in (".", "..") for part in parts):
            raise ValueError(path)
        return self.root.joinpath(*parts)

    def put(self, path: str, data: bytes, *, replace: bool = False) -> None:
        target = self._path(path)
        try:
            if not self.root.parent.is_dir():
                raise FileNotFoundError(errno.ENOENT, "weg", str(self.root.parent))
            target.parent.mkdir(parents=True, exist_ok=True)
            # Written under another name first, then put in place in one step:
            # a sync program never sends half a file.
            partial = target.with_name(f".{target.name}.{secrets.token_hex(4)}.partial")
            partial.write_bytes(data)
            try:
                if replace:
                    partial.replace(target)
                    return
                try:
                    # A link fails when the name is taken: nothing replaced.
                    os.link(partial, target)
                except FileExistsError:
                    raise Taken(cloud_backups.OTHER, f"{path} bestaat al") from None
                except OSError:
                    # A file system without links (FAT on a USB stick).
                    if target.exists():
                        raise Taken(cloud_backups.OTHER, f"{path} bestaat al") from None
                    partial.replace(target)
            finally:
                partial.unlink(missing_ok=True)
        except OSError as error:
            raise _folder_error(error) from error

    def get(self, path: str, limit: int) -> bytes:
        try:
            file = self._path(path)
            if file.stat().st_size > limit:
                raise TooBig(cloud_backups.OTHER, f"{path}: meer dan {limit} bytes")
            return file.read_bytes()
        except FileNotFoundError:
            raise Missing(path) from None
        except OSError as error:
            raise _folder_error(error) from error

    def names(self, folder: str) -> list[str]:
        place = self._path(folder)
        try:
            if not place.is_dir():
                # Huismus makes the chosen folder itself, never the one it is
                # in: that missing is a drive or share that is gone.
                if not self.root.parent.is_dir():
                    raise CloudError(cloud_backups.UNREACHABLE, f"{self.root.parent} is weg")
                return []
            return sorted(
                item.name
                for item in place.iterdir()
                if item.is_file() and not item.name.startswith(".")
            )
        except OSError as error:
            raise _folder_error(error) from error

    def remove(self, path: str) -> None:
        try:
            self._path(path).unlink(missing_ok=True)
        except OSError as error:
            raise _folder_error(error) from error


def _folder_error(error: OSError) -> CloudError:
    if error.errno == errno.ENOSPC:
        return CloudError(cloud_backups.FULL, str(error))
    return CloudError(cloud_backups.UNREACHABLE, str(error))


class CloudStore:
    """Dropbox or WebDAV, through the link of Back-ups."""

    def __init__(self, service: "cloud_backups.Dropbox | cloud_backups.WebDAV"):
        self.service = service
        self.dropbox = isinstance(service, cloud_backups.Dropbox)

    def _full(self, path: str) -> str:
        path = f"{ROOT}/{path.strip('/')}" if path.strip("/") else ROOT
        return f"/{path}" if self.dropbox else path

    def put(self, path: str, data: bytes, *, replace: bool = False) -> None:
        self.service.put(self._full(path), data, replace=replace)

    def get(self, path: str, limit: int) -> bytes:
        try:
            return self.service.read(self._full(path), limit=limit)
        except NotFound:
            raise Missing(path) from None

    def names(self, folder: str) -> list[str]:
        try:
            return sorted(file.name for file in self.service.files_in(self._full(folder)))
        except NotFound:
            return []

    def remove(self, path: str) -> None:
        self.service.delete(self._full(path).lstrip("/"))


def store_for(place: str, folder: str = "") -> "FolderStore | CloudStore | None":
    """The store for a place as kept in devices.state: FOLDER with its path,
    or DROPBOX/WEBDAV through the link of Back-ups. None when that link is
    gone (unlinked at Back-ups meanwhile)."""
    if place == FOLDER and folder:
        return FolderStore(Path(folder))
    if place in (DROPBOX, WEBDAV):
        config = cloud_backups.load()
        if config.service != place:
            return None
        return CloudStore(cloud_backups.remote(config))
    return None
