# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The invoice pages the app's tests make a PDF of (issue #74, step 6f), the
same pages Docker makes its PDF of in .github/workflows/ios.yml: the PDF of
the phone must be the PDF of home (ios/pdf_vergelijk.py). Fictitious data.
Runs as pytest, for the database:

    HUISMUS_PDF_HTML=ios/tests/fixtures/pdf/html uv run pytest ios/pdf_voorbeelden.py -p no:xdist
"""

import io
import os
from pathlib import Path

import pytest
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.drafts import create_credit_note
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.pdf import render_html

pytestmark = pytest.mark.django_db

OUT = Path(os.environ.get("HUISMUS_PDF_HTML", "ios/tests/fixtures/pdf/html"))
KOR = "Vrijgesteld van btw op grond van de kleineondernemersregeling (KOR)."


def _logo() -> ContentFile:
    image = Image.new("RGB", (600, 200), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 40, 130, 160), fill=(27, 106, 201))
    draw.ellipse((160, 40, 280, 160), fill=(240, 160, 40))
    draw.rectangle((310, 80, 590, 120), fill=(40, 40, 40))
    out = io.BytesIO()
    image.save(out, "PNG")
    return ContentFile(out.getvalue(), name="logo.png")


def _settings(*, logo=False, kor=False):
    business = Settings.load()
    business.business_name = "Atelier Voorbeeld"
    business.address_line1 = "Hoofdstraat 1"
    business.postal_code = "1234 AB"
    business.city = "Amsterdam"
    business.kvk_number = "12345678"
    business.iban = "NL91ABNA0417164300"
    business.email = "info@example.invalid"
    business.kor_enabled = kor
    business.kor_text = KOR if kor else ""
    if logo:
        business.logo.save("logo.png", _logo(), save=False)
    else:
        business.logo = None
    business.save()


def _invoice(lines: int, language: str, rates=(2100,)):
    contact = Contact.objects.create(
        company_name="Klant BV", address_line1="Kerkplein 12", postal_code="3511 AB", city="Utrecht"
    )
    document = Document.objects.create(
        kind="invoice", status="draft", contact=contact, language=language
    )
    no_vat = Settings.load().no_vat
    for n in range(lines):
        DocumentLine.objects.create(
            document=document,
            position=n,
            description=f"Ontwerp en opmaak, onderdeel {n + 1}: schetsen, overleg en bijwerken"
            if language == "nl"
            else f"Design and layout, part {n + 1}: sketches, meetings and revisions",
            quantity="3" if n % 3 else "1.5",
            unit_price_cents=7550 + n * 125,
            tax_rate_bp=0 if no_vat else rates[n % len(rates)],
        )
    return issue(document)


def _credit_note():
    invoice = _invoice(3, "nl", rates=(2100, 900))
    return issue(create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk)))


CASES = {
    "een-regel-nl": lambda: _invoice(1, "nl"),
    "veertig-regels-nl": lambda: _invoice(40, "nl"),
    "logo-nl": lambda: _invoice(3, "nl"),
    "kor-nl": lambda: _invoice(3, "nl"),
    "tarieven-nl": lambda: _invoice(4, "nl", rates=(2100, 900, 0)),
    "creditnota-nl": _credit_note,
    "een-regel-en": lambda: _invoice(1, "en"),
    "veertig-regels-logo-en": lambda: _invoice(40, "en"),
}


@pytest.mark.parametrize("name", CASES)
def test_page(name):
    _settings(logo="logo" in name, kor="kor" in name)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.html").write_text(render_html(CASES[name]()), encoding="utf-8")
