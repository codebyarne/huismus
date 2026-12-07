# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proef 6f (#74): de factuurpagina's waar WeasyPrint de pdf van maakt, voor
dezelfde nepfacturen op Linux en op iOS. Draait als pytest (voor de database):

    PROEF_UIT=ios/proef-pdf/html uv run pytest ios/proef-pdf/maak_html.py -q

Schrijft per geval <naam>.html. Fictieve gegevens.
"""

import io
import os
from pathlib import Path

import pytest
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.pdf import render_html

pytestmark = pytest.mark.django_db

OUT = Path(os.environ.get("PROEF_UIT", "ios/proef-pdf/html"))


def _logo() -> ContentFile:
    image = Image.new("RGB", (600, 200), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 40, 130, 160), fill=(27, 106, 201))
    draw.ellipse((160, 40, 280, 160), fill=(240, 160, 40))
    draw.rectangle((310, 80, 590, 120), fill=(40, 40, 40))
    out = io.BytesIO()
    image.save(out, "PNG")
    return ContentFile(out.getvalue(), name="logo.png")


KOR = "Vrijgesteld van btw op grond van de kleineondernemersregeling (KOR)."


def _settings(*, logo=False, kor=False):
    s = Settings.load()
    s.business_name = "Atelier Voorbeeld"
    s.address_line1 = "Hoofdstraat 1"
    s.postal_code = "1234 AB"
    s.city = "Amsterdam"
    s.kvk_number = "12345678"
    s.iban = "NL91ABNA0417164300"
    s.email = "info@example.invalid"
    s.kor_enabled = kor
    s.kor_text = KOR if kor else ""
    if logo:
        s.logo.save("logo.png", _logo(), save=False)
    else:
        s.logo = None
    s.save()


def _invoice(lines: int, language: str):
    contact = Contact.objects.create(
        company_name="Klant BV", address_line1="Kerkplein 12", postal_code="3511 AB", city="Utrecht"
    )
    doc = Document.objects.create(
        kind="invoice", status="draft", contact=contact, language=language
    )
    for n in range(lines):
        DocumentLine.objects.create(
            document=doc,
            description=f"Ontwerp en opmaak, onderdeel {n + 1}: schetsen, overleg en bijwerken"
            if language == "nl"
            else f"Design and layout, part {n + 1}: sketches, meetings and revisions",
            quantity="3" if n % 3 else "1.5",
            unit_price_cents=7550 + n * 125,
            tax_rate_bp=0 if Settings.load().no_vat else 2100,
        )
    return issue(doc)


CASES = {
    "een-regel-nl": dict(lines=1, language="nl"),
    "veertig-regels-nl": dict(lines=40, language="nl"),
    "logo-nl": dict(lines=3, language="nl", logo=True),
    "kor-nl": dict(lines=3, language="nl", kor=True),
    "een-regel-en": dict(lines=1, language="en"),
    "veertig-regels-logo-en": dict(lines=40, language="en", logo=True),
}


@pytest.mark.parametrize("name", CASES)
def test_html(name):
    case = dict(CASES[name])
    _settings(logo=case.pop("logo", False), kor=case.pop("kor", False))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.html").write_text(render_html(_invoice(**case)), encoding="utf-8")
