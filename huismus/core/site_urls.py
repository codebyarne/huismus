# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The addresses of the Huismus site (mijnhuismus.nl): Dutch at the root,
English under /en/. Here and not with the site's build (huismus.website),
because the app links to the site too: Hulp to Functies, and an update to
Wat is er nieuw."""

from . import help

DOMAIN = "mijnhuismus.nl"


def home_url(language: str) -> str:
    return "/" if language == "nl" else "/en/"


def help_url(language: str, slug: str = "", anchor: str = "") -> str:
    base = "/hulp/" if language == "nl" else "/en/help/"
    return base + (f"{slug}/" if slug else "") + anchor


def guides_url(language: str, slug: str = "") -> str:
    """Uitleg: how something works for a freelancer, apart from Huismus
    (core.guides, issue #308)."""
    base = "/uitleg/" if language == "nl" else "/en/guides/"
    return base + (f"{slug}/" if slug else "")


def examples_url(language: str) -> str:
    """Voorbeelden: an invoice, a quote and a timesheet to download
    (website.examples, issue #309)."""
    return "/voorbeelden/" if language == "nl" else "/en/examples/"


# Where the downloads and their pictures are: one copy, for both languages.
EXAMPLE_FILES_URL = "/voorbeelden/bestanden/"


def site_help_url(language: str | None, slug: str) -> str:
    """A help page on the site, in the app's language. The app for iPhone and
    iPad opens it in Safari: it has no way to start yet but linking (design
    K00 in the app, issue #74, step 6c)."""
    language = "en" if (language or "")[:2] == "en" else "nl"
    return f"https://{DOMAIN}{help_url(language, slug)}"


def whats_new_url(language: str) -> str:
    """Wat is er nieuw on the site: rebuilt with every release, so it already
    has the version an installed Huismus is about to get."""
    return f"https://{DOMAIN}{help_url(language, 'nieuw')}"


def features_overview_url(language: str | None) -> str:
    """The page Functies on the site, for the app's Hulp: everything Huismus
    can do and what comes later is only there."""
    language = "en" if (language or "")[:2] == "en" else "nl"
    return f"https://{DOMAIN}{features_url(language)}"


def install_url(language: str) -> str:
    return "/installeren/" if language == "nl" else "/en/install/"


def features_url(language: str) -> str:
    return "/functies/" if language == "nl" else "/en/features/"


def switching_url(language: str) -> str:
    """Overstappen in the foot: the help page with the steps, per package
    (issue #122; owner 2026-11-13: live once the template import and the
    guides per package are)."""
    return help_url(language, help.SWITCHING)


def why_url(language: str) -> str:
    """Over Huismus: who makes it and why. The page was called Waarom Huismus
    bestaat until 2026-12-30; the address stayed, so old links still work."""
    return "/waarom/" if language == "nl" else "/en/why/"


def made_url(language: str) -> str:
    """Zo wordt Huismus gemaakt: who decides, who writes, and what guards the
    app (issue #313). Not in the menu; the foot links to it."""
    return "/gemaakt/" if language == "nl" else "/en/made/"


def questions_url(language: str) -> str:
    """Veelgestelde vragen (website.faq): the home page shows a few, this
    page all of them."""
    return "/vragen/" if language == "nl" else "/en/questions/"


def contribute_url(language: str) -> str:
    return "/meebouwen/" if language == "nl" else "/en/contribute/"
