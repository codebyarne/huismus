# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The user's own letterhead (SPEC.md M56) as a user meets it: chosen in
Instellingen › Huisstijl, refused with the old one still there, and removed.
With a file name that has no place to break, on the narrowest phone, in both
languages."""

import pytest
from playwright.sync_api import expect

from huismus.business import letterhead
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from tests.letterheads import GREEN, PINK
from tests.letterheads import letterhead as paper

pytestmark = pytest.mark.django_db(transaction=True)

LONG = "Briefpapier_met_blad_en_vervolgpagina_" * 4 + "2027.pdf"
WORDS = {
    "nl": {
        "remove": "Briefpapier verwijderen",
        "two": "Twee pagina's",
        "a4": "Je briefpapier moet A4 staand zijn.",
        "gone": "staat niet meer in Huismus",
        "none": "Nog geen briefpapier",
    },
    "en": {
        "remove": "Delete letterhead",
        "two": "Two pages",
        "a4": "Your letterhead must be A4 portrait.",
        "gone": "no longer in Huismus",
        "none": "No letterhead yet",
    },
}


def _fits(page):
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


@pytest.mark.parametrize("language", ["nl", "en"])
@pytest.mark.parametrize("width", [360, 1440])
def test_choose_refuse_miss_and_remove_the_letterhead(app, contact, width, language):
    words = WORDS[language]
    app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(f"{app.base}/instellingen/huisstijl/")
    card = app.locator("#briefpapier")
    save = app.locator("button[type=submit][form=instellingen]")

    def choose(name, content):
        card.locator("input[type=file]").set_input_files(
            {"name": name, "mimeType": "application/pdf", "buffer": content}
        )
        expect(card.locator(".fp-chosen .f-name")).to_have_text(name)
        _fits(app)
        save.click()

    good = paper(GREEN, PINK)
    choose(LONG, good)
    row = card.locator("a.f-name")
    expect(row).to_have_text(LONG)
    expect(card).to_contain_text(words["two"])
    assert app.request.get(app.base + row.get_attribute("href")).body() == good
    _fits(app)

    # Lying down: refused, and the one there was still is.
    choose("Liggend.pdf", paper(GREEN, css="size: A4 landscape"))
    expect(card).to_contain_text(words["a4"])
    expect(row).to_have_text(LONG)
    _fits(app)

    # Its file gone: the invoice and its mail page say so.
    draft = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=draft, description="Gesprek", unit_price_cents=9500)
    invoice = issue(draft)
    kept = letterhead.current()
    kept.path.unlink()
    app.goto(f"{app.base}/facturen/{invoice.pk}/")
    expect(app.get_by_text(words["gone"])).to_be_visible()
    _fits(app)

    app.goto(f"{app.base}/instellingen/huisstijl/")
    _fits(app)
    card.get_by_title(words["remove"]).click()
    expect(card.get_by_role("checkbox", name=words["remove"])).to_be_checked()
    save.click()
    # Not `row`: without its file the name was no link before Opslaan either.
    expect(card.locator(".fp-saved")).to_contain_text(words["none"])
    assert letterhead.current() is None
