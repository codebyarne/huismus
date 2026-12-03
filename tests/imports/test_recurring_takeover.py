# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Taking over Moneybird's recurring invoices (#330): each schedule becomes
a series (SPEC.md M27) from the invoice it matches, or the report says why
not. Product-owner decisions of 2026-12-03 (huismus-intern/besluiten.md).

Reading the schedule from the export waits for a sample with filled rows
(the example exports hold only the header), so these tests start from a
Schedule as the parser will give it."""

import datetime
from decimal import Decimal

import pytest

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine, RecurringInvoice
from huismus.documents.recurring import start_series, stop_series
from huismus.imports.recurring import Schedule, ScheduleLine, take_over

pytestmark = pytest.mark.django_db

D = datetime.date
NOVEMBER = datetime.date(2026, 11, 1)
TODAY = D(2026, 12, 3)
HOSTING = ScheduleLine("Hosting", Decimal("1"), 5000, 2100)


def _settings():
    settings = Settings.load()
    settings.business_name = "Voorbeeld"
    settings.address_line1 = "Hoofdstraat 1"
    settings.postal_code = "1234 AB"
    settings.city = "Utrecht"
    settings.kvk_number = "12345678"
    settings.iban = "NL91ABNA0417164300"
    settings.email = "info@example.invalid"
    settings.save()


def _contact(name="Bakkerij Vos", number="58"):
    return Contact.objects.create(company_name=name, customer_number=number)


def _invoice(contact, *lines, day=NOVEMBER, status="issued", kind="invoice", related=None):
    _settings()
    invoice = Document.objects.create(
        kind=kind, status="draft", contact=contact, issue_date=day, related_document=related
    )
    for position, line in enumerate(lines or (HOSTING,)):
        DocumentLine.objects.create(
            document=invoice,
            position=position,
            description=line.description,
            quantity=line.quantity,
            unit_price_cents=line.unit_price_cents,
            tax_rate_bp=line.tax_rate_bp,
        )
    if status == "issued":
        issue(invoice)
    return invoice


def _schedule(external_id="mb-1", *lines, **fields):
    lines = lines or (HOSTING,)
    values = {
        "external_id": external_id,
        "customer_number": "58",
        "contact_name": "Bakkerij Vos",
        "lines": lines,
        "total_cents": 6050,
        "frequency": "month",
        "start_date": D(2026, 1, 15),
        "next_date": D(2026, 12, 15),
        "end_date": None,
    }
    values.update(fields)
    return Schedule(**values)


# --- matching ------------------------------------------------------------


def test_a_schedule_becomes_a_series_from_the_matching_invoice():
    invoice = _invoice(_contact())

    [outcome] = take_over([_schedule()], TODAY)

    assert outcome.status == "taken_over"
    assert outcome.invoice == invoice
    series = RecurringInvoice.objects.get()
    assert (series.frequency, series.next_date, series.day) == ("month", D(2026, 12, 15), 15)
    assert (series.source, series.external_id) == ("moneybird", "mb-1")
    assert list(series.links.values_list("document", flat=True)) == [invoice.pk]


def test_the_newest_matching_invoice_wins():
    contact = _contact()
    _invoice(contact, day=D(2026, 9, 1))
    newest = _invoice(contact, day=D(2026, 11, 1))

    [outcome] = take_over([_schedule()], TODAY)

    assert outcome.invoice == newest


def test_without_a_customer_number_the_contact_name_matches():
    invoice = _invoice(_contact(number=""))

    [outcome] = take_over([_schedule(customer_number="")], TODAY)

    assert outcome.invoice == invoice


@pytest.mark.parametrize(
    "line",
    [
        ScheduleLine("Hosting en domein", Decimal("1"), 5000, 2100),
        ScheduleLine("Hosting", Decimal("2"), 5000, 2100),
        ScheduleLine("Hosting", Decimal("1"), 5500, 2100),
        ScheduleLine("Hosting", Decimal("1"), 5000, 900),
    ],
)
def test_other_lines_find_nothing(line):
    _invoice(_contact())

    [outcome] = take_over([_schedule("mb-1", line, total_cents=0)], TODAY)

    assert (outcome.status, outcome.invoice) == ("not_found", None)
    assert not RecurringInvoice.objects.exists()


def test_an_extra_line_finds_nothing():
    _invoice(_contact())
    extra = ScheduleLine("Domein", Decimal("1"), 1000, 2100)

    [outcome] = take_over([_schedule("mb-1", HOSTING, extra, total_cents=7260)], TODAY)

    assert outcome.status == "not_found"


def test_the_lines_compare_as_a_set():
    domain = ScheduleLine("Domein", Decimal("1"), 1000, 2100)
    invoice = _invoice(_contact(), HOSTING, domain)

    [outcome] = take_over([_schedule("mb-1", domain, HOSTING, total_cents=7260)], TODAY)

    assert outcome.invoice == invoice


def test_a_different_total_finds_nothing():
    # Catches a discount on the schedule that its lines don't show.
    _invoice(_contact())

    [outcome] = take_over([_schedule(total_cents=5000)], TODAY)

    assert outcome.status == "not_found"


def test_another_customer_finds_nothing():
    _invoice(_contact(name="Fietsenmaker Jansen", number="12"))

    [outcome] = take_over([_schedule()], TODAY)

    assert outcome.status == "not_found"


def test_only_issued_invoices_count():
    contact = _contact()
    _invoice(contact, status="draft")
    # Same lines and total as the schedule, but a credit note.
    other = _invoice(_contact(name="Fietsenmaker Jansen", number="12"))
    _invoice(contact, kind="credit_note", related=other)

    [outcome] = take_over([_schedule()], TODAY)

    assert outcome.status == "not_found"


def test_an_invoice_in_a_running_series_is_not_taken_again():
    invoice = _invoice(_contact())
    start_series(invoice, "month", D(2026, 12, 1))

    [outcome] = take_over([_schedule()], TODAY)

    assert outcome.status == "not_found"


def test_two_schedules_on_one_invoice_the_second_finds_nothing():
    _invoice(_contact())

    first, second = take_over([_schedule("mb-1"), _schedule("mb-2")], TODAY)

    assert (first.status, second.status) == ("taken_over", "not_found")
    assert RecurringInvoice.objects.count() == 1


# --- the next date ---------------------------------------------------------


def test_a_next_date_in_the_past_moves_to_the_rhythm_after_today():
    _invoice(_contact())

    [outcome] = take_over([_schedule(next_date=D(2026, 3, 15))], TODAY)

    series = RecurringInvoice.objects.get()
    assert series.next_date == D(2026, 12, 15)
    assert (outcome.moneybird_next_date, outcome.next_date) == (D(2026, 3, 15), D(2026, 12, 15))
    assert outcome.moved


def test_today_counts_as_past():
    _invoice(_contact())

    [outcome] = take_over([_schedule(next_date=TODAY, start_date=D(2026, 1, 3))], TODAY)

    assert outcome.next_date == D(2027, 1, 3)


def test_the_day_comes_from_the_start_date():
    # Started on the 31st: Moneybird's next one is 28 February, the one after
    # that is 31 March again.
    _invoice(_contact())

    take_over([_schedule(start_date=D(2026, 1, 31), next_date=D(2027, 2, 28))], TODAY)

    series = RecurringInvoice.objects.get()
    assert (series.next_date, series.day) == (D(2027, 2, 28), 31)


def test_a_future_next_date_is_taken_as_it_is():
    _invoice(_contact())

    [outcome] = take_over([_schedule(next_date=D(2027, 1, 15))], TODAY)

    assert outcome.next_date == D(2027, 1, 15)
    assert not outcome.moved


# --- the end date ------------------------------------------------------------


def test_an_end_date_before_the_next_one_is_not_taken_over():
    _invoice(_contact())

    [outcome] = take_over([_schedule(end_date=D(2026, 12, 1))], TODAY)

    assert outcome.status == "ended"
    assert not RecurringInvoice.objects.exists()


def test_an_end_date_after_the_next_one_is_taken_over_and_said():
    _invoice(_contact())

    [outcome] = take_over([_schedule(end_date=D(2027, 6, 30))], TODAY)

    assert outcome.status == "taken_over"
    assert outcome.end_date == D(2027, 6, 30)


# --- idempotent ------------------------------------------------------------


def test_a_second_import_changes_nothing():
    _invoice(_contact())
    take_over([_schedule()], TODAY)

    [outcome] = take_over([_schedule()], TODAY)

    assert outcome.status == "already"
    assert RecurringInvoice.objects.count() == 1


def test_a_series_stopped_after_the_import_stays_stopped():
    _invoice(_contact())
    take_over([_schedule()], TODAY)
    stop_series(RecurringInvoice.objects.get(), TODAY)

    [outcome] = take_over([_schedule()], TODAY)

    assert outcome.status == "already"
    assert RecurringInvoice.objects.filter(stopped_on=None).count() == 0
