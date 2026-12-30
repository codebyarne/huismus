# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rapporten › Balans: the page, the opening balance, the CSV and the
annual accounts as PDF (issue #110, design ronde-110-balans)."""

import io
from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from lxml import etree
from pypdf import PdfReader

from huismus.business.models import OpeningBalance, Settings
from huismus.export import xaf

from ..export.test_bundle import _business, _invoice  # noqa: F401
from ..ledger.test_bank import IBAN, _balance, _line, _statement

pytestmark = pytest.mark.django_db

PAGE = "/rapporten/balans/"
FORM = "/rapporten/balans/beginbalans/"
FIRST = date(2026, 1, 1)


@pytest.fixture
def logged_in(client):
    get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.login(username="freelancer", password="s3cret-pass")
    return client


def _html(response):
    return response.content.decode().replace("\xa0", " ")


def _post(client, day="2026-01-01", shown="2026-01-01", **values):
    data = {"voor": shown, "starts_on": day, **values}
    return client.post(FORM + "?jaar=2026", data, follow=True)


@pytest.mark.parametrize("path", [PAGE, PAGE + "csv/", FORM, "/rapporten/jaarrekening/pdf/"])
def test_it_needs_a_login(client, path):
    assert client.get(path).status_code == 302


def test_the_first_time_it_asks_for_the_opening_balance(logged_in):
    page = _html(logged_in.get(PAGE + "?jaar=2026"))
    assert "Begin met je beginbalans" in page
    assert "Jaarrekening (pdf)" not in page


def test_the_form_starts_from_what_huismus_knows(logged_in):
    _invoice(issue_date="2025-11-02", lines=((1, 10000, 2100),))
    _balance(FIRST, 50000, date(2026, 1, 31), 50000)

    page = _html(logged_in.get(FORM + "?jaar=2026"))

    assert 'value="2026-01-01"' in page
    assert 'value="500,00"' in page and "Uit je afschrift." in page
    assert 'value="21,00"' in page and "4e kwartaal van 2025" in page
    assert "€ 121,00" in page  # still open
    assert "€ 600,00" in page  # 500 + 121 - 21


def test_saving_shows_the_balance_sheet(logged_in):
    _balance(FIRST, 50000, date(2026, 1, 31), 50000)

    response = _post(logged_in, **{f"bank_{IBAN}": "500,00", "vat_to_pay_cents": "20,00"})

    assert response.redirect_chain[0][0] == PAGE + "?jaar=2026"
    page = _html(response)
    assert "Beginbalans opgeslagen." in page
    assert "Totaal activa" in page and "€ 480,00" in page
    opening = OpeningBalance.objects.get()
    assert (opening.banks, opening.vat_to_pay_cents) == ({IBAN: 50000}, 2000)


def test_another_day_shows_its_amounts_before_saving(logged_in):
    response = _post(logged_in, day="2026-04-01", bank_cents="5,00", vat_to_pay_cents="0")
    assert "Je koos een andere dag." in _html(response)
    assert not OpeningBalance.objects.exists()


def test_counting_along_saves_nothing(logged_in):
    response = _post(logged_in, bank_cents="75,00", vat_to_pay_cents="5,00", reken="1")
    assert "€ 70,00" in _html(response)
    assert not OpeningBalance.objects.exists()


def test_an_amount_that_is_no_amount_is_refused(logged_in):
    page = _html(_post(logged_in, bank_cents="veel", vat_to_pay_cents="0"))
    assert "Vul een bedrag in" in page
    assert not OpeningBalance.objects.exists()


@pytest.mark.parametrize("day", ["", "0001-01-01", "onzin"])
def test_a_day_that_is_no_day_is_refused(logged_in, day):
    response = _post(logged_in, day=day, bank_cents="1", vat_to_pay_cents="0")
    assert response.status_code == 200
    assert 'class="error"' in _html(response)
    assert not OpeningBalance.objects.exists()


def test_changing_it_keeps_one(logged_in):
    _post(logged_in, bank_cents="1", vat_to_pay_cents="0")
    _post(logged_in, bank_cents="-2", vat_to_pay_cents="-3")
    opening = OpeningBalance.objects.get()
    assert (opening.bank_cents, opening.vat_to_pay_cents) == (-200, -300)


def test_a_year_before_it_has_none(logged_in):
    OpeningBalance(starts_on=FIRST).save()
    page = _html(logged_in.get(PAGE + "?jaar=2025"))
    assert "Geen balans voor 2025" in page
    for path in (PAGE + "csv/", "/rapporten/jaarrekening/pdf/"):
        assert logged_in.get(path + "?jaar=2025").status_code == 302


def test_without_vat_there_is_no_vat_field(logged_in):
    settings = Settings.load()
    settings.kor_enabled = True
    settings.save()
    assert "Btw die je nog moest betalen" not in _html(logged_in.get(FORM))


def test_the_csv_has_the_rgs_codes(logged_in):
    _invoice(issue_date="2026-02-02", lines=((1, 10000, 2100),))
    OpeningBalance(starts_on=FIRST, bank_cents=1000).save()
    text = logged_in.get(PAGE + "csv/?jaar=2026").content.decode("utf-8-sig")
    assert "BVorDebHad" in text and "BEivOreRvh" in text and "BSchBepBtw" in text
    assert "131,00" in text


def test_the_annual_accounts_are_two_pages(logged_in):
    _invoice(issue_date="2026-02-02", lines=((1, 10000, 2100),))
    OpeningBalance(starts_on=FIRST, bank_cents=1000).save()
    response = logged_in.get("/rapporten/jaarrekening/pdf/?jaar=2026")
    assert 'filename="jaarrekening-2026.pdf"' in response["Content-Disposition"]
    pages = [p.extract_text() for p in PdfReader(io.BytesIO(response.content)).pages]
    assert len(pages) == 2
    assert "Jaarrekening 2026" in pages[0] and "131,00" in pages[0]
    assert "Winst-en-verliesrekening 2026" in pages[1] and "100,00" in pages[1]


def test_the_auditfile_opens_with_the_balance_sheet():
    """From the opening balance on, the auditfile opens the year with the
    whole balance sheet, and doesn't book it in the year as well."""
    _invoice(issue_date="2025-11-02", lines=((1, 10000, 2100),))
    OpeningBalance(starts_on=FIRST, bank_cents=1000, vat_to_pay_cents=2100).save()
    root = etree.fromstring(xaf.auditfile(2026))
    ns = {"x": xaf.NAMESPACE}
    lines = {
        line.findtext("x:accID", namespaces=ns): line.findtext("x:amnt", namespaces=ns)
        for line in root.iterfind(".//x:openingBalance/x:obLine", ns)
    }
    assert lines == {"0500": "110.00", "1100": "121.00", "1200": "10.00", "1580": "21.00"}
    assert root.findall(".//x:transaction", ns) == []


def test_a_side_of_the_balance_sheet_is_never_cut_in_two(logged_in):
    # With more accounts it no longer fits on one page (verify-e2e, 2026-12-30:
    # "Totaal passiva" under a heading without its rows).
    _invoice(issue_date="2026-11-02", lines=((1, 10000, 2100),))
    statement = _statement()
    for number in range(12):
        iban = f"NL{number:02d}TEST{number:010d}"
        _balance(FIRST, 50000, date(2026, 1, 31), 50000, iban=iban)
    _line(statement, date(2026, 5, 1), -700)
    OpeningBalance(starts_on=FIRST, vat_to_pay_cents=2100).save()

    pdf = logged_in.get("/rapporten/jaarrekening/pdf/?jaar=2026").content
    pages = [page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages]

    assert len(pages) == 3
    whole = [page for page in pages if "Ondernemingsvermogen" in page]
    assert len(whole) == 1
    assert "Btw te betalen" in whole[0]
    assert "Totaal passiva" in whole[0]


def test_the_bank_filled_in_before_a_statement_comes_back(logged_in):
    OpeningBalance(starts_on=FIRST, bank_cents=834250).save()
    _balance(date(2026, 3, 1), 900000, date(2026, 3, 31), 900000)
    assert 'value="8.342,50"' in _html(logged_in.get(FORM))


def test_a_day_to_come_is_refused(logged_in):
    tomorrow = timezone.localdate() + timedelta(days=1)
    page = _html(_post(logged_in, day=tomorrow.isoformat(), bank_cents="10,00"))
    assert "Kies een dag die al geweest is" in page
    assert not OpeningBalance.objects.exists()
