# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""btw-aangiftes.csv in the export (issue #406): per recorded VAT return
the amounts as Huismus recorded them, not as they are now. Only with VAT
(issue #406, CLAUDE.md hard rule 7)."""

from datetime import UTC, date, datetime

import pytest
from django.utils import translation

from huismus.business.models import Settings
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import VatRate
from huismus.reports.filing import file_return
from huismus.reports.periods import Period

from .test_bundle import _contact, _invoice, _rows, _zip

pytestmark = pytest.mark.django_db


def _kor(on):
    settings = Settings.load()
    settings.kor_enabled = on
    settings.save()


@pytest.fixture(autouse=True)
def charges_vat():
    _kor(False)


def _record(period, filed=datetime(2025, 7, 14, 9, tzinfo=UTC)):
    file_return(Period.parse(period, today=date(2026, 11, 29)), now=filed)


def _expense(day, gross=12100, vat=2100):
    create_expense(
        [ExpenseLineInput("Laptop", gross, vat, None, VatRate.HIGH)], date=day, supplier="Acme BV"
    )


def test_a_row_per_box_then_5a_and_5b_as_recorded():
    _invoice(issue_date="2025-05-10", lines=((1, 10000, 2100),))
    _expense(date(2025, 5, 12))
    _record("2025-Q2")

    rows = _rows(_zip(), "btw-aangiftes.csv")

    assert [r["rubriek"] for r in rows] == ["1a", "1b", "1e", "2a", "3b", "4a", "4b", "5a", "5b"]
    assert {r["periode"] for r in rows} == {"2025-Q2"}
    assert {r["vastgelegd op"] for r in rows} == {"2025-07-14"}
    by_box = {r["rubriek"]: r for r in rows}
    assert by_box["1a"]["omzet"] == "100,00"
    assert by_box["1a"]["btw"] == "21,00"
    assert by_box["5a"]["btw"] == "21,00"
    assert by_box["5a"]["omzet"] == ""
    assert by_box["5b"]["btw"] == "21,00"
    assert by_box["5b"]["omschrijving"] == "Voorbelasting"


def test_it_keeps_what_was_recorded_not_what_is_counted_now():
    _record("2025-Q2")
    _expense(date(2025, 5, 12))

    by_box = {r["rubriek"]: r for r in _rows(_zip(), "btw-aangiftes.csv")}

    assert by_box["5b"]["btw"] == "0,00"


def test_waarvan_verlegd_only_when_there_is_some():
    _record("2025-Q2")
    filing_amounts = _rows(_zip(), "btw-aangiftes.csv")
    assert "waarvan verlegd" not in [r["omschrijving"] for r in filing_amounts]

    from huismus.reports.models import VatFiling

    VatFiling.objects.update(
        amounts={**VatFiling.objects.get().amounts, "reverse_charged": 4200, "input_vat": 4200}
    )
    rows = _rows(_zip(), "btw-aangiftes.csv")
    assert rows[-1]["omschrijving"] == "waarvan verlegd"
    assert rows[-1]["rubriek"] == ""
    assert rows[-1]["btw"] == "42,00"


def test_a_year_takes_the_returns_of_that_year_oldest_first():
    _record("2025-Q2")
    _record("2024-Q4", filed=datetime(2025, 1, 20, tzinfo=UTC))
    _record("2025-01")

    assert {r["periode"] for r in _rows(_zip(2024), "btw-aangiftes.csv")} == {"2024-Q4"}
    periods = [r["periode"] for r in _rows(_zip(), "btw-aangiftes.csv")]
    assert list(dict.fromkeys(periods)) == ["2024-Q4", "2025-01", "2025-Q2"]


def test_without_a_recorded_return_no_file():
    assert "btw-aangiftes.csv" not in _zip().namelist()


def test_under_the_kor_no_file_and_back_without_it():
    _record("2025-Q2")
    _kor(True)
    assert "btw-aangiftes.csv" not in _zip().namelist()

    _kor(False)
    assert {r["periode"] for r in _rows(_zip(), "btw-aangiftes.csv")} == {"2025-Q2"}


def test_in_english():
    _record("2025-Q2")

    with translation.override("en"):
        rows = _rows(_zip(), "vat-returns.csv")

    assert rows[0]["period"] == "2025-Q2"
    assert rows[0]["recorded on"] == "2025-07-14"


def test_the_import_of_its_own_export_names_the_returns_and_goes_on(tmp_path):
    """Not read in yet: never taken for another file (hard rule 6)."""
    import io

    from huismus.export import bundle
    from huismus.imports.own_format.tables import is_vat_filings_csv, kind_of
    from huismus.imports.pipeline import run_import
    from huismus.reports.models import VatFiling

    _invoice(
        contact=_contact(customer_number="1"), issue_date="2025-05-10", lines=((1, 10000, 2100),)
    )
    _record("2025-Q2")
    for language, name in (("nl", "btw-aangiftes.csv"), ("en", "vat-returns.csv")):
        with translation.override(language):
            content = _zip().read(name)
        assert is_vat_filings_csv(name, content)
        assert kind_of(name, content) is None

    buffer = io.BytesIO()
    bundle.write_zip(buffer, None)
    path = tmp_path / "huismus-export.zip"
    path.write_bytes(buffer.getvalue())
    VatFiling.objects.all().delete()
    run = run_import(path, commit=False)
    # The invoice is in it as before: nothing new, nothing taken for another file.
    assert run.report["sales_invoices"]["new"] == 0
    assert run.report["sales_invoices"]["unchanged"] == 1
    assert "btw-aangiftes.csv: je vastgelegde btw-aangiftes neemt Huismus nog niet mee." in [
        str(note) for note in run.report["notes"]
    ]
