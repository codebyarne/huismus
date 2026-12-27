# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A viewer that makes no files (issue #74, step 6b): the app for iPhone
and iPad had no WeasyPrint and no lxml (HUISMUS_MAKES_PDF and _FILES off;
since step 6f it makes its own PDFs, test_pdf_on_the_phone.py). Its main
device makes the PDFs, puts them in the copy, and mails what it asks
(docs/plannen/74-synchroniseren.md, "Stap 6b"; design ronde-74-ipad;
product-owner agent 2026-12-01 and 2026-12-03)."""

import uuid
from datetime import date

import pytest
from django.core import mail
from django.urls import reverse

from huismus.business import smtp, terms
from huismus.devices import copy_pdfs, intake, items, outbox, road_documents
from huismus.devices.models import Device, RoadItem
from huismus.documents.models import Document, EmailLog
from tests.devices.test_onderweg import key, on_viewer  # noqa: F401 (fixtures)
from tests.devices.test_onderweg_5c import (  # noqa: F401
    YEAR,
    _draft,
    _road_invoice,
    _settings,
    main,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def no_files(settings):
    settings.HUISMUS_MAKES_PDF = False
    settings.HUISMUS_MAKES_FILES = False


@pytest.fixture
def mail_set_up():
    smtp.set_password("geheim")
    settings = _settings()
    settings.smtp_provider = "gmail"
    settings.smtp_host = "smtp.gmail.com"
    settings.smtp_port = 587
    settings.smtp_security = "starttls"
    settings.smtp_username = "mus@example.invalid"
    settings.save()
    return settings


def _never(document):
    raise AssertionError("a viewer without files makes no PDF")


def _fake_pdf(document):
    return b"%PDF-1.7\n% " + document.number.encode() + b"\n"


# -- On the viewer ----------------------------------------------------------------------


def test_issuing_on_the_road_without_files_makes_no_pdf(on_viewer, no_files):  # noqa: F811
    _settings()
    document = _draft()

    road_documents.issue_on_the_road(document, pdf=_never)

    document.refresh_from_db()
    assert (document.status, document.number) == ("issued", f"B-{YEAR}-001")
    assert not document.attachments.exists()
    item = outbox.load(outbox.entries()[0])
    assert items.files_of(item) == []


def test_mailen_becomes_a_request_also_offline(
    on_viewer,  # noqa: F811
    no_files,
    client,
    admin_user,
    monkeypatch,
):
    from huismus.devices import state as device_state
    from huismus.devices import sync

    _settings()
    smtp.set_password("geheim")
    settings = _settings()
    settings.smtp_provider, settings.smtp_host = "gmail", "smtp.gmail.com"
    settings.save()
    document = _draft()
    road_documents.issue_on_the_road(document, pdf=_never)
    device_state.update(offline=True)
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)
    client.force_login(admin_user)

    page = client.get(reverse("documents:mail", args=[document.pk]))
    assert "maakt de pdf en verstuurt deze mail" in page.content.decode()
    response = client.post(
        reverse("documents:mail", args=[document.pk]),
        {"to": "sanne@example.invalid", "subject": "Factuur", "body": "Hoi"},
    )

    assert response.status_code == 302
    assert mail.outbox == [] and not EmailLog.objects.exists()
    request = [outbox.load(e) for e in outbox.entries() if outbox.load(e)["kind"] == "mail_request"]
    assert len(request) == 1
    body = items.body(request[0])
    assert body["to"] == ["sanne@example.invalid"]
    assert body["document"] == {"item": str(document.onderweg_id), "name": f"Factuur B-{YEAR}-001"}
    assert outbox.mail_asked(document)
    # Stand 3 (P04): no second Mailen while it waits.
    page = client.get(reverse("documents:edit", args=[document.pk])).content.decode()
    assert "mailt hem zodra hij de pdf heeft gemaakt" in page
    assert reverse("documents:mail", args=[document.pk]) not in page
    assert "De pdf maakt je hoofdapparaat, Huismus thuis." in page


def test_the_pdf_comes_from_the_copy(on_viewer, no_files, client, admin_user, settings):  # noqa: F811
    from pathlib import Path

    _settings()
    document = Document.objects.create(
        kind="invoice", status="issued", number="2026-014", issue_date=date(YEAR, 11, 30)
    )
    client.force_login(admin_user)
    page = client.get(reverse("documents:edit", args=[document.pk])).content.decode()
    # Stand 2 / punt A: no PDF button yet, the sentence in its place.
    assert reverse("documents:pdf_page", args=[document.pk]) not in page
    assert "De pdf maakt je hoofdapparaat" in page
    assert client.get(reverse("documents:pdf", args=[document.pk])).status_code == 404

    folder = Path(settings.DATA_DIR) / copy_pdfs.FOLDER
    folder.mkdir()
    (folder / copy_pdfs.name_for(document)).write_bytes(b"%PDF-1.7\n% thuis\n")

    page = client.get(reverse("documents:edit", args=[document.pk])).content.decode()
    assert reverse("documents:pdf_page", args=[document.pk]) in page
    response = client.get(reverse("documents:pdf", args=[document.pk]))
    assert b"".join(response.streaming_content) == b"%PDF-1.7\n% thuis\n"
    assert client.get(reverse("documents:pdf_page", args=[document.pk])).status_code == 200


def test_a_failed_mail_says_where_with_opnieuw_mailen(on_viewer, no_files, client, admin_user):  # noqa: F811
    _settings()
    document = Document.objects.create(
        kind="invoice", status="issued", number="2026-014", issue_date=date(YEAR, 11, 30)
    )
    EmailLog.objects.create(
        document=document,
        to="sanne@example.invalid",
        succeeded=False,
        error="(535, b'auth failed')",
    )
    client.force_login(admin_user)

    page = client.get(reverse("documents:edit", args=[document.pk])).content.decode()

    assert "Mailen is niet gelukt op je hoofdapparaat, Huismus thuis." in page
    assert "Opnieuw mailen" in page


def test_the_preview_of_a_draft_is_a_page(on_viewer, no_files, client, admin_user):  # noqa: F811
    from huismus.contacts.models import Contact
    from tests.documents.test_views import _document_form_data, _line_formset_data

    _settings()
    client.force_login(admin_user)
    contact = Contact.objects.create(company_name="Café De Zwaluw")
    data = {
        **_document_form_data(contact=contact.pk),
        **_line_formset_data(
            one={
                "description": "Fotografie",
                "quantity": "1",
                "unit_price_cents": "350.00",
                "tax_rate_bp": "2100",
            }
        ),
    }
    response = client.post(reverse("documents:pdf_preview_new"), data)

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    page = response.content.decode()
    assert "Zo ziet hij er ongeveer uit. De pdf maakt je hoofdapparaat, Huismus thuis." in page
    # The invoice is the frame's own page, whole (verify-e2e: it broke off
    # at its first quote and the frame stayed empty).
    from html.parser import HTMLParser

    class Frame(HTMLParser):
        srcdoc = ""

        def handle_starttag(self, tag, attrs):
            if tag == "iframe":
                Frame.srcdoc = dict(attrs).get("srcdoc", "")

    Frame().feed(page)
    assert Frame.srcdoc.startswith("<!") and "Fotografie" in Frame.srcdoc
    assert Frame.srcdoc.rstrip().endswith("</html>")


def test_what_needs_files_answers_404(on_viewer, no_files, client, admin_user):  # noqa: F811
    _settings()
    document = Document.objects.create(kind="invoice", status="issued", number="2026-014")
    client.force_login(admin_user)

    assert client.get(reverse("documents:e_invoice", args=[document.pk])).status_code == 404
    assert client.get(reverse("reports:profit_and_loss_pdf")).status_code == 404
    page = client.get(reverse("reports:profit_and_loss")).content.decode()
    assert reverse("reports:profit_and_loss_pdf") not in page


@pytest.mark.parametrize("name", ["bon.heic", "factuur.xml"])
def test_no_heic_or_xml_receipt(no_files, name):
    from django.core.exceptions import ValidationError
    from django.core.files.uploadedfile import SimpleUploadedFile

    from huismus.expenses.receipts import validate_receipt

    with pytest.raises(ValidationError, match="Kies een PDF-, PNG- of JPG-bestand."):
        validate_receipt(SimpleUploadedFile(name, b"<x/>"))


def test_never_a_main_device(data_dir, no_files, client, admin_user):
    """Not linked yet: only linking (requirement 7)."""
    client.force_login(admin_user)

    for name in ("onboarding_start", "business:backups_restore", "imports:upload"):
        response = client.get(reverse(name))
        assert response.status_code == 302 and response.url == reverse("devices:pair"), name
    # The welcome with only linking (design K00 in the app, step 6c).
    page = client.get(reverse("home")).content.decode()
    assert 'id="koppelen-app"' in page
    assert reverse("onboarding_start") not in page and reverse("imports:upload") not in page
    assert client.get(reverse("devices:pair")).status_code in (200, 302)


def test_unlinked_it_restores_no_backup(on_viewer, no_files, client, admin_user):  # noqa: F811
    from huismus.devices import state as device_state

    device_state.update(unlinked=True)
    client.force_login(admin_user)

    response = client.get(reverse("business:backups_restore"))

    assert response.status_code == 302 and response.url == reverse("devices:unlinked")


# -- On the main device -----------------------------------------------------------------


def _without_pdf_linked():
    Device.objects.create(letter="B", name="iPad")
    copy_pdfs.remember_viewers({"B"})


def test_no_pdfs_while_no_viewer_needs_them(main):  # noqa: F811
    Document.objects.create(kind="invoice", status="issued", number="2026-001")

    assert copy_pdfs.make_missing(render=_fake_pdf) == 0
    assert copy_pdfs.files() == {}


def test_the_pdfs_go_in_the_copy_once_per_version(main):  # noqa: F811
    _without_pdf_linked()
    # A sent quote: it can change after sending, an issued invoice only by
    # "Toch bewerken" and issuing again (both a new version).
    document = Document.objects.create(kind="quote", status="sent", number="OFF-2026-001")
    Document.objects.create(kind="invoice", status="draft")

    assert copy_pdfs.make_missing(render=_fake_pdf) == 1
    assert copy_pdfs.make_missing(render=_fake_pdf) == 0
    [(path, file)] = copy_pdfs.files().items()
    assert path == f"{copy_pdfs.FOLDER}/{copy_pdfs.name_for(document)}"
    assert file.read_bytes() == b"%PDF-1.7\n% OFF-2026-001\n"

    # Another version ("Toch bewerken" and issued again): a new one, the old goes.
    Document.objects.filter(pk=document.pk).update(
        updated_at=document.updated_at.replace(year=2030)
    )
    document.refresh_from_db()
    assert copy_pdfs.make_missing(render=_fake_pdf) == 1
    assert list(copy_pdfs.files()) == [f"{copy_pdfs.FOLDER}/{copy_pdfs.name_for(document)}"]


def test_a_new_logo_makes_a_new_pdf_only_without_a_logo_of_its_own(main, monkeypatch):  # noqa: F811
    from huismus.documents import pdf

    own = Document.objects.create(
        kind="invoice", status="issued", number="1", business_snapshot={"logo_base64": "AAA"}
    )
    bare = Document.objects.create(kind="invoice", status="issued", number="2")
    before = (copy_pdfs.name_for(own), copy_pdfs.name_for(bare))
    monkeypatch.setattr(pdf, "business_snapshot", lambda settings: {"logo_base64": "QkJC"})

    assert copy_pdfs.name_for(own) == before[0]
    assert copy_pdfs.name_for(bare) != before[1]


def test_at_most_per_round_newest_first_but_the_road_goes_first(main):  # noqa: F811
    _without_pdf_linked()
    old = [
        Document.objects.create(
            kind="invoice", status="issued", number=f"2025-{n:03d}", issue_date=date(2025, 1, n)
        )
        for n in range(1, 6)
    ]
    road = Document.objects.create(
        kind="invoice",
        status="issued",
        number=f"B-{YEAR}-001",
        issue_date=date(2024, 1, 1),
        onderweg_id=uuid.uuid4(),
    )

    copy_pdfs.make_missing(per_round=2, render=_fake_pdf)

    made = {path.rsplit("/", 1)[1] for path in copy_pdfs.files()}
    assert made == {copy_pdfs.name_for(d) for d in (road, old[4], old[3])}


def test_no_viewer_without_pdf_any_more_the_folder_empties(main):  # noqa: F811
    _without_pdf_linked()
    Document.objects.create(kind="invoice", status="issued", number="2026-001")
    copy_pdfs.make_missing(render=_fake_pdf)
    Device.objects.filter(letter="B").update(unlinked_at="2026-12-03T10:00:00Z")

    copy_pdfs.make_missing(render=_fake_pdf)

    assert copy_pdfs.files() == {}


def test_a_copy_pdf_is_a_path_of_the_copy():
    from huismus.devices import copy

    copy.check_path(f"{copy_pdfs.FOLDER}/12-{'a' * 20}.pdf")
    for path in (f"{copy_pdfs.FOLDER}/geheim.txt", "devices.json", f"{copy_pdfs.FOLDER}/x/1.pdf"):
        with pytest.raises(copy.CopyError):
            copy.check_path(path)


def test_an_invoice_without_pdf_is_taken_in(main):  # noqa: F811
    item = _road_invoice(main)
    item["files"] = []

    row = intake.take_in(item)

    document = Document.objects.get(onderweg_id=item["id"])
    assert row.state == RoadItem.TAKEN and not document.attachments.exists()


def _request(document_ref, **fields):
    return {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": items.MAIL_REQUEST,
        "letter": "B",
        "seq": 2,
        "made_at": "2026-12-03T14:05:00+00:00",
        "migrations": items._migrations(),
        items.MAIL_REQUEST: {
            "to": ["sanne@example.invalid"],
            "subject": "Factuur",
            "body": "Hoi Sanne",
            "bcc_self": False,
            "e_invoice": False,
            "document": document_ref,
            **fields,
        },
    }


@pytest.mark.parametrize("kor", [False, True])
def test_the_main_device_mails_what_the_viewer_asked_once(main, mail_set_up, monkeypatch, kor):  # noqa: F811
    from huismus.documents import mailing

    if kor:
        mail_set_up.kor_enabled = True
        mail_set_up.kor_text = "Vrijgesteld van btw (KOR)."
        mail_set_up.save()
    rendered = []
    monkeypatch.setattr(mailing, "render_pdf", lambda d: rendered.append(d) or _fake_pdf(d))
    invoice = _road_invoice(main)
    invoice["files"] = []
    request = _request({"item": invoice["id"], "name": f"Factuur B-{YEAR}-003"})

    assert intake.take_in(request) is None  # its document isn't read yet
    intake.take_in(invoice)
    row = intake.take_in(request)

    log = EmailLog.objects.get(onderweg_id=request["id"])
    assert row.email == log and log.succeeded and log.to == "sanne@example.invalid"
    [sent] = mail.outbox
    assert sent.attachments[0][1] == _fake_pdf(log.document)
    # Made from the document's snapshots, not from the settings here.
    assert rendered[0].business_snapshot == {"business_name": "Studio Mus"}
    assert intake.take_in(request) is None
    assert len(mail.outbox) == 1


def _quote_with(main):  # noqa: F811
    return Document.objects.create(
        kind="quote", status="sent", number="OFF-2026-014", contact=main, contact_snapshot={}
    )


def test_a_request_sends_exactly_the_terms_it_names_or_nothing(
    main,  # noqa: F811
    mail_set_up,
    monkeypatch,
):
    # SPEC.md M55: the viewer named a PDF from its copy.
    from huismus.documents import mailing

    monkeypatch.setattr(mailing, "render_pdf", _fake_pdf)
    quote = _quote_with(main)
    ref = {"id": quote.pk, "name": "Offerte OFF-2026-014"}
    kept = terms.store("Voorwaarden.pdf", b"%PDF-1.4 van het hoofdapparaat")

    intake.take_in(_request(ref, terms={"name": kept.name, "sha256": kept.sha256}))
    assert mail.outbox[0].attachments[1][:2] == ("Voorwaarden.pdf", kept.read())

    # A name can't break a header of the mail.
    intake.take_in(_request(ref, terms={"name": "a\r\nBcc: x.pdf", "sha256": kept.sha256}))
    assert mail.outbox.pop().attachments[1][0] == "aBcc: x.pdf"

    # An older viewer names none.
    intake.take_in(_request(ref))
    assert len(mail.outbox[1].attachments) == 1

    for sha256 in ("0" * 64, "../../db"):
        intake.take_in(_request(ref, terms={"name": "Weg.pdf", "sha256": sha256}))
    assert len(mail.outbox) == 2
    assert quote.emails.filter(succeeded=False, terms_name="Weg.pdf").count() == 2


def test_a_request_carries_the_choice_for_the_accept_line(main, mail_set_up, monkeypatch):  # noqa: F811
    # #559. An older viewer never showed the tick: its request adds no line.
    from huismus.documents import mailing

    monkeypatch.setattr(mailing, "render_pdf", _fake_pdf)
    quote = _quote_with(main)
    ref = {"id": quote.pk, "name": "Offerte OFF-2026-014"}

    intake.take_in(_request(ref, accept_link=True))
    intake.take_in(_request(ref, accept_link=False))
    intake.take_in(_request(ref))

    assert ["Akkoord met deze offerte?" in sent.body for sent in mail.outbox] == [
        True,
        False,
        False,
    ]


def test_a_viewer_offers_the_terms_only_with_the_pdf_in_its_copy(
    on_viewer,  # noqa: F811
    no_files,
    client,
    admin_user,
    monkeypatch,
):
    from huismus.devices import sync

    settings = _settings()
    smtp.set_password("geheim")
    settings.smtp_provider, settings.smtp_host = "gmail", "smtp.gmail.com"
    kept = terms.store("Voorwaarden.pdf", b"%PDF-1.4 kopie")
    settings.terms_name, settings.terms_sha256 = kept.name, kept.sha256
    settings.save()
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)
    client.force_login(admin_user)
    quote = _quote_with(None)
    address = reverse("quotes:mail", args=[quote.pk])
    kept = terms.current()

    assert "Voorwaarden.pdf" in client.get(address).content.decode()
    fields = {"to": "sanne@example.invalid", "subject": "Offerte", "body": "Hoi", "terms": "on"}
    fields["accept_link"] = "on"
    assert client.post(address, fields).status_code == 302
    [request] = [outbox.load(e) for e in outbox.entries()]
    assert items.body(request)["terms"] == {"name": kept.name, "sha256": kept.sha256}
    assert items.body(request)["accept_link"] is True

    kept.path.unlink()
    assert "Voorwaarden.pdf" not in client.get(address).content.decode()


def test_a_request_that_fails_is_logged_and_tried_once(main, mail_set_up, monkeypatch):  # noqa: F811
    from huismus.documents import mailing

    monkeypatch.setattr(mailing, "render_pdf", _fake_pdf)

    def refuse(*args, **kwargs):
        raise OSError("weg")

    monkeypatch.setattr(mailing.mail.EmailMessage, "send", refuse)
    document = Document.objects.create(
        kind="invoice", status="issued", number="2026-014", contact=main
    )

    intake.take_in(_request({"id": document.pk, "name": "Factuur 2026-014"}))

    log = document.emails.get()
    assert not log.succeeded and log.error


def test_a_request_with_a_wrong_address_waits(main, mail_set_up):  # noqa: F811
    document = Document.objects.create(
        kind="invoice", status="issued", number="2026-014", contact=main
    )

    row = intake.take_in(_request({"id": document.pk, "name": "Factuur 2026-014"}, to=["nee"]))

    assert row.state == RoadItem.WAITING and not EmailLog.objects.exists()


def test_a_request_is_taken_in_before_it_is_sent_never_twice(main, mail_set_up, monkeypatch):  # noqa: F811
    """Review: a round cut off while mailing never mails it again."""
    from huismus.documents import mailing

    document = Document.objects.create(
        kind="invoice", status="issued", number="2026-014", contact=main
    )
    request = _request({"id": document.pk, "name": "Factuur 2026-014"})

    def cut_off(*args, **kwargs):
        raise RuntimeError("stroom weg")

    monkeypatch.setattr(mailing, "send_document", cut_off)
    intake.take_in(request)  # logged, not raised

    assert RoadItem.objects.filter(item_id=request["id"]).exists()
    assert not EmailLog.objects.exists()
    assert intake.take_in(request) is None


def test_versturen_twice_is_one_request(on_viewer, no_files, client, admin_user, monkeypatch):  # noqa: F811
    from huismus.devices import sync

    mail_settings = _settings()
    smtp.set_password("geheim")
    mail_settings.smtp_provider, mail_settings.smtp_host = "gmail", "smtp.gmail.com"
    mail_settings.save()
    document = _draft()
    road_documents.issue_on_the_road(document, pdf=_never)
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)
    client.force_login(admin_user)
    data = {"to": "sanne@example.invalid", "subject": "Factuur", "body": "Hoi"}

    client.post(reverse("documents:mail", args=[document.pk]), data)
    client.post(reverse("documents:mail", args=[document.pk]), data)

    kinds = [outbox.load(entry)["kind"] for entry in outbox.entries()]
    assert kinds.count(items.MAIL_REQUEST) == 1
