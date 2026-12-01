# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The VAT return page with a recorded return (issue #377): the button on a
finished period, what shows afterwards, the difference, undo, and nothing
of it under the KOR."""

from datetime import date

import pytest
from django.urls import reverse

from huismus.expenses.models import VatRate
from huismus.reports.models import VatFiling

from .test_vat_return import _expense, _settings
from .test_vat_return_view import logged_in  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db

PAGE = reverse("reports:vat_return")


@pytest.fixture(autouse=True)
def kor_off():
    _settings(kor=False)


def _page(client, period):
    return client.get(PAGE, {"periode": period}).content.decode()


def _file(client, period):
    return client.post(reverse("reports:vat_return_file"), {"periode": period})


def test_a_finished_period_has_the_button_and_the_current_one_not(logged_in):  # noqa: F811
    assert "Ik heb aangifte gedaan" in _page(logged_in, "2025-Q3")
    today = date.today()
    assert "Ik heb aangifte gedaan" not in _page(logged_in, f"{today.year}-{today.month:02d}")


def test_recording_shows_the_date_and_undo(logged_in):  # noqa: F811
    _expense(date(2025, 8, 1), (1210, 210, VatRate.HIGH))
    response = _file(logged_in, "2025-Q3")

    assert response.status_code == 302
    assert response["Location"] == f"{PAGE}?periode=2025-Q3"
    page = _page(logged_in, "2025-Q3")
    assert "Huismus legde de bedragen vast op" in page
    assert "Ik heb aangifte gedaan" not in page
    assert "Vastleggen ongedaan maken?" in page
    assert 'id="veranderd"' not in page


def test_a_change_shows_on_its_period_and_as_a_notice_on_every_other(logged_in):  # noqa: F811
    _file(logged_in, "2025-Q3")
    _expense(date(2025, 8, 1), (1210, 210, VatRate.HIGH))

    page = _page(logged_in, "2025-Q3")
    assert 'id="veranderd"' in page
    assert "Bij je aangifte" in page
    assert "+&nbsp;€\xa02,10" in page
    other = _page(logged_in, "2025-Q4")
    assert "3e kwartaal 2025" in other and "Veranderd sinds je aangifte" in other
    assert "?periode=2025-Q3" in other


def test_a_month_in_a_recorded_quarter_has_no_button_but_a_link(logged_in):  # noqa: F811
    _file(logged_in, "2025-Q3")

    month = _page(logged_in, "2025-08")
    assert "Deze periode valt in je aangifte over 3e kwartaal 2025." in month
    assert "Ik heb aangifte gedaan" not in month
    year = _page(logged_in, "2025")
    assert "Je aangifte over 3e kwartaal 2025 valt in deze periode." in year
    assert "Ik heb aangifte gedaan" not in year


def test_undo_forgets_it(logged_in):  # noqa: F811
    _file(logged_in, "2025-Q3")
    response = logged_in.post(reverse("reports:vat_return_undo"), {"periode": "2025-Q3"})

    assert response.status_code == 302
    assert not VatFiling.objects.exists()
    assert "Ik heb aangifte gedaan" in _page(logged_in, "2025-Q3")


def test_recording_and_undo_are_post_only(logged_in):  # noqa: F811
    assert logged_in.get(reverse("reports:vat_return_file")).status_code == 405
    assert logged_in.get(reverse("reports:vat_return_undo")).status_code == 405


def test_under_the_kor_nothing_of_it_shows(logged_in):  # noqa: F811
    _file(logged_in, "2025-Q3")
    _expense(date(2025, 8, 1), (1210, 210, VatRate.HIGH))
    _settings(kor=True)

    page = _page(logged_in, "2025-Q4")
    assert "Veranderd sinds je aangifte" not in page
    assert "Ik heb aangifte gedaan" not in page
    _file(logged_in, "2025-Q2")
    assert VatFiling.objects.count() == 1


def test_a_year_that_starts_with_a_recorded_quarter_holds_it(logged_in):  # noqa: F811
    """Found in review: Q1 and its year begin on the same day."""
    _file(logged_in, "2025-Q1")

    assert "Je aangifte over 1e kwartaal 2025 valt in deze periode." in _page(logged_in, "2025")
    assert "Deze periode valt in je aangifte over 1e kwartaal 2025." in _page(logged_in, "2025-01")


def test_a_period_nobody_chose_is_not_recorded(logged_in):  # noqa: F811
    """A missing or unknown period would fall back to the last finished
    quarter: refused instead."""
    _file(logged_in, "")
    _file(logged_in, "2025-Q9")
    assert not VatFiling.objects.exists()


def test_under_the_kor_undo_keeps_what_was_recorded(logged_in):  # noqa: F811
    _file(logged_in, "2025-Q3")
    _settings(kor=True)
    logged_in.post(reverse("reports:vat_return_undo"), {"periode": "2025-Q3"})
    assert VatFiling.objects.count() == 1
