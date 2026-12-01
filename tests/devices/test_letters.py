# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Giving a device its letter (issue #74, product-owner agent 2026-12-01):
B, C, … in order, never one that was given before, and never one whose
prefix ("X-") a number format can make or an existing number starts with.
So a number of one device can never be that of another, also offline."""

from datetime import date

import pytest

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.devices.letters import (
    NoLetterLeft,
    add_device,
    device_for_format,
    format_can_start_with,
    next_free_letter,
)
from huismus.devices.models import LETTERS, Device
from huismus.documents.models import Document

pytestmark = pytest.mark.django_db


def _formats(invoice="{year}-{seq:04d}", quote="OFF-{year}-{seq:03d}"):
    settings = Settings.load()
    settings.invoice_number_format = invoice
    settings.quote_number_format = quote
    settings.save()


def test_the_first_linked_device_gets_b_then_c():
    _formats()
    assert add_device("iPad").letter == "B"
    assert add_device("iPhone").letter == "C"


def test_a_letter_is_never_given_out_again_also_after_unlinking():
    _formats()
    ipad = add_device("iPad")
    ipad.unlinked_at = ipad.linked_at
    ipad.save()
    assert add_device("Nieuwe iPad").letter == "C"


def test_the_main_device_s_letter_is_never_given_out():
    _formats()
    Device.objects.create(letter="A", name="Huismus thuis")
    assert next_free_letter() == "B"


def test_a_letter_a_number_format_can_make_is_skipped():
    _formats(invoice="B-{year}-{seq:04d}", quote="C-{seq}")
    assert next_free_letter() == "D"


def test_a_letter_an_existing_number_starts_with_is_skipped():
    # An imported number "B-17" was given by another package; B- would
    # look like a series of a device.
    _formats()
    Document.objects.create(kind="invoice", status="issued", number="B-17", issue_date=date.today())
    Document.objects.create(kind="quote", status="sent", number="C-3", issue_date=date.today())
    assert next_free_letter() == "D"


def test_with_a_customer_number_in_front_the_customers_count():
    # Moneybird-style "{customer}-{seq}" with a customer typed as "B".
    _formats(invoice="{customer}-{seq:04d}")
    Contact.objects.create(company_name="Bakkerij", customer_number="B")
    assert next_free_letter() == "C"


def test_when_every_letter_is_taken_huismus_says_so():
    _formats()
    for letter in LETTERS:
        Device.objects.create(letter=letter, name=letter)
    with pytest.raises(NoLetterLeft):
        next_free_letter()


@pytest.mark.parametrize(
    ("template", "start", "expected"),
    [
        ("{year}-{seq:04d}", "B-", False),
        ("B-{year}-{seq:04d}", "B-", True),
        ("B{seq:04d}", "B-", False),
        ("BB-{seq}", "B-", False),
        ("OFF-{year}-{seq:03d}", "O-", False),
        ("F{year}", "F-", False),
    ],
)
def test_which_formats_can_start_with_a_prefix(template, start, expected):
    assert format_can_start_with(template, start) is expected


def test_a_format_that_starts_with_a_device_s_prefix_names_that_device():
    _formats()
    ipad = add_device("iPad")
    assert device_for_format("B-{seq}") == ipad
    assert device_for_format("{year}-{seq:04d}") is None
    # The main device's letter is never in a number, so it never conflicts.
    Device.objects.create(letter="A", name="Huismus thuis")
    assert device_for_format("A-{seq}") is None
