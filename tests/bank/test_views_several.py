# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One transfer for several invoices on the bank page (#255; product-owner
agent 2026-12-01): booked by Huismus, chosen with ticks, undone at once."""

import pytest
from django.urls import reverse

from huismus.bank.models import BankTransaction
from huismus.documents.models import Document, Payment

from .test_reading import _camt, _invoice
from .test_views import PAGE, _settings, _upload, client  # noqa: F401

pytestmark = pytest.mark.django_db

State = BankTransaction.State


def _text(page) -> str:
    """The page with the non-breaking spaces of amounts as plain ones."""
    return page.text.replace("\u00a0", " ")


def _book(client, line, *invoices, **extra):  # noqa: F811
    data = {"factuur": [str(i.pk) for i in invoices], "terug": PAGE, **extra}
    return client.post(reverse("bank:book", args=[line.pk]), data, follow=True)


def test_booked_by_huismus_shows_every_invoice(client):  # noqa: F811
    a, b = _invoice(121000), _invoice(60500)
    page = _upload(client, _camt(("1815.00", "Klant BV", f"Facturen {a.number} en {b.number}")))
    text = page.text
    assert "Facturen" in text
    assert f'href="{reverse("documents:edit", args=[a.pk])}">{a.number}</a>' in text
    assert f'href="{reverse("documents:edit", args=[b.pk])}">{b.number}</a>' in text


def test_undone_it_comes_back_as_a_proposal_for_both(client):  # noqa: F811
    a, b = _invoice(121000), _invoice(60500)
    _upload(client, _camt(("1815.00", "Klant BV", f"Facturen {a.number} en {b.number}")))
    line = BankTransaction.objects.get()

    page = client.post(reverse("bank:undo", args=[line.pk]), {"terug": PAGE}, follow=True)

    assert not Payment.objects.exists()
    assert (
        f"Betalingen teruggedraaid, ook op factuur {a.number} en {b.number}. "
        "De bijschrijving staat weer bij Te doen."
    ) in _text(page)
    assert f"Facturen {a.number} en {b.number} · Klant BV · samen open € 1.815,00" in _text(page)
    # Bevestigen books both again.
    page = _book(client, line, a, b)
    assert Payment.objects.count() == 2
    assert "Geboekt op 2 facturen." in _text(page)


def test_ticking_several_books_each_and_says_what_stays_open(client):  # noqa: F811
    a, b, c = _invoice(121000), _invoice(60500), _invoice(30000)
    _upload(client, _camt(("1500.00", "Klant BV", "drie facturen")))
    line = BankTransaction.objects.get()

    page = _book(client, line, a, b, c)

    assert {p.document_id: p.amount_cents for p in Payment.objects.all()} == {
        a.pk: 121000,
        b.pk: 29000,
    }
    assert "Geboekt op 2 facturen." in _text(page)
    assert (
        f"€ 615,00 minder dan er samen open staat. De rest blijft open op factuur {b.number}."
        in _text(page)
    )
    assert f"Het bedrag was op voor factuur {c.number}; die blijft open." in _text(page)


def test_more_than_is_open_together_is_said(client):  # noqa: F811
    a, b = _invoice(121000), _invoice(60500)
    _upload(client, _camt(("2000.00", "Klant BV", "twee")))
    page = _book(client, BankTransaction.objects.get(), a, b)
    assert "€ 185,00 meer dan er samen open staat." in _text(page)
    assert Payment.objects.get(document=b).amount_cents == 79000


def test_one_tick_is_an_ordinary_payment_and_none_asks_for_one(client):  # noqa: F811
    a = _invoice(121000)
    _upload(client, _camt(("500.00", "Klant BV", "deel")))
    line = BankTransaction.objects.get()
    page = client.post(reverse("bank:book", args=[line.pk]), {"terug": PAGE}, follow=True)
    assert "Kies een factuur." in _text(page)
    _book(client, line, a)
    line.refresh_from_db()
    assert line.payment.document == a


def test_the_tick_list_has_the_named_invoices_ticked_first(client):  # noqa: F811
    a, b = _invoice(1000), _invoice(2000)
    other = _invoice(5000, company="Ander BV")
    page = _upload(client, _camt(("25.00", "Klant BV", f"{a.number} en {b.number}")))
    text = page.text
    assert "Meer facturen tegelijk" in text
    assert "Boeken op deze facturen" in text
    ticked_a = f'name="factuur" value="{a.pk}" checked'
    ticked_b = f'name="factuur" value="{b.pk}" checked'
    assert ticked_a in text and ticked_b in text
    assert f'name="factuur" value="{other.pk}" checked' not in text
    assert text.index(ticked_a) < text.index(f'name="factuur" value="{other.pk}"')


def test_the_invoice_page_says_which_other_invoice_the_transfer_paid(client):  # noqa: F811
    a, b = _invoice(121000), _invoice(60500)
    _upload(client, _camt(("1815.00", "Klant BV", f"Facturen {a.number} en {b.number}")))
    text = client.get(reverse("documents:edit", args=[a.pk])).text
    together = text[text.index("samen met factuur") :]
    assert together.index(f'href="{reverse("documents:edit", args=[b.pk])}"') < together.index(
        "</span>"
    )
    assert f"{b.number}</a>" in together
    assert "Terugdraaien" in text

    line = BankTransaction.objects.get()
    page = client.post(
        reverse("bank:undo", args=[line.pk]),
        {"terug": reverse("documents:edit", args=[a.pk]), "vanaf_factuur": a.pk},
        follow=True,
    )
    assert f"Betalingen teruggedraaid, ook op factuur {b.number}." in _text(page)
    assert Document.objects.get(pk=a.pk).payment_state == "unpaid"


def test_confirm_of_a_proposal_for_several_books_them(client):  # noqa: F811
    a, b = _invoice(121000), _invoice(60500)
    _upload(client, _camt(("1815.00", "Klant BV", f"Facturen {a.number} en {b.number}")))
    line = BankTransaction.objects.get()
    client.post(reverse("bank:undo", args=[line.pk]), {"terug": PAGE})
    page = client.post(reverse("bank:confirm", args=[line.pk]), {"terug": PAGE}, follow=True)
    assert "Geboekt op 2 facturen." in _text(page)


def test_a_value_that_is_no_invoice_books_nothing(client):  # noqa: F811
    a = _invoice(121000)
    _upload(client, _camt(("500.00", "Klant BV", "deel")))
    line = BankTransaction.objects.get()
    page = client.post(
        reverse("bank:book", args=[line.pk]), {"factuur": [a.pk, "x"], "terug": PAGE}, follow=True
    )
    assert "Kies een factuur." in page.text
    assert not Payment.objects.exists()
