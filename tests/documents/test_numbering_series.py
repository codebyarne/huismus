# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A series per device (issue #74, invariant 2 and hard rule 3): the main
device numbers as before; a linked device puts its letter in front
("B-2026-0003") and counts on its own, without gaps in its own series."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from django.db import connections, transaction

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.devices.identity import set_this_device_letter
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine, NumberSequence
from huismus.documents.numbering import (
    allocate_number,
    next_numbers_if_issued_today,
    next_sequence_number,
    peek_next_number,
)
from huismus.documents.quoting import send_quote
from tests.support import clean_up_issued_documents_for_flush

pytestmark = pytest.mark.django_db

YEAR = date.today().year


@pytest.fixture(autouse=True)
def _a_viewer_may_issue_here(monkeypatch):
    """A viewer issues from step 5 of issue #74 on (devices.sync); these
    tests are about its series."""
    from huismus.devices import sync

    monkeypatch.setattr(sync, "viewer_may_issue", lambda: True)


@pytest.fixture(autouse=True)
def data_dir(settings, tmp_path):
    # Which device this is lives in DATA_DIR (devices.identity).
    settings.DATA_DIR = tmp_path
    return tmp_path


def _settings():
    settings = Settings.load()
    settings.business_name = "Voorbeeld BV"
    settings.address_line1 = "Hoofdstraat 1"
    settings.postal_code = "1234 AB"
    settings.city = "Amsterdam"
    settings.kvk_number = "12345678"
    settings.iban = "NL91ABNA0417164300"
    settings.email = "info@example.invalid"
    settings.invoice_number_format = "{year}-{seq:04d}"
    settings.quote_number_format = "OFF-{year}-{seq:03d}"
    settings.number_reset_yearly = True
    settings.save()
    return settings


def _issued_invoice():
    document = Document.objects.create(
        kind="invoice", status="draft", contact=Contact.objects.create(company_name="Klant BV")
    )
    DocumentLine.objects.create(
        document=document, description="Werk", quantity="1", unit_price_cents=10000
    )
    return issue(document)


def _sent_quote():
    document = Document.objects.create(
        kind="quote", status="draft", contact=Contact.objects.create(company_name="Klant BV")
    )
    DocumentLine.objects.create(
        document=document, description="Werk", quantity="1", unit_price_cents=10000
    )
    return send_quote(document)


def test_two_series_count_side_by_side():
    with transaction.atomic():
        assert allocate_number("invoice", 2026, series="") == 1
        assert allocate_number("invoice", 2026, series="B") == 1
        assert allocate_number("invoice", 2026, series="") == 2
        assert allocate_number("invoice", 2026, series="B") == 2
        assert allocate_number("invoice", 2026, series="C") == 1
    rows = NumberSequence.objects.filter(kind="invoice", year=2026)
    assert sorted(rows.values_list("series", "last_value")) == [("", 2), ("B", 2), ("C", 1)]


def test_without_a_yearly_reset_each_series_has_one_row():
    with transaction.atomic():
        allocate_number("quote", None, series="")
        allocate_number("quote", None, series="B")
        allocate_number("quote", None, series="B")
    assert NumberSequence.objects.get(kind="quote", year=None, series="").last_value == 1
    assert NumberSequence.objects.get(kind="quote", year=None, series="B").last_value == 2


def test_the_main_device_numbers_as_before():
    _settings()
    assert _issued_invoice().number == f"{YEAR}-0001"
    assert _sent_quote().number == f"OFF-{YEAR}-001"
    assert NumberSequence.objects.filter(series="").count() == 2


def test_a_linked_device_puts_its_letter_in_front_without_gaps():
    _settings()
    first_main = _issued_invoice()
    set_this_device_letter("B")
    numbers = [_issued_invoice().number for _ in range(3)]
    quote = _sent_quote()
    set_this_device_letter("A")
    second_main = _issued_invoice()

    assert numbers == [f"B-{YEAR}-0001", f"B-{YEAR}-0002", f"B-{YEAR}-0003"]
    assert quote.number == f"B-OFF-{YEAR}-001"
    # The main device's series didn't move for B's numbers.
    assert (first_main.number, second_main.number) == (f"{YEAR}-0001", f"{YEAR}-0002")


def test_credit_notes_share_the_invoice_series_of_the_device():
    _settings()
    set_this_device_letter("B")
    invoice = _issued_invoice()
    credit = Document.objects.create(
        kind="credit_note", status="draft", contact=invoice.contact, related_document=invoice
    )
    DocumentLine.objects.create(
        document=credit, description="Terug", quantity="1", unit_price_cents=10000
    )
    assert issue(credit).number == f"B-{YEAR}-0002"


def test_the_next_number_is_shown_for_this_device():
    settings = _settings()
    _issued_invoice()
    assert next_numbers_if_issued_today(settings) == {
        "invoice": f"{YEAR}-0002",
        "quote": f"OFF-{YEAR}-001",
    }
    set_this_device_letter("B")
    assert next_numbers_if_issued_today(settings) == {
        "invoice": f"B-{YEAR}-0001",
        "quote": f"B-OFF-{YEAR}-001",
    }
    assert next_sequence_number("invoice", year=YEAR) == 1
    assert peek_next_number("invoice", "{seq}", year=None, series="C") == "C-1"


def test_a_number_that_exists_is_still_refused_in_a_series():
    # The check in number_for() stays: a number of B that an import already
    # holds is refused, not given twice.
    from huismus.documents.issuing import IssueError

    _settings()
    Document.objects.create(
        kind="invoice", status="issued", number=f"B-{YEAR}-0001", issue_date=date.today()
    )
    set_this_device_letter("B")
    with pytest.raises(IssueError, match=f"B-{YEAR}-0001"):
        _issued_invoice()


@pytest.mark.django_db(transaction=True)
def test_two_series_are_gap_free_and_duplicate_free_under_concurrency():
    # As tests/documents/test_numbering.py's concurrency test, with two
    # series drawing at the same time: each gets 1..n, none takes from the
    # other.
    per_series = 12

    def draw(series):
        try:
            with transaction.atomic():
                return series, allocate_number("invoice", 2026, series=series)
        finally:
            connections.close_all()

    work = ["", "B"] * per_series
    try:
        with ThreadPoolExecutor(max_workers=len(work)) as pool:
            drawn = list(pool.map(draw, work))

        for series in ("", "B"):
            numbers = sorted(number for s, number in drawn if s == series)
            assert numbers == list(range(1, per_series + 1))
            row = NumberSequence.objects.get(kind="invoice", year=2026, series=series)
            assert row.last_value == per_series
    finally:
        clean_up_issued_documents_for_flush()


def test_setting_the_next_number_by_hand_counts_in_its_own_series():
    # The main series' numbers don't count against B's: only numbers with
    # B- in front are in B's way, and the row of B is the one that moves.
    from huismus.documents.numbering import (
        NumberingError,
        check_next_sequence_number,
        lowest_next_sequence_number,
        set_next_sequence_number,
    )

    for number in (f"{YEAR}-0041", f"B-{YEAR}-0005"):
        Document.objects.create(
            kind="invoice",
            status="issued",
            number=number,
            issue_date=date(YEAR, 1, 2),
            source="moneybird",
        )
    template = "{year}-{seq:04d}"
    assert lowest_next_sequence_number("invoice", template, year=YEAR, series="") == 42
    assert lowest_next_sequence_number("invoice", template, year=YEAR, series="B") == 6
    with pytest.raises(NumberingError):
        check_next_sequence_number("invoice", template, year=YEAR, value=5, series="B")

    set_next_sequence_number("invoice", template, year=YEAR, value=7, series="B")
    assert next_sequence_number("invoice", year=YEAR, series="B") == 7
    assert next_sequence_number("invoice", year=YEAR, series="") == 1
