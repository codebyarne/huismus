# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""No PDF of Huismus hyphenates. The app for iPhone and iPad carries Pyphen
without its dictionaries (6 MB less; ios/maak.py, issue #74, step 6f,
product-owner agent 2026-12-07, 2), so a PDF that did would break its words
differently on the phone than at home."""

from pathlib import Path

PDF_TEMPLATES = Path(__file__).resolve().parents[2] / "huismus" / "templates" / "pdf"


def test_no_pdf_template_or_stylesheet_asks_for_hyphens():
    files = sorted(PDF_TEMPLATES.glob("*"))
    assert files, PDF_TEMPLATES
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "hyphens" not in text, path.name
