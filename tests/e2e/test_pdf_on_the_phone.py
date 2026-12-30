# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app for iPhone and iPad makes its own PDF and mails it itself (issue
#74, step 6f): the settings of the app in a browser, on a phone and on an
iPad. Uitgeven, the PDF at once, Mailen from the phone, offline, the
preview, an invoice of home. With HUISMUS_SCHERMEN set it keeps a screenshot
of each step (the flow for the owner, CLAUDE.md "Flow voorleggen")."""

import os
from datetime import date
from pathlib import Path

import pytest
from playwright.sync_api import expect

from huismus.devices import identity
from huismus.devices import state as device_state
from huismus.devices.store import FOLDER

SCREENS = os.environ.get("HUISMUS_SCHERMEN")


@pytest.mark.parametrize(("width", "screen"), [(390, "iphone"), (1024, "ipad")])
def test_issue_open_and_mail_on_the_phone(app, settings, tmp_path, monkeypatch, width, screen):
    from django.core import mail

    from huismus.business import smtp
    from huismus.business.models import Settings
    from huismus.contacts.models import Contact
    from huismus.devices import sync
    from huismus.documents.models import Document

    page = app
    page.set_viewport_size({"width": width, "height": 844 if width < 600 else 1366})
    step = iter(range(1, 20))

    # No round with the cloud: this test has none (its sentence would be on every page).
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)

    def shot(name):
        if SCREENS:
            page.wait_for_timeout(700)  # the page's transition is over
            folder = Path(SCREENS)
            folder.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(folder / f"{screen}-{next(step):02d}-{name}.png"))

    year = date.today().year
    Contact.objects.create(
        company_name="Café De Zwaluw", customer_number="7", email="sanne@example.invalid"
    )
    business = Settings.load()
    business.business_name = "Studio Mus"
    business.smtp_provider, business.smtp_host = "gmail", "smtp.gmail.com"
    business.smtp_username = "mus@example.invalid"
    business.save()
    smtp.set_password("geheim")
    home = Document.objects.create(
        kind="invoice",
        status="issued",
        number=f"{year}-014",
        issue_date=date(year, 11, 30),
        business_snapshot={"business_name": "Studio Mus", "logo_base64": None},
    )
    (tmp_path / "Apparaten").mkdir()
    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place=FOLDER,
            folder=str(tmp_path / "Apparaten"),
            first_done=True,
            seq=1,
            copy_at="2026-11-28T14:32:00+01:00",
            main_name="Huismus thuis",
            identity="x" * 64,
        )
    )
    settings.IOS = True
    # In the app the PDF goes to the viewer of iOS (core.ios_downloads); here
    # a stand-in keeps what it was given, and the page stays.
    from huismus.core import ios_downloads

    monkeypatch.setattr(ios_downloads, "folder", lambda: tmp_path / "delen")
    shown = []
    monkeypatch.setattr(ios_downloads, "_preview", shown.append)
    settings.HUISMUS_OWN_AGE = True
    settings.HUISMUS_MAKES_PDF = True
    settings.HUISMUS_MAKES_FILES = False
    try:
        page.goto(page.base + "/facturen/nieuw/")
        picker = page.locator("input[role=combobox]")
        picker.fill("Zwaluw")
        picker.press("Enter")
        line = page.locator("[data-formset-forms=lines] .line").first
        line.locator("textarea[name$=-description]").fill("Fotografie interieur")
        line.locator("input[name$=-unit_price_cents]").fill("400")
        page.get_by_role("button", name="Concept opslaan").click()
        expect(page.locator(".page-head .onderweg")).to_have_text("Alleen op dit apparaat")
        # The preview is the PDF, as at home (not "Voorbeeld", the page of 6b).
        expect(page.locator("[data-preview-pdf]").first).to_contain_text("Voorbeeld-pdf")
        expect(page.locator(".htmx-request")).to_have_count(0)
        shot("concept")
        # Voorbeeld-pdf opens in the viewer of iOS, never in a new window:
        # that is Safari, which can't open Huismus (owner, TestFlight
        # 2026-12-18). The editor stays as it was.
        windows = []
        page.context.on("page", lambda opened: windows.append(opened))
        editor = page.url
        preview = page.locator("[data-preview-pdf]").first
        if not preview.is_visible():
            page.locator(".actionbar-more-toggle").click()
        preview.click()
        expect(page.locator(".htmx-request")).to_have_count(0)
        # Up to 5 s: on a busy machine the PDF takes longer than half a second.
        for _ in range(50):
            if shown:
                break
            page.wait_for_timeout(100)
        assert [path.name for path in shown] == ["voorbeeld.pdf"]
        assert shown[0].read_bytes().startswith(b"%PDF")
        assert page.url == editor
        assert windows == []
        expect(line.locator("textarea[name$=-description]")).to_have_value("Fotografie interieur")
        page.get_by_role("button", name="Uitgeven…").click()
        dialog = page.locator("#uitgeven")
        expect(dialog).to_be_visible()
        expect(dialog).not_to_contain_text("De pdf maakt je hoofdapparaat")
        shot("uitgeven")
        dialog.get_by_role("button", name=f"Uitgeven als B-{year}-").click()
        expect(page.get_by_role("heading", name=f"Factuur B-{year}-")).to_be_visible()
        expect(page.locator("#pdf-thuis")).to_have_count(0)
        expect(dialog).to_be_hidden()
        expect(page.locator(".htmx-request")).to_have_count(0)
        shot("uitgegeven")

        page.get_by_role("link", name="PDF").first.click()
        expect(page.get_by_role("heading", name=f"Factuur B-{year}-")).to_be_visible()
        expect(page.locator(".htmx-request")).to_have_count(0)
        assert shown[-1].read_bytes().startswith(b"%PDF")

        page.get_by_role("link", name="Mailen").click()
        expect(page.locator("body")).not_to_contain_text("maakt de pdf en verstuurt deze mail")
        shot("mailen")
        page.get_by_role("button", name="Versturen").click()
        expect(page.get_by_role("heading", name=f"Factuur B-{year}-")).to_be_visible()
        expect(page.locator(".htmx-request")).to_have_count(0)
        # The page of the mail names the invoice too, so the heading alone
        # doesn't say it is sent.
        for _ in range(50):
            if mail.outbox:
                break
            page.wait_for_timeout(100)
        shot("gemaild")
        [sent] = mail.outbox
        assert sent.attachments[0][1].startswith(b"%PDF")

        device_state.update(offline=True)
        issued = Document.objects.get(number__startswith=f"B-{year}-")
        page.goto(page.base + f"/facturen/{issued.pk}/mailen/")
        page.get_by_role("button", name="Versturen").click()
        expect(page.get_by_text("Je mailt hem zodra je internet hebt.")).to_be_visible()
        shot("offline")
        assert len(mail.outbox) == 1
        device_state.update(offline=False)

        # An invoice of home without a PDF in the copy: made here, from its snapshot.
        page.goto(page.base + f"/facturen/{home.pk}/")
        page.get_by_role("link", name="PDF").first.click()
        expect(page.locator(".htmx-request")).to_have_count(0)
        assert shown[-1].name == f"{home.number}.pdf"
        assert shown[-1].read_bytes().startswith(b"%PDF")
        shot("factuur-van-thuis")
    finally:
        identity.become_unlinked()
