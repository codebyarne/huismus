# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bank → Privé (#160, part 1): a waiting or skipped line is private
money, as a plain POST, shown under Geboekt and undone from there."""

import pytest

from huismus.bank.models import BankTransaction
from huismus.documents.models import Payment

from .test_reading import _camt, _invoice, _read
from .test_views import PAGE, _settings, client  # noqa: F401

pytestmark = pytest.mark.django_db

State = BankTransaction.State


def _debit_camt():
    """One line going out that fits nothing."""
    return _camt(("5.00", "Iemand", "iets")).replace(b"CRDT", b"DBIT")


def _private_button(pk):
    return f'action="/bank/{pk}/prive/"'


def test_every_waiting_line_has_a_private_button(client):  # noqa: F811
    invoice = _invoice(121000)
    _read(_camt(("1000.00", "Klant BV", f"Factuur {invoice.number}"), ("3.00", "Iemand", "x")))
    _read(_debit_camt(), name="af.xml")
    page = client.get(PAGE).content.decode()

    for line in BankTransaction.objects.all():
        assert _private_button(line.pk) in page
    assert "Hoort een regel toch bij je administratie, of is het privé? Klik op Verwerken." in page
    assert "spaarrekening" not in page


def test_money_out_becomes_a_private_withdrawal_under_booked(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()

    page = client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE}, follow=True)

    line.refresh_from_db()
    assert line.state == State.PRIVATE
    html = page.content.decode()
    assert "Afschrijving geboekt als privé-opname." in html
    assert "Privé-opname" in html.split('id="geboekt"')[1]
    assert f'action="/bank/{line.pk}/terugdraaien/"' in html


def test_money_in_becomes_a_private_deposit(client):  # noqa: F811
    _read(_camt(("5.00", "Iemand", "iets")))
    line = BankTransaction.objects.get()

    page = client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE}, follow=True)

    assert "Bijschrijving geboekt als privéstorting." in page.content.decode()
    assert "Privéstorting" in page.content.decode().split('id="geboekt"')[1]
    assert not Payment.objects.exists()


def test_undo_makes_it_wait_again(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()
    client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE})

    page = client.post(f"/bank/{line.pk}/terugdraaien/", {"terug": PAGE}, follow=True)

    line.refresh_from_db()
    assert line.state == State.OPEN
    assert "Teruggedraaid. De betaling wacht weer op je." in page.content.decode()


def test_a_skipped_line_can_be_private_from_skipped(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()
    client.post(f"/bank/{line.pk}/overslaan/", {"terug": PAGE})
    assert _private_button(line.pk) in client.get("/bank/overgeslagen/").content.decode()

    client.post(f"/bank/{line.pk}/prive/", {"terug": "/bank/overgeslagen/"})

    line.refresh_from_db()
    assert line.state == State.PRIVATE


def test_a_booked_line_stays_booked(client):  # noqa: F811
    invoice = _invoice(121000)
    _read(_camt(("1210.00", "Klant BV", f"Factuur {invoice.number}")))
    line = BankTransaction.objects.get()

    client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE})

    line.refresh_from_db()
    assert line.state == State.BOOKED


def test_a_private_line_counts_as_part_of_your_records(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()
    client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE})

    assert "1 hoort bij je administratie" in client.get(PAGE).content.decode()


def test_in_english(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()
    client.cookies["django_language"] = "en"
    page = client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE}, follow=True)
    html = page.content.decode()
    assert "Payment booked as a private withdrawal." in html
    assert "Private withdrawal" in html


def test_private_twice_says_it_was_done_already(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()
    client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE})

    page = client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE}, follow=True)

    assert "Deze regel was al verwerkt." in page.content.decode()


def test_after_private_you_see_the_statement_of_the_line(client):  # noqa: F811
    """A line under Niet herkend can be on an older statement; Geboekt shows
    one statement. Afterwards the page shows the line's own statement, so
    the line doesn't seem to vanish (verify-e2e, 2026-12-01)."""
    _read(_debit_camt())
    old = BankTransaction.objects.get()
    _read(_camt(("7.00", "Iemand anders", "nieuw")), name="later.xml")

    response = client.post(f"/bank/{old.pk}/prive/", {"terug": PAGE + "?kant=af"})

    assert response.status_code == 302
    assert f"afschrift={old.statement_id}" in response.url
    assert "kant=af" in response.url
    page = client.get(response.url).content.decode()
    assert "Privé-opname" in page.split('id="geboekt"')[1]


def test_on_the_latest_statement_you_stay_where_you_were(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()

    response = client.post(f"/bank/{line.pk}/prive/", {"terug": PAGE})

    assert response.url == PAGE
