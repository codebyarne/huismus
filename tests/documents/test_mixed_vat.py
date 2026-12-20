# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exempt work next to work with VAT (#282, SPEC.md M52): a line may be
"vrijgesteld", at 0%, with the text for exempt work under the document."""

import pytest

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.drafts import copy_document, create_credit_note
from huismus.documents.issuing import IssueError, issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.quoting import send_quote
from huismus.documents.reopening import reopen
from huismus.documents.vat import EXEMPT, editor_value, exempt_allowed, line_choices

pytestmark = pytest.mark.django_db

TEXT = "Vrijgesteld van btw (voorbeeldtekst)."


def _settings(*, mixed=True, text=TEXT):
    settings = Settings.load()
    for key, value in {
        "business_name": "Voorbeeld Praktijk",
        "address_line1": "Hoofdstraat 1",
        "postal_code": "1234 AB",
        "city": "Amsterdam",
        "kvk_number": "12345678",
        "iban": "NL91ABNA0417164300",
        "email": "info@example.invalid",
        "vat_number": "NL000099998B57",
        "vat_mixed": mixed,
        "exempt_text": text,
    }.items():
        setattr(settings, key, value)
    settings.save()
    return settings


def _draft(*, kind="invoice", exempt=True):
    document = Document.objects.create(
        kind=kind, status="draft", contact=Contact.objects.create(company_name="Klant")
    )
    DocumentLine.objects.create(
        document=document,
        position=0,
        description="Coaching",
        quantity="1",
        unit_price_cents=10000,
        tax_rate_bp=2100,
    )
    DocumentLine.objects.create(
        document=document,
        position=1,
        description="Therapie",
        quantity="1",
        unit_price_cents=8000,
        tax_rate_bp=0,
        vat_exempt=exempt,
    )
    return document


def test_exempt_is_offered_only_with_exempt_work():
    settings = _settings()
    document = _draft()
    assert EXEMPT in line_choices(document, settings)
    assert editor_value(document.lines.get(position=1)) == EXEMPT

    settings = _settings(mixed=False)
    assert not exempt_allowed(Document.objects.create(kind="invoice"), settings)


def test_issuing_keeps_the_text_for_exempt_work_and_a_row_of_its_own():
    _settings()
    issued = issue(_draft())

    assert issued.exempt_text_snapshot == TEXT
    assert issued.kor_text_snapshot == ""
    assert issued.tax_cents == 2100
    assert {(row.rate_bp, row.vat_exempt): row.revenue_cents for row in issued.vat_rows.all()} == {
        (2100, False): 10000,
        (0, True): 8000,
    }


def test_without_an_exempt_line_there_is_no_text():
    _settings()
    assert issue(_draft(exempt=False)).exempt_text_snapshot == ""


def test_issuing_without_the_text_is_refused():
    _settings(text=" ")
    with pytest.raises(IssueError, match="tekst bij vrijgesteld werk"):
        issue(_draft())


def test_issuing_an_exempt_line_without_exempt_work_is_refused():
    _settings(mixed=False)
    with pytest.raises(IssueError, match="geen vrijgesteld werk"):
        issue(_draft())


def test_a_credit_note_keeps_the_exempt_line_also_without_exempt_work_now():
    _settings()
    invoice = issue(_draft())
    _settings(mixed=False)
    credit_note = create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))

    assert credit_note.lines.get(position=1).vat_exempt
    assert issue(credit_note).exempt_text_snapshot == TEXT


def test_a_copy_without_exempt_work_any_more_is_plain_zero_percent():
    _settings()
    invoice = issue(_draft())
    _settings(mixed=False)
    line = copy_document(invoice).lines.get(position=1)
    assert (line.tax_rate_bp, line.vat_exempt) == (0, False)


def test_a_reopened_document_keeps_its_text():
    settings = _settings()
    invoice = issue(_draft())
    reopened = reopen(invoice)
    settings.exempt_text = "Andere tekst."
    settings.save()

    assert issue(reopened).exempt_text_snapshot == TEXT


def test_a_quote_gets_the_text_when_sent():
    _settings()
    assert send_quote(_draft(kind="quote")).exempt_text_snapshot == TEXT


def test_the_answer_goes_with_no_other_and_is_its_own_profile():
    from django.core.exceptions import ValidationError

    from huismus.overview.feedback import VAT_WORDS
    from huismus.overview.profile import MIXED, profile

    settings = _settings()
    assert profile(settings).vat == MIXED
    assert MIXED in VAT_WORDS
    settings.kor_enabled = True
    settings.kor_text = "KOR."
    with pytest.raises(ValidationError):
        settings.clean()


def test_the_editor_reads_and_saves_an_exempt_line():
    # A reopened or credited document with an exempt line: the editor
    # offers "vrijgesteld" and saving keeps the flag (no int("vrijgesteld")).
    from huismus.documents.forms import DocumentLineForm

    settings = _settings()
    line = _draft().lines.get(position=1)
    choices = line_choices(line.document, settings)
    form = DocumentLineForm(
        {
            "description": "Therapie",
            "quantity": "1",
            "unit": "",
            "unit_price_cents": "80,00",
            "tax_rate_bp": EXEMPT,
        },
        instance=line,
        choices=choices,
        default_rate=2100,
    )

    assert form.initial["tax_rate_bp"] == EXEMPT
    assert "vrijgesteld" in dict(form.fields["tax_rate_bp"].choices).values()
    assert form.is_valid(), form.errors
    saved = form.save()
    assert (saved.tax_rate_bp, saved.vat_exempt, saved.reverse_charge) == (0, True, False)


def test_exempt_lines_get_a_row_of_their_own_apart_from_zero_percent():
    from huismus.documents.totals import EXEMPT_ROW, LineInput, with_exempt_row

    exempt = LineInput(quantity=None, unit_price_cents=8000, tax_rate_bp=0, vat_exempt=True)
    plain = LineInput(quantity=None, unit_price_cents=5000, tax_rate_bp=0)
    taxed = LineInput(quantity=None, unit_price_cents=10000, tax_rate_bp=2100)
    rows = [(0, 0), (2100, 2100)]
    assert with_exempt_row(rows, [exempt, taxed]) == [(2100, 2100), (EXEMPT_ROW, 0)]
    assert with_exempt_row(rows, [exempt, plain, taxed]) == [(0, 0), (2100, 2100), (EXEMPT_ROW, 0)]
    assert with_exempt_row(rows, [plain, taxed]) == rows
    # The one stored row of an import stays as it is.
    assert with_exempt_row([(None, 2100)], [exempt, taxed]) == [(None, 2100)]


def test_the_pdf_says_vrijgesteld_and_has_the_text(client):
    from huismus.documents.pdf import render_html

    _settings()
    document = _draft()
    issue(document)
    html = render_html(document)
    assert "vrijgesteld" in html
    assert "Vrijgesteld</td>" in html or ">Vrijgesteld<" in html
    assert TEXT in html
    assert "0% btw" not in html


def test_the_editor_shows_the_text_under_the_lines_only_with_an_exempt_line(client):
    from django.contrib.auth import get_user_model
    from django.urls import reverse

    get_user_model().objects.create_user("eigenaar", password="wachtwoord-123")
    client.login(username="eigenaar", password="wachtwoord-123")
    _settings(text="")
    page = client.get(reverse("documents:edit", args=[_draft().pk])).content.decode()
    assert "Je hebt nog geen tekst bij vrijgesteld werk." in page
    assert "<dt>Vrijgesteld</dt>" in page
    page = client.get(reverse("documents:edit", args=[_draft(exempt=False).pk])).content.decode()
    assert "Je hebt nog geen tekst bij vrijgesteld werk." not in page
