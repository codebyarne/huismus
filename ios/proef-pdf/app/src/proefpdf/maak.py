# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proef 6f: maakt van elke factuurpagina in html/ een pdf in ~/Documents/proef."""

import time
from pathlib import Path

HERE = Path(__file__).parent


def make_all() -> list[str]:
    from proefpdf import pango

    pango.prepare()
    started = time.perf_counter()
    from weasyprint import HTML, __version__

    out = Path.home() / "Documents" / "proef"
    out.mkdir(parents=True, exist_ok=True)
    report = [f"WeasyPrint {__version__}, import {time.perf_counter() - started:.2f} s"]
    for page in sorted((HERE / "html").glob("*.html")):
        started = time.perf_counter()
        pdf = HTML(string=page.read_text(encoding="utf-8")).write_pdf()
        (out / f"{page.stem}.pdf").write_bytes(pdf)
        report.append(f"{page.stem}: {len(pdf)} bytes, {time.perf_counter() - started:.2f} s")
    report.append(f"Map: {out}")
    return report
