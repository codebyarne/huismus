# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app for iPhone and iPad makes its own PDFs (issue #74, step 6f;
docs/plannen/74-synchroniseren.md, "6f: het plan"): HUISMUS_MAKES_PDF on,
HUISMUS_MAKES_FILES off (no Word, no auditfile, no HEIC or XML receipt).
It is then a viewer as in step 5c: the PDF at once, mailing itself, the
mail an item for the main device. Step 6b (both off) stays in
test_without_files.py."""

from datetime import date

import pytest
from django.core import mail
from django.urls import reverse

from huismus.business import smtp
from huismus.devices import items, outbox, pairing, road_documents
from huismus.documents.models import Document, EmailLog
from tests.devices.test_onderweg import key, on_viewer  # noqa: F401 (fixtures)
from tests.devices.test_onderweg_5c import YEAR, _draft, _settings, quiet  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def phone(settings):
    settings.HUISMUS_MAKES_PDF = True
    settings.HUISMUS_MAKES_FILES = False


def _fake_pdf(document):
    return b"%PDF-1.7\n% " + document.number.encode() + b"\n"


def _mail_set_up():
    smtp.set_password("geheim")
    business = _settings()
    business.smtp_provider = "gmail"
    business.smtp_host = "smtp.gmail.com"
    business.smtp_port = 587
    business.smtp_security = "starttls"
    business.smtp_username = "mus@example.invalid"
    business.save()


def test_issuing_on_the_phone_makes_the_pdf_there(on_viewer, phone):  # noqa: F811
    _settings()
    document = _draft()

    road_documents.issue_on_the_road(document, pdf=_fake_pdf)

    document.refresh_from_db()
    assert (document.status, document.number) == ("issued", f"B-{YEAR}-001")
    original = document.attachments.get(kind="original_pdf")
    assert original.file.read() == _fake_pdf(document)
    item = outbox.load(outbox.entries()[0])
    assert items.files_of(item) == [(f"B-{YEAR}-001.pdf", _fake_pdf(document))]
    # Not the states of step 6b.
    assert road_documents.without_files_state(document) is None


def test_a_pdf_that_fails_leaves_no_issued_invoice_without_one(on_viewer, phone):  # noqa: F811
    _settings()
    document = _draft()

    def broken(document):
        raise OSError("Pango")

    with pytest.raises(OSError):
        road_documents.issue_on_the_road(document, pdf=broken)

    document.refresh_from_db()
    assert (document.status, document.number) == ("draft", "")
    assert not document.attachments.exists() and outbox.entries() == []


def test_mailen_on_the_phone_sends_it_itself(
    on_viewer,  # noqa: F811
    phone,
    quiet,  # noqa: F811
    client,
    admin_user,
):
    _settings()
    _mail_set_up()
    document = _draft()
    road_documents.issue_on_the_road(document, pdf=_fake_pdf)
    client.force_login(admin_user)

    page = client.get(reverse("documents:mail", args=[document.pk])).content.decode()
    assert "maakt de pdf en verstuurt deze mail" not in page
    response = client.post(
        reverse("documents:mail", args=[document.pk]),
        {"to": "sanne@example.invalid", "subject": "Factuur", "body": "Hoi"},
    )

    assert response.status_code == 302
    assert len(mail.outbox) == 1
    assert mail.outbox[0].attachments[0][0] == f"B-{YEAR}-001.pdf"
    assert EmailLog.objects.get().succeeded
    kinds = [outbox.load(entry)["kind"] for entry in outbox.entries()]
    assert items.MAIL in kinds and items.MAIL_REQUEST not in kinds


def test_offline_mailen_waits_as_on_any_viewer(on_viewer, phone, quiet, client, admin_user):  # noqa: F811
    from huismus.devices import state as device_state

    _settings()
    _mail_set_up()
    document = _draft()
    road_documents.issue_on_the_road(document, pdf=_fake_pdf)
    device_state.update(offline=True)
    client.force_login(admin_user)

    response = client.post(
        reverse("documents:mail", args=[document.pk]),
        {"to": "sanne@example.invalid", "subject": "Factuur", "body": "Hoi"},
    )

    assert response.status_code == 200
    assert "Je mailt hem zodra je internet hebt." in response.content.decode()
    assert mail.outbox == [] and not EmailLog.objects.exists()


def test_the_pdf_and_the_states_are_those_of_home(on_viewer, phone, client, admin_user):  # noqa: F811
    _settings()
    document = _draft()
    road_documents.issue_on_the_road(document, pdf=_fake_pdf)
    client.force_login(admin_user)

    page = client.get(reverse("documents:edit", args=[document.pk])).content.decode()

    assert reverse("documents:pdf_page", args=[document.pk]) in page
    assert "De pdf maakt je hoofdapparaat" not in page
    assert reverse("documents:mail", args=[document.pk]) in page


def test_an_invoice_of_home_without_pdf_is_made_from_its_snapshot(
    on_viewer,  # noqa: F811
    phone,
    client,
    admin_user,
):
    """Invariant 4: from the snapshot, with the current logo only when the
    snapshot has none (documents.pdf.logo_of)."""
    import base64
    import io

    from django.core.files.base import ContentFile
    from PIL import Image

    business = _settings()
    image = io.BytesIO()
    Image.new("RGB", (40, 20), (27, 106, 201)).save(image, "PNG")
    logo = base64.b64encode(image.getvalue()).decode()

    def issued(number, snapshot):
        return Document.objects.create(
            kind="invoice",
            status="issued",
            number=number,
            issue_date=date(YEAR, 11, 30),
            business_snapshot={"name": "Studio Mus Toen", **snapshot},
        )

    def pdf_of(document):
        assert client.get(reverse("documents:pdf_page", args=[document.pk])).status_code == 200
        response = client.get(reverse("documents:pdf", args=[document.pk]))
        content = b"".join(response.streaming_content) if response.streaming else response.content
        assert content[:5] == b"%PDF-"
        return content

    without_logo = issued("2026-014", {"logo_base64": None})
    with_logo = issued("2026-015", {"logo_base64": logo, "logo_content_type": "image/png"})
    client.force_login(admin_user)

    assert b"/Subtype /Image" not in pdf_of(without_logo)
    assert b"/Subtype /Image" in pdf_of(with_logo)  # its own logo
    business.logo.save("logo.png", ContentFile(image.getvalue()), save=True)
    assert b"/Subtype /Image" in pdf_of(without_logo)  # the current one, as at home


def test_the_preview_of_a_draft_is_the_pdf(on_viewer, phone, client, admin_user):  # noqa: F811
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

    assert response["Content-Type"] == "application/pdf"


def test_the_report_pdf_is_there_and_word_and_auditfile_are_not(
    on_viewer,  # noqa: F811
    phone,
    client,
    admin_user,
):
    _settings()
    client.force_login(admin_user)

    page = client.get(reverse("reports:profit_and_loss")).content.decode()
    assert reverse("reports:profit_and_loss_pdf") in page
    assert client.get(reverse("reports:profit_and_loss_pdf")).status_code == 200
    assert client.get(reverse("business:export_zip")).status_code == 404


@pytest.mark.parametrize("name", ["bon.heic", "factuur.xml"])
def test_still_no_heic_or_xml_receipt(phone, name):
    from django.core.exceptions import ValidationError
    from django.core.files.uploadedfile import SimpleUploadedFile

    from huismus.expenses.receipts import validate_receipt

    with pytest.raises(ValidationError, match="Kies een PDF-, PNG- of JPG-bestand."):
        validate_receipt(SimpleUploadedFile(name, b"<x/>"))


def test_last_seen_says_it_makes_pdfs_so_home_puts_none_in_the_copy(phone, tmp_path):
    """Product-owner agent 2026-12-07, 3: devices-pdf/ stays empty."""
    from huismus.devices.copy import new_identity
    from huismus.devices.store import FolderStore

    store = FolderStore(tmp_path)
    identity = new_identity()

    pairing.say_seen(store, "B", identity)

    assert not pairing.makes_no_pdf(store, "B", identity)
