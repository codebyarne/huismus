# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proef 6f: WeasyPrint maakt in de app dezelfde pdf's als thuis."""

import base64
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
        data = pdf.read_bytes()
        assert data[:5] == b"%PDF-"
        # In het log, voor als de map van de simulator niet te vinden is.
        encoded = base64.b64encode(data).decode()
        for start in range(0, len(encoded), 700):
            print(f"PDF64 {pdf.stem} {encoded[start : start + 700]}")
