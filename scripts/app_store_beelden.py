# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pictures for the App Store and for the site and social media: real
screens of the app for iPhone and iPad, in a device frame, with a short
headline above. Run by scripts/app-store-beelden.sh:

    app_store_beelden.py <folder>

Writes into <folder>:

- appstore/<toestel>-<n>-<naam>.<nl|en>.png: what App Store Connect asks
  for (2026-12-09): iPhone 6.9" 1320 x 2868, iPad 13" 2064 x 2752, PNG
  without transparency.
- liggend.<nl|en>.png (1200 x 630) and vierkant.<nl|en>.png (1080 x 1080):
  iPhone and iPad together, for the site and social media.
- The bare screens go to a temporary folder, or to $HUISMUS_SCHERMEN
  to keep them (for a design in Claude Design).

Huismus runs as the app does (HUISMUS_IOS=true) and as a linked iPhone or
iPad is: a viewer of a main device ("Huismus thuis"), on the small,
made-up administration of the site's pictures (demo_data --site), in a
temporary folder away from data/. Nothing is real.

A browser has no clock and no home bar above and under the page, so the
room the app keeps for them (env(safe-area-inset-*), huismus.css .ios-app)
is set here to an iPhone's and an iPad's, and the frame draws them.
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
from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TOKEN = "appstore"
FONTS = ROOT / "huismus" / "core" / "static" / "core" / "fonts"
LOCALES = {"nl": "nl-NL", "en": "en-GB"}


@dataclass(frozen=True)
class Device:
    name: str
    # The screen in CSS pixels and its scale, as the real device has it.
    viewport: dict
    scale: int
    # The room for the clock (top) and the home bar (bottom), in CSS pixels.
    top: int
    bottom: int
    # What App Store Connect asks for, in pixels.
    store: tuple[int, int]


IPHONE = Device("iphone", {"width": 440, "height": 956}, 3, 62, 34, (1320, 2868))
IPAD = Device("ipad", {"width": 1032, "height": 1376}, 2, 24, 20, (2064, 2752))
DEVICES = (IPHONE, IPAD)


# -- The administration and the server -------------------------------------------


def _env(data: Path, releases: Path) -> dict:
    return os.environ | {
        "HUISMUS_DATA_DIR": str(data),
        "SECRET_KEY": "app-store-beelden-only",
        "DEBUG": "true",
        "HUISMUS_DESKTOP": "true",
        "HUISMUS_IOS": "true",
        "HUISMUS_WINDOW_TOKEN": TOKEN,
        "HUISMUS_RELEASES_URL": releases.as_uri(),
        "HUISMUS_EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend",
    }


def _manage(env: dict, *args: str) -> None:
    subprocess.run([sys.executable, "manage.py", *args], cwd=ROOT, env=env, check=True)  # nosec B603


# A linked iPhone: a viewer that has read the main device's first copy.
BECOME_VIEWER = """
from huismus.devices import identity, state
identity.become_viewer("B")
state.save(state.State(place="folder", folder={folder!r}, first_done=True, seq=1,
    copy_at="2026-12-09T09:38:00+01:00", last_success="2026-12-09T09:38:00+01:00",
    main_name="Huismus thuis"))
from huismus.core import updates
updates.mark_seen()
"""


def _prepare(work: Path) -> tuple[Path, Path]:
    releases = work / "releases.json"
    releases.write_text("[]")
    data = work / "administratie"
    (work / "Apparaten").mkdir()
    data.mkdir()
    env = _env(data, releases)
    _manage(env, "migrate", "--verbosity", "0")
    _manage(env, "demo_data", "--yes", "--site", "--zonder-kor")
    _manage(env, "shell", "-c", BECOME_VIEWER.format(folder=str(work / "Apparaten")))
    return data, releases


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def server(pristine: Path, releases: Path, ios: bool = True):
    """Huismus on a free port, on a copy of `pristine`: as the app on an
    iPhone or iPad, or with ios=False as on a computer."""
    with tempfile.TemporaryDirectory() as copy:
        data = Path(copy) / "data"
        shutil.copytree(pristine, data)
        port = _free_port()
        process = subprocess.Popen(  # nosec B603: our own runserver
            [sys.executable, "manage.py", "runserver", f"127.0.0.1:{port}", "--noreload"],
            cwd=ROOT,
            env=_env(data, releases) | {"HUISMUS_IOS": str(ios).lower()},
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
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError(f"Huismus start niet op {url}.")
            yield url
        finally:
            process.terminate()
            process.wait()


# -- The screens ---------------------------------------------------------------------

# Not in a picture for the store: a button for testers, on every page.
NO_FEEDBACK = "#feedback-knop { display: none !important; }"


def keep_clear(context, device: Device) -> None:
    """A browser has no clock and no home bar, so env(safe-area-inset-*) is 0.
    Serve huismus.css with an iPhone's or iPad's values in its place, so every
    rule that keeps clear of them (the head, the tab bar, the action bar)
    does as in the app."""

    def serve(route):
        response = route.fetch()
        css = response.text()
        for side, value in (("top", device.top), ("bottom", device.bottom)):
            css = css.replace(f"env(safe-area-inset-{side})", f"{value}px")
        for side in ("left", "right"):
            css = css.replace(f"env(safe-area-inset-{side})", "0px")
        route.fulfill(response=response, body=css)

    context.route("**/huismus.css*", serve)


@dataclass(frozen=True)
class Scene:
    name: str
    headline: dict  # per language; the words in <em> get the site's raspberry
    subline: dict


SCENES = (
    Scene(
        "overzicht",
        {"nl": "Je cijfers in <em>één blik</em>", "en": "Your numbers <em>at a glance</em>"},
        {
            "nl": "Omzet, winst en wat er nog binnen moet komen.",
            "en": "Revenue, profit and what is still to come in.",
        },
    ),
    Scene(
        "bonnetje",
        {
            "nl": "Je bonnetje, <em>meteen bewaard</em>",
            "en": "Your receipt, <em>saved right away</em>",
        },
        {
            "nl": "Maak een foto en vul de uitgave in. Hij gaat vanzelf naar je computer.",
            "en": "Snap a photo and add the expense. It goes to your computer by itself.",
        },
    ),
    Scene(
        "factuur-maken",
        {"nl": "Een factuur, <em>ook onderweg</em>", "en": "An invoice, <em>on the go</em>"},
        {
            "nl": "Kies je klant, zet er een regel op, klaar.",
            "en": "Pick a client, add a line, done.",
        },
    ),
    Scene(
        "facturen",
        {
            "nl": "Je facturen <em>altijd bij je</em>",
            "en": "Your invoices, <em>always with you</em>",
        },
        {"nl": "Zie wat betaald is en wat te laat.", "en": "See what is paid and what is late."},
    ),
    Scene(
        "betaald",
        {"nl": "Zie meteen <em>wat er binnen is</em>", "en": "See at once <em>what came in</em>"},
        {"nl": "Elke factuur met zijn betalingen.", "en": "Every invoice with its payments."},
    ),
    Scene(
        "jaar",
        {"nl": "Je jaar <em>op een rij</em>", "en": "Your year <em>in one view</em>"},
        {
            "nl": "Omzet, kosten en winst van je hele jaar.",
            "en": "Revenue, costs and profit for your whole year.",
        },
    ),
)


class Camera:
    """Takes the bare screens of one device in one language."""

    def __init__(self, page: Page, base: str, device: Device, out: Path, language: str):
        self.page, self.base, self.device = page, base, device
        self.out, self.language = out, language

    def go(self, path: str) -> None:
        self.page.goto(self.base + path)
        self.page.wait_for_load_state("networkidle")

    def take(self, name: str) -> Path:
        d = self.device
        self.page.add_style_tag(content=NO_FEEDBACK)
        self.page.evaluate("document.fonts.ready")
        self.page.wait_for_timeout(150)
        path = self.out / f"{d.name}-{name}.{self.language}.png"
        self.page.screenshot(path=path)
        return path

    def link(self, list_path: str, text: str) -> str:
        """The address a row with `text` in it leads to."""
        self.go(list_path)
        row = self.page.locator(f"tr:has-text({text!r}), li:has-text({text!r})").first
        return row.locator("a").first.get_attribute("href")


def screens(camera: Camera) -> None:
    page = camera.page
    camera.go("/")
    # Without compiled translations the English app is Dutch.
    if page.locator("html").get_attribute("lang") != camera.language:
        raise RuntimeError(f"De app is niet in het {camera.language}: compilemessages gedraaid?")
    camera.take("overzicht")

    camera.go("/facturen/nieuw/")
    combo = page.locator(".doc-head [role=combobox]").first
    combo.fill("Studio")
    page.get_by_role("option", name="Studio Noordwind").click()
    describe = "Logo en huisstijl" if camera.language == "nl" else "Logo and house style"
    page.locator(".line-desc").first.fill(describe)
    page.locator(".line-qty").first.fill("1")
    page.locator(".line-price input").first.fill("850")
    page.locator(".line-price input").first.press("Tab")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(600)  # the live totals (HTMX, 400 ms)
    if camera.device is IPHONE:
        # On a phone the paper is taller than the screen: from "Factuur" and
        # the client down; the total stays in view in the bar at the bottom.
        top = page.locator(".doc-kind").bounding_box()["y"]
        page.evaluate(f"window.scrollBy(0, {top} - {IPHONE.top + 56 + 24})")
    page.locator(":focus").evaluate("e => e.blur()")
    camera.take("factuur-maken")

    camera.go(camera.link("/uitgaven/", "Kantoorcentrum"))
    camera.take("bonnetje")

    camera.go("/facturen/")
    camera.take("facturen")

    camera.go(camera.link("/facturen/", "2026-0005"))
    camera.take("betaald")

    camera.go("/rapporten/jaaroverzicht/")
    camera.take("jaar")


# -- The plates ----------------------------------------------------------------------

# Site colours (huismus.css, site.css): ink, petrol, the site's raspberry,
# and its pink on petrol. Light and petrol plates take turns in the store.
STYLE = """
@font-face { font-family: "Bricolage Grotesque"; font-weight: 200 800;
  src: url("{bricolage}") format("woff2"); }
@font-face { font-family: "Inter"; font-weight: 100 900; src: url("{inter}") format("woff2"); }
* { box-sizing: border-box; }
html, body { margin: 0; }
body { width: {width}px; height: {height}px; overflow: hidden; position: relative;
  font-family: "Inter", sans-serif; -webkit-font-smoothing: antialiased; }
.light { background: linear-gradient(180deg, #FFFFFF 0%, #E8F1F0 100%); color: #0C2325; }
.light em { color: #B4184F; }
.light .sub { color: #3E5658; }
.petrol { background: radial-gradient(120% 80% at 50% 0%, #0D6B6E 0%, #0B4F51 55%, #083B3D 100%);
  color: #FFFFFF; }
.petrol em { color: #FF9DBE; }
.petrol .sub { color: #CFE5E3; }
h1 { margin: 0; font-family: "Bricolage Grotesque", sans-serif; font-weight: 700;
  letter-spacing: -0.03em; line-height: 1.02; text-wrap: balance; }
h1 em { font-style: normal; }
.sub { margin: 0; font-weight: 500; text-wrap: balance; }
.logo svg { height: 40px; width: auto; display: block; }

/* A device: a dark rim, the screen in it, the clock and the home bar on it. */
.device { position: absolute; background: #10191A; box-shadow: 0 0 0 1.5px #3A4546 inset,
  0 40px 90px -30px rgb(4 20 21 / .55), 0 12px 30px -12px rgb(4 20 21 / .35); }
.device .screen { position: absolute; overflow: hidden; background: #F1F5F4; }
.device .screen img { display: block; width: 100%; height: 100%; }
.status { position: absolute; left: 0; right: 0; top: 0; display: flex; align-items: center;
  justify-content: space-between; color: #0C2325; font-weight: 600; letter-spacing: -0.01em; }
.status .icons { display: flex; align-items: center; }
.status svg { display: block; }
.island { position: absolute; left: 50%; transform: translateX(-50%); background: #000; }
.homebar { position: absolute; left: 50%; transform: translateX(-50%); background: #0C2325;
  border-radius: 99px; }
"""

# The signal, wifi and battery of the clock line, drawn as iOS draws them.
WIFI = (
    "M8 2.2c2.3 0 4.4.9 6 2.4l1.2-1.3C13.3 1.5 10.8.4 8 .4S2.7 1.5.8 3.3L2 4.6c1.6-1.5 3.7-2.4"
    " 6-2.4zm0 3.6c1.3 0 2.5.5 3.4 1.3l1.2-1.3C11.4 4.7 9.8 4 8 4s-3.4.7-4.6 1.8l1.2 1.3c.9-.8"
    " 2.1-1.3 3.4-1.3zm0 3.6c-.5 0-1 .2-1.3.5L8 11.6l1.3-1.7c-.3-.3-.8-.5-1.3-.5z"
)
ICONS = """<svg viewBox="0 0 18 12" width="{s18}" height="{s12}"><g fill="currentColor">
<rect x="0" y="8" width="3" height="4" rx=".8"/><rect x="5" y="5.5" width="3" height="6.5" rx=".8"/>
<rect x="10" y="3" width="3" height="9" rx=".8"/><rect x="15" y="0" width="3" height="12" rx=".8"/>
</g></svg><svg viewBox="0 0 16 12" width="{s16}" height="{s12}">
<path fill="currentColor" d="{wifi}"/></svg>
<svg viewBox="0 0 27 13" width="{s27}" height="{s13}">
<rect x=".5" y=".5" width="23" height="12" rx="3.6" fill="none" stroke="currentColor" opacity=".4"/>
<rect x="2" y="2" width="20" height="9" rx="2.3" fill="currentColor"/>
<path d="M25 4.5v4c.8-.3 1.4-1.1 1.4-2s-.6-1.7-1.4-2z" fill="currentColor" opacity=".45"/></svg>"""


def _icons(scale: float) -> str:
    sizes = {f"s{n}": round(n * scale, 2) for n in (12, 13, 16, 18, 27)}
    return ICONS.format(wifi=WIFI, **sizes)


def _px(value: float) -> str:
    return f"{value:.2f}px"


def iphone(screen: Path, width: float, left: float, top: float) -> str:
    """An iPhone with Dynamic Island, `width` wide (CSS px), its screen
    440 x 956 points as the real one."""
    rim = 15 * width / 470  # the frame is 470 wide for a 440 screen
    screen_w = width - 2 * rim
    pt = screen_w / 440  # one point of the phone's screen
    screen_h = 956 * pt
    frame = (
        f"left:{_px(left)};top:{_px(top)};width:{_px(width)};"
        f"height:{_px(screen_h + 2 * rim)};border-radius:{_px(rim + 62 * pt)}"
    )
    glass = (
        f"left:{_px(rim)};top:{_px(rim)};width:{_px(screen_w)};"
        f"height:{_px(screen_h)};border-radius:{_px(62 * pt)}"
    )
    status = (
        f"height:{_px(62 * pt)};padding:{_px(4 * pt)} {_px(34 * pt)} 0 {_px(54 * pt)};"
        f"font-size:{_px(17 * pt)}"
    )
    island = (
        f"top:{_px(11 * pt)};width:{_px(126 * pt)};height:{_px(37 * pt)};"
        f"border-radius:{_px(20 * pt)}"
    )
    homebar = f"bottom:{_px(8 * pt)};width:{_px(140 * pt)};height:{_px(5 * pt)}"
    return (
        f'<div class="device" style="{frame}"><div class="screen" style="{glass}">'
        f'<img src="{screen.as_uri()}">'
        f'<div class="status" style="{status}"><span>9:41</span>'
        f'<span class="icons" style="gap:{_px(7 * pt)}">{_icons(pt)}</span></div>'
        f'<div class="island" style="{island}"></div>'
        f'<div class="homebar" style="{homebar}"></div></div></div>'
    )


# The iPad shows the date beside the clock.
DATES = {"nl": "wo 9 dec", "en": "Wed 9 Dec"}


def ipad(screen: Path, language: str, width: float, left: float, top: float) -> str:
    """An iPad Pro 13", `width` wide, its screen 1032 x 1376 points as the real one."""
    rim = 24 * width / 1080
    screen_w = width - 2 * rim
    pt = screen_w / 1032
    screen_h = 1376 * pt
    frame = (
        f"left:{_px(left)};top:{_px(top)};width:{_px(width)};"
        f"height:{_px(screen_h + 2 * rim)};border-radius:{_px(rim + 18 * pt)}"
    )
    glass = (
        f"left:{_px(rim)};top:{_px(rim)};width:{_px(screen_w)};"
        f"height:{_px(screen_h)};border-radius:{_px(18 * pt)}"
    )
    status = f"height:{_px(24 * pt)};padding:0 {_px(22 * pt)};font-size:{_px(13 * pt)}"
    homebar = f"bottom:{_px(7 * pt)};width:{_px(300 * pt)};height:{_px(5 * pt)}"
    return (
        f'<div class="device" style="{frame}"><div class="screen" style="{glass}">'
        f'<img src="{screen.as_uri()}">'
        f'<div class="status" style="{status}"><span>9:41&nbsp;&nbsp;{DATES[language]}</span>'
        f'<span class="icons" style="gap:{_px(6 * pt)}">{_icons(0.8 * pt)}</span></div>'
        f'<div class="homebar" style="{homebar}"></div></div></div>'
    )


def _plate(width: int, height: int, theme: str, body: str) -> str:
    bricolage = FONTS / "bricolage-grotesque-latin-ext-opsz-normal.woff2"
    style = (
        STYLE.replace("{bricolage}", bricolage.as_uri())
        .replace("{inter}", (FONTS / "inter-latin-ext-wght-normal.woff2").as_uri())
        .replace("{width}", str(width))
        .replace("{height}", str(height))
    )
    return (
        f'<!doctype html><meta charset="utf-8"><style>{style}</style>'
        f'<body class="{theme}">{body}</body>'
    )


def _headline(head: str, sub: str, box: str, size: int, sub_size: int, gap: int) -> str:
    return (
        f'<div style="position:absolute;{box}"><h1 style="font-size:{size}px">{head}</h1>'
        f'<p class="sub" style="font-size:{sub_size}px;margin-top:{gap}px">{sub}</p></div>'
    )


def _logo() -> str:
    return (ROOT / "docs" / "design" / "icons" / "logo.svg").read_text()


def store_plate(device: Device, scene: Scene, index: int, language: str, shots: Path) -> str:
    """One picture for the store: light and petrol take turns."""
    theme = "light" if index % 2 == 0 else "petrol"
    screen = shots / f"{device.name}-{scene.name}.{language}.png"
    head, sub = scene.headline[language], scene.subline[language]
    w, h = device.viewport["width"], device.viewport["height"]
    if device is IPHONE:
        text = _headline(head, sub, "left:28px;right:28px;top:64px;text-align:center", 46, 18, 14)
        picture = iphone(screen, 322, (w - 322) / 2, 246)
    else:
        text = _headline(head, sub, "left:80px;right:80px;top:84px;text-align:center", 68, 24, 18)
        picture = ipad(screen, language, 780, (w - 780) / 2, 310)
    return _plate(w, h, theme, text + picture)


MARKETING_HEADLINE = {
    "nl": "Je boekhouding, <em>ook op je iPhone en iPad</em>",
    "en": "Your bookkeeping, <em>on iPhone and iPad too</em>",
}
MARKETING_SUB = {
    "nl": "Facturen, bonnetjes en je cijfers. Gekoppeld met Huismus op je computer.",
    "en": "Invoices, receipts and your numbers. Linked with Huismus on your computer.",
}


def marketing_plate(kind: str, language: str, shots: Path) -> str:
    """Liggend (1200 x 630) or vierkant (1080 x 1080): the iPad with the
    overview, the iPhone with a receipt in front of it."""
    tablet = shots / f"ipad-overzicht.{language}.png"
    phone = shots / f"iphone-bonnetje.{language}.png"
    head, sub = MARKETING_HEADLINE[language], MARKETING_SUB[language]
    if kind == "liggend":
        logo = f'<div class="logo" style="position:absolute;left:64px;top:56px">{_logo()}</div>'
        text = logo + _headline(head, sub, "left:64px;top:170px;width:470px", 58, 20, 20)
        pictures = ipad(tablet, language, 560, 600, 70) + iphone(phone, 220, 560, 250)
        return _plate(1200, 630, "light", text + pictures)
    text = _headline(head, sub, "left:72px;right:72px;top:80px;text-align:center", 64, 22, 20)
    pictures = ipad(tablet, language, 640, 330, 380) + iphone(phone, 250, 150, 520)
    return _plate(1080, 1080, "light", text + pictures)


def _render(browser: Browser, html: str, size: tuple[int, int], scale: float, path: Path) -> None:
    """The plate as a PNG of exactly `size` pixels, without transparency."""
    page = browser.new_page(
        viewport={"width": round(size[0] / scale), "height": round(size[1] / scale)},
        device_scale_factor=scale,
    )
    plate = path.with_suffix(".html")
    plate.write_text(html, encoding="utf-8")
    page.goto(plate.resolve().as_uri())
    page.evaluate("document.fonts.ready")
    page.wait_for_load_state("networkidle")
    # The headline never runs into a device (the PO-agent, 2026-12-09).
    overlap = page.evaluate(
        """() => {
        const text = document.querySelector("h1").parentElement.getBoundingClientRect();
        return [...document.querySelectorAll(".device")].some((device) => {
          const d = device.getBoundingClientRect();
          return d.left < text.right && text.left < d.right && d.top < text.bottom + 12;
        });
      }"""
    )
    if overlap:
        raise RuntimeError(f"{path.name}: de kop loopt over het toestel")
    png = page.screenshot()
    page.close()
    plate.unlink()
    image = Image.open(io.BytesIO(png)).convert("RGB")
    if image.size != size:
        raise RuntimeError(f"{path.name}: {image.size}, niet {size}")
    image.save(path, optimize=True)


def main(out: Path) -> None:
    store = out / "appstore"
    store.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work, sync_playwright() as playwright:
        pristine, releases = _prepare(Path(work))
        # The bare screens; HUISMUS_SCHERMEN keeps them, for a design.
        shots = Path(os.environ.get("HUISMUS_SCHERMEN") or Path(work) / "schermen")
        shots.mkdir(parents=True, exist_ok=True)
        for language, locale in LOCALES.items():
            # LANGUAGE: on Linux a date field follows it, not --lang.
            browser = playwright.chromium.launch(
                args=[f"--lang={locale}"], env=os.environ | {"LANGUAGE": locale.replace("-", "_")}
            )
            for device in DEVICES:
                # A fresh copy each time: a new invoice is filled in, never saved.
                with server(pristine, releases) as url:
                    context = browser.new_context(
                        viewport=device.viewport,
                        device_scale_factor=device.scale,
                        locale=locale,
                        reduced_motion="reduce",
                        color_scheme="light",
                    )
                    keep_clear(context, device)
                    context.add_cookies(
                        [{"name": "django_language", "value": language, "url": url}]
                    )
                    page = context.new_page()
                    page.goto(f"{url}/desktop/start/?token={TOKEN}")
                    screens(Camera(page, url, device, shots, language))
                    context.close()
                for index, scene in enumerate(SCENES, start=1):
                    html = store_plate(device, scene, index - 1, language, shots)
                    name = f"{device.name}-{index}-{scene.name}.{language}.png"
                    _render(browser, html, device.store, device.scale, store / name)
                print(f"{language} {device.name}: klaar", flush=True)
            for kind, size in (("liggend", (1200, 630)), ("vierkant", (1080, 1080))):
                _render(
                    browser,
                    marketing_plate(kind, language, shots),
                    size,
                    1,
                    out / f"{kind}.{language}.png",
                )
            browser.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
