# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A short date reads as each language writes it: "6 aug 2026" in Dutch,
"6 Aug 2026" in English (huismus/formats/)."""

import re
from datetime import date, datetime
from pathlib import Path

import pytest
from django.conf import settings
from django.template import Context, Template
from django.utils import translation

from huismus.core.templatetags.backups import moment


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("nl", "6 aug 2026 · 6 aug · 6 aug 2026, 09:05"),
        ("en", "6 Aug 2026 · 6 Aug · 6 Aug 2026, 09:05"),
    ],
)
def test_a_short_date_in_each_language(language, expected):
    template = Template(
        '{{ day|date:"SHORT_DATE_FORMAT" }} · {{ day|date:"MONTH_DAY_FORMAT" }} · '
        '{{ moment|date:"SHORT_DATETIME_FORMAT" }}'
    )
    with translation.override(language):
        text = template.render(
            Context({"day": date(2026, 8, 6), "moment": datetime(2026, 8, 6, 9, 5)})
        )
    assert text == expected


def test_no_date_format_writes_a_lowercase_month_in_english():
    # "b" is the month in lowercase in every language, so English showed
    # "6 aug 2026" (verify-e2e, 2026-11-13). Name a format from
    # huismus/formats/ instead.
    offenders = []
    for path in Path(settings.CODE_DIR).rglob("*"):
        if path.suffix not in (".html", ".py") or "formats" in path.parts:
            continue
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            if re.search(r"""["']j b\b""", line):
                offenders.append(f"{path.relative_to(settings.CODE_DIR)}:{number}")
    assert offenders == []


def test_no_date_format_writes_a_capital_month_in_dutch():
    # "M" is the month with a capital in every language, so the bar of a
    # viewer said "Stand van 9 Dec, 09:38" in Dutch (2026-12-18). Name a
    # format from huismus/formats/, or switch on the language as hours/ does.
    offenders = []
    for path in Path(settings.CODE_DIR).rglob("*"):
        if path.suffix not in (".html", ".py") or "formats" in path.parts:
            continue
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            if re.search(r"""(?:date|time):["'][^"']*\bM\b""", line):
                offenders.append(f"{path.relative_to(settings.CODE_DIR)}:{number}")
    assert offenders == []


@pytest.mark.parametrize(
    ("language", "this_year", "last_year"),
    [("nl", "9 dec 09:38", "9 dec 2025 09:38"), ("en", "9 Dec 09:38", "9 Dec 2025 09:38")],
)
def test_a_moment_on_another_day_names_the_day(language, this_year, last_year):
    # dateformat.format read "MONTH_DAY_FORMAT" letter by letter and wrote
    # "th09+0100RCET_di..." on Back-ups and the bar of a viewer (2026-12-18).
    today = date(2026, 12, 18)
    with translation.override(language):
        assert moment(datetime(2026, 12, 9, 9, 38), today) == this_year
        assert moment(datetime(2025, 12, 9, 9, 38), today) == last_year
        assert moment(datetime(2026, 12, 17, 9, 5), today).endswith(" 09:05")
        assert moment("", today) == ""


def test_no_code_formats_a_date_with_dateformat():
    # django.utils.dateformat.format doesn't know the names in
    # huismus/formats/ and writes them as codes; formats.date_format knows
    # both (the bug above).
    offenders = [
        str(path.relative_to(settings.CODE_DIR))
        for path in Path(settings.CODE_DIR).rglob("*.py")
        if "django.utils.dateformat" in path.read_text()
    ]
    assert offenders == []
