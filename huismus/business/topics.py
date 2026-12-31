# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instellingen as an overview with a page per topic (SPEC.md M14). Each
topic is a part of the settings form (business.forms.SettingsPartForm),
with its validation; the overview card shows a line and a pill from the
saved settings."""

from dataclasses import dataclass

from django.conf import settings as django_settings
from django.db import models
from django.urls import reverse
from django.utils.translation import get_language, ngettext, pgettext_lazy
from django.utils.translation import gettext_lazy as _

from huismus.assistants import key as assistant_key
from huismus.core import auto_backups, cloud_backups, desktop, updates
from huismus.core.appearance import language_name
from huismus.core.models import THEME_CHOICES
from huismus.core.templatetags.backups import moment
from huismus.core.templatetags.money import money
from huismus.core.text import Text
from huismus.documents.numbering import next_numbers_if_issued_today
from huismus.expenses import ai_service, inbox, reading
from huismus.overview import profile as profile_axes

from . import smtp
from .forms import MAIL_TEXT_FIELDS
from .models import Settings


@dataclass(frozen=True)
class Topic:
    slug: str
    title: Text
    intro: Text
    fields: tuple[str, ...]


TOPICS = (
    Topic(
        "bedrijf",
        _("Bedrijf"),
        _("Staat op elke factuur: naam, adres, KvK, btw-nummer, bank en e-mail."),
        (
            "business_name",
            "legal_entity",
            "legal_form",
            "address_line1",
            "address_line2",
            "postal_code",
            "city",
            "country",
            "email",
            "phone",
            "website",
            "kvk_number",
            "vat_number",
            "iban",
            "bic",
            "account_name",
            "only_private_account",
        ),
    ),
    Topic(
        "kor",
        _("Btw"),
        _("Of je btw rekent, en de teksten onder je facturen die daarbij horen."),
        (
            "vat_choice",
            "kor_text",
            "exempt_text",
            "kor_limit_cents",
            "kor_warning_percent",
            "reverse_charge_text",
            "prices_include_vat",
        ),
    ),
    Topic(
        "facturen",
        _("Facturen en nummering"),
        _("Betalingstermijn, nummerformaten en standaardtaal."),
        (
            "default_payment_terms_days",
            "payment_link",
            "invoice_number_format",
            "quote_number_format",
            "number_reset_yearly",
            "next_invoice_number",
            "next_quote_number",
            "default_language",
        ),
    ),
    Topic(
        "huisstijl",
        _("Huisstijl"),
        _("Je logo, je briefpapier en de voettekst van je facturen."),
        ("logo", "letterhead", "letterhead_clear", "default_footer_text"),
    ),
    Topic(
        "mailen",
        _("Mailen"),
        _("Hoe Huismus je facturen en offertes mailt, en met welke tekst."),
        (
            "smtp_provider",
            "smtp_host",
            "smtp_port",
            "smtp_security",
            "smtp_username",
            "smtp_password",
            "smtp_from_email",
            *(name for _kind, _part, _language, name in MAIL_TEXT_FIELDS),
            "terms",
            "terms_clear",
        ),
    ),
)

# Instellingen › Menu (#260): a topic like the others, but in the
# group Huismus (GROUPS below).
TOPICS += (
    Topic(
        "menu",
        _("Menu"),
        _("Kies wat je in het menu ziet. Waar al iets in staat, blijft erin."),
        ("show_quotes", "show_hours", "show_expenses", "show_mileage", "show_bank"),
    ),
)

BY_SLUG = {topic.slug: topic for topic in TOPICS}

# The parts in the order of the menu, for the card's line.
PART_NAMES = (
    (profile_axes.QUOTES, _("Offertes")),
    (profile_axes.HOURS, _("Uren")),
    (profile_axes.EXPENSES, _("Uitgaven")),
    (profile_axes.MILEAGE, _("Kilometers")),
    (profile_axes.BANK, _("Bank")),
)


def business_is_complete(settings: Settings) -> bool:
    """Every field of Bedrijf that the settings require is filled in. A
    switch is an answer when it is off too."""
    fields = [Settings._meta.get_field(name) for name in BY_SLUG["bedrijf"].fields]
    return all(
        getattr(settings, field.name)
        for field in fields
        if not field.blank and not isinstance(field, models.BooleanField)
    )


def cards(settings: Settings, theme: str = "") -> list[dict]:
    """The overview: per topic its line and, where it says something, a pill
    (its text and huismus.css class). theme: the signed-in user's, for the
    card Weergave."""
    # Quiet text, never a coloured pill: a tick for on, grey for off, the
    # warning sign where you have to do something (huismus-intern/besluiten.md,
    # 2026-11-15). Only "te laat" has a colour.
    ok, warn, off = "state-on", "state-attention", "state-off"
    # A context of its own: in English "Uit" is "Off", not "Out".
    off_text = pgettext_lazy("setting", "Uit")
    summary = {}

    place = " · ".join(part for part in (settings.business_name, settings.city) if part)
    summary["bedrijf"] = (
        place or _("Nog niet ingevuld"),
        (_("Compleet"), ok) if business_is_complete(settings) else (_("Niet compleet"), warn),
    )

    # The limit and percentage the user set, never a rule of our own (M12).
    # Instellingen → Btw: which choice, and a warning only where a text that
    # issuing needs is missing (issue #53).
    if settings.kor_enabled:
        summary["kor"] = (
            _("KOR · grens %(limit)s · waarschuwen vanaf %(percent)s%%")
            % {"limit": money(settings.kor_limit_cents), "percent": settings.kor_warning_percent},
            None,
        )
    elif settings.vat_exempt:
        summary["kor"] = (
            _("Geen btw om een andere reden"),
            None if settings.exempt_text.strip() else (_("Tekst ontbreekt"), warn),
        )
    else:
        summary["kor"] = (_("Btw op je facturen"), None)

    next_invoice = next_numbers_if_issued_today(settings)["invoice"]
    summary["facturen"] = (
        _("Volgende factuur: %(number)s") % {"number": next_invoice} if next_invoice else "",
        None,
    )

    logo = settings.logo.name.rsplit("/", 1)[-1] if settings.logo else ""
    names = [name for name in (logo, settings.letterhead_name) if name]
    if names:
        summary["huisstijl"] = (" · ".join(names), (_("Logo") if logo else _("Briefpapier"), ok))
    else:
        summary["huisstijl"] = (_("Nog geen logo"), None)

    if smtp.is_configured(settings):
        provider = "Gmail" if settings.smtp_provider == "gmail" else _("Eigen server")
        summary["mailen"] = (
            _("via %(address)s") % {"address": smtp.sender(settings)},
            (provider, ok),
        )
    else:
        summary["mailen"] = (_("Nog niet ingesteld"), (off_text, off))

    # What is in the menu now, not what was chosen: why a part stays, the
    # page itself says.
    shown = profile_axes.profile(settings).parts_shown
    names = [str(name) for part, name in PART_NAMES if part in shown]
    summary["menu"] = (", ".join(names) or _("Alleen facturen"), None)

    result = [
        {
            "title": topic.title,
            "intro": topic.intro,
            "slug": topic.slug,
            "url": reverse("business:topic", args=[topic.slug]),
            "line": summary[topic.slug][0],
            "pill": summary[topic.slug][1],
        }
        for topic in TOPICS
    ]
    result.append(_backups_card(ok, off))
    result.append(_devices_card(ok, off))
    # With Uitgaven out of the menu the receipts' settings go too, unless
    # one is set up (huismus-intern/besluiten.md, 2026-11-22).
    if profile_axes.EXPENSES in shown or inbox.is_on():
        result.append(_receipts_folder_card(ok, off))
    if profile_axes.EXPENSES in shown or ai_service.is_on():
        result.append(_receipt_reading_card(ok, off))
    result.append(_export_card())
    result.append(_assistants_card(ok, off))
    result.append(_updates_card(ok, off))
    if django_settings.DESKTOP:
        result.append(_password_card(ok, off))
    result.append(_appearance_card(theme))
    return result


def _backups_card(ok, off) -> dict:
    """Back-ups (SPEC.md M11, M15) is not a part of the settings form, but
    its own page (core.backup_views)."""
    status = auto_backups.load_status()
    cloud = cloud_backups.load()
    last = auto_backups.last_success()
    if not status.folder and not cloud.service:
        line, pill = _("Nog geen map gekozen"), (pgettext_lazy("setting", "Uit"), off)
    elif status.failed or (cloud.service and cloud.failed):
        line, pill = _("De laatste back-up is mislukt"), (_("Mislukt"), "state-attention")
    else:
        line = _("Laatste back-up: %(moment)s") % {"moment": moment(last)} if last else ""
        pill = (pgettext_lazy("setting", "Aan"), ok)
    return {
        "title": _("Back-ups"),
        "intro": _("Elke dag een kopie van je administratie in een map die jij kiest."),
        "slug": "back-ups",
        "url": reverse("business:backups"),
        "line": line,
        "pill": pill,
    }


def _devices_card(ok, off) -> dict:
    """Apparaten (issue #74, design H01, H08): always there, "Uit" until a
    device is linked; next to Back-ups, as it uses the same cloud and code."""
    from huismus.devices import state as device_state
    from huismus.devices import sync
    from huismus.devices.models import MAIN_LETTER, Device
    from huismus.devices.places import copy_line

    state = device_state.load()
    if not state.is_on:
        line = _("Je administratie ook op je iPad of telefoon")
        pill = (pgettext_lazy("setting", "Uit"), off)
    elif state.moved:
        line = _("Je administratie staat nu op een ander apparaat.")
        pill = (_("Gestopt"), "state-attention")
    else:
        count = Device.objects.exclude(letter=MAIN_LETTER).filter(unlinked_at=None).count()
        parts = [ngettext("%(count)s meekijker", "%(count)s meekijkers", count) % {"count": count}]
        if state.copy_at_time:
            parts.append(copy_line(state.copy_at_time).lower())
        line = " · ".join(parts)
        if state.failed:
            pill = (_("Mislukt"), "state-attention")
        elif not state.first_done and sync.busy():
            pill = (_("Bezig"), "state-wait")
        else:
            pill = (pgettext_lazy("setting", "Aan"), ok)
    return {
        "title": _("Apparaten"),
        "intro": _("Je administratie op je iPad, telefoon of een tweede computer."),
        "slug": "apparaten",
        "url": reverse("devices:index"),
        "line": line,
        "pill": pill,
    }


def _receipts_folder_card(ok, off) -> dict:
    """Bonnetjesmap (SPEC.md M20, expenses.inbox_views): where Huismus picks
    up receipts saved on the road."""
    status = inbox.load()
    if not inbox.is_on(status):
        line, pill = _("Nog geen map gekozen"), (pgettext_lazy("setting", "Uit"), off)
    elif status.failed:
        line, pill = _("Ophalen is mislukt"), (_("Mislukt"), "state-attention")
    else:
        line, pill = inbox.place(status), (pgettext_lazy("setting", "Aan"), ok)
    return {
        "title": _("Bonnetjesmap"),
        "intro": _("Bonnetjes van onderweg, vanzelf in Huismus."),
        "slug": "bonnetjesmap",
        "url": reverse("business:receipts_folder"),
        "line": line,
        "pill": pill,
    }


def _receipt_reading_card(ok, off) -> dict:
    """Bonnetjes lezen (SPEC.md M20, part 3, expenses.reading_views): the
    user's own AI service turns receipts into expenses to check."""
    if not ai_service.is_on():
        # The overview shows no intro, so the line says what goes here: your
        # own API key (BUGS-BY-HAND.md, 2026-11-07).
        line = _("Nog geen AI-dienst met API-sleutel")
        pill = (pgettext_lazy("setting", "Uit"), off)
    elif reading.failure_to_show():
        line, pill = _("Lezen is mislukt"), (_("Mislukt"), "state-attention")
    else:
        line = _("Met %(service)s") % {"service": ai_service.name()}
        pill = (pgettext_lazy("setting", "Aan"), ok)
    return {
        "title": _("Bonnetjes lezen met AI"),
        "intro": _(
            "Met je eigen AI-dienst en API-sleutel maakt Huismus van elk nieuw bonnetje "
            "een uitgave om na te kijken."
        ),
        "slug": "bonnetjes-lezen",
        "url": reverse("business:receipt_reading"),
        "line": line,
        "pill": pill,
    }


def _export_card() -> dict:
    """Exporteren (SPEC.md M19, export.views), next to Back-ups. No
    pill: nothing to switch on."""
    return {
        "title": _("Exporteren"),
        "intro": _("Al je facturen, offertes, klanten en uitgaven in één ZIP."),
        "slug": "exporteren",
        "url": reverse("business:export"),
        "line": "",
        "pill": None,
    }


def _assistants_card(ok, off) -> dict:
    """AI-assistenten (SPEC.md M16, assistants.views), everywhere."""
    if not assistant_key.current():
        line, pill = _("Nog niet gekoppeld"), (pgettext_lazy("setting", "Uit"), off)
    elif assistant_key.is_used():
        line, pill = "", (_("Gekoppeld"), ok)
    else:
        line, pill = "", (_("Wacht op verbinding"), "state-wait")
    return {
        "title": _("AI-assistenten"),
        "intro": _("Laat een AI-assistent met je administratie werken."),
        "slug": "ai-assistenten",
        "url": reverse("business:assistants"),
        "line": line,
        "pill": pill,
    }


def _updates_card(ok, off) -> dict:
    """SPEC.md M11, core.update_views. In Docker it only says so."""
    status = updates.load_status()
    release = updates.available()
    if release is not None:
        line = _("Huismus %(version)s is er") % {"version": release.version}
    else:
        line = _("Versie %(version)s") % {"version": updates.current_version()}
    if updates.by_store():
        # No switch, so no Aan/Uit (huismus-intern/besluiten.md, 2026-11-13).
        return {
            "title": _("Updates"),
            "intro": _("De Microsoft Store werkt Huismus bij."),
            "slug": "updates",
            "url": reverse("business:updates"),
            "line": line,
            "pill": None,
        }
    on, off_text = pgettext_lazy("setting", "Aan"), pgettext_lazy("setting", "Uit")
    return {
        "title": _("Updates"),
        "intro": _("Huismus werkt zichzelf bij.")
        if django_settings.DESKTOP
        else _("Huismus zegt het als er een nieuwe versie is."),
        "slug": "updates",
        "url": reverse("business:updates"),
        "line": line,
        "pill": (on, ok) if status.enabled else (off_text, off),
    }


def _password_card(ok, off) -> dict:
    """Only in the desktop app (SPEC.md M11, core.password_views)."""
    on = desktop.user_with_password() is not None
    return {
        "title": _("Wachtwoord"),
        "intro": _("Een wachtwoord vragen als Huismus opent. Standaard uit."),
        "slug": "wachtwoord",
        "url": reverse("business:password"),
        "line": _("Huismus vraagt een wachtwoord") if on else _("Huismus opent zonder wachtwoord"),
        "pill": (pgettext_lazy("setting", "Aan"), ok)
        if on
        else (pgettext_lazy("setting", "Uit"), off),
    }


def _appearance_card(theme) -> dict:
    """Taal en thema, last (huismus-intern/besluiten.md, 2026-10-31): the language
    of this device and the user's theme. No pill: nothing to switch on."""
    return {
        "title": _("Weergave"),
        "intro": _("Taal en thema van Huismus. Je facturen veranderen niet."),
        "slug": "weergave",
        "url": reverse("business:appearance"),
        "line": f"{language_name(get_language())} · {dict(THEME_CHOICES)[theme]}",
        "pill": None,
    }


# The overview's groups, in this order; within a group the cards keep the
# order of cards() (huismus-intern/besluiten.md, 2026-11-15).
GROUPS = (
    (_("Bedrijf en facturen"), ("bedrijf", "kor", "facturen", "huisstijl", "mailen")),
    (_("Bonnetjes"), ("bonnetjesmap", "bonnetjes-lezen")),
    (_("Back-ups en apparaten"), ("back-ups", "apparaten", "exporteren")),
    (_("Huismus"), ("menu", "ai-assistenten", "updates", "wachtwoord", "weergave")),
)

# An icon per card, from huismus/templates/icons.svg.
ICONS = {
    "bedrijf": "building",
    "kor": "percent",
    "facturen": "hash",
    "huisstijl": "image",
    "mailen": "mail",
    "bonnetjesmap": "folder",
    "bonnetjes-lezen": "sparkles",
    "back-ups": "archive",
    "apparaten": "devices",
    "exporteren": "download",
    "menu": "menu",
    "ai-assistenten": "chat",
    "updates": "refresh",
    "wachtwoord": "lock",
    "weergave": "sun",
}


def grouped(cards: list[dict]) -> list[tuple[str, list[dict]]]:
    """The cards in their groups, each with its icon; a group without a
    card on this installation is left out."""
    by_slug = {card["slug"]: {**card, "icon": ICONS[card["slug"]]} for card in cards}
    result = []
    for title, slugs in GROUPS:
        members = [by_slug.pop(slug) for slug in slugs if slug in by_slug]
        if members:
            result.append((title, members))
    if by_slug:  # a card that has no group yet: last, never lost
        result[-1][1].extend(by_slug.values())
    return result
