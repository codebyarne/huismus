# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Your own input on a phone that began (issue #515; design
docs/design/ronde-515-eigen-invoer/): through the real forms, as a user on
a phone does it. Begin here, add an expense and a customer, change both,
delete both. The pages in both languages without a known kind of UI bug.
(tests/e2e/test_ios_app.py puts its expense straight into the outbox.)"""

import re

import pytest
from django.utils import timezone
from playwright.sync_api import expect

from huismus.contacts.models import Contact
from huismus.devices import identity, items, outbox
from huismus.expenses.models import Expense
from tests.e2e.test_every_page import _dutch_ui_texts, _problems_on
from tests.e2e.test_ios_app import _data, ios  # noqa: F401 (fixture)


def _begin(page):
    page.goto(page.base + "/")
    page.get_by_role("link", name="Hier beginnen").click()
    page.get_by_label("Naam van je bedrijf").fill("Studio Mus")
    page.get_by_text("Nee, ik gebruik de KOR").click()
    page.get_by_role("button", name="Beginnen").click()
    expect(page.locator("#stand")).to_contain_text("Alles staat alleen op dit apparaat.")


@pytest.mark.parametrize("width", [375, 1024])
@pytest.mark.usefixtures("ios")
def test_your_own_expense_and_customer_change_and_go(app, width):
    page = app
    page.set_viewport_size({"width": width, "height": 800})
    page.context.add_cookies([{"name": "django_language", "value": "nl", "url": page.base}])
    try:
        _begin(page)

        # An expense through the form, then changed.
        page.goto(page.base + "/uitgaven/nieuw/")
        page.get_by_label("Datum", exact=True).fill(timezone.localdate().isoformat())
        page.get_by_label("Leverancier").fill("Drukkerij Inkt")
        page.get_by_label("Bedrag").first.fill("48,40")
        page.get_by_role("button", name="Opslaan").click()
        # The message, not the chip: the chip may be on the form already, and
        # the expense is only in the database once the page answered.
        expect(page.get_by_text("Uitgave opgeslagen.")).to_be_visible()
        expect(page.get_by_text("Alleen op dit apparaat").first).to_be_visible()
        expense = Expense.objects.get()
        page.get_by_role("link", name="Drukkerij Inkt").click()
        expect(page.get_by_text("Wijzigen doe je op je hoofdapparaat")).to_have_count(0)
        expect(page.locator("#uitgave-form .state")).to_have_count(0)
        expect(page.get_by_text("Alleen op dit apparaat").first).to_be_visible()
        page.get_by_label("Leverancier").fill("Drukkerij Letter")
        page.get_by_role("button", name="Opslaan").click()
        expect(page.get_by_text("Uitgave opgeslagen.")).to_be_visible()
        (entry,) = outbox.entries()
        assert outbox.load(entry)[items.EXPENSE]["supplier"] == "Drukkerij Letter"

        for language in ("en", "nl"):
            cookie = {"name": "django_language", "value": language, "url": page.base}
            page.context.add_cookies([cookie])
            dutch = _dutch_ui_texts() if language == "en" else None
            path = f"/uitgaven/{expense.pk}/"
            assert _problems_on(page, path, language, dutch, _data()) == [], (language, path)

        # Deleting, through its dialog.
        page.goto(page.base + f"/uitgaven/{expense.pk}/")
        page.get_by_role("button", name="Verwijderen…").click()
        dialog = page.locator("#verwijder-uitgave")
        expect(dialog.get_by_role("heading", name="Deze uitgave verwijderen?")).to_be_visible()
        dialog.get_by_role("button", name="Verwijderen", exact=True).click()
        expect(page.get_by_text("Uitgave verwijderd.")).to_be_visible()
        assert not Expense.objects.exists() and outbox.entries() == []

        # A customer, changed and deleted.
        page.goto(page.base + "/contacten/nieuw/")
        page.get_by_label("Bedrijfsnaam").fill("Studio Veldkamp")
        page.get_by_role("button", name="Opslaan").first.click()
        expect(page.get_by_text(re.compile(r"^Klant (toegevoegd|bewaard)"))).to_be_visible()
        contact = Contact.objects.get()
        page.goto(page.base + f"/contacten/{contact.pk}/")
        expect(page.get_by_text("Er staan nog geen uren of concepten op.")).to_be_visible()
        expect(page.get_by_role("button", name="Archiveren")).to_have_count(0)
        page.get_by_label("Bedrijfsnaam").fill("Studio Veld")
        page.get_by_role("button", name="Opslaan").first.click()
        expect(page.get_by_text("Klant opgeslagen.")).to_be_visible()
        for language in ("en", "nl"):
            cookie = {"name": "django_language", "value": language, "url": page.base}
            page.context.add_cookies([cookie])
            dutch = _dutch_ui_texts() if language == "en" else None
            path = f"/contacten/{contact.pk}/"
            assert _problems_on(page, path, language, dutch, _data()) == [], (language, path)
        page.goto(page.base + f"/contacten/{contact.pk}/")
        page.get_by_role("button", name="Verwijderen…").click()
        dialog = page.locator("#verwijder-klant")
        expect(dialog.get_by_role("heading", name="Deze klant verwijderen?")).to_be_visible()
        dialog.get_by_role("button", name="Verwijderen", exact=True).click()
        expect(page.get_by_text("Klant verwijderd.")).to_be_visible()
        assert not Contact.objects.exists() and outbox.entries() == []
    finally:
        identity.become_unlinked()
