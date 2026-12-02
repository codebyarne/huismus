# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stand-ins for the cloud services of huismus/core/cloud_backups.py, so no test
ever talks to the real Dropbox or a real WebDAV server.

FakeWebDAV is a small WebDAV server on this computer. The app only takes
https:// addresses; install() makes https://dav.test/ go to the fake.
FakeDropbox answers Dropbox's API at the one place the module goes on the
network (core.cloud_backups._open)."""

import base64
import http.server
import json
import threading
import urllib.parse

from huismus.core import cloud_backups

ADDRESS = "https://dav.test/remote.php/dav/files/sanne/"
USERNAME, PASSWORD = "sanne", "app-wachtwoord"


class FakeWebDAV:
    def __init__(self):
        self.files: dict[str, bytes] = {}  # path below the address -> content
        self.folders: set[str] = set()
        # path -> getlastmodified, for a file the test says just changed
        self.modified: dict[str, str] = {}
        self.password = PASSWORD
        self.full = False
        handler = self._handler()
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/remote.php/dav/files/sanne/"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def names(self) -> list[str]:
        return sorted(path.removeprefix("Huismus/") for path in self.files)

    def _handler(self):
        fake = self
        root = "/remote.php/dav/files/sanne/"

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _path(self):
                path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
                return path.removeprefix(root).rstrip("/") if path.startswith(root) else None

            def _answer(self, status, body=b"", content_type="application/octet-stream"):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _allowed(self):
                expected = base64.b64encode(f"{USERNAME}:{fake.password}".encode()).decode()
                if self.headers.get("Authorization") != f"Basic {expected}":
                    self._answer(401)
                    return False
                return True

            def _body(self):
                return self.rfile.read(int(self.headers.get("Content-Length") or 0))

            def do_PROPFIND(self):
                path = self._path()
                if path is None:
                    return self._answer(404)
                if not self._allowed():
                    return
                if path and path not in fake.folders:
                    return self._answer(404)
                entries = [f"<d:response><d:href>{root}{path}/</d:href></d:response>"]
                if self.headers.get("Depth") == "1":
                    for folder in sorted(fake.folders):
                        parent, _, _name = folder.rpartition("/")
                        if folder and parent == path:
                            href = root + urllib.parse.quote(folder) + "/"
                            entries.append(
                                f"<d:response><d:href>{href}</d:href><d:propstat><d:prop>"
                                "<d:resourcetype><d:collection/></d:resourcetype>"
                                "</d:prop></d:propstat></d:response>"
                            )
                    for name, content in fake.files.items():
                        folder, _, file_name = name.rpartition("/")
                        if folder == path:
                            href = root + urllib.parse.quote(name)
                            modified = fake.modified.get(name)
                            entries.append(
                                f"<d:response><d:href>{href}</d:href><d:propstat><d:prop>"
                                f"<d:getcontentlength>{len(content)}</d:getcontentlength>"
                                + (
                                    f"<d:getlastmodified>{modified}</d:getlastmodified>"
                                    if modified
                                    else ""
                                )
                                + "</d:prop></d:propstat></d:response>"
                            )
                body = '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">'
                body += "".join(entries) + "</d:multistatus>"
                self._answer(207, body.encode(), "application/xml")

            def do_MKCOL(self):
                if self._path() is None:
                    return self._answer(404)
                path = self._path()
                if not self._allowed():
                    return
                if path in fake.folders:
                    return self._answer(405)
                if path.rpartition("/")[0] not in fake.folders | {""}:
                    # As a real server: the folder above must be there.
                    return self._answer(409)
                fake.folders.add(path)
                self._answer(201)

            def do_PUT(self):
                if self._path() is None:
                    return self._answer(404)
                path = self._path()
                body = self._body()
                if not self._allowed():
                    return
                if path.rpartition("/")[0] not in fake.folders:
                    return self._answer(409)
                if fake.full:
                    return self._answer(507)
                if self.headers.get("If-None-Match") == "*" and path in fake.files:
                    return self._answer(412)
                fake.files[path] = body
                self._answer(201)

            def do_GET(self):
                if self._path() is None:
                    return self._answer(404)
                if not self._allowed():
                    return
                path = self._path()
                if path not in fake.files:
                    return self._answer(404)
                self._answer(200, fake.files[path])

            def do_DELETE(self):
                if self._path() is None:
                    return self._answer(404)
                if not self._allowed():
                    return
                fake.files.pop(self._path(), None)
                self._answer(204)

            def do_MOVE(self):
                source = self._path()
                if source is None:
                    return self._answer(404)
                if not self._allowed():
                    return
                destination = urllib.parse.unquote(
                    urllib.parse.urlsplit(self.headers.get("Destination", "")).path
                )
                if not destination.startswith(root) or source not in fake.files:
                    return self._answer(404)
                target = destination.removeprefix(root).rstrip("/")
                if target.rpartition("/")[0] not in fake.folders:
                    return self._answer(409)
                if target in fake.files and self.headers.get("Overwrite") == "F":
                    return self._answer(412)
                fake.files[target] = fake.files.pop(source)
                self._answer(201)

        return Handler

    def install(self, monkeypatch):
        """Routes https://dav.test/… to this server."""
        real_open = cloud_backups._open

        def routed(request, **kwargs):
            if request.full_url.startswith("https://dav.test/"):
                request.full_url = request.full_url.replace(
                    "https://dav.test/remote.php/dav/files/sanne/", self.url
                )
            return real_open(request, **kwargs)

        monkeypatch.setattr(cloud_backups, "_open", routed)


class FakeDropbox:
    """Dropbox's API for one app folder, at core.cloud_backups._open."""

    CODE = "goede-code"

    def __init__(self):
        self.files: dict[str, bytes] = {}  # path in the app folder, without "/"
        self.folders: set[str] = set()
        self.refresh_tokens = {"refresh-1"}
        self.revoked = False
        self.calls: list[str] = []
        self.full = False
        self.session = b""  # an upload in parts, between start and finish
        self.used_codes: set[str] = set()  # Dropbox takes each code once
        self.cursors: dict[str, tuple[str, frozenset]] = {}  # list_folder cursors
        self.longpoll_extra: dict = {}  # added to every longpoll answer

    def _contents(self, folder: str) -> frozenset:
        """What a cursor on folder sees: its direct files and folders."""
        prefix = f"{folder}/"
        return frozenset(
            path
            for path in [*self.files, *self.folders]
            if path.startswith(prefix) and "/" not in path.removeprefix(prefix)
        )

    def install(self, monkeypatch):
        monkeypatch.setattr(cloud_backups, "_open", self.open)

    def open(self, request, timeout=None, limit=None):
        url = request.full_url
        self.calls.append(url)
        body = request.data or b""
        if url == cloud_backups.Dropbox.NOTIFY + "files/list_folder/longpoll":
            # No token here, as at Dropbox; a cursor stands for the folder's
            # contents when it was given.
            assert request.get_header("Authorization") is None
            arg = json.loads(body)
            if arg["cursor"] not in self.cursors:
                return 409, b'{"error_summary": "reset/"}'
            folder, before = self.cursors[arg["cursor"]]
            changes = self._contents(folder) != before
            return 200, json.dumps({"changes": changes, **self.longpoll_extra}).encode()
        if url == cloud_backups.Dropbox.TOKEN:
            form = dict(urllib.parse.parse_qsl(body.decode()))
            if form["grant_type"] == "authorization_code" and form["code"] == self.CODE:
                if form["code"] in self.used_codes:
                    used = {"error": "invalid_grant", "error_description": "code has expired"}
                    return 400, json.dumps(used).encode()
                self.used_codes.add(form["code"])
                return 200, json.dumps({"refresh_token": "refresh-1", "access_token": "a"}).encode()
            if (
                form["grant_type"] == "refresh_token"
                and form["refresh_token"] in self.refresh_tokens
            ):
                return 200, json.dumps({"access_token": "access-1"}).encode()
            return 400, b'{"error": "invalid_grant"}'
        if request.get_header("Authorization") != "Bearer access-1":
            return 401, b"{}"
        endpoint = url.split("/2/", 1)[1]
        header = request.get_header("Dropbox-api-arg")
        arg = json.loads(header) if header else json.loads(body or b"null")
        if endpoint == "files/upload":
            if self.full:
                return 409, b'{"error_summary": "path/insufficient_space/"}'
            path = arg["path"].lstrip("/")
            if arg.get("mode") == "add" and self.files.get(path, body) != body:
                return 409, b'{"error_summary": "path/conflict/file/"}'
            self.files[path] = body
            return 200, b"{}"
        if endpoint == "files/upload_session/start":
            self.session = body
            return 200, b'{"session_id": "s1"}'
        if endpoint == "files/upload_session/append_v2":
            assert arg["cursor"]["offset"] == len(self.session)
            self.session += body
            return 200, b"null"
        if endpoint == "files/upload_session/finish":
            assert arg["cursor"]["offset"] == len(self.session)
            self.files[arg["commit"]["path"].lstrip("/")] = self.session + body
            return 200, b"{}"
        if endpoint == "files/list_folder":
            folder = arg["path"].strip("/")
            holds_files = any(path.startswith(f"{folder}/") for path in self.files)
            if folder and folder not in self.folders and not holds_files:
                return 409, b'{"error_summary": "path/not_found/"}'
            prefix = f"{folder}/" if folder else ""
            entries = [
                {".tag": "file", "name": path.removeprefix(prefix), "size": len(content)}
                for path, content in self.files.items()
                if path.startswith(prefix) and "/" not in path.removeprefix(prefix)
            ] + [
                {".tag": "folder", "name": path.removeprefix(prefix)}
                for path in self.folders
                if path.startswith(prefix) and "/" not in path.removeprefix(prefix)
            ]
            return 200, json.dumps({"entries": entries, "has_more": False}).encode()
        if endpoint == "files/list_folder/get_latest_cursor":
            folder = arg["path"].strip("/")
            holds_files = any(path.startswith(f"{folder}/") for path in self.files)
            if folder not in self.folders and not holds_files:
                return 409, b'{"error_summary": "path/not_found/"}'
            cursor = f"cursor-{len(self.cursors) + 1}"
            self.cursors[cursor] = (folder, self._contents(folder))
            return 200, json.dumps({"cursor": cursor}).encode()
        if endpoint == "files/create_folder_v2":
            self.folders.add(arg["path"].strip("/"))
            return 200, b"{}"
        if endpoint == "files/move_v2":
            source, destination = arg["from_path"].lstrip("/"), arg["to_path"].lstrip("/")
            if source not in self.files:
                return 409, b'{"error_summary": "from_lookup/not_found/"}'
            self.folders.add(destination.rsplit("/", 1)[0])
            self.files[destination] = self.files.pop(source)
            return 200, b"{}"
        if endpoint == "files/download":
            name = arg["path"].lstrip("/")
            if name not in self.files:
                return 409, b'{"error_summary": "path/not_found/"}'
            if limit is not None and len(self.files[name]) > limit:
                raise cloud_backups.TooBig(cloud_backups.OTHER, "te groot")
            return 200, self.files[name]
        if endpoint == "files/delete_v2":
            self.files.pop(arg["path"].lstrip("/"), None)
            return 200, b"{}"
        if endpoint == "auth/token/revoke":
            self.revoked = True
            return 200, b"null"
        return 404, b""
