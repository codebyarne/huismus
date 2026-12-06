# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A main device for the tests of the app (issue #74, step 6c): Huismus as on
a computer (with pyrage), with fictive data, writes a copy and a link code
into a folder, as it would into your cloud. The tests in ios/tests/ link the
app with it, fetch and decrypt the copy, and add an expense.

    uv run python ios/maak_kopie.py <folder>

Writes <folder>/cloud/Apparaten/ (the copy) and <folder>/kopie.json (the
link code and the recovery code; both fictive, only for the test). The
administration of this main device lives in a temporary folder and is gone
afterwards; nothing of yours is read.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# A fictive recovery code, the same as in tests/devices/conftest.py.
RECOVERY_CODE = "K7QM8XWR3HTPV9CN4FJD2BYE"


def main(out: Path) -> None:
    sys.path.insert(0, str(ROOT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "huismus.config.settings"
    os.environ["HUISMUS_DATA_DIR"] = tempfile.mkdtemp(prefix="huismus-hoofdapparaat-")
    os.environ.setdefault("SECRET_KEY", "alleen-voor-de-test")
    import django

    django.setup()
    from django.conf import settings
    from django.core.management import call_command

    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    call_command("migrate", verbosity=0)
    from huismus.core import cloud_backups
    from huismus.demo.basic import create_demo_data
    from huismus.devices import pairing, sync
    from huismus.devices.store import FOLDER, FolderStore

    create_demo_data()
    cloud_backups.use_code(RECOVERY_CODE)
    cloud = out / "cloud" / "Apparaten"
    cloud.parent.mkdir(parents=True, exist_ok=True)
    sync.turn_on(FOLDER, str(cloud))
    if not sync.main_round():
        raise SystemExit("geen kopie geschreven")
    # A real code lives 10 minutes; building the app takes longer than that,
    # and the tests on the iPad run after those on the iPhone. Only here.
    from datetime import timedelta

    pairing.LIFETIME = timedelta(hours=6)
    code = pairing.new_code(FolderStore(cloud), "Huismus thuis").code
    (out / "kopie.json").write_text(json.dumps({"code": code, "herstelcode": RECOVERY_CODE}))
    print("Kopie en koppelcode in", out)  # noqa: T201


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
