# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Deleting the last issued invoice of the series (#499,
documents.deleting): its number is free again, so no gap appears. Every
other issued document stays."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from django.db import IntegrityError, connection, connections
from django.urls import reverse

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.deleting import DeleteError, can_delete_issued, delete_issued
from huismus.documents.in_transit import being_mailed
from huismus.documents.issuing import issue
from huismus.documents.mailing import send_document
from huismus.documents.models import (
    Document,
    DocumentLine,
    EmailLog,
    ImmutableDocumentError,
    NumberSequence,
    Payment,
    RecurringInvoice,
    ReleasedNumber,
)
from huismus.documents.recurring import start_series
from huismus.documents.reopening import reopen
from huismus.hours.models import TimeEntry
from tests.support import clean_up_issued_documents_for_flush

pytestmark = pytest.mark.django_db


def _draft(**overrides):
    contact = Contact.objects.create(company_name="Klant BV", city="Utrecht")
    fields = {"kind": "invoice", "status": "draft", "contact": contact, **overrides}
    document = Document.objects.create(**fields)
    DocumentLine.objects.create(
        document=document, description="Consult", quantity="1", unit_price_cents=10000
    )
    return document


def _issued(**overrides):
    return issue(_draft(**overrides))


def _mail(document, *, succeeded=True):
    return EmailLog.objects.create(
        document=document,
        to="klant@example.invalid",
        subject="Factuur",
        attachment_name="factuur.pdf",
        attachment_sha256="0" * 64,
        succeeded=succeeded,
    )


def _refused(document):
    """Refused by the page and by the function, and nothing changed."""
    number = document.number
    counters = list(NumberSequence.objects.order_by("pk").values_list("pk", "last_value"))
    assert not can_delete_issued(document)
    with pytest.raises(DeleteError):
        delete_issued(document)
    stored = Document.objects.get(pk=document.pk)
    assert (stored.status, stored.number) == ("issued", number)
    assert stored.lines.count() == 1
    assert list(NumberSequence.objects.order_by("pk").values_list("pk", "last_value")) == counters
    assert not ReleasedNumber.objects.exists()


def test_the_last_invoice_goes_and_the_next_one_gets_its_number():
    first = _issued()
    last = _issued()
    pk, number = last.pk, last.number
    assert can_delete_issued(last)

    delete_issued(last)

    assert not Document.objects.filter(pk=pk).exists()
    assert not DocumentLine.objects.filter(document_id=pk).exists()
    assert Document.objects.get(pk=first.pk).status == "issued"
    assert ReleasedNumber.objects.get().number == number
    assert _issued().number == number


def test_one_by_one_from_the_end():
    first, last = _issued(), _issued()
    assert not can_delete_issued(first)
    delete_issued(last)
    delete_issued(first)
    assert not Document.objects.exists()
    assert NumberSequence.objects.get(kind="invoice").last_value == 0


def test_an_earlier_invoice_stays():
    first = _issued()
    _issued()
    _refused(first)


def test_a_mailed_invoice_stays():
    invoice = _issued()
    _mail(invoice)
    _refused(invoice)


def test_an_invoice_whose_mail_failed_stays():
    # It may have arrived all the same, and the log of a mail is never deleted.
    invoice = _issued()
    _mail(invoice, succeeded=False)
    _refused(invoice)


def test_an_invoice_whose_mail_is_on_its_way_stays():
    invoice = _issued()
    with being_mailed(invoice), pytest.raises(DeleteError):
        delete_issued(invoice)
    assert Document.objects.get(pk=invoice.pk).status == "issued"
    assert NumberSequence.objects.get(kind="invoice").last_value == 1


def test_mailing_says_so_while_the_mail_is_on_its_way(monkeypatch):
    from django.core.mail import EmailMultiAlternatives

    invoice = _issued()
    refused = []

    def slow_server(message):
        try:
            delete_issued(invoice)
        except DeleteError:
            refused.append(True)

    monkeypatch.setattr(EmailMultiAlternatives, "send", slow_server)
    send_document(invoice, to=["klant@example.invalid"], subject="x", body="x", bcc_self=False)
    assert refused == [True]
    assert invoice.emails.count() == 1


def test_a_deleted_invoice_is_not_mailed(mailoutbox):
    invoice = _issued()
    stale = Document.objects.get(pk=invoice.pk)
    delete_issued(invoice)
    with pytest.raises(Document.DoesNotExist):
        send_document(stale, to=["klant@example.invalid"], subject="x", body="x", bcc_self=False)
    assert not mailoutbox


def test_the_last_of_a_year_stays_once_the_next_year_has_a_number():
    old = _issued(issue_date=date(2026, 12, 30))
    assert can_delete_issued(old)
    new = _issued(issue_date=date(2027, 1, 2))
    _refused(old)
    delete_issued(new)
    delete_issued(old)
    assert not Document.objects.exists()


def test_a_paid_invoice_stays():
    invoice = _issued()
    Payment.objects.create(document=invoice, paid_on=date(2026, 1, 5), amount_cents=100)
    _refused(invoice)


def test_an_invoice_with_a_draft_credit_note_stays():
    invoice = _issued()
    _draft(kind="credit_note", related_document=invoice)
    _refused(invoice)


def test_an_invoice_before_a_credit_note_stays_and_so_does_the_credit_note():
    invoice = _issued()
    credit_note = issue(_draft(kind="credit_note", related_document=invoice))
    _refused(invoice)
    _refused(credit_note)


def test_an_imported_invoice_stays():
    _refused(_issued(source="moneybird", external_id="1"))


def test_an_invoice_whose_number_no_longer_fits_the_format_stays():
    invoice = _issued()
    settings = Settings.load()
    settings.invoice_number_format = "F{seq:05d}"
    settings.save()
    _refused(invoice)


def test_a_number_of_another_device_stays():
    invoice = _issued()
    connection.cursor().execute(
        "UPDATE documents_numbersequence SET series = 'B' WHERE kind = 'invoice'"
    )
    _refused(invoice)


def test_not_on_a_device_that_may_not_give_numbers(monkeypatch):
    from huismus.documents import numbering

    invoice = _issued()

    def refuse():
        raise numbering.NumberingError("Uitgeven doe je op je hoofdapparaat.")

    monkeypatch.setattr(numbering, "check_may_issue", refuse)
    _refused(invoice)


def test_an_invoice_edited_after_issuing_can_go_too():
    invoice = issue(reopen(_issued()))
    delete_issued(invoice)
    assert not Document.objects.exists()


def test_a_draft_is_not_an_issued_invoice():
    draft = _draft()
    assert not can_delete_issued(draft)
    with pytest.raises(DeleteError):
        delete_issued(draft)
    assert Document.objects.filter(pk=draft.pk).exists()


def test_its_hours_are_free_again():
    invoice = _issued()
    entry = TimeEntry.objects.create(
        date=date(2026, 1, 5),
        contact=invoice.contact,
        hours="1",
        rate_cents=10000,
        invoice=invoice,
    )
    delete_issued(invoice)
    entry.refresh_from_db()
    assert entry.invoice_id is None


def test_a_series_with_only_this_invoice_goes_along():
    invoice = _issued()
    start_series(invoice, "month", date.today() + timedelta(days=30))
    delete_issued(invoice)
    assert not RecurringInvoice.objects.exists()


def test_a_failure_halfway_changes_nothing(monkeypatch):
    invoice = _issued()

    def fail(*args, **kwargs):
        raise RuntimeError("stroom weg")

    monkeypatch.setattr(Document, "delete", fail)
    with pytest.raises(RuntimeError):
        delete_issued(invoice)
    assert Document.objects.get(pk=invoice.pk).status == "issued"
    assert NumberSequence.objects.get(kind="invoice").last_value == 1
    assert not ReleasedNumber.objects.exists()


# --- The model and the triggers still refuse everything else -----------------


def _raw_delete(document):
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM documents_document WHERE id = %s", [document.pk])


def test_the_model_refuses_without_a_released_number():
    invoice = _issued()
    with pytest.raises(ImmutableDocumentError):
        invoice.delete()
    with pytest.raises(ImmutableDocumentError):
        reopen(invoice).delete()


def test_the_trigger_refuses_an_issued_invoice_even_with_a_released_number():
    invoice = _issued()
    ReleasedNumber.objects.create(document_id=invoice.pk, number=invoice.number)
    with pytest.raises(IntegrityError, match="immutable"):
        _raw_delete(invoice)


@pytest.mark.parametrize("wrong", ["number", "document"])
def test_the_trigger_refuses_the_released_number_of_another_invoice(wrong):
    invoice = reopen(_issued())
    ReleasedNumber.objects.create(
        document_id=invoice.pk + (wrong == "document"),
        number=invoice.number + ("x" if wrong == "number" else ""),
    )
    with pytest.raises(IntegrityError, match="immutable"):
        _raw_delete(invoice)


def test_the_trigger_refuses_a_credit_note_with_a_released_number():
    credit_note = reopen(issue(_draft(kind="credit_note", related_document=_issued())))
    ReleasedNumber.objects.create(document_id=credit_note.pk, number=credit_note.number)
    with pytest.raises(IntegrityError, match="immutable"):
        _raw_delete(credit_note)


@pytest.mark.django_db(transaction=True)
def test_issuing_while_deleting_leaves_no_gap_and_no_number_twice():
    try:
        last = [_issued() for _ in range(3)][-1]
        drafts = [_draft() for _ in range(8)]

        def run(action):
            try:
                action()
            except DeleteError:
                pass  # another invoice was issued first: it stays
            finally:
                connections.close_all()

        actions = [lambda d=draft: issue(d) for draft in drafts]
        actions.insert(3, lambda: delete_issued(last))
        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            list(pool.map(run, actions))

        numbers = sorted(Document.objects.filter(kind="invoice").values_list("number", flat=True))
        values = [int(number[-4:]) for number in numbers]
        assert values == list(range(1, len(values) + 1))
        assert NumberSequence.objects.get(kind="invoice").last_value == len(values)
        assert len(values) in (10, 11)
    finally:
        clean_up_issued_documents_for_flush()


# --- The page ----------------------------------------------------------------


@pytest.fixture
def logged_in(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("freelancer"))
    return client


def test_the_page_offers_it_only_for_the_last_invoice(logged_in):
    first, last = _issued(), _issued()
    for invoice, offered in ((first, False), (last, True)):
        page = logged_in.get(reverse("documents:edit", args=[invoice.pk])).content.decode()
        assert (reverse("documents:delete_issued", args=[invoice.pk]) in page) is offered


def test_posting_deletes_it_and_says_the_number_is_free(logged_in):
    invoice = _issued()
    response = logged_in.post(reverse("documents:delete_issued", args=[invoice.pk]), follow=True)
    assert not Document.objects.exists()
    assert f"Nummer {invoice.number} is weer vrij" in response.content.decode()


def test_only_by_post(logged_in):
    invoice = _issued()
    logged_in.get(reverse("documents:delete_issued", args=[invoice.pk]))
    assert Document.objects.filter(pk=invoice.pk).exists()


def test_a_refusal_is_told_on_the_page(logged_in):
    first = _issued()
    _issued()
    response = logged_in.post(reverse("documents:delete_issued", args=[first.pk]), follow=True)
    assert Document.objects.filter(pk=first.pk).exists()
    assert "creditnota" in response.content.decode()
