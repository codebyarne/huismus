# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proef 6f: WeasyPrint maakt in de app dezelfde pdf's als thuis."""

from pathlib import Path

from proefpdf.maak import make_all


def test_make_all():
    report = make_all()
    for line in report:
        print("PROEF", line)
    out = Path.home() / "Documents" / "proef"
    pdfs = sorted(out.glob("*.pdf"))
    assert len(pdfs) == 6
    for pdf in pdfs:
        assert pdf.read_bytes()[:5] == b"%PDF-"
