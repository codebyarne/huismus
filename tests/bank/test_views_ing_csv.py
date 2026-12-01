# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The CSV of a private ING account on the Bank page (#254): read like any
statement, with a clear message for a column too many or too few, or a
line Huismus can't read (product-owner agent 2026-12-01)."""

import pytest
from django.contrib.auth import get_user_model

from huismus.bank.models import BankStatement

from .test_reading import _camt, _invoice, _settings  # noqa: F401
from .test_reading_ing_csv import ACCOUNT, HEADER, _ing, _row
from .test_views import _upload

pytestmark = pytest.mark.django_db


@pytest.fixture
def client(client, _settings):  # noqa: F811
    user = get_user_model().objects.create_user("demo", password="pw-123456789")
    client.force_login(user)
    return client


NAME = "NL91ABNA0417164300_01-11-2026_30-11-2026.csv"


def test_a_csv_reads_and_shows_the_summary(client):
    invoice = _invoice(121000)
    page = _upload(client, _ing(_row("1210,00", "Klant BV", f"Factuur {invoice.number}")), NAME)
    assert BankStatement.objects.get().format == "ing_csv"
    assert "1 betaling gelezen" in page.text
    assert "kent de kolom" not in page.text


def test_an_unknown_column_is_named(client):
    data = _ing(_row("5,00", "A", "x") + ';"werk"', header=HEADER + ';"Categorie"')
    page = _upload(client, data, NAME)
    assert BankStatement.objects.count() == 1
    assert "Huismus kent de kolom &quot;Categorie&quot; niet en las hem niet." in page.text


def test_a_missing_column_reads_nothing_and_says_which(client):
    header = HEADER.replace('"Mededelingen";', "")
    row = _row("5,00", "A", "x").replace('"Naam: A Omschrijving: x IBAN: ";', "")
    page = _upload(client, _ing(row, header=header), NAME)
    assert not BankStatement.objects.exists()
    assert "In dit CSV-bestand van ING mist de kolom &quot;Mededelingen&quot;." in page.text


def test_a_line_from_excel_reads_nothing_and_names_the_line(client):
    page = _upload(client, _ing(_row("5,00", "A", "x"), _row("5.00", "B", "y")), NAME)
    assert not BankStatement.objects.exists()
    assert "Regel 3 van dit CSV-bestand kan Huismus niet lezen" in page.text


def test_another_banks_csv_is_not_a_statement(client):
    rabobank = b'"IBAN/BBAN","Munt","Datum","Bedrag"\r\n"NL91","EUR","2026-11-14","+1,00"\r\n'
    page = _upload(client, rabobank, "rabo.csv")
    assert "of bij ING als CSV." in page.text


def test_the_drop_zone_takes_a_csv(client):
    page = client.get("/bank/")
    assert ".csv" in page.text
    assert "CAMT.053, MT940 of de CSV van ING" in page.text
    assert "Die leest Huismus niet" not in page.text


def test_a_csv_with_only_payments_read_as_camt_says_nothing_new(client):
    iban = "NL02TEST0123456788"
    _upload(client, _camt(("12.00", "A", "een", iban), account=ACCOUNT))
    page = _upload(client, _ing(_row("12,00", "A", "EEN!", iban)), NAME)
    assert "Niets nieuws: alle betalingen in dit bestand waren al ingelezen." in page.text
    assert BankStatement.objects.count() == 1
