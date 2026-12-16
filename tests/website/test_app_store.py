# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app in the App Store on the site (issue #74, step 6d-3; design
docs/design/ronde-74-appstore/): nothing until pages.APP_STORE_URL is filled
in, then Apple's badge, a line under the download buttons and a link in the
foot."""

import pytest
from django.core.management import call_command

from huismus.core import help
from huismus.website import pages

APP = "https://apps.apple.com/nl/app/huismus/id0000000000"


def _all_html(out) -> str:
    return "".join(page.read_text(encoding="utf-8") for page in out.rglob("*.html"))


def test_without_a_link_the_site_says_nothing_about_the_app_store(tmp_path):
    assert pages.APP_STORE_URL == "" or all(
        pages.app_store_badge(language).is_file() for language in help.LANGUAGES
    )
    call_command("build_site", str(tmp_path))
    html = _all_html(tmp_path)
    # The help may say the App Store updates the app; no link, badge or line.
    assert "apps.apple.com" not in html
    for part in ("app-store-badge", "downloads-ios", "downloads-app", ">App voor iPhone en iPad<"):
        assert part not in html, part
    assert not list(tmp_path.glob("beelden/app-store.*"))


@pytest.fixture
def with_link(tmp_path, monkeypatch):
    badges = tmp_path / "badges"
    badges.mkdir()
    for language in help.LANGUAGES:
        (badges / f"app-store.{language}.svg").write_text("<svg/>", encoding="utf-8")
    monkeypatch.setattr(pages, "APP_STORE_URL", APP)
    monkeypatch.setattr(pages, "APP_STORE_BADGES", badges)
    out = tmp_path / "site"
    call_command("build_site", str(out))
    return out


@pytest.mark.parametrize(
    ("language", "home", "install", "badge_alt", "line", "foot"),
    [
        (
            "nl",
            "index.html",
            "installeren/index.html",
            "Download in de App Store",
            "Ook voor iPhone en iPad:",
            "App voor iPhone en iPad",
        ),
        (
            "en",
            "en/index.html",
            "en/install/index.html",
            "Download on the App Store",
            "Also for iPhone and iPad:",
            "App for iPhone and iPad",
        ),
    ],
)
def test_with_a_link_the_badge_the_line_and_the_foot(
    with_link, language, home, install, badge_alt, line, foot
):
    page = (with_link / home).read_text(encoding="utf-8")
    assert f'src="/beelden/app-store.{language}.svg" alt="{badge_alt}"' in page
    assert line in page
    assert f'<a href="{APP}">{foot}</a>' in page
    # Installeren: the badge as a third route, not the line.
    page = (with_link / install).read_text(encoding="utf-8")
    assert "downloads-app-badge" in page and line not in page
    assert (with_link / "beelden" / f"app-store.{language}.svg").is_file()


def test_the_download_pages_get_no_badge(with_link):
    for platform in pages.PLATFORMS:
        page = (with_link / "download" / platform / "index.html").read_text(encoding="utf-8")
        assert "app-store-badge" not in page


def test_without_a_dutch_badge_the_dutch_pages_get_the_english_one(tmp_path, monkeypatch):
    badges = tmp_path / "badges"
    badges.mkdir()
    (badges / "app-store.en.svg").write_text("<svg>en</svg>", encoding="utf-8")
    monkeypatch.setattr(pages, "APP_STORE_URL", APP)
    monkeypatch.setattr(pages, "APP_STORE_BADGES", badges)
    out = tmp_path / "site"
    call_command("build_site", str(out))
    assert (out / "beelden" / "app-store.nl.svg").read_text(encoding="utf-8") == "<svg>en</svg>"


def test_the_english_badge_of_apple_is_in_the_repository():
    assert (pages.APP_STORE_BADGES / "app-store.en.svg").is_file()
