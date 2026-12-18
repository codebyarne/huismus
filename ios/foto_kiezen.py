# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Choose a photo for a new expense in the simulator, by tapping as a person
does (idb), and show what happened: the photo chooser of iOS gave the form no
file on a real iPhone (TestFlight build 102, #74 step 6d-3). Only the
standard library and the idb command; it runs on the Mac of GitHub.

    python3 ios/foto_kiezen.py <udid> <folder for screenshots>
"""

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

XCRUN = shutil.which("xcrun") or "/usr/bin/xcrun"
IDB = shutil.which("idb") or "idb"


def idb(*args: str) -> str:
    return subprocess.run(
        [IDB, *args, "--udid", UDID], capture_output=True, text=True, check=False
    ).stdout


def elements() -> list[dict]:
    try:
        return json.loads(idb("ui", "describe-all", "--json"))
    except json.JSONDecodeError:
        return []


def labels() -> list[str]:
    return [str(e.get("AXLabel") or "") for e in elements() if e.get("AXLabel")]


def tap_label(*wanted: str) -> bool:
    for element in elements():
        label = str(element.get("AXLabel") or "")
        if any(w.lower() in label.lower() for w in wanted):
            frame = element["frame"]
            x = frame["x"] + frame["width"] / 2
            y = frame["y"] + frame["height"] / 2
            print(f"Tik op {label!r} ({x:.0f}, {y:.0f})")  # noqa: T201
            idb("ui", "tap", str(int(x)), str(int(y)))
            return True
    print(f"Niet gevonden: {wanted}; wel: {labels()[:40]}")  # noqa: T201
    return False


def shot(name: str) -> None:
    subprocess.run(
        [XCRUN, "simctl", "io", UDID, "screenshot", str(FOLDER / f"foto-{PREFIX}{name}.png")],
        capture_output=True,
        check=False,
    )


def main() -> None:
    shot("1-formulier")
    print("Op het scherm:", labels()[:60])  # noqa: T201
    # idb sees the window but not the page inside it: then the receipt
    # field by its place on an iPhone (the middle of the dashed box, in
    # points, from the screenshot of the form).
    if not tap_label("Bonnetje toevoegen", "Sleep een bonnetje", "Drop a receipt"):
        print("Tik op het bonnetjesvak (200, 450)")  # noqa: T201
        idb("ui", "tap", "200", "450")
    time.sleep(4)
    shot("2-keuze")
    print("Na de tik:", labels()[:40])  # noqa: T201
    tap_label("Photo Library", "Fotobibliotheek", "Foto")
    time.sleep(6)
    shot("3-kiezer")
    print("In de kiezer:", labels()[:40])  # noqa: T201
    # The picker of iOS runs in its own process: its photos may not be in
    # the list. Then the first photo in the grid, top left, below the
    # banner about private access (in points, from the screenshot).
    if not tap_label("Photo, ", "Foto, "):
        idb("ui", "tap", "66", "380")
    time.sleep(3)
    shot("3b-foto")
    # iOS 26 opens the photo large, with a blue check mark at the top right
    # that confirms the choice (in points, from the screenshot).
    if not tap_label("Add", "Toevoegen", "Done", "Gereed"):
        print("Tik op het vinkje (363, 110)")  # noqa: T201
        idb("ui", "tap", "363", "110")
    time.sleep(8)
    shot("4-terug")
    print("Terug in Huismus:", labels()[:60])  # noqa: T201


if __name__ == "__main__":
    UDID = sys.argv[1]
    FOLDER = Path(sys.argv[2])
    PREFIX = sys.argv[3] if len(sys.argv) > 3 else ""
    main()
