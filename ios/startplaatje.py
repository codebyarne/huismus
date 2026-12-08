# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The picture iOS shows while it starts the app, before Python runs (issue
#74, step 6d): the sparrow of huismus/templates/core/_bird.svg, still, in the
light colours of huismus.css, on a transparent background. iOS lays it on
the app's start colour (ios/maak.py, SPLASH); "Huismus start…" follows with
the same sparrow, hopping, at the same size (on an iPhone iOS shows this
picture smaller than it is). Without it Briefcase showed BeeWare's bee.

Made once and kept in git as ios/startplaatje.png, as the Mac that builds the
app has no browser to draw it; run again when the sparrow changes:

    uv run python ios/startplaatje.py
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
BIRD = HERE.parent / "huismus" / "templates" / "core" / "_bird.svg"
SIZE = 1920
# The colours of huismus.css (light): the start colour is always light.
PAGE = """<!doctype html><html><head><style>
html, body {{ margin: 0; background: transparent; }}
body {{ width: {size}px; height: {size}px; display: grid; place-items: center; }}
.bird {{ width: 55%; height: auto; overflow: visible; fill: #0D6B6E; }}
.bird .bird-wing {{ fill: #0A5659; }}
.bird .bird-beak {{ fill: #F5A623; }}
.bird .bird-eye {{ fill: #F1F5F4; }}
.bird .bird-shadow {{ fill: #5E7274; opacity: .25; }}
</style></head><body>{bird}</body></html>"""


def main() -> None:
    html = PAGE.format(size=SIZE, bird=BIRD.read_text("utf-8"))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": SIZE, "height": SIZE})
        page.set_content(html)
        page.screenshot(path=HERE / "startplaatje.png", omit_background=True)
        browser.close()


if __name__ == "__main__":
    main()
