# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Laying a letterhead behind the pages of a PDF (SPEC.md M56).

Each page of the letterhead becomes one drawing (a PDF "form XObject") that
the pages of the invoice draw first, under their own content. So it is in
the file once however many pages the invoice has, and only the drawing goes
along: links, form fields, scripts and attachments of the letterhead belong
to its pages or its file, not to what is drawn. The invoice itself stays as
it was: its title, its text to select, its payment link to click."""

from io import BytesIO

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
    RectangleObject,
)

# A4 in PDF points (1/72 inch), and how far off a page may be.
WIDTH, HEIGHT = 210 / 25.4 * 72, 297 / 25.4 * 72
TOLERANCE = 3 / 25.4 * 72


class LetterheadError(Exception):
    """This PDF can't be a letterhead."""


class NotA4Error(LetterheadError):
    pass


class TooManyPagesError(LetterheadError):
    pass


class UnusableError(LetterheadError):
    """Broken, or locked with a password."""


def empty_page() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(WIDTH, HEIGHT)
    return _written(writer)


def page_count(letterhead: bytes) -> int:
    return len(PdfReader(BytesIO(letterhead)).pages)


def lay_behind(pdf: bytes, letterhead: bytes) -> bytes:
    """The PDF with the letterhead behind every page: its first page behind
    page 1, its second, or else the first again, behind the others."""
    try:
        return _lay_behind(pdf, letterhead)
    except LetterheadError:
        raise
    except Exception as error:
        # pypdf raises about anything on a PDF that isn't right (KeyError,
        # TypeError, RecursionError); all of it means the same to the user.
        raise UnusableError(str(error)) from error


def _lay_behind(pdf: bytes, letterhead: bytes) -> bytes:
    source = PdfReader(BytesIO(letterhead))
    if source.is_encrypted:
        raise UnusableError("password")
    if not source.pages:
        raise UnusableError("no pages")
    if len(source.pages) > 2:
        raise TooManyPagesError
    # The copy keeps everything of the invoice, also its title and language.
    writer = PdfWriter(clone_from=PdfReader(BytesIO(pdf)))
    # _add_object is pypdf's only way to have one object that several pages use.
    drawings = [writer._add_object(_drawing(page, writer)) for page in source.pages]
    layers = source.root_object.get("/OCProperties")
    if layers is not None:
        # Which layers of the letterhead are off: without it they would show.
        writer.root_object[NameObject("/OCProperties")] = layers.get_object().clone(writer)
    for index, page in enumerate(writer.pages):
        which = min(index, len(drawings) - 1)
        name = NameObject(f"/Briefpapier{which + 1}")
        _resource(page, "/XObject")[name] = drawings[which]
        before = DecodedStreamObject()
        before.set_data(f"q {name} Do Q\n".encode("ascii"))
        page[NameObject("/Contents")] = ArrayObject(
            [writer._add_object(before), *_content_streams(page)]
        )
    return _written(writer)


def _content_streams(page) -> list:
    """What the page draws. In a PDF that is nothing, one stream or a list
    of streams."""
    if "/Contents" not in page:
        return []
    contents = page.raw_get("/Contents")
    streams = contents.get_object()
    return list(streams) if isinstance(streams, ArrayObject) else [contents]


def _drawing(page, writer):
    """The page as one drawing of exactly A4, upright, without what is
    outside the paper."""
    box = _paper(page)
    contents = page.get_contents()
    drawing = DecodedStreamObject()
    drawing.set_data(contents.get_data() if contents is not None else b"")
    drawing = drawing.flate_encode()
    drawing.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Form"),
            NameObject("/FormType"): NumberObject(1),
            NameObject("/BBox"): RectangleObject(box),
            NameObject("/Matrix"): ArrayObject(
                FloatObject(number) for number in _upright(box, page.rotation % 360)
            ),
            NameObject("/Resources"): (page.get("/Resources") or DictionaryObject())
            .get_object()
            .clone(writer),
        }
    )
    # How the page mixes its transparent parts.
    if "/Group" in page:
        drawing[NameObject("/Group")] = page["/Group"].get_object().clone(writer)
    return drawing


def _paper(page):
    """The box of the paper itself. A PDF for the printer is larger, with
    bleed and crop marks; its TrimBox is then the A4 sheet."""
    turned = page.rotation % 180 == 90
    for box in (page.trimbox, page.cropbox):
        width, height = float(box.width), float(box.height)
        if turned:
            width, height = height, width
        if abs(width - WIDTH) <= TOLERANCE and abs(height - HEIGHT) <= TOLERANCE:
            return box
    raise NotA4Error


def _upright(box, rotation: int) -> list[float]:
    """The matrix that puts the box, turned as you see it (clockwise), on
    an A4 page. The few millimetres it may be off are stretched away.

    A PDF matrix [a b c d e f] moves a point to x' = a*x + c*y + e and
    y' = b*x + d*y + f. So a, c and e stretch with the width, and b, d and f
    with the height."""
    left, bottom, right, top = (float(side) for side in box)
    a, b, c, d, e, f = {
        0: (1, 0, 0, 1, -left, -bottom),
        90: (0, -1, 1, 0, -bottom, right),
        180: (-1, 0, 0, -1, right, top),
        270: (0, 1, -1, 0, top, -left),
    }[rotation]
    width, height = right - left, top - bottom
    if rotation % 180 == 90:
        width, height = height, width
    x, y = WIDTH / width, HEIGHT / height
    return [a * x, b * y, c * x, d * y, e * x, f * y]


def _resource(page, kind: str) -> DictionaryObject:
    """The page's own dictionary of this kind of resource, made when it has
    none."""
    if "/Resources" not in page:
        page[NameObject("/Resources")] = DictionaryObject()
    resources = page["/Resources"]
    if kind not in resources:
        resources[NameObject(kind)] = DictionaryObject()
    return resources[kind]


def _written(writer: PdfWriter) -> bytes:
    out = BytesIO()
    writer.write(out)
    return out.getvalue()
