# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Your own payment link (#375, SPEC.md M37) as a user sets it up: the
link under Instellingen › Facturen en nummering, the hint in the editor, a
link of its own for one invoice, and the link on the issued invoice and in
its PDF."""

from io import BytesIO

import pytest
from playwright.sync_api import expect
from pypdf import PdfReader

from huismus.business.models import Settings
from huismus.documents.models import Document

pytestmark = pytest.mark.django_db(transaction=True)

STANDARD = "https://betaal.example/huismus-demo"
OWN = "https://betaal.example/verzoek/2026-0001"


def _pdf_links(pdf_bytes: bytes) -> list[str]:
    links = []
    for page in PdfReader(BytesIO(pdf_bytes)).pages:
        for annotation in page.get("/Annots") or []:
            action = annotation.get_object().get("/A")
            if action and action.get("/URI"):
                links.append(action["/URI"])
    return links


@pytest.mark.parametrize("width", [390, 1440])
def test_set_a_payment_link_and_issue_an_invoice_with_one_of_its_own(app, contact, width):
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(app.base + "/instellingen/facturen/")
    field = app.get_by_label("Betaallink")
    field.fill("http://betaal.example/x")
    app.get_by_role("button", name="Opslaan", exact=True).press("Enter")
    expect(app.get_by_text("Een betaallink begint met https://.")).to_be_visible()
    app.get_by_label("Betaallink").fill(STANDARD)
    app.get_by_role("button", name="Opslaan", exact=True).press("Enter")
    expect(app.get_by_text("Instellingen opgeslagen.")).to_be_visible()
    assert Settings.load().payment_link == STANDARD

    app.goto(app.base + "/facturen/nieuw/")
    expect(app.get_by_text("leeg: je vaste betaallink")).to_be_visible()
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Uren")
    line.locator("input[name$=-unit_price_cents]").fill("100")
    app.get_by_label("Betaallink").fill(OWN)
    expect(app.locator("#totalen")).to_contain_text("121,00")

    app.click("#uitgeven-knop")
    app.click("#uitgeven button[value=uitgeven]", timeout=30000)
    expect(app.locator(".pill-final").first).to_be_visible()
    invoice = Document.objects.get()
    assert invoice.payment_link == OWN
    expect(app.locator(".doc-meta")).to_contain_text(OWN)

    app.locator(".page-head a.btn", has_text="PDF").click()
    with app.expect_download() as download:
        app.get_by_role("link", name="Downloaden").click()
    assert OWN in _pdf_links(download.value.path().read_bytes())
