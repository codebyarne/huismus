# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An administration of the app, linked with the main device of the tests
(ios/maak_kopie.py), for the screenshots of the simulator (issue #74, step
6d): ios.yml puts it in the app's own folder before it starts the app, so
the screenshots show what a linked iPhone shows (the overview, the tab bar,
the clock above), not only the first start.

    python ios/gekoppeld.py <fixtures> <folder>

Links as the app does over its "folder" (FolderStore, a test setup only, as
in ios/tests): the simulator reads the runner's files. Everything is
fictive.
"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(fixtures: Path, data: Path) -> None:
    sys.path[:0] = [str(HERE.parent), str(HERE / "src")]
    from huismus_ios import start

    start.configure(data)
    os.environ["HUISMUS_DEVICE_KIND"] = "iPhone"
    from django.conf import settings

    if not Path(settings.STATIC_ROOT).is_dir():
        # Without collectstatic: the files from the source, as ios/tests.
        settings.STORAGES = {
            **settings.STORAGES,
            "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
        }
    if start.check() != 0:  # Django starts and migrates, as in the app
        raise SystemExit("Huismus start niet")
    from huismus.core import cloud_backups
    from huismus.devices import identity, pairing, sync
    from huismus.devices import state as device_state
    from huismus.devices.store import FOLDER, FolderStore

    given = json.loads((fixtures / "kopie.json").read_text())
    folder = fixtures / "cloud" / "Apparaten"
    store = FolderStore(folder)
    linked = pairing.claim(store, given["code"], given["herstelcode"], "iPhone")
    cloud_backups.use_code(given["herstelcode"])
    identity.become_viewer(linked.letter)
    device_state.installation()
    device_state.update(
        place=FOLDER,
        folder=str(folder),
        identity=linked.manifest.identity,
        main_name=linked.manifest.main_name,
        seq=0,
        first_done=False,
    )
    if sync.viewer_round() is not True:
        raise SystemExit("de kopie kwam niet binnen")
    print("Gekoppeld in", data)  # noqa: T201


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
