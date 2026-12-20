# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Huismus site (mijnhuismus.nl): static pages on GitHub Pages.

Built at every release from the files of that release (huismus-intern/besluiten.md,
2026-10-30), so the site always belongs to the version you download: a tour of
the app with the download buttons, how to open it the first time, the help from
docs/hulp/ and a page for developers, in Dutch and English. It is written for
people who are not technical: the desktop app comes first, running it yourself
on a server is the second route. It uses the app's own stylesheet and
components, so it looks like Huismus. `manage.py build_site <map>` writes it;
.github/workflows/pages.yml publishes it.

The pictures of the app come from docs/site/, made by scripts/site-beelden.sh
on a made-up administration (website/data.py).

Addresses: Dutch at the root, English under /en/.

    /                   /en/
    /installeren/       /en/install/
    /functies/          /en/features/
    /hulp/              /en/help/
    /hulp/<onderwerp>/  /en/help/<topic>/
    /uitleg/            /en/guides/
    /uitleg/<pagina>/   /en/guides/<page>/
    /voorbeelden/       /en/examples/
    /waarom/            /en/why/
    /gemaakt/           /en/made/
    /meebouwen/         /en/contribute/
    /vraag/             /en/question/
    /vraag/verstuurd/   /en/question/sent/
    /vraag/mislukt/     /en/question/failed/
    /download/<mac|windows>/  /en/download/<mac|windows>/

Visits are counted only when COUNTER_VARIABLE holds a GoatCounter code: a
1×1 image per page, no cookies and no JS.
"""

import json
import os
import shutil
from fractions import Fraction
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.translation import gettext as _
from PIL import Image

from huismus.core import app_store, guides, help, updates
from huismus.core.site_urls import (
    DOMAIN,
    EXAMPLE_FILES_URL,
    contribute_url,
    examples_url,
    features_url,
    guides_url,
    help_url,
    home_url,
    install_url,
    made_url,
    questions_url,
    switching_url,
    why_url,
)

from . import compare, energy, examples, faq, features, question

REPOSITORY = "https://github.com/codebyarne/huismus"
# "Feedback geven" asks you to fill in the form below it, which only the app has.
TOPICS = tuple(slug for slug in help.TOPICS if slug != help.FEEDBACK)

# The file the download buttons point at, the same name in every release
# (release.yml uploads a copy under it), so "latest" always has it.
LATEST_ASSETS = {"darwin": "Huismus-macos.dmg", "win32": "Huismus-windows.exe"}
# The platforms of the download pages, by their address.
PLATFORMS = {"mac": "darwin", "windows": "win32"}

# Huismus in the Microsoft Store (docs/desktop.md, "Microsoft Store").
STORE_URL = "https://apps.microsoft.com/detail/9NKWHBHSFMHN"
# GoatCounter, a visitor counter without cookies: the code of the account
# (<code>.goatcounter.com), set by pages.yml from a repository variable.
# Empty: the site counts nothing (besluit 2026-11-03).
COUNTER_VARIABLE = "HUISMUS_SITE_COUNTER"
# The pictures in docs/site/, each as <name>.<nl|en>.<light|dark>.webp.
STILLS = ("overzicht",)
ANIMATIONS = ("factuur-maken", "importeren")
# Parts of a screen, shown large (Camera.detail in scripts/site_beelden.py).
DETAILS = ("jaar", "btw-aangifte", "verwerken")
# The parts that also come as a phone shows them (….phone.webp), like a still:
# from the administration without the KOR (website/data.py).
PHONE_DETAILS = ("btw-aangifte", "verwerken")
MEDIA = STILLS + ANIMATIONS + DETAILS
MEDIA_DIR = Path(settings.BASE_DIR) / "docs" / "site"
# The site is always light, whatever the visitor's system is (the owner,
# 2026-11-19, huismus-intern/besluiten.md).
SITE_SCHEMES = ("light",)
# The films, each as film-<name>.<language>.mp4 with the still it shows until
# you press play (….webp), in the languages it exists in: a page shows a film
# only in its own language (huismus-intern/besluiten.md, 2026-11-18).
# "rondleiding" is the tour of the app with a voice, in Dutch and in English
# since 2026-11-25 (docs/design/films/rondleiding.md); "bonnetjes" comes from
# scripts/promo-film.sh site and is Dutch only.
FILMS = {"rondleiding": ("nl", "en"), "bonnetjes": ("nl",)}
# The films with a voice and music, which the owner has heard
# (huismus-intern/besluiten.md, 2026-11-19): each has its words as captions
# too (….vtt). Every other film on the site has no sound track.
FILMS_WITH_VOICE = ("rondleiding",)
# The films that also come sharp (….hd.mp4, 1920x1080) for a wide screen; a
# phone gets the small one (the owner, 2026-11-19).
FILMS_SHARP = ("rondleiding",)
# From this width of the window a browser takes the sharp film.
FILM_SHARP_FROM = 1000
# The help page that shows a film above its text: {topic: film}.
FILM_WITH_HELP = {"bonnetjes": "bonnetjes"}
# A still is 2560 px wide, for a sharp screen; a phone gets this width.
SMALL_WIDTH = 1280
# The photos of people at work (scripts/site_fotos.py), each in two widths.
PHOTOS = {
    "werkplaats": (800, 1600),
    "keukentafel": (600, 1200),
    "fotograaf": (360, 720),
    "hovenier": (360, 720),
    "schrijver": (360, 720),
}

# "Zo wordt Huismus gemaakt" (issue #313) says "meer dan … tests": a round
# number under the count of test functions in tests/, so it stays true while
# tests are added. tests/website/test_made.py holds it, and every other
# statement on that page, against the code.
TESTS_AT_LEAST = 2500
# What that page links to in the repository, for a visitor who wants to check.
MADE_SOURCES = {
    "tests": "tests",
    "gate": "scripts/verify.sh",
    "immutability": "tests/documents/test_immutability.py",
    "rules": "CLAUDE.md",
    "bugs": "BUGS-BY-HAND.md",
    "energy": "docs/energie.md",
}

_STATIC = Path(settings.BASE_DIR) / "huismus" / "core" / "static" / "core"
_FONTS = ("inter-latin-wght-normal.woff2", "bricolage-grotesque-latin-opsz-normal.woff2")
_SITE_CSS = Path(settings.BASE_DIR) / "huismus" / "templates" / "site" / "site.css"


def _thousands(number: int, language: str) -> str:
    """2500 as a Dutch (2.500) or an English (2,500) reader writes it."""
    return f"{number:,}".replace(",", "." if language == "nl" else ",")


def _energy(language: str) -> dict:
    """The numbers of "Wat het bouwen kostte aan stroom en water" (issue #552),
    from huismus/website/energy.py, written as a reader of `language` writes them."""
    result = energy.footprint()

    def written(number: energy.Range) -> dict[str, str]:
        return {
            name: _thousands(getattr(number, name), language) for name in ("low", "middle", "high")
        }

    tenths = energy.round_half_up(Fraction(result.tokens, 100_000_000))  # billions, one decimal
    billions = f"{tenths // 10}.{tenths % 10}"
    return {
        "kwh": written(result.kwh),
        "litres": written(result.litres),
        "days": written(result.household_days),
        "showers": written(result.showers),
        "tokens": billions.replace(".", ",") if language == "nl" else billions,
        "cache_read_percent": result.cache_read_percent,
        "counted_on": energy.COUNTED_ON,
    }


# Stel een vraag (website.question): the form, and where the plugin on
# arnekrijnsen.com sends the visitor back to after it.
QUESTION_STATES = {
    "form": ("", ""),
    "sent": ("verstuurd/", "sent/"),
    "failed": ("mislukt/", "failed/"),
}


def question_url(language: str, state: str = "form") -> str:
    nl, en = QUESTION_STATES[state]
    return f"/vraag/{nl}" if language == "nl" else f"/en/question/{en}"


def download_page_url(language: str, platform: str) -> str:
    """The page a button goes to: it starts the download and shows how to
    open the app the first time. A visit to it is a download, for the counter."""
    return ("/download/" if language == "nl" else "/en/download/") + f"{platform}/"


def download_url(platform: str) -> str:
    """Always the newest release, so a button never points at an old version."""
    return f"{REPOSITORY}/releases/latest/download/{LATEST_ASSETS[platform]}"


def media_files(schemes: tuple[str, ...] = ("light", "dark")) -> list[Path]:
    """Every picture of the app; a still and some parts also as the app shows
    them on a phone (….phone.webp), for a narrow screen. scripts/site-beelden.sh makes them
    light and dark (the dark ones for the picture a shared link shows); the
    site itself is always light (SITE_SCHEMES)."""
    return [
        MEDIA_DIR / f"{name}.{language}.{scheme}{kind}.webp"
        for name in MEDIA
        for language in help.LANGUAGES
        for scheme in schemes
        for kind in (("", ".phone") if name in STILLS + PHONE_DETAILS else ("",))
    ]


def film_files() -> list[Path]:
    return [
        MEDIA_DIR / f"film-{name}.{language}.{kind}"
        for name, languages in FILMS.items()
        for language in languages
        for kind in (
            "mp4",
            "webp",
            *(("vtt",) if name in FILMS_WITH_VOICE else ()),
            *(("hd.mp4",) if name in FILMS_SHARP else ()),
        )
    ]


# The photos with the app on the laptop: one per language (scripts/site_fotos.py).
PHOTOS_WITH_SCREEN = ("werkplaats", "keukentafel")


def photo_files() -> list[Path]:
    files = []
    for name, widths in PHOTOS.items():
        languages = help.LANGUAGES if name in PHOTOS_WITH_SCREEN else ("",)
        for language in languages:
            for width in widths:
                parts = (name, language, str(width), "webp")
                files.append(MEDIA_DIR / "fotos" / ".".join(p for p in parts if p))
    return files


def social_image(language: str) -> Path:
    """The picture a link to the site shows on LinkedIn and in chat apps:
    1200 × 630, PNG because not every app reads WebP (scripts/site_beelden.py)."""
    return MEDIA_DIR / f"delen.{language}.png"


def _shot_sizes() -> dict[str, tuple[int, int]]:
    """{name: (width, height)} in CSS pixels of the parts (they are made at
    twice that), so an img reserves the right room; the same part as a phone
    shows it under <name>_phone."""
    sizes = {}
    for name, kind in [(n, "") for n in DETAILS] + [(n, ".phone") for n in PHONE_DETAILS]:
        with Image.open(MEDIA_DIR / f"{name}.nl.light{kind}.webp") as picture:
            key = name.replace("-", "_") + kind.replace(".", "_")
            sizes[key] = (picture.width // 2, picture.height // 2)
    return sizes


def _short(text: str, limit: int = 160) -> str:
    """A summary for a search result: whole sentences that fit, else whole words."""
    if len(text) <= limit:
        return text
    sentences, kept = text.split(". "), ""
    for sentence in sentences:
        candidate = f"{kept}{sentence}." if not kept else f"{kept} {sentence}."
        if len(candidate.rstrip(".") + ".") > limit:
            break
        kept = candidate.replace("..", ".")
    if kept:
        return kept
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


def _features() -> dict:
    now, coming = features.counts()
    return {
        "groups": features.FEATURES,
        "now_count": now,
        "coming_count": coming,
        "highlights": features.HIGHLIGHTS,
        "coming": features.COMING,
        "never": features.NEVER,
    }


def _compare() -> dict:
    return {
        "vendors": compare.VENDORS,
        "sections": compare.SECTIONS,
        "same": compare.same_everywhere(),
        "checked": compare.CHECKED,
        "sources": compare.SOURCES,
    }


def _faq(language: str) -> list[dict]:
    """Every question of Veelgestelde vragen, with its answer as text and the
    address of its "more" link."""
    own_pages = {
        faq.WHY: why_url(language),
        faq.FEATURES: features_url(language),
        faq.INSTALL: install_url(language),
    }
    items = []
    for item in faq.QUESTIONS:
        anchor = (item.anchors or {}).get(language, "")
        items.append(
            {
                "slug": item.slug,
                "anchor": item.anchor,
                "question": str(item.question),
                "answer": str(item.answer),
                "url": own_pages.get(item.link) or help_url(language, item.link, anchor),
                "link_text": item.link_text,
            }
        )
    return items


def _faq_data(items: list[dict]) -> str:
    """The FAQPage data for search engines, in a <script>: the same question
    and answer texts as on the page."""
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["question"],
                "acceptedAnswer": {"@type": "Answer", "text": item["answer"]},
            }
            for item in items
        ],
    }
    # "</" would end the <script> early.
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def _help_links(language: str) -> dict[str, str]:
    """{slug: address}, with _ for - so a template can read help.back_ups."""
    return {slug.replace("-", "_"): help_url(language, slug) for slug in TOPICS}


def _examples(language: str) -> list[dict]:
    """The cards of Voorbeelden: per example its title, its picture and its
    downloads in this language."""
    return [
        {
            "slug": example,
            "title": examples.TITLES[example],
            "preview_url": EXAMPLE_FILES_URL
            + examples.file_name(example, language, examples.PREVIEW_FORMAT),
            "downloads": [
                (
                    examples.FORMAT_LABELS[format],
                    EXAMPLE_FILES_URL + examples.file_name(example, language, format),
                )
                for format in examples.FORMATS
            ],
        }
        for example in examples.EXAMPLES
    ]


def _pages(language: str, version: str) -> dict[str, tuple[str, dict]]:
    """{address: (template, context)} for one language."""
    other = "en" if language == "nl" else "nl"
    pages = {
        home_url(language): (
            "site/index.html",
            {
                "nav": "home",
                "switch_url": home_url(other),
                "help": _help_links(language),
                "features": _features(),
                "shot": _shot_sizes(),
                "film": language in FILMS["rondleiding"],
                "film_sharp_from": FILM_SHARP_FROM,
                "faq": sorted(
                    (item for item in _faq(language) if item["slug"] in faq.ON_HOME),
                    key=lambda item: faq.ON_HOME.index(item["slug"]),
                ),
            },
        ),
        features_url(language): (
            "site/features.html",
            {
                "nav": "features",
                "switch_url": features_url(other),
                "help": _help_links(language),
                "features": _features(),
                "compare": _compare(),
            },
        ),
        install_url(language): (
            "site/install.html",
            {
                "nav": "install",
                "switch_url": install_url(other),
                "help": _help_links(language),
            },
        ),
        **{
            download_page_url(language, name): (
                "site/download.html",
                {
                    "nav": "download",
                    "switch_url": download_page_url(other, name),
                    "platform": name,
                    "file_url": download_url(platform),
                    "help": _help_links(language),
                },
            )
            for name, platform in PLATFORMS.items()
        },
        why_url(language): (
            "site/why.html",
            {"nav": "why", "switch_url": why_url(other)},
        ),
        made_url(language): (
            "site/made.html",
            {
                "nav": "made",
                "switch_url": made_url(other),
                "tests_at_least": _thousands(TESTS_AT_LEAST, language),
                "sources": MADE_SOURCES,
                "energy": _energy(language),
            },
        ),
        questions_url(language): (
            "site/questions.html",
            {
                "nav": "questions",
                "switch_url": questions_url(other),
                "faq": _faq(language),
                "faq_data": _faq_data(_faq(language)),
            },
        ),
        contribute_url(language): (
            "site/contribute.html",
            {"nav": "contribute", "switch_url": contribute_url(other)},
        ),
        **{
            question_url(language, state): (
                "site/question.html",
                {
                    "nav": "question",
                    "switch_url": question_url(other, state),
                    "state": state,
                    # Verstuurd and Mislukt only follow the form.
                    "noindex": state != "form",
                    "promise": question.PROMISE,
                    "action_url": question.ACTION_URL,
                    "hidden_fields": question.hidden_fields(language),
                    "platforms": question.PLATFORMS,
                    "honeypot": question.HONEYPOT,
                    "max_question": question.MAX_QUESTION,
                    "max_email": question.MAX_EMAIL,
                },
            )
            for state in QUESTION_STATES
        },
        help_url(language): (
            "site/help_index.html",
            {
                "nav": "help",
                "switch_url": help_url(other),
                "groups": [
                    (
                        group.title,
                        [
                            (
                                help_url(language, s),
                                help.title(s, language),
                                help.summary(s, language),
                            )
                            for s in group.topics
                        ],
                    )
                    for group in help.groups(shown=TOPICS)
                ],
            },
        ),
    }
    for slug in TOPICS:
        page = help.render(slug, language, link=lambda s, a: help_url(language, s, a))
        pages[help_url(language, slug)] = (
            "site/help_page.html",
            {
                # Overstappen has its own place in the menu (issue #122).
                "nav": "switching" if slug == help.SWITCHING else "help",
                "switch_url": help_url(other, slug),
                "page": page,
                "summary": _short(help.summary(slug, language)),
                "film": (
                    FILM_WITH_HELP[slug]
                    if slug in FILM_WITH_HELP and language in FILMS[FILM_WITH_HELP[slug]]
                    else None
                ),
            },
        )
    pages[guides_url(language)] = (
        "site/guide_index.html",
        {
            "nav": "guides",
            "switch_url": guides_url(other),
            "guides": [
                (guides_url(language, s), guides.title(s, language), guides.summary(s, language))
                for s in guides.GUIDES
            ],
        },
    )
    for slug in guides.GUIDES:
        page = guides.render(
            slug,
            language,
            help_link=lambda s, a: help_url(language, s, a),
            link=lambda s: guides_url(language, s),
            examples_link=examples_url(language),
        )
        pages[guides_url(language, slug)] = (
            "site/guide_page.html",
            {
                "nav": "guides",
                "switch_url": guides_url(other, slug),
                "page": page,
                "summary": _short(page.summary),
            },
        )
    pages[examples_url(language)] = (
        "site/examples.html",
        {
            "nav": "examples",
            "switch_url": examples_url(other),
            # Also the page's line in llms.txt (_for_ai_assistants).
            "page_title": examples.PAGE_TITLE,
            "page_summary": examples.PAGE_SUMMARY,
            "examples": _examples(language),
            "preview_width": examples.PREVIEW_WIDTH,
            # A4: 210 by 297.
            "preview_height": round(examples.PREVIEW_WIDTH * 297 / 210),
            "invoice_guide_url": guides_url(language, "factuureisen"),
            "kor_guide_url": guides_url(language, "kor"),
            # Where Huismus does this itself: the help pages on invoices and quotes.
            "help_pages": [
                (help_url(language, slug), help.title(slug, language))
                for slug in ("facturen", "offertes")
            ],
        },
    )
    return pages


def _links(language: str) -> dict[str, str]:
    """The addresses every page of one language links to."""
    return {
        "language": language,
        "mac_url": download_page_url(language, "mac"),
        # The Windows button goes to the Microsoft Store; the unsigned
        # installer has its own page, linked from the Windows steps
        # (huismus-intern/besluiten.md, 2026-11-25).
        "windows_url": STORE_URL,
        "store_url": STORE_URL,
        "app_store_url": app_store.URL,
        "windows_installer_url": download_page_url(language, "windows"),
        "home_url": home_url(language),
        "switching_url": switching_url(language),
        "features_url": features_url(language),
        "help_index_url": help_url(language),
        "guides_index_url": guides_url(language),
        "examples_url": examples_url(language),
        "install_url": install_url(language),
        "contribute_url": contribute_url(language),
        "question_url": question_url(language),
        "why_url": why_url(language),
        "made_url": made_url(language),
        "questions_url": questions_url(language),
    }


def build(out: Path) -> list[str]:
    """Write the whole site into `out` (emptied first); returns the addresses.

    Only an empty folder or an earlier site (it has a CNAME) is emptied, so a
    wrong folder, like the repository itself, is refused rather than wiped."""
    if out.exists() and any(out.iterdir()):
        if not (out / "CNAME").exists():
            raise ValueError(f"{out} is niet leeg en geen eerdere site.")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    version = updates.current_version()
    shared = {
        "repository": REPOSITORY,
        "version": version,
        "domain": DOMAIN,
        "counter": os.environ.get(COUNTER_VARIABLE, "").strip(),
        "fonts": _FONTS,
    }
    addresses = []
    for language in help.LANGUAGES:
        with translation.override(language):
            for address, (template, context) in _pages(language, version).items():
                html = render_to_string(
                    template,
                    shared
                    | context
                    | {
                        "address": address,
                        "other_language": "en" if language == "nl" else "nl",
                    }
                    | _links(language),
                )
                target = out / address.strip("/") / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(html, encoding="utf-8")
                addresses.append(address)
    with translation.override("nl"):
        (out / "404.html").write_text(
            render_to_string(
                "site/404.html",
                shared | {"address": "/404/", "nav": "404"} | _links("nl"),
            ),
            encoding="utf-8",
        )
    (out / "beelden" / "fotos").mkdir(parents=True)
    for path in media_files(SITE_SCHEMES):
        shutil.copy(path, out / "beelden" / path.name)
    for name in STILLS:
        for path in MEDIA_DIR.glob(f"{name}.*.light.webp"):
            if not path.stem.endswith(".phone"):
                _small(path, out / "beelden" / f"{path.stem}.{SMALL_WIDTH}.webp")
    for name in ANIMATIONS:
        for path in MEDIA_DIR.glob(f"{name}.*.light.webp"):
            _last_frame(path, out / "beelden" / f"{path.stem}.still.webp")
    for path in film_files():
        shutil.copy(path, out / "beelden" / path.name)
    for path in photo_files():
        shutil.copy(path, out / "beelden" / "fotos" / path.name)
    for language in help.LANGUAGES:
        shutil.copy(social_image(language), out / f"delen.{language}.png")
    example_files = out / EXAMPLE_FILES_URL.strip("/")
    example_files.mkdir(parents=True)
    for path in examples.files():
        shutil.copy(path, example_files / path.name)
    if app_store.URL:
        for language in help.LANGUAGES:
            shutil.copy(app_store.badge(language), out / "beelden" / f"app-store.{language}.svg")
    shutil.copy(_STATIC / "huismus.css", out / "huismus.css")
    shutil.copy(_SITE_CSS, out / "site.css")
    # huismus.css loads its letters from fonts/, next to itself.
    shutil.copytree(_STATIC / "fonts", out / "fonts")
    shutil.copy(_STATIC / "favicon.svg", out / "favicon.svg")
    shutil.copy(_STATIC / "icons" / "apple-touch-icon.png", out / "apple-touch-icon.png")
    _for_search_engines(out, addresses)
    # GitHub Pages: the custom domain, and serve the files as they are (no Jekyll).
    (out / "CNAME").write_text(DOMAIN + "\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return addresses


def _small(still: Path, target: Path) -> None:
    with Image.open(still) as picture:
        height = round(picture.height * SMALL_WIDTH / picture.width)
        picture.resize((SMALL_WIDTH, height), Image.LANCZOS).save(target, quality=80, method=6)


def _last_frame(animation: Path, target: Path) -> None:
    """With "minder beweging" a visitor gets the end of an animation as a
    still: the paid invoice, the finished import (WCAG 2.2.2)."""
    with Image.open(animation) as picture:
        picture.seek(picture.n_frames - 1)
        picture.convert("RGB").save(target, quality=80, method=6)


def _for_search_engines(out: Path, addresses: list[str]) -> None:
    """robots.txt and a sitemap. The download pages only start a download,
    and Verstuurd and Mislukt only follow the question form, so they stay out
    (they also say noindex)."""
    downloads = {download_page_url(lang, name) for lang in help.LANGUAGES for name in PLATFORMS}
    downloads |= {
        question_url(lang, state) for lang in help.LANGUAGES for state in ("sent", "failed")
    }
    urls = "".join(
        f"<url><loc>https://{DOMAIN}{address}</loc></url>\n"
        for address in addresses
        if address not in downloads
    )
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n',
        encoding="utf-8",
    )
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: https://{DOMAIN}/sitemap.xml\n", encoding="utf-8"
    )
    (out / "llms.txt").write_text(_for_ai_assistants(), encoding="utf-8")


def _for_ai_assistants() -> str:
    """llms.txt: what Huismus is and where each page is, as Markdown, for an AI
    assistant that reads the site to answer someone's question (issue #295).
    The titles and summaries are those of the help pages, of Uitleg
    (core.guides) and of Voorbeelden, and the questions are those of
    Veelgestelde vragen, so it never says something the site doesn't."""
    lines = [
        "# Huismus",
        "",
        "> Huismus is a free, open-source bookkeeping app for Dutch freelancers"
        " (zzp'ers), with or without the small business scheme (KOR). It runs on"
        " your own computer (Mac, Windows) or on your own server in Docker; there"
        " is no account and no subscription, and your records stay with you.",
        "",
        f"- Site: https://{DOMAIN}/ (Dutch), https://{DOMAIN}/en/ (English)",
        f"- Source code: {REPOSITORY} (AGPL-3.0-or-later)",
        f"- Version: {updates.current_version()}",
    ]
    for language, heading in (("nl", "Nederlands"), ("en", "English")):
        with translation.override(language):
            lines += ["", f"## {heading}", ""]
            for address in (
                features_url(language),
                install_url(language),
                why_url(language),
                made_url(language),
                questions_url(language),
                question_url(language),
            ):
                lines.append(f"- https://{DOMAIN}{address}")
            for group in help.groups(TOPICS):
                for slug in group.topics:
                    address = f"https://{DOMAIN}{help_url(language, slug)}"
                    summary = _short(help.summary(slug, language))
                    lines.append(f"- [{help.title(slug, language)}]({address}): {summary}")
            for slug in guides.GUIDES:
                address = f"https://{DOMAIN}{guides_url(language, slug)}"
                summary = _short(guides.summary(slug, language))
                lines.append(f"- [{guides.title(slug, language)}]({address}): {summary}")
            lines.append(
                f"- [{examples.PAGE_TITLE}](https://{DOMAIN}{examples_url(language)}):"
                f" {examples.PAGE_SUMMARY}"
            )
            lines += _questions_for_ai_assistants(language)
    return "\n".join(lines) + "\n"


def _questions_for_ai_assistants(language: str) -> list[str]:
    """Veelgestelde vragen in llms.txt, each with its whole answer: an assistant
    quotes a short answer to one question (huismus-intern/besluiten.md,
    2026-12-19). The same texts as the page and its FAQPage data."""
    questions = f"https://{DOMAIN}{questions_url(language)}"
    lines = ["", f"### {_('Veelgestelde vragen')}", ""]
    for item in _faq(language):
        more = f"https://{DOMAIN}{item['url']}"
        lines.append(
            f"- [{item['question']}]({questions}#{item['anchor']}) {item['answer']}"
            f" [{item['link_text']}]({more})"
        )
    return lines
