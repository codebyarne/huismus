# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""In the app for iPhone and iPad a new window is Safari, which can't open
Huismus: it shows only "Open Huismus met de app op deze computer." (owner,
TestFlight 2026-12-18, twice: a receipt, then Voorbeeld-pdf). So every link
or button in a template that opens a page of Huismus itself in a new window
carries an attribute app.js handles in the app (BUGS-BY-HAND.md)."""

import re
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[2] / "huismus" / "templates"
# What app.js keeps inside the app: the receipt viewer, the PDF preview.
HANDLED = ("data-view-receipt", "data-preview-pdf")
NEW_WINDOW = re.compile(r"<(a|button)\b[^>]*\b(?:form)?target=\"_blank\"[^>]*>", re.S)
# A page or file of Huismus itself: {% url %}, an address from the root, a
# stored file (.file.url) or a form's own action (formaction). Links out
# (sources, the site, Dropbox) may open Safari: that is where they belong.
INTO_HUISMUS = re.compile(r'(href="(\{% url|/)|\.file\.url|formaction=)')


def _new_windows_into_huismus():
    for template in sorted(TEMPLATES.rglob("*.html")):
        if template.parts[-2] in ("site", "website"):
            continue
        for tag in NEW_WINDOW.finditer(template.read_text()):
            text = tag.group(0)
            if not INTO_HUISMUS.search(text) or any(name in text for name in HANDLED):
                continue
            yield f"{template.relative_to(TEMPLATES)}: {text[:120]}"


def test_every_new_window_into_huismus_stays_in_the_ios_app():
    assert list(_new_windows_into_huismus()) == []


def test_the_check_sees_a_new_window_into_huismus(tmp_path, monkeypatch):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "page.html").write_text(
        '<a href="{% url \'documents:pdf\' 1 %}" target="_blank">PDF</a>'
        '<a href="https://example.invalid" target="_blank">uit</a>'
    )
    import sys

    monkeypatch.setattr(sys.modules[__name__], "TEMPLATES", tmp_path)
    assert len(list(_new_windows_into_huismus())) == 1
