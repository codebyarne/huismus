# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which letter a new device gets (issue #74, product-owner agent
2026-12-01, "Letters").

A linked device numbers in a series of its own: its letter and a dash in
front of the number format (documents.numbering). The demand: a number of
one device can never be that of another, also while one is offline. So the
next letter is the first of B, C, … Z that

- no device ever had (a row stays after unlinking: models.Device),
- no number format can begin with as "X-", and
- no existing document number begins with (an import from another package).

The settings form checks the other way around: a new number format may
not begin with the prefix of a letter that was given out
(business.forms, device_for_format()).
"""

from django.db import transaction

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.models import Document
from huismus.documents.numbering import format_number, uses_customer_number

from .models import LETTERS, MAIN_LETTER, Device


class NoLetterLeft(Exception):
    """All of B to Z are taken."""


def prefix(letter: str) -> str:
    """What a device's letter puts in front of its numbers."""
    return f"{letter}-"


def format_can_start_with(template: str, start: str) -> bool:
    """Whether a number in this format can begin with `start` ("B-").

    The text before the first placeholder is the same in every number.
    {year} and {seq} are digits, so they never make a letter and a dash;
    a customer number can be anything the user typed ("B"), so with
    {customer} the existing customer numbers count too."""
    literal = template.split("{", 1)[0]
    if literal.startswith(start):
        return True
    if len(literal) >= len(start) or not uses_customer_number(template):
        return False
    customers = Contact.objects.exclude(customer_number="").values_list(
        "customer_number", flat=True
    )
    for customer in customers:
        try:
            # Any year and number do: they are digits, and only what comes
            # before them can make a letter and a dash.
            number = format_number(template, year=2026, seq=1, customer=customer.strip())
        except (KeyError, IndexError, ValueError):
            # A format that doesn't fill in gives no numbers at all (the
            # settings form refuses it), so none that could begin with this.
            continue
        if number.startswith(start):
            return True
    return False


def _letter_is_free(letter: str, formats: tuple[str, str]) -> bool:
    start = prefix(letter)
    if Device.objects.filter(letter=letter).exists():
        return False
    if any(format_can_start_with(template, start) for template in formats):
        return False
    return not Document.objects.filter(number__startswith=start).exists()


def next_free_letter(exclude: frozenset[str] = frozenset()) -> str:
    """exclude: letters taken in a way the database doesn't know yet (a
    claim in the cloud the main device never saw, devices.pairing)."""
    settings = Settings.load()
    formats = (settings.invoice_number_format, settings.quote_number_format)
    for letter in LETTERS:
        if letter in exclude:
            continue
        if letter != MAIN_LETTER and _letter_is_free(letter, formats):
            return letter
    raise NoLetterLeft


def add_device(name: str) -> Device:
    """A new device with the next free letter. The unique letter on Device
    refuses a second device that got the same letter at the same moment."""
    with transaction.atomic():
        return Device.objects.create(letter=next_free_letter(), name=name)


def device_for_format(template: str) -> Device | None:
    """The device whose prefix numbers in this format could begin with, if
    any: such a format would give numbers of that device's series."""
    for device in Device.objects.exclude(letter=MAIN_LETTER):
        if format_can_start_with(template, prefix(device.letter)):
            return device
    return None
