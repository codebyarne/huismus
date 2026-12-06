# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An attribute twice on one tag: the browser keeps the first and drops the
second without a word. The bar "Stand van …" lost its space below that way
(issue #74, step 6c; BUGS-BY-HAND.md)."""

import re
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[2] / "huismus" / "templates"
TAG = re.compile(r"<[a-z][a-z0-9-]*\b[^<>]*>", re.S)
ATTRIBUTE = re.compile(r'\s([a-z][a-z0-9:-]*)="')
BRANCHES = re.compile(r"\{%\s*(?:else|elif)\b.*?\{%\s*endif\s*%\}|\{%.*?%\}", re.S)


def test_no_tag_has_an_attribute_twice():
    twice = []
    for path in TEMPLATES.rglob("*.html"):
        for tag in TAG.findall(path.read_text(encoding="utf-8")):
            # Template logic stays out: what is between {% %} is not an
            # attribute, and an {% if %} with an attribute in each branch
            # gives it once.
            names = ATTRIBUTE.findall(BRANCHES.sub("", tag))
            doubles = {name for name in names if names.count(name) > 1}
            if doubles:
                twice.append(f"{path.relative_to(TEMPLATES)}: {sorted(doubles)} in {tag[:100]}")
    assert twice == [], "\n".join(twice)
