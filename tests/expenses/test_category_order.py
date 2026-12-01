# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Issue #427: categories in order by dragging, or with the arrows.

Without JS an arrow is a plain POST (category_move); with JS a drag or an
arrow sends the whole new order (category_order). Both store the order as
0, 1, 2, ... so a list that had gaps or equal numbers ends up tidy."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from huismus.core.ordering import moved
from huismus.expenses.models import ExpenseCategory

pytestmark = pytest.mark.django_db


def _login(client):
    get_user_model().objects.create_user("eigenaar", password="geheim-wachtwoord")
    client.login(username="eigenaar", password="geheim-wachtwoord")


def _names():
    return list(ExpenseCategory.objects.values_list("name", flat=True))


def _three():
    return [
        ExpenseCategory.objects.create(name=name, sort_order=i)
        for i, name in enumerate(["Software", "Reiskosten", "Telefoon"])
    ]


def test_moved_one_up_one_down_and_not_past_the_ends():
    assert moved(["a", "b", "c"], "b", -1) == ["b", "a", "c"]
    assert moved(["a", "b", "c"], "b", 1) == ["a", "c", "b"]
    assert moved(["a", "b", "c"], "a", -1) == ["a", "b", "c"]
    assert moved(["a", "b", "c"], "c", 1) == ["a", "b", "c"]


def test_arrow_up_without_js_moves_it_one_place_up(client):
    _login(client)
    software, reiskosten, telefoon = _three()

    response = client.post(
        reverse("expenses:category_move", args=[telefoon.pk]), {"richting": "omhoog"}
    )

    assert response.status_code == 302
    assert response["Location"] == reverse("expenses:category_list") + f"#categorie-{telefoon.pk}"
    assert _names() == ["Software", "Telefoon", "Reiskosten"]


def test_arrow_down_without_js_moves_it_one_place_down(client):
    _login(client)
    software, _, _ = _three()

    client.post(reverse("expenses:category_move", args=[software.pk]), {"richting": "omlaag"})

    assert _names() == ["Reiskosten", "Software", "Telefoon"]


def test_moving_renumbers_a_list_with_equal_numbers(client):
    """Old data, or an import, can give several categories the same number;
    the list then sorts them by name. Moving one fixes the whole order."""
    _login(client)
    for name in ["Bank", "Auto", "Computer"]:
        ExpenseCategory.objects.create(name=name, sort_order=0)
    computer = ExpenseCategory.objects.get(name="Computer")

    client.post(reverse("expenses:category_move", args=[computer.pk]), {"richting": "omhoog"})

    assert _names() == ["Auto", "Computer", "Bank"]
    assert list(ExpenseCategory.objects.values_list("sort_order", flat=True)) == [0, 1, 2]


def test_an_unknown_direction_changes_nothing(client):
    _login(client)
    _, reiskosten, _ = _three()

    response = client.post(
        reverse("expenses:category_move", args=[reiskosten.pk]), {"richting": "opzij"}
    )

    assert response.status_code == 302
    assert _names() == ["Software", "Reiskosten", "Telefoon"]


def test_move_is_post_only(client):
    _login(client)
    _, reiskosten, _ = _three()

    response = client.get(reverse("expenses:category_move", args=[reiskosten.pk]))

    assert response.status_code == 405
    assert _names() == ["Software", "Reiskosten", "Telefoon"]


def test_dragging_stores_the_whole_new_order(client):
    _login(client)
    software, reiskosten, telefoon = _three()

    response = client.post(
        reverse("expenses:category_order"),
        {"volgorde": [telefoon.pk, software.pk, reiskosten.pk]},
    )

    assert response.status_code == 204
    assert _names() == ["Telefoon", "Software", "Reiskosten"]


def test_an_order_that_misses_a_category_is_refused(client):
    """Another tab added a category after this page loaded: the page's
    order doesn't know it. Refuse rather than guess where it goes."""
    _login(client)
    software, reiskosten, telefoon = _three()

    response = client.post(
        reverse("expenses:category_order"), {"volgorde": [reiskosten.pk, software.pk]}
    )

    assert response.status_code == 409
    assert _names() == ["Software", "Reiskosten", "Telefoon"]


def test_an_order_with_rubbish_is_refused(client):
    _login(client)
    software, reiskosten, telefoon = _three()

    response = client.post(
        reverse("expenses:category_order"),
        {"volgorde": [telefoon.pk, software.pk, "drop table"]},
    )

    assert response.status_code == 409
    assert _names() == ["Software", "Reiskosten", "Telefoon"]


def test_order_requires_login(client):
    response = client.post(reverse("expenses:category_order"), {"volgorde": []})

    assert response.status_code == 302


def test_a_new_category_goes_to_the_bottom(client):
    _login(client)
    _three()

    client.post(reverse("expenses:category_list"), {"name": "Aaa eerst op naam"})

    assert _names()[-1] == "Aaa eerst op naam"


def test_editing_keeps_the_place_and_has_no_order_field(client):
    _login(client)
    software, reiskosten, telefoon = _three()

    page = client.get(reverse("expenses:category_list") + f"?bewerk={reiskosten.pk}")
    client.post(reverse("expenses:category_edit", args=[reiskosten.pk]), {"name": "Aaa reizen"})

    assert 'name="sort_order"' not in page.content.decode()
    assert _names() == ["Software", "Aaa reizen", "Telefoon"]


def test_the_list_has_a_grip_and_arrows_per_category(client):
    _login(client)
    software, reiskosten, telefoon = _three()

    html = client.get(reverse("expenses:category_list")).content.decode()

    assert html.count('class="grip"') == 3
    assert f'action="{reverse("expenses:category_move", args=[reiskosten.pk])}"' in html
    assert html.count('value="omhoog"') == 3
    assert html.count('value="omlaag"') == 3
    # The first can't go up, the last can't go down.
    assert html.count("disabled") >= 2


def test_the_page_shows_the_order_you_set_not_the_order_of_making(client):
    """The count of expenses per category made Django drop the model's
    ordering: the page listed the categories by id, whatever the order."""
    _login(client)
    software, reiskosten, telefoon = _three()
    client.post(reverse("expenses:category_move", args=[telefoon.pk]), {"richting": "omhoog"})
    client.post(reverse("expenses:category_move", args=[telefoon.pk]), {"richting": "omhoog"})

    html = client.get(reverse("expenses:category_list")).content.decode()

    assert html.index("Telefoon") < html.index("Software") < html.index("Reiskosten")
