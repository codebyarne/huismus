# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The example next to Instellingen › Huisstijl (SPEC.md M58) as a user
meets it: it follows each choice before Opslaan, says what is wrong, and can
be made larger. By its picture: what is on the invoice itself is in
tests/business/test_look_preview.py."""

import re
from io import BytesIO

import pytest
from PIL import Image
from playwright.sync_api import expect

from huismus.business import letterhead
from huismus.business.models import Settings
from tests.letterheads import GREEN, PINK
from tests.letterheads import letterhead as paper

pytestmark = pytest.mark.django_db(transaction=True)

PAGE = "/instellingen/huisstijl/"
READY = "Zo ziet je factuur eruit als je opslaat."


def _pdf(name, content):
    return {"name": name, "mimeType": "application/pdf", "buffer": content}


def _png():
    buffer = BytesIO()
    Image.new("RGB", (40, 20), "#0D6B6E").save(buffer, "PNG")
    return {"name": "zonzij.png", "mimeType": "image/png", "buffer": buffer.getvalue()}


def _picture(app):
    return app.locator("#voorbeeld .look-page").get_attribute("src")


def _changed(app, before):
    """The picture after the next example is in."""
    picture = app.locator("#voorbeeld .look-page")
    expect(picture).not_to_have_attribute("src", before)
    return _picture(app)


@pytest.mark.parametrize("width", [360, 900, 1440])
def test_it_follows_every_choice_and_keeps_nothing(app, width):
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(app.base + PAGE)
    expect(app.get_by_text(READY)).to_be_visible()
    bare = _picture(app)

    logo, briefpapier = app.locator("#logo"), app.locator("#briefpapier")
    logo.locator("input[type=file]").set_input_files(_png())
    expect(logo).to_contain_text("zonzij.png")
    expect(logo.get_by_text("Nog niet opgeslagen")).to_be_visible()
    expect(logo.locator(".fp-thumb img")).to_have_attribute("src", re.compile("^data:image/png"))
    with_logo = _changed(app, bare)
    briefpapier.locator("input[type=file]").set_input_files(_pdf("Een.pdf", paper(GREEN)))
    with_paper = _changed(app, with_logo)
    app.get_by_label("Tekst onderaan").fill("Bedankt voor je vertrouwen.")
    with_footer = _changed(app, with_paper)

    # Not A4: named in its card, and the example goes on without it.
    wrong = paper(GREEN, css="size: A4 landscape")
    briefpapier.locator("input[type=file]").set_input_files(_pdf("Liggend.pdf", wrong))
    expect(briefpapier).to_contain_text("Je briefpapier moet A4 staand zijn.")
    expect(app.get_by_text("Nog zonder je nieuwe bestand.")).to_be_visible()
    without_paper = _changed(app, with_footer)
    # Letting go of it: no error left, nothing chosen.
    briefpapier.get_by_role("button", name="Dit bestand toch niet gebruiken").click()
    expect(briefpapier.locator(".error")).to_have_count(0)
    expect(briefpapier).to_contain_text("Nog geen briefpapier")
    expect(app.get_by_text(READY)).to_be_visible()
    assert _picture(app) == without_paper

    # Herstellen: as it was saved.
    app.get_by_role("button", name="Herstellen").click()
    expect(app.locator("#voorbeeld .look-page")).to_have_attribute("src", bare)
    expect(logo.get_by_text("Nog geen logo")).to_be_visible()
    assert app.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
    settings = Settings.load()
    assert not settings.logo
    assert letterhead.current() is None


@pytest.mark.parametrize("width", [360, 1440])
def test_larger_with_both_pages(app, width):
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(app.base + PAGE)
    app.locator("#briefpapier input[type=file]").set_input_files(
        _pdf("Twee.pdf", paper(GREEN, PINK))
    )
    app.get_by_role("button", name="Groter" if width > 1080 else "Hele factuur").click()
    dialog = app.get_by_role("dialog", name="Voorbeeld")
    expect(dialog.get_by_alt_text("Voorbeeldfactuur, pagina 1")).to_be_visible()
    expect(dialog.get_by_alt_text("Voorbeeldfactuur, pagina 2")).to_be_attached()
    dialog.get_by_role("button", name="Sluiten").click()
    expect(dialog).to_be_hidden()


def test_dropping_a_file_on_its_row_chooses_it(app):
    app.goto(app.base + PAGE)
    app.evaluate(
        """() => {
            const data = new DataTransfer();
            data.items.add(new File(["%PDF-"], "Gesleept.pdf", { type: "application/pdf" }));
            document.querySelector("#briefpapier [data-file-pick]").dispatchEvent(
                new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: data }));
        }"""
    )
    expect(app.locator("#briefpapier .fp-chosen .f-name")).to_have_text("Gesleept.pdf")
    expect(app.locator("#briefpapier .error")).to_be_visible()


def test_when_it_can_t_be_made_the_page_says_so_and_saving_works(app):
    # htmx's own words, and those of the three browsers.
    app.tolerate = ["htmx:", "Failed to load resource", "ERR_FAILED", "NetworkError"]
    app.route("**/huisstijl/voorbeeld/", lambda route: route.abort())
    app.goto(app.base + PAGE)
    expect(app.get_by_text("Het voorbeeld maken lukte niet. Opslaan kan gewoon.")).to_be_visible()
    app.get_by_label("Tekst onderaan").fill("Tot ziens.")
    app.get_by_role("button", name="Opslaan", exact=True).click()
    expect(app.locator(".toast")).to_contain_text("Instellingen opgeslagen.")
    assert Settings.load().default_footer_text == "Tot ziens."


def test_an_error_of_opslaan_stays_until_another_choice(app):
    app.goto(app.base + PAGE)
    field = app.locator("#briefpapier input[type=file]")
    wrong = paper(GREEN, css="size: A4 landscape")
    field.set_input_files(_pdf("Liggend.pdf", wrong))
    app.get_by_role("button", name="Opslaan", exact=True).click()
    expect(app.get_by_role("alert")).to_be_visible()
    expect(app.locator("#voorbeeld .look-page")).to_be_visible()
    expect(app.locator("#briefpapier .error")).to_contain_text("moet A4 staand zijn")
    field.set_input_files(_pdf("Staand.pdf", paper(GREEN)))
    expect(app.locator("#briefpapier .error")).to_have_count(0)


def test_a_new_file_takes_back_the_trash_icon(app):
    kept = letterhead.store("Oud.pdf", paper(PINK))
    Settings.objects.update(letterhead_name=kept.name, letterhead_sha256=kept.sha256)
    app.goto(app.base + PAGE)
    card = app.locator("#briefpapier")
    card.get_by_title("Briefpapier verwijderen").click()
    expect(card.get_by_text("Gaat weg als je opslaat.")).to_be_visible()
    card.locator("input[type=file]").set_input_files(_pdf("Nieuw.pdf", paper(GREEN)))
    expect(card.get_by_text("Gaat weg als je opslaat.")).to_be_hidden()
    expect(card.locator(".fp-thumb")).to_have_css("opacity", "1")
