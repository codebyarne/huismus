# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Takes the pictures for the Huismus site (huismus/website/pages.py), run by
scripts/site-beelden.sh:

    site_beelden.py <folder>

Writes <name>.<nl|en>.<light|dark>.webp for every name in site.MEDIA: a
screenshot, or a short animation (an animated WebP plays like a GIF, without
JS, and is far smaller). tests/website/test.py checks that all are there.

It also makes the picture a shared link shows (delen.<nl|en>.png: the logo,
the headline and the overview on white, one designed plate) and, through
scripts/site_fotos.py, the photos with the app on the laptop's screen.

Huismus runs as the desktop app does (HUISMUS_DESKTOP=true), in a temporary
folder away from data/, on a small made-up administration
(huismus/website/data.py), and on the same one without the KOR for the
VAT return and Verwerken. The animations issue invoices, so every round
starts its own server on a fresh copy of that administration. The Moneybird
import is filmed on an empty installation with the anonymised example export
from tests/fixtures/.
"""

import io
import os
import shutil
import socket
import subprocess  # nosec B404: this repo's own manage.py, never a shell
import sys
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import site_fotos
from PIL import Image
from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "moneybird-example-data" / "lindeboom_communicatie_2021.zip"
TOKEN = "site"
# The size of the desktop app's window, sharp on a retina screen.
VIEWPORT = {"width": 1280, "height": 800}
# The same screens as a phone shows them, for a visitor on a phone: a desktop
# screen shrunk to 350 px can't be read.
PHONE = {"width": 390, "height": 760}
# A part of a screen (Camera.detail): narrower, so the part is shown larger.
DETAIL = {"width": 1040, "height": 900}
# Narrower still, for a table that has to fit a narrow card on the site whole.
NARROW = {"width": 560, "height": 900}
SCALE = 2
# Animations have many frames, so fewer pixels each.
ANIMATION_WIDTH = 1280
LOCALES = {"nl": "nl-NL", "en": "en-GB"}
# The headline of the site's home page, on the picture a shared link shows.
HEADLINES = {
    "nl": "Je boekhouding op <span>je eigen computer</span>",
    "en": "Your bookkeeping on <span>your own computer</span>",
}
FONTS = ROOT / "huismus" / "core" / "static" / "core" / "fonts"
SHARE_PLATE = """<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: "Bricolage Grotesque"; font-weight: 200 800;
  src: url("{font}") format("woff2"); }}
body {{ margin: 0; width: 1200px; height: 630px; overflow: hidden; position: relative;
  background: #FFFFFF; color: #0C2325; }}
.logo {{ position: absolute; left: 72px; top: 72px; }}
.logo svg {{ display: block; width: auto; height: 64px; }}
h1 {{ position: absolute; left: 72px; top: 200px; width: 520px; margin: 0;
  font: 700 78px/1.02 "Bricolage Grotesque", sans-serif; letter-spacing: -0.032em; }}
h1 span {{ color: #B4184F; }}
.stage {{ position: absolute; left: 608px; top: 64px; width: 700px; height: 700px;
  border-radius: 32px; background: linear-gradient(#FCEBF1, #FFF7FA); }}
img {{ position: absolute; left: 640px; top: 96px; width: 920px; border-radius: 18px;
  border: 1px solid #E1E8E7; box-shadow: 0 30px 80px -20px rgb(12 35 37 / .28); }}
</style><div class="logo">{logo}</div><h1>{headline}</h1>
<div class="stage"></div><img src="{shot}">"""


def _env(data: Path, releases: Path) -> dict:
    return os.environ | {
        "HUISMUS_DATA_DIR": str(data),
        "SECRET_KEY": "site-beelden-only",
        "DEBUG": "true",
        "HUISMUS_DESKTOP": "true",
        "HUISMUS_WINDOW_TOKEN": TOKEN,
        # No update check against GitHub, and mail goes nowhere.
        "HUISMUS_RELEASES_URL": releases.as_uri(),
        "HUISMUS_EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend",
    }


def _manage(env: dict, *args: str) -> None:
    subprocess.run([sys.executable, "manage.py", *args], cwd=ROOT, env=env, check=True)  # nosec B603


def _prepare(work: Path) -> tuple[Path, Path, Path, Path]:
    """(the administration, the same one without the KOR, an empty
    installation, the fake release list)."""
    releases = work / "releases.json"
    releases.write_text("[]")
    administration, with_vat = work / "administratie", work / "zonder-kor"
    empty, backups = work / "leeg", work / "back-ups"
    for folder in (administration, with_vat, empty, backups):
        folder.mkdir()
    for folder in (administration, with_vat, empty):
        _manage(_env(folder, releases), "migrate", "--verbosity", "0")
    _manage(_env(with_vat, releases), "demo_data", "--yes", "--site", "--zonder-kor")
    env = _env(administration, releases)
    _manage(env, "demo_data", "--yes", "--site")
    # No "Huismus is bijgewerkt naar …" on the overview: it dates the picture.
    _manage(env, "shell", "-c", "from huismus.core import updates; updates.mark_seen()")
    # A backup folder with a backup in it, as after the first day.
    _manage(
        env,
        "shell",
        "-c",
        "from pathlib import Path; from huismus.core import auto_backups; "
        f"auto_backups.choose_folder(Path({str(backups)!r})); auto_backups.make_backup()",
    )
    return administration, with_vat, empty, releases


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def server(pristine: Path, releases: Path):
    """A server on a fresh copy of `pristine`; yields its address."""
    with tempfile.TemporaryDirectory() as copy:
        data = Path(copy) / "data"
        shutil.copytree(pristine, data)
        port = _free_port()
        process = subprocess.Popen(  # nosec B603: our own runserver
            [sys.executable, "manage.py", "runserver", f"127.0.0.1:{port}", "--noreload"],
            cwd=ROOT,
            env=_env(data, releases),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        url = f"http://127.0.0.1:{port}"
        try:
            for _ in range(100):
                try:
                    urllib.request.urlopen(url + "/offline/", timeout=1)  # nosec B310: localhost
                    break
                except urllib.error.HTTPError:
                    break  # It answers (the desktop app refuses a browser without its token).
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError(f"Huismus start niet op {url}.")
            yield url
        finally:
            process.terminate()
            process.wait()


def _image(png: bytes, width: int | None = None) -> Image.Image:
    image = Image.open(io.BytesIO(png)).convert("RGB")
    if width and image.width != width:
        image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
    return image


class Camera:
    def __init__(self, page: Page, base: str, out: Path, suffix: str):
        self.page = page
        self.base = base
        self.out = out
        self.suffix = suffix

    def go(self, path: str) -> None:
        self.page.goto(self.base + path)
        self.page.wait_for_load_state("networkidle")

    def still(self, name: str, path: str, desktop: bool = True) -> None:
        """The screen at `path`, as a phone shows it and (unless not
        `desktop`) as the desktop app's window."""
        for viewport, kind in ((PHONE, ".phone"), (VIEWPORT, ""))[: 2 if desktop else 1]:
            self.page.set_viewport_size(viewport)
            self.go(path)
            _image(self.page.screenshot()).save(
                self.out / f"{name}.{self.suffix}{kind}.webp", quality=82, method=6
            )

    def detail(
        self, name: str, path: str, first: str, last: str, viewport=DETAIL, kind: str = ""
    ) -> None:
        """A part of a screen, from the top of `first` to the bottom of `last`
        (CSS selectors), so it can be shown large enough to read. `kind`
        ".phone" for the same part as a phone shows it."""
        self.page.set_viewport_size(viewport)
        self.go(path)
        if viewport == PHONE:
            # A phone's menu bar sticks to the window, so it would lie across the part.
            self.page.add_style_tag(content=".tabbar { display: none }")
        top = self.page.locator(first).first.bounding_box()
        bottom = self.page.locator(last).first.bounding_box()
        margin = 14  # less than the gap between two cards: nothing of the next one shows
        clip = {
            "x": top["x"] - margin,
            "y": top["y"] - margin,
            "width": max(top["width"], bottom["width"]) + 2 * margin,
            "height": bottom["y"] + bottom["height"] - top["y"] + 2 * margin,
        }
        png = self.page.screenshot(clip=clip, full_page=True)
        _image(png).save(self.out / f"{name}.{self.suffix}{kind}.webp", quality=84, method=6)

    def animation(self, name: str, steps) -> None:
        """steps: (an action or None, how long its frame shows, in ms)."""
        frames, durations = [], []
        for action, ms in steps:
            if action:
                action()
                self.page.wait_for_load_state("networkidle")
                self.page.wait_for_timeout(250)
            frames.append(_image(self.page.screenshot(), ANIMATION_WIDTH))
            durations.append(ms)
        frames[0].save(
            self._file(name),
            save_all=True,
            append_images=frames[1:],
            duration=durations,
            loop=0,
            quality=72,
            method=6,
        )

    def _file(self, name: str) -> Path:
        return self.out / f"{name}.{self.suffix}.webp"


def administration(camera: Camera) -> None:
    page = camera.page
    camera.still("overzicht", "/")
    # A part that matches its heading on the site: the year with its totals
    # and the CSV download.
    camera.detail("jaar", "/rapporten/jaaroverzicht/", ".page-head", ".grid-3")
    camera.page.set_viewport_size(VIEWPORT)

    # The draft on the overview: a line more, issue it, and it gets paid.
    camera.go("/facturen/")
    draft = page.locator("tr:has(.pill-concept) a").first.get_attribute("href")
    camera.go(draft)

    # The editor always has an empty line under the last one.
    def to_lines():
        page.locator(".line-desc").nth(1).scroll_into_view_if_needed()

    def describe(text):
        return lambda: page.locator(".line-desc").nth(1).fill(text)

    def amounts():
        page.locator(".line-qty").nth(1).fill("3")
        page.locator(".line-price input").nth(1).fill("85")
        page.locator(".line-price input").nth(1).press("Tab")

    camera.animation(
        "factuur-maken",
        [
            (None, 1400),
            (to_lines, 600),
            (describe("Bannering"), 250),
            (describe("Banners voor social media"), 700),
            (amounts, 1800),
            (lambda: page.locator("#uitgeven-knop").click(), 2400),
            (lambda: page.locator("#uitgeven button[value=uitgeven]").click(), 2200),
            (lambda: page.locator("[command=show-modal][commandfor=betaling]").click(), 1400),
            (lambda: page.locator("#betaling [type=submit]").click(), 3000),
        ],
    )


def without_kor(camera: Camera) -> None:
    """What only someone who charges VAT sees (issue #130): the last finished
    quarter per box down to "Te betalen", and a receipt an AI service read
    beside the fields. Each also as a phone shows it, for a narrow screen."""
    vat_return = ("/rapporten/btw-aangifte/", "section:has(#rubrieken)", "section:has(#uitkomst)")
    camera.detail("btw-aangifte", *vat_return, viewport=NARROW)
    camera.detail("btw-aangifte", *vat_return, viewport=PHONE, kind=".phone")
    # Wide: the receipt with the fields beside it, down to the line's amount,
    # VAT and rate: what only someone without the KOR fills in.
    camera.detail("verwerken", "/uitgaven/verwerken/", ".process", "select[name$=vat_rate]")
    # Phone: the receipt, and under it what Huismus says it did.
    camera.detail(
        "verwerken", "/uitgaven/verwerken/", ".process-receipt", "#nakijken", PHONE, ".phone"
    )
    camera.page.set_viewport_size(VIEWPORT)


def empty(camera: Camera) -> None:
    page = camera.page
    camera.go("/importeren/")

    def choose():
        page.locator("input[name=files]").set_input_files(FIXTURE)

    camera.animation(
        "importeren",
        [
            (None, 1200),
            (choose, 1200),
            (lambda: page.locator("form button.btn-primary[type=submit]").first.click(), 3200),
            (lambda: page.locator("button[form=doorvoeren]").click(), 3600),
        ],
    )


def share_image(browser: Browser, out: Path, language: str) -> None:
    """delen.<language>.png, 1200 × 630: what LinkedIn and chat apps show with
    a link to the site. White like the site, with the logo, the headline (its
    last words in raspberry) and the overview on a soft raspberry frame (the
    owner, 2026-11-19; it was dark since 2026-11-18)."""
    page = browser.new_page(viewport={"width": 1200, "height": 630})
    plate = out / "delen.html"
    plate.write_text(
        SHARE_PLATE.format(
            font=(FONTS / "bricolage-grotesque-latin-opsz-normal.woff2").as_uri(),
            logo=(ROOT / "docs" / "design" / "icons" / "logo.svg").read_text(),
            headline=HEADLINES[language],
            shot=(out / f"overzicht.{language}.light.webp").resolve().as_uri(),
        ),
        encoding="utf-8",
    )
    page.goto(plate.resolve().as_uri())
    page.evaluate("document.fonts.ready")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=out / f"delen.{language}.png")
    page.close()
    plate.unlink()


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work, sync_playwright() as playwright:
        administration_dir, with_vat_dir, empty_dir, releases = _prepare(Path(work))
        for language, locale in LOCALES.items():
            # LANGUAGE: on Linux a date field follows it, not --lang, in every scene.
            browser = playwright.chromium.launch(
                args=[f"--lang={locale}"], env=os.environ | {"LANGUAGE": locale.replace("-", "_")}
            )
            for scheme in ("light", "dark"):
                for pristine, scene in (
                    (administration_dir, administration),
                    (with_vat_dir, without_kor),
                    (empty_dir, empty),
                ):
                    with server(pristine, releases) as url:
                        context = browser.new_context(
                            viewport=VIEWPORT,
                            device_scale_factor=SCALE,
                            locale=locale,
                            color_scheme=scheme,
                            reduced_motion="reduce",
                        )
                        # The app's own language switch keeps the choice in this cookie.
                        context.add_cookies(
                            [{"name": "django_language", "value": language, "url": url}]
                        )
                        page = context.new_page()
                        page.goto(f"{url}/desktop/start/?token={TOKEN}")
                        scene(Camera(page, url, out, f"{language}.{scheme}"))
                        context.close()
                        print(f"{language} {scheme} {scene.__name__}: klaar", flush=True)
            share_image(browser, out, language)
            browser.close()
    site_fotos.main(out)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
