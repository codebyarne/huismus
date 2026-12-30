# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Laying a letterhead behind the pages of a PDF (business.letterhead_pdf,
SPEC.md M56), on real PDFs."""

from io import BytesIO

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.actions import JavaScript
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    RectangleObject,
    TextStringObject,
)

from huismus.business import letterhead_pdf
from tests.letterheads import GREEN, PINK, edge_colours, letterhead, texts

GREEN_RGB, PINK_RGB = (143, 191, 143), (242, 184, 198)


def _invoice(pages=3) -> bytes:
    from weasyprint import HTML

    body = "".join(
        f'<p style="page-break-after: always">Factuur blad {n + 1} '
        '<a href="https://betalen.example.invalid/1">Betaal</a></p>'
        for n in range(pages)
    )
    return HTML(
        string=f'<html lang="nl"><title>Factuur 2027-001</title><style>@page {{ size: A4 }}'
        f"p:last-child {{ page-break-after: auto !important }}</style>{body}</html>"
    ).write_pdf()


def _links(pdf: bytes) -> list[str]:
    return [
        note.get_object()["/A"]["/URI"]
        for page in PdfReader(BytesIO(pdf)).pages
        for note in page.get("/Annots", [])
    ]


def test_one_page_lies_behind_every_page_to_the_edge():
    result = letterhead_pdf.lay_behind(_invoice(), letterhead(GREEN))

    assert all("PAPIER EEN" in text for text in texts(result))
    assert [edge_colours(result, n) for n in range(3)] == [{GREEN_RGB}] * 3


def test_of_two_pages_the_second_lies_behind_the_following_pages():
    result = letterhead_pdf.lay_behind(_invoice(), letterhead(GREEN, PINK))

    assert ["EEN" in text for text in texts(result)] == [True, False, False]
    assert ["TWEE" in text for text in texts(result)] == [False, True, True]
    assert [edge_colours(result, n) for n in range(3)] == [{GREEN_RGB}, {PINK_RGB}, {PINK_RGB}]


def test_the_invoice_keeps_its_title_language_text_and_link():
    before, after = _invoice(), letterhead_pdf.lay_behind(_invoice(), letterhead(GREEN))

    old, new = PdfReader(BytesIO(before)), PdfReader(BytesIO(after))
    assert new.metadata.title == old.metadata.title == "Factuur 2027-001"
    assert new.trailer["/Root"]["/Lang"] == old.trailer["/Root"]["/Lang"] == "nl"
    assert all(f"Factuur blad {n + 1}" in text for n, text in enumerate(texts(after)))
    assert _links(after) == _links(before) and len(_links(after)) == 3


def test_only_the_drawing_goes_along():
    writer = PdfWriter(
        clone_from=PdfReader(
            BytesIO(letterhead(GREEN, extra='<a href="https://elders.example.invalid/">x</a>'))
        )
    )
    writer.add_open_action(JavaScript("app.alert('hallo')"))
    writer.add_attachment("geheim.txt", b"geheim")
    out = BytesIO()
    writer.write(out)

    result = letterhead_pdf.lay_behind(_invoice(), out.getvalue())

    reader = PdfReader(BytesIO(result))
    assert "PAPIER EEN" in texts(result)[0]
    assert not any("elders" in link for link in _links(result))
    assert "/Names" not in reader.trailer["/Root"] or not reader.attachments
    for word in (b"app.alert", b"geheim", b"elders", b"/JavaScript"):
        assert word not in result


def test_it_is_in_the_file_once_however_many_pages():
    result = PdfReader(BytesIO(letterhead_pdf.lay_behind(_invoice(10), letterhead(GREEN))))
    drawings = {
        page["/Resources"]["/XObject"].raw_get("/Briefpapier1").idnum for page in result.pages
    }
    assert len(drawings) == 1


def test_a_page_with_bleed_and_crop_marks_shows_the_sheet_inside():
    printers = letterhead(GREEN, css="size: A4; bleed: 5mm; marks: crop")
    page = PdfReader(BytesIO(printers)).pages[0]
    assert float(page.mediabox.width) > letterhead_pdf.WIDTH + 20

    result = letterhead_pdf.lay_behind(_invoice(2), printers)

    assert [edge_colours(result, n) for n in range(2)] == [{GREEN_RGB}] * 2
    assert float(PdfReader(BytesIO(result)).pages[0].mediabox.width) == pytest.approx(
        letterhead_pdf.WIDTH, abs=1
    )


@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_a_turned_page_lies_as_you_see_it(rotation):
    """Upright on the screen, but stored turned: the green strip you see at
    the top is at the top of the invoice."""
    import pypdfium2

    # Stored so that turning it `rotation` clockwise puts the strip on top.
    side = {90: "left", 180: "bottom", 270: "right"}[rotation]
    size = "size: A4 landscape" if rotation in (90, 270) else "size: A4"
    paper = letterhead(
        (
            "#ffffff",
            f'<div style="position:absolute;background:#8fbf8f;{side}:0;{STRIP[side]}"></div>',
        ),
        css=size,
    )
    writer = PdfWriter(clone_from=PdfReader(BytesIO(paper)))
    writer.pages[0].rotate(rotation)
    out = BytesIO()
    writer.write(out)

    result = letterhead_pdf.lay_behind(letterhead_pdf.empty_page(), out.getvalue())

    document = pypdfium2.PdfDocument(result)
    picture = document[0].render(scale=1).to_pil().convert("RGB")
    document.close()
    width, height = picture.size
    assert picture.getpixel((width // 2, 10)) == GREEN_RGB
    for point in [(width // 2, height - 10), (5, height // 2), (width - 5, height // 2)]:
        assert picture.getpixel(point) == (255, 255, 255)


STRIP = {
    "left": "top:0;width:20mm;height:210mm",
    "right": "top:0;width:20mm;height:210mm",
    "bottom": "left:0;width:210mm;height:20mm",
}


def test_a_few_millimetres_off_still_reaches_the_edge():
    result = letterhead_pdf.lay_behind(_invoice(1), letterhead(GREEN, css="size: 208mm 295mm"))
    assert edge_colours(result, 0) == {GREEN_RGB}


def test_a_layer_that_is_off_stays_off():
    writer = PdfWriter(clone_from=PdfReader(BytesIO(letterhead(("#ffffff", "")))))
    layer = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/OCG"),
                NameObject("/Name"): TextStringObject("Notities"),
            }
        )
    )
    page = writer.pages[0]
    page[NameObject("/Resources")][NameObject("/Properties")] = DictionaryObject(
        {NameObject("/Laag"): layer}
    )
    hidden = DecodedStreamObject()
    hidden.set_data(b"/OC /Laag BDC 0 0 0 rg 0 0 2000 2000 re f EMC")
    page[NameObject("/Contents")] = writer._add_object(hidden)
    writer.root_object[NameObject("/OCProperties")] = DictionaryObject(
        {
            NameObject("/OCGs"): ArrayObject([layer]),
            NameObject("/D"): DictionaryObject({NameObject("/OFF"): ArrayObject([layer])}),
        }
    )
    out = BytesIO()
    writer.write(out)

    result = letterhead_pdf.lay_behind(letterhead_pdf.empty_page(), out.getvalue())
    assert edge_colours(result, 0) == {(255, 255, 255)}


def _with_password() -> bytes:
    writer = PdfWriter(clone_from=PdfReader(BytesIO(letterhead(GREEN))))
    writer.encrypt("geheim", algorithm="RC4-128")
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def _trimmed_to(box) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(BytesIO(letterhead(GREEN, css="size: A3"))))
    writer.pages[0].trimbox = RectangleObject(box)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


@pytest.mark.parametrize(
    ("paper", "error"),
    [
        (lambda: letterhead(GREEN, css="size: A4 landscape"), letterhead_pdf.NotA4Error),
        (lambda: letterhead(GREEN, css="size: letter"), letterhead_pdf.NotA4Error),
        (lambda: letterhead(GREEN, css="size: A5"), letterhead_pdf.NotA4Error),
        (lambda: _trimmed_to((0, 0, 400, 400)), letterhead_pdf.NotA4Error),
        (lambda: letterhead(GREEN, PINK, GREEN), letterhead_pdf.TooManyPagesError),
        (_with_password, letterhead_pdf.UnusableError),
        (lambda: b"%PDF-1.4 kapot", letterhead_pdf.UnusableError),
        (lambda: letterhead(GREEN)[:400], letterhead_pdf.UnusableError),
        (lambda: _without_pages(), letterhead_pdf.UnusableError),
    ],
)
def test_what_can_not_be_a_letterhead_says_why(paper, error):
    with pytest.raises(error):
        letterhead_pdf.lay_behind(letterhead_pdf.empty_page(), paper())


def _without_pages() -> bytes:
    out = BytesIO()
    PdfWriter().write(out)
    return out.getvalue()
