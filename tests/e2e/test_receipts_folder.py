# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Receipts on the road in a real browser (SPEC.md M20): choose a receipts
folder, pick up now (in the background, the page asks again until it's
done), and make an expense from the receipt. The pages in both languages
and at every width: test_every_page.py."""

import pytest
from playwright.sync_api import expect

from huismus.core import cloud_backups
from huismus.core.models import Attachment
from huismus.expenses import inbox
from huismus.expenses.models import Expense
from tests.cloud_fakes import ADDRESS, PASSWORD, USERNAME, FakeWebDAV

pytestmark = pytest.mark.django_db(transaction=True)

PDF = b"%PDF-1.4\n% bonnetje van de bouwmarkt\n"


@pytest.fixture(autouse=True)
def settled(monkeypatch):
    # A file written by the test is seconds old (inbox.SETTLE_SECONDS).
    monkeypatch.setattr(inbox, "SETTLE_SECONDS", 0)


def close_toasts(app):
    """A toast with a long folder name wraps (huismus.css, .toast) and can
    cover "Nu ophalen" for its five seconds; a user closes it or waits."""
    for close in app.locator("#toasts [data-dismiss]").all():
        close.click()
    expect(app.locator("#toasts .toast")).to_have_count(0)


def test_set_up_a_folder_pick_up_now_and_make_an_expense(app, tmp_path):
    folder = tmp_path / "iCloud Drive" / "Huismus bonnetjes"
    folder.parent.mkdir()

    app.goto(app.base + "/instellingen/")
    app.get_by_role("link", name="Bonnetjesmap").click()
    expect(app.locator("h1")).to_have_text("Bonnetjesmap")
    app.get_by_label("Pad naar de map").fill(str(folder))
    app.get_by_role("button", name="Opslaan").click()

    expect(app.locator("#toasts")).to_contain_text("Huismus haalt nieuwe bonnetjes vanzelf op uit")
    expect(app.locator("#bonnetjesmap-plek")).to_have_text(str(folder))
    assert folder.is_dir()

    (folder / "bouwmarkt.pdf").write_bytes(PDF)
    (folder / "bonnetje.docx").write_bytes(b"PK")
    close_toasts(app)
    app.get_by_role("button", name="Nu ophalen").click()
    # The look runs in its own thread; the status asks again until done.
    expect(app.locator("#bonnetjes-gekeken")).to_contain_text("1 bonnetje opgehaald.")
    expect(app.locator("#niet-opgehaald")).to_contain_text("bonnetje.docx is niet opgehaald.")
    assert (folder / "Opgehaald" / "bouwmarkt.pdf").exists()

    app.get_by_role("link", name="Naar de bonnetjes zonder uitgave").click()
    expect(app.locator("h1")).to_have_text("Bonnetjes zonder uitgave")
    app.get_by_role("link", name="Nieuwe uitgave maken").click()

    expect(app.locator("h1")).to_have_text("Verwerken")
    expect(app.locator(".process-receipt")).to_contain_text("bouwmarkt.pdf")
    app.get_by_label("Datum", exact=True).fill("2026-11-05")
    app.get_by_label("Leverancier").fill("Bouwmarkt")
    app.locator("[name='lines-0-description']").fill("Schroeven")
    app.locator("[name='lines-0-amount_cents']").fill("12,50")
    app.locator("[name=lines-0-vat_info_cents]").fill("0")
    app.locator("[name=lines-0-vat_rate]").select_option("0")
    app.get_by_role("button", name="Opslaan").click()

    expect(app.locator("#toasts")).to_contain_text("Uitgave opgeslagen.")
    expect(app.locator("#niets-te-verwerken")).to_be_visible()
    expense = Expense.objects.get()
    assert expense.attachments.get().filename == "bouwmarkt.pdf"
    assert not Attachment.objects.in_tray().exists()

    app.goto(app.base + "/uitgaven/")
    expect(app.locator("#naar-bonnetjes")).to_have_text("Bonnetjes")


def test_make_expenses_of_three_receipts_one_after_the_other(app, tmp_path):
    """ "Uitgave maken" opens Verwerken: saving goes on to the next receipt,
    "Overslaan" skips one, and after the last one nothing is left
    (huismus-intern/besluiten.md, 2026-11-06, huismus/expenses/stack.py)."""
    folder = tmp_path / "bonnetjes"
    folder.mkdir()
    inbox.choose_folder(folder)
    for number, name in enumerate(("een.pdf", "twee.pdf", "drie.pdf")):
        (folder / name).write_bytes(PDF + str(number).encode())
    inbox.fetch()
    # In the order of the tray: newest first.
    first, second, third = (
        r.filename for r in Attachment.objects.in_tray().order_by("-created_at", "-pk")
    )
    receipt = app.locator(".process-receipt")
    count = app.locator("#verwerken-teller")

    def fill(supplier):
        app.get_by_label("Datum", exact=True).fill("2026-11-05")
        app.get_by_label("Leverancier").fill(supplier)
        app.locator("[name='lines-0-amount_cents']").fill("12,50")
        app.locator("[name=lines-0-vat_info_cents]").fill("0")
        app.locator("[name=lines-0-vat_rate]").select_option("0")
        app.get_by_role("button", name="Opslaan").click()

    app.goto(app.base + "/uitgaven/bonnetjes/")
    app.get_by_role("link", name="Nieuwe uitgave maken").first.click()
    expect(count).to_have_text("1 van 3")
    expect(receipt).to_contain_text(first)
    fill("Bouwmarkt")

    expect(app.locator("#toasts")).to_contain_text("Uitgave opgeslagen.")
    expect(count).to_have_text("2 van 3")
    expect(receipt).to_contain_text(second)
    app.get_by_role("link", name="Overslaan").click()

    expect(count).to_have_text("3 van 3")
    expect(receipt).to_contain_text(third)
    fill("Tankstation")

    # Round again to the one skipped, now the last: no skip.
    expect(receipt).to_contain_text(second)
    expect(count).to_have_text("3 van 3")
    expect(app.locator("#overslaan")).to_have_count(0)
    fill("Kantoorwinkel")

    expect(app.locator("#toasts")).to_contain_text("Uitgave opgeslagen.")
    expect(app.locator("#niets-te-verwerken")).to_contain_text("Niets meer te verwerken.")
    assert not Attachment.objects.in_tray().exists()
    assert Expense.objects.count() == 3


def test_the_pdf_beside_the_fields_leaves_the_cursor_where_it_is(app, tmp_path):
    # #137: the browser's PDF viewer takes the cursor when it has loaded.
    # Whoever was typing the amount by then, typed the rest into the PDF.
    folder = tmp_path / "bonnetjes"
    folder.mkdir()
    inbox.choose_folder(folder)
    (folder / "een.pdf").write_bytes(PDF)
    inbox.fetch()
    receipt = Attachment.objects.in_tray().get()

    app.goto(app.base + f"/uitgaven/verwerken/bonnetje/{receipt.pk}/", wait_until="commit")
    amount = app.locator("[name='lines-0-amount_cents']")
    amount.focus()
    expect(app.locator("iframe.process-pdf")).to_have_attribute("src", receipt.file.url)
    app.wait_for_load_state("load")
    # The viewer starts after the frame's own load.
    app.wait_for_timeout(1000)
    expect(amount).to_be_focused()


def test_the_receipts_button_counts_what_waits(app, tmp_path):
    folder = tmp_path / "bonnetjes"
    folder.mkdir()
    inbox.choose_folder(folder)
    (folder / "een.pdf").write_bytes(PDF)
    (folder / "twee.pdf").write_bytes(PDF + b"2")
    inbox.fetch()

    app.goto(app.base + "/uitgaven/")
    app.locator("#naar-bonnetjes").click()

    expect(app.locator("h1")).to_have_text("Bonnetjes zonder uitgave")
    expect(app.locator(".receipt")).to_have_count(2)
    app.get_by_role("button", name="Bonnetje verwijderen").first.click()
    app.get_by_role("button", name="Verwijderen", exact=True).click()
    expect(app.locator(".receipt")).to_have_count(1)
    expect(app.locator("#toasts")).to_contain_text("Bonnetje verwijderd.")


def test_after_a_failure_a_look_that_works_turns_the_pill_green(app, tmp_path):
    """Found by verify-e2e: the status refreshed, the pill above it stayed red."""
    folder = tmp_path / "bonnetjes"
    folder.mkdir()
    inbox.choose_folder(folder)
    folder.rename(tmp_path / "weg")
    inbox.fetch()

    app.goto(app.base + "/instellingen/bonnetjesmap/")
    expect(app.locator("#bonnetjesmap-pill")).to_have_text("Mislukt")
    (tmp_path / "weg").rename(folder)
    (folder / "bon.pdf").write_bytes(PDF)
    app.get_by_role("button", name="Nu ophalen").click()

    expect(app.locator("#bonnetjes-gekeken")).to_contain_text("1 bonnetje opgehaald.")
    expect(app.locator("#bonnetjesmap-pill")).to_have_text("Aan")


def test_without_the_kor_the_vat_must_be_filled_in(app):
    """Decision of the owner, 2026-11-05: € 0,00 is fine, empty is not."""
    app.goto(app.base + "/uitgaven/nieuw/")
    app.get_by_label("Datum", exact=True).fill("2026-11-05")
    app.get_by_label("Leverancier").fill("Bouwmarkt")
    app.locator("[name=lines-0-amount_cents]").fill("12,10")
    app.get_by_role("button", name="Opslaan").click()

    expect(
        app.get_by_text("Vul het btw-bedrag in. Geen btw betaald? Vul dan 0 in.")
    ).to_be_visible()
    assert not Expense.objects.exists()
    app.locator("[name=lines-0-vat_info_cents]").fill("0")
    app.locator("[name=lines-0-vat_rate]").select_option("0")
    app.get_by_role("button", name="Opslaan").click()
    expect(app.locator("#toasts")).to_contain_text("Uitgave opgeslagen.")


def test_new_receipts_appear_on_the_overview_without_reloading(app, tmp_path):
    # huismus-intern/besluiten.md, 2026-11-06: the overview asks every 30
    # seconds while the receipts folder is on.
    from huismus.contacts.models import Contact

    Contact.objects.create(company_name="Klant BV")
    folder = tmp_path / "bonnetjes"
    folder.mkdir()
    inbox.choose_folder(folder)

    # The browser's clock jumps the 30 seconds instead of sitting them out.
    app.clock.install()
    app.goto(app.base + "/")
    expect(app.locator("#nieuwe-bonnetjes")).to_be_attached()
    expect(app.locator("#nieuwe-bonnetjes")).to_have_text("")

    (folder / "een.pdf").write_bytes(PDF)
    (folder / "twee.pdf").write_bytes(PDF + b"2")
    inbox.fetch()

    app.clock.run_for("00:31")
    notice = app.locator("#nieuwe-bonnetjes")
    expect(notice).to_contain_text("2 nieuwe bonnetjes.")
    notice.get_by_role("link").click()
    expect(app.locator("h1")).to_have_text("Bonnetjes zonder uitgave")

    app.goto(app.base + "/")
    expect(app.locator("#nieuwe-bonnetjes")).not_to_contain_text("bonnetje")


def test_choose_webdav_and_pick_up_from_it(app, monkeypatch):
    """WebDAV set up for backups is a choice too (huismus-intern/besluiten.md,
    2026-11-05, "WebDAV als bron"), against the fake of tests/cloud_fakes.py."""
    dav = FakeWebDAV()
    dav.install(monkeypatch)
    try:
        app.goto(app.base + "/instellingen/bonnetjesmap/")
        expect(app.locator("#cloud-eerst")).to_contain_text("Dropbox of WebDAV")
        cloud_backups.link_webdav(ADDRESS, USERNAME, PASSWORD)

        app.reload()
        expect(app.locator("#cloud-eerst")).to_have_count(0)
        app.get_by_text("Huismus › Bonnetjes, met de WebDAV").click()
        app.get_by_role("button", name="Opslaan").click()

        place = "https://dav.test/remote.php/dav/files/sanne › Huismus › Bonnetjes"
        expect(app.locator("#bonnetjesmap-plek")).to_have_text(place)
        assert "Huismus/Bonnetjes" in dav.folders

        dav.files["Huismus/Bonnetjes/bouwmarkt.pdf"] = PDF
        close_toasts(app)
        app.get_by_role("button", name="Nu ophalen").click()
        expect(app.locator("#bonnetjes-gekeken")).to_contain_text("1 bonnetje opgehaald.")
        assert dav.files["Huismus/Bonnetjes/Opgehaald/bouwmarkt.pdf"] == PDF
        assert Attachment.objects.in_tray().count() == 1
    finally:
        dav.close()


def test_a_long_webdav_address_in_the_notice_keeps_its_close_button(app, monkeypatch):
    """The notice after Opslaan names the place; a long address breaks
    inside it, so on a phone the close button stays on screen."""
    dav = FakeWebDAV()
    dav.install(monkeypatch)
    try:
        cloud_backups.link_webdav(ADDRESS, USERNAME, PASSWORD)
        app.set_viewport_size({"width": 390, "height": 844})
        app.goto(app.base + "/instellingen/bonnetjesmap/")
        app.get_by_text("Huismus › Bonnetjes, met de WebDAV").click()
        app.get_by_role("button", name="Opslaan").click()

        toast = app.locator("#toasts .toast").first
        expect(toast).to_contain_text("dav.test")
        close = toast.locator("button")
        box, button = toast.bounding_box(), close.bounding_box()
        assert button["x"] >= box["x"]
        assert button["x"] + button["width"] <= box["x"] + box["width"]
        assert button["x"] + button["width"] <= 390
    finally:
        dav.close()
