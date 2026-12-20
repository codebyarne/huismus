# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Projecten (#234, SPEC.md M53; design docs/design/ronde-234-projecten,
product-owner agent 2026-12-20): the page next to Categorieën, the field in
an expense line, the filter in the list and the block on the year overview.
No way of editing an expense loses the project of a line."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from huismus.business.models import Settings
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense, Project

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def kor_on():
    settings = Settings.load()
    settings.kor_enabled = True
    settings.save()


@pytest.fixture
def logged_in(client):
    get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.login(username="freelancer", password="s3cret-pass")
    return client


def _expense(project=None, *, day=date(2026, 3, 14), gross=1210):
    return create_expense(
        [ExpenseLineInput("Zaalhuur", gross, None, None, project=project)],
        date=day,
        supplier="Buurthuis",
    )


def _edit_data(expense, **line_fields):
    line = expense.lines.get()
    data = {
        "date": "2026-03-14",
        "supplier": "Buurthuis",
        "description": "",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "1",
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-id": str(line.pk),
        "lines-0-description": "Zaalhuur",
        "lines-0-amount_cents": "12,10",
        "lines-0-vat_info_cents": "",
        "lines-0-category": "",
    }
    data.update({f"lines-0-{key}": value for key, value in line_fields.items()})
    return data


# --- The page -------------------------------------------------------------


def test_the_page_starts_empty_and_makes_a_project(logged_in):
    page = logged_in.get(reverse("expenses:project_list"))
    assert "Nog geen projecten" in page.content.decode()

    response = logged_in.post(reverse("expenses:project_list"), {"name": "  Workshops "})

    assert response.status_code == 302
    assert list(Project.objects.values_list("name", "sort_order")) == [("Workshops", 0)]


def test_a_name_is_used_once_whatever_its_capitals(logged_in):
    Project.at_the_bottom("Workshops")

    page = logged_in.post(reverse("expenses:project_list"), {"name": "workshops"})

    assert "Er is al een project met deze naam." in page.content.decode()
    assert Project.objects.count() == 1


def test_rename(logged_in):
    project = Project.at_the_bottom("Workshops")

    logged_in.post(reverse("expenses:project_edit", args=[project.pk]), {"name": "Trainingen"})

    project.refresh_from_db()
    assert project.name == "Trainingen"


def test_a_project_with_expenses_is_not_deleted(logged_in):
    used = Project.at_the_bottom("Workshops")
    _expense(used)
    unused = Project.at_the_bottom("Molenpad")

    logged_in.post(reverse("expenses:project_delete", args=[used.pk]))
    logged_in.post(reverse("expenses:project_delete", args=[unused.pk]))

    assert list(Project.objects.values_list("name", flat=True)) == ["Workshops"]


def test_archive_and_unarchive_with_the_tabs(logged_in):
    project = Project.at_the_bottom("Najaar 2025")
    Project.at_the_bottom("Workshops")
    assert "Gearchiveerd" not in logged_in.get(reverse("expenses:project_list")).content.decode()

    logged_in.post(reverse("expenses:project_archive", args=[project.pk]))

    project.refresh_from_db()
    assert project.archived
    active = logged_in.get(reverse("expenses:project_list")).content.decode()
    assert "Gearchiveerd" in active and "Najaar 2025" not in active
    archived = logged_in.get(reverse("expenses:project_list") + "?gearchiveerd=1").content.decode()
    assert "Najaar 2025" in archived and "Dearchiveren" in archived

    logged_in.post(reverse("expenses:project_archive", args=[project.pk]))

    project.refresh_from_db()
    assert not project.archived


def test_the_arrows_order_the_active_projects(logged_in):
    first = Project.at_the_bottom("A")
    second = Project.at_the_bottom("B")

    logged_in.post(reverse("expenses:project_move", args=[second.pk]), {"richting": "omhoog"})

    assert list(Project.objects.values_list("pk", flat=True)) == [second.pk, first.pk]


def test_a_drag_saves_the_order_of_exactly_the_active_projects(logged_in):
    first = Project.at_the_bottom("A")
    second = Project.at_the_bottom("B")
    Project.objects.create(name="Oud", archived=True)

    wrong = logged_in.post(reverse("expenses:project_order"), {"volgorde": [str(second.pk)]})
    right = logged_in.post(
        reverse("expenses:project_order"), {"volgorde": [str(second.pk), str(first.pk)]}
    )

    assert (wrong.status_code, right.status_code) == (409, 204)
    assert list(Project.objects.filter(archived=False).values_list("pk", flat=True)) == [
        second.pk,
        first.pk,
    ]


def test_categories_lead_to_projects_and_the_menu_follows_the_data(logged_in):
    categories = logged_in.get(reverse("expenses:category_list")).content.decode()
    assert reverse("expenses:project_list") in categories
    assert categories.count(reverse("expenses:project_list")) == 1  # only the button

    Project.at_the_bottom("Workshops")

    categories = logged_in.get(reverse("expenses:category_list")).content.decode()
    assert categories.count(reverse("expenses:project_list")) == 3  # button, sidebar, Meer


# --- The line -------------------------------------------------------------


def test_no_field_without_an_active_project(logged_in):
    Project.objects.create(name="Oud", archived=True)

    page = logged_in.get(reverse("expenses:create")).content.decode()

    assert 'name="lines-0-project"' not in page


def test_choose_a_project_on_a_new_expense(logged_in):
    project = Project.at_the_bottom("Workshops")
    page = logged_in.get(reverse("expenses:create")).content.decode()
    assert 'name="lines-0-project"' in page and "Geen project" in page

    logged_in.post(
        reverse("expenses:create"),
        {
            "date": "2026-03-14",
            "supplier": "Buurthuis",
            "description": "",
            "lines-TOTAL_FORMS": "1",
            "lines-INITIAL_FORMS": "0",
            "lines-MIN_NUM_FORMS": "0",
            "lines-MAX_NUM_FORMS": "1000",
            "lines-0-description": "Zaalhuur",
            "lines-0-amount_cents": "12,10",
            "lines-0-project": str(project.pk),
        },
    )

    assert Expense.objects.get().lines.get().project == project


def test_a_form_without_the_field_keeps_the_project(logged_in):
    """An app or a page from before #234 doesn't send it."""
    project = Project.at_the_bottom("Workshops")
    expense = _expense(project)

    logged_in.post(reverse("expenses:edit", args=[expense.pk]), _edit_data(expense))

    assert expense.lines.get().project == project


def test_geen_project_clears_it(logged_in):
    project = Project.at_the_bottom("Workshops")
    expense = _expense(project)

    logged_in.post(reverse("expenses:edit", args=[expense.pk]), _edit_data(expense, project=""))

    assert expense.lines.get().project is None


def test_an_archived_project_stays_on_its_line_and_is_offered_nowhere_else(logged_in):
    done = Project.objects.create(name="Najaar 2025", archived=True)
    Project.at_the_bottom("Workshops")
    expense = _expense(done)

    edit = logged_in.get(reverse("expenses:edit", args=[expense.pk])).content.decode()
    new = logged_in.get(reverse("expenses:create")).content.decode()

    assert "Najaar 2025 (gearchiveerd)" in edit
    assert "Najaar 2025" not in new
    logged_in.post(
        reverse("expenses:edit", args=[expense.pk]), _edit_data(expense, project=str(done.pk))
    )
    assert expense.lines.get().project == done


# --- The list and the year ------------------------------------------------


def test_the_list_filters_on_a_project_and_counts_only_its_lines(logged_in):
    workshops = Project.at_the_bottom("Workshops")
    create_expense(
        [
            ExpenseLineInput("Zaal", 18150, None, None, project=workshops),
            ExpenseLineInput("Koffie", 1210, None, None),
        ],
        date=date(2026, 3, 14),
        supplier="Buurthuis",
    )
    _expense(None, gross=5000)

    page = logged_in.get(
        reverse("expenses:list") + f"?project={workshops.pk}&jaar=2026"
    ).content.decode()

    assert "Alle projecten" in page
    assert "Buurthuis" in page
    assert "181,50" in page and "193,60" not in page
    assert "50,00" not in page


def test_the_list_has_no_project_filter_without_projects(logged_in):
    _expense()

    assert "Alle projecten" not in logged_in.get(reverse("expenses:list")).content.decode()


def test_the_year_overview_shows_the_block_only_with_a_project(logged_in):
    _expense(day=date(2026, 3, 14))
    url = reverse("reports:year_overview") + "?jaar=2026"
    assert 'id="projecten"' not in logged_in.get(url).content.decode()

    project = Project.at_the_bottom("Workshops")
    _expense(project, day=date(2026, 4, 1), gross=5000)

    page = logged_in.get(url).content.decode()
    assert 'id="projecten"' in page
    assert "Per project" in page
    assert f"?project={project.pk}&amp;jaar=2026" in page
    assert 'aria-label="Uitgaven voor Workshops in 2026"' in page
    assert "Zonder project" in page


def test_with_every_project_archived_actief_says_so_without_the_bird(logged_in):
    """As on Klanten: "Nog geen projecten" and the bird are for a list with
    nothing yet, not for a filter that finds nothing."""
    Project.objects.create(name="Najaar 2025", archived=True)

    page = logged_in.get(reverse("expenses:project_list")).content.decode()

    assert "Al je projecten zijn gearchiveerd." in page
    assert "Nog geen projecten" not in page and "empty-art" not in page
