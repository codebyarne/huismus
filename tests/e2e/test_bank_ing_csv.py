# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The CSV of a private ING account (#254) on Bank, as a user reads it:
the same drop zone, a payment booked on its invoice, the message about a
column Huismus doesn't know, and the error for a file Excel saved again."""

import pytest
from playwright.sync_api import expect

from huismus.bank.reading import open_invoices

pytestmark = pytest.mark.django_db(transaction=True)
CLICK_TIMEOUT = 60000

HEADER = (
    '"Datum";"Naam / Omschrijving";"Rekening";"Tegenrekening";"Code";"Af Bij";'
    '"Bedrag (EUR)";"Mutatiesoort";"Mededelingen";"Saldo na mutatie";"Tag";"Categorie"'
)


def _read(app, path):
    app.set_input_files("input[name=bestand]", str(path))
    app.get_by_role("button", name="Inlezen").click(timeout=CLICK_TIMEOUT)


def _row(day, amount, name, text):
    return (
        f'"{day}";"{name}";"NL91TEST0001234567";"";"GT";"Bij";"{amount}";"Online bankieren";'
        f'"Naam: {name} Omschrijving: {text}";"";"";"werk"'
    )


def test_an_ing_csv_books_a_payment_and_names_an_unknown_column(app, history, tmp_path):
    # An invoice of the demo history with something open, paid exactly.
    invoice = open_invoices()[0]
    open_cents = invoice.outstanding_cents
    amount = f"{open_cents // 100},{open_cents % 100:02d}"
    path = tmp_path / "NL91TEST0001234567_01-11-2026_30-11-2026.csv"
    path.write_bytes(
        (
            "\r\n".join([HEADER, _row("20261114", amount, "Klant", f"Factuur {invoice.number}")])
            + "\r\n"
        ).encode()
    )
    app.goto(app.base + "/bank/")
    _read(app, path)
    expect(app.locator("#toasts")).to_contain_text('Huismus kent de kolom "Categorie" niet')
    expect(app.locator("#geboekt")).to_contain_text(f"Factuur {invoice.number}")

    # The same file after Excel: a point in the amount. Nothing is read.
    path.write_bytes(path.read_bytes().replace(amount.encode(), amount.replace(",", ".").encode()))
    _read(app, path)
    expect(app.locator("#fout")).to_contain_text("Regel 2 van dit CSV-bestand")
