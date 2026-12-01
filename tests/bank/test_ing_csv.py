# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading the CSV of a private ING account (#254), as ING describes it in
"Kommagescheiden CSV Formaatbeschrijving" (January 2026,
docs/bankafschriften.md). The fixture follows that description, with
made-up accounts and names."""

from datetime import date
from pathlib import Path

import pytest

from huismus.bank import ing_csv
from huismus.bank.lines import StatementReadError

FIXTURES = Path(__file__).parents[1] / "fixtures" / "bank"
HEADER = (
    '"Datum";"Naam / Omschrijving";"Rekening";"Tegenrekening";"Code";"Af Bij";'
    '"Bedrag (EUR)";"Mutatiesoort";"Mededelingen";"Saldo na mutatie";"Tag"'
)
ROW = (
    '"20261114";"Studio Noord";"NL91TEST0001234567";"NL02TEST0123456788";"GT";"Bij";'
    '"1210,00";"Online bankieren";"Naam: Studio Noord Omschrijving: Factuur 2026-016";'
    '"1210,00";""'
)


def _fixture():
    data = (FIXTURES / "ing-particulier.csv").read_bytes()
    assert ing_csv.is_ing_csv(data)
    return ing_csv.read(data)


def _csv(*lines):
    return ("\r\n".join(lines) + "\r\n").encode()


def test_the_lines_of_the_fixture():
    statement = _fixture()
    assert statement.format == "ing_csv"
    # The USD account has nothing Huismus reads: not named.
    assert statement.accounts == {"NL91TEST0001234567"}
    first, debit, kenmerk, card, costs = statement.lines
    assert first.booked_on == date(2026, 11, 14)
    assert first.amount_cents == 121000
    assert first.account_iban == "NL91TEST0001234567"
    assert first.counterparty_name == "Bakkerij De Korst B.V."
    assert first.counterparty_iban == "NL02TEST0123456788"
    # The text after "Omschrijving:", without the labels around it.
    assert first.description == "Factuur 2026-015 dank je wel"
    assert first.reference == ""
    # "Af": money going out, negative.
    assert debit.amount_cents == -4599
    assert debit.description == "239526469"
    assert debit.reference == "030147730937000"
    # Without "Omschrijving:", a kenmerk is still read.
    assert kenmerk.amount_cents == 5000
    assert kenmerk.description == ""
    assert kenmerk.reference == "9001123412341234"
    # A card payment has no labels: the whole text is the description.
    assert card.amount_cents == -340
    assert card.counterparty_iban == ""
    assert card.description.startswith("Pasvolgnr: 001")
    assert costs.description == "Kosten pakket november"


def test_a_reversal_and_another_currency_are_left_out():
    statement = _fixture()
    # "Reden:" is only there for a reversal (ING, Bijlage 2): five lines
    # of the six in euros, and the USD block below its own header.
    assert len(statement.lines) == 5
    assert statement.other_currency == 1


def test_the_balance_when_every_line_adds_up():
    statement = _fixture()
    (balance,) = statement.balances
    assert balance.account_iban == "NL91TEST0001234567"
    # Before the oldest line (120,04 after 2,95 went out) and after the newest.
    assert balance.opening_on == date(2026, 11, 10)
    assert balance.opening_cents == 12299
    assert balance.closing_on == date(2026, 11, 14)
    assert balance.closing_cents == 137664


def test_a_file_with_the_oldest_line_first_has_the_same_balance():
    lines = (FIXTURES / "ing-particulier.csv").read_bytes().split(b"\r\n")
    euro = lines[1:7]
    data = b"\r\n".join([lines[0], *reversed(euro)]) + b"\r\n"
    (balance,) = ing_csv.read(data).balances
    assert (balance.opening_on, balance.opening_cents) == (date(2026, 11, 10), 12299)
    assert (balance.closing_on, balance.closing_cents) == (date(2026, 11, 14), 137664)


def test_no_balance_when_the_lines_dont_add_up():
    other = ROW.replace('"1210,00";""', '"1300,00";""').replace("20261114", "20261115")
    statement = ing_csv.read(_csv(HEADER, other, ROW))
    assert len(statement.lines) == 2
    assert statement.balances == []


def test_no_balance_when_a_balance_is_missing():
    statement = ing_csv.read(_csv(HEADER, ROW.replace('"1210,00";""', '"";""')))
    assert len(statement.lines) == 1
    assert statement.balances == []


def test_a_negative_balance():
    row = ROW.replace('"Bij"', '"Af"').replace('"1210,00";""', '"-1210,00";""')
    (balance,) = ing_csv.read(_csv(HEADER, row)).balances
    assert balance.opening_cents == 0
    assert balance.closing_cents == -121000


def test_columns_are_found_by_name_not_place():
    names = [c.strip('"') for c in HEADER.split(";")]
    values = [c.strip('"') for c in ROW.split(";")]
    order = list(reversed(range(len(names))))
    header = ";".join(f'"{names[i]}"' for i in order)
    row = ";".join(f'"{values[i]}"' for i in order)
    (line,) = ing_csv.read(_csv(header, row)).lines
    assert line.amount_cents == 121000
    assert line.counterparty_name == "Studio Noord"
    assert line.description == "Factuur 2026-016"


def test_other_capitals_in_a_column_name_read():
    # ING once wrote "MutatieSoort"; names are compared in any case.
    header = HEADER.replace("Mutatiesoort", "MutatieSoort").replace("Af Bij", "af bij")
    statement = ing_csv.read(_csv(header, ROW))
    assert len(statement.lines) == 1
    assert statement.unknown_columns == []


def test_a_comma_file_is_not_read():
    # Only the semicolon has a source (product-owner agent 2026-12-01).
    data = _csv(HEADER.replace(";", ","), ROW.replace(";", ","))
    assert not ing_csv.is_ing_csv(data)


def test_an_unknown_column_is_named_and_the_rest_reads():
    header = HEADER + ';"Categorie"'
    statement = ing_csv.read(_csv(header, ROW + ';"Werk"'))
    assert len(statement.lines) == 1
    assert statement.unknown_columns == ["Categorie"]


@pytest.mark.parametrize("missing", ["Datum", "Rekening", "Af Bij", "Bedrag (EUR)", "Mededelingen"])
def test_a_missing_required_column_says_which(missing):
    names = [c.strip('"') for c in HEADER.split(";")]
    values = [c.strip('"') for c in ROW.split(";")]
    keep = [i for i, name in enumerate(names) if name != missing]
    header = ";".join(f'"{names[i]}"' for i in keep)
    row = ";".join(f'"{values[i]}"' for i in keep)
    with pytest.raises(ing_csv.MissingColumnError) as raised:
        ing_csv.read(_csv(header, row))
    assert raised.value.column == missing


def test_a_savings_account_reads_its_euros():
    header = (
        '"Datum";"Omschrijving";"Rekening";"Rekening naam";"Tegenrekening";"Af Bij";'
        '"Bedrag";"Valuta";"Mutatiesoort";"Mededelingen";"Saldo na mutatie"'
    )
    row = (
        '"20261114";"Van betaalrekening";"NL91TEST0001234567";"Oranje Spaarrekening";'
        '"NL91TEST0007654321";"Bij";"100,00";"EUR";"Overschrijving";"";"100,00"'
    )
    statement = ing_csv.read(_csv(header, row))
    (line,) = statement.lines
    assert line.amount_cents == 10000
    assert line.counterparty_name == "Van betaalrekening"
    assert statement.unknown_columns == []


def test_utf8_with_and_without_a_bom_reads():
    row = ROW.replace("Studio Noord", "Café Noord")
    for encoding in ("utf-8", "utf-8-sig"):
        data = ("\r\n".join([HEADER, row]) + "\r\n").encode(encoding)
        assert ing_csv.is_ing_csv(data)
        (line,) = ing_csv.read(data).lines
        assert line.counterparty_name == "Café Noord"


def test_another_encoding_is_refused():
    data = ("\r\n".join([HEADER, ROW.replace("Studio", "Café")]) + "\r\n").encode("cp1252")
    with pytest.raises(StatementReadError):
        ing_csv.read(data)


@pytest.mark.parametrize(
    "bad",
    [
        ROW.replace("20261114", "14-11-2026"),
        ROW.replace('"1210,00";"Online', '"1210,001";"Online'),
        ROW.replace('"1210,00";"Online', '"1.210,00";"Online'),
        ROW.replace('"1210,00";"Online', '"1210.00";"Online'),
        ROW.replace('"Bij"', '"Plus"'),
    ],
)
def test_a_value_huismus_cant_read_is_refused_not_guessed(bad):
    # Often a file Excel saved again: nothing is read, and the message
    # names the line (the header is line 1).
    with pytest.raises(ing_csv.RowError) as raised:
        ing_csv.read(_csv(HEADER, ROW, bad))
    assert raised.value.line == 3


def test_a_balance_huismus_cant_read_gives_no_balance_but_the_lines():
    statement = ing_csv.read(_csv(HEADER, ROW.replace('"1210,00";""', '"1.210,00";""')))
    assert len(statement.lines) == 1
    assert statement.balances == []


def test_other_files_are_not_an_ing_csv():
    assert not ing_csv.is_ing_csv(b"<?xml version='1.0'?><Document/>")
    assert not ing_csv.is_ing_csv(b":20:STARTUMS\r\n:25:NL91TEST0001234567\r\n")
    assert not ing_csv.is_ing_csv(b"Datum;Bedrag;Omschrijving\r\n20261114;12,00;x\r\n")
    assert not ing_csv.is_ing_csv(b"\x00\x01\x02")
    # Rabobank's CSV shares only Datum, Bedrag and Code with ING's.
    rabobank = b'"IBAN/BBAN","Munt","BIC","Volgnr","Datum","Rentedatum","Bedrag","Code"\r\n'
    assert not ing_csv.is_ing_csv(rabobank)
    assert not ing_csv.is_ing_csv(rabobank.replace(b",", b";"))


def test_a_header_without_lines_is_a_statement_without_lines():
    statement = ing_csv.read(_csv(HEADER))
    assert statement.lines == []
    assert statement.balances == []
