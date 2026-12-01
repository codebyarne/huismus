# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The text a mail starts from (SPEC.md M10): per kind of document, plus
the payment reminder for an overdue invoice (#114), and per language, set
in Instellingen → Mailen, or the standard text below when that setting is
empty. Placeholders like {nummer} are filled in per
document; the user can still change everything per mail.
"""

import re

from django.utils import translation
from django.utils.translation import gettext as _

# The kinds of mail text, not Document.kind: one per kind of document, plus
# "reminder", a payment reminder about an invoice (#114) with texts of its
# own, and "next_reminder" for every reminder after the first (#376).
# {nummer}, {bedrag}, {naam} and {bedrijf} work in all of them.
KINDS = ["invoice", "credit_note", "quote", "reminder", "next_reminder"]
REMINDERS = ["reminder", "next_reminder"]
LANGUAGES = ["nl", "en"]

# Every placeholder, and the kinds it belongs to. The names are Dutch in
# both languages: they are what the user types in the settings screen.
PLACEHOLDERS = {
    "nummer": KINDS,
    "bedrag": KINDS,
    "naam": KINDS,
    "bedrijf": KINDS,
    "vervaldatum": ["invoice", *REMINDERS],
    "geldig_tot": ["quote"],
    "openstaand": REMINDERS,
    # Your own payment link (#375, documents.payment_link).
    "betaallink": ["invoice", *REMINDERS],
}
# A line with one of these is left out when it is empty: a date that is
# not set, or no payment link.
OPTIONAL_PLACEHOLDERS = {"vervaldatum", "geldig_tot", "betaallink"}
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def field_name(kind: str, part: str, language: str) -> str:
    """The Settings field for e.g. ("invoice", "subject", "nl")."""
    return f"mail_{kind}_{part}_{language}"


def standard_text(kind: str, part: str, language: str) -> str:
    with translation.override(language):
        if part == "subject":
            return {
                "invoice": _("Factuur {nummer} van {bedrijf}"),
                "credit_note": _("Creditnota {nummer} van {bedrijf}"),
                "quote": _("Offerte {nummer} van {bedrijf}"),
                "reminder": _("Herinnering: factuur {nummer} van {bedrijf}"),
                "next_reminder": _("Nog een herinnering: factuur {nummer} van {bedrijf}"),
            }[kind]
        if kind == "next_reminder":
            # No term, costs or interest: that is another question, first with
            # a source (#376).
            return (
                _("Beste {naam},")
                + "\n\n"
                + _(
                    "Je kreeg al een herinnering voor factuur {nummer}, maar er staat nog "
                    "{openstaand} open. De vervaldatum was {vervaldatum}. In de bijlage vind je "
                    "de factuur nog een keer."
                )
                + "\n"
                + _("Betalen kan ook met deze link: {betaallink}")
                + "\n\n"
                + _("Wil je het bedrag nu overmaken? Heb je al betaald, laat het dan even weten.")
                + "\n\n"
                + _("Met vriendelijke groet,")
                + "\n{bedrijf}\n"
            )
        if kind == "reminder":
            return (
                _("Beste {naam},")
                + "\n\n"
                + _(
                    "Van factuur {nummer} staat nog {openstaand} open. "
                    "De vervaldatum was {vervaldatum}. In de bijlage vind je de factuur."
                )
                + "\n"
                + _("Betalen kan ook met deze link: {betaallink}")
                + "\n\n"
                + _(
                    "Wil je het bedrag zo snel mogelijk overmaken? "
                    "Heb je al betaald, dan kun je deze mail vergeten."
                )
                + "\n\n"
                + _("Met vriendelijke groet,")
                + "\n{bedrijf}\n"
            )
        attached = {
            "invoice": _("In de bijlage vind je factuur {nummer} van {bedrag}."),
            "credit_note": _("In de bijlage vind je creditnota {nummer} van {bedrag}."),
            "quote": _("In de bijlage vind je offerte {nummer} van {bedrag}."),
        }[kind]
        # A line of its own, so it can be left out when there is no date.
        date_line = {
            "invoice": "\n" + _("Wil je hem uiterlijk {vervaldatum} betalen?"),
            "credit_note": "",
            "quote": "\n" + _("De offerte is geldig tot {geldig_tot}."),
        }[kind]
        if kind == "invoice":
            # Its own line too, left out without a payment link (#375).
            date_line += "\n" + _("Betalen kan ook met deze link: {betaallink}")
        return (
            _("Beste {naam},")
            + f"\n\n{attached}{date_line}\n\n"
            + _("Met vriendelijke groet,")
            + "\n{bedrijf}\n"
        )


def unknown_placeholders(text: str, kind: str) -> list[str]:
    """The {…} in text that are not a placeholder for this kind."""
    return [
        f"{{{name}}}"
        for name in _PLACEHOLDER.findall(text)
        if kind not in PLACEHOLDERS.get(name, [])
    ]


def fill(text: str, values: dict[str, str]) -> str:
    """The text with its placeholders filled in. A line with an optional
    placeholder that is empty (a quote without an end date, an invoice
    without a payment link) is left out as a whole; anything else in braces stays as it is."""
    lines = [
        line
        for line in text.split("\n")
        if not any(f"{{{name}}}" in line and not values.get(name) for name in OPTIONAL_PLACEHOLDERS)
    ]
    return _PLACEHOLDER.sub(
        lambda match: values.get(match.group(1), match.group(0)), "\n".join(lines)
    )
