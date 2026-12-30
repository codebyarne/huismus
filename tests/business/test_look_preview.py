# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The example invoice next to Instellingen › Huisstijl (SPEC.md M58): what
it shows is what Opslaan would give, and nothing is kept."""

import re
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from huismus.business import letterhead
from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.pdf import render_pdf
from huismus.documents.sample import sample_pdf
from tests.letterheads import GREEN, PINK, edge_colours, texts
from tests.letterheads import letterhead as paper

pytestmark = pytest.mark.django_db

HTMX = {"HTTP_HX_REQUEST": "true"}
GREEN_RGB = (143, 191, 143)


def _url():
    return reverse("business:look_preview")


def _pdf(client, data=None):
    response = client.post(_url(), data or {})
    # A download: without JS the page stays, with what was chosen.
    assert response["Content-Disposition"].startswith("attachment")
    assert response["Content-Type"] == "application/pdf"
    return response.content


def _text(pdf):
    return " ".join(" ".join(texts(pdf)).split())


def _images(pdf):
    from pypdf import PdfReader

    return len(PdfReader(BytesIO(pdf)).pages[0].images)


def _file(content, name="Briefpapier.pdf"):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


def _logo():
    buffer = BytesIO()
    Image.new("RGB", (40, 20), "#0D6B6E").save(buffer, "PNG")
    return SimpleUploadedFile("logo.png", buffer.getvalue(), content_type="image/png")


def _set(**values):
    settings = Settings.load()
    for name, value in values.items():
        setattr(settings, name, value)
    settings.save()
    return settings


def _files(folder):
    return sorted(path for path in folder.rglob("*") if path.is_file())


@pytest.fixture(autouse=True)
def _data(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def test_only_after_login_and_only_as_a_post(client, admin_client):
    assert client.post(_url()).status_code == 302
    assert admin_client.get(_url()).status_code == 405


def test_it_shows_what_is_chosen_and_keeps_nothing(admin_client, tmp_path):
    _set(business_name="Praktijk Zonzij", default_footer_text="Oude tekst")
    before = Settings.objects.values().get()
    data = {
        "logo": _logo(),
        "letterhead": _file(paper(GREEN)),
        "default_footer_text": "Bedankt voor je vertrouwen.",
    }
    pdf = _pdf(admin_client, data)
    text = _text(pdf)
    for part in ("Praktijk Zonzij", "Voorbeeldklant", "Drukwerk", "Bedankt voor je", "PAPIER EEN"):
        assert part in text
    assert "Oude tekst" not in text
    assert "[nummer volgt]" in text
    assert edge_colours(pdf, 0) == {GREEN_RGB}
    without = _pdf(admin_client, {})
    assert _images(pdf) == _images(without) + 1  # the logo
    # Nothing saved, no file, no document.
    assert Settings.objects.values().get() == before
    assert not Document.objects.exists()
    assert _files(tmp_path) == []


def test_the_saved_ones_show_until_their_trash_icon_is_ticked(admin_client, tmp_path):
    kept = letterhead.store("Briefpapier.pdf", paper(GREEN))
    settings = _set(letterhead_name=kept.name, letterhead_sha256=kept.sha256)
    settings.logo.save("logo.png", _logo(), save=True)
    files = _files(tmp_path)

    saved = _pdf(admin_client)
    assert "PAPIER EEN" in _text(saved)
    gone = _pdf(admin_client, {"logo-clear": "on", "letterhead_clear": "on"})
    assert "PAPIER EEN" not in _text(gone)
    assert _images(gone) == _images(saved) - 1
    # A new file wins over the tick.
    new = _pdf(admin_client, {"letterhead_clear": "on", "letterhead": _file(paper(PINK))})
    assert "PAPIER TWEE" in _text(new)
    assert _files(tmp_path) == files


def test_a_letterhead_whose_file_is_gone(admin_client):
    kept = letterhead.store("Briefpapier.pdf", paper(GREEN))
    _set(letterhead_name=kept.name, letterhead_sha256=kept.sha256)
    kept.path.unlink()
    assert "PAPIER EEN" not in _text(_pdf(admin_client))


def test_the_vat_choice_decides_the_rates_and_the_texts(admin_client):
    _set(kor_enabled=True, kor_text="KOR-TEKST", exempt_text="VRIJ-TEKST")
    text = _text(_pdf(admin_client))
    assert "KOR-TEKST" in text
    assert "21%" not in text
    _set(kor_enabled=False, vat_exempt=True)
    text = _text(_pdf(admin_client))
    assert "VRIJ-TEKST" in text
    assert "21%" not in text
    _set(vat_exempt=False)
    text = _text(_pdf(admin_client))
    assert "21%" in text
    assert "VRIJ-TEKST" not in text
    _set(vat_mixed=True)
    text = _text(_pdf(admin_client))
    assert "21%" in text
    assert "Vrijgesteld werk" in text
    assert "VRIJ-TEKST" in text


def test_in_the_language_of_the_documents(admin_client):
    _set(default_language="en")
    text = _text(_pdf(admin_client))
    for part in ("Sample customer", "Flyer design", "Printing", "Invoice"):
        assert part in text
    assert "Voorbeeld" not in text


def test_the_long_one_has_two_pages_each_on_its_own_letterhead():
    pdf = sample_pdf(Settings.load(), paper(GREEN, PINK), long=True)
    pages = texts(pdf)
    assert len(pages) == 2
    assert "PAPIER EEN" in pages[0]
    assert "PAPIER TWEE" in pages[1]


def test_the_page_gets_pictures(admin_client):
    small = admin_client.post(_url(), {}, **HTMX).content.decode()
    assert small.count("data:image/png;base64,") == 1
    assert "Zo ziet je factuur eruit als je opslaat." in small
    large = admin_client.post(_url(), {"groot": "1"}, **HTMX).content.decode()
    assert large.count("data:image/png;base64,") == 2


@pytest.mark.parametrize(
    ("field", "content", "message"),
    [
        ("letterhead", paper(GREEN, css="size: A4 landscape"), "moet A4 staand zijn"),
        ("logo", b"geen plaatje", "PNG-, JPG- of SVG-bestand"),
    ],
    ids=["briefpapier", "logo"],  # not the PDF itself: it differs per run
)
def test_a_wrong_file_is_named_and_the_rest_still_shows(admin_client, field, content, message):
    html = admin_client.post(_url(), {field: _file(content)}, **HTMX).content.decode()
    assert message in html
    assert "Nog zonder je nieuwe bestand." in html
    assert "data:image/png;base64," in html


CHOICES = {
    "kor": {"kor_enabled": True, "kor_text": "KOR-TEKST"},
    "geen btw": {"vat_exempt": True, "exempt_text": "VRIJ-TEKST"},
    "btw": {},
    "deels": {"vat_mixed": True, "exempt_text": "VRIJ-TEKST"},
}


@pytest.mark.parametrize("language", ["nl", "en"])
@pytest.mark.parametrize("choice", CHOICES)
def test_it_is_the_invoice_that_opslaan_gives(admin_client, choice, language):
    """The same words as a real invoice, issued after Opslaan with the same
    choices, for the same customer and lines."""
    _set(
        business_name="Praktijk Zonzij",
        iban="NL91ABNA0417164300",
        default_language=language,
        **CHOICES[choice],
    )
    data = {"default_footer_text": "Bedankt.", "letterhead": _file(paper(GREEN))}
    example = _text(_pdf(admin_client, data)).replace("VOORBEELD ", "").replace("PREVIEW ", "")

    data["letterhead"] = _file(paper(GREEN))
    page = reverse("business:topic", args=["huisstijl"])
    assert admin_client.post(page, data).status_code == 302
    settings = Settings.load()
    english = language == "en"
    contact = Contact.objects.create(
        company_name="Sample customer" if english else "Voorbeeldklant",
        address_line1="Sample Street 10" if english else "Voorbeeldstraat 10",
        postal_code="1234 AB",
        city="Example Town" if english else "Voorbeeldstad",
    )
    invoice = Document.objects.create(
        kind="invoice",
        status="draft",
        contact=contact,
        language=language,
        footer_text=settings.default_footer_text,
        prices_include_vat=settings.default_prices_include_vat,
    )
    lines = [
        ("Flyer design" if english else "Ontwerp van een folder", 1, "", 45000, False),
        ("Meeting" if english else "Overleg", 2, "hours" if english else "uur", 8500, False),
        ("Printing" if english else "Drukwerk", 1, "", 12500, False),
    ]
    if choice == "deels":
        lines.append(("Exempt work" if english else "Vrijgesteld werk", 1, "", 20000, True))
    for position, (text, quantity, unit, cents, exempt) in enumerate(lines):
        DocumentLine.objects.create(
            document=invoice,
            position=position,
            description=text,
            quantity=quantity,
            unit=unit,
            unit_price_cents=cents,
            tax_rate_bp=0 if settings.no_vat or exempt else 2100,
            vat_exempt=exempt,
        )
    invoice = issue(invoice)
    real = _text(render_pdf(invoice)).replace(invoice.number, "NUMMER")
    assert re.sub(r"\[(nummer|number)[^]]*\]", "NUMMER", example) == real


def test_without_js_a_wrong_file_is_named_on_the_page(admin_client):
    wrong = _file(paper(GREEN, css="size: A4 landscape"))
    response = admin_client.post(_url(), {"letterhead": wrong}, follow=True)
    assert "moet A4 staand zijn" in response.content.decode()
