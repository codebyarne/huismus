# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Made-up letterheads for the tests: a colour to the edge of the paper and
a word on it, so a test can see which page lies where."""

from io import BytesIO


def letterhead(*pages: tuple[str, str], css: str = "size: A4", extra: str = "") -> bytes:
    """A PDF with a page per (colour, word)."""
    from weasyprint import HTML

    body = "".join(
        f'<section style="background: {colour}">{word}{extra}</section>' for colour, word in pages
    )
    return HTML(
        string=f"<style>@page {{ {css}; margin: 0 }} body {{ margin: 0 }}"
        "section { height: 100vh; width: 100vw; box-sizing: border-box;"
        "padding: 20mm; page-break-after: always }"
        "section:last-child { page-break-after: auto }"
        f"</style>{body}"
    ).write_pdf()


GREEN = ("#8fbf8f", "PAPIER EEN")
PINK = ("#f2b8c6", "PAPIER TWEE")


def texts(pdf: bytes) -> list[str]:
    from pypdf import PdfReader

    return [page.extract_text() for page in PdfReader(BytesIO(pdf)).pages]


def edge_colours(pdf: bytes, page: int) -> set[tuple[int, int, int]]:
    """The colours along the four edges of a page, a pixel from the edge."""
    import pypdfium2

    document = pypdfium2.PdfDocument(pdf)
    try:
        picture = document[page].render(scale=1).to_pil().convert("RGB")
    finally:
        document.close()
    width, height = picture.size
    right, bottom = width - 2, height - 2
    points = [(x, y) for x in range(1, right, 7) for y in (1, bottom)]
    points += [(x, y) for x in (1, right) for y in range(1, bottom, 7)]
    return {picture.getpixel(point) for point in points}
