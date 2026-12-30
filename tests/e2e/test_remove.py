# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trash icon for what goes with Opslaan (SPEC.md M57, core/_remove.html):
click, click again, save, after an error, with the keyboard and without JS."""

from datetime import date
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from playwright.sync_api import expect

from huismus.business import letterhead
from huismus.business.models import Settings
from huismus.contacts.models import ContactPerson
from huismus.expenses.models import Expense, ExpenseCategory, ExpenseLine
from tests.letterheads import GREEN
from tests.letterheads import letterhead as paper

pytestmark = pytest.mark.django_db(transaction=True)

NOTE = "Gaat weg als je opslaat."


def _look(app):
    """A logo and a letterhead, as saved."""
    buffer = BytesIO()
    Image.new("RGB", (40, 20), "#0D6B6E").save(buffer, "PNG")
    kept = letterhead.store("Briefpapier.pdf", paper(GREEN))
    settings = Settings.load()
    settings.letterhead_name, settings.letterhead_sha256 = kept.name, kept.sha256
    settings.logo.save("logo.png", SimpleUploadedFile("logo.png", buffer.getvalue()), save=True)


def _save(app):
    app.get_by_role("button", name="Opslaan", exact=True).click()


@pytest.mark.parametrize("width", [360, 1280])
def test_logo_and_letterhead_go_the_same_way(app, width):
    _look(app)
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(app.base + "/instellingen/huisstijl/")
    for item, label in (
        ("#logo .file-pick", "Logo verwijderen"),
        ("#briefpapier .file-pick", "Briefpapier verwijderen"),
    ):
        item = app.locator(item)
        bin_ = item.locator(".remove-toggle")
        expect(item.get_by_text(NOTE)).to_be_hidden()
        bin_.click()
        expect(item.get_by_role("checkbox", name=label)).to_be_checked()
        expect(item.get_by_text(NOTE)).to_be_visible()
        expect(item.locator("> :first-child")).to_have_css("opacity", "0.45")
        expect(bin_).to_have_css("opacity", "1")
        bin_.click()  # it stays after all
        expect(item.get_by_text(NOTE)).to_be_hidden()
        # With the keyboard.
        item.get_by_role("checkbox", name=label).focus()
        app.keyboard.press("Space")
        expect(item.get_by_text(NOTE)).to_be_visible()
    assert app.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )

    # A wrong file: both are still there, and the logo still ticked.
    app.locator("input[name=letterhead]").set_input_files(
        {"name": "geen.pdf", "mimeType": "application/pdf", "buffer": b"tekst"}
    )
    _save(app)
    expect(app.locator("#briefpapier .error")).to_be_visible()
    expect(app.locator("#logo .fp-thumb img")).to_have_count(1)
    expect(app.get_by_role("checkbox", name="Logo verwijderen")).to_be_checked()
    # Choosing a file took the letterhead's tick back; the error is about that file.
    expect(app.get_by_role("checkbox", name="Briefpapier verwijderen")).not_to_be_checked()
    app.get_by_title("Briefpapier verwijderen").click()

    _save(app)
    expect(app.locator("#logo")).to_contain_text("Nog geen logo")
    expect(app.locator("#briefpapier")).to_contain_text("Nog geen briefpapier")
    settings = Settings.load()
    assert not settings.logo
    assert not settings.letterhead_sha256


def test_a_contact_person_and_an_expense_line(app, contact):
    ContactPerson.objects.create(contact=contact, name="Sam Bakker")
    expense = Expense.objects.create(
        date=date(2026, 5, 1), supplier="Papierhandel", amount_cents=2000
    )
    category = ExpenseCategory.objects.first()
    for text in ("Papier", "Pennen"):
        ExpenseLine.objects.create(
            expense=expense,
            description=text,
            category=category,
            amount_cents=1000,
            vat_info_cents=0,
            vat_rate="0",
        )
    for path, label, left in (
        (f"/contacten/{contact.pk}/", "Contactpersoon verwijderen", contact.persons),
        (f"/uitgaven/{expense.pk}/", "Regel verwijderen", expense.lines),
    ):
        app.goto(app.base + path)
        before = left.count()
        item = app.locator(".removable").filter(has=app.locator(".remove")).first
        item.get_by_title(label).click()
        expect(item.get_by_text(NOTE)).to_be_visible()
        app.get_by_role("button", name="Opslaan").first.click()
        app.wait_for_load_state()
        expect(app.locator(".toast")).to_be_visible()
        assert left.count() == before - 1


def test_without_javascript(app, browser, browser_context_args):
    _look(app)
    context = browser.new_context(
        **browser_context_args, java_script_enabled=False, storage_state=app.context.storage_state()
    )
    page = context.new_page()
    page.goto(app.base + "/instellingen/huisstijl/")
    page.get_by_title("Briefpapier verwijderen").click()
    expect(page.locator("#briefpapier").get_by_text(NOTE)).to_be_visible()
    _save(page)
    expect(page.locator("#briefpapier")).to_contain_text("Nog geen briefpapier")
    context.close()
    assert letterhead.current() is None
