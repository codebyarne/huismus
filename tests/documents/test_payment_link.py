# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Your own payment link on an invoice (#375, SPEC.md M37): one in
Instellingen, or one per invoice that wins. It goes on the PDF as a link and
a QR code, and into the mail. An issued invoice keeps the link from its
snapshot; a credit note and a quote never get one."""

import pytest
from django.core.exceptions import ValidationError

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.core.validators import validate_payment_link
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.payment_link import payment_link_for, qr_code

from .test_pdf import _configure_settings

pytestmark = pytest.mark.django_db

SETTINGS_LINK = "https://betalen.example/huismus-demo"
OWN_LINK = "https://betaalverzoek.example/abc123?bedrag=121,00"


def _draft(kind="invoice", **fields):
    _configure_settings()
    contact = Contact.objects.create(company_name="Klant BV")
    document = Document.objects.create(kind=kind, status="draft", contact=contact, **fields)
    DocumentLine.objects.create(document=document, description="Uren", unit_price_cents=10000)
    return document


def _set_settings_link(link):
    settings = Settings.load()
    settings.payment_link = link
    settings.save()


@pytest.mark.parametrize(
    "link",
    ["https://betalen.example/x", "https://bank.example/pay?amount=12,50&ref=2026-001"],
)
def test_a_https_link_is_a_payment_link(link):
    validate_payment_link(link)


@pytest.mark.parametrize(
    "link",
    [
        "http://betalen.example/x",
        "javascript:alert(1)",
        "betalen.example/x",
        "ftp://betalen.example/x",
        "https://",
        "https://betalen example/x",
    ],
)
def test_anything_else_is_refused(link):
    with pytest.raises(ValidationError):
        validate_payment_link(link)


def test_an_issued_invoice_takes_the_link_from_the_settings():
    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft())
    assert invoice.business_snapshot["payment_link"] == SETTINGS_LINK
    assert payment_link_for(invoice) == SETTINGS_LINK


def test_the_invoices_own_link_wins():
    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft(payment_link=OWN_LINK))
    assert payment_link_for(invoice) == OWN_LINK


def test_without_any_link_there_is_none():
    assert payment_link_for(issue(_draft())) == ""


def test_changing_the_settings_later_does_not_change_an_issued_invoice():
    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft())
    _set_settings_link("https://anders.example/nieuw")
    invoice.refresh_from_db()
    assert payment_link_for(invoice) == SETTINGS_LINK


def test_an_invoice_issued_before_this_feature_has_no_link():
    # A snapshot from before #375 has no "payment_link" key: the invoice
    # stays as it was issued, also once a link is in the settings.
    _set_settings_link(SETTINGS_LINK)
    invoice = Document(kind="invoice", status="issued", business_snapshot={"iban": "NL00"})
    assert payment_link_for(invoice) == ""


@pytest.mark.parametrize("kind", ["credit_note", "quote"])
def test_a_credit_note_or_quote_never_has_a_link(kind):
    _set_settings_link(SETTINGS_LINK)
    document = _draft(kind=kind, payment_link=OWN_LINK)
    document.business_snapshot = {"payment_link": SETTINGS_LINK}
    assert payment_link_for(document) == ""


def test_the_qr_code_is_an_svg_of_25_mm():
    code = qr_code(SETTINGS_LINK)
    assert code.svg.startswith("data:image/svg+xml")
    assert code.width_mm == 25
    # No white box on the user's letterhead (M56).
    assert "fff" not in code.svg.lower()


def test_a_long_link_makes_the_code_bigger_not_finer():
    long_link = "https://betaal.example/" + "a" * (500 - len("https://betaal.example/"))
    code = qr_code(long_link)
    import segno

    modules, _ = segno.make(long_link, error="m").symbol_size(border=4)
    assert code.width_mm / modules >= 0.4
    assert code.width_mm > 25


def _pdf(document):
    from huismus.documents.pdf import render_pdf

    return render_pdf(document)


def _link_targets(pdf_bytes):
    from io import BytesIO

    from pypdf import PdfReader

    targets = []
    for page in PdfReader(BytesIO(pdf_bytes)).pages:
        for annotation in page.get("/Annots") or []:
            action = annotation.get_object().get("/A")
            if action and action.get("/URI"):
                targets.append(action["/URI"])
    return targets


def test_the_pdf_shows_the_link_under_the_totals():
    from .test_pdf import _pdf_text

    _set_settings_link(SETTINGS_LINK)
    pdf = _pdf(issue(_draft()))
    text = _pdf_text(pdf)
    assert "Betalen kan ook met de QR-code of met deze link:" in text
    assert SETTINGS_LINK in text
    assert SETTINGS_LINK in _link_targets(pdf)


def test_the_pdf_in_english():
    from .test_pdf import _pdf_text

    _set_settings_link(SETTINGS_LINK)
    text = _pdf_text(_pdf(issue(_draft(language="en"))))
    assert "You can also pay with the QR code or this link:" in text


def test_without_a_link_the_pdf_has_the_code_with_the_iban_instead():
    from .test_pdf import _pdf_text

    pdf = _pdf(issue(_draft()))
    text = _pdf_text(pdf)
    assert "Betalen kan ook met de QR-code of met deze link" not in text
    assert "Betalen kan ook met deze QR-code." in text
    assert _link_targets(pdf) == []


def test_without_a_link_or_an_iban_the_pdf_has_no_block():
    from .test_pdf import _pdf_text

    _configure_settings()
    settings = Settings.load()
    Settings.objects.filter(pk=settings.pk).update(iban="")
    contact = Contact.objects.create(company_name="Klant BV")
    document = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=document, description="Uren", unit_price_cents=100)
    assert "Betalen kan ook" not in _pdf_text(_pdf(issue(document)))


def test_a_credit_note_has_no_block():
    from huismus.documents.drafts import create_credit_note

    from .test_pdf import _pdf_text

    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft())
    credit_note = issue(
        create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    )
    assert "Betalen kan ook" not in _pdf_text(_pdf(credit_note))


def test_a_link_of_500_characters_fits_on_the_page():
    from io import BytesIO

    from pypdf import PdfReader

    long_link = "https://betaal.example/" + "a" * (500 - len("https://betaal.example/"))
    pdf = _pdf(issue(_draft(payment_link=long_link)))
    assert len(PdfReader(BytesIO(pdf)).pages) == 1
    assert long_link in _link_targets(pdf)


def test_the_invoice_mail_has_the_link_on_a_line_of_its_own():
    from huismus.documents.mailing import default_message

    _set_settings_link(SETTINGS_LINK)
    _subject, body = default_message(issue(_draft()))
    assert f"\nBetalen kan ook met deze link: {SETTINGS_LINK}\n" in body


def test_without_a_link_the_mail_line_is_left_out():
    from huismus.documents.mailing import default_message

    _subject, body = default_message(issue(_draft()))
    assert "Betalen kan ook" not in body
    assert "\n\n\n" not in body


def test_a_credit_note_mail_has_no_link():
    from huismus.documents.drafts import create_credit_note
    from huismus.documents.mailing import default_message

    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft())
    credit_note = issue(
        create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    )
    _subject, body = default_message(credit_note)
    assert "Betalen kan ook" not in body


def _paid_part(invoice):
    import datetime

    from huismus.documents.models import Payment

    Payment.objects.create(document=invoice, paid_on=datetime.date(2026, 1, 2), amount_cents=1000)
    return Document.objects.with_payment_totals().get(pk=invoice.pk)


def test_a_reminder_has_the_link():
    from huismus.documents.mailing import default_message

    invoice = issue(_draft(payment_link=OWN_LINK))
    _subject, body = default_message(
        Document.objects.with_payment_totals().get(pk=invoice.pk), reminder=True
    )
    assert (
        f"In de bijlage vind je de factuur.\nBetalen kan ook met deze link: {OWN_LINK}\n\n" in body
    )


def test_a_reminder_after_a_part_payment_leaves_out_the_invoices_own_link():
    from huismus.documents.mailing import default_message

    invoice = _paid_part(issue(_draft(payment_link=OWN_LINK)))
    _subject, body = default_message(invoice, reminder=True)
    assert "Betalen kan ook" not in body


def test_a_reminder_after_a_part_payment_keeps_the_standard_link():
    from huismus.documents.mailing import default_message

    _set_settings_link(SETTINGS_LINK)
    invoice = _paid_part(issue(_draft()))
    _subject, body = default_message(invoice, reminder=True)
    assert f"Betalen kan ook met deze link: {SETTINGS_LINK}" in body


def test_betaallink_is_a_placeholder_for_an_invoice_and_a_reminder_only():
    from huismus.documents.mail_texts import unknown_placeholders

    assert unknown_placeholders("{betaallink}", "invoice") == []
    assert unknown_placeholders("{betaallink}", "reminder") == []
    assert unknown_placeholders("{betaallink}", "quote") == ["{betaallink}"]
    assert unknown_placeholders("{betaallink}", "credit_note") == ["{betaallink}"]


def _editor_form(draft, **fields):
    return {
        "contact": draft.contact.pk,
        "attention_contact": draft.contact.pk,
        "language": "nl",
        "currency": "EUR",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-description": "Uren",
        "lines-0-quantity": "1",
        "lines-0-unit_price_cents": "100.00",
        "lines-0-tax_rate_bp": "0",
        **fields,
    }


@pytest.fixture
def logged_in(client):
    from django.contrib.auth import get_user_model

    client.force_login(get_user_model().objects.create_user(username="f", password="s3cret-pass"))
    return client


def test_the_editor_saves_the_invoices_own_link(logged_in):
    from django.urls import reverse

    draft = _draft()
    logged_in.post(
        reverse("documents:edit", args=[draft.pk]), _editor_form(draft, payment_link=OWN_LINK)
    )
    draft.refresh_from_db()
    assert draft.payment_link == OWN_LINK


def test_the_editor_refuses_a_link_without_https(logged_in):
    from django.urls import reverse

    draft = _draft()
    response = logged_in.post(
        reverse("documents:edit", args=[draft.pk]),
        _editor_form(draft, payment_link="http://betalen.example/x"),
    )
    assert "Een betaallink begint met https://." in response.content.decode()
    draft.refresh_from_db()
    assert draft.payment_link == ""


def test_the_editor_completes_a_link_typed_without_https(logged_in):
    from django.urls import reverse

    draft = _draft()
    logged_in.post(
        reverse("documents:edit", args=[draft.pk]),
        _editor_form(draft, payment_link="betalen.example/x"),
    )
    draft.refresh_from_db()
    assert draft.payment_link == "https://betalen.example/x"


def test_the_editor_names_the_standard_link_only_when_there_is_one(logged_in):
    from django.urls import reverse

    draft = _draft()
    url = reverse("documents:edit", args=[draft.pk])
    assert "leeg: je vaste betaallink" not in logged_in.get(url).content.decode()
    _set_settings_link(SETTINGS_LINK)
    assert "leeg: je vaste betaallink" in logged_in.get(url).content.decode()


def test_a_credit_note_has_no_payment_link_field(logged_in):
    from django.urls import reverse

    from huismus.documents.drafts import create_credit_note

    invoice = issue(_draft())
    credit_note = create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    page = logged_in.get(reverse("documents:edit", args=[credit_note.pk])).content.decode()
    assert 'name="payment_link"' not in page


def test_the_invoice_page_shows_the_link(logged_in):
    from django.urls import reverse

    invoice = issue(_draft(payment_link=OWN_LINK))
    page = logged_in.get(reverse("documents:edit", args=[invoice.pk])).content.decode()
    assert "Betaallink" in page
    assert "https://betaalverzoek.example/abc123" in page


def test_the_settings_save_the_link(logged_in):
    from django.urls import reverse

    from tests.business.test_views import _valid_form_data

    url = reverse("business:topic", args=["facturen"])
    assert 'name="payment_link"' in logged_in.get(url).content.decode()
    logged_in.post(url, _valid_form_data(payment_link=SETTINGS_LINK))
    assert Settings.load().payment_link == SETTINGS_LINK
    response = logged_in.post(url, _valid_form_data(payment_link="javascript:alert(1)"))
    assert response.context["form"].errors["payment_link"] == [
        "Een betaallink begint met https://."
    ]
    assert Settings.load().payment_link == SETTINGS_LINK


@pytest.mark.parametrize("copy", ["copy", "credit_note"])
def test_a_copy_or_credit_note_does_not_take_the_invoices_own_link(copy):
    from huismus.documents.drafts import copy_document, create_credit_note

    invoice = issue(_draft(payment_link=OWN_LINK))
    if copy == "copy":
        new = copy_document(invoice)
    else:
        new = create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    assert new.payment_link == ""


def test_toch_bewerken_keeps_the_link_and_cancelling_puts_it_back():
    from huismus.documents.reopening import reopen, undo_reopen

    invoice = issue(_draft(payment_link=OWN_LINK))
    reopened = reopen(invoice)
    assert reopened.payment_link == OWN_LINK
    Document.objects.filter(pk=invoice.pk).update(payment_link="https://anders.example/x")
    undo_reopen(Document.objects.get(pk=invoice.pk))
    assert Document.objects.get(pk=invoice.pk).payment_link == OWN_LINK


def test_an_invoice_from_a_quote_or_the_hours_has_no_own_link():
    import datetime

    from huismus.documents.quoting import accept_quote, convert_to_invoice, send_quote
    from huismus.hours.invoicing import create_invoice
    from huismus.hours.models import TimeEntry

    quote = _draft(kind="quote", payment_link=OWN_LINK)
    invoice = convert_to_invoice(accept_quote(send_quote(quote)))
    assert invoice.payment_link == ""

    TimeEntry.objects.create(
        contact=quote.contact, date=datetime.date(2026, 11, 3), hours="2", rate_cents=8000
    )
    from_hours = create_invoice(quote.contact, datetime.date(2026, 11, 1), "omschrijving")
    assert from_hours.payment_link == ""


def test_issuing_again_after_toch_bewerken_keeps_the_snapshot_without_a_link():
    # A reopened invoice keeps the business snapshot of its first issue
    # (documents.issuing), so a link set in between doesn't come on it.
    from huismus.documents.reopening import reopen

    invoice = issue(_draft())
    _set_settings_link(SETTINGS_LINK)
    reissued = issue(reopen(invoice))
    assert payment_link_for(reissued) == ""
