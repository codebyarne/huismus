# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# ruff: noqa: F811 (the fixtures of test_mailing)
"""The user's own letterhead behind invoices, credit notes and quotes
(SPEC.md M56): chosen in Instellingen › Huisstijl, kept by the document it
was issued with, and never missed without saying so. How it is laid behind
the pages: tests/business/test_letterhead_pdf.py."""

import hashlib
from types import SimpleNamespace

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from huismus.business import letterhead
from huismus.business.models import Settings
from huismus.business.topics import cards
from huismus.devices.models import Device
from huismus.documents.issuing import IssueError, issue
from huismus.documents.models import Document
from huismus.documents.numbering import next_numbers_if_issued_today
from huismus.documents.pdf import render_pdf
from huismus.documents.quoting import QuoteError, send_quote
from huismus.documents.reopening import reopen
from huismus.documents.snapshots import imported_business_snapshot
from tests.documents.test_mailing import (  # noqa: F401
    _contact,
    _draft,
    _invoice,
    _mail_url,
    _post,
    _quote,
    business_settings,
    client_in,
)
from tests.documents.test_views import _preview_post
from tests.letterheads import GREEN, PINK, texts
from tests.letterheads import letterhead as paper

pytestmark = pytest.mark.django_db

PAGE = "/instellingen/huisstijl/"
GONE = "Het briefpapier van dit document staat niet meer in Huismus."
CHOOSE_AGAIN = "Je briefpapier staat niet meer in Huismus."


@pytest.fixture(scope="module")
def green():
    return paper(GREEN)


@pytest.fixture(scope="module")
def pink():
    return paper(PINK)


@pytest.fixture(autouse=True)
def data_dir(settings, tmp_path):
    settings.DATA_DIR = settings.MEDIA_ROOT = tmp_path
    from huismus.business import smtp

    smtp.set_password("test-app-password-not-real")
    return tmp_path


def _choose(content, name="Briefpapier.pdf"):
    """As if chosen in Instellingen › Huisstijl."""
    kept = letterhead.store(name, content)
    Settings.objects.update(letterhead_name=kept.name, letterhead_sha256=kept.sha256)
    return kept


def _save(client, content=None, name="Briefpapier 2027.pdf", **data):
    if content is not None:
        data["letterhead"] = SimpleUploadedFile(name, content, "application/pdf")
    return client.post(PAGE, {"default_footer_text": "", **data})


def _files(data_dir) -> set[bytes]:
    folder = data_dir / letterhead.FOLDER
    return {path.read_bytes() for path in folder.iterdir()} if folder.exists() else set()


def _page_url(document):
    namespace = "quotes" if document.kind == "quote" else "documents"
    return reverse(f"{namespace}:edit", args=[document.pk])


def _credit_note(invoice):
    return issue(_draft(kind="credit_note", related_document=invoice, contact=invoice.contact))


# --- Instellingen › Huisstijl ---


def test_a_chosen_pdf_is_kept_and_opens_under_its_own_name(client_in, data_dir, green):
    assert _save(client_in, green).status_code == 302

    kept = letterhead.current()
    assert kept == letterhead.Letterhead("Briefpapier 2027.pdf", hashlib.sha256(green).hexdigest())
    assert _files(data_dir) == {green}
    page = client_in.get(PAGE).content.decode()
    assert "Briefpapier 2027.pdf" in page and kept.url in page
    assert "Bekijk het met Voorbeeld-pdf bij een concept." in page
    assert "De eerste pagina ligt onder pagina 1" not in page
    response = client_in.get(kept.url)
    assert b"".join(response.streaming_content) == green
    assert 'filename="Briefpapier 2027.pdf"' in response["Content-Disposition"]
    client_in.logout()
    assert client_in.get(kept.url).status_code == 302


def test_two_pages_are_explained(client_in):
    _save(client_in, paper(GREEN, PINK))
    assert "De eerste pagina ligt onder pagina 1" in client_in.get(PAGE).content.decode()


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("Papier.pdf", lambda: b"<html>", "Dit is geen pdf. Kies een pdf."),
        ("Papier.pdf", lambda: b"", "Dit is geen pdf. Kies een pdf."),
        ("papier.html", lambda: paper(GREEN), "Dit is geen pdf. Kies een pdf."),
        (
            "Papier.pdf",
            lambda: b"%PDF-1.4" + b" " * letterhead.MAX_BYTES,
            "Deze pdf is groter dan 5 MB. Kies een kleiner bestand.",
        ),
        (
            "Papier.pdf",
            lambda: paper(GREEN, css="size: A4 landscape"),
            "Je briefpapier moet A4 staand zijn. Kies een andere pdf.",
        ),
        (
            "Papier.pdf",
            lambda: paper(GREEN, PINK, GREEN),
            "Je briefpapier heeft meer dan twee pagina&#x27;s.",
        ),
        ("Papier.pdf", lambda: b"%PDF-1.4 kapot", "Huismus kan deze pdf niet gebruiken."),
    ],
)
def test_a_wrong_file_is_refused_and_the_old_one_stays(
    client_in, data_dir, pink, name, content, message
):
    _save(client_in, pink, name="Oud.pdf")
    response = _save(client_in, content(), name=name, letterhead_clear="on")

    page = response.content.decode()
    assert response.status_code == 200 and message in page
    assert 'aria-describedby="id_letterhead-fout"' in page and "Oud.pdf" in page
    assert letterhead.current().name == "Oud.pdf" and _files(data_dir) == {pink}


def test_replacing_or_removing_drops_a_file_no_document_has(client_in, data_dir, green, pink):
    _save(client_in, green)
    # A new file wins from "Verwijderen".
    _save(client_in, pink, letterhead_clear="on")
    assert _files(data_dir) == {pink}
    _save(client_in, letterhead_clear="on")
    assert letterhead.current() is None and _files(data_dir) == set()


def test_another_topic_leaves_the_letterhead(client_in, green):
    _save(client_in, green)
    client_in.post("/instellingen/mailen/", {"smtp_provider": ""})
    assert letterhead.current()


def test_with_another_device_linked_the_old_file_stays(client_in, data_dir, green, pink):
    """An invoice made on the road with it may still be on its way."""
    _save(client_in, green)
    Device.objects.create(letter="B", name="iPad")
    _save(client_in, pink)
    assert _files(data_dir) == {green, pink}


def test_the_card_names_the_letterhead(green):
    def line():
        [card] = [c for c in cards(Settings.load()) if c["slug"] == "huisstijl"]
        return card["line"], card["pill"] and str(card["pill"][0])

    assert line()[1] is None
    _choose(green)
    assert line() == ("Briefpapier.pdf", "Briefpapier")


# --- Behind the documents ---


def test_an_invoice_a_credit_note_and_a_quote_have_it(client_in, green):
    _choose(green)
    invoice = _invoice()
    for document in (invoice, _credit_note(invoice), _quote()):
        assert "PAPIER EEN" in texts(render_pdf(document))[0]
        assert document.number in texts(render_pdf(document))[0]


def test_the_document_keeps_the_letterhead_it_was_issued_with(client_in, data_dir, green, pink):
    _save(client_in, green)
    old = _invoice()
    _save(client_in, pink)

    assert _files(data_dir) == {green, pink}
    assert "PAPIER EEN" in texts(render_pdf(old))[0]
    assert "PAPIER TWEE" in texts(render_pdf(_invoice()))[0]
    # Removed from the settings: the old ones still have theirs.
    _save(client_in, letterhead_clear="on")
    assert "PAPIER EEN" in texts(render_pdf(old))[0]
    assert "PAPIER" not in texts(render_pdf(_invoice()))[0]


def test_an_older_document_stays_without_also_after_toch_bewerken(green):
    """Its snapshot has no logo, so the PDF shows the logo of now
    (invariant 4); never the letterhead of now."""
    invoice = _invoice()
    snapshot = {k: v for k, v in invoice.business_snapshot.items() if k != "letterhead_sha256"}
    before_m56 = SimpleNamespace(business_snapshot=snapshot)
    _choose(green)

    assert letterhead.of_document(before_m56) is None
    assert "PAPIER" not in texts(render_pdf(invoice))[0]
    again = issue(reopen(invoice))
    assert "PAPIER" not in texts(render_pdf(again))[0]


def test_toch_bewerken_keeps_the_letterhead_it_had(client_in, data_dir, green, pink):
    _save(client_in, green)
    invoice = reopen(_invoice())
    _save(client_in, pink)
    assert _files(data_dir) == {green, pink}
    assert "PAPIER EEN" in texts(render_pdf(issue(invoice)))[0]


def test_an_imported_document_has_none(green):
    _choose(green)
    assert imported_business_snapshot(Settings.load())["letterhead_sha256"] == ""


def test_the_preview_of_a_draft_shows_it(client_in, green):
    _choose(green)
    contact = _draft().contact
    for url in ("documents:pdf_preview_new", "quotes:pdf_preview_new"):
        _response, text = _preview_post(client_in, reverse(url), contact)
        assert "PAPIER EEN" in text and "Webdesign" in text


def _preview_of(client, document):
    """Voorbeeld-pdf in the editor of a saved draft."""
    url = reverse("documents:pdf_preview", args=[document.pk])
    response, text = _preview_post(client, url, document.contact)
    assert response.status_code == 200
    return text


def test_the_preview_of_a_reopened_invoice_is_what_you_will_issue(client_in, green, pink):
    bare = reopen(_invoice())
    _choose(green)
    on_green = reopen(_invoice())
    _choose(pink)
    assert "PAPIER" not in _preview_of(client_in, bare)
    assert "PAPIER EEN" in _preview_of(client_in, on_green)


def test_the_ai_connection_gives_a_draft_as_the_preview(green):
    """assistants.tools.read.get_document_pdf renders the saved draft."""
    _choose(green)
    assert "PAPIER EEN" in texts(render_pdf(_draft(), preview=True))[0]


def test_a_reopened_invoice_says_so_too_before_you_issue_it_again(client_in, green):
    kept = _choose(green)
    never_issued, reopened = _draft(), reopen(_invoice())
    kept.path.unlink()
    assert GONE in client_in.get(_page_url(reopened)).content.decode()
    # This one can't be issued; the message for that comes there.
    assert GONE not in client_in.get(_page_url(never_issued)).content.decode()


def test_the_same_pdf_is_mailed_exported_and_in_the_e_invoice(client_in, green, business_settings):
    import base64
    import re

    from huismus.documents.mailing import attachment, e_invoice_attachment
    from huismus.export.bundle import _pdf

    business_settings.vat_number = "NL000099998B57"
    business_settings.save()
    _choose(green)
    address = {"address_line1": "Kade 2", "postal_code": "3511 AB", "city": "Utrecht"}
    invoice = _invoice(contact=_contact(**address))
    assert "PAPIER EEN" in texts(attachment(invoice)[1])[0]
    assert "PAPIER EEN" in texts(_pdf(invoice))[0]
    _name, xml = e_invoice_attachment(invoice, attachment(invoice))
    [inside] = re.findall(rb'mimeCode="application/pdf"[^>]*>([^<]+)<', xml)
    assert "PAPIER EEN" in texts(base64.b64decode(inside))[0]


# --- The file is gone ---


def test_nothing_is_issued_or_sent_while_the_file_is_gone(client_in, green):
    _choose(green).path.unlink()
    before = next_numbers_if_issued_today(Settings.load())
    draft, quote = _draft(), _draft(kind="quote")

    with pytest.raises(IssueError, match=CHOOSE_AGAIN):
        issue(draft)
    with pytest.raises(QuoteError, match=CHOOSE_AGAIN):
        send_quote(quote)

    assert set(Document.objects.values_list("status", "number")) == {("draft", "")}
    assert next_numbers_if_issued_today(Settings.load()) == before
    page = client_in.post(reverse("documents:issue", args=[draft.pk]), follow=True).content.decode()
    assert CHOOSE_AGAIN in page
    page = client_in.get(PAGE).content.decode()
    assert "Deze pdf staat niet meer in Huismus. Kies hem opnieuw." in page
    assert "Bekijk het met Voorbeeld-pdf" not in page
    # The same file again, and everything works.
    _save(client_in, green)
    assert issue(draft).number and send_quote(quote).number


def test_an_issued_document_says_so_and_can_still_be_mailed(client_in, green, pink):
    kept = _choose(green)
    invoice = _invoice()
    documents = [invoice, _credit_note(invoice), _quote()]
    for document in documents:
        assert GONE not in client_in.get(_page_url(document)).content.decode()
    kept.path.unlink()
    _choose(pink)

    for document in documents:
        assert GONE in client_in.get(_page_url(document)).content.decode()
        assert GONE in client_in.get(_mail_url(document)).content.decode()
        # Without one, never with the letterhead of now.
        assert "PAPIER" not in texts(render_pdf(document))[0]
    assert _post(client_in, invoice).status_code == 302 and len(mail.outbox) == 1

    # Exactly the same PDF chosen again: back.
    _choose(green)
    assert GONE not in client_in.get(_page_url(invoice)).content.decode()
    assert "PAPIER EEN" in texts(render_pdf(invoice))[0]


def test_an_older_document_says_nothing(client_in, green):
    invoice = _invoice()
    _choose(green).path.unlink()
    assert GONE not in client_in.get(_page_url(invoice)).content.decode()


@pytest.mark.parametrize("sha256", ["../../db", "a" * 63, "A" * 64, "/etc/passwd", ["x"], 5])
def test_a_sha256_from_elsewhere_never_becomes_a_path(sha256):
    document = SimpleNamespace(business_snapshot={"letterhead_sha256": sha256})
    assert letterhead.of_document(document).path is None


def test_the_copy_for_a_viewer_gets_a_new_pdf_when_the_file_is_back(green):
    from huismus.devices.copy_pdfs import name_for

    bare = _invoice()
    without = name_for(bare)
    kept = _choose(green)
    invoice = _invoice()
    with_file = name_for(invoice)
    kept.path.unlink()
    assert name_for(invoice) != with_file
    _choose(green)
    assert name_for(invoice) == with_file
    assert name_for(bare) == without


def test_the_backup_and_the_copy_take_the_folder_along(data_dir, green):
    from huismus.core.backup import administration_files

    kept = _choose(green)
    assert f"briefpapier/{kept.sha256}.pdf" in administration_files()
