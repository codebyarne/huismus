# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bank with a private account (#160, part 3, #435; design
docs/design/ronde-160-prive-deel-3/): the tile's link, the page Rekening,
and what Bank shows of such an account."""

from html.parser import HTMLParser

import pytest

from huismus.bank.models import BankTransaction, PrivateAccount

from .test_reading import _camt, _invoice, _read
from .test_views import PAGE, _settings, client  # noqa: F401

pytestmark = pytest.mark.django_db

BUSINESS = "NL91ABNA0417164300"
PRIVATE = "NL44TEST0009876543"
State = BankTransaction.State


def _ticked(page: str) -> bool:
    """Whether the browser shows the box "Privérekening" ticked."""

    class Box(HTMLParser):
        ticked = None

        def handle_starttag(self, tag, attrs):
            attributes = dict(attrs)
            if tag == "input" and attributes.get("name") == "privaat":
                Box.ticked = "checked" in attributes

    Box().feed(page)
    assert Box.ticked is not None
    return Box.ticked


def _with_balance(data: bytes) -> bytes:
    return data.replace(
        b"<Stmt><Acct>",
        b'<Stmt><Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">100.00</Amt>'
        b"<CdtDbtInd>CRDT</CdtDbtInd><Dt><Dt>2026-11-30</Dt></Dt></Bal><Acct>",
    )


def _private_statement(invoice):
    """A private account: one payment of an invoice, two private lines."""
    return _camt(
        ("1210.00", "Klant BV", f"Factuur {invoice.number}"),
        ("50.00", "Oma", "verjaardag"),
        ("20.00", "Vriend", "pizza"),
        account=PRIVATE,
    )


def test_every_tile_links_to_private_account(client):  # noqa: F811
    from datetime import date

    from huismus.bank.models import BankBalance

    for iban in (BUSINESS, PRIVATE):
        BankBalance.objects.create(
            account_iban=iban,
            opening_on=date(2026, 11, 1),
            opening_cents=0,
            closing_on=date(2026, 11, 30),
            closing_cents=100,
        )
    page = client.get(PAGE).content.decode()
    assert page.count("data-privaat-link") == 2
    assert f"/bank/rekening/{PRIVATE}/" in page and f"/bank/rekening/{BUSINESS}/" in page


def test_making_an_account_private_and_back(client):  # noqa: F811
    _read(_camt(("5.00", "Iemand", "iets"), account=PRIVATE))
    url = f"/bank/rekening/{PRIVATE}/"
    page = client.get(url).content.decode()
    assert "Is dit je eigen rekening, en niet die van je zaak?" in page
    assert "Privérekening, niet van mijn zaak" in page
    assert not _ticked(page)

    response = client.post(url, {"privaat": "on"}, follow=True)
    assert PrivateAccount.objects.filter(iban=PRIVATE).exists()
    assert "NL44 TEST 0009 8765 43 is nu je privérekening, geen rekening van je zaak." in (
        response.content.decode()
    )
    assert "is je privérekening, geen rekening van je zaak." in (response.content.decode())
    assert _ticked(client.get(url).content.decode())

    response = client.post(url, {}, follow=True)
    assert not PrivateAccount.objects.exists()
    assert "is weer een rekening van je zaak. Alle regels staan weer op Bank." in (
        response.content.decode()
    )


def test_the_account_on_the_invoices_can_be_private_and_says_what_that_means(client):  # noqa: F811
    """The owner, 2026-12-01: no rule forbids it; the page says what it means."""
    _read(_camt(("5.00", "Iemand", "iets"), account=BUSINESS))
    _read(_camt(("6.00", "Iemand", "iets"), account=PRIVATE), name="prive.xml")
    url = f"/bank/rekening/{BUSINESS}/"
    note = "Deze rekening staat op je facturen."
    assert note in client.get(url).content.decode()
    assert note not in client.get(f"/bank/rekening/{PRIVATE}/").content.decode()

    client.post(url, {"privaat": "on"})

    assert PrivateAccount.objects.filter(iban=BUSINESS).exists()


def test_an_unknown_account_is_not_found(client):  # noqa: F811
    assert client.get("/bank/rekening/NL00NOPE0000000000/").status_code == 404


def test_bank_shows_only_what_fits_from_a_private_account(client):  # noqa: F811
    invoice = _invoice(121000)
    PrivateAccount.objects.create(iban=PRIVATE)
    statement = _read(_private_statement(invoice)).statement

    page = client.get(f"{PAGE}?afschrift={statement.pk}").content.decode()

    assert "Oma" not in page and "Vriend" not in page
    assert "Klant BV" in page  # booked by Huismus: under Geboekt
    assert "De andere 2 regels van je privérekening laat Huismus buiten je boekhouding." in page
    # The tiles count what Bank shows: the one booked line.
    assert "1 betaling" in page.split('id="rapport"')[1][:600]


def test_a_line_to_choose_for_from_a_private_account_has_no_private_button(client):  # noqa: F811
    invoice = _invoice(121000)
    PrivateAccount.objects.create(iban=PRIVATE)
    _read(_camt(("1000.00", "Klant BV", f"Factuur {invoice.number}"), account=PRIVATE))
    line = BankTransaction.objects.get()
    assert line.state == State.PROPOSED

    page = client.get(PAGE).content.decode()

    assert f'id="regel-{line.pk}"' in page
    assert f'action="/bank/{line.pk}/prive/"' not in page


def test_skipped_lines_of_a_private_account_are_not_listed(client):  # noqa: F811
    _read(_camt(("5.00", "Iemand", "iets"), account=PRIVATE))
    line = BankTransaction.objects.get()
    client.post(f"/bank/{line.pk}/overslaan/", {"terug": PAGE})
    PrivateAccount.objects.create(iban=PRIVATE)
    assert "Iemand" not in client.get("/bank/overgeslagen/").content.decode()
    assert "Overgeslagen (1)" not in client.get(PAGE).content.decode()


def test_switching_back_shows_every_line_again(client):  # noqa: F811
    invoice = _invoice(121000)
    account = PrivateAccount.objects.create(iban=PRIVATE)
    statement = _read(_private_statement(invoice)).statement
    account.delete()
    page = client.get(f"{PAGE}?afschrift={statement.pk}").content.decode()
    assert "Oma" in page and "Vriend" in page


def test_in_english(client):  # noqa: F811
    _read(_camt(("5.00", "Iemand", "iets"), account=PRIVATE))
    client.cookies["django_language"] = "en"
    page = client.get(f"/bank/rekening/{PRIVATE}/").content.decode()
    assert "Is this your own account, not your business's?" in page.replace("&#x27;", "'")
    assert "Private account, not my business's" in page.replace("&#x27;", "'")


def test_undo_from_a_private_account_puts_the_line_under_te_doen(client):  # noqa: F811
    invoice = _invoice(121000)
    PrivateAccount.objects.create(iban=PRIVATE)
    _read(_camt(("1210.00", "Klant BV", f"Factuur {invoice.number}"), account=PRIVATE))
    line = BankTransaction.objects.get()
    assert line.state == State.BOOKED

    page = client.post(f"/bank/{line.pk}/terugdraaien/", {"terug": PAGE}, follow=True)

    html = page.content.decode()
    assert "Betaling teruggedraaid. Hij staat weer bij Te doen." in html
    assert f'id="regel-{line.pk}"' in html.split('id="te-doen"')[1].split('id="geboekt"')[0]


def test_the_to_do_count_leaves_hidden_lines_out(client):  # noqa: F811
    from huismus.bank.to_do import to_do_count

    _read(_camt(("50.00", "Oma", "verjaardag"), account=PRIVATE))
    PrivateAccount.objects.create(iban=PRIVATE)
    assert to_do_count() == 0
    assert "Oma" not in client.get("/").content.decode()


def test_the_tiles_count_in_and_out_of_what_is_shown(client):  # noqa: F811
    """Eis 5 of the design approval: the tiles count what Bank shows; the
    hidden line (Oma, € 50) is only in the summary sentence."""
    invoice = _invoice(121000)
    PrivateAccount.objects.create(iban=PRIVATE)
    statement = _read(
        _camt(
            ("1210.00", "Klant BV", f"Factuur {invoice.number}"),
            ("50.00", "Oma", "verjaardag"),
            account=PRIVATE,
        )
    ).statement

    page = client.get(f"{PAGE}?afschrift={statement.pk}").content.decode()
    rapport = page.split('id="rapport"')[1][:2000]

    assert "1 betaling" in rapport  # Ingelezen
    assert "1.210,00" in rapport and "1.260,00" not in rapport  # Bij
    assert "De andere regel van je privérekening laat Huismus buiten je boekhouding." in page


def test_an_expense_paid_privately_is_not_proposed_for_a_private_account(client):  # noqa: F811
    from datetime import date

    from huismus.expenses.models import Expense

    Expense.objects.create(
        date=date(2026, 11, 14), supplier="Winkel", amount_cents=1234, paid_privately=True
    )
    PrivateAccount.objects.create(iban=PRIVATE)
    _read(_camt(("12.34", "Winkel", "boodschappen"), account=PRIVATE).replace(b"CRDT", b"DBIT"))
    assert "Winkel" not in client.get(PAGE).content.decode()


def test_a_proposal_from_a_private_account_has_no_private_button(client):  # noqa: F811
    invoice = _invoice(121000)
    PrivateAccount.objects.create(iban=PRIVATE)
    _read(_camt(("1000.00", "Klant BV", f"Factuur {invoice.number}"), account=PRIVATE))
    line = BankTransaction.objects.get()
    assert line.state == State.PROPOSED
    page = client.get(PAGE).content.decode()
    assert "Bevestigen" in page and f'action="/bank/{line.pk}/prive/"' not in page


def test_an_expense_from_a_private_account_shows_paid_privately(client):  # noqa: F811
    from datetime import date

    from huismus.bank import reading
    from huismus.expenses.models import Expense

    expense = Expense.objects.create(date=date.today(), supplier="Boekhandel", amount_cents=3995)
    _read(_camt(("39.95", "Boekhandel", "boek"), account=PRIVATE).replace(b"CRDT", b"DBIT"))
    reading.link_expense(BankTransaction.objects.get(), expense)
    PrivateAccount.objects.create(iban=PRIVATE)

    page = client.get(f"/uitgaven/?jaar={date.today().year}").content.decode()

    assert '<span class="pill no-dot">Privé betaald</span>' in page


def test_saving_without_a_change_says_nothing(client):  # noqa: F811
    _read(_camt(("5.00", "Iemand", "iets"), account=PRIVATE))
    page = client.post(f"/bank/rekening/{PRIVATE}/", {}, follow=True).content.decode()
    assert "is weer een rekening van je zaak" not in page
