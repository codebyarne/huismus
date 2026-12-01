# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which series a number is in, for the lists and Instellingen (issue #74,
design docs/design/ronde-74-onderweg/, S3).

A document doesn't store its series: its number says it. A number that
begins with the letter and dash of a known device is that device's; every
other number is the main device's. That holds because a letter is never
given out while a format or an existing number could begin with it
(devices.letters). A draft without a number is of this device.

All of this is in view once a device other than the main device ever
existed (the data win, product-owner agent 2026-12-01): unlinking doesn't
make its numbers disappear from the lists."""

from dataclasses import dataclass

from django.utils.translation import gettext as _

from huismus.documents.models import Document
from huismus.documents.numbering import next_numbers_if_issued_today

from .identity import this_device_letter
from .models import MAIN_LETTER, Device


def main_device_name() -> str:
    """The main device's name until it can be changed (issue #74, step 4):
    "Huismus thuis", the design's default for Docker."""
    device = Device.objects.filter(letter=MAIN_LETTER).first()
    return device.name if device else _("Huismus thuis")


def other_devices() -> list[Device]:
    """Every device next to the main device, also an unlinked one."""
    return list(Device.objects.exclude(letter=MAIN_LETTER))


def series_of_number(number: str | None, letters: set[str]) -> str:
    """The letter of the device a number came from: MAIN_LETTER for the
    main device, and for a draft without a number this device's."""
    if not number:
        return this_device_letter()
    letter, dash = number[:1], number[1:2]
    return letter if dash == "-" and letter in letters else MAIN_LETTER


@dataclass(frozen=True)
class SeriesFilter:
    """The filter "Reeks" on Facturen and Offertes: the chosen letter, or
    None for every series. Empty (no choices) without other devices."""

    chosen: str | None
    choices: list[tuple[str, str]]
    letters: set[str]

    def keeps(self, document) -> bool:
        return self.chosen is None or series_of_number(document.number, self.letters) == (
            self.chosen
        )


ALL_SERIES = "alle"


def series_filter(value: str | None) -> SeriesFilter:
    devices = other_devices()
    if not devices:
        return SeriesFilter(chosen=None, choices=[], letters=set())
    letters = {device.letter for device in devices}
    choices = [(ALL_SERIES, _("Alle reeksen")), (MAIN_LETTER, main_device_name())]
    choices += [(device.letter, f"{device.name} ({device.letter})") for device in devices]
    chosen = value if value in letters | {MAIN_LETTER} else None
    return SeriesFilter(chosen=chosen, choices=choices, letters=letters)


def other_devices_sentence() -> str:
    """Under the lists: "Nummers met een letter vooraan komen van een ander
    apparaat: B van je iPad, C van je iPhone." Empty without them."""
    this = this_device_letter()
    parts = [
        _("%(letter)s van je %(name)s") % {"letter": device.letter, "name": device.name}
        for device in other_devices()
        if device.letter != this
    ]
    if not parts:
        return ""
    return _("Nummers met een letter vooraan komen van een ander apparaat: %(devices)s.") % {
        "devices": ", ".join(parts)
    }


@dataclass(frozen=True)
class SeriesRow:
    """One row of "Reeksen per apparaat" on Facturen en nummering."""

    letter: str
    name: str
    is_this: bool
    line: str

    @property
    def is_main(self) -> bool:
        return self.letter == MAIN_LETTER


def _last_numbers(letters: set[str]) -> dict[str, dict[str, str]]:
    """Per series the number of the newest invoice (or credit note: they
    share the sequence) and quote."""
    last: dict[str, dict[str, str]] = {}
    documents = (
        Document.objects.exclude(number__isnull=True)
        .exclude(number="")
        .order_by("issue_date", "number", "pk")
        .values_list("kind", "number")
    )
    for kind, number in documents:
        series = series_of_number(number, letters)
        sequence = "quote" if kind == "quote" else "invoice"
        last.setdefault(series, {})[sequence] = number
    return last


def _next_line(row_is_main: bool, numbers: dict, with_quotes: bool) -> str:
    invoice, quote = numbers.get("invoice"), numbers.get("quote") if with_quotes else None
    values = {"invoice": invoice, "quote": quote}
    if row_is_main:
        if invoice and quote:
            return _("Zonder letter · volgende factuur %(invoice)s · offerte %(quote)s") % values
        if invoice:
            return _("Zonder letter · volgende factuur %(invoice)s") % values
        return _("Zonder letter")
    if invoice and quote:
        return _("Volgende factuur %(invoice)s · offerte %(quote)s") % values
    if invoice:
        return _("Volgende factuur %(invoice)s") % values
    return ""


def _last_line(numbers: dict, with_quotes: bool) -> str:
    invoice, quote = numbers.get("invoice"), numbers.get("quote") if with_quotes else None
    values = {"invoice": invoice, "quote": quote}
    if invoice and quote:
        return _("Laatste factuur %(invoice)s · offerte %(quote)s") % values
    if invoice:
        return _("Laatste factuur %(invoice)s") % values
    if quote:
        return _("Laatste offerte %(quote)s") % values
    return _("Nog geen nummers")


def series_rows(settings) -> list[SeriesRow]:
    """The main device first, then the others by letter. Empty while there
    never was another device: the card isn't shown then."""
    devices = other_devices()
    if not devices:
        return []
    letters = {device.letter for device in devices}
    this = this_device_letter()
    last = _last_numbers(letters)
    with_quotes = settings.show_quotes
    rows = []
    for letter, name in [(MAIN_LETTER, main_device_name())] + [
        (device.letter, device.name) for device in devices
    ]:
        if letter == this:
            line = _next_line(
                letter == MAIN_LETTER, next_numbers_if_issued_today(settings), with_quotes
            )
        else:
            line = _last_line(last.get(letter, {}), with_quotes)
        rows.append(SeriesRow(letter=letter, name=name, is_this=letter == this, line=line))
    return rows
