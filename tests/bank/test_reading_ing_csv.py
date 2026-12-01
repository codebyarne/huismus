# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading the CSV of a private ING account into Huismus (#254): the same
as CAMT.053 and MT940 (#77), and a payment read in two formats is never
booked twice (product-owner agent 2026-12-01)."""

import pytest

from huismus.bank import reading
from huismus.bank.models import BankBalance, BankStatement, BankTransaction
from huismus.documents.models import Payment

from .test_reading import _camt, _invoice, _settings  # noqa: F401

pytestmark = pytest.mark.django_db

State = BankTransaction.State
ACCOUNT = "NL91ABNA0417164300"
HEADER = (
    '"Datum";"Naam / Omschrijving";"Rekening";"Tegenrekening";"Code";"Af Bij";'
    '"Bedrag (EUR)";"Mutatiesoort";"Mededelingen";"Saldo na mutatie";"Tag"'
)


def _row(amount, name, text, iban="", direction="Bij", day="20261114", balance=""):
    return (
        f'"{day}";"{name}";"{ACCOUNT}";"{iban}";"GT";"{direction}";"{amount}";'
        f'"Online bankieren";"Naam: {name} Omschrijving: {text} IBAN: {iban}";"{balance}";""'
    )


def _ing(*rows, header=HEADER):
    return ("\r\n".join([header, *rows]) + "\r\n").encode()


def _read(data, name="NL91ABNA0417164300_01-11-2026_30-11-2026.csv"):
    return reading.read_statement(name, data)


def test_a_csv_line_books_like_a_camt_one():
    invoice = _invoice(121000)
    result = _read(_ing(_row("1210,00", "Klant BV", f"Factuur {invoice.number}")))
    (line,) = result.booked
    assert line.state == State.BOOKED
    assert line.payment.document == invoice
    assert line.payment.amount_cents == 121000
    assert BankStatement.objects.get().format == "ing_csv"
    assert result.accounts == {ACCOUNT}


def test_money_going_out_is_read_too():
    result = _read(_ing(_row("45,99", "Telefoonwinkel", "abonnement", direction="Af")))
    (line,) = result.open
    assert line.amount_cents == -4599
    assert result.summary()["outgoing"] == 1


def test_the_same_csv_again_changes_nothing():
    invoice = _invoice(121000)
    data = _ing(_row("1210,00", "Klant BV", f"Factuur {invoice.number}"), _row("5,00", "A", "x"))
    _read(data)
    result = _read(data)
    assert (result.new, result.seen_before) == (0, 2)
    assert Payment.objects.count() == 1


def test_the_balance_of_a_csv_is_kept():
    _read(
        _ing(
            _row("10,00", "A", "x", day="20261114", balance="110,00"),
            _row("5,00", "B", "y", direction="Af", day="20261113", balance="100,00"),
        )
    )
    balance = BankBalance.objects.get()
    assert (balance.opening_cents, balance.closing_cents) == (10500, 11000)


def test_an_unknown_column_is_passed_on():
    result = _read(_ing(_row("5,00", "A", "x") + ';"x"', header=HEADER + ';"Categorie"'))
    assert result.unknown_columns == ["Categorie"]
    assert result.new == 1


def test_a_payment_read_as_camt_and_as_csv_is_booked_once():
    invoice = _invoice(121000)
    iban = "NL02TEST0123456788"
    _read(_camt(("1210.00", "Klant BV", f"Factuur {invoice.number}", iban), account=ACCOUNT))
    # The same payment from the CSV: other text, so another fingerprint.
    result = _read(_ing(_row("1210,00", "KLANT BV", f"Factuur {invoice.number} bedankt", iban)))
    assert result.new == 0
    assert result.seen_before == 1
    assert Payment.objects.count() == 1
    assert BankTransaction.objects.count() == 1


def test_csv_first_then_camt_also_books_once():
    invoice = _invoice(121000)
    iban = "NL02TEST0123456788"
    _read(_ing(_row("1210,00", "KLANT BV", f"Factuur {invoice.number}", iban)))
    result = _read(
        _camt(("1210.00", "Klant BV", f"Factuur {invoice.number}", iban), account=ACCOUNT)
    )
    assert result.new == 0
    assert Payment.objects.count() == 1


def test_two_equal_payments_count_against_two_in_the_other_format():
    iban = "NL02TEST0123456788"
    _read(_camt(("10.00", "A", "huur", iban), account=ACCOUNT))
    # Two in the CSV, one already in the CAMT: the second is new.
    result = _read(_ing(_row("10,00", "A", "huur", iban), _row("10,00", "A", "huur", iban)))
    assert (result.new, result.seen_before) == (1, 1)
    assert BankTransaction.objects.count() == 2


def test_in_one_format_equal_lines_with_another_text_are_two_payments():
    iban = "NL02TEST0123456788"
    _read(_ing(_row("10,00", "A", "huur november", iban)))
    result = _read(_ing(_row("10,00", "A", "huur december", iban)))
    assert result.new == 1


def test_lines_without_an_iban_count_the_same_way():
    # A cash deposit: no IBAN in either format, compared as empty to empty.
    _read(_camt(("50.00", "Storting", "contant"), account=ACCOUNT))
    result = _read(_ing(_row("50,00", "Storting", "STORTING"), _row("50,00", "Storting", "x")))
    assert (result.new, result.seen_before) == (1, 1)
