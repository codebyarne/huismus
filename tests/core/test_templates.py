# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Checks over all templates at once."""

import re
from pathlib import Path

from django.conf import settings


def test_no_multiline_hash_comments():
    # Django's {# ... #} only works on a single line; spread over several
    # lines it is rendered as visible text on the page. Use
    # {% comment %}...{% endcomment %} instead.
    template_dir = Path(settings.CODE_DIR) / "templates"
    offenders = []
    for path in template_dir.rglob("*.html"):
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            if "{#" in line and "#}" not in line.split("{#", 1)[1]:
                offenders.append(f"{path.relative_to(template_dir)}:{number}")
    assert offenders == []


def test_no_htmx_request_to_the_current_address():
    # hx-get="" means "the address in the browser right now", query string
    # included. htmx then adds the form's fields to it, so a cleared search
    # pushed ?q=Bakkerij&q= (BUGS-BY-HAND.md, 2026-10-30). Name the URL with
    # {% url %} instead.
    template_dir = Path(settings.CODE_DIR) / "templates"
    offenders = []
    for path in template_dir.rglob("*.html"):
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            if re.search(r"""\bhx-(get|post|put|patch|delete)=(""|'')""", line):
                offenders.append(f"{path.relative_to(template_dir)}:{number}")
    assert offenders == []


def test_a_link_to_a_csv_says_download():
    # A CSV is text, so a browser may show it as a page in spite of
    # Content-Disposition: attachment. WebKit on Linux did, for the VAT
    # return's CSV (CI, 2026-11-12). The download attribute
    # says it is a file to save.
    template_dir = Path(settings.CODE_DIR) / "templates"
    offenders = []
    for path in template_dir.rglob("*.html"):
        for tag in re.findall(r"<a\b[^>]*>", path.read_text()):
            if re.search(r"""href="[^"]*(_csv'|\.csv)""", tag) and not re.search(
                r"\sdownload[\s>=]", tag
            ):
                offenders.append(f"{path.relative_to(template_dir)}: {tag[:80]}")
    assert offenders == []


def test_no_euro_sign_before_an_amount_that_has_one():
    # The money filters write "€ 95,00" themselves; a "€" in front made
    # "€ € 95,00" on Artikelen (BUGS-BY-HAND.md, 2026-11-28).
    template_dir = Path(settings.CODE_DIR) / "templates"
    offenders = []
    for path in template_dir.rglob("*.html"):
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            if re.search(r"(€|&euro;)\s*\{\{[^}]*\|\s*money(_for)?\b", line):
                offenders.append(f"{path.relative_to(template_dir)}:{number}")
    assert offenders == []


def test_every_nothing_yet_message_has_the_standard_empty_state():
    # A list with nothing yet gets one empty state everywhere: the sparrow on
    # its gutter, a title "Nog geen …" and a line under it. Artikelen,
    # Categorieën, Periodiek, Uren and Ritten each had their own bare version,
    # which looked like a different screen (the owner, 2026-11-30).
    template_dir = Path(settings.CODE_DIR) / "templates"
    offenders = []
    for path in template_dir.rglob("*.html"):
        text = path.read_text()
        pattern = r'class="empty"[^>]*>(?P<before>[^<]*(?:<(?!h2|/div)[^<]*)*)<h2>[^<]*Nog geen'
        for match in re.finditer(pattern, text):
            if "empty-art" not in match["before"] and "_empty_art.html" not in match["before"]:
                offenders.append(str(path.relative_to(template_dir)))
    assert offenders == []


def test_no_attribute_glued_to_the_end_of_a_condition():
    # name="x"{% if a %} checked{% endif %}aria-describedby="..." gives the
    # browser one attribute "checkedaria-describedby": the box never showed
    # as ticked (BUGS-BY-HAND.md, 2026-12-01). Put a space after the end tag.
    template_dir = Path(settings.CODE_DIR) / "templates"
    offenders = []
    for path in template_dir.rglob("*.html"):
        text = path.read_text()
        for tag in re.finditer(r"<[a-zA-Z][^<>]*>", text):
            outside_values = re.sub(r'"[^"]*"', '""', tag.group())
            if re.search(r"\{% end(?:if|for|with) %\}[A-Za-z]", outside_values):
                number = text[: tag.start()].count("\n") + 1
                offenders.append(f"{path.relative_to(template_dir)}:{number}")
    assert offenders == []
