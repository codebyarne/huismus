# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""uren.csv in the export (#80; product-owner agent 2026-11-27): only when
the period has hours, with the amount of each entry, empty without a rate."""

import csv
import io
from datetime import date
from decimal import Decimal

import pytest
from django.utils import translation

from huismus.contacts.models import Contact
from huismus.hours.models import TimeEntry
from tests.export.test_bundle import _zip

pytestmark = pytest.mark.django_db


def _rows(archive, name="uren.csv"):
    text = archive.read(name).decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text), delimiter=";"))


def test_no_hours_no_file():
    assert "uren.csv" not in _zip().namelist()


def test_the_hours_of_the_year_with_their_amounts():
    studio = Contact.objects.create(company_name="Studio Noordlicht", customer_number="7")
    TimeEntry.objects.create(
        date=date(2026, 3, 2),
        contact=studio,
        hours=Decimal("1.33"),
        rate_cents=9000,
        description="=Huisstijl",
    )
    TimeEntry.objects.create(date=date(2026, 3, 1), contact=studio, hours=Decimal("2"))
    TimeEntry.objects.create(date=date(2025, 3, 1), contact=studio, hours=Decimal("5"))
    rows = _rows(_zip(2026))
    assert rows == [
        [
            "datum",
            "klantnummer",
            "klant",
            "omschrijving",
            "uren",
            "tarief per uur",
            "bedrag",
            "factuur",
        ],
        ["2026-03-01", "7", "Studio Noordlicht", "", "2", "", "", ""],
        ["2026-03-02", "7", "Studio Noordlicht", "'=Huisstijl", "1,33", "90,00", "119,70", ""],
    ]
    assert len(_rows(_zip())) == 4
    assert "uren.csv" not in _zip(2024).namelist()


def test_in_english_the_file_and_columns_are_english():
    studio = Contact.objects.create(company_name="Studio Noordlicht")
    TimeEntry.objects.create(date=date(2026, 3, 2), contact=studio, hours=Decimal("1"))
    with translation.override("en"):
        archive = _zip(2026)
    assert _rows(archive, "hours.csv")[0][4] == "hours"


def test_the_import_of_its_own_export_names_the_hours_and_goes_on():
    """uren.csv isn't read in yet (#358): never taken for another file
    because it has a "datum" and an "omschrijving"."""
    from huismus.imports.own_format.tables import is_hours_csv, kind_of

    studio = Contact.objects.create(company_name="Studio Noordlicht")
    TimeEntry.objects.create(date=date(2026, 3, 2), contact=studio, hours=Decimal("1"))
    for language, name in (("nl", "uren.csv"), ("en", "hours.csv")):
        with translation.override(language):
            content = _zip(2026).read(name)
        assert is_hours_csv(name, content)
        assert kind_of(name, content) is None


def test_the_invoice_the_hours_are_on_once_it_has_a_number():
    """#81: the number of the invoice, empty while it is a draft."""
    from huismus.documents.issuing import issue
    from huismus.hours.invoicing import PER_DAY, create_invoice

    studio = Contact.objects.create(company_name="Studio Noordlicht")
    TimeEntry.objects.create(
        date=date(2026, 3, 2), contact=studio, hours=Decimal("1"), rate_cents=9000
    )
    TimeEntry.objects.create(
        date=date(2026, 4, 2), contact=studio, hours=Decimal("1"), rate_cents=9000
    )
    invoice = issue(create_invoice(studio, date(2026, 3, 1), PER_DAY))
    create_invoice(studio, date(2026, 4, 1), PER_DAY)

    rows = _rows(_zip(2026))

    assert [row[7] for row in rows[1:]] == [invoice.number, ""]


def test_an_export_from_before_the_invoice_column_is_still_hours():
    from huismus.imports.own_format.tables import is_hours_csv

    old = "datum;klantnummer;klant;omschrijving;uren;tarief per uur;bedrag\n"
    assert is_hours_csv("uren.csv", old.encode())
