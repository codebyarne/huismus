# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The screens of the linking clip (scripts/promo/film/src/Koppelen.tsx):
Huismus on a computer, the main device, and the app on an iPhone that is
linked to it as a viewer. Run by scripts/promo-film.sh koppelen:

    promo_koppelen.py <folder>

Writes into <folder>:

- computer-overzicht.png, computer-uitgaven.png: the computer, 1440 wide.
- iphone-overzicht.png, iphone-bonnetje.png: the iPhone, as the App Store
  pictures show it (scripts/app_store_beelden.py, whose set-up this uses).
- koppelen.json: the sizes, and where the receipt's row is on the computer.

Both run on the site's small, made-up administration (demo_data --site), in
a temporary folder away from data/. Nothing is real.
"""

import json
import sys
import tempfile
from pathlib import Path

from app_store_beelden import (
    IPHONE,
    NO_FEEDBACK,
    TOKEN,
    _env,
    _manage,
    _prepare,
    keep_clear,
    server,
)
from playwright.sync_api import Page, sync_playwright

COMPUTER = {"width": 1440, "height": 900}
FRESH_COPY = """
from dataclasses import replace
from django.utils import timezone
from huismus.devices import state
now = timezone.localtime().replace(hour=9, minute=38, second=0, microsecond=0).isoformat()
state.save(replace(state.load(), copy_at=now, last_success=now))
"""
# The expense that goes from the phone to the computer in the clip.
RECEIPT = "Kantoorcentrum"


def _main_device(work: Path) -> tuple[Path, Path]:
    """The same administration as the iPhone's, on the computer that is its
    main device (no HUISMUS_IOS, not a viewer)."""
    releases = work / "releases.json"
    releases.write_text("[]")
    data = work / "administratie"
    data.mkdir()
    env = _env(data, releases) | {"HUISMUS_IOS": "false"}
    _manage(env, "migrate", "--verbosity", "0")
    _manage(env, "demo_data", "--yes", "--site", "--zonder-kor")
    return data, releases


def _take(page: Page, path: Path) -> None:
    page.wait_for_load_state("networkidle")
    page.add_style_tag(content=NO_FEEDBACK)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(200)
    page.screenshot(path=path)


def _row_link(page: Page, base: str, text: str) -> str:
    page.goto(base + "/uitgaven/")
    row = page.locator(f"tr:has-text({text!r}), li:has-text({text!r})").first
    return row.locator("a").first.get_attribute("href")


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    found: dict = {"computer": COMPUTER, "iphone": IPHONE.viewport}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--lang=nl-NL"])

        # The iPhone: a linked viewer of "Huismus thuis".
        with tempfile.TemporaryDirectory() as work:
            pristine, releases = _prepare(Path(work))
            # The copy is of a moment ago, so the bar reads "Stand van 09:38".
            _manage(_env(pristine, releases), "shell", "-c", FRESH_COPY)
            with server(pristine, releases) as url:
                context = browser.new_context(
                    viewport=IPHONE.viewport,
                    device_scale_factor=IPHONE.scale,
                    locale="nl-NL",
                    reduced_motion="reduce",
                    color_scheme="light",
                )
                keep_clear(context, IPHONE)
                page = context.new_page()
                page.goto(f"{url}/desktop/start/?token={TOKEN}")
                page.goto(url + "/")
                _take(page, out / "iphone-overzicht.png")
                page.goto(url + _row_link(page, url, RECEIPT))
                _take(page, out / "iphone-bonnetje.png")
                context.close()

        # The computer: the main device, where the expense arrives.
        with tempfile.TemporaryDirectory() as work:
            pristine, releases = _main_device(Path(work))
            with server(pristine, releases, ios=False) as url:
                context = browser.new_context(
                    viewport=COMPUTER,
                    device_scale_factor=2,
                    locale="nl-NL",
                    reduced_motion="reduce",
                    color_scheme="light",
                )
                page = context.new_page()
                page.goto(f"{url}/desktop/start/?token={TOKEN}")
                page.goto(url + "/")
                _take(page, out / "computer-overzicht.png")
                page.goto(url + "/uitgaven/")
                box = page.locator(f"tr:has-text({RECEIPT!r})").first.bounding_box()
                found["row"] = [box["x"], box["y"], box["width"], box["height"]]
                _take(page, out / "computer-uitgaven.png")
                context.close()
        browser.close()
    (out / "koppelen.json").write_text(json.dumps(found, indent=2))
    print(f"{out}: schermen voor de film over koppelen", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
